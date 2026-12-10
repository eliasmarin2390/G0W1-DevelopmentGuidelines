"""Visual-only PCSX2 connection indicator."""

import tkinter as tk
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.theme import MUTED, SURFACE


class ConnectionStatus(ttk.Frame):
    """Show an explicit disconnected demonstration state."""

    def __init__(self, master: tk.Misc) -> None:
        """Create a status badge; no emulator connection is attempted."""
        super().__init__(master, padding=(13, 9), style="Surface.TFrame")
        ttk.Label(
            self,
            text="●",
            foreground="#e0a34c",
            background=SURFACE,
            font=("Segoe UI", 10),
        ).pack(side="left", padx=(0, 8))
        text = ttk.Frame(self, style="Surface.TFrame")
        text.pack(side="left")
        ttk.Label(
            text, text="PCSX2", style="Card.TLabel", font=("Segoe UI Semibold", 9)
        ).pack(anchor="w")
        ttk.Label(
            text,
            text="Sin conexión · demostración",
            foreground=MUTED,
            background=SURFACE,
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(2, 0))
