"""Bridge the shared serialized worker to HTTP and WebSocket clients."""

from __future__ import annotations

import asyncio
import copy
import queue
import threading
from collections.abc import Mapping
from typing import TypedDict

from gow1_local_controller.application.models.dashboard_refresh import (
    DashboardReadState,
    DashboardRefreshResult,
)
from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorSnapshot,
)
from gow1_local_controller.application.models.memory_diagnostic import (
    MemoryDiagnosticResult,
)
from gow1_local_controller.application.services.refresh_worker import (
    CompletedRefresh,
    RefreshWorker,
)


class ResourceSnapshot(TypedDict):
    health_current: float | None
    health_max: float | None
    magic: float | None
    rage: float | None
    red_orbs: int | None
    game_crc: str | None
    stale: bool


class _ScanState(TypedDict):
    active: bool
    interval_ms: int


class ControllerSnapshot(TypedDict):
    sequence: int
    connected: bool
    emulator: dict[str, object] | None
    read_state: str
    message: str
    scan: _ScanState
    resources: ResourceSnapshot


class WebController:
    """Own one RefreshWorker and fan its results out without Tkinter."""

    def __init__(self, worker: RefreshWorker, interval_ms: int = 250) -> None:
        self._worker = worker
        self._interval_ms = interval_ms
        self._loop: asyncio.AbstractEventLoop | None = None
        self._consumer: threading.Thread | None = None
        self._stop_consumer = threading.Event()
        self._subscribers: set[asyncio.Queue[dict[str, object]]] = set()
        self._state: ControllerSnapshot = {
            "sequence": 0,
            "connected": False,
            "emulator": None,
            "read_state": "not_read",
            "message": "Esperando la primera consulta de PCSX2.",
            "scan": {"active": True, "interval_ms": interval_ms},
            "resources": {
                "health_current": None,
                "health_max": None,
                "magic": None,
                "rage": None,
                "red_orbs": None,
                "game_crc": None,
                "stale": True,
            },
        }
        self._operations: dict[str, dict[str, object]] = {}

    async def start(self) -> None:
        """Start the worker and its single queue consumer for this event loop."""
        if self._loop is not None:
            return
        self._loop = asyncio.get_running_loop()
        self._worker.start()
        self._consumer = threading.Thread(
            target=self._consume_results,
            name="gow1-web-result-bridge",
            daemon=True,
        )
        self._consumer.start()

    async def close(self) -> None:
        """Stop the worker, drain its result queue, then stop the bridge thread."""
        if self._loop is None:
            return
        self._worker.stop()
        await asyncio.to_thread(self._worker.join)
        self._stop_consumer.set()
        if self._consumer is not None:
            await asyncio.to_thread(self._consumer.join)
        self._consumer = None
        self._loop = None

    def snapshot(self) -> ControllerSnapshot:
        """Return a detached copy of the latest worker-derived state."""
        return copy.deepcopy(self._state)

    def subscribe(self) -> asyncio.Queue[dict[str, object]]:
        """Create a bounded per-client queue; clients never consume each other."""
        subscriber: asyncio.Queue[dict[str, object]] = asyncio.Queue(maxsize=128)
        self._subscribers.add(subscriber)
        return subscriber

    def unsubscribe(self, subscriber: asyncio.Queue[dict[str, object]]) -> None:
        self._subscribers.discard(subscriber)

    def start_scanning(self) -> ControllerSnapshot:
        self._worker.start_scanning()
        self._set_scan_state(True)
        return self.snapshot()

    def pause_scanning(self) -> ControllerSnapshot:
        self._worker.pause_scanning()
        self._set_scan_state(False)
        return self.snapshot()

    def refresh_once(self) -> str | None:
        return self._register(self._worker.refresh_once(), "refresh")

    def restore_health(self) -> str | None:
        return self._register(self._worker.restore_health(), "restore_health")

    def restore_magic(self) -> str | None:
        return self._register(self._worker.restore_magic(), "restore_magic")

    def restore_rage(self) -> str | None:
        return self._register(self._worker.restore_rage(), "restore_rage")

    def add_red_orbs(self, amount: int) -> str | None:
        return self._register(self._worker.add_red_orbs(amount), "add_red_orbs")

    def diagnose_memory(self, label: str, addresses: tuple[int, ...]) -> str | None:
        return self._register(
            self._worker.diagnose_memory(label, addresses), "diagnostic"
        )

    def operation(self, request_id: str) -> dict[str, object] | None:
        operation = self._operations.get(request_id)
        return copy.deepcopy(operation) if operation is not None else None

    def _consume_results(self) -> None:
        loop = self._loop
        if loop is None:
            return
        while not self._stop_consumer.is_set() or not self._worker.results.empty():
            try:
                completed = self._worker.results.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                loop.call_soon_threadsafe(self._apply_completion, completed)
            except RuntimeError:
                return

    def _apply_completion(self, completed: CompletedRefresh) -> None:
        if completed.sequence <= self._state["sequence"]:
            return
        self._state["sequence"] = completed.sequence
        if completed.result is not None:
            self._apply_refresh(completed.result)

        events: list[dict[str, object]] = []
        if completed.request_id is not None:
            operation = self._operations.get(completed.request_id)
            if operation is not None:
                operation["status"] = "completed"
                operation["sequence"] = completed.sequence
                if completed.result is not None:
                    operation["refresh"] = self.snapshot()

        if completed.operation is not None:
            result = {
                "action": completed.operation.action.value,
                "success": completed.operation.success,
                "message": completed.operation.message,
                "verified_value": completed.operation.verified_value,
            }
            events.append(
                {
                    "type": "operation_result",
                    "sequence": completed.sequence,
                    "request_id": completed.request_id,
                    "operation": result,
                    "state": self.snapshot(),
                }
            )
            self._complete_operation(completed.request_id, result)

        if completed.diagnostic is not None:
            diagnostic = self._serialize_diagnostic(completed.diagnostic)
            events.append(
                {
                    "type": "diagnostic_result",
                    "sequence": completed.sequence,
                    "request_id": completed.request_id,
                    "diagnostic": diagnostic,
                    "state": self.snapshot(),
                }
            )
            self._complete_operation(completed.request_id, diagnostic)

        if completed.result is not None:
            events.append(
                {
                    "type": "refresh_result",
                    "sequence": completed.sequence,
                    "request_id": completed.request_id,
                    "state": self.snapshot(),
                }
            )
        for event in events:
            self._publish(event)

    def _apply_refresh(self, result: DashboardRefreshResult) -> None:
        state = result.state
        self._state["read_state"] = state.value
        self._state["message"] = result.message
        if result.emulator is not None:
            self._state["connected"] = True
            self._state["emulator"] = self._serialize_emulator(result.emulator)
        elif state in {
            DashboardReadState.NO_CONNECTION,
            DashboardReadState.EMULATOR_CLOSED,
        }:
            self._state["connected"] = False
            self._state["emulator"] = None

        resources = self._state["resources"]
        if state in {
            DashboardReadState.NO_CONNECTION,
            DashboardReadState.EMULATOR_CLOSED,
            DashboardReadState.GAME_NOT_STARTED,
            DashboardReadState.UNSUPPORTED_GAME,
        }:
            for name in (
                "health_current",
                "health_max",
                "magic",
                "rage",
                "red_orbs",
                "game_crc",
            ):
                resources[name] = None
            resources["stale"] = True
            return

        game_resources = result.resources
        if game_resources is not None:
            if game_resources.health_current is not None:
                resources["health_current"] = game_resources.health_current
            if game_resources.health_max is not None:
                resources["health_max"] = game_resources.health_max
            if game_resources.magic is not None:
                resources["magic"] = game_resources.magic
            if game_resources.rage is not None:
                resources["rage"] = game_resources.rage
            if game_resources.red_orbs is not None:
                resources["red_orbs"] = game_resources.red_orbs
            resources["game_crc"] = game_resources.game_crc
        resources["stale"] = state is not DashboardReadState.READ_OK

    def _serialize_emulator(self, emulator: EmulatorSnapshot) -> dict[str, object]:
        return {
            "version": emulator.version,
            "state": emulator.state.name.lower(),
            "game_title": emulator.game_title,
            "game_serial": emulator.game_serial,
            "game_crc": emulator.game_crc,
        }

    @staticmethod
    def _serialize_diagnostic(result: MemoryDiagnosticResult) -> dict[str, object]:
        return {
            "label": result.label,
            "game_crc": result.game_crc,
            "message": result.message,
            "readings": [
                {
                    "address": reading.address,
                    "value": reading.value,
                    "error": reading.error,
                }
                for reading in result.readings
            ],
        }

    def _register(self, request_id: str | None, kind: str) -> str | None:
        if request_id is None:
            return None
        self._operations[request_id] = {
            "request_id": request_id,
            "kind": kind,
            "status": "pending",
        }
        self._trim_operations()
        self._publish(
            {"type": "operation_pending", "request_id": request_id, "kind": kind}
        )
        return request_id

    def _complete_operation(
        self, request_id: str | None, result: Mapping[str, object]
    ) -> None:
        if request_id is None:
            return
        operation = self._operations.get(request_id)
        if operation is None:
            return
        operation["status"] = "completed"
        operation["result"] = result

    def _trim_operations(self) -> None:
        while len(self._operations) > 256:
            oldest = next(iter(self._operations))
            del self._operations[oldest]

    def _set_scan_state(self, active: bool) -> None:
        self._state["scan"]["active"] = active
        self._publish({"type": "scan_state", "state": self.snapshot()})

    def _publish(self, event: dict[str, object]) -> None:
        for subscriber in tuple(self._subscribers):
            try:
                subscriber.put_nowait(event)
            except asyncio.QueueFull:
                while not subscriber.empty():
                    try:
                        subscriber.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                subscriber.put_nowait(
                    {"type": "state_snapshot", "state": self.snapshot()}
                )
