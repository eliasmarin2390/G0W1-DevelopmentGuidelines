"""Resource value card for demonstration data."""

import tkinter as tk
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.theme import SURFACE


class ResourceCard(ttk.Frame):
    """Display a resource sample that is explicitly marked as demonstration."""

    def __init__(
        self, master: tk.Misc, *, title: str, value: str, unit: str, accent: str
    ) -> None:
        """Build a compact card with a colored marker and sample value."""
        super().__init__(master, padding=(17, 16), style="Surface.TFrame")
        self.configure(borderwidth=1, relief="solid")
        ttk.Label(
            self, text="●", foreground=accent, background=SURFACE, font=("Segoe UI", 9)
        ).pack(anchor="w")
        ttk.Label(
            self, text=title, style="CardMuted.TLabel", font=("Segoe UI Semibold", 10)
        ).pack(anchor="w", pady=(12, 0))
        line = ttk.Frame(self, style="Surface.TFrame")
        line.pack(fill="x", anchor="w", pady=(5, 0))
        ttk.Label(line, text=value, style="CardValue.TLabel").pack(side="left")
        ttk.Label(line, text=unit, style="CardMuted.TLabel").pack(
            side="left", padx=(7, 0), pady=(8, 0)
        )
        ttk.Label(
            self,
            text="VALOR DE DEMOSTRACIÓN",
            foreground=accent,
            background=SURFACE,
            font=("Segoe UI Semibold", 7),
        ).pack(anchor="w", pady=(10, 0))
