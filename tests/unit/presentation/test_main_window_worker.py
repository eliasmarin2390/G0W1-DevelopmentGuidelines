import queue
import threading

import pytest

from gow1_local_controller.application.models.dashboard_refresh import (
    DashboardReadState,
    DashboardRefreshResult,
)
from gow1_local_controller.application.models.memory_diagnostic import (
    MemoryCandidateReading,
    MemoryDiagnosticResult,
)
from gow1_local_controller.application.models.resource_write import (
    ResourceWriteAction,
    ResourceWriteResult,
)
from gow1_local_controller.presentation.desktop.dashboard import Dashboard
from gow1_local_controller.presentation.desktop.main_window import MainWindow
from gow1_local_controller.presentation.desktop.memory_diagnostic import (
    MemoryDiagnosticPage,
)
from gow1_local_controller.presentation.desktop.refresh_worker import CompletedRefresh


class WorkerDouble:
    def __init__(self) -> None:
        self.results: queue.Queue[CompletedRefresh] = queue.Queue()
        self.stopped = False
        self.join_timeout: float | None = None

    def stop(self) -> None:
        self.stopped = True

    def join(self, timeout: float | None = None) -> None:
        self.join_timeout = timeout


def test_window_applies_refresh_result_on_the_tk_poll_thread(monkeypatch) -> None:
    window = object.__new__(MainWindow)
    dashboard = object.__new__(Dashboard)
    update_threads: list[int] = []
    monkeypatch.setattr(
        Dashboard,
        "show_refresh_result",
        lambda self, result: update_threads.append(threading.get_ident()),
    )
    window._pages = {"dashboard": dashboard}
    window._last_result_sequence = 0
    window._manual_pending = False
    window._closing = False
    window._worker = WorkerDouble()
    window._worker.results.put(
        CompletedRefresh(1, DashboardRefreshResult(DashboardReadState.READ_OK), False)
    )
    window._schedule_result_poll = lambda: None
    ui_thread = threading.get_ident()

    MainWindow._poll_refresh_results(window)

    assert update_threads == [ui_thread]


def test_newer_result_wins_over_an_older_queued_result(monkeypatch) -> None:
    window = object.__new__(MainWindow)
    applied: list[int] = []
    window._pages = {}
    window._last_result_sequence = 0
    window._manual_pending = False
    window._closing = False
    window._worker = WorkerDouble()
    window._worker.results.put(
        CompletedRefresh(1, DashboardRefreshResult(DashboardReadState.READ_OK), False)
    )
    window._worker.results.put(
        CompletedRefresh(2, DashboardRefreshResult(DashboardReadState.READ_OK), False)
    )

    def capture_latest(_window: MainWindow, result: DashboardRefreshResult) -> None:
        applied.append(window._last_result_sequence)

    monkeypatch.setattr(MainWindow, "_apply_refresh_result", capture_latest)
    window._schedule_result_poll = lambda: None

    MainWindow._poll_refresh_results(window)

    assert applied == [2]


def test_close_cancels_poll_callback_and_stops_worker() -> None:
    window = object.__new__(MainWindow)
    cancelled: list[str] = []
    destroyed: list[bool] = []
    worker = WorkerDouble()
    window._closing = False
    window._poll_callback_id = "after#1"
    window._worker = worker
    window.after_cancel = lambda callback_id: cancelled.append(callback_id)
    window.destroy = lambda: destroyed.append(True)

    MainWindow._on_close(window)

    assert cancelled == ["after#1"]
    assert worker.stopped
    assert worker.join_timeout == 0
    assert destroyed == [True]


def test_write_result_is_rendered_from_the_tk_poll_callback(monkeypatch) -> None:
    window = object.__new__(MainWindow)
    dashboard = object.__new__(Dashboard)
    update_threads: list[int] = []
    monkeypatch.setattr(
        Dashboard,
        "show_operation_result",
        lambda self, result: update_threads.append(threading.get_ident()),
    )
    window._pages = {"dashboard": dashboard}
    window._last_result_sequence = 0
    window._manual_pending = False
    window._operation_pending = True
    window._closing = False
    window._worker = WorkerDouble()
    operation = ResourceWriteResult(
        ResourceWriteAction.RESTORE_HEALTH, True, "verified", 100.0
    )
    window._worker.results.put(CompletedRefresh(1, None, False, operation))
    window._schedule_result_poll = lambda: None
    ui_thread = threading.get_ident()

    MainWindow._poll_refresh_results(window)

    assert update_threads == [ui_thread]
    assert not window._operation_pending


