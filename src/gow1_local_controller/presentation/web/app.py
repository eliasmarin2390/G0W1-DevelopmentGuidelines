"""FastAPI endpoints for the loopback-only controller backend."""

from __future__ import annotations

import asyncio
import secrets
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, AsyncIterator, Literal

from fastapi import (
    Body,
    FastAPI,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, ConfigDict, Field
from starlette.staticfiles import StaticFiles

from gow1_local_controller.presentation.web.runtime import (
    ControllerSnapshot,
    ResourceSnapshot,
    WebController,
)

LOCAL_ORIGIN = "http://127.0.0.1:8000"
LOCAL_HOST = "127.0.0.1:8000"
_MAX_INT32 = 0x7FFFFFFF
_STATIC_DIRECTORY = Path(__file__).resolve().parents[2] / "web_static"


class ConfirmedWrite(BaseModel):
    """Explicit confirmation required before a write can enter the worker."""

    model_config = ConfigDict(extra="forbid")

    confirmed: Literal[True]


class AddOrbsRequest(ConfirmedWrite):
    """Confirmed positive count of red orbs to add."""

    amount: int = Field(strict=True, gt=0, le=_MAX_INT32)


class DiagnosticRequest(BaseModel):
    """Read-only diagnostic request using user-supplied EE offsets."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=100)
    addresses: list[int] = Field(min_length=1, max_length=128)


def create_app(
    controller: WebController,
    *,
    allowed_origin: str = LOCAL_ORIGIN,
    allowed_host: str = LOCAL_HOST,
    shutdown_callback: Callable[[], None] | None = None,
    static_directory: Path | None = None,
) -> FastAPI:
    """Create the HTTP and WebSocket presentation around one shared worker."""
    token = secrets.token_urlsafe(32)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        await controller.start()
        try:
            yield
        finally:
            await controller.close()

    app = FastAPI(
        title="GOW1 Local Controller",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )

    def require_host(request: Request) -> None:
        host = request.headers.get("host", "")
        if host.casefold() != allowed_host.casefold():
            raise HTTPException(status_code=403, detail="Host local no permitido.")

    def authorize_mutation(request: Request) -> None:
        require_host(request)
        if request.headers.get("origin") != allowed_origin:
            raise HTTPException(status_code=403, detail="Origen local no permitido.")
        supplied_token = request.headers.get("x-gow1-local-token", "")
        if not secrets.compare_digest(supplied_token, token):
            raise HTTPException(status_code=403, detail="Token local no válido.")

    def accepted(request_id: str | None) -> dict[str, object]:
        if request_id is None:
            raise HTTPException(status_code=503, detail="El worker no está disponible.")
        return {"accepted": True, "operation_id": request_id}

    @app.get("/api/v1/healthz")
    async def healthz(request: Request) -> dict[str, str]:
        require_host(request)
        return {"status": "ok"}

    @app.get("/api/v1/session")
    @app.post("/api/v1/session")
    async def session(request: Request) -> dict[str, str]:
        require_host(request)
        if request.headers.get("origin") != allowed_origin:
            raise HTTPException(status_code=403, detail="Origen local no permitido.")
        return {"token": token}

    @app.get("/api/v1/status")
    async def status(request: Request) -> ControllerSnapshot:
        require_host(request)
        return controller.snapshot()

    @app.get("/api/v1/resources")
    async def resources(request: Request) -> ResourceSnapshot:
        require_host(request)
        snapshot = controller.snapshot()
        return snapshot["resources"]

    @app.post("/api/v1/refresh", status_code=202)
    async def refresh(request: Request) -> dict[str, object]:
        authorize_mutation(request)
        return accepted(controller.refresh_once())

    @app.post("/api/v1/scan/start")
    async def start_scan(request: Request) -> ControllerSnapshot:
        authorize_mutation(request)
        return controller.start_scanning()

    @app.post("/api/v1/scan/pause")
    async def pause_scan(request: Request) -> ControllerSnapshot:
        authorize_mutation(request)
        return controller.pause_scanning()

    @app.post("/api/v1/resources/health/restore", status_code=202)
    async def restore_health(
        request: Request,
        _confirmation: Annotated[ConfirmedWrite, Body()],
    ) -> dict[str, object]:
        authorize_mutation(request)
        return accepted(controller.restore_health())

    @app.post("/api/v1/resources/orbs/add", status_code=202)
    async def add_orbs(
        request: Request,
        payload: Annotated[AddOrbsRequest, Body()],
    ) -> dict[str, object]:
        authorize_mutation(request)
        return accepted(controller.add_red_orbs(payload.amount))

    @app.post("/api/v1/resources/magic/restore", status_code=202)
    async def restore_magic(
        request: Request,
        _confirmation: Annotated[ConfirmedWrite, Body()],
    ) -> dict[str, object]:
        authorize_mutation(request)
        return accepted(controller.restore_magic())

    @app.post("/api/v1/resources/rage/restore", status_code=202)
    async def restore_rage(
        request: Request,
        _confirmation: Annotated[ConfirmedWrite, Body()],
    ) -> dict[str, object]:
        authorize_mutation(request)
        return accepted(controller.restore_rage())

    @app.post("/api/v1/diagnostics/captures", status_code=202)
    async def capture_diagnostic(
        request: Request,
        payload: Annotated[DiagnosticRequest, Body()],
    ) -> dict[str, object]:
        authorize_mutation(request)
        request_id = controller.diagnose_memory(payload.label, tuple(payload.addresses))
        return accepted(request_id)

    @app.get("/api/v1/diagnostics/captures/{operation_id}")
    async def diagnostic_result(
        request: Request, operation_id: str
    ) -> dict[str, object]:
        require_host(request)
        operation = controller.operation(operation_id)
        if operation is None or operation.get("kind") != "diagnostic":
            raise HTTPException(status_code=404, detail="No existe esa captura.")
        return operation

    @app.get("/api/v1/operations/{operation_id}")
    async def operation_result(
        request: Request, operation_id: str
    ) -> dict[str, object]:
        require_host(request)
        operation = controller.operation(operation_id)
        if operation is None:
            raise HTTPException(status_code=404, detail="No existe esa operación.")
        return operation

    @app.post("/api/v1/shutdown", status_code=202)
    async def shutdown(request: Request) -> dict[str, bool]:
        authorize_mutation(request)
        if shutdown_callback is None:
            raise HTTPException(
                status_code=503, detail="El apagado no está configurado."
            )
        asyncio.get_running_loop().call_soon(shutdown_callback)
        return {"accepted": True}

    @app.websocket("/api/v1/events")
    async def events(websocket: WebSocket) -> None:
        if websocket.headers.get("host", "").casefold() != allowed_host.casefold():
            await websocket.close(code=4403, reason="Host local no permitido.")
            return
        if websocket.headers.get("origin") != allowed_origin:
            await websocket.close(code=4403, reason="Origen local no permitido.")
            return

        await websocket.accept()
        try:
            credentials = await asyncio.wait_for(websocket.receive_json(), timeout=5)
        except (TimeoutError, WebSocketDisconnect):
            await websocket.close(code=4401, reason="Falta autenticación local.")
            return
        if (
            not isinstance(credentials, dict)
            or not isinstance(credentials.get("token"), str)
            or not secrets.compare_digest(credentials["token"], token)
        ):
            await websocket.close(code=4403, reason="Token local no válido.")
            return

        subscriber = controller.subscribe()
        try:
            await websocket.send_json(
                {"type": "state_snapshot", "state": controller.snapshot()}
            )
            while True:
                await websocket.send_json(await subscriber.get())
        except WebSocketDisconnect:
            pass
        finally:
            controller.unsubscribe(subscriber)

    frontend_directory = static_directory or _STATIC_DIRECTORY
    if frontend_directory.is_dir():
        app.mount(
            "/",
            StaticFiles(directory=str(frontend_directory), html=True),
            name="frontend",
        )

    return app
