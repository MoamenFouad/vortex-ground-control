"""Settings editor. Works on a copy: nothing changes until Save is pressed. Layout: ui/SettingsPage.ui"""
import copy

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QWidget

from VortexController.names import ACTIONS, AXIS_NAMES, BUTTON_NAMES, MOTIONS
from VortexSettings.Settings import MAX_VIEWS, Settings
from VortexStation.loadUi import loadUi

UNUSED = "Not used"


class SettingsPage(QWidget):
    saveRequested = pyqtSignal(object)
    bindingChanged = pyqtSignal(bool)      # True while waiting for a button press

    def __init__(self, settings):
        super().__init__()
        loadUi("SettingsPage", self)
        self._waiting = None               # ("button", action) or ("axis", motion)
        self._heldAtStart = None
        self.axisBoxes, self.invertBoxes, self.buttonBoxes, self._bindButtons = {}, {}, {}, {}
        for motion in MOTIONS:
            self.axisBoxes[motion] = self._fill(getattr(self, f"{motion}Axis"), AXIS_NAMES)
            self.invertBoxes[motion] = getattr(self, f"{motion}Invert")
            self._connectBind(("axis", motion), getattr(self, f"{motion}Bind"))
        for action in ACTIONS:
            self.buttonBoxes[action] = self._fill(getattr(self, f"{action}_combo"), [UNUSED] + BUTTON_NAMES)
            self._connectBind(("button", action), getattr(self, f"{action}_bind"))
        self.numbers = {"deadzone": self.deadzoneSpin, "expo": self.expoSpin, "gain": self.gainSpin}
        self.viewEdits = [getattr(self, f"view{i}Edit") for i in range(1, MAX_VIEWS + 1)]
        self.toolRows = [tuple(getattr(self, f"tool{i}{part}") for part in ("Name", "Output", "Off", "On"))
                         for i in range(1, 7)]
        self.saveButton.clicked.connect(self._save)
        self.defaultsButton.clicked.connect(lambda: self.show_(Settings()))
        self.show_(settings)

    def _fill(self, combo, items):
        combo.addItems(items)
        combo.wheelEvent = lambda event: event.ignore()   # scrolling the page must not change a binding
        return combo

    def _connectBind(self, target, button):
        button.clicked.connect(lambda: self._startBinding(target))
        self._bindButtons[target] = button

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
