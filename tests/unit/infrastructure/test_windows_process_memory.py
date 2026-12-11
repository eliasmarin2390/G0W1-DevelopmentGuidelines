from __future__ import annotations

import struct

import pytest

from gow1_local_controller.application.ports.game_resource_reader import (
    GameMemoryReadError,
)
from gow1_local_controller.infrastructure.pcsx2.windows_process_memory import (
    WindowsProcessMemory,
    _Module,
)


class SimulatedPE(WindowsProcessMemory):
    def __init__(self, image: bytearray):
        super().__init__()
        self.image = image
        self.module = _Module("pcsx2-qt.exe", 0x140000000, len(image))

    def read_bytes(self, address: int, size: int) -> bytes:
        offset = address - self.module.base
        return bytes(self.image[offset : offset + size])


def make_pe(pointer_size: int = 8, export_name: bytes = b"EEmem\0") -> SimulatedPE:
    image = bytearray(0x1000)
    image[:2] = b"MZ"
    struct.pack_into("<I", image, 0x3C, 0x80)
    image[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", image, 0x80 + 20, 240 if pointer_size == 8 else 224)
    optional = 0x80 + 24
    if pointer_size == 8:
        struct.pack_into("<H", image, optional, 0x20B)
        directory, pointer = optional + 112, 0x180000000
    else:
        struct.pack_into("<H", image, optional, 0x10B)
        directory, pointer = optional + 96, 0x70000000
    struct.pack_into("<II", image, directory, 0x300, 0x80)
    struct.pack_into("<IIII", image, 0x300 + 24, 1, 0x340, 0x350, 0x358)
    struct.pack_into("<I", image, 0x340, 0x380)
    struct.pack_into("<I", image, 0x350, 0x360)
    struct.pack_into("<H", image, 0x358, 0)
    image[0x360 : 0x360 + len(export_name)] = export_name
    image[0x380 : 0x380 + pointer_size] = pointer.to_bytes(pointer_size, "little")
    return SimulatedPE(image)


@pytest.mark.parametrize(
    ("pointer_size", "expected"), [(8, 0x180000000), (4, 0x70000000)]
)
def test_resolves_exported_eemem_from_simulated_pe(
    pointer_size: int, expected: int
) -> None:
    reader = make_pe(pointer_size)
    assert reader._resolve_eemem(reader.module) == expected


def test_rejects_pe_without_eemem_export() -> None:
    reader = make_pe(export_name=b"Other\0")
    with pytest.raises(GameMemoryReadError, match="s?mbolo exportado"):
        reader._resolve_eemem(reader.module)


def test_rejects_invalid_dos_signature() -> None:
    reader = make_pe()
    reader.image[:2] = b"NO"
    with pytest.raises(GameMemoryReadError, match="cabecera PE"):
        reader._resolve_eemem(reader.module)


def test_rejects_export_tables_outside_declared_export_region() -> None:
    reader = make_pe()
    struct.pack_into("<I", reader.image, 0x300 + 32, 0x900)
    with pytest.raises(GameMemoryReadError, match="tabla de exports"):
        reader._resolve_eemem(reader.module)
