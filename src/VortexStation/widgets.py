"""The camera picture. In Qt Designer it is a plain widget promoted to this class."""
import cv2
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter
from PyQt5.QtWidgets import QWidget

BACKGROUND, TEXT = "#282A36", "#F8F8F2"


class CameraView(QWidget):
    """Draws the newest frame. A slow GUI skips frames, it never builds a queue."""
    doubleClicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.source = ""
        self._manager = None
        self._sequence = -1
        self._image = None
        self._status = ""
        self.framesShown = 0

    def setCamera(self, manager, source):
        if source != self.source:
            self._sequence, self._image, self._status = -1, None, ""
        self._manager, self.source = manager, source
        self.update()

    def refresh(self):
        camera = self._manager.get(self.source) if self._manager and self.source else None
        if camera is None:
            return
        sequence, frame = camera.latestFrame()
        status = camera.status()
        if sequence == self._sequence and status == self._status:
            return
        self._sequence, self._status = sequence, status
        self._image = self._scaled(frame) if frame is not None else None
        self.framesShown += frame is not None
        self.update()

    def _scaled(self, frame):
        h, w = frame.shape[:2]
        scale = min(self.width() / w, self.height() / h)
        size = max(1, int(w * scale)), max(1, int(h * scale))
        small = cv2.resize(frame, size, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        if small.ndim == 2:
            small = cv2.cvtColor(small, cv2.COLOR_GRAY2BGR)
        return QImage(small.data, size[0], size[1], size[0] * 3, QImage.Format_BGR888).copy()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(BACKGROUND))
        if self._image is not None:
            p.drawImage((self.width() - self._image.width()) // 2, (self.height() - self._image.height()) // 2, self._image)
        else:
            p.setPen(QColor(TEXT))
            p.drawText(self.rect(), Qt.AlignCenter, (self._status or "Starting") if self.source else "No camera here")

    def mouseDoubleClickEvent(self, _):
        self.doubleClicked.emit()
