"""The main window. Its look comes from form.ui (Qt Designer), exported to UI_MainWindow.py."""
from PyQt5.QtCore import QEasingCurve, QEvent, QPropertyAnimation, Qt, QTimer
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QMainWindow, QSizeGrip

from VortexCameras.CameraManager import CameraManager
from VortexController.names import MOTIONS, TOOL_NAMES
from VortexSettings.Settings import CAMERAS
from VortexStation.PyqtController import PyqtController
from VortexStation.PyqtControllerEvents import PyqtControllerEvents
from VortexStation.PyqtVehicle import PyqtVehicle
from VortexStation.SettingsForm import SettingsForm
from VortexStation.UI_MainWindow import Ui_MainWindow
from VortexTools.ToolManager import ToolManager
from VortexVehicle.Px4Modes import AUTONOMOUS_MODES, MANUAL_MODES

MENU_OPEN, MENU_CLOSED = 110, 46
PLACES = [f"{page}{corner}" for page in ("mainHomePage", "secondHomePage")
          for corner in ("TopLeft", "TopRight", "BottomLeft", "BottomRight")]
# picture in the middle of a dial: (positive, negative)
PICTURES = {"surge": ("arrow-up", "arrow-down"), "sway": ("arrow-right", "arrow-left"), "yaw": ("rotate-cw", "rotate-ccw"),
            "heave": ("upload", "download"), "servo": ("chevrons-right", "chevrons-left")}
