"""Tkinter page for comparing user-supplied memory candidate samples."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from gow1_local_controller.application.models.memory_diagnostic import (
    MemoryDiagnosticResult,
)
from gow1_local_controller.application.ports.game_resource_reader import (
    EE_MAIN_RAM_SIZE,
)
from gow1_local_controller.presentation.desktop.components.page_header import PageHeader
from gow1_local_controller.presentation.desktop.components.theme import MUTED


def parse_candidate_addresses(text: str) -> tuple[int, ...]:
    """Parse user-entered EE offsets without supplying assumed candidates."""
    tokens = text.replace(",", " ").replace(";", " ").split()
    if not tokens:
        raise ValueError("Introduce al menos un offset EE, por ejemplo 0x00123456.")
    addresses: list[int] = []
    for token in tokens:
        try:
            address = int(token, 0)
        except ValueError as exc:
            raise ValueError(f"Offset inválido: {token}.") from exc
        if not 0 <= address <= EE_MAIN_RAM_SIZE - 4:
            raise ValueError(f"El offset {token} queda fuera de EE RAM.")
        if address not in addresses:
            addresses.append(address)
    return tuple(addresses)


class MemoryDiagnosticPage(ttk.Frame):
    """Capture and retain samples without changing dashboard or scanner pages."""

    def __init__(self, master: tk.Misc, on_capture: Callable[[], None]) -> None:
        super().__init__(master, padding=(24, 20, 24, 18))
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        PageHeader(
            self,
            eyebrow="Herramienta integrada · solo lectura",
            title="Diagnóstico de memoria",
            subtitle=(
                "Compara offsets EE candidatos en distintos estados del juego; "
                "no se realizan escrituras."
            ),
            icon="⌘",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 16))

        form = ttk.Frame(self, padding=14, style="Panel.TFrame")
        form.grid(row=1, column=0, sticky="ew")
        form.columnconfigure(1, weight=1)
        ttk.Label(form, text="Estado de la partida", style="Card.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 12), pady=(0, 8)
        )
        self.state_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.state_var).grid(
            row=0, column=1, sticky="ew", pady=(0, 8)
        )
        ttk.Label(form, text="Offsets EE candidatos", style="Card.TLabel").grid(
            row=1, column=0, sticky="w", padx=(0, 12)
        )
        self.addresses_var = tk.StringVar()
        ttk.Entry(form, textvariable=self.addresses_var).grid(
            row=1, column=1, sticky="ew"
        )
        self.capture_button = ttk.Button(
            form,
            text="Capturar valores",
            style="Tool.TButton",
            command=on_capture,
        )
        self.capture_button.grid(row=0, column=2, rowspan=2, padx=(12, 0))
        ttk.Label(
            form,
            text=(
                "Acepta hexadecimal (0x...) o decimal; separa offsets con comas "
                "o espacios."
            ),
            style="Muted.TLabel",
            font=("Segoe UI", 8),
        ).grid(row=2, column=1, sticky="w", pady=(6, 0))

        self.status_label = ttk.Label(
            self,
            text="Aún no hay capturas. Los offsets no se generan automáticamente.",
            style="Muted.TLabel",
            wraplength=900,
        )
        self.status_label.grid(row=2, column=0, sticky="new", pady=(12, 7))

        table_frame = ttk.Frame(self)
        table_frame.grid(row=3, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        self.samples = ttk.Treeview(
            table_frame,
            columns=("sample", "state", "address", "value", "result"),
            show="headings",
            height=14,
        )
        for column, heading, width in (
            ("sample", "Muestra", 70),
            ("state", "Estado del juego", 180),
            ("address", "Offset EE", 140),
            ("value", "Float32", 130),
            ("result", "Resultado", 300),
        ):
            self.samples.heading(column, text=heading)
            self.samples.column(column, width=width, anchor="w")
        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.samples.yview
        )
        self.samples.configure(yscrollcommand=scrollbar.set)
        self.samples.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self._sample_count = 0

    def set_capture_pending(self, pending: bool) -> None:
        self.capture_button.configure(state="disabled" if pending else "normal")
        if pending:
            self.status_label.configure(text="Captura en cola; lectura serializada…")

    def show_error(self, message: str) -> None:
        self.status_label.configure(text=message, foreground="#ef747c")

    def show_result(self, result: MemoryDiagnosticResult) -> None:
        self.set_capture_pending(False)
        self.status_label.configure(
            text=(f"CRC {result.game_crc or 'no disponible'} · {result.message}"),
            foreground="#58c994" if result.readings else MUTED,
        )
        if not result.readings:
            return
        self._sample_count += 1
        for reading in result.readings:
            value = "—" if reading.value is None else f"{reading.value:.9g}"
            error = reading.error or "Lectura válida"
            self.samples.insert(
                "",
                "end",
                values=(
                    self._sample_count,
                    result.label,
                    f"0x{reading.address:08X}",
                    value,
                    error,
                ),
            )
