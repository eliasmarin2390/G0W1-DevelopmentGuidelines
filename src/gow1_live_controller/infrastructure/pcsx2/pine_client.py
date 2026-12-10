"""Read-only TCP client for the documented PCSX2 PINE queries."""

from __future__ import annotations

import math
import socket
import struct
import threading
import time
from collections.abc import Callable
from enum import IntEnum
from types import TracebackType
from typing import Literal, TypeVar

_MAX_RESPONSE_LENGTH = 450_000
_IPC_OK = 0x00
_IPC_FAIL = 0xFF
_MSG_VERSION = 0x08
_MSG_TITLE = 0x0B
_MSG_ID = 0x0C
_MSG_UUID = 0x0D
_MSG_STATUS = 0x0F
_MSG_READ8 = 0x00
_MSG_READ16 = 0x01
_MSG_READ32 = 0x02
_MSG_READ64 = 0x03

_MemoryWidth = Literal[8, 16, 32, 64]
_MEMORY_READ_COMMANDS: dict[_MemoryWidth, tuple[int, int]] = {
    8: (_MSG_READ8, 1),
    16: (_MSG_READ16, 2),
    32: (_MSG_READ32, 4),
    64: (_MSG_READ64, 8),
}
_ALLOWED_COMMANDS = frozenset(
    {
        _MSG_VERSION,
        _MSG_TITLE,
        _MSG_ID,
        _MSG_UUID,
        _MSG_STATUS,
        _MSG_READ8,
        _MSG_READ16,
        _MSG_READ32,
        _MSG_READ64,
    }
)

_ResultT = TypeVar("_ResultT")


class PineClientError(Exception):
    """Base class for PINE client errors."""


class PineTransportError(PineClientError):
    """Raised when connecting to or exchanging bytes with PINE fails."""


class PineProtocolError(PineClientError):
    """Raised when a PINE response violates the documented wire format."""


class PineIPCError(PineClientError):
    """Raised when PINE returns the documented IPC_FAIL result code."""

    def __init__(self, command: int) -> None:
        """Create an IPC error for the failed command byte."""
        self.command = command
        super().__init__(f"PINE returned IPC_FAIL for command 0x{command:02X}")


class EmulatorStatus(IntEnum):
    """Emulator states reported by the PINE MsgStatus command."""

    RUNNING = 0
    PAUSED = 1
    SHUTDOWN = 2


