"""Dark color palette and ttk styling for the desktop interface."""

import tkinter as tk
from tkinter import ttk

BACKGROUND = "#101216"
SURFACE = "#191c22"
SURFACE_RAISED = "#20242c"
BORDER = "#2b303a"
TEXT = "#f4f5f7"
MUTED = "#9299a6"
ACCENT = "#c83c46"
GREEN = "#42bd87"


def configure_theme(root: tk.Tk) -> None:
    """Apply the application's dark palette to standard ttk widgets."""
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(background=BACKGROUND)

    style.configure("TFrame", background=BACKGROUND)
    style.configure("Surface.TFrame", background=SURFACE)
    style.configure("Raised.TFrame", background=SURFACE_RAISED)
    style.configure(
        "TLabel", background=BACKGROUND, foreground=TEXT, font=("Segoe UI", 10)
    )
    style.configure("Muted.TLabel", background=BACKGROUND, foreground=MUTED)
    style.configure("Card.TLabel", background=SURFACE, foreground=TEXT)
    style.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED)
    style.configure(
        "CardValue.TLabel",
        background=SURFACE,
        foreground=TEXT,
        font=("Segoe UI Semibold", 23),
    )
    style.configure(
        "Brand.TLabel",
        background=BACKGROUND,
        foreground=TEXT,
        font=("Segoe UI Semibold", 17),
    )
    style.configure(
        "Eyebrow.TLabel",
        background=BACKGROUND,
        foreground=MUTED,
        font=("Segoe UI Semibold", 9),
    )
    style.configure(
        "Title.TLabel",
        background=BACKGROUND,
        foreground=TEXT,
        font=("Segoe UI Semibold", 25),
    )
    style.configure(
        "Subtitle.TLabel",
        background=BACKGROUND,
        foreground=MUTED,
        font=("Segoe UI", 10),
    )
    style.configure(
        "Nav.TButton",
        background=BACKGROUND,
        foreground=MUTED,
        anchor="w",
        padding=(12, 10),
        borderwidth=0,
    )
    style.map(
        "Nav.TButton",
        background=[("active", SURFACE_RAISED)],
        foreground=[("active", TEXT)],
    )
    style.configure(
        "ActiveNav.TButton",
        background=SURFACE_RAISED,
        foreground=TEXT,
        anchor="w",
        padding=(12, 10),
        borderwidth=0,
    )
    style.configure(
        "Tool.TButton",
        background=SURFACE_RAISED,
        foreground=TEXT,
        padding=(12, 9),
        borderwidth=0,
    )
    style.map("Tool.TButton", background=[("active", "#2a303a")])
