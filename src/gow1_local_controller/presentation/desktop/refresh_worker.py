"""Compatibility imports for the worker shared by desktop and web UIs."""

from gow1_local_controller.application.services.refresh_worker import (
    CompletedRefresh,
    RefreshWorker,
)

__all__ = ["CompletedRefresh", "RefreshWorker"]
