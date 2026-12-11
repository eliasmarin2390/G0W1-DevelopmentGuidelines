"""Capture Float32 values at user-provided EE offsets without writing memory."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from typing import Protocol

from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.application.models.memory_diagnostic import (
    MemoryCandidateReading,
    MemoryDiagnosticResult,
)
from gow1_local_controller.application.ports.game_resource_reader import (
    EE_MAIN_RAM_SIZE,
    GameMemoryReadError,
    GameResourceReader,
)
from gow1_local_controller.application.use_cases.read_game_resources import (
    SUPPORTED_GAME_CRC,
)


class _StatusQuery(Protocol):
    def execute(self) -> EmulatorSnapshot: ...


class _ProcessProbe(Protocol):
    def is_running(self) -> bool: ...


class DiagnoseMemoryCandidates:
    """Read candidate Float32 offsets after validating PCSX2 and game CRC."""

    def __init__(
        self,
        status_query: _StatusQuery,
        process_probe: _ProcessProbe,
        reader_factory: Callable[[], GameResourceReader],
    ) -> None:
        self._status_query = status_query
        self._process_probe = process_probe
        self._reader_factory = reader_factory

    def execute(
        self,
        label: str,
        addresses: Iterable[int],
        is_cancelled: Callable[[], bool] | None = None,
    ) -> MemoryDiagnosticResult:
        """Take a labeled read-only sample for unique, bounded EE offsets."""
        normalized_label = label.strip()
        candidates = tuple(dict.fromkeys(addresses))
        if not normalized_label:
            return self._failure(label, None, (), "Indica el estado de la partida.")
        if not candidates:
            return self._failure(
                normalized_label, None, (), "Indica al menos una dirección candidata."
            )
        for address in candidates:
            if isinstance(address, bool) or not isinstance(address, int):
                return self._failure(
                    normalized_label, None, (), "Las direcciones deben ser enteros."
                )
            if address < 0 or address + 4 > EE_MAIN_RAM_SIZE:
                return self._failure(
                    normalized_label,
                    None,
                    (),
                    f"La dirección 0x{address:X} excede EE RAM.",
                )
        if self._cancelled(is_cancelled):
            return self._failure(normalized_label, None, (), "Captura cancelada.")

        try:
            if not self._process_probe.is_running():
                return self._failure(
                    normalized_label, None, (), "No se encontró PCSX2."
                )
            snapshot = self._status_query.execute()
        except Exception as exc:
            return self._failure(
                normalized_label, None, (), f"No se pudo consultar PCSX2: {exc}"
            )
        if self._cancelled(is_cancelled):
            return self._failure(normalized_label, None, (), "Captura cancelada.")
        if snapshot.state is EmulatorRunState.SHUTDOWN:
            return self._failure(
                normalized_label, snapshot.game_crc, (), "No hay un juego activo."
            )
        if not snapshot.game_title or not snapshot.game_crc:
            return self._failure(
                normalized_label,
                snapshot.game_crc,
                (),
                "PINE no confirmó un juego activo.",
            )
        crc = snapshot.game_crc.strip().upper()
        if crc != SUPPORTED_GAME_CRC:
            return self._failure(normalized_label, crc, (), f"CRC no admitido: {crc}.")

        readings: list[MemoryCandidateReading] = []
        try:
            with self._reader_factory() as reader:
                for address in candidates:
                    if self._cancelled(is_cancelled):
                        return self._failure(
                            normalized_label, crc, tuple(readings), "Captura cancelada."
                        )
                    try:
                        value = reader.read_float32(address)
                        if not math.isfinite(value):
                            raise ValueError("El Float32 leído no es finito.")
                    except Exception as exc:
                        readings.append(MemoryCandidateReading(address, None, str(exc)))
                    else:
                        readings.append(MemoryCandidateReading(address, value))
        except GameMemoryReadError as exc:
            return self._failure(normalized_label, crc, tuple(readings), str(exc))
        except Exception as exc:
            return self._failure(
                normalized_label,
                crc,
                tuple(readings),
                f"Falló la sesión EEmem: {exc}",
            )

        failed = sum(reading.value is None for reading in readings)
        message = (
            f"Captura completa: {len(readings) - failed}/"
            f"{len(readings)} lecturas válidas."
        )
        return MemoryDiagnosticResult(normalized_label, crc, tuple(readings), message)

    @staticmethod
    def _cancelled(is_cancelled: Callable[[], bool] | None) -> bool:
        return is_cancelled is not None and is_cancelled()

    @staticmethod
    def _failure(
        label: str,
        crc: str | None,
        readings: tuple[MemoryCandidateReading, ...],
        message: str,
    ) -> MemoryDiagnosticResult:
        return MemoryDiagnosticResult(label, crc, readings, message)
