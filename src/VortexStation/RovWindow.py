"""The ROV version of the main window. Same parts and wiring, other layout. Layout: ui/RovWindow.ui"""
from PyQt5.QtCore import Qt

from VortexStation.MainWindow import MainWindow
from VortexStation.RovPilotPage import RovPilotPage


class RovWindow(MainWindow):
    UI = "RovWindow"
    PilotPage = RovPilotPage

    def __init__(self, store, controller, vehicleFactory):
        super().__init__(store, controller, vehicleFactory)
        self.tabs.setCornerWidget(self.status, Qt.TopRightCorner)   # one line for tabs and status, more room for video
        self.status.show()
        self.gainDownButton.clicked.connect(lambda: self.events.changeGain(-0.1))
        self.gainUpButton.clicked.connect(lambda: self.events.changeGain(0.1))
        self._connectTools()
        self.setFocus()              # no button starts selected, so Space cannot press one by surprise

    def _connectTools(self):
        self.pilotPage.address = self.settings.address
        self.pilotPage.setTools(self.tools)

    def applySettings(self, settings):
        tools = self.tools
        super().applySettings(settings)
        if self.tools is not tools:
            self._connectTools()

    def showTelemetry(self, t):
        super().showTelemetry(t)
        self._chip(self.linkLabel, "Connected" if t.connected else "Not connected", "good" if t.connected else "bad")
        level = f"{t.battery}%, " if t.battery >= 0 else ""
        self._chip(self.batteryLabel, f"Battery {level}{t.voltage:.1f} V" if t.connected else "Battery --",
                   "warn" if t.connected and 0 <= t.battery < 20 else "")

    def showController(self, connected, name):
        super().showController(connected, name)
        self.pilotPage.controllerConnected = connected
        self._chip(self.padLabel, "Controller ready" if connected else "No controller", "good" if connected else "bad")
        self.padLabel.setToolTip(name)

    def showGain(self, gain):
        super().showGain(gain)
        self._chip(self.gainLabel, f"Speed {gain:.0%}", "")
