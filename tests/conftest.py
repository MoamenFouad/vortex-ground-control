import os
import socket
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5.QtWidgets import QApplication

from VortexInterfaces.ControllerInterface import ControllerInterface, ControllerState


class FakePad(ControllerInterface):
    """Replaces the hardware so the rest of the program can be tested."""
    def __init__(self):
        self.state = ControllerState()

    def set(self, buttons=(), **axes):
        zero = dict.fromkeys(["LEFT_X", "LEFT_Y", "RIGHT_X", "RIGHT_Y", "LT", "RT"], 0.0)
        self.state = ControllerState(True, "Fake Xbox pad", {**zero, **axes}, frozenset(buttons))

    def poll(self):
        return self.state

    def close(self):
        pass


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pad():
    return FakePad()


@pytest.fixture
def port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def waitFor(app):
    def wait(condition, seconds=6):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()
            if condition():
                return True
            time.sleep(0.005)
        return False
    return wait
