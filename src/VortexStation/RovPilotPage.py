"""ROV pilot screen: one large camera with overlay, small cameras to pick from. Layout: ui/RovPilotPage.ui"""
import time
from pathlib import Path

import cv2
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QPushButton, QShortcut, QWidget

from VortexStation.loadUi import loadUi
from VortexStation.rovWidgets import Thumbnail
from VortexVehicle.DiveLog import DiveLog, alerts
from VortexVehicle.Px4Modes import AUTONOMOUS_MODES, MANUAL_MODES

PLAIN = {"component arm disarm": "Arm or disarm", "do set mode": "Mode change", "do set actuator": "Tool command",
         ": temporarily rejected": ": refused by the vehicle", ": denied": ": refused by the vehicle",
         ": unsupported": ": not supported by this vehicle"}
SNAPSHOTS = Path.home() / "Pictures" / "Vortex ROV"


class RovPilotPage(QWidget):
    modeRequested = pyqtSignal(str)
    armRequested = pyqtSignal(bool)

    def __init__(self, cameras):
        super().__init__()
        loadUi("RovPilotPage", self)
        self._cameras = cameras
        self.views = []
        self.dive = DiveLog()
        self.address = ""
        self.controllerConnected = False
        self.snapshotFolder = SNAPSHOTS
        self._mode = self._tools = None
        self._selected = 0
        self._wasConnected = self._oldFirmware = False
        self.modeButtons = {}
        for mode in MANUAL_MODES + AUTONOMOUS_MODES:
            button = getattr(self, f"{mode.lower()}Button")
            button.clicked.connect(lambda _, m=mode: self._requestMode(m))
            self.modeButtons[mode] = button
        self.armButton.held.connect(lambda: self.armRequested.emit(True))
        self.disarmButton.clicked.connect(lambda: self.armRequested.emit(False))
        self.resetButton.clicked.connect(self.dive.reset)
        self.overlayButton.toggled.connect(self._setOverlay)
        self.wideButton.toggled.connect(self._setWide)
        self.snapshotButton.clicked.connect(self.saveSnapshot)
        self.video.doubleClicked.connect(lambda _: self.wideButton.toggle())
        self.thumbLayout.addStretch(1)
        for key, action in (("H", self.overlayButton.toggle), ("F", self.wideButton.toggle), ("S", self.saveSnapshot),
                            *((str(i + 1), lambda i=i: self.select(i)) for i in range(8))):
            QShortcut(QKeySequence(key), self, action, context=Qt.WindowShortcut)
        self._timer = QTimer(self, interval=33, timeout=self._refreshCameras)
        self._timer.start()

    # ---- cameras ----
    def setViews(self, sources):
        sources = [s for s in sources if s.strip()]
        self._cameras.apply(sources)
        while len(self.views) > len(sources):
            view = self.views.pop()
            self.thumbLayout.removeWidget(view)
            view.deleteLater()
        while len(self.views) < len(sources):
            view = Thumbnail(len(self.views), self._cameras)
            view.clicked.connect(self.select)
            self.thumbLayout.insertWidget(len(self.views), view, 100)
            self.views.append(view)
        for view, source in zip(self.views, sources):
            view.source = source
            view.setToolTip(source)
        self._showThumbs()
        self.select(min(self._selected, max(0, len(sources) - 1)))

    def select(self, number):
        if number >= len(self.views):
            if not self.views:
                self.video.setCamera(self._cameras, 0, "")
            return
        self._selected = number
        self.video.setCamera(self._cameras, number, self.views[number].source)
        for view in self.views:
            view.selected = view.number == number
            view.update()

    def _showThumbs(self):
        self.thumbs.setVisible(len(self.views) > 1 and not self.wideButton.isChecked())

    def _setOverlay(self, on):
        self.video.overlay = on
        self.video.update()

    def _setWide(self, wide):
        """Only the camera. Arming, depth and modes stay on the controller and in the overlay."""
        self.panel.setVisible(not wide)
        self.profile.setVisible(not wide)
        self._showThumbs()

    def saveSnapshot(self):
        """The clean camera picture, without the overlay."""
        camera = self._cameras.get(self.video.source)
        frame = camera.latestFrame()[1] if camera else None
        if frame is None:
            self.addMessage("No picture to save, this camera has no signal")
            return
        path = self.snapshotFolder / f"{time.strftime('%Y-%m-%d %H-%M-%S')} view {self._selected + 1}.jpg"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            saved = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]
            path.write_bytes(saved.tobytes())
            self.addMessage(f"Picture saved: {path}")
        except (OSError, cv2.error) as error:
            self.addMessage(f"Picture not saved: {error}")

    def _refreshCameras(self):
        if not self.isVisible():
            return
        self.video.refresh()
        if self.thumbs.isVisible():
            for view in self.views:
                view.refresh()

    # ---- tools ----
    def setTools(self, tools):
        while self.toolsGrid.count():
            self.toolsGrid.takeAt(0).widget().deleteLater()
        self._tools, self._toolButtons = tools, []
        for i in range(len(tools.tools)):
            button = QPushButton(checkable=True)
            button.clicked.connect(lambda _, i=i: tools.toggle(i))
            self.toolsGrid.addWidget(button, i // 2, i % 2)
            self._toolButtons.append(button)
        tools.changed = self.showTools
        self.showTools()

    def showTools(self):
        for i, button in enumerate(self._toolButtons):
            on = self._tools.isOn(i)
            button.setText(f"{self._tools.tools[i]['name']} {'on' if on else 'off'}")
            button.setChecked(on)

    # ---- vehicle ----
    def _requestMode(self, mode):
        self._showMode()          # the button lights up only when the vehicle confirms
        self.modeRequested.emit(mode)

    def _showMode(self):
        for name, button in self.modeButtons.items():
            button.setChecked(name == self._mode)

    def showTelemetry(self, t):
        self.dive.update(t, time.monotonic())
        self._wasConnected |= t.connected
        self._oldFirmware &= t.connected
        self.video.showTelemetry(t, alerts(t, self.controllerConnected, self.address, self._oldFirmware, self._wasConnected))
        self.profile.showHistory(self.dive.history)
        depth = round(t.depth, 1)
        self.depthLabel.setText(f"{abs(depth):.1f}" if t.connected else "--")
        self.depthUnit.setText("m deep" if depth >= 0 else "m above surface")
        self.deepestValue.setText(f"{self.dive.maxDepth:.1f} m")
        turns = round(self.dive.turns, 1)
        self.turnsValue.setText("0" if not turns else f"{abs(turns):.1f} {'right' if turns > 0 else 'left'}")
        self.armedValue.setText(f"{int(self.dive.armedSeconds) // 60}:{int(self.dive.armedSeconds) % 60:02d}")
        self._mode = t.mode if t.connected else None
        self._showMode()
        for button in (*self.modeButtons.values(), self.disarmButton, *getattr(self, "_toolButtons", ())):
            button.setEnabled(t.connected)
        self.armButton.setEnabled(t.connected and not t.armed)

    def showMotion(self, motion):
        self.motion.showMotion(motion)

    def addMessage(self, text):
        text = text.strip()
        self._oldFirmware |= "before 1.18" in text
        if text.endswith(": accepted"):
            return                             # the buttons already show it
        for name, plain in PLAIN.items():
            text = text.replace(name, plain)
        self.log.appendPlainText(text)
