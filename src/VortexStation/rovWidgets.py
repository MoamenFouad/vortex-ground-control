"""Drawn parts of the ROV window. They only show values, they decide nothing."""
import math

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QPushButton, QSizePolicy, QWidget

from VortexInterfaces.VehicleInterface import Telemetry
from VortexStation.rovStyle import CORAL, DEEP, EDGE, FLOAT, FOAM, HAZE, WATER
from VortexStation.widgets import CameraView
from VortexVehicle.DiveLog import HISTORY_SECONDS

GLASS = QColor(6, 27, 32, 185)         # behind overlay text, readable on bright and dark video
CARDINALS = {0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SW", 270: "W", 315: "NW"}


def sized(painter, pixels, bold=False):
    font = QFont(painter.font())
    font.setPixelSize(pixels)
    font.setBold(bold)
    painter.setFont(font)


class RovVideoView(CameraView):
    """Main camera with the pilot overlay: heading on top, depth on the right, horizon in the middle."""

    def __init__(self, parent=None):
        super().__init__(0, None)
        self.setParent(parent)
        self.telemetry = Telemetry()
        self.alerts = []
        self.overlay = True

    def setCamera(self, manager, number, source):
        if (manager, source) != (self._manager, self.source):
            self._image, self._sequence, self._status = None, -1, ""
        self._manager, self.number, self.source = manager, number, source
        self.update()

    def refresh(self):
        if self._manager is not None:
            super().refresh()

    def showTelemetry(self, telemetry, alerts):
        self.telemetry, self.alerts = telemetry, alerts
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(DEEP))
        area = QRectF(self.rect())
        if self._image is not None:
            size = self._image.size()
            area = QRectF((self.width() - size.width()) // 2, (self.height() - size.height()) // 2,
                          size.width(), size.height())
            p.drawImage(area.topLeft(), self._image)
        else:
            p.setPen(QColor(HAZE))
            sized(p, 15)
            text = f"View {self.number + 1}: {(self._status or 'Starting').lower()}" if self.source else \
                "No camera yet. Add one in Settings."
            p.drawText(self.rect().adjusted(0, 60, 0, 60), Qt.AlignCenter, text)
        if self.overlay:
            if self.telemetry.connected:
                self._paintHorizon(p, area)
                self._paintHeading(p, area)
                self._paintDepth(p, area)
            self._paintBottom(p, area)
        self._paintAlerts(p, area)         # warnings stay even without the overlay

    def _paintHorizon(self, p, area):
        """Fixed yellow marks are the ROV, the white line is the horizon."""
        t, scale = self.telemetry, 4.0
        c = area.center()
        clip = QRectF(c.x() - 150, c.y() - 105, 300, 210)
        p.save()
        p.setClipRect(clip)
        p.translate(c)
        p.rotate(-t.roll)
        p.translate(0, t.pitch * scale)
        for color, extra in ((QColor(DEEP), 3), (QColor(FOAM), 0)):    # dark edge first, then the line
            p.setPen(QPen(color, 1.6 + extra))
            for side in (-1, 1):
                p.drawLine(QPointF(side * 46, 0), QPointF(side * 128, 0))
                for angle in (-20, -10, 10, 20):
                    p.drawLine(QPointF(side * 46, -angle * scale), QPointF(side * 66, -angle * scale))
        p.restore()
        for color, width in ((QColor(DEEP), 6), (QColor(FLOAT), 3)):
            p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))
            for side in (-1, 1):
                p.drawLine(QPointF(c.x() + side * 14, c.y()), QPointF(c.x() + side * 34, c.y()))
            p.drawPoint(c)

    def _paintHeading(self, p, area):
        width, perDegree = min(420.0, area.width() - 220), 4.0
        box = QRectF(area.center().x() - width / 2, area.top() + 10, width, 40)
        p.fillRect(box, GLASS)
        p.save()
        p.setClipRect(box)
        sized(p, 12)
        half = int(width / 2 / perDegree) + 15
        start = int(self.telemetry.heading // 15 * 15) - half // 15 * 15
        for mark in range(start, start + 2 * half + 15, 15):
            x = box.center().x() + (mark - self.telemetry.heading) * perDegree
            if abs(x - box.center().x()) < 38:
                continue                      # the number box is here
            name = CARDINALS.get(mark % 360)
            p.setPen(QColor(FOAM if name else HAZE))
            p.drawLine(QPointF(x, box.bottom() - 7), QPointF(x, box.bottom()))
            p.drawText(QRectF(x - 25, box.top() + 7, 50, 20), Qt.AlignCenter, name or f"{mark % 360}")
        p.restore()
        number = QRectF(box.center().x() - 30, box.top(), 60, box.height())
        p.fillRect(number, QColor(FLOAT))
        p.setPen(QColor(DEEP))
        sized(p, 21, True)
        p.drawText(number, Qt.AlignCenter, f"{round(self.telemetry.heading) % 360:03d}°")

    def _paintDepth(self, p, area):
        height, perMetre = min(300.0, area.height() - 150), 42.0
        box = QRectF(area.right() - 78, area.center().y() - height / 2, 66, height)
        p.fillRect(box, GLASS)
        p.save()
        p.setClipRect(box)
        sized(p, 12)
        depth, reach = self.telemetry.depth, height / 2 / perMetre + 1
        for half in range(math.floor((depth - reach) * 2), math.ceil((depth + reach) * 2) + 1):
            y = box.center().y() + (half / 2 - depth) * perMetre
            whole = half % 2 == 0
            p.setPen(QPen(QColor(FLOAT if half == 0 else FOAM if whole else HAZE), 3 if half == 0 else 1))
            p.drawLine(QPointF(box.left(), y), QPointF(box.left() + (66 if half == 0 else 12 if whole else 6), y))
            if whole and abs(y - box.center().y()) > 26 and half:
                p.drawText(QRectF(box.left() + 16, y - 9, 44, 18), Qt.AlignRight | Qt.AlignVCenter, f"{half // 2}")
        p.restore()
        number = QRectF(box.left() - 14, box.center().y() - 16, box.width() + 14, 32)
        p.fillRect(number, QColor(FLOAT))
        p.setPen(QColor(DEEP))
        sized(p, 18, True)
        p.drawText(number, Qt.AlignCenter, f"{round(depth, 1) + 0.0:.1f} m")

    def _paintBottom(self, p, area):
        t = self.telemetry
        texts = [(f"View {self.number + 1}", Qt.AlignRight)] if self.source else []
        if t.connected:
            texts.append((f"Speed {t.speed:.1f} m/s    Roll {round(t.roll):+d}°    Pitch {round(t.pitch):+d}°", Qt.AlignLeft))
        sized(p, 13)
        for text, side in texts:
            width = p.fontMetrics().horizontalAdvance(text) + 20
            x = area.left() + 10 if side == Qt.AlignLeft else area.right() - width - 10
            box = QRectF(x, area.bottom() - 36, width, 26)
            p.fillRect(box, GLASS)
            p.setPen(QColor(FOAM))
            p.drawText(box, Qt.AlignCenter, text)

    def _paintAlerts(self, p, area):
        y = area.top() + (60 if self.telemetry.connected and self.overlay else 14)
        sized(p, 15, True)
        for urgent, text in self.alerts:
            width = p.fontMetrics().horizontalAdvance(text) + 32
            box = QRectF(area.center().x() - width / 2, y, width, 30)
            p.fillRect(box, QColor(CORAL if urgent else FLOAT))
            p.setPen(QColor(DEEP))
            p.drawText(box, Qt.AlignCenter, text)
            y += 36


class Thumbnail(CameraView):
    """Small live camera. Click to bring it to the main view."""
    clicked = pyqtSignal(int)

    def __init__(self, number, manager):
        super().__init__(number, manager)
        self.selected = False
        self.setMinimumSize(96, 40)
        self.setMaximumHeight(75)            # 16:9 at full width, less when many views share the column
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(DEEP))
        if self._image is not None:
            p.drawImage((self.width() - self._image.width()) // 2, (self.height() - self._image.height()) // 2, self._image)
        else:
            p.setPen(QColor(HAZE))
            sized(p, 11)
            p.drawText(self.rect(), Qt.AlignCenter, "No signal" if self._status.startswith("No") else "Starting")
        box = QRectF(0, 0, 20, 18)
        p.fillRect(box, QColor(FLOAT) if self.selected else GLASS)
        p.setPen(QColor(DEEP if self.selected else FOAM))
        sized(p, 12, True)
        p.drawText(box, Qt.AlignCenter, str(self.number + 1))
        if self.selected:
            p.setPen(QPen(QColor(FLOAT), 2))
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))

    def mousePressEvent(self, _):
        self.clicked.emit(self.number)

    def mouseDoubleClickEvent(self, _):
        pass


