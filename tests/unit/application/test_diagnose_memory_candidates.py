from __future__ import annotations

from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.application.use_cases.diagnose_memory_candidates import (
    DiagnoseMemoryCandidates,
)


class StatusDouble:
    def __init__(self, crc: str = "8D6A1BFC") -> None:
        self.snapshot = EmulatorSnapshot(
            "PINE 1", EmulatorRunState.RUNNING, "God of War 1", "SCUS", crc
        )
        self.calls = 0

    def execute(self) -> EmulatorSnapshot:
        self.calls += 1
        return self.snapshot


class ProcessDouble:
    def __init__(self, running: bool = True) -> None:
        self.running = running

    def is_running(self) -> bool:
        return self.running


class ReaderDouble:
    def __init__(self, values: dict[int, float]) -> None:
        self.values = values
        self.opened = False
        self.closed = False

    def __enter__(self) -> ReaderDouble:
        self.opened = True
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.closed = True

    def read_float32(self, address: int) -> float:
        return self.values[address]

    def read_int32(self, address: int) -> int:
        raise AssertionError("El diagnóstico solo debe leer Float32.")


def make_use_case(
    status: StatusDouble, reader: ReaderDouble, process: ProcessDouble | None = None
) -> DiagnoseMemoryCandidates:
    return DiagnoseMemoryCandidates(
        status,
        process or ProcessDouble(),
        lambda: reader,
    )


def test_capture_reads_each_candidate_once_and_closes_session() -> None:
    reader = ReaderDouble({0x100: 30.0, 0x200: 72.5})
    use_case = make_use_case(StatusDouble(), reader)

    result = use_case.execute("magia agotada", (0x100, 0x200, 0x100))

    assert result.game_crc == "8D6A1BFC"
    assert result.label == "magia agotada"
    assert [(item.address, item.value) for item in result.readings] == [
        (0x100, 30.0),
        (0x200, 72.5),
    ]
    assert reader.opened and reader.closed


def test_unsupported_crc_does_not_open_memory() -> None:
    reader = ReaderDouble({0x100: 1.0})
    status = StatusDouble("D6385328")

    result = make_use_case(status, reader).execute("estado A", (0x100,))

    assert "CRC no admitido" in result.message
    assert result.readings == ()
    assert not reader.opened


def test_closed_process_does_not_query_pine_or_memory() -> None:
    reader = ReaderDouble({0x100: 1.0})
    status = StatusDouble()

    result = make_use_case(status, reader, ProcessDouble(False)).execute(
        "estado A", (0x100,)
    )

    assert "No se encontró PCSX2" in result.message
    assert status.calls == 0
    assert not reader.opened


def test_address_outside_eemem_is_rejected_before_opening_reader() -> None:
    reader = ReaderDouble({0x100: 1.0})

    result = make_use_case(StatusDouble(), reader).execute("estado A", (0x02000000,))

    assert "excede EE RAM" in result.message
    assert not reader.opened


def test_partial_reads_are_kept_with_their_errors() -> None:
    class PartialReader(ReaderDouble):
        def read_float32(self, address: int) -> float:
            if address == 0x200:
                raise OSError("lectura parcial")
            return self.values[address]

    reader = PartialReader({0x100: 4.0})
    result = make_use_case(StatusDouble(), reader).execute(
        "recibiendo orbes", (0x100, 0x200)
    )

    assert result.readings[0].value == 4.0
    assert result.readings[1].value is None
    assert result.readings[1].error == "lectura parcial"
    assert reader.closed


def test_cancelled_capture_does_not_open_memory() -> None:
    reader = ReaderDouble({0x100: 1.0})

    def cancelled() -> bool:
        return True

    result = make_use_case(StatusDouble(), reader).execute(
        "estado A", (0x100,), cancelled
    )

    assert result.message == "Captura cancelada."
    assert not reader.opened
