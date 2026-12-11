"""Validated game resource values from one direct EEmem read."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GameResources:
    """Resource values; ``None`` means that value was not verified."""

    health_current: float | None
    health_max: float | None
    magic: float | None
    rage: float | None
    red_orbs: int | None
    game_crc: str
    issues: tuple[str, ...] = ()
