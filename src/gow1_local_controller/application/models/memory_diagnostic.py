"""Read-only memory diagnostic samples for user-supplied EE offsets."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MemoryCandidateReading:
    """One Float32 candidate read, including a localized read failure."""

    address: int
    value: float | None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class MemoryDiagnosticResult:
    """Results from one labeled, CRC-gated diagnostic capture."""

    label: str
    game_crc: str | None
    readings: tuple[MemoryCandidateReading, ...]
    message: str
