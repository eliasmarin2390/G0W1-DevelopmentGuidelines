"""Reusable navigation card for existing desktop tools."""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.theme import (
    ACCENT,
    GREEN,
    SURFACE_RAISED,
)


class ToolCard(ttk.Frame):
    """Present a tool's real implementation state and its existing route."""

    def __init__(
        self,
        master: tk.Misc,
        *,
        title: str,
        subtitle: str,
        description: str,
        icon: str,
        status: str,
        on_open: Callable[[], None],
        active: bool = False,
    ) -> None:
        super().__init__(master, padding=(12, 10), style="Panel.TFrame")
        self.configure(borderwidth=1, relief="solid")
        self.columnconfigure(1, weight=1)
        badge = ttk.Frame(self, padding=(9, 7), style="Gold.TFrame")
        badge.grid(row=0, column=0, rowspan=3, sticky="nw", padx=(0, 10))
        ttk.Label(
            badge,
            text=icon,
            foreground=ACCENT,
            background="#272318",
            font=("Segoe UI Symbol", 19),
        ).pack()
        ttk.Label(
            self,
            text=title,
            style="Card.TLabel",
            font=("Segoe UI Semibold", 10),
        ).grid(row=0, column=1, sticky="w")
        ttk.Label(
            self,
            text=subtitle,
            style="CardMuted.TLabel",
            font=("Segoe UI", 8),
        ).grid(row=1, column=1, sticky="w", pady=(2, 0))
        ttk.Label(
            self,
            text=description,
            style="CardMuted.TLabel",
            wraplength=340,
            justify="left",
            font=("Segoe UI", 8),
        ).grid(row=2, column=1, sticky="w", pady=(5, 0))
        status_color = GREEN if active else ACCENT
        ttk.Label(
            self,
            text=f"●  {status}",
            foreground=status_color,
            background=SURFACE_RAISED,
            font=("Segoe UI Semibold", 7),
            padding=(7, 4),
        ).grid(row=0, column=2, sticky="e", padx=(8, 0))
        ttk.Button(
            self,
            text="Abrir herramienta  ›",
            style="Secondary.TButton",
            command=on_open,
        ).grid(row=3, column=0, columnspan=3, sticky="ew", pady=(9, 0))
