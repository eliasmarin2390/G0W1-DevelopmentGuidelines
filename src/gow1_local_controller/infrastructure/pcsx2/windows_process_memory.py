"""Read-only Windows process access and dynamic PCSX2 EEmem resolution."""

from __future__ import annotations

import ctypes
import os
import struct
from ctypes import wintypes
from dataclasses import dataclass
from types import TracebackType

from gow1_local_controller.application.ports.game_resource_reader import (
    EE_MAIN_RAM_SIZE,
    GameMemoryReadError,
)

_PROCESS_QUERY_INFORMATION = 0x0400
_PROCESS_VM_READ = 0x0010
_TH32CS_SNAPPROCESS = 0x00000002
_TH32CS_SNAPMODULE = 0x00000008
_TH32CS_SNAPMODULE32 = 0x00000010
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_MAX_EXPORT_DIRECTORY_SIZE = 2_000_000
_PROCESS_VM_WRITE = 0x0020
_PROCESS_VM_OPERATION = 0x0008


def _process_creation_time(kernel32: ctypes.CDLL, handle: int) -> int:
    creation = wintypes.FILETIME()
    exit_time = wintypes.FILETIME()
    kernel_time = wintypes.FILETIME()
    user_time = wintypes.FILETIME()
    if not kernel32.GetProcessTimes(
        handle,
        ctypes.byref(creation),
        ctypes.byref(exit_time),
        ctypes.byref(kernel_time),
        ctypes.byref(user_time),
    ):
        error = ctypes.get_last_error()
        raise GameMemoryReadError(
            f"No se pudo verificar la identidad del proceso (Windows error {error})."
        )
    return (int(creation.dwHighDateTime) << 32) | int(creation.dwLowDateTime)


class _ProcessEntry32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


class _ModuleEntry32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("th32ModuleID", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("GlblcntUsage", wintypes.DWORD),
        ("ProccntUsage", wintypes.DWORD),
        ("modBaseAddr", ctypes.c_void_p),
        ("modBaseSize", wintypes.DWORD),
        ("hModule", ctypes.c_void_p),
        ("szModule", wintypes.WCHAR * 256),
        ("szExePath", wintypes.WCHAR * 260),
    ]


@dataclass(frozen=True, slots=True)
class _Module:
    """Base address and image size of one remote PE module."""

    name: str
    base: int
    size: int


