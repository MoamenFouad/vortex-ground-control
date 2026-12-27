"""What happens when the controller does something. The window only connects signals to these slots."""
from PyQt5.QtCore import QObject, pyqtSignal


class PyqtControllerEvents(QObject):
    toolChanged = pyqtSignal()
    gainChanged = pyqtSignal(float)

    def __init__(self, vehicle, tools, controls, parent=None):
        super().__init__(parent)
        self.vehicle = vehicle
        self.tools = tools
        self.controls = controls

    def motionSlot(self, motion):
        self.vehicle.setManualControl(**motion)

    def actionSlot(self, action):
        if action in ("arm", "disarm"):
            self.vehicle.setArmed(action == "arm")
        elif action.startswith("mode_"):
            self.vehicle.setMode(action[5:].upper())
        elif action.startswith("gain_"):
            self.changeGain(0.1 if action == "gain_up" else -0.1)
        elif action.startswith("tool_"):
            self.toolSlot(int(action[5:]) - 1)

    def toolSlot(self, index):
        self.tools.toggle(index)
        self.toolChanged.emit()

    def changeGain(self, step):
        self.controls.gain = round(min(1.0, max(0.1, self.controls.gain + step)), 2)
        self.gainChanged.emit(self.controls.gain)
