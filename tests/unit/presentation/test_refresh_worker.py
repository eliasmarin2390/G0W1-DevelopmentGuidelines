import queue
import threading
from collections.abc import Callable

import pytest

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
from gow1_local_controller.presentation.desktop.refresh_worker import RefreshWorker


class RecordingRefresh:
    def __init__(self) -> None:
        self.calls = 0
        self.active = 0
        self.max_active = 0
        self.lock = threading.Lock()
        self.entered = threading.Event()
        self.release = threading.Event()

    def execute(self, is_cancelled: Callable[[], bool]) -> DashboardRefreshResult:
        with self.lock:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        self.entered.set()
        self.release.wait(timeout=1)
        with self.lock:
            self.active -= 1
        return DashboardRefreshResult(DashboardReadState.READ_OK)


def receive(worker: RefreshWorker):
    return worker.results.get(timeout=1)


def test_start_pause_resume_and_manual_refresh_share_one_worker() -> None:
    refresh = RecordingRefresh()
    worker = RefreshWorker(refresh, interval_ms=20)
    worker.start()
    assert refresh.entered.wait(timeout=1)
    refresh.release.set()
    first = receive(worker)
    assert first.sequence == 1 and not first.manual

    worker.pause_scanning()
    request_id = worker.refresh_once()
    manual = receive(worker)
    assert manual.manual
    assert manual.request_id == request_id
    assert refresh.calls == 2
    with pytest.raises(queue.Empty):
        worker.results.get(timeout=0.06)

    worker.start_scanning()
    resumed = receive(worker)
    assert resumed.sequence == 3 and not resumed.manual
    worker.stop()
    worker.join(timeout=1)
    assert not worker.is_alive


def test_no_overlapping_cycles_when_refresh_takes_longer_than_interval() -> None:
    refresh = RecordingRefresh()
    worker = RefreshWorker(refresh, interval_ms=1)
    worker.start()
    assert refresh.entered.wait(timeout=1)
    refresh.release.set()
    for _ in range(3):
        receive(worker)
    worker.stop()
    worker.join(timeout=1)

    assert refresh.max_active == 1
    assert not worker.is_alive


def test_temporary_error_is_reported_and_later_cycle_recovers() -> None:
    class FlakyRefresh:
        def __init__(self) -> None:
            self.calls = 0
            self.second_call = threading.Event()

        def execute(self, is_cancelled: Callable[[], bool]) -> DashboardRefreshResult:
            self.calls += 1
            if self.calls == 1:
                raise OSError("temporary")
            self.second_call.set()
            return DashboardRefreshResult(DashboardReadState.READ_OK)

    refresh = FlakyRefresh()
    worker = RefreshWorker(refresh, interval_ms=20)
    worker.start()

    first = receive(worker)
    second = receive(worker)
    worker.stop()
    worker.join(timeout=1)

    assert first.result.state is DashboardReadState.READ_ERROR
    assert second.result.state is DashboardReadState.READ_OK
    assert refresh.second_call.is_set()


def test_stop_during_read_waits_for_context_to_finish_without_another_cycle() -> None:
    refresh = RecordingRefresh()
    worker = RefreshWorker(refresh, interval_ms=10)
    worker.start()
    assert refresh.entered.wait(timeout=1)

    worker.stop()
    refresh.release.set()
    worker.join(timeout=1)

    assert not worker.is_alive
    assert refresh.calls == 1


def test_worker_does_not_start_again_after_stop() -> None:
    refresh = RecordingRefresh()
    worker = RefreshWorker(refresh)
    worker.stop()
    worker.start()

    assert not worker.is_alive
    assert refresh.calls == 0


def test_write_and_scan_are_serialized_on_the_same_worker() -> None:
    refresh = RecordingRefresh()
    writes: list[ResourceWriteAction] = []
    write_started = threading.Event()

    class WriteDouble:
        def execute(self, action, amount, is_cancelled) -> ResourceWriteResult:
            assert refresh.active == 0
            writes.append(action)
            write_started.set()
            return ResourceWriteResult(action, True, "verified", 100.0)

    worker = RefreshWorker(refresh, WriteDouble(), interval_ms=10_000)
    worker.start()
    assert refresh.entered.wait(timeout=1)
    worker.restore_health()
    refresh.release.set()
    initial_scan = receive(worker)
    assert initial_scan.operation is None
    assert write_started.wait(timeout=1)
    write_completion = receive(worker)
    worker.stop()
    worker.join(timeout=1)

    assert write_completion.operation is not None
    assert write_completion.operation.success
    assert write_completion.result is not None
    assert writes == [ResourceWriteAction.RESTORE_HEALTH]
    assert refresh.max_active == 1
    assert not worker.is_alive


def test_diagnostic_and_scan_are_serialized_on_the_same_worker() -> None:
    refresh = RecordingRefresh()
    diagnostic_started = threading.Event()

    class DiagnosticDouble:
        def execute(self, label, addresses, is_cancelled) -> MemoryDiagnosticResult:
            assert refresh.active == 0
            diagnostic_started.set()
            return MemoryDiagnosticResult(label, "8D6A1BFC", (), "captured")

    worker = RefreshWorker(
        refresh, diagnose_memory=DiagnosticDouble(), interval_ms=10_000
    )
    worker.start()
    assert refresh.entered.wait(timeout=1)
    refresh.release.set()
    initial = receive(worker)
    assert initial.result is not None

    worker.diagnose_memory("magia baja", (0x100,))
    diagnostic_completion = receive(worker)
    worker.stop()
    worker.join(timeout=1)

    assert diagnostic_started.is_set()
    assert diagnostic_completion.result is None
    assert diagnostic_completion.diagnostic is not None
    assert diagnostic_completion.diagnostic.label == "magia baja"
    assert refresh.max_active == 1
    assert not worker.is_alive


@pytest.mark.parametrize(
    ("action", "submit_name"),
    [
        (ResourceWriteAction.RESTORE_MAGIC, "restore_magic"),
        (ResourceWriteAction.RESTORE_RAGE, "restore_rage"),
    ],
)
def test_magic_and_rage_writes_share_serial_worker_and_refresh_after_success(
    action: ResourceWriteAction, submit_name: str
) -> None:
    refresh = RecordingRefresh()
    observed: list[ResourceWriteAction] = []

    class WriteDouble:
        def execute(
            self, requested_action, amount, is_cancelled
        ) -> ResourceWriteResult:
            assert refresh.active == 0
            observed.append(requested_action)
            return ResourceWriteResult(requested_action, True, "verified", 100.0)

    worker = RefreshWorker(refresh, WriteDouble(), interval_ms=10_000)
    worker.start()
    assert refresh.entered.wait(timeout=1)
    refresh.release.set()
    assert receive(worker).result is not None

    getattr(worker, submit_name)()
    completion = receive(worker)
    worker.stop()
    worker.join(timeout=1)

    assert completion.operation is not None and completion.operation.success
    assert completion.result is not None
    assert observed == [action]
    assert refresh.max_active == 1
    assert not worker.is_alive
