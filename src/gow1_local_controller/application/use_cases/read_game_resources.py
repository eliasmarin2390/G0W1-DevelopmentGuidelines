"""CRC-gated, validated reads for the translated GOW1 resource layout."""

import math
from collections.abc import Callable

from gow1_local_controller.application.models.game_resources import GameResources
from gow1_local_controller.application.ports.game_resource_reader import (
    GameMemoryReadError,
    GameResourceReader,
)

SUPPORTED_GAME_CRC = "8D6A1BFC"
HEALTH_CURRENT_ADDRESS = 0x0072E368
HEALTH_MAX_ADDRESS = 0x0072E36C
MAGIC_ADDRESS = 0x00302D1C
RAGE_ADDRESS = 0x00302D20
RED_ORBS_ADDRESS = 0x00706158
_MAX_FLOAT_RESOURCE = 1_000_000.0


class ReadGameResources:
    """Read and validate candidate offsets for the supported game CRC."""

    def __init__(self, reader: GameResourceReader) -> None:
        """Store the direct-memory port; this use case does not use PINE."""
        self._reader = reader

    def execute(
        self, game_crc: str, is_cancelled: Callable[[], bool] | None = None
    ) -> GameResources:
        """Read supported resources; leave unverified values unavailable."""
        normalized_crc = game_crc.strip().upper()
        if normalized_crc != SUPPORTED_GAME_CRC:
            return self._unavailable(
                normalized_crc,
                f"CRC {normalized_crc or 'empty'} is not supported.",
            )

        issues: list[str] = []
        try:
            self._check_cancelled(is_cancelled)
            with self._reader as memory:
                self._check_cancelled(is_cancelled)
                current = self._read_float(
                    memory, HEALTH_CURRENT_ADDRESS, "vida actual", issues
                )
                self._check_cancelled(is_cancelled)
                maximum = self._read_float(
                    memory, HEALTH_MAX_ADDRESS, "vida máxima", issues
                )
                self._check_cancelled(is_cancelled)
                magic = self._read_float(memory, MAGIC_ADDRESS, "magia", issues)
                self._check_cancelled(is_cancelled)
                rage = self._read_float(memory, RAGE_ADDRESS, "furia", issues)
                self._check_cancelled(is_cancelled)
                orbs = self._read_orbs(memory, issues)
        except GameMemoryReadError as exc:
            return self._unavailable(normalized_crc, str(exc))

        if current is None or maximum is None or maximum <= 0 or current > maximum:
            current = None
            maximum = None
            if not any("vida" in issue.lower() for issue in issues):
                issues.append("Los valores de vida no son coherentes.")

        return GameResources(
            current, maximum, magic, rage, orbs, normalized_crc, tuple(issues)
        )

    @staticmethod
    def _read_float(
        memory: GameResourceReader,
        address: int,
        label: str,
        issues: list[str],
    ) -> float | None:
        try:
            value = memory.read_float32(address)
        except GameMemoryReadError as exc:
            issues.append(f"{label}: {exc}")
            return None
        if not math.isfinite(value) or not 0 <= value <= _MAX_FLOAT_RESOURCE:
            issues.append(f"{label}: el valor leído está fuera de límites.")
            return None
        return value

    @staticmethod
    def _read_orbs(memory: GameResourceReader, issues: list[str]) -> int | None:
        try:
            value = memory.read_int32(RED_ORBS_ADDRESS)
        except GameMemoryReadError as exc:
            issues.append(f"orbes rojos: {exc}")
            return None
        if not 0 <= value <= 0x7FFFFFFF:
            issues.append("Orbes rojos: el valor leído está fuera de límites.")
            return None
        return value

    @staticmethod
    def _unavailable(crc: str, issue: str) -> GameResources:
        """Return only unavailable values when the profile cannot be trusted."""
        return GameResources(None, None, None, None, None, crc, (issue,))

    @staticmethod
    def _check_cancelled(is_cancelled: Callable[[], bool] | None) -> None:
        if is_cancelled is not None and is_cancelled():
            raise GameMemoryReadError("Lectura cancelada por cierre de la aplicación.")
