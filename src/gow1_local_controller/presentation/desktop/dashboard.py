"""Main dashboard showing demo resources and future tools."""

import tkinter as tk
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.connection_status import (
    ConnectionStatus,
)
from gow1_local_controller.presentation.desktop.components.resource_card import (
    ResourceCard,
)
from gow1_local_controller.presentation.desktop.components.theme import (
    ACCENT,
    TEXT,
)
from gow1_local_controller.presentation.desktop.components.tool_card import ToolCard


class Dashboard(ttk.Frame):
    """Responsive dashboard with sample-only game resource values."""

    def __init__(self, master: tk.Misc) -> None:
        """Compose the dashboard without depending on application services."""
        super().__init__(master, padding=(30, 25, 30, 24))
        self._card_columns = 0
        self.columnconfigure(0, weight=1)

        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        copy = ttk.Frame(header)
        copy.grid(row=0, column=0, sticky="w")
        ttk.Label(
            copy, text="DASHBOARD", foreground=ACCENT, font=("Segoe UI Semibold", 9)
        ).pack(anchor="w", pady=(0, 5))
        ttk.Label(copy, text="Resumen de partida", style="Title.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            copy,
            text="Estado y recursos del juego en un solo lugar.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(5, 0))
        ConnectionStatus(header).grid(row=0, column=1, sticky="e", padx=(18, 0))

        section = ttk.Frame(self)
        section.grid(row=1, column=0, sticky="ew", pady=(31, 12))
        section.columnconfigure(0, weight=1)
        ttk.Label(
            section, text="Recursos", foreground=TEXT, font=("Segoe UI Semibold", 13)
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            section,
            text="Todos los valores son de demostración",
            style="Muted.TLabel",
            font=("Segoe UI", 8),
        ).grid(row=0, column=1, sticky="e")

        self._cards = [
            ResourceCard(
                self, title="Vida", value="850", unit="/ 1000", accent="#e65c65"
            ),
            ResourceCard(
                self, title="Magia", value="420", unit="/ 600", accent="#6f9cf4"
            ),
            ResourceCard(self, title="Furia", value="68", unit="%", accent="#efa34f"),
            ResourceCard(
                self, title="Orbes rojos", value="12 480", unit="", accent="#de5960"
            ),
        ]
        self._cards_frame = ttk.Frame(self)
        self._cards_frame.grid(row=2, column=0, sticky="ew")
        self.winfo_toplevel().bind("<Configure>", self._on_window_resize, add="+")
        self._layout_cards(4)

        tools_header = ttk.Frame(self)
        tools_header.grid(row=3, column=0, sticky="ew", pady=(30, 12))
        ttk.Label(
            tools_header,
            text="Herramientas",
            foreground=TEXT,
            font=("Segoe UI Semibold", 13),
        ).pack(anchor="w")
        ToolCard(self).grid(row=4, column=0, sticky="ew")

        footer = ttk.Frame(self)
        footer.grid(row=5, column=0, sticky="ew", pady=(24, 0))
        ttk.Label(
            footer,
            text="Modo de interfaz: demostración",
            style="Muted.TLabel",
            font=("Segoe UI", 8),
        ).pack(side="left")
        ttk.Label(
            footer, text="GOW1  /  PCSX2", style="Muted.TLabel", font=("Segoe UI", 8)
        ).pack(side="right")

    def _on_window_resize(self, event: object) -> None:
        """Switch to a two-column card layout when space is limited."""
        width = self.winfo_toplevel().winfo_width()
        columns = 4 if width >= 1080 else 2
        self._layout_cards(columns)

    def _layout_cards(self, columns: int) -> None:
        """Place resource cards in equal-width responsive columns."""
        if columns == self._card_columns:
            return
        for index, card in enumerate(self._cards):
            card.grid_forget()
            card.grid(
                row=index // columns,
                column=index % columns,
                sticky="nsew",
                padx=(0, 10),
                pady=(0, 10),
            )
        for column in range(4):
            self._cards_frame.columnconfigure(
                column, weight=1 if column < columns else 0, uniform="resource"
            )
        self._card_columns = columns
