"""Reusable compact page heading with clear visual hierarchy."""

import tkinter as tk
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.theme import ACCENT


class PageHeader(ttk.Frame):
    """Render an eyebrow, title and optional subtitle consistently."""

    def __init__(
        self,
        master: tk.Misc,
        *,
        eyebrow: str,
        title: str,
        subtitle: str = "",
        icon: str = "◈",
    ) -> None:
        super().__init__(master, style="TFrame")
        self.columnconfigure(1, weight=1)
        icon_badge = ttk.Frame(self, padding=(10, 8), style="Gold.TFrame")
        icon_badge.grid(row=0, column=0, rowspan=3, sticky="n", padx=(0, 12))
        ttk.Label(
            icon_badge,
            text=icon,
            foreground=ACCENT,
            background="#272318",
            font=("Segoe UI Symbol", 16),
        ).pack()
        ttk.Label(
            self,
            text=eyebrow.upper(),
            style="Accent.TLabel",
            font=("Segoe UI Semibold", 8),
        ).grid(row=0, column=1, sticky="w", pady=(0, 2))
        ttk.Label(self, text=title, style="Title.TLabel").grid(
            row=1, column=1, sticky="w"
        )
        if subtitle:
            ttk.Label(
                self,
                text=subtitle,
                style="Subtitle.TLabel",
                wraplength=850,
            ).grid(row=2, column=1, sticky="w", pady=(3, 0))
