"""Resource write command and its verified outcome."""

from dataclasses import dataclass
from enum import Enum


class ResourceWriteAction(Enum):
    """Explicitly supported one-shot resource operations."""

    RESTORE_HEALTH = "restore_health"
    RESTORE_MAGIC = "restore_magic"
    RESTORE_RAGE = "restore_rage"
    ADD_RED_ORBS = "add_red_orbs"


@dataclass(frozen=True, slots=True)
class ResourceWriteResult:
    """Outcome reports success only after a read-back matched the request."""

    action: ResourceWriteAction
    success: bool
    message: str
    verified_value: float | int | None = None
