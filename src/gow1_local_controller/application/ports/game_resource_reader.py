"""Application port for a read-only direct game-memory reader."""

from __future__ import annotations

from types import TracebackType
from typing import Protocol

EE_MAIN_RAM_SIZE = 0x02000000


class GameMemoryReadError(Exception):
    """Raised when a direct game-memory read cannot complete safely."""


class GameResourceReader(Protocol):
    """Read typed values at offsets within emulated EE main memory."""

    def __enter__(self) -> GameResourceReader:
        """Open the read-only process memory session."""
        ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release the process handle."""
        ...

    def read_float32(self, address: int) -> float:
        """Read one little-endian IEEE-754 float at an EE offset."""
        ...

    def read_int32(self, address: int) -> int:
        """Read one little-endian signed 32-bit integer at an EE offset."""
        ...
