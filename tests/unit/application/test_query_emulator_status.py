"""Unit tests for the read-only emulator status use case."""

from __future__ import annotations

from types import TracebackType

import pytest

from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
)
from gow1_local_controller.application.use_cases.query_emulator_status import (
    QueryEmulatorStatus,
)


class FakeEmulatorPort:
    """In-memory port double that records calls and query cleanup."""

    def __init__(self, state: int) -> None:
        self.state = state
        self.calls: list[str] = []
        self.closed = False
        self.failure: Exception | None = None

    def __enter__(self) -> FakeEmulatorPort:
        self.calls.append("connect")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.calls.append("close")
        self.closed = True

    def connect(self) -> None:
        self.calls.append("connect")

    def close(self) -> None:
        self.calls.append("close")
        self.closed = True

    def get_version(self) -> bytes:
        self.calls.append("version")
        if self.failure is not None:
            raise self.failure
        return b"PCSX2 2.4.0"

    def get_status(self) -> int:
        self.calls.append("status")
        return self.state

    def get_title(self) -> bytes:
        self.calls.append("title")
        return b"God of War"

    def get_serial(self) -> bytes:
        self.calls.append("serial")
        return b"SCUS-97399"

    def get_crc(self) -> bytes:
        self.calls.append("crc")
        return b"8d6a1bfc"


def test_query_returns_game_metadata_when_running() -> None:
    port = FakeEmulatorPort(EmulatorRunState.RUNNING.value)

    result = QueryEmulatorStatus(port).execute()

    assert result.version == "PCSX2 2.4.0"
    assert result.state is EmulatorRunState.RUNNING
    assert result.game_title == "God of War"
    assert result.game_serial == "SCUS-97399"
    assert result.game_crc == "8d6a1bfc"
    assert port.calls == [
        "connect",
        "version",
        "status",
        "title",
        "serial",
        "crc",
        "close",
    ]
    assert port.closed


def test_query_returns_game_metadata_when_paused() -> None:
    port = FakeEmulatorPort(EmulatorRunState.PAUSED.value)

    result = QueryEmulatorStatus(port).execute()

    assert result.state is EmulatorRunState.PAUSED
    assert result.game_title == "God of War"


def test_query_skips_game_metadata_when_emulator_is_shutdown() -> None:
    port = FakeEmulatorPort(EmulatorRunState.SHUTDOWN.value)

    result = QueryEmulatorStatus(port).execute()

    assert result.state is EmulatorRunState.SHUTDOWN
    assert result.game_title is None
    assert result.game_serial is None
    assert result.game_crc is None
    assert port.calls == ["connect", "version", "status", "close"]


def test_query_closes_port_and_propagates_connection_error() -> None:
    port = FakeEmulatorPort(EmulatorRunState.RUNNING.value)
    port.failure = TimeoutError("PINE request timed out")

    with pytest.raises(TimeoutError, match="PINE request timed out"):
        QueryEmulatorStatus(port).execute()

    assert port.closed
    assert port.calls == ["connect", "version", "close"]
