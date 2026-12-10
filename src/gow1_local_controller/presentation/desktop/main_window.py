"""Application window entry point for the Tkinter desktop interface."""

import tkinter as tk
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.sidebar import Sidebar
from gow1_local_controller.presentation.desktop.components.theme import (
    BACKGROUND,
    MUTED,
    configure_theme,
)
from gow1_local_controller.presentation.desktop.dashboard import Dashboard


class MainWindow(tk.Tk):
    """Root window for GOW1 Local Controller."""

    def __init__(self) -> None:
        """Initialize the window and its presentation-only widgets."""
        super().__init__()
        self.title("GOW1 Local Controller")
        self.geometry("1180x760")
        self.minsize(860, 620)
        self.configure(background=BACKGROUND)
        configure_theme(self)

        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        content = ttk.Frame(self)
        content.grid(row=0, column=1, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)

        dashboard = Dashboard(content)
        dashboard.grid(row=0, column=0, sticky="nsew")
        scanner_page = self._create_scanner_page(content)
        self._pages: dict[str, ttk.Frame] = {
            "dashboard": dashboard,
            "scanner": scanner_page,
        }

        Sidebar(self, self._show_page).grid(row=0, column=0, sticky="nsw")
        self._show_page("dashboard")

    def _create_scanner_page(self, master: ttk.Frame) -> ttk.Frame:
        """Build an informational placeholder without accessing game memory."""
        page = ttk.Frame(master, padding=(30, 25, 30, 24))
        ttk.Label(
            page,
            text="HERRAMIENTAS",
            foreground="#c83c46",
            font=("Segoe UI Semibold", 9),
        ).pack(anchor="w", pady=(0, 5))
        ttk.Label(
            page,
            text="Escáner de memoria",
            style="Title.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            page,
            text="Esta herramienta todavía no está implementada.",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(8, 0))

        notice = ttk.Frame(page, padding=18, style="Surface.TFrame")
        notice.pack(fill="x", pady=(30, 0))
        ttk.Label(
            notice,
            text="Acceso a memoria desactivado",
            style="Card.TLabel",
            font=("Segoe UI Semibold", 11),
        ).pack(anchor="w")
        ttk.Label(
            notice,
            text=(
                "La interfaz está en demostración. "
                "No se conecta a PCSX2 ni lee memoria."
            ),
            foreground=MUTED,
            background="#191c22",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(6, 0))
        ttk.Label(
            page,
            text="GOW1  /  PCSX2",
            foreground=MUTED,
            font=("Segoe UI", 8),
        ).pack(side="bottom", anchor="e")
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
    """Create and run the desktop application directly from this module."""
    window = MainWindow()
    window.mainloop()


if __name__ == "__main__":
    main()
