from gow1_local_controller.application.models.dashboard_refresh import (
    DashboardReadState,
    DashboardRefreshResult,
)
from gow1_local_controller.application.models.game_resources import GameResources
from gow1_local_controller.presentation.desktop.dashboard import Dashboard


class LabelDouble:
    def __init__(self) -> None:
        self.options: dict[str, str] = {}

    def configure(self, **options: str) -> None:
        self.options.update(options)


class CardDouble:
    def __init__(self) -> None:
        self.value: str | None = None
        self.unit: str | None = None
        self.unavailable = False

    def set_unavailable(self) -> None:
        self.value = None
        self.unit = None
        self.unavailable = True

    def set_real_value(
        self, value: str, unit: str = "", progress: float | None = None
    ) -> None:
        self.value = value
        self.unit = unit
        self.unavailable = False


class ButtonDouble:
    def __init__(self) -> None:
        self.options: dict[str, str] = {}

    def configure(self, **options: str) -> None:
        self.options.update(options)


class ConnectionDouble:
    def __init__(self) -> None:
        self.sync: tuple[bool, str] | None = None

    def set_memory_state(self, synchronized: bool, label: str) -> None:
        self.sync = synchronized, label


def dashboard_double() -> Dashboard:
    dashboard = object.__new__(Dashboard)
    dashboard._cards = [CardDouble() for _ in range(4)]
    dashboard.resource_state_label = LabelDouble()
    dashboard.connection_status = ConnectionDouble()
    return dashboard


def test_dashboard_formats_all_four_real_resources() -> None:
    dashboard = dashboard_double()
    result = DashboardRefreshResult(
        DashboardReadState.READ_OK,
        resources=GameResources(75.5, 100.0, 20.25, 5.0, 1234, "8D6A1BFC"),
        message="ok",
    )

    Dashboard.show_refresh_result(dashboard, result)

    assert [(card.value, card.unit) for card in dashboard._cards] == [
        ("75.5", "/ 100"),
        ("20.25", ""),
        ("5", ""),
        ("1,234", ""),
    ]
    assert "valores reales" in dashboard.resource_state_label.options["text"]


def test_partial_read_keeps_verified_values_and_clears_missing_values() -> None:
    dashboard = dashboard_double()
    result = DashboardRefreshResult(
        DashboardReadState.READ_ERROR,
        resources=GameResources(75.0, 100.0, None, 5.0, None, "8D6A1BFC", ("partial",)),
        message="partial",
    )

    Dashboard.show_refresh_result(dashboard, result)

    assert dashboard._cards[0].value == "75"
    assert dashboard._cards[1].unavailable
    assert dashboard._cards[2].value == "5"
    assert dashboard._cards[3].unavailable


def test_failed_read_clears_values_instead_of_showing_previous_data() -> None:
    dashboard = dashboard_double()
    for card in dashboard._cards:
        card.set_real_value("old")
    result = DashboardRefreshResult(DashboardReadState.READ_ERROR, message="failed")

    Dashboard.show_refresh_result(dashboard, result)

    assert all(card.value is None and card.unavailable for card in dashboard._cards)


def test_paused_game_preserves_last_valid_values() -> None:
    dashboard = dashboard_double()
    dashboard._cards[0].set_real_value("75", "/ 100")
    result = DashboardRefreshResult(DashboardReadState.GAME_PAUSED, message="paused")

    Dashboard.show_refresh_result(dashboard, result)

    assert dashboard._cards[0].value == "75"
    assert dashboard._cards[0].unit == "/ 100"


def test_dashboard_scan_controls_show_active_and_paused_states() -> None:
    dashboard = object.__new__(Dashboard)
    dashboard.scan_state_label = LabelDouble()
    dashboard.start_scan_button = ButtonDouble()
    dashboard.pause_scan_button = ButtonDouble()
    dashboard.scan_indicator = LabelDouble()

    Dashboard.set_scan_state(dashboard, True)

    assert dashboard.start_scan_button.options["state"] == "disabled"
    assert dashboard.pause_scan_button.options["state"] == "normal"
    assert "activo" in dashboard.scan_state_label.options["text"].casefold()

    Dashboard.set_scan_state(dashboard, False)

    assert dashboard.start_scan_button.options["state"] == "normal"
    assert dashboard.pause_scan_button.options["state"] == "disabled"
    assert "pausado" in dashboard.scan_state_label.options["text"].casefold()
