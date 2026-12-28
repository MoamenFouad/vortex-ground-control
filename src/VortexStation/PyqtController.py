"""Qt wrapper: polls the controller 50 times a second and emits what it means."""
from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from VortexController.ControlMapper import ControlMapper
from VortexController.names import MOTIONS


class PyqtController(QObject):
    stateChanged = pyqtSignal(object)      # ControllerState, every poll
    motionChanged = pyqtSignal(dict)       # surge, sway, heave, yaw, servo
    actionPressed = pyqtSignal(str)
    connectionChanged = pyqtSignal(bool, str)

    def __init__(self, controller, controls, parent=None):
        super().__init__(parent)
        self._controller = controller
        self.mapper = ControlMapper(controls)
        self.active = True                 # False while the user is binding buttons
        self._connected = None
        self._timer = QTimer(self, interval=20, timeout=self.poll)

    def start(self):
        self._timer.start()

    def stop(self):
        self._timer.stop()
        self._controller.close()

    def setControls(self, controls):
        self.mapper.controls = controls

    def poll(self):
        state = self._controller.poll()
        if state.connected != self._connected:
            self._connected = state.connected
            self.connectionChanged.emit(state.connected, state.name)
        active = self.active               # read first: the press that ends a binding must not also act
        self.stateChanged.emit(state)
        actions = self.mapper.pressedActions(state)
        if active:
            self.motionChanged.emit(self.mapper.motion(state))
            for action in actions:
                self.actionPressed.emit(action)
        else:
            self.motionChanged.emit(dict.fromkeys(MOTIONS, 0.0))
