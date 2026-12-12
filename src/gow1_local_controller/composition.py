"""Infrastructure and use-case composition shared by local presentations."""

from dataclasses import dataclass

from gow1_local_controller.application.services.refresh_worker import RefreshWorker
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


@dataclass(frozen=True, slots=True)
class ControllerServices:
    """Use cases required by either the Tkinter or web presentation."""

    refresh_dashboard: RefreshDashboard
    write_resources: WriteGameResources
    diagnose_memory: DiagnoseMemoryCandidates

    def create_worker(self) -> RefreshWorker:
        """Create the one serialized worker owned by the selected UI process."""
        return RefreshWorker(
            self.refresh_dashboard,
            self.write_resources,
            self.diagnose_memory,
        )


def build_controller_services() -> ControllerServices:
    """Compose the existing PINE, EEmem, and application implementations."""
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
    return ControllerServices(refresh_dashboard, write_resources, diagnose_memory)
