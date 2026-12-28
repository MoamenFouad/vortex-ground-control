"""Fills the settings pages of the form and reads them back. Nothing changes until Save is pressed."""
from VortexController.names import ACTIONS, AXIS_NAMES, BUTTON_NAMES, MOTIONS, OUTPUT_NAMES
from VortexSettings.Settings import CAMERAS, Settings

NONE = "None"


class SettingsForm:
    def __init__(self, ui):
        find = lambda name: getattr(ui, name)
        self.buttonBoxes = {b: find(f"{b}_ComboBox") for b in BUTTON_NAMES}
        self.axisBoxes = {a: find(f"{a}_ComboBox") for a in AXIS_NAMES}
        self.rows = {name: find(f"{name}_Row") for name in BUTTON_NAMES + AXIS_NAMES}
        self.locationBoxes = [find(f"camera{i}LocationComboBox") for i in range(1, CAMERAS + 1)]
        self.sourceEdits = [find(f"camera{i}SourceLineEdit") for i in range(1, CAMERAS + 1)]
        self.outputBoxes = [find(f"tool{i}OutputComboBox") for i in range(1, len(OUTPUT_NAMES) + 1)]
        self.numbers = {"deadzone": ui.deadzoneSpinBox, "expo": ui.expoSpinBox, "gain": ui.gainSpinBox}
        self.address = ui.addressLineEdit
        for boxes, items in ((self.buttonBoxes.values(), [NONE, *ACTIONS.values()]),
                             (self.axisBoxes.values(), [NONE, *MOTIONS.values()]),
                             (self.locationBoxes, [NONE, *(f"Camera{i}" for i in range(1, CAMERAS + 1))]),
                             (self.outputBoxes, [NONE, *map(str, range(1, 7))])):
            for box in boxes:
                box.addItems(items)
        for box in (*self.buttonBoxes.values(), *self.axisBoxes.values(), *self.locationBoxes, *self.outputBoxes,
                    *self.numbers.values()):
            box.wheelEvent = lambda event: event.ignore()         # scrolling the page must not change a value

    def show_(self, settings):
        c = settings.controls
        for boxes, chosen, titles in ((self.buttonBoxes, c.buttons, ACTIONS), (self.axisBoxes, c.axes, MOTIONS)):
            for name, box in boxes.items():
                box.setCurrentText(titles.get(chosen[name], NONE))
        for box, place in zip(self.locationBoxes, settings.locations):
            box.setCurrentIndex(place)
        for edit, source in zip(self.sourceEdits, settings.sources):
            edit.setText(source)
        for box, output in zip(self.outputBoxes, settings.outputs):
            box.setCurrentIndex(output)
        for name, box in self.numbers.items():
            box.setValue(getattr(c, name))
        self.address.setText(settings.address)

    def read(self):
        """New Settings from the form. ValueError with a readable reason when something is wrong."""
        s = Settings()
        s.controls.buttons = {name: self._key(ACTIONS, box) for name, box in self.buttonBoxes.items()}
        s.controls.axes = {name: self._key(MOTIONS, box) for name, box in self.axisBoxes.items()}
        for name, box in self.numbers.items():
            setattr(s.controls, name, round(box.value(), 2))
        s.locations = [box.currentIndex() for box in self.locationBoxes]
        s.sources = [edit.text().strip().strip('"') for edit in self.sourceEdits]     # Windows copies paths with quotes
        s.outputs = [box.currentIndex() for box in self.outputBoxes]
        s.address = self.address.text().strip()
        s.validate()
        return s

    @staticmethod
    def _key(titles, box):
        return next((key for key, title in titles.items() if title == box.currentText()), "")

    def showPressed(self, state):
        """Light up the row of a pressed button or moved stick, so it is easy to find."""
        for name, row in self.rows.items():
            pressed = name in state.buttons or abs(state.axes.get(name, 0.0)) > 0.5
            if row.property("pressed") != pressed:
                row.setProperty("pressed", pressed)
                row.style().unpolish(row)
                row.style().polish(row)