class DepthProfile(QWidget):
    """The dive so far, like on a dive computer: surface on top, time to the right."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.history = []

    def showHistory(self, history):
        self.history = list(history)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(DEEP))
        area = QRectF(46, 24, self.width() - 60, self.height() - 34)
        depths = [d for _, d in self.history if d is not None]
        bottom = next(s for s in (2, 5, 10, 20, 50, 100, 1e9) if s >= max(depths, default=0) * 1.05)
        sized(p, 11)
        p.setPen(QColor(HAZE))
        p.drawText(QRectF(area.left(), 4, 300, 16), Qt.AlignLeft | Qt.AlignVCenter, f"Depth, last {HISTORY_SECONDS // 60} minutes")
        for value, y in ((0, area.top()), (bottom, area.bottom())):
            p.setPen(QPen(QColor(EDGE), 1))
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            p.setPen(QColor(HAZE))
            p.drawText(QRectF(0, y - 8, 40, 16), Qt.AlignRight | Qt.AlignVCenter, f"{value:g} m")
        if not depths:
            p.drawText(area, Qt.AlignCenter, "Starts when the vehicle connects")
            return
        end = self.history[-1][0]
        runs = [[]]
        for time, depth in self.history:       # a lost link leaves a gap, not a made-up line
            if depth is None:
                runs.append([])
            else:
                x = area.right() - (end - time) / HISTORY_SECONDS * area.width()
                runs[-1].append(QPointF(x, area.top() + min(1.0, max(0.0, depth / bottom)) * area.height()))
        for run in filter(None, runs):
            water = QPolygonF([QPointF(run[0].x(), area.top()), *run, QPointF(run[-1].x(), area.top())])
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 198, 41, 38))
            p.drawPolygon(water)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(FLOAT), 2))
            p.drawPolyline(QPolygonF(run))
        if self.history[-1][1] is not None:
            p.setBrush(QColor(FLOAT))
            p.setPen(Qt.NoPen)
            p.drawEllipse(runs[-1][-1], 4, 4)


class MotionDiagram(QWidget):
    """The ROV from above with what the sticks ask for. It is the command, not the measured movement."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.motion = dict.fromkeys(("surge", "sway", "heave", "yaw"), 0.0)

    def showMotion(self, motion):
        if motion != self.motion:
            self.motion = dict(motion)
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF((self.width() - 60) / 2, self.height() / 2)
        radius = min(c.x(), c.y()) - 5
        p.setPen(QPen(QColor(EDGE), 1.5))
        p.drawEllipse(c, radius, radius)
        yaw = self.motion["yaw"]
        if abs(yaw) > 0.01:                    # part of the ring fills in the turning direction
            p.setPen(QPen(QColor(FLOAT), 5, Qt.SolidLine, Qt.FlatCap))
            ring = QRectF(c.x() - radius, c.y() - radius, 2 * radius, 2 * radius)
            p.drawArc(ring, 90 * 16, int(-yaw * 170 * 16))
        self._paintRov(p, c, radius / 78)
        x, y = self.motion["sway"], -self.motion["surge"]
        length = min(1.0, math.hypot(x, y)) * (radius - 8)
        if length > 2:
            angle = math.atan2(y, x)
            tip = QPointF(c.x() + math.cos(angle) * length, c.y() + math.sin(angle) * length)
            back = [QPointF(tip.x() - math.cos(angle + s) * 13, tip.y() - math.sin(angle + s) * 13) for s in (0.5, -0.5)]
            for color, width in ((QColor(DEEP), 9), (QColor(FOAM), 4)):
                p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawLine(c, tip)
                p.drawPolyline(QPolygonF([back[0], tip, back[1]]))
        self._paintHeave(p)

    def _paintRov(self, p, c, s):
        """Two yellow floats on a frame, four corner thrusters, camera dome at the front."""
        p.save()
        p.translate(c)
        p.scale(s, s)
        p.setPen(QPen(QColor(HAZE), 2))
        p.setBrush(QColor(WATER))
        for x in (-34, 34):
            for y in (-30, 30):
                p.drawEllipse(QPointF(x, y), 11, 11)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(EDGE))
        p.drawRoundedRect(QRectF(-12, -34, 24, 70), 4, 4)
        dome = QPainterPath()
        dome.moveTo(-10, -34)
        dome.arcTo(QRectF(-10, -44, 20, 20), 180, -180)
        p.fillPath(dome, QColor(FOAM))
        p.setBrush(QColor("#c79a1f"))
        for x in (-30, 12):
            p.drawRoundedRect(QRectF(x, -38, 18, 76), 6, 6)
        p.restore()

    def _paintHeave(self, p):
        value, x, top, height = self.motion["heave"], self.width() - 26, 20.0, self.height() - 40.0
        middle = top + height / 2
        p.fillRect(QRectF(x, top, 8, height), QColor(DEEP))
        end = middle - value * height / 2
        p.fillRect(QRectF(x, min(middle, end), 8, abs(end - middle)), QColor(FLOAT))
        p.setPen(QPen(QColor(FOAM), 2))
        p.drawLine(QPointF(x - 4, middle), QPointF(x + 12, middle))
        p.setPen(QColor(HAZE))
        sized(p, 11)
        p.drawText(QRectF(x - 21, 0, 50, 18), Qt.AlignCenter, "Up")
        p.drawText(QRectF(x - 21, self.height() - 18, 50, 18), Qt.AlignCenter, "Down")


