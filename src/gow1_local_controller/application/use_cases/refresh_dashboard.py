"""Coordinate PINE status with CRC-gated direct resource reads."""

from collections.abc import Callable
from typing import Protocol

from gow1_local_controller.application.models.dashboard_refresh import (
    DashboardReadState,
    DashboardRefreshResult,
)
from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.application.models.game_resources import GameResources
from gow1_local_controller.application.use_cases.read_game_resources import (
    SUPPORTED_GAME_CRC,
)


class _StatusQuery(Protocol):
    def execute(self) -> EmulatorSnapshot: ...


class _ResourceQuery(Protocol):
    def execute(
        self, game_crc: str, is_cancelled: Callable[[], bool] | None = None
    ) -> GameResources: ...


class _ProcessProbe(Protocol):
    def is_running(self) -> bool: ...


class RefreshDashboard:
    """Run one PINE query and, when safe, one CRC-gated EEmem read."""

    def __init__(
        self,
        status_query: _StatusQuery,
        resource_query: _ResourceQuery,
        process_probe: _ProcessProbe | None = None,
    ) -> None:
        self._status_query = status_query
        self._resource_query = resource_query
        self._process_probe = process_probe

    def execute(
        self, is_cancelled: Callable[[], bool] | None = None
    ) -> DashboardRefreshResult:
        """Return a classified outcome without touching presentation objects."""
        if is_cancelled is not None and is_cancelled():
            return DashboardRefreshResult(DashboardReadState.CANCELLED)
        if self._process_probe is not None:
            try:
                if not self._process_probe.is_running():
                    return DashboardRefreshResult(
                        DashboardReadState.EMULATOR_CLOSED,
                        message="No se encontró el proceso de PCSX2.",
                    )
            except Exception as exc:
                return DashboardRefreshResult(
                    DashboardReadState.NO_CONNECTION,
                    message=f"No se pudo comprobar PCSX2: {exc}",
                )
        if is_cancelled is not None and is_cancelled():
            return DashboardRefreshResult(DashboardReadState.CANCELLED)
        try:
            snapshot = self._status_query.execute()
        except Exception as exc:
            if is_cancelled is not None and is_cancelled():
                return DashboardRefreshResult(DashboardReadState.CANCELLED)
            return DashboardRefreshResult(
                DashboardReadState.NO_CONNECTION,
                message=f"Sin conexión con PCSX2 mediante PINE: {exc}",
            )

        if is_cancelled is not None and is_cancelled():
            return DashboardRefreshResult(DashboardReadState.CANCELLED)
        if snapshot.state is EmulatorRunState.SHUTDOWN:
            return DashboardRefreshResult(
                DashboardReadState.GAME_NOT_STARTED,
                snapshot,
                message="El emulador está conectado, pero el juego no está iniciado.",
            )
        if snapshot.state is EmulatorRunState.PAUSED:
            return DashboardRefreshResult(
                DashboardReadState.GAME_PAUSED,
                snapshot,
                message=(
                    "El juego está pausado; se conservan los últimos valores válidos."
                ),
            )
        if not snapshot.game_crc or not snapshot.game_title:
            return DashboardRefreshResult(
                DashboardReadState.GAME_NOT_STARTED,
                snapshot,
                message="No hay un juego iniciado en PCSX2.",
            )

        try:
            resources = self._resource_query.execute(snapshot.game_crc, is_cancelled)
        except Exception as exc:
            return DashboardRefreshResult(
                DashboardReadState.READ_ERROR,
                snapshot,
                message=f"Error al leer EEmem: {exc}",
            )

        if is_cancelled is not None and is_cancelled():
            return DashboardRefreshResult(DashboardReadState.CANCELLED)

        if resources.game_crc != SUPPORTED_GAME_CRC:
            return DashboardRefreshResult(
                DashboardReadState.UNSUPPORTED_GAME,
                snapshot,
                resources,
                "El CRC del juego no está admitido; no se leyeron recursos.",
            )

        issues = " ".join(resources.issues).casefold()
        if any(
            marker in issues
            for marker in (
                "no se encontró el proceso",
                "no se pudo abrir pcsx2",
                "varias instancias de pcsx2",
            )
        ):
            return DashboardRefreshResult(
                DashboardReadState.EMULATOR_CLOSED,
                snapshot,
                resources,
                "El proceso de PCSX2 ya no está disponible.",
            )

        if (
            resources.issues
            or resources.health_current is None
            or resources.health_max is None
            or resources.magic is None
            or resources.rage is None
            or resources.red_orbs is None
        ):
            return DashboardRefreshResult(
                DashboardReadState.READ_ERROR,
                snapshot,
                resources,
                "Algunos recursos no pudieron leerse y no están disponibles.",
            )

        return DashboardRefreshResult(
            DashboardReadState.READ_OK,
            snapshot,
            resources,
            "Recursos leídos y validados.",
        )
