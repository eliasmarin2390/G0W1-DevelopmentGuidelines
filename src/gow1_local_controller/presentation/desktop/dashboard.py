"""Responsive resource dashboard with live emulator and scan status."""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from gow1_local_controller.application.config import RESOURCE_SCAN_INTERVAL_MS
from gow1_local_controller.application.models.dashboard_refresh import (
    DashboardReadState,
    DashboardRefreshResult,
)
from gow1_local_controller.application.models.resource_write import (
    ResourceWriteResult,
)
from gow1_local_controller.presentation.desktop.components.connection_status import (
    ConnectionStatus,
)
from gow1_local_controller.presentation.desktop.components.page_header import PageHeader
from gow1_local_controller.presentation.desktop.components.resource_card import (
    ResourceCard,
)
from gow1_local_controller.presentation.desktop.components.theme import (
    ACCENT,
    BACKGROUND,
    GREEN,
    MUTED,
)
from gow1_local_controller.presentation.desktop.components.tool_card import ToolCard


class Dashboard(ttk.Frame):
    """Show validated resources and expose existing scan/write operations."""

    def __init__(
        self,
        master: tk.Misc,
        on_refresh: Callable[[], None],
        on_scan_start: Callable[[], None],
        on_scan_pause: Callable[[], None],
        on_restore_health: Callable[[], None],
        on_restore_magic: Callable[[], None],
        on_restore_rage: Callable[[], None],
        on_add_orbs: Callable[[str], None],
        on_open_scanner: Callable[[], None],
        on_open_diagnostic: Callable[[], None],
    ) -> None:
        super().__init__(master)
        self._card_columns = 0
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self._canvas = tk.Canvas(
            self,
            background=BACKGROUND,
            highlightthickness=0,
            borderwidth=0,
        )
        self._canvas.grid(row=0, column=0, sticky="nsew")
        self._scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self._canvas.yview
        )
        self._scrollbar.grid(row=0, column=1, sticky="ns")
        self._canvas.configure(yscrollcommand=self._scrollbar.set)
        self._content = ttk.Frame(self._canvas, padding=(20, 16, 20, 14))
        self._canvas_window = self._canvas.create_window(
            (0, 0), window=self._content, anchor="nw"
        )
        self._content.bind("<Configure>", self._update_scroll_region)
        self._canvas.bind("<Configure>", self._fit_content_width)
        PageHeader(
            self._content,
            eyebrow="GOW1 · PCSX2",
            title="Dashboard",
            subtitle="Estado del emulador y recursos verificados.",
            icon="⌂",
        ).grid(row=0, column=0, sticky="ew")

        self.connection_status = ConnectionStatus(self._content, on_refresh)
        self.connection_status.grid(row=1, column=0, sticky="ew", pady=(12, 9))
        self._build_scan_panel(on_scan_start, on_scan_pause)
        self._build_resource_cards()
        self._orb_amount = tk.StringVar(value="")
        self._build_resource_controls(
            on_restore_health, on_restore_magic, on_restore_rage, on_add_orbs
        )
        self._build_tools(on_open_scanner, on_open_diagnostic)

        footer = ttk.Frame(self._content, style="TFrame")
        footer.grid(row=8, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(
            footer,
            text="Los recursos se muestran solo después de una lectura validada.",
            style="Muted.TLabel",
            font=("Segoe UI", 8),
        ).pack(side="left")
        ttk.Label(
            footer,
            text="GOW1  /  PCSX2",
            style="Muted.TLabel",
            font=("Segoe UI Semibold", 8),
        ).pack(side="right")
        self.winfo_toplevel().bind("<Configure>", self._on_window_resize, add="+")
        self._layout_cards(2)

    def _build_scan_panel(
        self,
        on_scan_start: Callable[[], None],
        on_scan_pause: Callable[[], None],
    ) -> None:
        panel = ttk.Frame(self._content, padding=(13, 9), style="Panel.TFrame")
        panel.grid(row=2, column=0, sticky="ew")
        panel.columnconfigure(1, weight=1)
        self.scan_indicator = ttk.Label(
            panel, text="●", foreground=ACCENT, style="Card.TLabel"
        )
        self.scan_indicator.grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.scan_state_label = ttk.Label(
            panel,
            text="Escaneo automático iniciando…",
            style="Card.TLabel",
            font=("Segoe UI Semibold", 9),
        )
        self.scan_state_label.grid(row=0, column=1, sticky="w")
        self.pause_scan_button = ttk.Button(
            panel,
            text="Ⅱ  Pausar escaneo",
            style="Secondary.TButton",
            command=on_scan_pause,
        )
        self.pause_scan_button.grid(row=0, column=2, padx=(8, 0))
        self.start_scan_button = ttk.Button(
            panel,
            text="▶  Iniciar / reanudar",
            style="Tool.TButton",
            command=on_scan_start,
        )
        self.start_scan_button.grid(row=0, column=3, padx=(7, 0))
        self.resource_state_label = ttk.Label(
            panel,
            text="Sin lectura de recursos todavía.",
            style="Muted.TLabel",
            font=("Segoe UI", 8),
        )
        self.resource_state_label.grid(
            row=1, column=1, columnspan=3, sticky="w", pady=(4, 0)
        )

    def _build_resource_cards(self) -> None:
        section = ttk.Frame(self._content, style="TFrame")
        section.grid(row=3, column=0, sticky="ew", pady=(12, 6))
        section.columnconfigure(0, weight=1)
        ttk.Label(
            section,
            text="RECURSOS",
            style="Accent.TLabel",
            font=("Segoe UI Semibold", 9),
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            section,
            text="Valores reales · lectura directa validada",
            style="Muted.TLabel",
            font=("Segoe UI", 8),
        ).grid(row=0, column=1, sticky="e")

        self._cards = [
            ResourceCard(
                self._content,
                title="Vida",
                value="",
                unit="",
                accent=ACCENT,
                icon="✚",
                progress_style="Health.Horizontal.TProgressbar",
            ),
            ResourceCard(
                self._content,
                title="Magia",
                value="",
                unit="",
                accent="#61a7ff",
                icon="✧",
            ),
            ResourceCard(
                self._content,
                title="Furia de los dioses",
                value="",
                unit="",
                accent="#ff9b45",
                icon="ϟ",
            ),
            ResourceCard(
                self._content,
                title="Orbes rojos",
                value="",
                unit="",
                accent="#ef5965",
                icon="●",
            ),
        ]
        self._cards_frame = ttk.Frame(self._content, style="TFrame")
        self._cards_frame.grid(row=4, column=0, sticky="ew")

    def _build_resource_controls(
        self,
        on_restore_health: Callable[[], None],
        on_restore_magic: Callable[[], None],
        on_restore_rage: Callable[[], None],
        on_add_orbs: Callable[[str], None],
    ) -> None:
        controls = ttk.Frame(self._content, padding=(13, 10), style="Panel.TFrame")
        controls.grid(row=5, column=0, sticky="ew", pady=(8, 0))
        for column in (0, 1):
            controls.columnconfigure(column, weight=1, uniform="resource_controls")
        ttk.Label(
            controls,
            text="CONTROLES DE RECURSOS",
            style="Card.TLabel",
            font=("Segoe UI Semibold", 9),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 7))

        life = self._control_tile(controls, "VIDA", "Restaurar recurso")
        life.grid(row=1, column=0, sticky="ew", padx=(0, 5), pady=4)
        self.restore_health_button = ttk.Button(
            life,
            text="✚  Restaurar vida",
            style="Health.TButton",
            command=on_restore_health,
        )
        self.restore_health_button.pack(side="right")

        orbs = self._control_tile(controls, "ORBES ROJOS", "Añadir cantidad")
        orbs.grid(row=1, column=1, sticky="ew", padx=(5, 0), pady=4)
        self.add_orbs_button = ttk.Button(
            orbs,
            text="＋  Añadir orbes",
            style="Orbs.TButton",
            command=lambda: on_add_orbs(self._orb_amount.get()),
        )
        self.add_orbs_button.pack(side="right")
        self.orb_amount_entry = ttk.Entry(orbs, textvariable=self._orb_amount, width=9)
        self.orb_amount_entry.pack(side="right", padx=(8, 8))

        magic = self._control_tile(controls, "MAGIA", "Restaurar a 100.0")
        magic.grid(row=2, column=0, sticky="ew", padx=(0, 5), pady=4)
        self.restore_magic_button = ttk.Button(
            magic,
            text="✧  Restaurar magia",
            style="Magic.TButton",
            command=on_restore_magic,
        )
        self.restore_magic_button.pack(side="right")

        rage = self._control_tile(controls, "FURIA DE LOS DIOSES", "Restaurar a 100.0")
        rage.grid(row=2, column=1, sticky="ew", padx=(5, 0), pady=4)
        self.restore_rage_button = ttk.Button(
            rage,
            text="ϟ  Restaurar furia",
            style="Rage.TButton",
            command=on_restore_rage,
        )
        self.restore_rage_button.pack(side="right")

        self.operation_status_label = ttk.Label(
            controls,
            text="Cada escritura requiere confirmación y lectura de verificación.",
            style="Muted.TLabel",
            font=("Segoe UI", 8),
        )
        self.operation_status_label.grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(5, 0)
        )

    @staticmethod
    def _control_tile(master: ttk.Frame, title: str, subtitle: str) -> ttk.Frame:
        tile = ttk.Frame(master, padding=(9, 7), style="Raised.TFrame")
        label_frame = ttk.Frame(tile, style="Raised.TFrame")
        label_frame.pack(side="left", fill="x", expand=True)
        ttk.Label(
            label_frame,
            text=title,
            style="Raised.TLabel",
            font=("Segoe UI Semibold", 8),
        ).pack(anchor="w")
        ttk.Label(
            label_frame,
            text=subtitle,
            foreground=MUTED,
            background="#1d2129",
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(2, 0))
        return tile

    def _build_tools(
        self,
        on_open_scanner: Callable[[], None],
        on_open_diagnostic: Callable[[], None],
    ) -> None:
        heading = ttk.Frame(self._content, style="TFrame")
        heading.grid(row=6, column=0, sticky="ew", pady=(12, 6))
        ttk.Label(
            heading,
            text="HERRAMIENTAS",
            style="Accent.TLabel",
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w")
        tools = ttk.Frame(self._content, style="TFrame")
        tools.grid(row=7, column=0, sticky="ew")
        tools.columnconfigure((0, 1), weight=1, uniform="tool_cards")
        ToolCard(
            tools,
            title="Escáner de memoria",
            subtitle="Escaneo general · pendiente",
            description="La herramienta de escaneo general aún no está implementada.",
            icon="⌕",
            status="PENDIENTE",
            on_open=on_open_scanner,
        ).grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        ToolCard(
            tools,
            title="Diagnóstico de memoria",
            subtitle="Capturas Float32 verificadas",
            description="Compara direcciones candidatas entre estados del juego.",
            icon="⌘",
            status="INTEGRADO",
            on_open=on_open_diagnostic,
            active=True,
        ).grid(row=0, column=1, sticky="nsew", padx=(5, 0))

    def set_operation_pending(self, label: str) -> None:
        for button in (
            self.restore_health_button,
            self.restore_magic_button,
            self.restore_rage_button,
            self.add_orbs_button,
        ):
            button.configure(state="disabled")
        self.operation_status_label.configure(text=label, style="Warning.TLabel")

    def show_operation_result(self, result: ResourceWriteResult) -> None:
        for button in (
            self.restore_health_button,
            self.restore_magic_button,
            self.restore_rage_button,
            self.add_orbs_button,
        ):
            button.configure(state="normal")
        style = "Success.TLabel" if result.success else "Error.TLabel"
        self.operation_status_label.configure(text=result.message, style=style)
        if result.success and result.action.value == "add_red_orbs":
            self._orb_amount.set("")

    def set_scan_state(self, active: bool) -> None:
        if active:
            self.scan_state_label.configure(
                text=f"ESCANEO ACTIVO  ·  INTERVALO {RESOURCE_SCAN_INTERVAL_MS} ms"
            )
            self.scan_indicator.configure(foreground=GREEN)
            self.start_scan_button.configure(state="disabled")
            self.pause_scan_button.configure(state="normal")
        else:
            self.scan_state_label.configure(text="ESCANEO PAUSADO")
            self.scan_indicator.configure(foreground=ACCENT)
            self.start_scan_button.configure(state="normal")
            self.pause_scan_button.configure(state="disabled")

    def show_refresh_result(self, result: DashboardRefreshResult) -> None:
        """Render real read and synchronization state on the Tkinter thread."""
        labels = {
            DashboardReadState.NO_CONNECTION: "Sin conexión",
            DashboardReadState.EMULATOR_CLOSED: "Emulador cerrado",
            DashboardReadState.GAME_NOT_STARTED: "Juego no iniciado",
            DashboardReadState.GAME_PAUSED: "Juego pausado",
            DashboardReadState.UNSUPPORTED_GAME: "CRC no compatible",
            DashboardReadState.READ_OK: "Lectura correcta · valores reales",
            DashboardReadState.READ_ERROR: "Error de lectura",
            DashboardReadState.CANCELLED: "Lectura detenida",
        }
        self.resource_state_label.configure(
            text=f"{labels[result.state]}  ·  {result.message}",
            style=(
                "Success.TLabel"
                if result.state is DashboardReadState.READ_OK
                else "Error.TLabel"
                if result.state
                in {
                    DashboardReadState.NO_CONNECTION,
                    DashboardReadState.EMULATOR_CLOSED,
                    DashboardReadState.UNSUPPORTED_GAME,
                    DashboardReadState.READ_ERROR,
                }
                else "Muted.TLabel"
            ),
        )
        self.connection_status.set_memory_state(
            result.state is DashboardReadState.READ_OK,
            "sincronizada"
            if result.state is DashboardReadState.READ_OK
            else "sin sincronizar",
        )
        if result.state is DashboardReadState.GAME_PAUSED:
            return
        for card in self._cards:
            card.set_unavailable()

        resources = result.resources
        if resources is None:
            return
        if resources.health_current is not None and resources.health_max is not None:
            progress = resources.health_current / resources.health_max * 100
            self._cards[0].set_real_value(
                f"{resources.health_current:g}",
                f"/ {resources.health_max:g}",
                progress,
            )
        if resources.magic is not None:
            self._cards[1].set_real_value(f"{resources.magic:g}")
        if resources.rage is not None:
            self._cards[2].set_real_value(f"{resources.rage:g}")
        if resources.red_orbs is not None:
            self._cards[3].set_real_value(f"{resources.red_orbs:,}")

    def _on_window_resize(self, event: object) -> None:
        width = self._canvas.winfo_width()
        columns = 5 if width >= 1100 else 2
        self._layout_cards(columns)

    def _layout_cards(self, columns: int) -> None:
        if columns == self._card_columns:
            return
        for card in self._cards:
            card.grid_forget()
        positions: tuple[tuple[int, int, int], ...]
        if columns == 5:
            positions = ((0, 0, 2), (0, 2, 1), (0, 3, 1), (0, 4, 1))
            weights = 1
        else:
            positions = tuple((index // 2, index % 2, 1) for index in range(4))
            weights = 1
        for card, (row, column, span) in zip(self._cards, positions, strict=True):
            card.grid(
                row=row,
                column=column,
                columnspan=span,
                sticky="nsew",
                padx=(0, 5) if column == 0 else (5, 0),
                pady=(0, 7),
            )
        count = 5 if columns == 5 else 2
        for column in range(count):
            self._cards_frame.columnconfigure(column, weight=weights, uniform="metric")
        self._card_columns = columns

    def _update_scroll_region(self, event: tk.Event[tk.Misc]) -> None:
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _fit_content_width(self, event: tk.Event[tk.Misc]) -> None:
        self._canvas.itemconfigure(self._canvas_window, width=max(1, event.width))
