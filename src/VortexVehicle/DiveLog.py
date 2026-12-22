"""Numbers a pilot needs that the vehicle does not send: deepest point, tether turns, armed time, depth history."""
from collections import deque

HISTORY_SECONDS = 300
SAMPLE_SECONDS = 0.5


class DiveLog:
    def __init__(self):
        self.history = deque()       # (time, depth or None when there is no link)
        self.armedSeconds = 0.0
        self._armedAt = None
        self._heading = None
        self.reset()

    def reset(self):
        """Start counting deepest point and turns again from here."""
        self.maxDepth = 0.0
        self.turns = 0.0             # positive = clockwise seen from above

    def update(self, t, now):
        if not self.history or now - self.history[-1][0] >= SAMPLE_SECONDS:
            self.history.append((now, t.depth if t.connected else None))
            while now - self.history[0][0] > HISTORY_SECONDS:
                self.history.popleft()
        if not t.connected:
            self._heading = self._armedAt = None
            return
        self.maxDepth = max(self.maxDepth, t.depth)
        if self._heading is not None:
            change = (t.heading - self._heading + 180) % 360 - 180   # 359 to 1 is +2, not -358
            self.turns += change / 360
        self._heading = t.heading
        if not t.armed:
            self._armedAt = None
        else:
            if self._armedAt is None:
                self._armedAt = now
            self.armedSeconds = now - self._armedAt


def alerts(t, controller, address, oldFirmware=False, wasConnected=False):
    """[(is it urgent, text)], most important first."""
    if not t.connected:
        return [(True, "Vehicle link lost, trying to reconnect")] if wasConnected else \
               [(False, f"Waiting for the vehicle on {address}")]
    found = []
    if t.armed and not controller:
        found.append((True, "No controller, thrusters set to neutral"))
    if 0 <= t.battery < 20:
        found.append((t.battery < 10, f"Battery at {t.battery}%, bring the ROV up"))
    if oldFirmware:
        found.append((False, "This PX4 version cannot drive an ROV, update to 1.18"))
    return found
