import pytest

from gow1_local_controller.application.models.memory_diagnostic import (
    MemoryCandidateReading,
    MemoryDiagnosticResult,
)
from gow1_local_controller.presentation.desktop.memory_diagnostic import (
    MemoryDiagnosticPage,
    parse_candidate_addresses,
)


def test_parse_hex_decimal_and_deduplicate_user_offsets() -> None:
    assert parse_candidate_addresses("0x100, 512 0x100") == (0x100, 512)


@pytest.mark.parametrize("text", ["", "abc", "0x2000000", "-1"])
def test_parse_rejects_empty_malformed_or_out_of_range_offsets(text: str) -> None:
    with pytest.raises(ValueError):
        parse_candidate_addresses(text)


def test_sample_model_retains_label_addresses_and_values() -> None:
    result = MemoryDiagnosticResult(
        "magia baja",
        "8D6A1BFC",
        (MemoryCandidateReading(0x1234, 24.5),),
        "ok",
    )

    assert result.label == "magia baja"
    assert result.readings[0].address == 0x1234
    assert result.readings[0].value == 24.5


def test_page_preserves_comparable_samples_for_the_same_candidate() -> None:
    class LabelDouble:
        def __init__(self) -> None:
            self.options: dict[str, str] = {}

        def configure(self, **options: str) -> None:
            self.options.update(options)

    class ButtonDouble(LabelDouble):
        pass

    class TableDouble:
        def __init__(self) -> None:
            self.rows: list[tuple[object, ...]] = []

        def insert(self, parent, index, *, values) -> None:
            self.rows.append(values)

    page = object.__new__(MemoryDiagnosticPage)
    page.capture_button = ButtonDouble()
    page.status_label = LabelDouble()
    page.samples = TableDouble()
    page._sample_count = 0

    MemoryDiagnosticPage.show_result(
        page,
        MemoryDiagnosticResult(
            "magia llena",
            "8D6A1BFC",
            (MemoryCandidateReading(0x1234, 100.0),),
            "captured",
        ),
    )
    MemoryDiagnosticPage.show_result(
        page,
        MemoryDiagnosticResult(
            "magia consumida",
            "8D6A1BFC",
            (MemoryCandidateReading(0x1234, 43.0),),
            "captured",
        ),
    )

    assert page.samples.rows == [
        (1, "magia llena", "0x00001234", "100", "Lectura válida"),
        (2, "magia consumida", "0x00001234", "43", "Lectura válida"),
    ]
