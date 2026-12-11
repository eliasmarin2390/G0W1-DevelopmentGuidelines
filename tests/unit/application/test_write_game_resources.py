from __future__ import annotations

import pytest

from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.application.models.resource_write import (
    ResourceWriteAction,
)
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
)
from gow1_local_controller.application.use_cases.write_game_resources import (
    WriteGameResources,
)


class MemoryStore:
    def __init__(self) -> None:
        self.floats = {
            HEALTH_CURRENT_ADDRESS: 45.0,
            HEALTH_MAX_ADDRESS: 100.0,
            MAGIC_ADDRESS: 35.0,
            RAGE_ADDRESS: 20.0,
        }
        self.integers = {RED_ORBS_ADDRESS: 1000}
        self.reads: list[tuple[str, int]] = []
        self.writes: list[tuple[str, int, float | int]] = []
        self.reader_opened = 0
        self.reader_closed = 0
        self.writer_opened = 0
        self.writer_closed = 0
        self.write_error = False
        self.ignore_write = False

    def reader(self) -> ReaderDouble:
        return ReaderDouble(self)

    def writer(self) -> WriterDouble:
        return WriterDouble(self)


class ReaderDouble:
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def __enter__(self) -> ReaderDouble:
        self.store.reader_opened += 1
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.store.reader_closed += 1

    def read_float32(self, address: int) -> float:
        self.store.reads.append(("float", address))
        if address not in self.store.floats:
            raise GameMemoryReadError("unknown float address")
        return self.store.floats[address]

    def read_int32(self, address: int) -> int:
        self.store.reads.append(("int", address))
        if address not in self.store.integers:
            raise GameMemoryReadError("unknown int address")
        return self.store.integers[address]


class WriterDouble:
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def __enter__(self) -> WriterDouble:
        self.store.writer_opened += 1
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.store.writer_closed += 1

    def write_float32(self, address: int, value: float) -> None:
        self.store.writes.append(("float", address, value))
        if self.store.write_error:
            raise GameMemoryReadError("simulated write failure")
        if not self.store.ignore_write:
            self.store.floats[address] = value

    def write_int32(self, address: int, value: int) -> None:
        self.store.writes.append(("int", address, value))
        if self.store.write_error:
            raise GameMemoryReadError("simulated write failure")
        if not self.store.ignore_write:
            self.store.integers[address] = value


class StatusDouble:
    def __init__(self, snapshot: EmulatorSnapshot) -> None:
        self.snapshot = snapshot
        self.calls = 0

    def execute(self) -> EmulatorSnapshot:
        self.calls += 1
        return self.snapshot


class ProbeDouble:
    def __init__(self, running: bool = True) -> None:
        self.running = running
        self.calls = 0

    def is_running(self) -> bool:
        self.calls += 1
        return self.running


def active_game(crc: str = SUPPORTED_GAME_CRC) -> EmulatorSnapshot:
    return EmulatorSnapshot("2.0", EmulatorRunState.RUNNING, "God of War", "SCUS", crc)


def make_use_case(
    store: MemoryStore,
    *,
    crc: str = SUPPORTED_GAME_CRC,
    process_running: bool = True,
    state: EmulatorRunState = EmulatorRunState.RUNNING,
) -> tuple[WriteGameResources, StatusDouble, ProbeDouble]:
    status = StatusDouble(EmulatorSnapshot("2.0", state, "God of War", "SCUS", crc))
    probe = ProbeDouble(process_running)
    use_case = WriteGameResources(status, probe, store.reader, store.writer)
    return use_case, status, probe


def test_restore_health_writes_float32_and_verifies_with_readback() -> None:
    store = MemoryStore()
    use_case, status, probe = make_use_case(store)

    result = use_case.execute(ResourceWriteAction.RESTORE_HEALTH)

    assert result.success
    assert result.verified_value == 100.0
    assert store.floats[HEALTH_CURRENT_ADDRESS] == 100.0
    assert store.writes == [("float", HEALTH_CURRENT_ADDRESS, 100.0)]
    assert store.writer_opened == store.writer_closed == 1
    assert store.reader_opened == store.reader_closed == 2
    assert status.calls >= 2 and probe.calls >= 2


def test_add_orbs_writes_int32_sum_and_verifies_readback() -> None:
    store = MemoryStore()
    use_case, _, _ = make_use_case(store)

    result = use_case.execute(ResourceWriteAction.ADD_RED_ORBS, 250)

    assert result.success
    assert result.verified_value == 1250
    assert store.integers[RED_ORBS_ADDRESS] == 1250
    assert store.writes == [("int", RED_ORBS_ADDRESS, 1250)]


