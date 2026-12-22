"""Entry points: vortexstation (original window) and vortexrov (ROV pilot window)."""
import argparse
import os
import signal
import sys

from PyQt5.QtWidgets import QApplication

from VortexController.XboxController import XboxController
from VortexSettings.Settings import DEFAULT_PATH, SettingsStore
from VortexStation.MainWindow import MainWindow
from VortexStation.RovWindow import RovWindow
from VortexStation.rovStyle import ROV_STYLE
from VortexStation.style import STYLE
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle


def run(Window, style):
    parser = argparse.ArgumentParser(description="Vortex ground control GUI")
    parser.add_argument("--settings", default=DEFAULT_PATH, help="settings file to use")
    args = parser.parse_args()
    # The non-headless opencv-python points Qt at its own plugins on Linux, which breaks PyQt5.
    if "cv2" in os.environ.get("QT_QPA_PLATFORM_PLUGIN_PATH", ""):
        del os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"]
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(style)
    window = Window(SettingsStore(args.settings), XboxController(), PymavlinkVehicle)
    window.show()
    for number in (signal.SIGINT, signal.SIGTERM):   # Ctrl+C closes cleanly: neutral, then stop
        signal.signal(number, lambda *_: window.close())
    sys.exit(app.exec_())


def main():
    run(MainWindow, STYLE)


def rov():
    run(RovWindow, ROV_STYLE)


if __name__ == "__main__":
    main()
