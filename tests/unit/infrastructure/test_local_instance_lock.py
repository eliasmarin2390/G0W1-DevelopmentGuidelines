import threading

import pytest

from gow1_local_controller.infrastructure.local_instance_lock import (
    ControllerInstanceLock,
)


def test_only_one_desktop_or_web_process_can_hold_the_application_mutex() -> None:
    acquired = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        with ControllerInstanceLock():
            acquired.set()
            release.wait(timeout=2)

    owner = threading.Thread(target=hold_lock)
    owner.start()
    assert acquired.wait(timeout=1)
    try:
        with pytest.raises(RuntimeError, match="ya está abierto"):
            with ControllerInstanceLock():
                pytest.fail("La segunda instancia no debe adquirir el mutex.")
    finally:
        release.set()
        owner.join(timeout=1)
