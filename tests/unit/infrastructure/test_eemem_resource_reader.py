from __future__ import annotations

import struct

import pytest

from gow1_local_controller.application.ports.game_resource_reader import (
    EE_MAIN_RAM_SIZE,
    GameMemoryReadError,
)
from gow1_local_controller.infrastructure.pcsx2.eemem_resource_reader import (
    EEmemResourceReader,
)


class ProcessMemoryDouble:
    def __init__(self, memory: bytes, base: int = 0x10000000):
        self.memory, self.base = memory, base
        self.entered = self.closed = False
        self.reads: list[tuple[int, int]] = []

    def __enter__(self) -> ProcessMemoryDouble:
        self.entered = True
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.closed = True

    def get_eemem_base(self) -> int:
        return self.base

    def read_bytes(self, address: int, size: int) -> bytes:
        self.reads.append((address, size))
        offset = address - self.base
        return self.memory[offset : offset + size]


def test_reads_float32_and_int32_little_endian_at_base_plus_offset() -> None:
    memory = bytearray(EE_MAIN_RAM_SIZE)
    struct.pack_into("<f", memory, 0x100, 12.5)
    struct.pack_into("<i", memory, 0x200, -1234)
    process = ProcessMemoryDouble(memory)
    with EEmemResourceReader(lambda: process) as reader:
        assert reader.read_float32(0x100) == 12.5
        assert reader.read_int32(0x200) == -1234
    assert process.reads == [(0x10000100, 4), (0x10000200, 4)]
    assert process.closed


@pytest.mark.parametrize("offset", [-1, EE_MAIN_RAM_SIZE - 3, EE_MAIN_RAM_SIZE])
def test_rejects_out_of_bounds_reads(offset: int) -> None:
    process = ProcessMemoryDouble(bytes(EE_MAIN_RAM_SIZE))
    with EEmemResourceReader(lambda: process) as reader:
        with pytest.raises(ValueError):
            reader.read_float32(offset)
    assert process.reads == []


def test_rejects_boolean_address() -> None:
    with EEmemResourceReader(
        lambda: ProcessMemoryDouble(bytes(EE_MAIN_RAM_SIZE))
    ) as reader:
        with pytest.raises(TypeError):
            reader.read_int32(True)


def test_short_read_raises_memory_read_error() -> None:
    class ShortRead(ProcessMemoryDouble):
        def read_bytes(self, address: int, size: int) -> bytes:
            self.reads.append((address, size))
            return b"\x00\x00"

    with EEmemResourceReader(lambda: ShortRead(bytes(EE_MAIN_RAM_SIZE))) as reader:
        with pytest.raises(GameMemoryReadError, match="2 de 4"):
            reader.read_float32(0)
