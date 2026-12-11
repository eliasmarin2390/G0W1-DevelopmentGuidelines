"""Sidebar navigation for the local controller window."""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.theme import (
    ACCENT,
    MUTED,
)


class Sidebar(ttk.Frame):
    """Compact application navigation panel."""

    def __init__(self, master: tk.Misc, on_navigate: Callable[[str], None]) -> None:
        """Build navigation controls and connect them to the window router."""
        super().__init__(master, padding=(18, 22), style="TFrame")
        self.configure(width=218)
        self.grid_propagate(False)
        self._on_navigate = on_navigate
        self._navigation_buttons: dict[str, ttk.Button] = {}
        self._active_page = "dashboard"

        brand = ttk.Frame(self, style="TFrame")
        brand.pack(fill="x", pady=(0, 42))
        ttk.Label(brand, text="GOW1", style="Brand.TLabel").pack(anchor="w")
        ttk.Label(
            brand,
            text="LOCAL CONTROLLER",
            foreground=ACCENT,
            font=("Segoe UI Semibold", 8),
        ).pack(anchor="w", pady=(2, 0))

        ttk.Label(self, text="WORKSPACE", style="Eyebrow.TLabel").pack(
            anchor="w", pady=(0, 10)
        )
        self._add_navigation_button("dashboard", "▦   Dashboard")
        self._add_navigation_button("scanner", "⌕   Escáner de memoria")
        self._add_navigation_button("diagnostic", "◉   Diagnóstico de memoria")
        self._update_active_style()

        footer = ttk.Frame(self, style="TFrame")
        footer.pack(side="bottom", fill="x")
        ttk.Separator(footer).pack(fill="x", pady=(0, 15))
        ttk.Label(
            footer,
            text="PCSX2  ·  CONTROL LOCAL",
            foreground=MUTED,
            font=("Segoe UI", 8),
        ).pack(anchor="w")
        ttk.Label(
            footer,
            text="LECTURA LOCAL · PCSX2",
            foreground=ACCENT,
            font=("Segoe UI Semibold", 8),
        ).pack(anchor="w", pady=(6, 0))

    def _add_navigation_button(self, page: str, label: str) -> None:
        """Create and register a route button."""
        button = ttk.Button(
            self,
            text=label,
            style="Nav.TButton",
            command=self._navigation_command(page),
        )
        button.pack(fill="x", pady=(0, 4))
        self._navigation_buttons[page] = button

    def _navigation_command(self, page: str) -> Callable[[], None]:
        """Create a zero-argument callback for a navigation route."""

        def navigate() -> None:
            self._navigate(page)

        return navigate

    def _navigate(self, page: str) -> None:
        """Update the selected item and ask the window to show its page."""
        if page not in self._navigation_buttons:
            return
        self._active_page = page
        self._update_active_style()
        self._on_navigate(page)

    def _update_active_style(self) -> None:
        """Apply the active navigation style to the selected route."""
        for page, button in self._navigation_buttons.items():
            style = "ActiveNav.TButton" if page == self._active_page else "Nav.TButton"
            button.configure(style=style)
