"""Main flying screen: camera grid, telemetry, mode and arm buttons."""
import math

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtWidgets import (QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPlainTextEdit,
                             QPushButton, QVBoxLayout, QWidget)

from VortexStation.widgets import AttitudeView, CameraView, MotionView
from VortexVehicle.Px4Modes import AUTONOMOUS_MODES, MANUAL_MODES


class PilotPage(QWidget):
    modeRequested = pyqtSignal(str)
    armRequested = pyqtSignal(bool)

    def __init__(self, cameras):
        super().__init__()
        self._cameras = cameras
        self.views = []
        self._big = None
        self.grid = QGridLayout()
        self.grid.setSpacing(4)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addLayout(self.grid, 1)
        layout.addWidget(self._buildPanel())
        self._timer = QTimer(self, interval=33, timeout=self._refreshCameras)
        self._timer.start()

    def _buildPanel(self):
        panel = QWidget()
        panel.setFixedWidth(300)
        column = QVBoxLayout(panel)
        column.setContentsMargins(6, 0, 0, 0)
        self.attitude = AttitudeView()
        column.addWidget(self.attitude)
        box = QGroupBox("Telemetry")
        form = QFormLayout(box)
        self.values = {}
        for name in ("Roll / pitch", "Depth", "Speed", "Battery", "Messages"):
            self.values[name] = QLabel("-")
            form.addRow(name, self.values[name])
        column.addWidget(box)
        box = QGroupBox("Sent to vehicle")
        self.motion = MotionView()
        QVBoxLayout(box).addWidget(self.motion)
        column.addWidget(box)
        self.modeButtons = {}
        for title, modes in (("Manual modes", MANUAL_MODES), ("Autonomous modes", AUTONOMOUS_MODES)):
            box = QGroupBox(title)
            grid = QGridLayout(box)
            for i, mode in enumerate(modes):
                button = QPushButton(mode.capitalize(), checkable=True)
                button.clicked.connect(lambda _, m=mode: self._requestMode(m))
                grid.addWidget(button, i // 2, i % 2)
                self.modeButtons[mode] = button
            column.addWidget(box)
        row = QHBoxLayout()
        self.armButton = QPushButton("Arm", objectName="arm")
        self.disarmButton = QPushButton("Disarm")
        self.armButton.clicked.connect(lambda: self.armRequested.emit(True))
        self.disarmButton.clicked.connect(lambda: self.armRequested.emit(False))
        row.addWidget(self.armButton)
        row.addWidget(self.disarmButton)
        column.addLayout(row)
        self.log = QPlainTextEdit(readOnly=True, maximumBlockCount=200)
        self.log.setMinimumHeight(60)
        column.addWidget(self.log, 1)
        self._mode = None
        return panel

    # ---- cameras ----
    def setViews(self, sources):
        """Which source each view shows. The same source may be in several views."""
        sources = [s for s in sources if s.strip()]
        self._cameras.apply(sources)
        while len(self.views) > len(sources):
            view = self.views.pop()
            self.grid.removeWidget(view)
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
            self.grid.setRowStretch(i, 0)
            self.grid.setColumnStretch(i, 0)
        shown = [v for v in self.views if self._big in (None, v.number)]
        columns = max(1, math.ceil(math.sqrt(len(shown))))
        for view in self.views:
            view.setVisible(view in shown)
        for i, view in enumerate(shown):
            self.grid.addWidget(view, i // columns, i % columns)
            self.grid.setRowStretch(i // columns, 1)
            self.grid.setColumnStretch(i % columns, 1)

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
