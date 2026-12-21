"""Turns raw controller state into vehicle motion and button actions."""
from VortexController.names import MOTIONS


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
        """dict of surge, sway, heave, yaw. All zero without a controller."""
        out = dict.fromkeys(MOTIONS, 0.0)
        if not state.connected:
            return out
        for name in MOTIONS:
            binding = self.controls.axes[name]
            value = shape(state.axes.get(binding["axis"], 0.0), self.controls.deadzone, self.controls.expo)
            out[name] = value * self.controls.gain * (-1 if binding["invert"] else 1)
        return out

    def pressedActions(self, state):
        """Actions whose button went down since the last call (one per press)."""
        fresh = state.buttons - self._previous
        self._previous = state.buttons
        return [action for action, button in self.controls.buttons.items() if button in fresh]
