"""Dark color palette and ttk styling for the desktop interface."""

import tkinter as tk
from tkinter import ttk

BACKGROUND = "#0b0d11"
SURFACE = "#15181e"
SURFACE_RAISED = "#1d2129"
BORDER = "#303641"
TEXT = "#f3f2ed"
MUTED = "#9da3ae"
ACCENT = "#efb72f"
ACCENT_BRIGHT = "#ffd166"
GREEN = "#2ec995"
RED = "#ef5965"
BLUE = "#61a7ff"
ORANGE = "#ff9b45"


def configure_theme(root: tk.Tk) -> None:
    """Apply the application's dark palette to standard ttk widgets."""
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(background=BACKGROUND)

    style.configure("TFrame", background=BACKGROUND)
    style.configure("Surface.TFrame", background=SURFACE)
    style.configure(
        "Panel.TFrame",
        background=SURFACE,
        bordercolor=BORDER,
        relief="solid",
        borderwidth=1,
    )
    style.configure("Raised.TFrame", background=SURFACE_RAISED)
    style.configure("Gold.TFrame", background="#272318")
    style.configure(
        "TLabel", background=BACKGROUND, foreground=TEXT, font=("Segoe UI", 10)
    )
    style.configure("Muted.TLabel", background=BACKGROUND, foreground=MUTED)
    style.configure("Card.TLabel", background=SURFACE, foreground=TEXT)
    style.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED)
    style.configure("Raised.TLabel", background=SURFACE_RAISED, foreground=TEXT)
    style.configure("Accent.TLabel", background=BACKGROUND, foreground=ACCENT)
    style.configure("GoldCard.TLabel", background="#272318", foreground=ACCENT_BRIGHT)
    style.configure("Success.TLabel", background=SURFACE, foreground=GREEN)
    style.configure("Error.TLabel", background=SURFACE, foreground=RED)
    style.configure("Warning.TLabel", background=SURFACE, foreground=ACCENT)
    style.configure(
        "CardValue.TLabel",
        background=SURFACE,
        foreground=TEXT,
        font=("Segoe UI Semibold", 25),
    )
    style.configure(
        "Brand.TLabel",
        background=BACKGROUND,
        foreground=ACCENT_BRIGHT,
        font=("Segoe UI Semibold", 19),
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
        font=("Segoe UI Semibold", 23),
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
        foreground=ACCENT_BRIGHT,
        anchor="w",
        padding=(12, 10),
        borderwidth=1,
        bordercolor="#725718",
        font=("Segoe UI Semibold", 9),
    )
    style.configure(
        "Tool.TButton",
        background=ACCENT,
        foreground="#17140b",
        padding=(14, 10),
        borderwidth=1,
        bordercolor="#d49b1f",
        focusthickness=1,
        focuscolor=ACCENT_BRIGHT,
        font=("Segoe UI Semibold", 9),
    )
    style.map(
        "Tool.TButton",
        background=[("disabled", "#37332a"), ("active", ACCENT_BRIGHT)],
        foreground=[("disabled", "#96918a"), ("active", "#17140b")],
    )
    style.configure(
        "Secondary.TButton",
        background=SURFACE_RAISED,
        foreground=TEXT,
        padding=(12, 9),
        borderwidth=1,
        bordercolor=BORDER,
        font=("Segoe UI Semibold", 9),
    )
    style.map(
        "Secondary.TButton",
        background=[("disabled", SURFACE), ("active", "#2a303a")],
        foreground=[("disabled", MUTED), ("active", TEXT)],
    )
    for style_name, color, foreground in (
        ("Health", ACCENT, "#17140b"),
        ("Magic", BLUE, "#0a1422"),
        ("Rage", ORANGE, "#211305"),
        ("Orbs", RED, "#220b0e"),
    ):
        style.configure(
            f"{style_name}.TButton",
            background=color,
            foreground=foreground,
            padding=(12, 9),
            borderwidth=1,
            bordercolor=color,
            font=("Segoe UI Semibold", 9),
        )
        style.map(
            f"{style_name}.TButton",
            background=[("disabled", SURFACE_RAISED), ("active", ACCENT_BRIGHT)],
        )
    style.configure(
        "TEntry",
        fieldbackground=SURFACE_RAISED,
        foreground=TEXT,
        insertcolor=ACCENT_BRIGHT,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        padding=(8, 6),
    )
    style.configure(
        "Treeview",
        background=SURFACE,
        fieldbackground=SURFACE,
        foreground=TEXT,
        bordercolor=BORDER,
        rowheight=28,
        font=("Segoe UI", 9),
    )
    style.configure(
        "Treeview.Heading",
        background=SURFACE_RAISED,
        foreground=ACCENT_BRIGHT,
        bordercolor=BORDER,
        font=("Segoe UI Semibold", 9),
    )
    style.map(
        "Treeview",
        background=[("selected", "#4b3b16")],
        foreground=[("selected", TEXT)],
    )
    for style_name, color in (
        ("Health", ACCENT),
        ("Magic", BLUE),
        ("Rage", ORANGE),
        ("Orbs", RED),
    ):
        style.configure(
            f"{style_name}.Horizontal.TProgressbar",
            troughcolor=SURFACE_RAISED,
            background=color,
            bordercolor=BORDER,
            lightcolor=color,
            darkcolor=color,
        )
