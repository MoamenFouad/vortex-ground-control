"""Contract for the robot link. The GUI only knows this, not MAVLink."""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class Telemetry:
    connected: bool = False
    armed: bool = False
    mode: str = "UNKNOWN"
    roll: float = 0.0          # degrees
    pitch: float = 0.0
    heading: float = 0.0
    depth: float = 0.0         # metres, positive down (LOCAL_POSITION_NED.z)
    speed: float = 0.0         # m/s
    voltage: float = 0.0
    battery: int = -1          # percent, -1 = unknown
    ph: float = -1.0           # from the water sensor, -1 = no sensor
    messages_per_second: float = 0.0


class VehicleInterface(ABC):
    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    @abstractmethod
    def setTelemetryCallback(self, callback) -> None:
        """callback(Telemetry), called from the link thread."""

    @abstractmethod
    def setMessageCallback(self, callback) -> None:
        """callback(str) for vehicle texts and command results."""

    @abstractmethod
    def setManualControl(self, surge, sway, heave, yaw) -> None:
        """Each -1..1. The link keeps resending the last value until told otherwise."""

    @abstractmethod
    def setArmed(self, armed: bool) -> None: ...

    @abstractmethod
    def setMode(self, mode: str) -> None: ...

    @abstractmethod
    def setActuator(self, index: int, value: float, report: bool = True) -> None:
        """Onboard tool output, index 1..6, value -1..1. report=False: no text when it is accepted."""
