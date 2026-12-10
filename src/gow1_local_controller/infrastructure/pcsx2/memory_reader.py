"""Read-only memory access through the documented PCSX2 PINE client."""

from gow1_local_controller.infrastructure.pcsx2.pine_client import PineClient


class MemoryReader:
    """Expose the four documented PINE memory-read widths."""

    def __init__(self, client: PineClient) -> None:
        """Create a reader using an existing connected or connectable client."""
        self._client = client

    def read8(self, address: int) -> int:
        """Read an unsigned 8-bit value from a 32-bit memory address."""
        return self._client.read_memory(address, 8)

    def read16(self, address: int) -> int:
        """Read an unsigned 16-bit value from a 32-bit memory address."""
        return self._client.read_memory(address, 16)

    def read32(self, address: int) -> int:
        """Read an unsigned 32-bit value from a 32-bit memory address."""
        return self._client.read_memory(address, 32)

    def read64(self, address: int) -> int:
        """Read an unsigned 64-bit value from a 32-bit memory address."""
        return self._client.read_memory(address, 64)
