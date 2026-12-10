"""Unit tests for the read-only PCSX2 PINE client."""

from __future__ import annotations

import socket
import struct
from unittest.mock import Mock

import pytest

from gow1_local_controller.infrastructure.pcsx2 import pine_client
from gow1_local_controller.infrastructure.pcsx2.pine_client import (
    EmulatorStatus,
    PineClient,
    PineIPCError,
    PineProtocolError,
    PineTransportError,
)


class FakeSocket:
    """Small controllable socket double for PINE response frames."""

    def __init__(
        self,
        response: bytes = b"",
        fragment_size: int | None = None,
        receive_error: OSError | None = None,
        receive_error_after: int | None = None,
        send_error: OSError | None = None,
        close_error: OSError | None = None,
        responses_by_command: dict[int, bytes] | None = None,
    ) -> None:
        self.response = bytearray(response)
        self.fragment_size = fragment_size
        self.receive_error = receive_error
        self.receive_error_after = receive_error_after
        self.send_error = send_error
        self.close_error = close_error
        self.responses_by_command = responses_by_command
        self.received_bytes = 0
        self.response_pending = False
        self.sent: list[bytes] = []
        self.timeouts: list[float | None] = []
        self.close_calls = 0

    def settimeout(self, timeout: float | None) -> None:
        self.timeouts.append(timeout)

    def sendall(self, data: bytes) -> None:
        if self.send_error is not None:
            raise self.send_error
        self.sent.append(data)
        if self.responses_by_command is not None:
            if self.response_pending:
                raise AssertionError(
                    "a request was sent before its response was consumed"
                )
            if len(data) != 5 or struct.unpack("<I", data[:4])[0] != 5:
                raise AssertionError("unexpected PINE request frame")
            command = data[4]
            if command not in self.responses_by_command:
                raise AssertionError(f"unexpected PINE command: 0x{command:02X}")
            self.response.extend(self.responses_by_command[command])
            self.response_pending = True

    def recv(self, size: int) -> bytes:
        if self.receive_error is not None and (
            self.receive_error_after is None
            or self.received_bytes >= self.receive_error_after
        ):
            raise self.receive_error
        if not self.response:
            if self.responses_by_command is not None and not self.response_pending:
                raise AssertionError("recv called without a request")
            return b""

        limit = self.fragment_size or size
        chunk_size = min(size, limit, len(self.response))
        if self.receive_error_after is not None:
            bytes_until_error = self.receive_error_after - self.received_bytes
            chunk_size = min(chunk_size, bytes_until_error)
        chunk = bytes(self.response[:chunk_size])
        del self.response[:chunk_size]
        self.received_bytes += len(chunk)
        if self.responses_by_command is not None and not self.response:
            self.response_pending = False
        return chunk

    def close(self) -> None:
        self.close_calls += 1
        if self.close_error is not None:
            raise self.close_error


def _frame(result_code: int, body: bytes = b"") -> bytes:
    payload = bytes((result_code,)) + body
    return struct.pack("<I", len(payload) + 4) + payload


def _text_frame(value: bytes, result_code: int = 0) -> bytes:
    terminated_value = value + b"\0"
    body = struct.pack("<I", len(terminated_value)) + terminated_value
    return _frame(result_code, body)


def _connected_client(
    monkeypatch: pytest.MonkeyPatch,
    response: bytes = b"",
    *,
    fragment_size: int | None = None,
    receive_error: OSError | None = None,
    receive_error_after: int | None = None,
    send_error: OSError | None = None,
    close_error: OSError | None = None,
    responses_by_command: dict[int, bytes] | None = None,
) -> tuple[PineClient, FakeSocket, Mock]:
    connection = FakeSocket(
        response,
        fragment_size=fragment_size,
        receive_error=receive_error,
        receive_error_after=receive_error_after,
        send_error=send_error,
        close_error=close_error,
        responses_by_command=responses_by_command,
    )
    connector = Mock(return_value=connection)
    monkeypatch.setattr(pine_client.socket, "create_connection", connector)
    client = PineClient(timeout=1.0)
    client.connect()
    return client, connection, connector


def test_queries_send_five_exact_commands_and_parse_valid_responses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = {
        0x08: _text_frame(b"PCSX2 raw \xff"),
        0x0B: _text_frame(b"God of War"),
        0x0C: _text_frame(b"SCUS-97399"),
        0x0D: _text_frame(b"8d6a1bfc"),
        0x0F: _frame(0, struct.pack("<I", EmulatorStatus.RUNNING)),
    }
    client, connection, connector = _connected_client(
        monkeypatch,
        responses_by_command=responses,
    )

    assert client.get_version() == b"PCSX2 raw \xff"
    assert client.get_title() == b"God of War"
    assert client.get_serial() == b"SCUS-97399"
    assert client.get_crc() == b"8d6a1bfc"
    assert client.get_status() is EmulatorStatus.RUNNING

    assert connection.sent == [
        struct.pack("<I", 5) + bytes((command,))
        for command in (0x08, 0x0B, 0x0C, 0x0D, 0x0F)
    ]
    connector.assert_called_once_with(("127.0.0.1", 28011), timeout=1.0)
    assert connection.close_calls == 0


