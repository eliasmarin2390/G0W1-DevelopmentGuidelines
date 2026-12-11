"""Outcome of one explicit emulator status and resource refresh."""

from dataclasses import dataclass
from enum import Enum

from gow1_local_controller.application.models.emulator_snapshot import EmulatorSnapshot
from gow1_local_controller.application.models.game_resources import GameResources


class DashboardReadState(Enum):
    """User-facing outcome of connecting and reading resources once."""

    NO_CONNECTION = "no_connection"
    EMULATOR_CLOSED = "emulator_closed"
    GAME_NOT_STARTED = "game_not_started"
    GAME_PAUSED = "game_paused"
    UNSUPPORTED_GAME = "unsupported_game"
    READ_OK = "read_ok"
    READ_ERROR = "read_error"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class DashboardRefreshResult:
    """Status and any validated values produced by one refresh operation."""

    state: DashboardReadState
    emulator: EmulatorSnapshot | None = None
    resources: GameResources | None = None
    message: str = ""
