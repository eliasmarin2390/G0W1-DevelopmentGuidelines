from __future__ import annotations

from threading import Event

import pytest

from gow1_local_controller.application.ports.game_resource_reader import (
    GameMemoryReadError,
)
from gow1_local_controller.application.use_cases.read_game_resources import (
    HEALTH_CURRENT_ADDRESS,
    HEALTH_MAX_ADDRESS,
    MAGIC_ADDRESS,
    RAGE_ADDRESS,
    RED_ORBS_ADDRESS,
    SUPPORTED_GAME_CRC,
    ReadGameResources,
)


class MemoryDouble:
    def __init__(
        self, values: dict[int, float | int], failures: set[int] | None = None
    ):
        self.values = values
        self.failures = failures or set()
        self.entered = False
        self.closed = False
        self.calls: list[tuple[str, int]] = []

    def __enter__(self) -> MemoryDouble:
        self.entered = True
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.closed = True

    def read_float32(self, address: int) -> float:
        self.calls.append(("float", address))
        if address in self.failures:
            raise GameMemoryReadError("simulated read failure")
        return float(self.values[address])

    def read_int32(self, address: int) -> int:
        self.calls.append(("int", address))
        if address in self.failures:
            raise GameMemoryReadError("simulated read failure")
        return int(self.values[address])


def valid_values() -> dict[int, float | int]:
    return {
        HEALTH_CURRENT_ADDRESS: 75.0,
        HEALTH_MAX_ADDRESS: 100.0,
        MAGIC_ADDRESS: 25.5,
        RAGE_ADDRESS: 10.0,
        RED_ORBS_ADDRESS: 120,
    }


def test_supported_crc_reads_expected_addresses_and_types() -> None:
    memory = MemoryDouble(valid_values())
    result = ReadGameResources(memory).execute(SUPPORTED_GAME_CRC.lower())
    assert (
        result.health_current,
        result.health_max,
        result.magic,
        result.rage,
        result.red_orbs,
    ) == (75.0, 100.0, 25.5, 10.0, 120)
    assert memory.calls == [
        ("float", HEALTH_CURRENT_ADDRESS),
        ("float", HEALTH_MAX_ADDRESS),
        ("float", MAGIC_ADDRESS),
        ("float", RAGE_ADDRESS),
        ("int", RED_ORBS_ADDRESS),
    ]
    assert memory.entered and memory.closed


def test_rejected_crc_does_not_open_memory() -> None:
    memory = MemoryDouble(valid_values())
    result = ReadGameResources(memory).execute("DEADBEEF")
    assert all(
        value is None
        for value in (
            result.health_current,
            result.health_max,
            result.magic,
            result.rage,
            result.red_orbs,
        )
    )
    assert not memory.entered and memory.calls == []


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1.0, 1_000_001.0])
def test_invalid_float_is_unavailable(value: float) -> None:
    values = valid_values()
    values[MAGIC_ADDRESS] = value
    result = ReadGameResources(MemoryDouble(values)).execute(SUPPORTED_GAME_CRC)
    assert result.magic is None and result.health_current == 75.0


def test_life_current_above_maximum_invalidates_both_values() -> None:
    values = valid_values()
    values[HEALTH_CURRENT_ADDRESS] = 101.0
    result = ReadGameResources(MemoryDouble(values)).execute(SUPPORTED_GAME_CRC)
    assert result.health_current is None and result.health_max is None


def test_partial_read_keeps_other_values_and_closes_reader() -> None:
    memory = MemoryDouble(valid_values(), {MAGIC_ADDRESS})
    result = ReadGameResources(memory).execute(SUPPORTED_GAME_CRC)
    assert result.magic is None and result.health_current == 75.0
    assert result.rage == 10.0 and result.red_orbs == 120 and memory.closed


def test_open_failure_returns_unavailable_values() -> None:
    class OpenFailure(MemoryDouble):
        def __enter__(self) -> MemoryDouble:
            raise GameMemoryReadError("process open failed")

    result = ReadGameResources(OpenFailure(valid_values())).execute(SUPPORTED_GAME_CRC)
    assert result.health_current is None and result.red_orbs is None
    assert "process open failed" in result.issues[0]


def test_negative_orb_count_is_unavailable() -> None:
    values = valid_values()
    values[RED_ORBS_ADDRESS] = -1
    result = ReadGameResources(MemoryDouble(values)).execute(SUPPORTED_GAME_CRC)
    assert result.red_orbs is None


def test_cancellation_during_read_closes_reader_and_stops_next_field() -> None:
    cancelled = Event()

    class CancellingMemory(MemoryDouble):
        def __init__(self) -> None:
            super().__init__(valid_values())
            self.closed = False

        def __exit__(
            self, exc_type: object, exc_value: object, traceback: object
        ) -> None:
            self.closed = True

        def read_float32(self, address: int) -> float:
            result = super().read_float32(address)
            cancelled.set()
            return result

    memory = CancellingMemory()

    result = ReadGameResources(memory).execute(SUPPORTED_GAME_CRC, cancelled.is_set)

    assert memory.calls == [("float", HEALTH_CURRENT_ADDRESS)]
    assert memory.closed
    assert result.health_current is None
