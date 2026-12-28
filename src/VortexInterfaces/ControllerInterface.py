"""Contract for any game controller."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ControllerState:
    """One reading. Sticks are -1..1 with down and right positive, "LT" and "RT" are 0..1."""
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
