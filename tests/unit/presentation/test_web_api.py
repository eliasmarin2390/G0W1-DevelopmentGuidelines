from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gow1_local_controller.application.models.dashboard_refresh import (
    DashboardReadState,
    DashboardRefreshResult,
)
from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.application.models.game_resources import GameResources
from gow1_local_controller.application.models.memory_diagnostic import (
    MemoryCandidateReading,
    MemoryDiagnosticResult,
)
from gow1_local_controller.application.models.resource_write import (
    ResourceWriteAction,
    ResourceWriteResult,
)
from gow1_local_controller.application.services.refresh_worker import RefreshWorker
from gow1_local_controller.presentation.web.app import (
    _STATIC_DIRECTORY,
    create_app,
)
from gow1_local_controller.presentation.web.runtime import WebController
from gow1_local_controller.web_bootstrap import create_server

_TEST_HEADERS = {"Host": "testserver", "Origin": "http://testserver"}


class RefreshDouble:
    def __init__(self) -> None:
        self.called = threading.Event()

    def execute(self, is_cancelled: Callable[[], bool]) -> DashboardRefreshResult:
        self.called.set()
        return DashboardRefreshResult(
            DashboardReadState.READ_OK,
            EmulatorSnapshot(
                "PCSX2 test",
                EmulatorRunState.RUNNING,
                "God of War",
                "SCUS-97399",
                "8D6A1BFC",
            ),
            GameResources(175.0, 175.0, 100.0, 100.0, 1234, "8D6A1BFC"),
            "Recursos leídos y validados.",
        )


class WriteDouble:
    def __init__(self) -> None:
        self.actions: list[tuple[ResourceWriteAction, int | None]] = []
        self.called = threading.Event()

    def execute(
        self,
        action: ResourceWriteAction,
        amount: int | None,
        is_cancelled: Callable[[], bool],
    ) -> ResourceWriteResult:
        self.actions.append((action, amount))
        self.called.set()
        return ResourceWriteResult(action, True, "Escritura verificada.", 100.0)


class DiagnosticDouble:
    def execute(
        self,
        label: str,
        addresses: tuple[int, ...],
        is_cancelled: Callable[[], bool],
    ) -> MemoryDiagnosticResult:
        return MemoryDiagnosticResult(
            label,
            "8D6A1BFC",
            tuple(MemoryCandidateReading(address, 12.5) for address in addresses),
            "Captura completa.",
        )


def create_test_application(
    shutdown_callback: Callable[[], None] | None = None,
    static_directory: Path | None = None,
) -> tuple[TestClient, RefreshDouble, WriteDouble]:
    refresh = RefreshDouble()
    writer = WriteDouble()
    worker = RefreshWorker(
        refresh,
        writer,
        DiagnosticDouble(),
        interval_ms=10_000,
    )
    controller = WebController(worker, interval_ms=10_000)
    app = create_app(
        controller,
        shutdown_callback=shutdown_callback,
        allowed_host="testserver",
        allowed_origin="http://testserver",
        static_directory=static_directory,
    )
    return TestClient(app), refresh, writer


def authorized_headers(client: TestClient) -> dict[str, str]:
    headers = {"Host": "testserver", "Origin": "http://testserver"}
    response = client.post("/api/v1/session", headers=headers)
    assert response.status_code == 200
    headers["X-GOW1-Local-Token"] = response.json()["token"]
    return headers


def test_session_can_be_requested_by_origin_checked_post() -> None:
    client, _refresh, _writer = create_test_application()
    with client:
        missing_get_origin = client.get(
            "/api/v1/session", headers={"Host": "testserver"}
        )
        missing_origin = client.post("/api/v1/session", headers={"Host": "testserver"})
        wrong_origin = client.post(
            "/api/v1/session",
            headers={"Host": "testserver", "Origin": "http://localhost:8000"},
        )
        accepted = client.post(
            "/api/v1/session",
            headers={"Host": "testserver", "Origin": "http://testserver"},
        )
        refresh = client.post(
            "/api/v1/refresh",
            headers={
                "Host": "testserver",
                "Origin": "http://testserver",
                "X-GOW1-Local-Token": accepted.json()["token"],
            },
        )
    assert missing_get_origin.status_code == 403
    assert missing_origin.status_code == 403
    assert wrong_origin.status_code == 403
    assert accepted.status_code == 200
    assert isinstance(accepted.json()["token"], str)
    assert refresh.status_code == 202


