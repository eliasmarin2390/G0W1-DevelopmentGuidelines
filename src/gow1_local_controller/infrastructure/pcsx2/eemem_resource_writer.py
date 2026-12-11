"""Typed write-only adapter for dynamically resolved PCSX2 EEmem."""

from __future__ import annotations

import ctypes
import math
import os
import struct
from ctypes import wintypes
from types import TracebackType

from gow1_local_controller.application.ports.game_resource_reader import (
    EE_MAIN_RAM_SIZE,
    GameMemoryReadError,
)
from gow1_local_controller.infrastructure.pcsx2.windows_process_memory import (
    _PROCESS_QUERY_INFORMATION,
    _PROCESS_VM_OPERATION,
    _PROCESS_VM_WRITE,
    WindowsProcessMemory,
    _process_creation_time,
)

_MAX_FLOAT_RESOURCE = 1_000_000.0


class EEmemResourceWriter:
    """Open short-lived paired handles and expose writes only, never reads."""

    def __init__(
        self,
        resolver_factory: type[WindowsProcessMemory] = WindowsProcessMemory,
    ) -> None:
        self._resolver_factory = resolver_factory
        self._resolver: WindowsProcessMemory | None = None
        self._kernel32: ctypes.CDLL | None = None
        self._handle: int | None = None
        self._eemem_base: int | None = None

    def __enter__(self) -> EEmemResourceWriter:
        """Resolve EEmem through the read-only adapter and open its same process."""
        if os.name != "nt":
            raise GameMemoryReadError("La escritura directa requiere Windows.")
        resolver = self._resolver_factory()
        resolver.__enter__()
        self._resolver = resolver
        try:
            process_id = resolver.get_process_id()
            creation_time = resolver.get_process_creation_time()
            self._eemem_base = resolver.get_eemem_base()
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            WindowsProcessMemory._configure_api(kernel32)
            kernel32.WriteProcessMemory.argtypes = [
                wintypes.HANDLE,
                wintypes.LPVOID,
                wintypes.LPCVOID,
                ctypes.c_size_t,
                ctypes.POINTER(ctypes.c_size_t),
            ]
            kernel32.WriteProcessMemory.restype = wintypes.BOOL
            handle = kernel32.OpenProcess(
                _PROCESS_QUERY_INFORMATION | _PROCESS_VM_OPERATION | _PROCESS_VM_WRITE,
                False,
                process_id,
            )
            if not handle:
                error = ctypes.get_last_error()
                raise GameMemoryReadError(
                    "No se pudo abrir PCSX2 con permisos de escritura "
                    f"(Windows error {error})."
                )
            self._handle = int(handle)
            self._kernel32 = kernel32
            if _process_creation_time(kernel32, self._handle) != creation_time:
                raise GameMemoryReadError(
                    "El proceso cambió durante la apertura; escritura cancelada."
                )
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
        """Release both handles and preserve an error from the write operation."""
        try:
            self.close()
        except GameMemoryReadError:
            if exc_type is None:
                raise

    def write_float32(self, address: int, value: float) -> None:
        """Write one finite, nonnegative resource value as Float32."""
        if isinstance(value, bool) or not isinstance(value, (float, int)):
            raise TypeError("value debe ser numérico")
        numeric_value = float(value)
        if (
            not math.isfinite(numeric_value)
            or not 0 <= numeric_value <= _MAX_FLOAT_RESOURCE
        ):
            raise ValueError("El Float32 está fuera de los límites permitidos.")
        self._write(address, struct.pack("<f", numeric_value))

    def write_int32(self, address: int, value: int) -> None:
        """Write one signed Int32 after strict type and range checks."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError("value debe ser un entero")
        if not 0 <= value <= 0x7FFFFFFF:
            raise ValueError("El Int32 está fuera de los límites permitidos.")
        self._write(address, struct.pack("<i", value))

    def close(self) -> None:
        """Close the writable handle and its independent read-only resolver."""
        failure: GameMemoryReadError | None = None
        handle = self._handle
        kernel32 = self._kernel32
        self._handle = None
        self._kernel32 = None
        self._eemem_base = None
        if handle is not None and kernel32 is not None:
            if not kernel32.CloseHandle(handle):
                error = ctypes.get_last_error()
                failure = GameMemoryReadError(
                    f"No se pudo cerrar el handle de escritura (Windows error {error})."
                )
        resolver = self._resolver
        self._resolver = None
        if resolver is not None:
            try:
                resolver.__exit__(None, None, None)
            except GameMemoryReadError as exc:
                if failure is None:
                    failure = exc
        if failure is not None:
            raise failure

    def _write(self, address: int, payload: bytes) -> None:
        if isinstance(address, bool) or not isinstance(address, int):
            raise TypeError("address debe ser un entero")
        if address < 0 or address + len(payload) > EE_MAIN_RAM_SIZE:
            raise ValueError("La dirección excede los 32 MiB de EE RAM.")
        if self._handle is None or self._kernel32 is None or self._eemem_base is None:
            raise GameMemoryReadError("La sesión EEmem de escritura no está abierta.")
        remote_address = self._eemem_base + address
        buffer = ctypes.create_string_buffer(payload, len(payload))
        bytes_written = ctypes.c_size_t()
        success = self._kernel32.WriteProcessMemory(
            self._handle,
            ctypes.c_void_p(remote_address),
            buffer,
            len(payload),
            ctypes.byref(bytes_written),
        )
        if not success or bytes_written.value != len(payload):
            error = ctypes.get_last_error()
            raise GameMemoryReadError(
                f"WriteProcessMemory no pudo escribir {len(payload)} bytes "
                f"en 0x{remote_address:X} (Windows error {error})."
            )
