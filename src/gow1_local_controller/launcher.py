"""Windows launcher that supervises the web backend and opens the local UI."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable
from pathlib import Path

LOCAL_URL = "http://127.0.0.1:8000"
HEALTH_URL = f"{LOCAL_URL}/api/v1/healthz"


def health_check() -> bool:
    """Return true only when the expected local API answers its health route."""
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=0.8) as response:
            status_code: int = response.status
            payload: bytes = response.read()
            return status_code == 200 and payload == b'{"status":"ok"}'
    except (OSError, TimeoutError, urllib.error.URLError):
        return False


def wait_for_backend(
    *,
    timeout_seconds: float = 30.0,
    poll_interval_seconds: float = 0.25,
    health_probe: Callable[[], bool] = health_check,
    process_poll: Callable[[], int | None] | None = None,
    monotonic: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Wait for health, stopping early if the child process exits."""
    deadline = monotonic() + timeout_seconds
    while True:
        if health_probe():
            return True
        if process_poll is not None and process_poll() is not None:
            return health_probe()
        remaining = deadline - monotonic()
        if remaining <= 0:
            return False
        sleep(min(poll_interval_seconds, remaining))


def port_is_open(host: str = "127.0.0.1", port: int = 8000) -> bool:
    """Detect a listener on the application port without binding to it."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.25)
        return probe.connect_ex((host, port)) == 0


def chrome_executable() -> str | None:
    """Find a standard Google Chrome installation on Windows."""
    located = shutil.which("chrome") or shutil.which("chrome.exe")
    if located is not None:
        return located
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        root = os.environ.get(variable)
        if root is None:
            continue
        candidate = Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def open_browser() -> bool:
    """Open Chrome in app mode, falling back to the default Windows browser."""
    executable = chrome_executable()
    if executable is not None:
        try:
            subprocess.Popen(
                [executable, f"--app={LOCAL_URL}", "--no-first-run"],
                close_fds=True,
            )
            return True
        except OSError:
            pass
    return webbrowser.open(LOCAL_URL, new=1, autoraise=True)


def show_message(message: str, *, error: bool = False) -> None:
    """Show a native Windows message, or print when no desktop is available."""
    if sys.platform == "win32":
        import ctypes

        style = 0x10 if error else 0x40
        ctypes.windll.user32.MessageBoxW(None, message, "GOW1 Local Controller", style)
        return
    print(message, file=sys.stderr if error else sys.stdout)


def run() -> int:
    """Start or reuse the local backend, then supervise it until safe shutdown."""
    package_directory = Path(__file__).resolve().parent
    static_index = package_directory / "web_static" / "index.html"
    if not static_index.is_file():
        show_message(
            "No se encontró el frontend compilado. Ejecuta `npm run build` "
            "desde la carpeta frontend y vuelve a iniciar la aplicación.",
            error=True,
        )
        return 1

    if health_check():
        if not open_browser():
            show_message(
                f"No se pudo abrir el navegador. Abre {LOCAL_URL} manualmente.",
                error=True,
            )
            return 1
        return 0

    if port_is_open():
        show_message(
            "El puerto 8000 ya está ocupado por otro servicio. Cierra ese servicio "
            "o libera el puerto y vuelve a iniciar GOW1 Local Controller.",
            error=True,
        )
        return 1

    child = subprocess.Popen(
        [sys.executable, "-m", "gow1_local_controller.web_bootstrap"],
        cwd=Path.cwd(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    if not wait_for_backend(process_poll=child.poll):
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        if health_check():
            if open_browser():
                return 0
        reason = (
            "No se pudo iniciar GOW1 Local Controller. El puerto 8000 puede estar "
            "ocupado, otra presentación puede estar abierta o faltar dependencias. "
            "Cierra la otra instancia y revisa la instalación del proyecto."
        )
        show_message(reason, error=True)
        return 1

    if not open_browser():
        show_message(
            f"El backend está activo, pero no se pudo abrir un navegador. "
            f"Abre {LOCAL_URL} manualmente.",
            error=True,
        )

    return 0 if child.wait() == 0 else 1


if __name__ == "__main__":
    raise SystemExit(run())
