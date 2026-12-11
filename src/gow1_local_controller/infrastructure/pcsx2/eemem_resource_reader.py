"""Typed, bounded reads relative to the dynamically resolved EEmem base."""

from __future__ import annotations

import struct
from collections.abc import Callable
from types import TracebackType
from typing import Protocol

from gow1_local_controller.application.ports.game_resource_reader import (
    EE_MAIN_RAM_SIZE,
    GameMemoryReadError,
)
from gow1_local_controller.infrastructure.pcsx2.windows_process_memory import (
    WindowsProcessMemory,
)


class _ProcessMemory(Protocol):
    def __enter__(self) -> _ProcessMemory: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def get_eemem_base(self) -> int: ...

    def read_bytes(self, address: int, size: int) -> bytes: ...


class EEmemResourceReader:
    """Read Float32 and Int32 values from EEmem without using PINE."""

    def __init__(
        self,
        process_memory_factory: Callable[[], _ProcessMemory] = WindowsProcessMemory,
    ) -> None:
        self._process_memory_factory = process_memory_factory
        self._process_memory: _ProcessMemory | None = None
        self._eemem_base: int | None = None

    def __enter__(self) -> EEmemResourceReader:
        """Open the process handle and resolve the current EEmem pointer."""
        process_memory = self._process_memory_factory()
        process_memory.__enter__()
        try:
            self._eemem_base = process_memory.get_eemem_base()
        except BaseException as exc:
            process_memory.__exit__(type(exc), exc, exc.__traceback__)
            raise
        self._process_memory = process_memory
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release the underlying Windows process handle."""
        process_memory = self._process_memory
        self._process_memory = None
        self._eemem_base = None
        if process_memory is not None:
            process_memory.__exit__(exc_type, exc_value, traceback)

    def read_float32(self, address: int) -> float:
        """Read one little-endian Float32 at a bounded EE offset."""
        return float(struct.unpack("<f", self._read(address, 4))[0])

    def read_int32(self, address: int) -> int:
        """Read one little-endian signed Int32 at a bounded EE offset."""
        return int(struct.unpack("<i", self._read(address, 4))[0])

    def _read(self, address: int, size: int) -> bytes:
        if isinstance(address, bool) or not isinstance(address, int):
            raise TypeError("address debe ser un entero")
        if address < 0 or address + size > EE_MAIN_RAM_SIZE:
            raise ValueError("La dirección excede los 32 MiB de EE RAM.")
        if self._process_memory is None or self._eemem_base is None:
            raise GameMemoryReadError("La sesión EEmem no está abierta.")
        data = self._process_memory.read_bytes(self._eemem_base + address, size)
        if len(data) != size:
            raise GameMemoryReadError(
                f"La lectura EEmem devolvió {len(data)} de {size} bytes."
            )
        return data
