"""Resource value card with explicit availability and provenance."""

import tkinter as tk
from tkinter import ttk

from gow1_local_controller.presentation.desktop.components.theme import (
    SURFACE,
    SURFACE_RAISED,
)


class ResourceCard(ttk.Frame):
    """Display one resource, marking it unavailable until it is validated."""

    def __init__(
        self,
        master: tk.Misc,
        *,
        title: str,
        value: str,
        unit: str,
        accent: str,
        icon: str,
        progress_style: str | None = None,
    ) -> None:
        """Build the card; initial values are placeholders, never samples."""
        super().__init__(master, padding=(15, 13), style="Panel.TFrame")
        self._accent = accent
        self._progress_style = progress_style
        self.configure(borderwidth=1, relief="solid")
        header = ttk.Frame(self, style="Surface.TFrame")
        header.pack(fill="x")
        ttk.Label(
            header,
            text=title.upper(),
            style="CardMuted.TLabel",
            font=("Segoe UI Semibold", 8),
        ).pack(side="left", anchor="w")
        badge = ttk.Frame(header, padding=(7, 5), style="Raised.TFrame")
        badge.pack(side="right")
        ttk.Label(
            badge,
            text=icon,
            foreground=accent,
            background=SURFACE_RAISED,
            font=("Segoe UI Symbol", 16),
        ).pack()
        line = ttk.Frame(self, style="Surface.TFrame")
        line.pack(fill="x", anchor="w", pady=(4, 0))
        self._value_label = ttk.Label(line, text="—", style="CardValue.TLabel")
        self._value_label.pack(side="left")
        self._unit_label = ttk.Label(line, text="", style="CardMuted.TLabel")
        self._unit_label.pack(side="left", padx=(8, 0), pady=(9, 0))
        self._progress: ttk.Progressbar | None = None
        if progress_style is not None:
            self._progress = ttk.Progressbar(
                self,
                maximum=100,
                mode="determinate",
                style=progress_style,
            )
            self._progress.pack(fill="x", pady=(10, 0))
            self._progress.pack_forget()
        self._provenance_label = ttk.Label(
            self,
            text="NO DISPONIBLE",
            foreground=accent,
            background=SURFACE,
            font=("Segoe UI Semibold", 7),
        )
        self._provenance_label.pack(anchor="w", pady=(8, 0))

    def set_unavailable(self) -> None:
        """Clear old values so failed or stale reads are never presented."""
        self._value_label.configure(text="—")
        self._unit_label.configure(text="")
        self._provenance_label.configure(text="NO DISPONIBLE", foreground=self._accent)
        if self._progress is not None:
            self._progress.pack_forget()

    def set_reading(self) -> None:
        """Show that a user-requested read is in progress."""
        self.set_unavailable()
        self._provenance_label.configure(text="LEYENDO…")

    def set_real_value(
        self, value: str, unit: str = "", progress: float | None = None
    ) -> None:
        """Display a value returned and validated by the resource use case."""
        self._value_label.configure(text=value)
        self._unit_label.configure(text=unit)
        self._provenance_label.configure(
            text="VALOR REAL · LEÍDO", foreground="#58c994"
        )
        if self._progress is not None and progress is not None:
            self._progress.configure(value=min(100.0, max(0.0, progress)))
            if not self._progress.winfo_manager():
                self._progress.pack(fill="x", pady=(10, 0))
