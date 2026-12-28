"""Turns raw controller state into vehicle motion and button actions."""
from VortexController.names import MOTIONS

# SDL gives down as positive and the triggers as 0 to 1. Here up, right and RT are positive, LT is negative.
SIGNS = {"LEFT_X": 1, "LEFT_Y": -1, "RIGHT_X": 1, "RIGHT_Y": -1, "RT": 1, "LT": -1}


def shape(value, deadzone, expo):
    """Deadzone then expo. Output still reaches exactly -1 and 1."""
    size = abs(value)
    if size <= deadzone:
        return 0.0
    size = min(1.0, (size - deadzone) / (1 - deadzone))
    size = (1 - expo) * size + expo * size ** 3
    return size if value > 0 else -size


class ControlMapper:
    def __init__(self, controls):
        self.controls = controls
        self._previous = frozenset()

    def motion(self, state):
        """dict of surge, sway, heave, yaw, servo. All zero without a controller."""
        out = dict.fromkeys(MOTIONS, 0.0)
        if state.connected:
            for axis, motion in self.controls.axes.items():
                if motion:                       # two axes may drive one motion, like RT and LT for the servo
                    out[motion] += SIGNS[axis] * shape(state.axes.get(axis, 0.0), self.controls.deadzone, self.controls.expo)
        return {motion: max(-1.0, min(1.0, value)) * self.controls.gain for motion, value in out.items()}

    def pressedActions(self, state):
        """Actions whose button went down since the last call (one per press)."""
        fresh = state.buttons - self._previous
        self._previous = state.buttons
        return [action for button, action in self.controls.buttons.items() if action and button in fresh]
