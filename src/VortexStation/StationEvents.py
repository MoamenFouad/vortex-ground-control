"""What happens when a signal arrives. Keeps the logic out of the window and the widgets."""
from PyQt5.QtCore import QObject


class StationEvents(QObject):
    def __init__(self, vehicle, tools, settings, window):
        super().__init__(window)
        self.vehicle = vehicle
        self.tools = tools
        self.settings = settings
        self.window = window

    def motionSlot(self, motion):
        self.vehicle.setManualControl(**motion)
        self.window.pilotPage.showMotion(motion)

    def actionSlot(self, action):
        if action == "arm":
            self.vehicle.setArmed(True)
        elif action == "disarm":
            self.vehicle.setArmed(False)
        elif action.startswith("mode_"):
            self.vehicle.setMode(action[5:].upper())
        elif action.startswith("gain_"):
            self.changeGain(0.1 if action == "gain_up" else -0.1)
        elif action.startswith("tool_"):
            self.tools.toggle(int(action.split("_")[1]) - 1)
            self.window.toolsPage.refresh()

    def changeGain(self, step):
        controls = self.settings.controls
        controls.gain = round(min(1.0, max(0.1, controls.gain + step)), 2)
        self.window.showGain(controls.gain)
