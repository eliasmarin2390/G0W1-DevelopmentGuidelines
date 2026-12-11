"""Connect to PCSX2 and query its current status and loaded game metadata."""

from gow1_local_controller.application.models.emulator_snapshot import (
    EmulatorRunState,
    EmulatorSnapshot,
)
from gow1_local_controller.application.ports.emulator_status_port import (
    EmulatorStatusPort,
)


class QueryEmulatorStatus:
    """Coordinate a read-only status query through the emulator port."""

    def __init__(self, port: EmulatorStatusPort) -> None:
        """Store the application port used for each explicit refresh request."""
        self._port = port

    def execute(self) -> EmulatorSnapshot:
        """Connect, query PCSX2, and read game metadata only with an active VM."""
        with self._port as connection:
            version = self._decode(connection.get_version())
            state = EmulatorRunState(connection.get_status())

            if state is EmulatorRunState.SHUTDOWN:
                game_title = None
                game_serial = None
                game_crc = None
            else:
                game_title = self._decode(connection.get_title())
                game_serial = self._decode(connection.get_serial())
                game_crc = self._decode(connection.get_crc())

        return EmulatorSnapshot(
            version=version,
            state=state,
            game_title=game_title,
            game_serial=game_serial,
            game_crc=game_crc,
        )

    @staticmethod
    def _decode(value: bytes) -> str:
        """Decode PINE's raw bytes while preserving unknown characters safely."""
        return value.decode("utf-8", errors="replace").strip()