class PineClient:
    """Query PCSX2 over one persistent TCP connection.

    The client exposes only PINE's version, title, serial, CRC, and status
    queries. Text responses are returned as bytes without their validated NUL
    terminator; no character encoding is assumed.
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 28011,
        timeout: float = 2.0,
    ) -> None:
        """Configure the endpoint and per-request timeout."""
        if not isinstance(host, str):
            raise TypeError("host must be a string")
        if not host.strip():
            raise ValueError("host must not be empty")
        if isinstance(port, bool) or not isinstance(port, int):
            raise TypeError("port must be an integer")
        if not 1 <= port <= 65535:
            raise ValueError("port must be between 1 and 65535")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("timeout must be a finite positive number")

        self._host = host
        self._port = port
        self._timeout = float(timeout)
        self._socket: socket.socket | None = None
        self._lock = threading.Lock()

    def connect(self) -> None:
        """Open the persistent TCP connection; do not retry on failure."""
        with self._lock:
            if self._socket is not None:
                return
            try:
                self._socket = socket.create_connection(
                    (self._host, self._port), timeout=self._timeout
                )
            except OSError as exc:
                raise PineTransportError(
                    f"Could not connect to PINE at {self._host}:{self._port}"
                ) from exc

    def close(self) -> None:
        """Close the connection if it is open."""
        with self._lock:
            connection = self._socket
            self._socket = None
            if connection is not None:
                try:
                    connection.close()
                except OSError as exc:
                    raise PineTransportError(
                        "Could not close the PINE connection"
                    ) from exc

    def __enter__(self) -> PineClient:
        """Connect and return this client for use as a context manager."""
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the connection without hiding an exception from the context."""
        try:
            self.close()
        except PineTransportError:
            if exc_type is None:
                raise

    def get_version(self) -> bytes:
        """Return the PCSX2 version bytes without the terminating NUL."""
        return self._request(_MSG_VERSION, self._parse_text_response)

    def get_title(self) -> bytes:
        """Return the game title bytes without the terminating NUL."""
        return self._request(_MSG_TITLE, self._parse_text_response)

    def get_serial(self) -> bytes:
        """Return the game serial bytes without the terminating NUL."""
        return self._request(_MSG_ID, self._parse_text_response)

    def get_crc(self) -> bytes:
        """Return the game CRC bytes without the terminating NUL."""
        return self._request(_MSG_UUID, self._parse_crc_response)

    def get_status(self) -> EmulatorStatus:
        """Return the validated PCSX2 emulator status."""
        return self._request(_MSG_STATUS, self._parse_status_response)

    def read_memory(self, address: int, width: _MemoryWidth) -> int:
        """Read an unsigned 8-, 16-, 32-, or 64-bit value at a 32-bit address."""
        if isinstance(address, bool) or not isinstance(address, int):
            raise TypeError("address must be an integer")
        if not 0 <= address <= 0xFFFFFFFF:
            raise ValueError("address must be between 0 and 0xFFFFFFFF")
        if isinstance(width, bool) or not isinstance(width, int):
            raise TypeError("width must be an integer")
        try:
            command, response_size = _MEMORY_READ_COMMANDS[width]
        except KeyError as exc:
            raise ValueError("width must be one of 8, 16, 32, or 64") from exc

        return self._request(
            command,
            lambda data: self._parse_memory_response(data, response_size),
            arguments=struct.pack("<I", address),
        )

    def _request(
        self,
        command: int,
        parser: Callable[[bytes], _ResultT],
        *,
        arguments: bytes = b"",
    ) -> _ResultT:
        """Send one command and validate its complete response in sequence."""
        if (
            isinstance(command, bool)
            or not isinstance(command, int)
            or command not in _ALLOWED_COMMANDS
        ):
            raise PineProtocolError(f"Unsupported PINE command opcode: {command!r}")

        with self._lock:
            connection = self._socket
            if connection is None:
                raise PineTransportError("PINE client is not connected")

            deadline = time.monotonic() + self._timeout
            request_payload = bytes((command,)) + arguments
            request = struct.pack("<I", 4 + len(request_payload)) + request_payload
            try:
                connection.settimeout(self._remaining_time(deadline))
                connection.sendall(request)
                frame = self._receive_frame(connection, deadline)
            except PineProtocolError:
                self._discard_connection(connection)
                raise
            except PineTransportError:
                self._discard_connection(connection)
                raise
            except OSError as exc:
                self._discard_connection(connection)
                raise PineTransportError("PINE request transport failed") from exc

            result_code = frame[4]
            if result_code == _IPC_FAIL:
                if len(frame) != 5:
                    self._discard_connection(connection)
                    raise PineProtocolError("IPC_FAIL response must be exactly 5 bytes")
                raise PineIPCError(command)
            if result_code != _IPC_OK:
                self._discard_connection(connection)
                raise PineProtocolError(
                    f"Unexpected PINE IPC result code 0x{result_code:02X}"
                )

            try:
                return parser(frame[5:])
            except PineProtocolError:
                self._discard_connection(connection)
                raise

    def _receive_frame(self, connection: socket.socket, deadline: float) -> bytes:
        """Read and validate one complete length-prefixed response frame."""
        header = self._receive_exact(connection, 4, deadline)
        total_length = struct.unpack("<I", header)[0]
        if total_length < 5:
            raise PineProtocolError("PINE response length is smaller than 5 bytes")
        if total_length >= _MAX_RESPONSE_LENGTH:
            raise PineProtocolError("PINE response length must be below 450000 bytes")

        body = self._receive_exact(connection, total_length - 4, deadline)
        frame = header + body
        if len(frame) != total_length:
            raise PineProtocolError(
                "PINE response length does not match received bytes"
            )
        return frame

    def _receive_exact(
        self,
        connection: socket.socket,
        length: int,
        deadline: float,
    ) -> bytes:
        """Receive exactly the requested number of bytes before the deadline."""
        received = bytearray()
        while len(received) < length:
            connection.settimeout(self._remaining_time(deadline))
            chunk = connection.recv(length - len(received))
            if not chunk:
                raise PineTransportError("PINE disconnected during a response")
            received.extend(chunk)
        return bytes(received)

    @staticmethod
    def _remaining_time(deadline: float) -> float:
        """Return the remaining transaction time or raise a socket timeout."""
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise socket.timeout("PINE request timed out")
        return remaining

    @staticmethod
    def _parse_text_response(data: bytes) -> bytes:
        """Validate a length-prefixed, NUL-terminated byte string."""
        if len(data) < 5:
            raise PineProtocolError("PINE text response is missing its size or content")

        declared_size = struct.unpack_from("<I", data)[0]
        if declared_size < 1:
            raise PineProtocolError("PINE text response must include a NUL terminator")
        if len(data) != 4 + declared_size:
            raise PineProtocolError("PINE text size does not match response length")

        content = data[4:]
        if content[-1] != 0:
            raise PineProtocolError("PINE text response is not NUL-terminated")
        return content[:-1]

    @classmethod
    def _parse_crc_response(cls, data: bytes) -> bytes:
        """Validate the PINE text frame and its eight hexadecimal CRC bytes."""
        crc = cls._parse_text_response(data)
        if len(crc) != 8 or any(
            character not in b"0123456789abcdefABCDEF" for character in crc
        ):
            raise PineProtocolError("PINE CRC must contain exactly 8 hexadecimal bytes")
        return crc

    @staticmethod
    def _parse_status_response(data: bytes) -> EmulatorStatus:
        """Validate and parse the little-endian emulator status value."""
        if len(data) != 4:
            raise PineProtocolError("PINE status response must contain exactly 4 bytes")

        raw_status = struct.unpack("<I", data)[0]
        try:
            return EmulatorStatus(raw_status)
        except ValueError as exc:
            raise PineProtocolError(
                f"Unknown PINE emulator status value: {raw_status}"
            ) from exc

    @staticmethod
    def _parse_memory_response(data: bytes, expected_size: int) -> int:
        """Parse an exact-width unsigned little-endian memory value."""
        if len(data) != expected_size:
            raise PineProtocolError(
                f"PINE memory response must contain exactly {expected_size} bytes"
            )
        return int.from_bytes(data, byteorder="little", signed=False)

    def _discard_connection(self, connection: socket.socket) -> None:
        """Drop a connection whose response can no longer be trusted."""
        if self._socket is connection:
            self._socket = None
        try:
            connection.close()
        except OSError:
            pass