def wait_for_operation(client: TestClient, operation_id: str) -> dict[str, object]:
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        response = client.get(
            f"/api/v1/operations/{operation_id}",
            headers={"Host": "testserver"},
        )
        if response.status_code == 200 and response.json()["status"] == "completed":
            return response.json()
        time.sleep(0.01)
    raise AssertionError("La operación no terminó dentro del plazo de la prueba.")


def test_status_and_resources_are_served_from_worker_results() -> None:
    client, refresh, _writer = create_test_application()
    with client:
        assert refresh.called.wait(timeout=1)
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            response = client.get(
                "/api/v1/status",
                headers={"Host": "testserver", "Origin": "http://testserver"},
            )
            if response.json()["read_state"] == "read_ok":
                break
            time.sleep(0.01)

        assert response.status_code == 200
        state = response.json()
        assert state["connected"] is True
        assert state["emulator"]["game_crc"] == "8D6A1BFC"
        assert state["resources"]["health_current"] == 175.0
        assert state["resources"]["magic"] == 100.0
        assert (
            client.get("/api/v1/resources", headers=_TEST_HEADERS).json()["red_orbs"]
            == 1234
        )


def test_write_requires_same_origin_token_and_explicit_confirmation() -> None:
    client, _refresh, writer = create_test_application()
    with client:
        no_origin = client.post(
            "/api/v1/resources/health/restore",
            headers={"Host": "testserver", "X-GOW1-Local-Token": "wrong"},
            json={"confirmed": True},
        )
        assert no_origin.status_code == 403

        headers = authorized_headers(client)
        missing_confirmation = client.post(
            "/api/v1/resources/health/restore",
            headers=headers,
            json={"confirmed": False},
        )
        assert missing_confirmation.status_code == 422
        assert writer.actions == []

        wrong_origin = dict(headers, Origin="http://attacker.invalid")
        rejected = client.post(
            "/api/v1/resources/health/restore",
            headers=wrong_origin,
            json={"confirmed": True},
        )
        assert rejected.status_code == 403
        assert writer.actions == []


def test_confirmed_write_is_queued_and_result_is_correlated() -> None:
    client, _refresh, writer = create_test_application()
    with client:
        headers = authorized_headers(client)
        response = client.post(
            "/api/v1/resources/orbs/add",
            headers=headers,
            json={"confirmed": True, "amount": 250},
        )
        assert response.status_code == 202
        operation_id = response.json()["operation_id"]
        result = wait_for_operation(client, operation_id)
        assert writer.called.wait(timeout=1)
        assert writer.actions == [(ResourceWriteAction.ADD_RED_ORBS, 250)]
        assert result["result"]["success"] is True
        assert result["result"]["message"] == "Escritura verificada."


def test_manual_refresh_requires_issued_token_and_queues_request() -> None:
    client, _refresh, _writer = create_test_application()
    with client:
        rejected = client.post(
            "/api/v1/refresh",
            headers={"Host": "testserver", "Origin": "http://testserver"},
        )
        assert rejected.status_code == 403
        assert rejected.json()["detail"] == "Token local no válido."

        response = client.post("/api/v1/refresh", headers=authorized_headers(client))
        assert response.status_code == 202
        assert response.json()["accepted"] is True
        assert isinstance(response.json()["operation_id"], str)


