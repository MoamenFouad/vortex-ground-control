"""Loads a Qt Designer file from the ui folder into an existing widget."""
from pathlib import Path

from PyQt5 import uic

FOLDER = Path(__file__).parent / "ui"


def loadUi(name, widget):
    """Every object name in the .ui file becomes an attribute of the widget."""
    return uic.loadUi(str(FOLDER / f"{name}.ui"), widget)
