"""Card that advertises the future memory scanner."""

import tkinter as tk
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.theme import MUTED, SURFACE


class ToolCard(ttk.Frame):
    """Offer a disabled entry point to the not-yet-implemented scanner."""

    def __init__(self, master: tk.Misc) -> None:
        """Create the scanner preview without performing memory operations."""
        super().__init__(master, padding=(18, 17), style="Surface.TFrame")
        self.configure(borderwidth=1, relief="solid")
        heading = ttk.Frame(self, style="Surface.TFrame")
        heading.pack(fill="x")
        ttk.Label(
            heading,
            text="⌕",
            foreground="#8e82ed",
            background=SURFACE,
            font=("Segoe UI", 19),
        ).pack(side="left", padx=(0, 12))
        title = ttk.Frame(heading, style="Surface.TFrame")
        title.pack(side="left", fill="x", expand=True)
        ttk.Label(
            title,
            text="Escáner de memoria",
            style="Card.TLabel",
            font=("Segoe UI Semibold", 11),
        ).pack(anchor="w")
        ttk.Label(
            title,
            text="Herramienta de lectura futura",
            style="CardMuted.TLabel",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(3, 0))
        ttk.Button(
            self, text="Próximamente", style="Tool.TButton", state="disabled"
        ).pack(anchor="e", pady=(16, 0))
        ttk.Label(
            self,
            text="Sin acceso a memoria activo en esta demostración.",
            foreground=MUTED,
            background=SURFACE,
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(11, 0))
