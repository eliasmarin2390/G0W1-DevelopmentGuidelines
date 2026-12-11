"""Port required to query PCSX2 emulator and game status."""

from __future__ import annotations

from types import TracebackType
from typing import Protocol


class EmulatorStatusPort(Protocol):
    """Read-only operations needed by the emulator status use case."""

    def connect(self) -> None:
        """Connect to the configured emulator endpoint."""
        ...

    def close(self) -> None:
        """Close the emulator connection."""
        ...

    def __enter__(self) -> EmulatorStatusPort:
        """Connect and return this port for one query transaction."""
        ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the query transaction without hiding its original error."""
        ...

    def get_version(self) -> bytes:
        """Return the PCSX2 version bytes."""
        ...

    def get_status(self) -> int:
        """Return the documented PINE status value."""
        ...

    def get_title(self) -> bytes:
        """Return the current game title bytes."""
        ...

    def get_serial(self) -> bytes:
        """Return the current game serial bytes."""
        ...

    def get_crc(self) -> bytes:
        """Return the current game CRC bytes."""
        ...
