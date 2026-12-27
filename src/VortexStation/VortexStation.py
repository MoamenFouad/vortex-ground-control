"""The main window. Its look comes from form.ui (Qt Designer), exported to UI_MainWindow.py."""
from PyQt5.QtCore import QEasingCurve, QEvent, QPropertyAnimation, Qt, QTimer
from PyQt5.QtWidgets import QMainWindow, QSizeGrip

from VortexCameras.CameraManager import CameraManager
from VortexController.names import TOOL_NAMES
from VortexSettings.Settings import CAMERAS
from VortexStation.PyqtController import PyqtController
from VortexStation.PyqtControllerEvents import PyqtControllerEvents
from VortexStation.PyqtVehicle import PyqtVehicle
from VortexStation.SettingsForm import SettingsForm
from VortexStation.UI_MainWindow import Ui_MainWindow
from VortexTools.ToolManager import ToolManager
from VortexVehicle.Px4Modes import AUTONOMOUS_MODES, MANUAL_MODES

MENU_OPEN, MENU_CLOSED = 140, 46


class VortexMainWindow(QMainWindow, Ui_MainWindow):
    def __init__(self, store, controller, vehicleFactory):
        super().__init__()
        self.setupUi(self)                       # everything drawn in Qt Designer
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.store = store
        self.settings = store.load()
        self._vehicleFactory = vehicleFactory
        self._mode = None
        self.cameras = CameraManager()
        self.form = SettingsForm(self)
        self.views = [getattr(self, f"camera{i}View") for i in range(1, CAMERAS + 1)]
        self.toolButtons = [getattr(self, f"{name}Button") for name in
                            ("led", "rightGripper", "leftGripper", "liftBag", "rotatingGripper", "sampleTool", "fluidSuction")]
        self.modeButtons = {mode: getattr(self, f"{mode.lower()}ModeButton") for mode in MANUAL_MODES + AUTONOMOUS_MODES}
        self.homeLocation = 0

        self.controller = PyqtController(controller, self.settings.controls, self)
        self.events = PyqtControllerEvents(None, None, self.settings.controls, self)
        self._connectVehicle()
        self._connectWindow()
        self._connectPilot()
        self._connectSettings()

        self._applyCameras()
        self.showController(False, "")
        self.showGain(self.settings.controls.gain)
        if store.warning:
            self.showMessage(store.warning)
        self._cameraTimer = QTimer(self, interval=33, timeout=self._refreshCameras)
        self._cameraTimer.start()
        self.controller.start()

    # ---- connecting ----
    def _connectVehicle(self):
        self.vehicle = self._vehicleFactory(self.settings.address)
        self.pyqtVehicle = PyqtVehicle(self.vehicle, self)
        self.pyqtVehicle.telemetryChanged.connect(self.showTelemetry)
        self.pyqtVehicle.messageReceived.connect(self.showMessage)
        self._connectTools()
        self.vehicle.start()

    def _connectTools(self):
        self.events.vehicle = self.vehicle
        self.events.tools = ToolManager(self.settings.outputs, self.vehicle)
        self.showTools()

    def _connectWindow(self):
        self.closeButton.clicked.connect(self.close)
        self.minimizeButton.clicked.connect(self.showMinimized)
        self.maximizeButton.clicked.connect(self._toggleMaximized)
        self.menuButton.clicked.connect(self._toggleMenu)
        self.headerFrame.installEventFilter(self)          # drag the window by its title bar
        self.titleLabel.installEventFilter(self)
        self.footerFrame.layout().addWidget(QSizeGrip(self))
        self._menuAnimation = QPropertyAnimation(self.menuFrame, b"maximumWidth", self)
        self._menuAnimation.setDuration(180)
        self._menuAnimation.setEasingCurve(QEasingCurve.InOutCubic)
        self.homeButton.clicked.connect(lambda: self.showPage(self.homePage))
        self.cameraButton.clicked.connect(lambda: self.showPage(self.cameraPage))
        self.settingsButton.clicked.connect(lambda: self.showPage(self.settingsPage))

    def _connectPilot(self):
        self.controller.motionChanged.connect(self.events.motionSlot)
        self.controller.motionChanged.connect(self.showMotion)
        self.controller.actionPressed.connect(self.events.actionSlot)
        self.controller.connectionChanged.connect(self.showController)
        self.events.toolChanged.connect(self.showTools)
        self.events.gainChanged.connect(self.showGain)
        self.armButton.clicked.connect(lambda: self.vehicle.setArmed(True))
        self.disarmButton.clicked.connect(lambda: self.vehicle.setArmed(False))
        for mode, button in self.modeButtons.items():
            button.clicked.connect(lambda _, m=mode: self._requestMode(m))
        for index, button in enumerate(self.toolButtons):
            button.clicked.connect(lambda _, i=index: self.events.toolSlot(i))
        for location, view in enumerate(self.views):
            view.doubleClicked.connect(lambda n=location: self.showOnHome(n))

    def _connectSettings(self):
        for button, page in ((self.controllerSettingsButton, self.controllerSettingsPage),
                             (self.cameraSettingsButton, self.cameraSettingsPage),
                             (self.generalSettingsButton, self.generalSettingsPage)):
            button.clicked.connect(lambda _, p=page: self._openSettings(p))
        for button in (self.saveControllerButton, self.saveCameraButton, self.saveGeneralButton):
            button.clicked.connect(self.saveSettings)
        self.controller.stateChanged.connect(lambda state: self.form.showPressed(state.buttons))

    # ---- window ----
    def _toggleMaximized(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _toggleMenu(self):
        opening = self._menuAnimation.endValue() == MENU_CLOSED
        self._menuAnimation.stop()
        self._menuAnimation.setStartValue(self.menuFrame.width())
        self._menuAnimation.setEndValue(MENU_OPEN if opening else MENU_CLOSED)
        self._menuAnimation.start()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
            handle = self.windowHandle()
            return bool(handle and handle.startSystemMove())
        if event.type() == QEvent.MouseButtonDblClick:
            self._toggleMaximized()
            return True
        return super().eventFilter(watched, event)

    def showPage(self, page):
        self.bodyStackedWidget.setCurrentWidget(page)
        # Pressing buttons to look them up must not arm or move the vehicle.
        self.controller.active = page is not self.controllerSettingsPage

    # ---- cameras ----
    def _applyCameras(self):
        shown = [self.settings.sourceAt(i) for i in range(CAMERAS)]
        self.cameras.apply(shown)
        for location, view in enumerate(self.views):
            camera = self.settings.locations[location]
            view.setCamera(self.cameras, shown[location], f"Camera{camera}" if shown[location] else "")
        self.showOnHome(self.homeLocation, openPage=False)

    def showOnHome(self, location, openPage=True):
        """Put this location's camera in the large view on Home."""
        self.homeLocation = location
        view = self.views[location]
        self.homeCameraView.setCamera(self.cameras, view.source, view.title)
        if openPage:
            self.homeButton.setChecked(True)
            self.showPage(self.homePage)

    def _refreshCameras(self):
        for view in (self.homeCameraView, *self.views):
            if view.isVisible():
                view.refresh()

    # ---- settings ----
    def _openSettings(self, page):
        self.form.show_(self.settings)            # unsaved edits from an earlier visit are dropped
        self.showPage(page)

    def saveSettings(self):
        try:
            settings = self.form.read()
            self.store.save(settings)
        except (ValueError, OSError) as error:
            self.showMessage(f"Not saved. {error}")
            return
        old, self.settings = self.settings, settings
        self.controller.setControls(settings.controls)
        self.events.controls = settings.controls
        self.showGain(settings.controls.gain)
        if (settings.sources, settings.locations) != (old.sources, old.locations):
            self._applyCameras()
        if settings.address != old.address:
            self.vehicle.stop()
            self.pyqtVehicle.telemetryChanged.disconnect()
            self._connectVehicle()
        elif settings.outputs != old.outputs:
            self._connectTools()
        self.showMessage("Settings saved")

    # ---- showing ----
    def _requestMode(self, mode):
        self._showMode()                          # lights up only when the vehicle confirms
        self.vehicle.setMode(mode)

    def _showMode(self):
        for name, button in self.modeButtons.items():
            button.setChecked(name == self._mode)

    def showTelemetry(self, t):
        values = ((self.depthValue, f"{round(t.depth, 1) + 0.0:.1f} m"), (self.headingValue, f"{round(t.heading) % 360:03d}°"),
                  (self.rollValue, f"{round(t.roll):+d}°"), (self.pitchValue, f"{round(t.pitch):+d}°"),
                  (self.speedValue, f"{t.speed:.1f} m/s"),
                  (self.batteryValue, f"{t.voltage:.1f} V" + (f", {t.battery}%" if t.battery >= 0 else "")))
        for label, text in values:
            label.setText(text if t.connected else "--")
        self._mode = t.mode if t.connected else None
        self._showMode()
        for button in (*self.modeButtons.values(), self.armButton, self.disarmButton):
            button.setEnabled(t.connected)
        self.armButton.setEnabled(t.connected and not t.armed)
        self._status(self.linkLabel, "Vehicle connected" if t.connected else "Waiting for vehicle", "good" if t.connected else "bad")
        self._status(self.armLabel, "ARMED" if t.armed else "Disarmed", "warn" if t.armed else "")

    def showMotion(self, motion):
        self.fourThrustersDial.show_(motion["surge"], motion["sway"], motion["yaw"])
        self.upDownThrustersDial.show_(motion["heave"])

    def showTools(self):
        tools = self.events.tools
        for button, name, on, output in zip(self.toolButtons, TOOL_NAMES, tools.states, tools.outputs):
            button.setChecked(on)
            button.setEnabled(bool(output))
            button.setToolTip(f"{name}: PX4 output {output}" if output else f"{name} has no output yet. Set it in General settings.")

    def showController(self, connected, name):
        self._status(self.controllerLabel, "Controller connected" if connected else "No controller", "good" if connected else "bad")
        self.controllerLabel.setToolTip(name)

    def showGain(self, gain):
        self._status(self.gainLabel, f"Gain {gain:.0%}", "")

    def showMessage(self, text):
        self.messageLabel.setText(text.strip())
        self.messageLabel.setToolTip(text.strip())

    @staticmethod
    def _status(label, text, state):
        if (label.text(), label.property("state")) != (text, state):
            label.setText(text)
            label.setProperty("state", state)
            label.style().unpolish(label)
            label.style().polish(label)

    def closeEvent(self, event):
        self.controller.stop()
        self.vehicle.setManualControl(0, 0, 0, 0)
        self.vehicle.stop()
        self.cameras.stop()
        super().closeEvent(event)
