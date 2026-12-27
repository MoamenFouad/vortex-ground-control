"""User settings as one readable JSON file, saved safely and checked on load."""
import copy
import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from VortexController.names import ACTIONS, AXIS_NAMES, BUTTON_NAMES, MOTIONS, TOOL_NAMES

CAMERAS = 8
DEFAULT_PATH = Path.home() / ".vortex_ground_control" / "vortex_ui.json"
AXES = {"surge": {"axis": "LEFT_Y", "invert": True}, "sway": {"axis": "LEFT_X", "invert": False},
        "heave": {"axis": "TRIGGERS", "invert": False}, "yaw": {"axis": "RIGHT_X", "invert": False}}
BUTTONS = {"arm": "START", "disarm": "BACK", "mode_manual": "", "mode_stabilized": "", "mode_altitude": "RB",
           "gain_up": "DPAD_UP", "gain_down": "DPAD_DOWN", "tool_1": "X", "tool_2": "A", "tool_3": "B",
           "tool_4": "Y", "tool_5": "DPAD_LEFT", "tool_6": "DPAD_RIGHT", "tool_7": "LB"}


@dataclass
class Controls:
    axes: dict = field(default_factory=lambda: copy.deepcopy(AXES))
    buttons: dict = field(default_factory=lambda: dict(BUTTONS))   # "" = not used
    deadzone: float = 0.1
    expo: float = 0.3
    gain: float = 0.5


@dataclass
class Settings:
    address: str = "udpin:0.0.0.0:14550"
    sources: list = field(default_factory=lambda: [f"test:{i}" for i in range(1, CAMERAS + 1)])   # "" = none
    locations: list = field(default_factory=lambda: list(range(1, CAMERAS + 1)))   # camera shown there, 0 = none
    controls: Controls = field(default_factory=Controls)
    # PX4 actuator output of each tool, 1 to 6, 0 = not connected. Placeholders until the real wiring is known.
    outputs: list = field(default_factory=lambda: [1, 2, 3, 4, 5, 6, 0])

    def sourceAt(self, location):
        """Source text for a location on the camera page, "" when nothing is shown there."""
        camera = self.locations[location]
        return self.sources[camera - 1] if camera else ""

    def validate(self):
        """Raise ValueError with a readable reason if something cannot be used."""
        c = self.controls
        if not self.address.strip():
            raise ValueError("Vehicle address is empty")
        if len(self.sources) != CAMERAS or not all(isinstance(v, str) for v in self.sources):
            raise ValueError(f"{CAMERAS} camera sources are needed")
        if len(self.locations) != CAMERAS or not all(type(v) is int and 0 <= v <= CAMERAS for v in self.locations):
            raise ValueError("Unknown camera location")
        if set(c.axes) != set(MOTIONS) or any(b["axis"] not in AXIS_NAMES for b in c.axes.values()):
            raise ValueError("Unknown stick axis")
        if set(c.buttons) != set(ACTIONS) or any(b and b not in BUTTON_NAMES for b in c.buttons.values()):
            raise ValueError("Unknown button")
        used = [b for b in c.buttons.values() if b]
        double = {b for b in used if used.count(b) > 1}
        if double:
            raise ValueError(f"Button used twice: {', '.join(sorted(double))}")
        if not (0 <= c.deadzone < 0.9 and 0 <= c.expo <= 1 and 0 < c.gain <= 1):
            raise ValueError("Deadzone, expo or gain out of range")
        if len(self.outputs) != len(TOOL_NAMES) or not all(type(v) is int and 0 <= v <= 6 for v in self.outputs):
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