def test_diagnostic_is_read_only_and_result_can_be_queried() -> None:
    client, _refresh, writer = create_test_application()
    with client:
        headers = authorized_headers(client)
        response = client.post(
            "/api/v1/diagnostics/captures",
            headers=headers,
            json={"label": "magia baja", "addresses": [3147004]},
        )
        assert response.status_code == 202
        operation_id = response.json()["operation_id"]
        result = wait_for_operation(client, operation_id)
        diagnostic = client.get(
            f"/api/v1/diagnostics/captures/{operation_id}",
            headers={"Host": "testserver"},
        )
        assert diagnostic.status_code == 200
        assert diagnostic.json()["result"]["label"] == "magia baja"
        assert diagnostic.json()["result"]["readings"][0]["value"] == 12.5
        assert result["kind"] == "diagnostic"
        assert writer.actions == []


def test_websocket_authenticates_and_broadcasts_state_events() -> None:
    client, _refresh, _writer = create_test_application()
    with client:
        headers = authorized_headers(client)
        with client.websocket_connect(
            "/api/v1/events",
            headers={"Host": "testserver", "Origin": "http://testserver"},
        ) as websocket:
            websocket.send_json({"token": headers["X-GOW1-Local-Token"]})
            first = websocket.receive_json()
            assert first["type"] == "state_snapshot"

            pause_headers = dict(headers)
            client.post("/api/v1/scan/pause", headers=pause_headers)
            event = websocket.receive_json()
            assert event["type"] == "scan_state"
            assert event["state"]["scan"]["active"] is False


def test_shutdown_requires_local_token_and_calls_server_hook() -> None:
    calls: list[bool] = []
    client, _refresh, _writer = create_test_application(lambda: calls.append(True))
    with client:
        rejected = client.post(
            "/api/v1/shutdown",
            headers={"Host": "testserver", "Origin": "http://attacker.invalid"},
        )
        assert rejected.status_code == 403
        invalid_token = client.post(
            "/api/v1/shutdown",
            headers={
                "Host": "testserver",
                "Origin": "http://testserver",
                "X-GOW1-Local-Token": "arbitrary-token",
            },
        )
        assert invalid_token.status_code == 403
        accepted = client.post("/api/v1/shutdown", headers=authorized_headers(client))
        assert accepted.status_code == 202
        assert accepted.json()["accepted"] is True
        assert calls == [True]


def test_foreign_host_is_rejected() -> None:
    client, _refresh, _writer = create_test_application()
    with client:
        response = client.get("/api/v1/healthz", headers={"Host": "192.168.1.20:8000"})
        assert response.status_code == 403


def test_production_server_binds_only_to_loopback() -> None:
    client, _refresh, _writer = create_test_application()
    server = create_server(client.app)
    assert server.config.host == "127.0.0.1"
    assert server.config.port == 8000
    assert server.config.ws == "auto"


def test_root_serves_compiled_frontend_index(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text(
        "<!doctype html><title>GOW1 Dashboard</title>", encoding="utf-8"
    )
    client, _refresh, _writer = create_test_application(static_directory=tmp_path)
    with client:
        response = client.get("/", headers={"Host": "testserver"})
    assert response.status_code == 200
    assert "GOW1 Dashboard" in response.text


def test_default_application_serves_vite_production_build() -> None:
    if not (_STATIC_DIRECTORY / "index.html").is_file():
        pytest.skip("Frontend de producción no compilado en este entorno.")
    client, _refresh, _writer = create_test_application()
    with client:
        response = client.get("/", headers={"Host": "testserver"})
    assert response.status_code == 200
    assert 'id="root"' in response.text
    assert "/assets/index-" in response.text


def test_websocket_disconnect_does_not_shutdown_backend() -> None:
    shutdown_calls: list[bool] = []
    client, _refresh, _writer = create_test_application(
        lambda: shutdown_calls.append(True)
    )
    with client:
        headers = authorized_headers(client)
        with client.websocket_connect(
            "/api/v1/events",
            headers={"Host": "testserver", "Origin": "http://testserver"},
        ) as websocket:
            websocket.send_json({"token": headers["X-GOW1-Local-Token"]})
            assert websocket.receive_json()["type"] == "state_snapshot"
        assert shutdown_calls == []