class HoldButton(QPushButton):
    """Must be held for a moment, so one wrong click cannot start the thrusters."""
    held = pyqtSignal()
    HOLD_MS, STEP_MS = 800, 20

    def __init__(self, parent=None):
        super().__init__(parent)
        self._time = 0
        self._timer = QTimer(self, interval=self.STEP_MS, timeout=self._step)
        self.pressed.connect(self._begin)
        self.released.connect(self._end)

    def _begin(self):
        self._time = 0
        self._timer.start()

    def _end(self):
        self._timer.stop()
        self._time = 0
        self.update()

    def _step(self):
        self._time += self.STEP_MS
        if self._time >= self.HOLD_MS:
            self._end()
            self.held.emit()
        self.update()

    def changeEvent(self, event):
        if not self.isEnabled():
            self._end()                        # link lost while holding: cancel
        super().changeEvent(event)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        color = QColor(FLOAT if self.isEnabled() else "#163b42")
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        shape = QPainterPath()
        shape.addRoundedRect(area, 3, 3)
        p.setPen(QPen(color, 1.5))
        p.fillPath(shape, QColor(WATER))
        p.drawPath(shape)
        done = QRectF(area.left(), area.top(), area.width() * self._time / self.HOLD_MS, area.height())
        sized(p, 13, True)
        for clip, ink in ((area, QColor(FLOAT if self.isEnabled() else "#5d8083")), (done, QColor(DEEP))):
            p.save()
            p.setClipRect(clip)
            if ink == QColor(DEEP):
                p.fillPath(shape, QColor(FLOAT))
            p.setPen(ink)
            p.drawText(area, Qt.AlignCenter, self.text())
            p.restore()
        if self.hasFocus():
            p.setPen(QPen(QColor(FOAM), 1.5))
            p.drawPath(shape)
