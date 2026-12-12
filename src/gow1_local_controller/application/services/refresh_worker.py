"""One persistent worker for scheduled and manual dashboard refreshes."""

from __future__ import annotations

import queue
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol

from gow1_local_controller.application.config import RESOURCE_SCAN_INTERVAL_MS
from gow1_local_controller.application.models.dashboard_refresh import (
    DashboardReadState,
    DashboardRefreshResult,
)
from gow1_local_controller.application.models.memory_diagnostic import (
    MemoryDiagnosticResult,
)
from gow1_local_controller.application.models.resource_write import (
    ResourceWriteAction,
    ResourceWriteResult,
)


class _RefreshUseCase(Protocol):
    def execute(self, is_cancelled: Callable[[], bool]) -> DashboardRefreshResult: ...


class _WriteUseCase(Protocol):
    def execute(
        self,
        action: ResourceWriteAction,
        amount: int | None,
        is_cancelled: Callable[[], bool],
    ) -> ResourceWriteResult: ...


class _DiagnosticUseCase(Protocol):
    def execute(
        self,
        label: str,
        addresses: tuple[int, ...],
        is_cancelled: Callable[[], bool],
    ) -> MemoryDiagnosticResult: ...


class _Command(Enum):
    START = auto()
    PAUSE = auto()
    MANUAL = auto()
    RESTORE_HEALTH = auto()
    RESTORE_MAGIC = auto()
    RESTORE_RAGE = auto()
    ADD_RED_ORBS = auto()
    DIAGNOSTIC = auto()
    STOP = auto()


@dataclass(frozen=True, slots=True)
class _WorkerCommand:
    kind: _Command
    amount: int | None = None
    label: str = ""
    addresses: tuple[int, ...] = ()
    request_id: str | None = None


@dataclass(frozen=True, slots=True)
class CompletedRefresh:
    """Result tagged with sequence and origin for safe UI application."""

    sequence: int
    result: DashboardRefreshResult | None
    manual: bool
    operation: ResourceWriteResult | None = None
    diagnostic: MemoryDiagnosticResult | None = None
    request_id: str | None = None


