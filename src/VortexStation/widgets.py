"""Drawn parts. In Qt Designer they are plain widgets promoted to these classes."""
import math

import cv2
from PyQt5.QtCore import QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter, QPen
from PyQt5.QtWidgets import QWidget

BACKGROUND, LINE, TEXT, COMMENT = "#282A36", "#44475A", "#F8F8F2", "#9aa6d6"
ORANGE, CYAN = "#FFB86C", "#8BE9FD"


class CameraView(QWidget):
    """Draws the newest frame. A slow GUI skips frames, it never builds a queue."""
    doubleClicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.source = ""
        self.title = ""
        self._manager = None
        self._sequence = -1
        self._image = None
        self._status = ""
        self.framesShown = 0

    def setCamera(self, manager, source, title):
        if source != self.source:
            self._sequence, self._image, self._status = -1, None, ""
        self._manager, self.source, self.title = manager, source, title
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
        p.fillRect(self.rect(), QColor(LINE))
        if self._image is not None:
            p.drawImage((self.width() - self._image.width()) // 2, (self.height() - self._image.height()) // 2, self._image)
        else:
            p.setPen(QColor(TEXT))
            p.drawText(self.rect(), Qt.AlignCenter, (self._status or "Starting") if self.source else "No camera here")
        if self.title:
            box = p.fontMetrics().boundingRect(self.title).adjusted(-8, -3, 8, 3)
            box.moveBottomLeft(self.rect().bottomLeft())
            p.fillRect(box, QColor(40, 42, 54, 210))
            p.setPen(QColor(TEXT))
            p.drawText(box, Qt.AlignCenter, self.title)

    def mouseDoubleClickEvent(self, _):
        self.doubleClicked.emit()


class ThrustDial(QWidget):
    """Ring that fills with the command being sent. It is what the sticks ask for, not measured thrust."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = None                     # (surge, sway, yaw) or (heave,)

    def show_(self, *values):
        if values != self.values:
            self.values = values
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(BACKGROUND))
        side = min(self.width(), self.height()) - 20
        ring = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        p.setPen(QPen(QColor(LINE), 10))
        p.drawEllipse(ring)
        values = self.values or (0.0,)
        if len(values) == 3:
            surge, sway, yaw = values
            size = min(1.0, math.hypot(surge, sway))
            self._arc(p, ring, ORANGE, math.degrees(math.atan2(surge, sway)), 40 + 80 * size, size)
            inner = ring.adjusted(14, 14, -14, -14)
            if abs(yaw) > 0.01:                # inner ring fills in the turning direction
                p.setPen(QPen(QColor(CYAN), 5, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(inner, 90 * 16, int(-yaw * 180 * 16))
            label = "Move, turn"
        else:
            size = abs(values[0])
            self._arc(p, ring, ORANGE, 90 if values[0] > 0 else -90, 340 * size, size)
            label = "Up" if values[0] > 0.005 else "Down" if values[0] < -0.005 else "Up, down"
        p.setPen(QColor(TEXT))
        font = p.font()
        font.setPixelSize(20)
        font.setBold(True)
        p.setFont(font)
        p.drawText(ring.adjusted(0, -10, 0, -10), Qt.AlignCenter, f"{round(size * 100)}%")
        font.setPixelSize(11)
        font.setBold(False)
        p.setFont(font)
        p.setPen(QColor(COMMENT))
        p.drawText(ring.adjusted(0, 26, 0, 26), Qt.AlignCenter, label)

    @staticmethod
    def _arc(p, ring, color, middle, span, size):
        if size > 0.005:
            p.setPen(QPen(QColor(color), 10, Qt.SolidLine, Qt.FlatCap))
            p.drawArc(ring, int((middle - span / 2) * 16), int(span * 16))
