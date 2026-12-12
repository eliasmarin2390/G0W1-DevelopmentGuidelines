"""Start the loopback-only FastAPI presentation with Uvicorn."""

from pathlib import Path

import uvicorn
from fastapi import FastAPI

from gow1_local_controller.application.config import RESOURCE_SCAN_INTERVAL_MS
from gow1_local_controller.composition import build_controller_services
from gow1_local_controller.infrastructure.local_instance_lock import (
    ControllerInstanceLock,
)
from gow1_local_controller.presentation.web.app import create_app
from gow1_local_controller.presentation.web.runtime import WebController


def run() -> None:
    """Run the local API server and serve the compiled React frontend."""
    static_directory = Path(__file__).resolve().parent / "web_static"
    if not (static_directory / "index.html").is_file():
        raise RuntimeError(
            "No se encontró el frontend compilado. Ejecuta `npm run build` "
            "dentro de frontend antes de iniciar la aplicación."
        )
    with ControllerInstanceLock():
        services = build_controller_services()
        controller = WebController(
            services.create_worker(), interval_ms=RESOURCE_SCAN_INTERVAL_MS
        )
        server: uvicorn.Server | None = None

        def request_shutdown() -> None:
            if server is not None:
                server.should_exit = True

        server = create_server(
            create_app(controller, shutdown_callback=request_shutdown)
        )
        server.run()


def create_server(app: FastAPI) -> uvicorn.Server:
    """Build the production server with a loopback-only bind address."""
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=8000,
        ws="auto",
        log_level="info",
        access_log=False,
    )
    return uvicorn.Server(config)


if __name__ == "__main__":
    run()
