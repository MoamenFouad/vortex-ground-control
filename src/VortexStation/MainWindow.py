"""Builds the parts and connects them. No logic lives here."""
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QTabWidget, QVBoxLayout, QWidget

from VortexCameras.CameraManager import CameraManager
from VortexStation.PilotPage import PilotPage
from VortexStation.PyqtController import PyqtController
from VortexStation.PyqtVehicle import PyqtVehicle
from VortexStation.SettingsPage import SettingsPage
from VortexStation.StationEvents import StationEvents
from VortexStation.ToolsPage import ToolsPage
from VortexTools.ToolManager import ToolManager


class MainWindow(QMainWindow):
    def __init__(self, store, controller, vehicleFactory):
        super().__init__()
        self.setWindowTitle("Vortex Ground Control")
        self.resize(1440, 860)
        self.store = store
        self.settings = store.load()
        self._vehicleFactory = vehicleFactory
        self.cameras = CameraManager()

        self.pilotPage = PilotPage(self.cameras)
        self.settingsPage = SettingsPage(self.settings)
        self._buildVehicle()
        self.toolsPage = ToolsPage(self.tools)
        self.controller = PyqtController(controller, self.settings.controls, self)
        self.events = StationEvents(self.vehicle, self.tools, self.settings, self)

        self.linkLabel, self.armLabel, self.padLabel, self.gainLabel = (QLabel(objectName="chip") for _ in range(4))
        top = QHBoxLayout()
        for label in (self.linkLabel, self.armLabel, self.padLabel, self.gainLabel):
            top.addWidget(label)
        top.addStretch()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.pilotPage, "Pilot")
        self.tabs.addTab(self.toolsPage, "Tools")
        self.tabs.addTab(self.settingsPage, "Settings")
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addLayout(top)
        layout.addWidget(self.tabs)
        self.setCentralWidget(central)

        self.pilotPage.modeRequested.connect(lambda mode: self.vehicle.setMode(mode))
        self.pilotPage.armRequested.connect(lambda armed: self.vehicle.setArmed(armed))
        self.controller.motionChanged.connect(self.events.motionSlot)
        self.controller.actionPressed.connect(self.events.actionSlot)
        self.controller.stateChanged.connect(self.settingsPage.controllerSlot)
        self.controller.connectionChanged.connect(self.showController)
        self.settingsPage.bindingChanged.connect(lambda binding: setattr(self.controller, "active", not binding))
        self.settingsPage.saveRequested.connect(self.applySettings)
        self.tabs.currentChanged.connect(lambda _: self.settingsPage.stopBinding())

        self.showGain(self.settings.controls.gain)
        self.showController(False, "")
        self.pilotPage.setViews(self.settings.views)
        if store.warning:
            self.pilotPage.addMessage(store.warning)
        self.vehicle.start()
        self.controller.start()

    def _buildVehicle(self):
        self.vehicle = self._vehicleFactory(self.settings.address)
        self.pyqtVehicle = PyqtVehicle(self.vehicle, self)
        self.pyqtVehicle.telemetryChanged.connect(self.showTelemetry)
        self.pyqtVehicle.messageReceived.connect(self.pilotPage.addMessage)
        self.tools = ToolManager(self.settings.tools, self.vehicle)

    def applySettings(self, settings):
        """Save, then change only what is different. Running streams keep running."""
        try:
            self.store.save(settings)
        except OSError as error:
            self.settingsPage.message.setText(f"Not saved: {error}")
            return
        old, self.settings = self.settings, settings
        self.events.settings = settings
        self.controller.setControls(settings.controls)
        self.showGain(settings.controls.gain)
        if settings.views != old.views:
            self.pilotPage.setViews(settings.views)
        if settings.address != old.address or settings.tools != old.tools:
            if settings.address != old.address:
                self.vehicle.stop()
                self.pyqtVehicle.telemetryChanged.disconnect()
                self._buildVehicle()
                self.vehicle.start()
            else:
                self.tools = ToolManager(settings.tools, self.vehicle)
            self.events.vehicle, self.events.tools = self.vehicle, self.tools
            self.toolsPage.setTools(self.tools)
        self.settingsPage.message.setText(f"Saved to {self.store.path}")

    # ---- status chips ----
    def _chip(self, label, text, state):
        if label.text() != text or label.property("state") != state:
            label.setText(text)
            label.setProperty("state", state)
            label.style().unpolish(label)
            label.style().polish(label)

    def showTelemetry(self, t):
        self.pilotPage.showTelemetry(t)
        self._chip(self.linkLabel, f"Vehicle connected, {t.mode}" if t.connected else "Waiting for vehicle",
                   "good" if t.connected else "bad")
        self._chip(self.armLabel, "ARMED" if t.armed else "Disarmed", "warn" if t.armed else "")

    def showController(self, connected, name):
        self._chip(self.padLabel, f"Controller: {name}" if connected else "No controller", "good" if connected else "bad")

    def showGain(self, gain):
        self._chip(self.gainLabel, f"Speed gain {gain:.0%}", "")
        self.settingsPage.numbers["gain"].setValue(gain)

    def closeEvent(self, event):
        self.controller.stop()
        self.vehicle.setManualControl(0, 0, 0, 0)
        self.vehicle.stop()
        self.cameras.stop()
        super().closeEvent(event)
