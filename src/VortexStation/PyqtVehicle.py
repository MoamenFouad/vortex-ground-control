"""Qt wrapper: link thread callbacks become signals, which Qt delivers in the GUI thread."""
from PyQt5.QtCore import QObject, pyqtSignal


class PyqtVehicle(QObject):
    telemetryChanged = pyqtSignal(object)
    messageReceived = pyqtSignal(str)

    def __init__(self, vehicle, parent=None):
        super().__init__(parent)
        self.vehicle = vehicle
        vehicle.setTelemetryCallback(self.telemetryChanged.emit)
        vehicle.setMessageCallback(self.messageReceived.emit)
