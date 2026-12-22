"""Main flying screen: camera grid, telemetry, mode and arm buttons. Layout: ui/PilotPage.ui

The camera views are made in code, because their number comes from Settings.
"""
import math

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtWidgets import QWidget

from VortexStation.loadUi import loadUi
from VortexStation.widgets import CameraView
from VortexVehicle.Px4Modes import AUTONOMOUS_MODES, MANUAL_MODES


class PilotPage(QWidget):
    modeRequested = pyqtSignal(str)
    armRequested = pyqtSignal(bool)

    def __init__(self, cameras):
        super().__init__()
        loadUi("PilotPage", self)
        self._cameras = cameras
        self.views = []
        self._big = None
        self._mode = None
        self.values = {"Roll / pitch": self.attitudeValue, "Depth": self.depthValue, "Speed": self.speedValue,
                       "Battery": self.batteryValue, "Messages": self.messagesValue}
        self.modeButtons = {}
        for mode in MANUAL_MODES + AUTONOMOUS_MODES:
            button = getattr(self, f"{mode.lower()}Button")
            button.clicked.connect(lambda _, m=mode: self._requestMode(m))
            self.modeButtons[mode] = button
        self.armButton.clicked.connect(lambda: self.armRequested.emit(True))
        self.disarmButton.clicked.connect(lambda: self.armRequested.emit(False))
        self._timer = QTimer(self, interval=33, timeout=self._refreshCameras)
        self._timer.start()

    # ---- cameras ----
    def setViews(self, sources):
        """Which source each view shows. The same source may be in several views."""
        sources = [s for s in sources if s.strip()]
        self._cameras.apply(sources)
        while len(self.views) > len(sources):
            view = self.views.pop()
            self.cameraGrid.removeWidget(view)
            view.deleteLater()
        while len(self.views) < len(sources):
            view = CameraView(len(self.views), self._cameras)
            view.doubleClicked.connect(self._toggleBig)
            self.views.append(view)
        for view, source in zip(self.views, sources):
            view.source = source
        self._big = None
        self._arrange()

    def _toggleBig(self, number):
        self._big = None if self._big == number else number
        self._arrange()

    def _arrange(self):
        for i in range(8):
            self.cameraGrid.setRowStretch(i, 0)
            self.cameraGrid.setColumnStretch(i, 0)
        shown = [v for v in self.views if self._big in (None, v.number)]
        columns = max(1, math.ceil(math.sqrt(len(shown))))
        for view in self.views:
            view.setVisible(view in shown)
        for i, view in enumerate(shown):
            self.cameraGrid.addWidget(view, i // columns, i % columns)
            self.cameraGrid.setRowStretch(i // columns, 1)
            self.cameraGrid.setColumnStretch(i % columns, 1)

    def _refreshCameras(self):
        for view in self.views:
            if view.isVisible():
                view.refresh()

    # ---- vehicle ----
    def _requestMode(self, mode):
        self._showMode()          # the button lights up only when the vehicle confirms
        self.modeRequested.emit(mode)

    def _showMode(self):
        for name, button in self.modeButtons.items():
            button.setChecked(name == self._mode)

    def showTelemetry(self, t):
        self.attitude.set(t.roll, t.pitch, t.heading)
        texts = (f"{t.roll:+.1f}° / {t.pitch:+.1f}°", f"{t.depth:.2f} m", f"{t.speed:.2f} m/s",
                 f"{t.voltage:.1f} V" + (f"  {t.battery}%" if t.battery >= 0 else ""),
                 f"{t.messages_per_second:.0f} /s")
        for label, text in zip(self.values.values(), texts):
            label.setText(text if t.connected else "-")
        self._mode = t.mode if t.connected else None
        self._showMode()
        for button in (*self.modeButtons.values(), self.armButton, self.disarmButton):
            button.setEnabled(t.connected)

    def showMotion(self, motion):
        self.motion.set(motion)

    def addMessage(self, text):
        self.log.appendPlainText(text)