@pytest.mark.parametrize(
    ("action", "address", "initial", "label"),
    [
        (ResourceWriteAction.RESTORE_MAGIC, MAGIC_ADDRESS, 35.0, "Magia"),
        (ResourceWriteAction.RESTORE_RAGE, RAGE_ADDRESS, 20.0, "Furia de los dioses"),
    ],
)
def test_restore_float_resource_writes_100_and_verifies_readback(
    action: ResourceWriteAction,
    address: int,
    initial: float,
    label: str,
) -> None:
    store = MemoryStore()
    use_case, _, _ = make_use_case(store)

    result = use_case.execute(action)

    assert result.success
    assert result.verified_value == 100.0
    assert store.floats[address] == 100.0
    assert store.writes == [("float", address, 100.0)]
    assert store.reads[0] == ("float", address)
    assert store.reads[-1] == ("float", address)
    assert initial < store.floats[address]
    assert label.casefold() in result.message.casefold()
    assert store.writer_opened == store.writer_closed == 1
    assert store.reader_opened == store.reader_closed == 2


@pytest.mark.parametrize(
    "action",
    [ResourceWriteAction.RESTORE_MAGIC, ResourceWriteAction.RESTORE_RAGE],
)
def test_float_restore_rejects_unavailable_process_and_wrong_crc(
    action: ResourceWriteAction,
) -> None:
    closed_store = MemoryStore()
    closed_use_case, _, _ = make_use_case(closed_store, process_running=False)
    closed_result = closed_use_case.execute(action)
    assert not closed_result.success
    assert closed_store.reader_opened == closed_store.writer_opened == 0

    wrong_crc_store = MemoryStore()
    wrong_crc_use_case, _, _ = make_use_case(wrong_crc_store, crc="BADCRC")
    crc_result = wrong_crc_use_case.execute(action)
    assert not crc_result.success
    assert "CRC" in crc_result.message
    assert wrong_crc_store.reader_opened == wrong_crc_store.writer_opened == 0


@pytest.mark.parametrize(
    ("action", "address"),
    [
        (ResourceWriteAction.RESTORE_MAGIC, MAGIC_ADDRESS),
        (ResourceWriteAction.RESTORE_RAGE, RAGE_ADDRESS),
    ],
)
def test_float_restore_memory_error_prevents_write_and_closes_reader(
    action: ResourceWriteAction, address: int
) -> None:
    store = MemoryStore()
    del store.floats[address]
    use_case, _, _ = make_use_case(store)

    result = use_case.execute(action)

    assert not result.success
    assert store.writes == []
    assert store.reader_opened == store.reader_closed == 1
    assert store.writer_opened == 0


@pytest.mark.parametrize("amount", [None, 0, -1, 0x80000000, True, 1.5])
def test_invalid_orb_amount_is_rejected_without_opening_memory(
    amount: int | None,
) -> None:
    store = MemoryStore()
    use_case, _, _ = make_use_case(store)

    result = use_case.execute(ResourceWriteAction.ADD_RED_ORBS, amount)

    assert not result.success
    assert store.reader_opened == store.writer_opened == 0


def test_red_orb_sum_overflow_is_rejected_before_writer_opens() -> None:
    store = MemoryStore()
    store.integers[RED_ORBS_ADDRESS] = 0x7FFFFFFF
    use_case, _, _ = make_use_case(store)

    result = use_case.execute(ResourceWriteAction.ADD_RED_ORBS, 1)

    assert not result.success
    assert store.writer_opened == 0
    assert store.writes == []


def test_unsupported_crc_does_not_open_reader_or_writer() -> None:
    store = MemoryStore()
    use_case, _, _ = make_use_case(store, crc="BADCRC")

    result = use_case.execute(ResourceWriteAction.RESTORE_HEALTH)

    assert not result.success
    assert "CRC" in result.message
    assert store.reader_opened == store.writer_opened == 0


def test_closed_process_does_not_query_game_or_open_memory() -> None:
    store = MemoryStore()
    use_case, status, _ = make_use_case(store, process_running=False)

    result = use_case.execute(ResourceWriteAction.RESTORE_HEALTH)

    assert not result.success
    assert status.calls == 0
    assert store.reader_opened == store.writer_opened == 0


def test_shutdown_game_is_rejected_before_memory_access() -> None:
    store = MemoryStore()
    use_case, _, _ = make_use_case(store, state=EmulatorRunState.SHUTDOWN)

    result = use_case.execute(ResourceWriteAction.RESTORE_HEALTH)

    assert not result.success
    assert store.reader_opened == store.writer_opened == 0


def test_readback_mismatch_does_not_report_success() -> None:
    store = MemoryStore()
    store.ignore_write = True
    use_case, _, _ = make_use_case(store)

    result = use_case.execute(ResourceWriteAction.RESTORE_HEALTH)

    assert not result.success
    assert result.verified_value == 45.0
    assert "verificación" in result.message


def test_writer_failure_is_reported_and_handles_close() -> None:
    store = MemoryStore()
    store.write_error = True
    use_case, _, _ = make_use_case(store)

    result = use_case.execute(ResourceWriteAction.ADD_RED_ORBS, 10)

    assert not result.success
    assert "simulated write failure" in result.message
    assert store.writer_opened == store.writer_closed == 1


def test_health_action_rejects_an_unexpected_amount() -> None:
    store = MemoryStore()
    use_case, _, _ = make_use_case(store)

    result = use_case.execute(ResourceWriteAction.RESTORE_HEALTH, amount=2)

    assert not result.success
    assert store.writes == []
