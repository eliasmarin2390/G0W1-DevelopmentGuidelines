"""Unit tests for the PINE memory reader without a PCSX2 instance."""

from __future__ import annotations

import struct
from unittest.mock import Mock

import pytest

from gow1_local_controller.infrastructure.pcsx2 import pine_client
from gow1_local_controller.infrastructure.pcsx2.memory_reader import MemoryReader
from gow1_local_controller.infrastructure.pcsx2.pine_client import (
    PineClient,
    PineProtocolError,
)


class FakeSocket:
    """Produce each response only after its corresponding command arrives."""

    def __init__(
        self,
        responses_by_command: dict[int, bytes],
        fragment_size: int = 2,
    ) -> None:
        self.responses_by_command = responses_by_command
        self.fragment_size = fragment_size
        self.pending_response = bytearray()
        self.response_pending = False
        self.requests: list[bytes] = []
        self.close_calls = 0

    def settimeout(self, timeout: float | None) -> None:
        pass

    def sendall(self, request: bytes) -> None:
        if self.response_pending:
            raise AssertionError("request sent before previous response was consumed")
        if len(request) != 9 or struct.unpack("<I", request[:4])[0] != 9:
            raise AssertionError("unexpected PINE memory-read request frame")

        command = request[4]
        if command not in self.responses_by_command:
            raise AssertionError(f"unexpected PINE command: 0x{command:02X}")

        self.requests.append(request)
        self.pending_response.extend(self.responses_by_command[command])
        self.response_pending = True

    def recv(self, size: int) -> bytes:
        if not self.response_pending:
            raise AssertionError("recv called before a request")

        chunk_size = min(size, self.fragment_size, len(self.pending_response))
        chunk = bytes(self.pending_response[:chunk_size])
        del self.pending_response[:chunk_size]
        if not self.pending_response:
            self.response_pending = False
        return chunk

    def close(self) -> None:
        self.close_calls += 1


def _response(value: bytes) -> bytes:
    payload = b"\x00" + value
    return struct.pack("<I", len(payload) + 4) + payload


def _connected_reader(
    monkeypatch: pytest.MonkeyPatch,
    responses_by_command: dict[int, bytes],
) -> tuple[MemoryReader, FakeSocket, Mock]:
    connection = FakeSocket(responses_by_command)
    connector = Mock(return_value=connection)
    monkeypatch.setattr(pine_client.socket, "create_connection", connector)
    client = PineClient(timeout=1.0)
    client.connect()
    return MemoryReader(client), connection, connector


@pytest.mark.parametrize(
    ("method_name", "width", "opcode", "expected"),
    [
        ("read8", 8, 0x00, 0xA5),
        ("read16", 16, 0x01, 0x1234),
        ("read32", 32, 0x02, 0x12345678),
        ("read64", 64, 0x03, 0x0102030405060708),
    ],
)
def test_read_operation_uses_correct_opcode_address_and_little_endian_value(
    monkeypatch: pytest.MonkeyPatch,
    method_name: str,
    width: int,
    opcode: int,
    expected: int,
) -> None:
    address = 0x89ABCDEF
    raw_value = expected.to_bytes(width // 8, byteorder="little")
    reader, connection, connector = _connected_reader(
        monkeypatch,
        {opcode: _response(raw_value)},
    )

    result = getattr(reader, method_name)(address)

    assert result == expected
    assert connection.requests == [
        struct.pack("<I", 9) + bytes((opcode,)) + struct.pack("<I", address)
    ]
    connector.assert_called_once_with(("127.0.0.1", 28011), timeout=1.0)
    assert connection.close_calls == 0


def test_multiple_reads_reuse_the_same_persistent_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    address = 0x10203040
    responses = {
        0x00: _response(b"\x7f"),
        0x01: _response(b"\x34\x12"),
        0x02: _response(b"\x78\x56\x34\x12"),
        0x03: _response(b"\x08\x07\x06\x05\x04\x03\x02\x01"),
    }
    reader, connection, connector = _connected_reader(monkeypatch, responses)

    assert reader.read8(address) == 0x7F
    assert reader.read16(address) == 0x1234
    assert reader.read32(address) == 0x12345678
    assert reader.read64(address) == 0x0102030405060708
    assert len(connection.requests) == 4
    connector.assert_called_once()


@pytest.mark.parametrize("address", [-1, 0x1_0000_0000, True])
def test_invalid_address_is_rejected_before_sending(
    monkeypatch: pytest.MonkeyPatch,
    address: int,
) -> None:
    reader, connection, _ = _connected_reader(monkeypatch, {})

    with pytest.raises((TypeError, ValueError)):
        reader.read8(address)

    assert connection.requests == []


def test_response_with_wrong_width_is_protocol_error_and_closes_connection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reader, connection, _ = _connected_reader(
        monkeypatch,
        {0x02: _response(b"\x78\x56")},
    )

    with pytest.raises(PineProtocolError):
        reader.read32(0x1000)

    assert connection.close_calls == 1
