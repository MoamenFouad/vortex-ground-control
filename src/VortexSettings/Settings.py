"""User settings as one readable JSON file, saved safely and checked on load."""
import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from VortexController.names import ACTIONS, AXIS_NAMES, BUTTON_NAMES, MOTIONS, OUTPUT_NAMES

CAMERAS = 8
DEFAULT_PATH = Path.home() / ".vortex_ground_control" / "station.json"
# The team's VortexUI defaults. Arm, disarm and manual are on the D-pad, which the team leaves free.
AXES = {"RIGHT_Y": "surge", "RIGHT_X": "sway", "LEFT_Y": "heave", "LEFT_X": "yaw", "RT": "servo", "LT": "servo"}
BUTTONS = {"A": "tool_2", "B": "tool_3", "X": "tool_1", "Y": "tool_5", "LB": "tool_4", "RB": "mode_altitude",
           "BACK": "mode_stabilized", "START": "gain", "L3": "camera_switch", "R3": "",
           "DPAD_UP": "arm", "DPAD_DOWN": "disarm", "DPAD_LEFT": "mode_manual", "DPAD_RIGHT": ""}


@dataclass
class Controls:
    axes: dict = field(default_factory=lambda: dict(AXES))         # stick or trigger -> motion, "" = not used
    buttons: dict = field(default_factory=lambda: dict(BUTTONS))   # button -> action, "" = not used
    deadzone: float = 0.1
    expo: float = 0.3
    gain: float = 1.0


@dataclass
class Settings:
    address: str = "udpin:0.0.0.0:14550"
    sources: list = field(default_factory=lambda: [f"test:{i}" for i in range(1, CAMERAS + 1)])   # "" = none
    locations: list = field(default_factory=lambda: list(range(1, CAMERAS + 1)))   # place each camera is shown in, 0 = hidden
    controls: Controls = field(default_factory=Controls)
    # PX4 actuator output of each tool and the servo, 1 to 6, 0 = not connected. Placeholders until the real wiring is known.
    outputs: list = field(default_factory=lambda: [1, 2, 3, 4, 5, 6])

    def sourceAt(self, place):
        """Source text of the camera shown in a place (1 to 8), "" when nothing is shown there."""
        return self.sources[self.locations.index(place)] if place in self.locations else ""

    def validate(self):
        """Raise ValueError with a readable reason if something cannot be used."""
        c = self.controls
        if not self.address.strip():
            raise ValueError("Vehicle address is empty")
        if len(self.sources) != CAMERAS or not all(isinstance(v, str) for v in self.sources):
            raise ValueError(f"{CAMERAS} camera sources are needed")
        if len(self.locations) != CAMERAS or not all(type(v) is int and 0 <= v <= CAMERAS for v in self.locations):
            raise ValueError("Unknown camera location")
        double = {v for v in self.locations if v and self.locations.count(v) > 1}
        if double:
            raise ValueError(f"Two cameras are in the place Camera{min(double)}")
        if set(c.axes) != set(AXIS_NAMES) or any(m and m not in MOTIONS for m in c.axes.values()):
            raise ValueError("Unknown stick or trigger")
        if set(c.buttons) != set(BUTTON_NAMES) or any(a and a not in ACTIONS for a in c.buttons.values()):
            raise ValueError("Unknown button")
        if not (0 <= c.deadzone < 0.9 and 0 <= c.expo <= 1 and 0 < c.gain <= 1):
            raise ValueError("Deadzone, expo or gain out of range")
        if len(self.outputs) != len(OUTPUT_NAMES) or not all(type(v) is int and 0 <= v <= 6 for v in self.outputs):
            raise ValueError("Tool outputs must be 0 to 6")
        wired = [v for v in self.outputs if v]
        if len(set(wired)) != len(wired):
            raise ValueError("Two tools use the same output")


class SettingsStore:
    def __init__(self, path=DEFAULT_PATH):
        self.path = Path(path)
        self.warning = ""

    def load(self):
        """Saved settings, or defaults. A broken file is kept as .broken, not deleted."""
        self.warning = ""
        if not self.path.exists():
            return Settings()
        try:
            data = json.loads(self.path.read_text())
            controls = Controls(**_known(Controls, data.pop("controls", {})))
            settings = Settings(**_known(Settings, data), controls=controls)
            settings.validate()
            return settings
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            broken = self.path.with_suffix(".broken")
            os.replace(self.path, broken)
            self.warning = f"Settings file could not be used ({error}). Using defaults, old file: {broken}"
            return Settings()

    def save(self, settings):
        settings.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(asdict(settings), indent=2))
        os.replace(temporary, self.path)   # a crash cannot leave half a file


def _known(cls, data):
    names = {f.name for f in fields(cls)}
    return {k: v for k, v in data.items() if k in names}
