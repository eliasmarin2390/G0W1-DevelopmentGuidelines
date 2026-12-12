"""Desktop entry point; Tkinter remains available during web migration."""

from gow1_local_controller.composition import build_controller_services
from gow1_local_controller.infrastructure.local_instance_lock import (
    ControllerInstanceLock,
)
from gow1_local_controller.presentation.desktop.main_window import MainWindow


def run() -> None:
    """Compose existing services, then start the unchanged Tkinter UI."""
    with ControllerInstanceLock():
        services = build_controller_services()
        window = MainWindow(
            services.refresh_dashboard,
            services.write_resources,
            services.diagnose_memory,
        )
        window.mainloop()