@pytest.mark.parametrize(
    ("status_value", "expected"),
    [
        (0, EmulatorStatus.RUNNING),
        (1, EmulatorStatus.PAUSED),
        (2, EmulatorStatus.SHUTDOWN),
    ],
)
def test_status_accepts_only_documented_values(
    monkeypatch: pytest.MonkeyPatch,
    status_value: int,
    expected: EmulatorStatus,
) -> None:
    response = _frame(0, struct.pack("<I", status_value))
    client, _, _ = _connected_client(monkeypatch, response)

    assert client.get_status() is expected


@pytest.mark.parametrize("crc", [b"1234567", b"123456789", b"1234567g"])
def test_invalid_crc_is_rejected_and_connection_discarded(
    monkeypatch: pytest.MonkeyPatch,
    crc: bytes,
) -> None:
    client, connection, _ = _connected_client(monkeypatch, _text_frame(crc))

    with pytest.raises(PineProtocolError):
        client.get_crc()

    assert connection.close_calls == 1


def test_fragmented_tcp_response_is_read_completely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, connection, _ = _connected_client(
        monkeypatch,
        _text_frame(b"God of War"),
        fragment_size=2,
    )

    assert client.get_title() == b"God of War"
    assert len(connection.timeouts) > 2


@pytest.mark.parametrize("length", [4, 450_000, 450_001])
def test_invalid_or_oversized_frame_length_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
    length: int,
) -> None:
    client, connection, _ = _connected_client(
        monkeypatch,
        struct.pack("<I", length),
    )

    with pytest.raises(PineProtocolError):
        client.get_status()

    assert connection.close_calls == 1


def test_text_declared_size_and_terminator_are_validated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_size = _frame(0, struct.pack("<I", 20) + b"title\0")
    client, connection, _ = _connected_client(monkeypatch, bad_size)

    with pytest.raises(PineProtocolError):
        client.get_title()

    assert connection.close_calls == 1

    missing_nul = _frame(0, struct.pack("<I", 5) + b"title")
    client, connection, _ = _connected_client(monkeypatch, missing_nul)

    with pytest.raises(PineProtocolError):
        client.get_title()

    assert connection.close_calls == 1


def test_ipc_fail_is_reported_without_discarding_synchronized_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, connection, _ = _connected_client(monkeypatch, _frame(0xFF))

    with pytest.raises(PineIPCError) as error:
        client.get_version()

    assert error.value.command == 0x08
    assert connection.close_calls == 0


def test_connection_remains_usable_after_valid_ipc_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = {
        0x08: _frame(0xFF),
        0x0B: _text_frame(b"God of War"),
    }
    client, connection, connector = _connected_client(
        monkeypatch,
        responses_by_command=responses,
    )

    with pytest.raises(PineIPCError):
        client.get_version()

    assert client.get_title() == b"God of War"
    assert connection.sent == [
        struct.pack("<I", 5) + bytes((command,)) for command in (0x08, 0x0B)
    ]
    assert connection.close_calls == 0
    connector.assert_called_once()


def test_ipc_fail_with_unexpected_body_is_protocol_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, connection, _ = _connected_client(monkeypatch, _frame(0xFF, b"x"))

    with pytest.raises(PineProtocolError):
        client.get_version()

    assert connection.close_calls == 1


def test_unknown_ipc_result_code_is_rejected_and_connection_discarded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, connection, _ = _connected_client(monkeypatch, _frame(0x7F))

    with pytest.raises(PineProtocolError):
        client.get_status()

    assert connection.close_calls == 1


@pytest.mark.parametrize(
    "opcode",
    [0x04, 0x05, 0x06, 0x07, 0x09, 0x0A, 0x0E, 0x10, 0xFF],
)
def test_disallowed_opcode_is_rejected_before_socket_send(
    monkeypatch: pytest.MonkeyPatch,
    opcode: int,
) -> None:
    client, connection, _ = _connected_client(monkeypatch)

    with pytest.raises(PineProtocolError):
        client._request(opcode, lambda response: response, arguments=b"payload")

    assert connection.sent == []
    assert connection.close_calls == 0


