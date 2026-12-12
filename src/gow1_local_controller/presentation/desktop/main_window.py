"""Application window and thread-safe coordination with emulator services."""

from __future__ import annotations

import queue
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk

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
from gow1_local_controller.application.use_cases.diagnose_memory_candidates import (
    DiagnoseMemoryCandidates,
)
from gow1_local_controller.application.use_cases.refresh_dashboard import (
    RefreshDashboard,
)
from gow1_local_controller.application.use_cases.write_game_resources import (
    WriteGameResources,
)
from gow1_local_controller.presentation.desktop.components.page_header import PageHeader
from gow1_local_controller.presentation.desktop.components.sidebar import Sidebar
from gow1_local_controller.presentation.desktop.components.theme import (
    BACKGROUND,
    MUTED,
    configure_theme,
)
from gow1_local_controller.presentation.desktop.dashboard import Dashboard
from gow1_local_controller.presentation.desktop.memory_diagnostic import (
    MemoryDiagnosticPage,
    parse_candidate_addresses,
)
from gow1_local_controller.presentation.desktop.refresh_worker import (
    CompletedRefresh,
    RefreshWorker,
)


class MainWindow(tk.Tk):
    """Root window for GOW1 Local Controller."""

    def __init__(
        self,
        refresh_dashboard: RefreshDashboard,
        write_resources: WriteGameResources,
        diagnose_memory: DiagnoseMemoryCandidates,
    ) -> None:
        """Initialize the window and inject refresh and write use cases."""
        super().__init__()
        self.title("GOW1 Local Controller")
        self.geometry("1180x760")
        self.minsize(860, 620)
        self.configure(background=BACKGROUND)
        configure_theme(self)
        self._refresh_dashboard = refresh_dashboard
        self._worker = RefreshWorker(
            refresh_dashboard, write_resources, diagnose_memory
        )
        self._closing = False
        self._manual_pending = False
        self._operation_pending = False
        self._diagnostic_pending = False
        self._last_result_sequence = 0
        self._poll_callback_id: str | None = None

        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        content = ttk.Frame(self)
        content.grid(row=0, column=1, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)

        dashboard = Dashboard(
            content,
            self._request_status_refresh,
            self._start_scanning,
            self._pause_scanning,
            self._request_restore_health,
            self._request_restore_magic,
            self._request_restore_rage,
            self._request_add_orbs,
            lambda: self._show_page("scanner"),
            lambda: self._show_page("diagnostic"),
        )
        dashboard.grid(row=0, column=0, sticky="nsew")
        scanner_page = self._create_scanner_page(content)
        diagnostic_page = MemoryDiagnosticPage(content, self._request_memory_diagnostic)
        diagnostic_page.grid(row=0, column=0, sticky="nsew")
        self._pages: dict[str, ttk.Frame] = {
            "dashboard": dashboard,
            "scanner": scanner_page,
            "diagnostic": diagnostic_page,
        }

        self._sidebar = Sidebar(self, self._show_page)
        self._sidebar.grid(row=0, column=0, sticky="nsw")
        self._show_page("dashboard")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._worker.start()
        dashboard.set_scan_state(True)
        self._schedule_result_poll()

    def _request_status_refresh(self) -> None:
        """Queue one serialized manual refresh, including while scan is paused."""
        if self._closing or self._manual_pending:
            return
        self._manual_pending = True
        dashboard = self._pages["dashboard"]
        if isinstance(dashboard, Dashboard):
            dashboard.connection_status.set_connecting()
        self._worker.refresh_once()

    def _start_scanning(self) -> None:
        """Resume the existing periodic worker."""
        if self._closing:
            return
        self._worker.start_scanning()
        dashboard = self._pages["dashboard"]
        if isinstance(dashboard, Dashboard):
            dashboard.set_scan_state(True)

    def _pause_scanning(self) -> None:
        """Pause periodic reads without disabling manual refresh."""
        if self._closing:
            return
        self._worker.pause_scanning()
        dashboard = self._pages["dashboard"]
        if isinstance(dashboard, Dashboard):
            dashboard.set_scan_state(False)

    def _request_restore_health(self) -> None:
        """Ask for confirmation on Tk before queuing the one-shot write."""
        if self._closing or self._operation_pending:
            return
        confirmed = messagebox.askyesno(
            "Confirmar restauración",
            "Se escribirá la vida máxima actual en la vida actual. ¿Continuar?",
            parent=self,
        )
        if confirmed:
            self._queue_resource_write("Restaurando vida…", self._worker.restore_health)

    def _request_restore_magic(self) -> None:
        """Confirm and queue the fixed, verified 100.0 magic restoration."""
        if self._closing or self._operation_pending:
            return
        confirmed = messagebox.askyesno(
            "Confirmar restauración de magia",
            "Se escribirá 100.0 en la magia actual y se verificará el resultado. "
            "¿Continuar?",
            parent=self,
        )
        if confirmed:
            self._queue_resource_write("Restaurando magia…", self._worker.restore_magic)

    def _request_restore_rage(self) -> None:
        """Confirm and queue the fixed, verified 100.0 rage restoration."""
        if self._closing or self._operation_pending:
            return
        confirmed = messagebox.askyesno(
            "Confirmar restauración de furia",
            "Se escribirá 100.0 en la Furia de los Dioses y se verificará el "
            "resultado. ¿Continuar?",
            parent=self,
        )
        if confirmed:
            self._queue_resource_write(
                "Restaurando Furia de los Dioses…", self._worker.restore_rage
            )

    def _request_add_orbs(self, amount_text: str) -> None:
        """Validate the requested count, then confirm before queueing a write."""
        if self._closing or self._operation_pending:
            return
        try:
            amount = int(amount_text.strip(), 10)
        except ValueError:
            self._show_write_error(
                ResourceWriteAction.ADD_RED_ORBS,
                "Introduce una cantidad entera positiva de orbes.",
            )
            return
        if isinstance(amount, bool) or not 0 < amount <= 0x7FFFFFFF:
            self._show_write_error(
                ResourceWriteAction.ADD_RED_ORBS,
                "La cantidad debe estar entre 1 y 2 147 483 647.",
            )
            return
        confirmed = messagebox.askyesno(
            "Confirmar orbes",
            f"Se añadirán {amount} orbes rojos. ¿Continuar?",
            parent=self,
        )
        if confirmed:
            self._queue_resource_write(
                f"Añadiendo {amount} orbes…",
                lambda: self._worker.add_red_orbs(amount),
            )

    def _queue_resource_write(
        self, message: str, submit: Callable[[], str | None]
    ) -> None:
        self._operation_pending = True
        dashboard = self._pages.get("dashboard")
        if isinstance(dashboard, Dashboard):
            dashboard.set_operation_pending(message)
        submit()

    def _show_write_error(self, action: ResourceWriteAction, message: str) -> None:
        dashboard = self._pages.get("dashboard")
        if isinstance(dashboard, Dashboard):
            dashboard.show_operation_result(ResourceWriteResult(action, False, message))

    def _request_memory_diagnostic(self) -> None:
        """Validate form input on Tk and queue memory work on the shared worker."""
        if self._closing or self._diagnostic_pending:
            return
        page = self._pages.get("diagnostic")
        if not isinstance(page, MemoryDiagnosticPage):
            return
        label = page.state_var.get().strip()
        if not label:
            page.show_error("Indica el estado de la partida para esta muestra.")
            return
        try:
            addresses = parse_candidate_addresses(page.addresses_var.get())
        except ValueError as exc:
            page.show_error(str(exc))
            return
        self._diagnostic_pending = True
        page.set_capture_pending(True)
        self._worker.diagnose_memory(label, addresses)

    def _schedule_result_poll(self) -> None:
        """Schedule the sole Tk-thread poll callback."""
        if not self._closing:
            self._poll_callback_id = self.after(50, self._poll_refresh_results)

    def _poll_refresh_results(self) -> None:
        """Apply the newest queued result on Tk and discard older completions."""
        self._poll_callback_id = None
        latest: CompletedRefresh | None = None
        latest_operation: ResourceWriteResult | None = None
        latest_diagnostic: MemoryDiagnosticResult | None = None
        manual_completed = False
        while True:
            try:
                completed = self._worker.results.get_nowait()
            except queue.Empty:
                break
            if completed.sequence > self._last_result_sequence:
                self._last_result_sequence = completed.sequence
                if completed.result is not None:
                    latest = completed
                if completed.operation is not None:
                    latest_operation = completed.operation
                if completed.diagnostic is not None:
                    latest_diagnostic = completed.diagnostic
            manual_completed = manual_completed or completed.manual

        if latest is not None:
            if latest.result is not None:
                self._apply_refresh_result(latest.result)
        if latest_operation is not None:
            self._operation_pending = False
            dashboard = self._pages.get("dashboard")
            if isinstance(dashboard, Dashboard):
                dashboard.show_operation_result(latest_operation)
        if latest_diagnostic is not None:
            self._diagnostic_pending = False
            page = self._pages.get("diagnostic")
            if isinstance(page, MemoryDiagnosticPage):
                page.show_result(latest_diagnostic)
        if manual_completed:
            self._manual_pending = False
        dashboard = self._pages.get("dashboard")
        if self._manual_pending and isinstance(dashboard, Dashboard):
            dashboard.connection_status.refresh_button.configure(state="disabled")
        self._schedule_result_poll()

    def _apply_refresh_result(self, result: DashboardRefreshResult) -> None:
        """Update presentation widgets from the Tk thread only."""
        dashboard = self._pages.get("dashboard")
        if not isinstance(dashboard, Dashboard):
            return
        if result.emulator is not None:
            dashboard.connection_status.show_snapshot(result.emulator)
        elif result.state is DashboardReadState.NO_CONNECTION:
            dashboard.connection_status.show_error(result.message)
        if result.state is DashboardReadState.EMULATOR_CLOSED:
            dashboard.connection_status.show_emulator_closed()
        dashboard.show_refresh_result(result)

    def _on_close(self) -> None:
        """Cancel UI callbacks and request worker shutdown before destroying Tk."""
        if self._closing:
            return
        self._closing = True
        if self._poll_callback_id is not None:
            self.after_cancel(self._poll_callback_id)
            self._poll_callback_id = None
        self._worker.stop()
        self._worker.join(timeout=0)
        self.destroy()

    def _create_scanner_page(self, master: ttk.Frame) -> ttk.Frame:
        """Build an informational placeholder without accessing game memory."""
        page = ttk.Frame(master, padding=(24, 20, 24, 18))
        PageHeader(
            page,
            eyebrow="Herramientas",
            title="Escáner de memoria",
            subtitle="La búsqueda general de valores todavía no está implementada.",
            icon="⌕",
        ).pack(anchor="w", fill="x")

        notice = ttk.Frame(page, padding=18, style="Panel.TFrame")
        notice.pack(fill="x", pady=(24, 0))
        ttk.Label(
            notice,
            text="Escáner de memoria pendiente",
            style="Card.TLabel",
            font=("Segoe UI Semibold", 11),
        ).pack(anchor="w")
        ttk.Label(
            notice,
            text=(
                "El dashboard consulta los cuatro recursos del juego. "
                "Las herramientas de escaneo general aún no están implementadas."
            ),
            foreground=MUTED,
            background="#15181e",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(6, 0))
        return page

    def _show_page(self, page: str) -> None:
        """Show one registered page in the content area."""
        selected = self._pages.get(page)
        if selected is None:
            return
        for frame in self._pages.values():
            frame.grid_remove()
        selected.grid()


def main() -> None:
    """Create and run the desktop application with its PINE use case."""
    from gow1_local_controller.bootstrap import run

    run()


if __name__ == "__main__":
    main()
