"""Application bootstrap and dependency composition for the desktop controller."""

from gow1_local_controller.application.use_cases.diagnose_memory_candidates import (
    DiagnoseMemoryCandidates,
)
from gow1_local_controller.application.use_cases.query_emulator_status import (
    QueryEmulatorStatus,
)
from gow1_local_controller.application.use_cases.read_game_resources import (
    ReadGameResources,
)
from gow1_local_controller.application.use_cases.refresh_dashboard import (
    RefreshDashboard,
)
from gow1_local_controller.application.use_cases.write_game_resources import (
    WriteGameResources,
)
from gow1_local_controller.infrastructure.pcsx2.eemem_resource_reader import (
    EEmemResourceReader,
)
from gow1_local_controller.infrastructure.pcsx2.eemem_resource_writer import (
    EEmemResourceWriter,
)
from gow1_local_controller.infrastructure.pcsx2.pine_client import PineClient
from gow1_local_controller.infrastructure.pcsx2.windows_process_memory import (
    WindowsProcessMemory,
)
from gow1_local_controller.presentation.desktop.main_window import MainWindow


def run() -> None:
    """Compose PINE and direct-memory readers, then start Tkinter."""
    client = PineClient(host="127.0.0.1", port=28011, timeout=2.0)
    query_status = QueryEmulatorStatus(client)
    read_resources = ReadGameResources(EEmemResourceReader())
    refresh_dashboard = RefreshDashboard(
        query_status, read_resources, WindowsProcessMemory()
    )
    diagnose_memory = DiagnoseMemoryCandidates(
        query_status, WindowsProcessMemory(), EEmemResourceReader
    )
    write_resources = WriteGameResources(
        query_status,
        WindowsProcessMemory(),
        EEmemResourceReader,
        EEmemResourceWriter,
    )
    window = MainWindow(refresh_dashboard, write_resources, diagnose_memory)
    window.mainloop()
