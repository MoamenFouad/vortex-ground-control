"""Contract for any game controller."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ControllerState:
    """One reading. Axes are -1..1, "TRIGGERS" is right minus left trigger."""
    connected: bool = False
    name: str = ""
    axes: dict = field(default_factory=dict)
    buttons: frozenset = frozenset()


class ControllerInterface(ABC):
    @abstractmethod
    def poll(self) -> ControllerState:
        """Return the current state. Must never raise when nothing is plugged in."""

    @abstractmethod
    def close(self) -> None: ...