class WindowsProcessMemory:
    """Open one PCSX2 process with query/read access and resolve its EEmem."""

    def __init__(self) -> None:
        self._kernel32: ctypes.CDLL | None = None
        self._handle: int | None = None
        self._eemem_base: int | None = None
        self._process_id: int | None = None

    def is_running(self) -> bool:
        """Check PCSX2 presence without opening process memory."""
        return self.is_pcsx2_running()

    @staticmethod
    def is_pcsx2_running() -> bool:
        """Check process presence without opening its memory or resolving EEmem."""
        if os.name != "nt":
            raise GameMemoryReadError("La detección directa requiere Windows.")
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        WindowsProcessMemory._configure_api(kernel32)
        probe = WindowsProcessMemory()
        probe._kernel32 = kernel32
        return bool(probe._find_pcsx2_processes())

    def __enter__(self) -> WindowsProcessMemory:
        """Find a unique PCSX2 process and resolve its exported EEmem pointer."""
        if os.name != "nt":
            raise GameMemoryReadError("La lectura directa requiere Windows.")

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._configure_api(kernel32)
        self._kernel32 = kernel32

        pids = self._find_pcsx2_processes()
        if not pids:
            raise GameMemoryReadError("No se encontró el proceso de PCSX2.")
        if len(pids) != 1:
            raise GameMemoryReadError(
                "Hay varias instancias de PCSX2; no se elegirá una al azar."
            )

        handle = kernel32.OpenProcess(
            _PROCESS_QUERY_INFORMATION | _PROCESS_VM_READ, False, pids[0]
        )
        if not handle:
            error = ctypes.get_last_error()
            raise GameMemoryReadError(
                f"No se pudo abrir PCSX2 para lectura (Windows error {error})."
            )
        self._handle = int(handle)
        self._process_id = pids[0]

        try:
            module = self._find_main_module(pids[0])
            self._eemem_base = self._resolve_eemem(module)
        except BaseException:
            try:
                self.close()
            except Exception:
                pass
            raise
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the handle and preserve any error from the context body."""
        try:
            self.close()
        except GameMemoryReadError:
            if exc_type is None:
                raise

    def get_eemem_base(self) -> int:
        """Return the dynamically resolved EE RAM base pointer."""
        if self._eemem_base is None:
            raise GameMemoryReadError("La sesión de memoria no está abierta.")
        return self._eemem_base

    def get_process_id(self) -> int:
        """Return the PID held by this open read session."""
        if self._handle is None or self._process_id is None:
            raise GameMemoryReadError("La sesión de memoria no está abierta.")
        return self._process_id

    def get_process_creation_time(self) -> int:
        """Return a stable identity token for this process handle."""
        if self._handle is None or self._kernel32 is None:
            raise GameMemoryReadError("La sesión de memoria no está abierta.")
        return _process_creation_time(self._kernel32, self._handle)

    def read_bytes(self, address: int, size: int) -> bytes:
        """Read exactly ``size`` bytes from the remote process."""
        if self._handle is None or self._kernel32 is None:
            raise GameMemoryReadError("La sesión de memoria no está abierta.")
        if isinstance(address, bool) or not isinstance(address, int):
            raise TypeError("address debe ser un entero")
        if isinstance(size, bool) or not isinstance(size, int):
            raise TypeError("size debe ser un entero")
        if address <= 0 or size <= 0:
            raise ValueError("address y size deben ser positivos")

        buffer = ctypes.create_string_buffer(size)
        bytes_read = ctypes.c_size_t()
        success = self._kernel32.ReadProcessMemory(
            self._handle,
            ctypes.c_void_p(address),
            buffer,
            size,
            ctypes.byref(bytes_read),
        )
        if not success or bytes_read.value != size:
            error = ctypes.get_last_error()
            raise GameMemoryReadError(
                f"ReadProcessMemory no pudo leer {size} bytes en 0x{address:X} "
                f"(Windows error {error})."
            )
        return buffer.raw[:size]

    def read_eemem(self, offset: int, size: int) -> bytes:
        """Read bytes at a validated offset relative to EEmem."""
        if isinstance(offset, bool) or not isinstance(offset, int):
            raise TypeError("offset debe ser un entero")
        if isinstance(size, bool) or not isinstance(size, int):
            raise TypeError("size debe ser un entero")
        if offset < 0 or size <= 0 or offset + size > EE_MAIN_RAM_SIZE:
            raise ValueError("La lectura excede los 32 MiB de EE RAM.")
        return self.read_bytes(self.get_eemem_base() + offset, size)

    def close(self) -> None:
        """Release the process handle if it was opened."""
        handle = self._handle
        self._handle = None
        self._eemem_base = None
        self._process_id = None
        if handle is not None and self._kernel32 is not None:
            if not self._kernel32.CloseHandle(handle):
                error = ctypes.get_last_error()
                raise GameMemoryReadError(
                    f"No se pudo cerrar el handle de PCSX2 (Windows error {error})."
                )

    @staticmethod
    def _configure_api(kernel32: ctypes.CDLL) -> None:
        """Set Win32 function signatures so handles and addresses stay pointer-sized."""
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.Process32FirstW.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_ProcessEntry32W),
        ]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_ProcessEntry32W),
        ]
        kernel32.Process32NextW.restype = wintypes.BOOL
        kernel32.Module32FirstW.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_ModuleEntry32W),
        ]
        kernel32.Module32FirstW.restype = wintypes.BOOL
        kernel32.Module32NextW.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_ModuleEntry32W),
        ]
        kernel32.Module32NextW.restype = wintypes.BOOL
        kernel32.OpenProcess.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.ReadProcessMemory.argtypes = [
            wintypes.HANDLE,
            wintypes.LPCVOID,
            wintypes.LPVOID,
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_size_t),
        ]
        kernel32.ReadProcessMemory.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.GetProcessTimes.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
        ]
        kernel32.GetProcessTimes.restype = wintypes.BOOL

    def _find_pcsx2_processes(self) -> list[int]:
        """Find process IDs by executable name without relying on a fixed PID."""
        kernel32 = self._require_api()
        snapshot = kernel32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
        self._check_snapshot(snapshot)
        pids: list[int] = []
        try:
            entry = _ProcessEntry32W()
            entry.dwSize = ctypes.sizeof(entry)
            found = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
            while found:
                if entry.szExeFile.casefold() in {"pcsx2-qt.exe", "pcsx2.exe"}:
                    pids.append(int(entry.th32ProcessID))
                found = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snapshot)
        return pids

    def _find_main_module(self, process_id: int) -> _Module:
        """Find the executable module for the selected PCSX2 process."""
        kernel32 = self._require_api()
        snapshot = kernel32.CreateToolhelp32Snapshot(
            _TH32CS_SNAPMODULE | _TH32CS_SNAPMODULE32, process_id
        )
        self._check_snapshot(snapshot)
        modules: list[_Module] = []
        try:
            entry = _ModuleEntry32W()
            entry.dwSize = ctypes.sizeof(entry)
            found = kernel32.Module32FirstW(snapshot, ctypes.byref(entry))
            while found:
                base = int(entry.modBaseAddr or 0)
                if base:
                    modules.append(
                        _Module(entry.szModule, base, int(entry.modBaseSize))
                    )
                found = kernel32.Module32NextW(snapshot, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snapshot)

        for module in modules:
            if module.name.casefold() in {"pcsx2-qt.exe", "pcsx2.exe"}:
                return module
        raise GameMemoryReadError("No se encontró el módulo ejecutable de PCSX2.")

    def _resolve_eemem(self, module: _Module) -> int:
        """Resolve the exported EEmem global from the remote PE export table."""
        dos_header = self.read_bytes(module.base, 64)
        if dos_header[:2] != b"MZ":
            raise GameMemoryReadError(
                "El módulo PCSX2 no tiene una cabecera PE válida."
            )
        pe_offset = int.from_bytes(dos_header[0x3C:0x40], "little")
        if pe_offset <= 0 or pe_offset + 24 > module.size:
            raise GameMemoryReadError("La cabecera PE de PCSX2 está fuera de límites.")

        coff = self.read_bytes(module.base + pe_offset, 24)
        if coff[:4] != b"PE\0\0":
            raise GameMemoryReadError("La firma PE del módulo PCSX2 no es válida.")
        optional_size = int.from_bytes(coff[20:22], "little")
        if not 112 <= optional_size <= 4096:
            raise GameMemoryReadError("La cabecera opcional PE tiene tamaño inválido.")
        optional = self.read_bytes(module.base + pe_offset + 24, optional_size)
        magic = int.from_bytes(optional[:2], "little")
        if magic == 0x20B:
            data_directory_offset = 112
            pointer_size = 8
        elif magic == 0x10B:
            data_directory_offset = 96
            pointer_size = 4
        else:
            raise GameMemoryReadError("PCSX2 usa un formato PE no compatible.")

        export_rva = int.from_bytes(
            optional[data_directory_offset : data_directory_offset + 4], "little"
        )
        export_size = int.from_bytes(
            optional[data_directory_offset + 4 : data_directory_offset + 8], "little"
        )
        if (
            export_rva <= 0
            or export_size < 40
            or export_size > _MAX_EXPORT_DIRECTORY_SIZE
            or export_rva + export_size > module.size
        ):
            raise GameMemoryReadError("PCSX2 no expone una tabla PE de exports válida.")

        exports = self.read_bytes(module.base + export_rva, export_size)
        number_of_names = self._export_u32(exports, 24)
        functions_rva = self._export_u32(exports, 28)
        names_rva = self._export_u32(exports, 32)
        ordinals_rva = self._export_u32(exports, 36)
        if number_of_names > 100_000:
            raise GameMemoryReadError("La tabla de exports de PCSX2 es inválida.")

        for index in range(number_of_names):
            name_rva = self._export_array_value(
                exports, export_rva, names_rva + index * 4, 4
            )
            name = self._export_string(exports, export_rva, name_rva)
            if name not in {b"EEmem", b"_EEmem"}:
                continue
            ordinal = self._export_array_value(
                exports, export_rva, ordinals_rva + index * 2, 2
            )
            function_rva = self._export_array_value(
                exports, export_rva, functions_rva + ordinal * 4, 4
            )
            if not 0 < function_rva < module.size:
                break
            if export_rva <= function_rva < export_rva + export_size:
                raise GameMemoryReadError("EEmem se resolvió como un export reenviado.")
            pointer = int.from_bytes(
                self.read_bytes(module.base + function_rva, pointer_size), "little"
            )
            if pointer < 0x10000 or pointer + EE_MAIN_RAM_SIZE >= 1 << (
                pointer_size * 8
            ):
                raise GameMemoryReadError("El puntero EEmem no es válido.")
            return pointer

        raise GameMemoryReadError(
            "El símbolo exportado EEmem no existe en esta versión de PCSX2."
        )

    @staticmethod
    def _export_u32(exports: bytes, field_offset: int) -> int:
        """Read one DWORD from the export directory."""
        start = field_offset
        if start < 0 or start + 4 > len(exports):
            raise GameMemoryReadError("La tabla de exports de PCSX2 está truncada.")
        return int(struct.unpack_from("<I", exports, start)[0])

    @staticmethod
    def _export_array_value(
        exports: bytes, export_rva: int, value_rva: int, width: int
    ) -> int:
        """Read an export table entry addressed by RVA."""
        start = value_rva - export_rva
        if start < 0 or start + width > len(exports):
            raise GameMemoryReadError("Una tabla de exports excede sus límites.")
        return int.from_bytes(exports[start : start + width], "little")

    @staticmethod
    def _export_string(exports: bytes, export_rva: int, string_rva: int) -> bytes:
        """Read a bounded NUL-terminated export name."""
        start = string_rva - export_rva
        if start < 0 or start >= len(exports):
            raise GameMemoryReadError("Un nombre de export excede sus límites.")
        end = exports.find(b"\0", start, min(start + 257, len(exports)))
        if end < 0:
            raise GameMemoryReadError("Un nombre de export no termina correctamente.")
        return exports[start:end]

    @staticmethod
    def _check_snapshot(snapshot: int | None) -> None:
        """Reject invalid Toolhelp snapshot handles."""
        if not snapshot or snapshot == _INVALID_HANDLE_VALUE:
            error = ctypes.get_last_error()
            raise GameMemoryReadError(
                f"No se pudo enumerar PCSX2 (Windows error {error})."
            )

    def _require_api(self) -> ctypes.CDLL:
        if self._kernel32 is None:
            raise GameMemoryReadError("La API de Windows no está inicializada.")
        return self._kernel32
