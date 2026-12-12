"""Windows named mutex shared by the desktop and web entry points."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from types import TracebackType

_WAIT_OBJECT_0 = 0
_WAIT_ABANDONED = 0x80
_WAIT_TIMEOUT = 0x102
_MUTEX_NAME = "Local\\GOW1LocalController"


class ControllerInstanceLock:
    """Prevent desktop and web processes from scanning PCSX2 concurrently."""

    def __init__(self) -> None:
        self._kernel32: ctypes.CDLL | None = None
        self._handle: int | None = None

    def __enter__(self) -> ControllerInstanceLock:
        if self._handle is not None:
            raise RuntimeError("Este bloqueo ya está adquirido en esta instancia.")

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._configure_api(kernel32)
        handle = kernel32.CreateMutexW(None, False, _MUTEX_NAME)
        if not handle:
            error = ctypes.get_last_error()
            raise OSError(
                error, "No se pudo crear el bloqueo de GOW1 Local Controller."
            )

        wait_result = kernel32.WaitForSingleObject(handle, 0)
        if wait_result not in {_WAIT_OBJECT_0, _WAIT_ABANDONED}:
            kernel32.CloseHandle(handle)
            if wait_result == _WAIT_TIMEOUT:
                raise RuntimeError(
                    "GOW1 Local Controller ya está abierto. Cierra la otra ventana "
                    "antes de iniciar esta presentación."
                )
            error = ctypes.get_last_error()
            raise OSError(error, "No se pudo adquirir el bloqueo de la aplicación.")

        self._kernel32 = kernel32
        self._handle = int(handle)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        kernel32 = self._kernel32
        handle = self._handle
        self._kernel32 = None
        self._handle = None
        if kernel32 is not None and handle is not None:
            try:
                if not kernel32.ReleaseMutex(handle):
                    error = ctypes.get_last_error()
                    raise OSError(
                        error, "No se pudo liberar el bloqueo de la aplicación."
                    )
            finally:
                kernel32.CloseHandle(handle)

    @staticmethod
    def _configure_api(kernel32: ctypes.CDLL) -> None:
        kernel32.CreateMutexW.argtypes = [
            wintypes.LPVOID,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        ]
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.ReleaseMutex.argtypes = [wintypes.HANDLE]
        kernel32.ReleaseMutex.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
