"""What happens when the controller does something. The window only connects signals to these slots."""
import time

from PyQt5.QtCore import QObject, pyqtSignal

from VortexController.names import GAIN_STEPS

SERVO_PERIOD = 0.1         # seconds between servo commands, the sticks themselves go out at 30 Hz


class PyqtControllerEvents(QObject):
    toolChanged = pyqtSignal()
    gainChanged = pyqtSignal(float)
    cameraSwitched = pyqtSignal()

    def __init__(self, controls, parent=None):
        super().__init__(parent)
        self.controls = controls
        self.connect(None, None, 0)

    def connect(self, vehicle, tools, servoOutput):
        self.vehicle, self.tools, self.servoOutput = vehicle, tools, servoOutput
        self.vehicleConnected = False
        self._servo, self._servoTime = 0.0, 0.0

    def setVehicleConnected(self, connected):
        if connected != self.vehicleConnected:
            self.vehicleConnected, self._servo = connected, 0.0

    def motionSlot(self, motion):
        self.vehicle.setManualControl(*(motion[name] for name in ("surge", "sway", "heave", "yaw")))
        self._moveServo(motion["servo"])

    def _moveServo(self, value):
        now = time.monotonic()
        if (self.servoOutput and self.vehicleConnected and now - self._servoTime >= SERVO_PERIOD
                and value != self._servo and (abs(value - self._servo) > 0.01 or value == 0)):
            self.vehicle.setActuator(self.servoOutput, value, report=False)
            self._servo, self._servoTime = value, now

    def actionSlot(self, action):
        if action in ("arm", "disarm"):
            self.vehicle.setArmed(action == "arm")
        elif action.startswith("mode_"):
            self.vehicle.setMode(action[5:].upper())
        elif action.startswith("tool_"):
            self.toolSlot(int(action[5:]) - 1)
        elif action == "gain":
            self.nextGain()
        elif action == "camera_switch":
            self.cameraSwitched.emit()

    def toolSlot(self, index):
        self.tools.toggle(index)
        self.toolChanged.emit()

    def nextGain(self):
        """25, 50, 75, 100 and back to 25."""
        self.controls.gain = next((step for step in GAIN_STEPS if step > self.controls.gain + 0.001), GAIN_STEPS[0])
        self.gainChanged.emit(self.controls.gain)
