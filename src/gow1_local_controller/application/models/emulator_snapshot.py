"""Application-level PCSX2 status snapshot."""

from dataclasses import dataclass
from enum import Enum


class EmulatorRunState(Enum):
    """PINE emulator states represented without infrastructure dependencies."""

    RUNNING = 0
    PAUSED = 1
    SHUTDOWN = 2


@dataclass(frozen=True, slots=True)
class EmulatorSnapshot:
    """Status and optional game metadata returned by one PINE query."""

    version: str
    state: EmulatorRunState
    game_title: str | None
    game_serial: str | None
    game_crc: str | None
