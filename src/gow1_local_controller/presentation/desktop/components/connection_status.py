"""PCSX2 connection and loaded game status panel."""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.presentation.desktop.components.theme import (
    ACCENT,
    GREEN,
    MUTED,
    RED,
    SURFACE,
    SURFACE_RAISED,
)


class ConnectionStatus(ttk.Frame):
    """Display the latest explicit PCSX2 status query and refresh control."""

    def __init__(self, master: tk.Misc, on_refresh: Callable[[], None]) -> None:
        """Build the status panel without initiating a network request."""
        super().__init__(master, padding=(16, 14), style="Panel.TFrame")
        self.columnconfigure(0, weight=1)

        heading = ttk.Frame(self, style="Surface.TFrame")
        heading.grid(row=0, column=0, sticky="ew")
        heading.columnconfigure(1, weight=1)
        ttk.Label(
            heading,
            text="▰",
            foreground=ACCENT,
            background=SURFACE,
            font=("Segoe UI Symbol", 17),
        ).grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 10))
        title = ttk.Frame(heading, style="Surface.TFrame")
        title.grid(row=0, column=1, sticky="w")
        ttk.Label(
            title,
            text="CONEXIÓN PCSX2",
            style="Card.TLabel",
            font=("Segoe UI Semibold", 10),
        ).pack(anchor="w")
        self.connection_label = ttk.Label(
            title,
            text="Desconectado",
            foreground=RED,
            background=SURFACE,
            font=("Segoe UI Semibold", 8),
        )
        self.connection_label.pack(anchor="w", pady=(3, 0))
        self.state_label = ttk.Label(
            heading,
            text="Estado: sin consultar",
            style="CardMuted.TLabel",
            font=("Segoe UI", 8),
        )
        self.state_label.grid(row=0, column=2, sticky="w", padx=(18, 0))
        self.memory_sync_label = ttk.Label(
            heading,
            text="MEMORIA · SIN SINCRONIZAR",
            foreground=MUTED,
            background=SURFACE,
            font=("Segoe UI Semibold", 7),
        )
        self.memory_sync_label.grid(row=1, column=1, sticky="w", pady=(5, 0))
        self.refresh_button = ttk.Button(
            heading,
            text="↻  Conectar / actualizar",
            style="Tool.TButton",
            command=on_refresh,
        )
        self.refresh_button.grid(row=0, column=3, rowspan=2, sticky="e", padx=(14, 0))

        metadata = ttk.Frame(self, style="Surface.TFrame")
        metadata.grid(row=1, column=0, sticky="ew", pady=(13, 0))
        metadata.columnconfigure((0, 1), weight=1, uniform="metadata")
        self.version_label = self._add_metadata_card(metadata, 0, 0, "EMULADOR")
        self.title_label = self._add_metadata_card(metadata, 0, 1, "JUEGO DETECTADO")
        self.serial_label = self._add_metadata_card(metadata, 1, 0, "SERIAL DEL JUEGO")
        self.crc_label = self._add_metadata_card(metadata, 1, 1, "CÓDIGO CRC")
        self.error_label = ttk.Label(
            self,
            text="",
            foreground="#ef747c",
            background=SURFACE,
            font=("Segoe UI", 8),
            wraplength=500,
        )
        self.error_label.grid(row=2, column=0, sticky="w", pady=(8, 0))

    @staticmethod
    def _add_metadata_card(
        master: ttk.Frame, row: int, column: int, label: str
    ) -> ttk.Label:
        """Create one compact metadata tile and return its value label."""
        card = ttk.Frame(master, padding=(10, 7), style="Raised.TFrame")
        card.grid(
            row=row,
            column=column,
            sticky="ew",
            padx=(0, 6) if column == 0 else (6, 0),
            pady=(0, 6),
        )
        ttk.Label(
            card,
            text=label,
            foreground=MUTED,
            background=SURFACE_RAISED,
            font=("Segoe UI Semibold", 7),
        ).pack(anchor="w")
        value = ttk.Label(
            card,
            text="—",
            style="Raised.TLabel",
            font=("Segoe UI Semibold", 9),
        )
        value.pack(anchor="w", pady=(3, 0))
        return value

    def set_memory_state(self, synchronized: bool, label: str) -> None:
        """Show the last real memory-read state without animating activity."""
        self.memory_sync_label.configure(
            text=f"MEMORIA · {label.upper()}",
            foreground=GREEN if synchronized else MUTED,
        )

    def set_connecting(self) -> None:
        """Show an in-progress state and prevent duplicate refresh requests."""
        self.connection_label.configure(text="Conectando…", foreground=ACCENT)
        self.state_label.configure(text="Estado: consultando PCSX2…")
        self.error_label.configure(text="")
        self.refresh_button.configure(state="disabled")

    def show_snapshot(self, snapshot: EmulatorSnapshot) -> None:
        """Render a successful status response on the Tkinter thread."""
        state_labels = {
            EmulatorRunState.RUNNING: "Ejecutándose",
            EmulatorRunState.PAUSED: "Pausado",
            EmulatorRunState.SHUTDOWN: "Apagado",
        }
        self.connection_label.configure(text="Conectado", foreground=GREEN)
        self.state_label.configure(text=f"Estado: {state_labels[snapshot.state]}")
        self.version_label.configure(text=snapshot.version or "Desconocida")
        self.title_label.configure(text=snapshot.game_title or "Sin juego cargado")
        self.serial_label.configure(text=snapshot.game_serial or "—")
        self.crc_label.configure(text=snapshot.game_crc or "—")
        self.error_label.configure(text="")
        self.refresh_button.configure(state="normal")

    def show_error(self, message: str) -> None:
        """Show a failed query without affecting the application window."""
        self.connection_label.configure(text="Desconectado", foreground=RED)
        self.state_label.configure(text="Estado: no disponible")
        self.version_label.configure(text="—")
        self.title_label.configure(text="—")
        self.serial_label.configure(text="—")
        self.crc_label.configure(text="—")
        self.error_label.configure(text=message)
        self.refresh_button.configure(state="normal")

    def show_emulator_closed(self) -> None:
        """Show that the PCSX2 process disappeared after PINE responded."""
        self.connection_label.configure(text="Emulador cerrado", foreground=RED)
        self.state_label.configure(text="Estado: proceso PCSX2 no encontrado")
        self.version_label.configure(text="—")
        self.title_label.configure(text="—")
        self.serial_label.configure(text="—")
        self.crc_label.configure(text="—")
        self.error_label.configure(text="Vuelve a iniciar PCSX2 y actualiza el estado.")
        self.refresh_button.configure(state="normal")