class RefreshWorker:
    """Serialize all refresh work on one stoppable background thread."""

    def __init__(
        self,
        refresh: _RefreshUseCase,
        write_resources: _WriteUseCase | None = None,
        diagnose_memory: _DiagnosticUseCase | None = None,
        interval_ms: int = RESOURCE_SCAN_INTERVAL_MS,
    ) -> None:
        if interval_ms <= 0:
            raise ValueError("interval_ms debe ser positivo")
        self.results: queue.Queue[CompletedRefresh] = queue.Queue()
        self._refresh = refresh
        self._write_resources = write_resources
        self._diagnose_memory = diagnose_memory
        self._interval_seconds = interval_ms / 1000
        self._commands: queue.Queue[_WorkerCommand] = queue.Queue()
        self._stop_requested = threading.Event()
        self._thread = threading.Thread(
            target=self._run,
            name="gow1-resource-scan",
            daemon=True,
        )
        self._started = False
        self._sequence = 0

    def start(self) -> None:
        """Start the single worker thread once and begin periodic scanning."""
        if self._started or self._stop_requested.is_set():
            return
        self._started = True
        self._thread.start()
        self.start_scanning()

    def start_scanning(self) -> None:
        """Start or resume automatic polling without creating a thread."""
        self._submit(_WorkerCommand(_Command.START))

    def pause_scanning(self) -> None:
        """Pause periodic polling while leaving manual refresh available."""
        self._submit(_WorkerCommand(_Command.PAUSE))

    def refresh_once(self) -> str | None:
        """Queue one explicit refresh; it remains serialized with scan cycles."""
        return self._submit_tracked(_Command.MANUAL)

    def restore_health(self) -> str | None:
        """Queue one explicitly confirmed health restoration."""
        return self._submit_tracked(_Command.RESTORE_HEALTH)

    def restore_magic(self) -> str | None:
        """Queue one explicitly confirmed magic restoration."""
        return self._submit_tracked(_Command.RESTORE_MAGIC)

    def restore_rage(self) -> str | None:
        """Queue one explicitly confirmed Rage of the Gods restoration."""
        return self._submit_tracked(_Command.RESTORE_RAGE)

    def add_red_orbs(self, amount: int) -> str | None:
        """Queue one explicitly confirmed red-orb addition."""
        return self._submit_tracked(_Command.ADD_RED_ORBS, amount=amount)

    def diagnose_memory(self, label: str, addresses: tuple[int, ...]) -> str | None:
        """Queue a read-only diagnostic capture on the shared worker."""
        return self._submit_tracked(
            _Command.DIAGNOSTIC, label=label, addresses=addresses
        )

    def stop(self) -> None:
        """Request shutdown; an in-flight context is allowed to close normally."""
        if self._stop_requested.is_set():
            return
        self._stop_requested.set()
        if self._started:
            self._commands.put(_WorkerCommand(_Command.STOP))

    def join(self, timeout: float | None = None) -> None:
        """Wait for worker termination; the UI normally uses a zero timeout."""
        if self._started:
            self._thread.join(timeout)

    @property
    def is_alive(self) -> bool:
        return self._thread.is_alive()

    def _submit_tracked(
        self,
        kind: _Command,
        *,
        amount: int | None = None,
        label: str = "",
        addresses: tuple[int, ...] = (),
    ) -> str | None:
        request_id = uuid.uuid4().hex
        command = _WorkerCommand(kind, amount, label, addresses, request_id)
        if self._submit(command):
            return request_id
        return None

    def _submit(self, command: _WorkerCommand) -> bool:
        if self._started and not self._stop_requested.is_set():
            self._commands.put(command)
            return True
        return False

    def _run(self) -> None:
        scanning = False
        next_scan = 0.0
        interval = self._interval_seconds
        while not self._stop_requested.is_set():
            timeout = max(0.0, next_scan - time.monotonic()) if scanning else None
            try:
                command = self._commands.get(timeout=timeout)
            except queue.Empty:
                self._execute_refresh(manual=False)
                next_scan += interval
                now = time.monotonic()
                while next_scan <= now:
                    next_scan += interval
                continue

            if command.kind is _Command.STOP:
                return
            if command.kind is _Command.START:
                if not scanning:
                    scanning = True
                    next_scan = time.monotonic()
            elif command.kind is _Command.PAUSE:
                scanning = False
            elif command.kind is _Command.MANUAL:
                self._execute_refresh(manual=True, request_id=command.request_id)
                if scanning:
                    next_scan = time.monotonic() + interval
            else:
                if command.kind is _Command.DIAGNOSTIC:
                    self._execute_diagnostic(command)
                else:
                    self._execute_write(command)
                if scanning:
                    next_scan = time.monotonic() + interval

    def _execute_refresh(self, *, manual: bool, request_id: str | None = None) -> None:
        if self._stop_requested.is_set():
            return
        try:
            result = self._refresh.execute(self._stop_requested.is_set)
        except Exception as exc:
            result = DashboardRefreshResult(
                DashboardReadState.READ_ERROR,
                message=f"Error temporal de actualización: {exc}",
            )
        self._sequence += 1
        self.results.put(
            CompletedRefresh(self._sequence, result, manual, request_id=request_id)
        )

    def _execute_write(self, command: _WorkerCommand) -> None:
        actions = {
            _Command.RESTORE_HEALTH: ResourceWriteAction.RESTORE_HEALTH,
            _Command.RESTORE_MAGIC: ResourceWriteAction.RESTORE_MAGIC,
            _Command.RESTORE_RAGE: ResourceWriteAction.RESTORE_RAGE,
            _Command.ADD_RED_ORBS: ResourceWriteAction.ADD_RED_ORBS,
        }
        action = actions[command.kind]
        if self._write_resources is None:
            operation = ResourceWriteResult(
                action, False, "Los controles de escritura no están configurados."
            )
            refreshed = None
        else:
            try:
                operation = self._write_resources.execute(
                    action, command.amount, self._stop_requested.is_set
                )
            except Exception as exc:
                operation = ResourceWriteResult(
                    action, False, f"La operación falló: {exc}"
                )
            refreshed = None
            if operation.success and not self._stop_requested.is_set():
                try:
                    refreshed = self._refresh.execute(self._stop_requested.is_set)
                except Exception as exc:
                    refreshed = DashboardRefreshResult(
                        DashboardReadState.READ_ERROR,
                        message=(
                            "La escritura se verificó, pero falló la actualización: "
                            f"{exc}"
                        ),
                    )

        self._sequence += 1
        self.results.put(
            CompletedRefresh(
                self._sequence,
                refreshed,
                False,
                operation,
                request_id=command.request_id,
            )
        )

    def _execute_diagnostic(self, command: _WorkerCommand) -> None:
        if self._diagnose_memory is None:
            diagnostic = MemoryDiagnosticResult(
                command.label,
                None,
                (),
                "El diagnóstico de memoria no está configurado.",
            )
        else:
            try:
                diagnostic = self._diagnose_memory.execute(
                    command.label, command.addresses, self._stop_requested.is_set
                )
            except Exception as exc:
                diagnostic = MemoryDiagnosticResult(
                    command.label, None, (), f"Falló el diagnóstico: {exc}"
                )
        self._sequence += 1
        self.results.put(
            CompletedRefresh(
                self._sequence,
                None,
                False,
                diagnostic=diagnostic,
                request_id=command.request_id,
            )
        )