GAUGE_STYLE = ("QFrame {{ border-radius: 58px; background: qconicalgradient(cx:0.5, cy:0.5, angle:90, "
               "stop:{:.3f} #44475A, stop:{:.3f} #FFB86C); }}")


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
        self.views = [getattr(self, f"{place}CameraLabel") for place in PLACES]
        self.toolButtons = [getattr(self, f"{name[0].lower()}{name[1:]}Button") for name in TOOL_NAMES]
        self.modeButtons = {"STABILIZED": self.stabilizeButton, "ALTITUDE": self.altitudeHoldButton,
                            **{mode: getattr(self, f"{mode.lower()}ModeButton") for mode in MANUAL_MODES + AUTONOMOUS_MODES
                               if mode not in ("STABILIZED", "ALTITUDE")}}
        self._gauges = {}

        self.controller = PyqtController(controller, self.settings.controls, self)
        self.events = PyqtControllerEvents(self.settings.controls, self)
        self._connectVehicle()
        self._connectWindow()
        self._connectPilot()
        self._connectSettings()

        self._applyCameras()
        self.showController(False, "")
        self.showMotion(dict.fromkeys(MOTIONS, 0.0))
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
        *tools, servo = self.settings.outputs
        self.events.connect(self.vehicle, ToolManager(tools, self.vehicle), servo)
        self.showTools()

    def _connectWindow(self):
        self.exitButton.clicked.connect(self.close)
        self.minimizeButton.clicked.connect(self.showMinimized)
        self.maximizeButton.clicked.connect(self._toggleMaximized)
        self.navigationButton.clicked.connect(self._toggleMenu)
        self.headerFrame.installEventFilter(self)          # drag the window by its title bar
        self.titleLabel.installEventFilter(self)
        self.footerFrame.layout().addWidget(QSizeGrip(self))
        self._menuAnimation = QPropertyAnimation(self.mainBodyLeftButtonsFrame, b"maximumWidth", self)
        self._menuAnimation.setDuration(180)
        self._menuAnimation.setEasingCurve(QEasingCurve.InOutCubic)
        self.homeButton.clicked.connect(lambda: self.showCameras(self.mainHomePage))
        self.cameraButton.clicked.connect(lambda: self.showCameras(self.secondHomePage))
        self.settingsButton.clicked.connect(lambda: self.showPage(self.settingsPage))

    def _connectPilot(self):
        self.controller.motionChanged.connect(self.events.motionSlot)
        self.controller.motionChanged.connect(self.showMotion)
        self.controller.actionPressed.connect(self.events.actionSlot)
        self.controller.connectionChanged.connect(self.showController)
        self.events.toolChanged.connect(self.showTools)
        self.events.gainChanged.connect(self.showGain)
        self.events.cameraSwitched.connect(self.switchCameras)
        self.armButton.clicked.connect(lambda: self.vehicle.setArmed(True))
        self.disarmButton.clicked.connect(lambda: self.vehicle.setArmed(False))
        for mode, button in self.modeButtons.items():
            button.clicked.connect(lambda _, m=mode: self._requestMode(m))
        for index, button in enumerate(self.toolButtons):
            button.clicked.connect(lambda _, i=index: self.events.toolSlot(i))
        for view in self.views:
            view.doubleClicked.connect(lambda v=view: self.enlarge(v))

    def _connectSettings(self):
        for button, page in ((self.controllerSettingsButton, self.controllerSettingsPage),
                             (self.cameraSettingsButton, self.cameraSettingsPage),
                             (self.generalSettingsButton, self.generalSettingsPage)):
            button.clicked.connect(lambda _, p=page: self._openSettings(p))
        for button in (self.saveControllerButton, self.saveCameraButton, self.saveGeneralButton):
            button.clicked.connect(self.saveSettings)
        self.controller.stateChanged.connect(self._showPressed)

    # ---- window ----
    def _toggleMaximized(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _toggleMenu(self):
        opening = self._menuAnimation.endValue() == MENU_CLOSED
        self._menuAnimation.stop()
        self._menuAnimation.setStartValue(self.mainBodyLeftButtonsFrame.width())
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

    def showCameras(self, page):
        self.homePageStackedWidget.setCurrentWidget(page)
        self.showPage(self.homePage)

    def switchCameras(self):
        onHome = self.homePageStackedWidget.currentWidget() is self.mainHomePage
        (self.cameraButton if onHome else self.homeButton).click()

    def _showPressed(self, state):
        if self.controllerSettingsPage.isVisible():
            self.form.showPressed(state)

    def showPage(self, page):
        self.mainBodyStackedWidget.setCurrentWidget(page)
        # Pressing buttons to look them up must not arm or move the vehicle.
        self.controller.active = page is not self.controllerSettingsPage

    # ---- cameras ----
    def _applyCameras(self):
        shown = [self.settings.sourceAt(place) for place in range(1, CAMERAS + 1)]
        self.cameras.apply(shown)
        for view, source in zip(self.views, shown):
            view.setCamera(self.cameras, source)

    def enlarge(self, view):
        """Show one camera over the whole page, or all four again."""
        page = view.parent().parent()
        others = [v.parent() for v in self.views if v.parent().parent() is page and v is not view]
        big = others[0].isVisible()
        layout = page.layout()
        row, column, *_ = layout.getItemPosition(layout.indexOf(view.parent()))
        for frame in others:
            frame.setVisible(not big)
        for i in range(2):
            layout.setRowStretch(i, int(not big or i == row))
            layout.setColumnStretch(i, int(not big or i == column))

    def _refreshCameras(self):
        for view in self.views:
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
        self.homeButton.click()
        self.showMessage("Settings saved")

    # ---- showing ----
    def _requestMode(self, mode):
        self._showMode()                          # lights up only when the vehicle confirms
        self.vehicle.setMode(mode)

    def _showMode(self):
        for name, button in self.modeButtons.items():
            button.setChecked(name == self._mode)

    def showTelemetry(self, t):
        self.events.setVehicleConnected(t.connected)
        self.headingValueLabel.setText(f"{round(t.heading) % 360}" if t.connected else "--")
        self.depthValueLabel.setText(f"{round(t.depth, 2) + 0.0:.2f}" if t.connected else "--")
        self.phValueLabel.setText(f"{t.ph:.1f}" if t.ph >= 0 else "--")
        battery = f"{t.voltage:.1f} V" + (f" {t.battery}%" if t.battery >= 0 else "")
        self.stateLabel.setText(f"Roll {round(t.roll):+d}°  Pitch {round(t.pitch):+d}°  {t.speed:.1f} m/s  {battery}"
                                if t.connected else "")
        self._mode = t.mode if t.connected else None
        self._showMode()
        for button in (*self.modeButtons.values(), self.armButton, self.disarmButton):
            button.setEnabled(t.connected)
        self.armButton.setEnabled(t.connected and not t.armed)
        self._status(self.linkLabel, "Vehicle connected" if t.connected else "Waiting for vehicle", "good" if t.connected else "bad")
        self._status(self.armLabel, "ARMED" if t.armed else "Disarmed", "warn" if t.armed else "")

    def showMotion(self, motion):
        self._showGauge("fourThrusters", motion, ("surge", "sway", "yaw"))
        self._showGauge("upDownThrusters", motion, ("heave",))
        self._showGauge("servo", motion, ("servo",))

    def _showGauge(self, gauge, motion, names):
        """The dial shows what the sticks ask for, not measured thrust."""
        name = max(names, key=lambda n: abs(motion[n]))
        percent = round(abs(motion[name]) * 100)
        shown = (percent, PICTURES[name][motion[name] < 0] if percent else "")
        if self._gauges.get(gauge) != shown:
            self._gauges[gauge] = shown
            self.circularGaugeValue(getattr(self, f"{gauge}Gauge"), percent)
            label = getattr(self, f"{gauge}Label")
            label.setPixmap(QPixmap(f":/icons/{shown[1]}.svg").scaledToWidth(44, Qt.SmoothTransformation)) if percent else label.clear()

    @staticmethod
    def circularGaugeValue(gauge, percent):
        stop = 1 - percent / 100
        gauge.setStyleSheet("QFrame { border-radius: 58px; background: %s; }" % ("#44475A" if percent == 0 else "#FFB86C")
                            if percent in (0, 100) else GAUGE_STYLE.format(stop - 0.001, stop))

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
        self.gainValueLabel.setText(f"{gain * 100:.0f}")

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
