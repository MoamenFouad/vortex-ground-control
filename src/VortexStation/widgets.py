"""Small display widgets with no application logic."""
import cv2
from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QWidget

TEXT, MUTED, ACCENT = QColor("#e6edf3"), QColor("#8b9bab"), QColor("#4fc3f7")


class CameraView(QWidget):
    """Draws the newest frame. A slow GUI skips frames, it never builds a queue."""
    doubleClicked = pyqtSignal(int)

    def __init__(self, number, manager):
        super().__init__()
        self.number = number
        self.source = ""
        self._manager = manager
        self._sequence = -1
        self._image = None
        self._status = ""
        self.framesShown = 0
        self.setMinimumSize(160, 90)

    def refresh(self):
        camera = self._manager.get(self.source)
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
        p.fillRect(self.rect(), QColor("#05080c"))
        if self._image is not None:
            p.drawImage((self.width() - self._image.width()) // 2,
                        (self.height() - self._image.height()) // 2, self._image)
        else:
            p.setPen(MUTED)
            p.drawText(self.rect(), Qt.AlignCenter, self._status or "Starting")
        label = f" {self.number + 1}  {self.source} "
        box = p.fontMetrics().boundingRect(label).adjusted(0, -2, 6, 4)
        box.moveBottomLeft(self.rect().bottomLeft())
        p.fillRect(box, QColor(0, 0, 0, 170))
        p.setPen(TEXT)
        p.drawText(box, Qt.AlignCenter, label)

    def mouseDoubleClickEvent(self, _):
        self.doubleClicked.emit(self.number)


class AttitudeView(QWidget):
    """Artificial horizon with heading."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.roll = self.pitch = self.heading = 0.0
        self.setFixedHeight(170)

    def set(self, roll, pitch, heading):
        self.roll, self.pitch, self.heading = roll, pitch, heading
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.save()
        p.setClipRect(self.rect())
        p.translate(w / 2, h / 2)
        p.rotate(-self.roll)
        offset = self.pitch * 2
        p.fillRect(QRectF(-w, offset - 4 * h, 2 * w, 4 * h), QColor("#1f6f9f"))
        p.fillRect(QRectF(-w, offset, 2 * w, 4 * h), QColor("#12344a"))
        p.setPen(QPen(TEXT, 2))
        p.drawLine(QPointF(-w, offset), QPointF(w, offset))
        p.setPen(QPen(TEXT, 1))
        for degrees in (-30, -20, -10, 10, 20, 30):
            y = offset - degrees * 2
            p.drawLine(QPointF(-18, y), QPointF(18, y))
            p.drawText(QPointF(24, y + 4), str(degrees))
        p.restore()
        p.setPen(QPen(QColor("#ffca28"), 3))
        cx, cy = w / 2, h / 2
        p.drawLine(QPointF(cx - 50, cy), QPointF(cx - 18, cy))
        p.drawLine(QPointF(cx + 18, cy), QPointF(cx + 50, cy))
        p.drawPoint(QPointF(cx, cy))
        p.setBrush(QColor("#ffca28"))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(cx, 26), QPointF(cx - 6, 18), QPointF(cx + 6, 18)]))
        p.fillRect(QRectF(cx - 26, 0, 52, 18), QColor("#0d1520"))
        p.setPen(TEXT)
        p.drawText(QRectF(0, 0, w, 18), Qt.AlignCenter, f"{self.heading:03.0f}°")


class MotionView(QWidget):
    """Shows what is really being sent: four centred bars."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.motion = {}
        self.setFixedHeight(92)

    def set(self, motion):
        if motion != self.motion:
            self.motion = motion
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        left, width = 60, self.width() - 110
        for row, (name, value) in enumerate(self.motion.items()):
            y = 4 + row * 22
            p.setPen(MUTED)
            p.drawText(QRectF(0, y, left, 16), Qt.AlignVCenter, name.capitalize())
            p.fillRect(QRectF(left, y + 4, width, 8), QColor("#22303d"))
            middle = left + width / 2
            p.fillRect(QRectF(min(middle, middle + value * width / 2), y + 4, abs(value) * width / 2, 8), ACCENT)
            p.setPen(TEXT)
            p.drawText(QRectF(left + width + 4, y, 46, 16), Qt.AlignVCenter | Qt.AlignRight, f"{value:+.2f}")
