"""Fills the settings pages of the form and reads them back. Nothing changes until Save is pressed."""
from VortexController.names import ACTIONS, AXIS_NAMES, BUTTON_NAMES, MOTIONS, TOOL_NAMES
from VortexSettings.Settings import CAMERAS, Settings

NONE = "None"


class SettingsForm:
    def __init__(self, ui):
        find = lambda name: getattr(ui, name)
        self.buttonBoxes = {b: find(f"{b}_ComboBox") for b in BUTTON_NAMES}
        self.buttonRows = {b: find(f"{b}_Row") for b in BUTTON_NAMES}
        self.axisBoxes = {m: find(f"{m}AxisComboBox") for m in MOTIONS}
        self.invertBoxes = {m: find(f"{m}InvertCheckBox") for m in MOTIONS}
        self.locationBoxes = [find(f"camera{i}LocationComboBox") for i in range(1, CAMERAS + 1)]
        self.sourceBoxes = [find(f"camera{i}SourceComboBox") for i in range(1, CAMERAS + 1)]
        self.outputBoxes = [find(f"tool{i}OutputComboBox") for i in range(1, len(TOOL_NAMES) + 1)]
        self.numbers = {"deadzone": ui.deadzoneSpinBox, "expo": ui.expoSpinBox, "gain": ui.gainSpinBox}
        self.address = ui.addressLineEdit
        self._names = {title: action for action, title in ACTIONS.items()}
        for boxes, items in ((self.buttonBoxes.values(), [NONE, *ACTIONS.values()]), (self.axisBoxes.values(), AXIS_NAMES),
                             (self.locationBoxes, [NONE, *(f"Camera{i}" for i in range(1, CAMERAS + 1))]),
                             (self.sourceBoxes, [NONE, "0", "1", *(f"test:{i}" for i in range(1, CAMERAS + 1))]),
                             (self.outputBoxes, [NONE, *map(str, range(1, 7))])):
            for box in boxes:
                box.addItems(items)
                box.wheelEvent = lambda event: event.ignore()     # scrolling the page must not change a value

    def show_(self, settings):
        c = settings.controls
        actions = {button: action for action, button in c.buttons.items() if button}
        for button, box in self.buttonBoxes.items():
            box.setCurrentText(ACTIONS[actions[button]] if button in actions else NONE)
        for motion, binding in c.axes.items():
            self.axisBoxes[motion].setCurrentText(binding["axis"])
            self.invertBoxes[motion].setChecked(binding["invert"])
        for box, camera in zip(self.locationBoxes, settings.locations):
            box.setCurrentIndex(camera)
        for box, source in zip(self.sourceBoxes, settings.sources):
            box.setCurrentText(source or NONE)
        for box, output in zip(self.outputBoxes, settings.outputs):
            box.setCurrentIndex(output)
        for name, box in self.numbers.items():
            box.setValue(getattr(c, name))
        self.address.setText(settings.address)

    def read(self):
        """New Settings from the form. ValueError with a readable reason when something is wrong."""
        s = Settings()
        s.controls.buttons = dict.fromkeys(ACTIONS, "")
        for button, box in self.buttonBoxes.items():
            if box.currentText() != NONE:
                action = self._names[box.currentText()]
                if s.controls.buttons[action]:
                    raise ValueError(f"{box.currentText()} is on two buttons: {s.controls.buttons[action]} and {button}")
                s.controls.buttons[action] = button
        for motion in MOTIONS:
            s.controls.axes[motion] = {"axis": self.axisBoxes[motion].currentText(),
                                       "invert": self.invertBoxes[motion].isChecked()}
        for name, box in self.numbers.items():
            setattr(s.controls, name, round(box.value(), 2))
        s.locations = [box.currentIndex() for box in self.locationBoxes]
        s.sources = ["" if box.currentText().strip() in ("", NONE) else box.currentText().strip() for box in self.sourceBoxes]
        s.outputs = [box.currentIndex() for box in self.outputBoxes]
        s.address = self.address.text().strip()
        s.validate()
        return s

    def showPressed(self, buttons):
        """Light up the row of a pressed button, so it is easy to find."""
        for button, row in self.buttonRows.items():
            pressed = button in buttons
            if row.property("pressed") != pressed:
                row.setProperty("pressed", pressed)
                row.style().unpolish(row)
                row.style().polish(row)
