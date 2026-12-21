"""Settings editor. Works on a copy: nothing changes until Save is pressed."""
import copy

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from VortexController.names import ACTIONS, AXIS_NAMES, BUTTON_NAMES, MOTIONS
from VortexSettings.Settings import MAX_VIEWS, Settings

UNUSED = "Not used"


class SettingsPage(QWidget):
    saveRequested = pyqtSignal(object)
    bindingChanged = pyqtSignal(bool)      # True while waiting for a button press

    def __init__(self, settings):
        super().__init__()
        self._waiting = None               # ("button", action) or ("axis", motion)
        self._heldAtStart = None
        content = QWidget()
        columns = QHBoxLayout(content)
        columns.addWidget(self._buildControls(), 1)
        right = QVBoxLayout()
        right.addWidget(self._buildVehicle())
        right.addWidget(self._buildCameras())
        right.addWidget(self._buildTools())
        right.addStretch()
        columns.addLayout(right, 1)
        scroll = QScrollArea(widgetResizable=True)
        scroll.setWidget(content)
        save = QPushButton("Save and apply", objectName="primary")
        save.clicked.connect(self._save)
        defaults = QPushButton("Load defaults")
        defaults.clicked.connect(lambda: self.show_(Settings()))
        self.message = QLabel()
        bottom = QHBoxLayout()
        bottom.addWidget(self.message, 1)
        bottom.addWidget(defaults)
        bottom.addWidget(save)
        layout = QVBoxLayout(self)
        layout.addWidget(scroll)
        layout.addLayout(bottom)
        self.show_(settings)

    # ---- building ----
    def _buildControls(self):
        box = QGroupBox("Controls")
        grid = QGridLayout(box)
        self.axisBoxes, self.invertBoxes, self.buttonBoxes, self._bindButtons = {}, {}, {}, {}
        for motion in MOTIONS:
            row = grid.rowCount()
            self.axisBoxes[motion] = self._combo(AXIS_NAMES)
            self.invertBoxes[motion] = QCheckBox("Invert")
            grid.addWidget(QLabel(motion.capitalize()), row, 0)
            grid.addWidget(self.axisBoxes[motion], row, 1)
            grid.addWidget(self.invertBoxes[motion], row, 2)
            grid.addWidget(self._bindButton(("axis", motion)), row, 3)
        for action, title in ACTIONS.items():
            row = grid.rowCount()
            self.buttonBoxes[action] = self._combo([UNUSED] + BUTTON_NAMES)
            grid.addWidget(QLabel(title), row, 0)
            grid.addWidget(self.buttonBoxes[action], row, 1, 1, 2)
            grid.addWidget(self._bindButton(("button", action)), row, 3)
        self.numbers = {}
        for name, low, high in (("deadzone", 0, 0.8), ("expo", 0, 1), ("gain", 0.1, 1)):
            row = grid.rowCount()
            self.numbers[name] = QDoubleSpinBox(minimum=low, maximum=high, singleStep=0.05)
            grid.addWidget(QLabel({"gain": "Speed gain"}.get(name, name.capitalize())), row, 0)
            grid.addWidget(self.numbers[name], row, 1, 1, 2)
        return box

    def _combo(self, items):
        combo = QComboBox()
        combo.addItems(items)
        combo.wheelEvent = lambda event: event.ignore()   # scrolling the page must not change a binding
        return combo

    def _bindButton(self, target):
        button = QPushButton("Bind")
        button.clicked.connect(lambda: self._startBinding(target))
        self._bindButtons[target] = button
        return button

    def _buildVehicle(self):
        box = QGroupBox("Vehicle link")
        self.address = QLineEdit()
        QFormLayout(box).addRow("PyMAVLink address", self.address)
        return box

    def _buildCameras(self):
        box = QGroupBox("Camera views")
        form = QFormLayout(box)
        self.viewEdits = [QLineEdit(placeholderText="empty = view hidden") for _ in range(MAX_VIEWS)]
        for i, edit in enumerate(self.viewEdits):
            form.addRow(f"View {i + 1}", edit)
        hint = QLabel("0 = webcam, rtsp://..., video file, gst:PIPELINE, test:1.\nUse one source in several views if needed.")
        hint.setObjectName("muted")
        form.addRow(hint)
        return box

    def _buildTools(self):
        box = QGroupBox("Tools")
        grid = QGridLayout(box)
        for i, text in enumerate(("Name", "Output", "Off", "On")):
            grid.addWidget(QLabel(text), 0, i)
        self.toolRows = []
        for row in range(1, 7):
            name = QLineEdit(placeholderText="empty = no tool")
            output = QSpinBox(minimum=1, maximum=6)
            off = QDoubleSpinBox(minimum=-1, maximum=1, singleStep=0.1)
            on = QDoubleSpinBox(minimum=-1, maximum=1, singleStep=0.1)
            for i, widget in enumerate((name, output, off, on)):
                grid.addWidget(widget, row, i)
            self.toolRows.append((name, output, off, on))
        return box

    # ---- values ----
    def show_(self, settings):
        c = settings.controls
        for motion, binding in c.axes.items():
            self.axisBoxes[motion].setCurrentText(binding["axis"])
            self.invertBoxes[motion].setChecked(binding["invert"])
        for action, button in c.buttons.items():
            self.buttonBoxes[action].setCurrentText(button or UNUSED)
        for name, box in self.numbers.items():
            box.setValue(getattr(c, name))
        self.address.setText(settings.address)
        for i, edit in enumerate(self.viewEdits):
            edit.setText(settings.views[i] if i < len(settings.views) else "")
        for i, (name, output, off, on) in enumerate(self.toolRows):
            tool = settings.tools[i] if i < len(settings.tools) else {"name": "", "output": i + 1, "off": -1, "on": 1}
            name.setText(tool["name"])
            output.setValue(tool["output"])
            off.setValue(tool["off"])
            on.setValue(tool["on"])
        self.message.clear()

    def read(self):
        s = copy.deepcopy(Settings())
        for motion in MOTIONS:
            s.controls.axes[motion] = {"axis": self.axisBoxes[motion].currentText(),
                                       "invert": self.invertBoxes[motion].isChecked()}
        for action, box in self.buttonBoxes.items():
            s.controls.buttons[action] = "" if box.currentText() == UNUSED else box.currentText()
        for name, box in self.numbers.items():
            setattr(s.controls, name, round(box.value(), 2))
        s.address = self.address.text().strip()
        s.views = [e.text().strip() for e in self.viewEdits if e.text().strip()]
        s.tools = [{"name": n.text().strip(), "output": o.value(), "off": round(off.value(), 2), "on": round(on.value(), 2)}
                   for n, o, off, on in self.toolRows if n.text().strip()]
        return s

    def _save(self):
        self.stopBinding()
        settings = self.read()
        try:
            settings.validate()
        except ValueError as error:
            self.message.setText(f"Not saved: {error}")
            return
        self.saveRequested.emit(settings)

    # ---- press to bind ----
    def _startBinding(self, target):
        self.stopBinding()
        self._waiting, self._heldAtStart = target, None
        self._bindButtons[target].setText("Press..." if target[0] == "button" else "Move...")
        self.bindingChanged.emit(True)

    def stopBinding(self):
        if self._waiting:
            self._bindButtons[self._waiting].setText("Bind")
            self._waiting = None
            self.bindingChanged.emit(False)

    def controllerSlot(self, state):
        if not self._waiting or not state.connected:
            return
        if self._heldAtStart is None:
            self._heldAtStart = state
            return
        kind, name = self._waiting
        if kind == "button":
            for button in state.buttons - self._heldAtStart.buttons:
                self.buttonBoxes[name].setCurrentText(button)
                return self.stopBinding()
        else:
            for axis, value in state.axes.items():
                if abs(value - self._heldAtStart.axes[axis]) > 0.6:
                    self.axisBoxes[name].setCurrentText(axis)
                    return self.stopBinding()
