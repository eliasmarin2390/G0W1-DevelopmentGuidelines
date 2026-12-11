from __future__ import annotations

import ctypes
import struct
from ctypes import wintypes

import pytest

from gow1_local_controller.application.ports.game_resource_reader import (
    EE_MAIN_RAM_SIZE,
)
from gow1_local_controller.infrastructure.pcsx2 import eemem_resource_writer
from gow1_local_controller.infrastructure.pcsx2.eemem_resource_writer import (
    EEmemResourceWriter,
)
from gow1_local_controller.infrastructure.pcsx2.windows_process_memory import (
    WindowsProcessMemory,
)


class ApiFunction:
    def __init__(self, handler=None) -> None:
        self.handler = handler
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        if self.handler is None:
            return 1
        return self.handler(*args)


class Kernel32Double:
    def __init__(self, creation_time: int = 987654321) -> None:
        self.creation_time = creation_time
        self.writes: list[tuple[int, bytes]] = []
        self.closed: list[int] = []
        self._install("OpenProcess", lambda *args: 9001)
        self._install("CloseHandle", lambda handle: self.closed.append(handle) is None)
        self._install("GetProcessTimes", self._get_process_times)
        self._install("WriteProcessMemory", self._write_process_memory)
        for name in (
            "CreateToolhelp32Snapshot",
            "Process32FirstW",
            "Process32NextW",
            "Module32FirstW",
            "Module32NextW",
            "ReadProcessMemory",
        ):
            self._install(name)

    def _install(self, name: str, handler=None) -> None:
        setattr(self, name, ApiFunction(handler))

    def _get_process_times(self, handle, creation, exit_time, kernel, user) -> int:
        filetime = ctypes.cast(creation, ctypes.POINTER(wintypes.FILETIME)).contents
        filetime.dwHighDateTime = self.creation_time >> 32
        filetime.dwLowDateTime = self.creation_time & 0xFFFFFFFF
        return 1

    def _write_process_memory(
        self, handle, address, buffer, size, bytes_written
    ) -> int:
        payload = bytes(buffer.raw[:size])
        self.writes.append((int(address.value), payload))
        count = ctypes.cast(bytes_written, ctypes.POINTER(ctypes.c_size_t))
        count.contents.value = size
        return 1


class ResolverDouble(WindowsProcessMemory):
    def __init__(self, creation_time: int = 987654321) -> None:
        super().__init__()
        self.creation_time = creation_time
        self.closed_by_context = False

    def __enter__(self) -> ResolverDouble:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.closed_by_context = True

    def get_process_id(self) -> int:
        return 321

    def get_process_creation_time(self) -> int:
        return self.creation_time

    def get_eemem_base(self) -> int:
        return 0x10000000


def make_writer(monkeypatch, kernel: Kernel32Double, resolver: ResolverDouble):
    monkeypatch.setattr(eemem_resource_writer.os, "name", "nt")
    monkeypatch.setattr(
        eemem_resource_writer.ctypes,
        "WinDLL",
        lambda *args, **kwargs: kernel,
        raising=False,
    )
    return EEmemResourceWriter(lambda: resolver)


def test_float32_write_is_little_endian_at_resolved_base_plus_offset(
    monkeypatch,
) -> None:
    kernel = Kernel32Double()
    resolver = ResolverDouble()
    writer = make_writer(monkeypatch, kernel, resolver)

    with writer:
        writer.write_float32(0x0072E368, 87.5)

    assert kernel.writes == [(0x10000000 + 0x0072E368, struct.pack("<f", 87.5))]
    assert kernel.closed == [9001]
    assert resolver.closed_by_context


def test_int32_write_encodes_exactly_four_little_endian_bytes(monkeypatch) -> None:
    kernel = Kernel32Double()
    resolver = ResolverDouble()
    writer = make_writer(monkeypatch, kernel, resolver)

    with writer:
        writer.write_int32(0x00706158, 0x12345678)

    assert kernel.writes == [(0x10000000 + 0x00706158, b"\x78\x56\x34\x12")]
    assert len(kernel.writes[0][1]) == 4


@pytest.mark.parametrize("address", [-1, EE_MAIN_RAM_SIZE - 3, EE_MAIN_RAM_SIZE])
def test_rejects_out_of_bounds_address(monkeypatch, address: int) -> None:
    kernel = Kernel32Double()
    writer = make_writer(monkeypatch, kernel, ResolverDouble())

    with writer:
        with pytest.raises(ValueError):
            writer.write_int32(address, 1)

    assert kernel.writes == []


def test_rejects_invalid_types_and_resource_values(monkeypatch) -> None:
    kernel = Kernel32Double()
    writer = make_writer(monkeypatch, kernel, ResolverDouble())

    with writer:
        with pytest.raises(TypeError):
            writer.write_int32(0, True)
        with pytest.raises(ValueError):
            writer.write_float32(0, float("inf"))
        with pytest.raises(ValueError):
            writer.write_int32(0, 0x80000000)

    assert kernel.writes == []


def test_process_identity_mismatch_closes_both_handles(monkeypatch) -> None:
    kernel = Kernel32Double(creation_time=123)
    resolver = ResolverDouble(creation_time=456)
    writer = make_writer(monkeypatch, kernel, resolver)

    with pytest.raises(Exception, match="proceso cambió"):
        writer.__enter__()

    assert kernel.closed == [9001]
    assert resolver.closed_by_context
