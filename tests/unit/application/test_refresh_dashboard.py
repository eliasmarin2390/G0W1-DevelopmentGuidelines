from __future__ import annotations

from collections.abc import Callable
from threading import Event

from gow1_local_controller.application.models.dashboard_refresh import (
    DashboardReadState,
)
from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.application.models.game_resources import GameResources
from gow1_local_controller.application.ports.game_resource_reader import (
    GameMemoryReadError,
)
from gow1_local_controller.application.use_cases.read_game_resources import (
    SUPPORTED_GAME_CRC,
    ReadGameResources,
)
from gow1_local_controller.application.use_cases.refresh_dashboard import (
    RefreshDashboard,
)


def snapshot(
    *, state: EmulatorRunState = EmulatorRunState.RUNNING, crc: str | None = "8D6A1BFC"
) -> EmulatorSnapshot:
    return EmulatorSnapshot("2.0", state, "God of War", "SCUS-97399", crc)


class StatusDouble:
    def __init__(self, result: EmulatorSnapshot | Exception) -> None:
        self.result = result

    def execute(self) -> EmulatorSnapshot:
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class ResourceDouble:
    def __init__(self, result: GameResources | Exception) -> None:
        self.result = result
        self.crcs: list[str] = []

    def execute(
        self, game_crc: str, is_cancelled: Callable[[], bool] | None = None
    ) -> GameResources:
        self.crcs.append(game_crc)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class ProcessProbeDouble:
    def __init__(self, running: bool) -> None:
        self.running = running

    def is_running(self) -> bool:
        return self.running


class MemoryDouble:
    def __init__(self) -> None:
        self.opened = False

    def __enter__(self) -> MemoryDouble:
        self.opened = True
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        pass

    def read_float32(self, address: int) -> float:
        return {0x0072E368: 75.0, 0x0072E36C: 100.0, 0x00302D1C: 20.0, 0x00302D20: 5.0}[
            address
        ]

    def read_int32(self, address: int) -> int:
        assert address == 0x00706158
        return 1234


def valid_resources() -> GameResources:
    return GameResources(75.0, 100.0, 20.0, 5.0, 1234, SUPPORTED_GAME_CRC)


def test_supported_crc_reads_and_returns_all_four_resources() -> None:
    memory = MemoryDouble()
    resource_query = ReadGameResources(memory)
    refresh = RefreshDashboard(StatusDouble(snapshot()), resource_query)

    result = refresh.execute()

    assert result.state is DashboardReadState.READ_OK
    assert result.resources == valid_resources()
    assert memory.opened


def test_unsupported_crc_returns_without_opening_memory() -> None:
    memory = MemoryDouble()
    refresh = RefreshDashboard(
        StatusDouble(snapshot(crc="BADCRC")), ReadGameResources(memory)
    )

    result = refresh.execute()

    assert result.state is DashboardReadState.UNSUPPORTED_GAME
    assert result.resources is not None
    assert result.resources.health_current is None
    assert not memory.opened


def test_game_shutdown_does_not_attempt_resource_read() -> None:
    memory = MemoryDouble()
    refresh = RefreshDashboard(
        StatusDouble(snapshot(state=EmulatorRunState.SHUTDOWN)),
        ReadGameResources(memory),
    )

    result = refresh.execute()

    assert result.state is DashboardReadState.GAME_NOT_STARTED
    assert not memory.opened


def test_paused_game_skips_memory_reads_and_reports_paused() -> None:
    memory = MemoryDouble()
    refresh = RefreshDashboard(
        StatusDouble(snapshot(state=EmulatorRunState.PAUSED)),
        ReadGameResources(memory),
    )

    result = refresh.execute()

    assert result.state is DashboardReadState.GAME_PAUSED
    assert not memory.opened


def test_missing_game_metadata_does_not_attempt_resource_read() -> None:
    memory = MemoryDouble()
    refresh = RefreshDashboard(
        StatusDouble(snapshot(crc=None)), ReadGameResources(memory)
    )

    result = refresh.execute()

    assert result.state is DashboardReadState.GAME_NOT_STARTED
    assert not memory.opened


def test_pine_failure_is_reported_as_no_connection() -> None:
    refresh = RefreshDashboard(
        StatusDouble(ConnectionError("PINE timeout")), ResourceDouble(valid_resources())
    )

    result = refresh.execute()

    assert result.state is DashboardReadState.NO_CONNECTION


def test_cancellation_after_status_does_not_start_memory_read() -> None:
    cancelled = Event()

    class CompletedStatus(StatusDouble):
        def execute(self) -> EmulatorSnapshot:
            cancelled.set()
            return snapshot()

    resources = ResourceDouble(valid_resources())
    result = RefreshDashboard(CompletedStatus(snapshot()), resources).execute(
        cancelled.is_set
    )

    assert result.state is DashboardReadState.CANCELLED
    assert resources.crcs == []


def test_closed_process_is_distinguished_from_pine_unavailable() -> None:
    refresh = RefreshDashboard(
        StatusDouble(ConnectionError("PINE timeout")),
        ResourceDouble(valid_resources()),
        ProcessProbeDouble(False),
    )

    result = refresh.execute()

    assert result.state is DashboardReadState.EMULATOR_CLOSED


def test_running_process_without_pine_is_no_connection() -> None:
    refresh = RefreshDashboard(
        StatusDouble(ConnectionError("PINE timeout")),
        ResourceDouble(valid_resources()),
        ProcessProbeDouble(True),
    )

    result = refresh.execute()

    assert result.state is DashboardReadState.NO_CONNECTION


def test_reader_open_error_is_reported_as_emulator_closed() -> None:
    resources = GameResources(
        None,
        None,
        None,
        None,
        None,
        SUPPORTED_GAME_CRC,
        ("No se encontró el proceso de PCSX2.",),
    )
    refresh = RefreshDashboard(StatusDouble(snapshot()), ResourceDouble(resources))

    result = refresh.execute()

    assert result.state is DashboardReadState.EMULATOR_CLOSED


def test_unexpected_reader_error_is_reported_without_values() -> None:
    refresh = RefreshDashboard(
        StatusDouble(snapshot()), ResourceDouble(GameMemoryReadError("Read failed"))
    )

    result = refresh.execute()

    assert result.state is DashboardReadState.READ_ERROR
    assert result.resources is None


def test_partial_reads_preserve_only_values_that_were_validated() -> None:
    partial = GameResources(
        75.0, 100.0, None, 5.0, 1234, SUPPORTED_GAME_CRC, ("magia: read failed",)
    )
    result = RefreshDashboard(
        StatusDouble(snapshot()), ResourceDouble(partial)
    ).execute()

    assert result.state is DashboardReadState.READ_ERROR
    assert result.resources == partial
