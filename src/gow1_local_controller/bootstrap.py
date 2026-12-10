"""Application bootstrap for the desktop controller."""

from gow1_local_controller.presentation.desktop.main_window import MainWindow


def run() -> None:
    """Create the main window and start Tkinter's event loop."""
    window = MainWindow()
    window.mainloop()