@pytest.mark.parametrize("status_value", [3, 0xFFFFFFFF])
def test_unknown_emulator_status_is_rejected_and_connection_discarded(
    monkeypatch: pytest.MonkeyPatch,
    status_value: int,
) -> None:
    response = _frame(0, struct.pack("<I", status_value))
    client, connection, _ = _connected_client(monkeypatch, response)

    with pytest.raises(PineProtocolError):
        client.get_status()

    assert connection.close_calls == 1


@pytest.mark.parametrize(
    ("response", "receive_error"),
    [
        (struct.pack("<I", 9) + b"\0", None),
        (struct.pack("<I", 9), socket.timeout("read timeout")),
    ],
)
def test_disconnect_and_timeout_are_transport_errors_and_discard_connection(
    monkeypatch: pytest.MonkeyPatch,
    response: bytes,
    receive_error: OSError | None,
) -> None:
    client, connection, _ = _connected_client(
        monkeypatch,
        response,
        receive_error=receive_error,
    )

    with pytest.raises(PineTransportError):
        client.get_status()

    assert connection.close_calls == 1


@pytest.mark.parametrize(
    "response",
    [
        b"",
        b"\x09\x00",
        struct.pack("<I", 9) + b"\x00",
    ],
)
def test_disconnect_during_header_or_body_discards_connection(
    monkeypatch: pytest.MonkeyPatch,
    response: bytes,
) -> None:
    client, connection, _ = _connected_client(monkeypatch, response)

    with pytest.raises(PineTransportError):
        client.get_status()

    assert connection.close_calls == 1


def test_timeout_after_partial_response_discards_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = struct.pack("<I", 9) + b"\x00\x01"
    client, connection, _ = _connected_client(
        monkeypatch,
        response,
        receive_error=socket.timeout("read timeout"),
        receive_error_after=5,
    )

    with pytest.raises(PineTransportError):
        client.get_status()

    assert connection.close_calls == 1


def test_send_failure_is_transport_error_and_discards_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, connection, _ = _connected_client(
        monkeypatch,
        b"",
        send_error=OSError("send failed"),
    )

    with pytest.raises(PineTransportError):
        client.get_status()

    assert connection.close_calls == 1


def test_connect_failure_is_transport_error(monkeypatch: pytest.MonkeyPatch) -> None:
    connector = Mock(side_effect=OSError("connection refused"))
    monkeypatch.setattr(pine_client.socket, "create_connection", connector)
    client = PineClient(timeout=1.0)

    with pytest.raises(PineTransportError):
        client.connect()

    connector.assert_called_once()


def test_query_without_connection_is_transport_error() -> None:
    client = PineClient()

    with pytest.raises(PineTransportError):
        client.get_version()


@pytest.mark.parametrize("host", [None, 127, True])
def test_constructor_rejects_non_string_hosts(host: object) -> None:
    with pytest.raises(TypeError):
        PineClient(host=host)  # type: ignore[arg-type]


@pytest.mark.parametrize("host", ["", " \t"])
def test_constructor_rejects_empty_hosts(host: str) -> None:
    with pytest.raises(ValueError):
        PineClient(host=host)


@pytest.mark.parametrize("port", [True, False, 28011.0, "28011", None])
def test_constructor_rejects_non_integer_ports(port: object) -> None:
    with pytest.raises(TypeError):
        PineClient(port=port)  # type: ignore[arg-type]


@pytest.mark.parametrize("port", [0, -1, 65536])
def test_constructor_rejects_out_of_range_ports(port: int) -> None:
    with pytest.raises(ValueError):
        PineClient(port=port)


@pytest.mark.parametrize(
    "timeout",
    [True, False, 0, -1, float("inf"), float("nan"), "1"],
)
def test_constructor_rejects_invalid_timeouts(timeout: object) -> None:
    with pytest.raises(ValueError):
        PineClient(timeout=timeout)  # type: ignore[arg-type]


def test_close_closes_connection_and_is_idempotent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, connection, _ = _connected_client(monkeypatch, b"")

    client.close()
    client.close()

    assert connection.close_calls == 1


def test_context_manager_connects_and_closes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = FakeSocket(_frame(0, struct.pack("<I", 1)))
    connector = Mock(return_value=connection)
    monkeypatch.setattr(pine_client.socket, "create_connection", connector)
    client = PineClient(timeout=1.0)

    with client as entered_client:
        assert entered_client is client
        assert client.get_status() is EmulatorStatus.PAUSED

    connector.assert_called_once_with(("127.0.0.1", 28011), timeout=1.0)
    assert connection.close_calls == 1


def test_close_failure_does_not_mask_context_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = FakeSocket(close_error=OSError("close failed"))
    connector = Mock(return_value=connection)
    monkeypatch.setattr(pine_client.socket, "create_connection", connector)
    client = PineClient(timeout=1.0)

    with pytest.raises(RuntimeError, match="original failure"):
        with client:
            raise RuntimeError("original failure")

    assert connection.close_calls == 1