def test_health_write_is_not_queued_when_confirmation_is_declined(monkeypatch) -> None:
    window = object.__new__(MainWindow)
    dashboard = object.__new__(Dashboard)
    queued: list[bool] = []
    monkeypatch.setattr(
        "gow1_local_controller.presentation.desktop.main_window.messagebox.askyesno",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(Dashboard, "set_operation_pending", lambda self, message: None)
    window._closing = False
    window._operation_pending = False
    window._pages = {"dashboard": dashboard}
    window._worker = type(
        "WorkerStub", (), {"restore_health": lambda self: queued.append(True)}
    )()

    MainWindow._request_restore_health(window)

    assert queued == []
    assert not window._operation_pending


def test_orb_write_requires_confirmation_before_queueing(monkeypatch) -> None:
    window = object.__new__(MainWindow)
    dashboard = object.__new__(Dashboard)
    queued: list[int] = []
    pending: list[str] = []
    monkeypatch.setattr(
        "gow1_local_controller.presentation.desktop.main_window.messagebox.askyesno",
        lambda *args, **kwargs: True,
    )
    monkeypatch.setattr(
        Dashboard,
        "set_operation_pending",
        lambda self, message: pending.append(message),
    )
    window._closing = False
    window._operation_pending = False
    window._pages = {"dashboard": dashboard}
    window._worker = type(
        "WorkerStub",
        (),
        {"add_red_orbs": lambda self, amount: queued.append(amount)},
    )()

    MainWindow._request_add_orbs(window, "250")

    assert queued == [250]
    assert pending == ["Añadiendo 250 orbes…"]
    assert window._operation_pending


@pytest.mark.parametrize(
    ("handler_name", "worker_method"),
    [
        ("_request_restore_magic", "restore_magic"),
        ("_request_restore_rage", "restore_rage"),
    ],
)
def test_magic_and_rage_writes_require_confirmation_before_queueing(
    monkeypatch, handler_name: str, worker_method: str
) -> None:
    window = object.__new__(MainWindow)
    dashboard = object.__new__(Dashboard)
    queued: list[str] = []
    pending: list[str] = []
    confirmations: list[str] = []

    def confirm(title, message, parent):
        confirmations.append(message)
        return True

    monkeypatch.setattr(
        "gow1_local_controller.presentation.desktop.main_window.messagebox.askyesno",
        confirm,
    )
    monkeypatch.setattr(
        Dashboard,
        "set_operation_pending",
        lambda self, message: pending.append(message),
    )
    worker = type(
        "WorkerStub",
        (),
        {
            worker_method: lambda self: queued.append(worker_method),
        },
    )()
    window._closing = False
    window._operation_pending = False
    window._pages = {"dashboard": dashboard}
    window._worker = worker

    getattr(MainWindow, handler_name)(window)

    assert queued == [worker_method]
    assert pending
    assert "100.0" in confirmations[0]
    assert window._operation_pending


def test_diagnostic_result_is_applied_on_tk_poll_thread(monkeypatch) -> None:
    window = object.__new__(MainWindow)
    page = object.__new__(MemoryDiagnosticPage)
    update_threads: list[int] = []
    monkeypatch.setattr(
        MemoryDiagnosticPage,
        "show_result",
        lambda self, result: update_threads.append(threading.get_ident()),
    )
    window._pages = {"diagnostic": page}
    window._last_result_sequence = 0
    window._manual_pending = False
    window._operation_pending = False
    window._diagnostic_pending = True
    window._closing = False
    window._worker = WorkerDouble()
    window._worker.results.put(
        CompletedRefresh(
            1,
            None,
            False,
            diagnostic=MemoryDiagnosticResult(
                "vida baja",
                "8D6A1BFC",
                (MemoryCandidateReading(0x100, 25.0),),
                "captured",
            ),
        )
    )
    window._schedule_result_poll = lambda: None
    ui_thread = threading.get_ident()

    MainWindow._poll_refresh_results(window)

    assert update_threads == [ui_thread]
    assert not window._diagnostic_pending
