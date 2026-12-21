"""Contract for one video source."""
from abc import ABC, abstractmethod


class CameraInterface(ABC):
    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    @abstractmethod
    def latestFrame(self):
        """(sequence number, BGR image or None). Old frames are dropped, never queued."""

    @abstractmethod
    def status(self) -> str: ...
