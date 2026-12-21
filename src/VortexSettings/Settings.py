"""User settings as one readable JSON file, saved safely and checked on load."""
import copy
import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from VortexController.names import ACTIONS, AXIS_NAMES, BUTTON_NAMES, MOTIONS

MAX_VIEWS = 8
DEFAULT_PATH = Path.home() / ".vortex_ground_control" / "settings.json"
AXES = {"surge": {"axis": "LEFT_Y", "invert": True}, "sway": {"axis": "LEFT_X", "invert": False},
        "heave": {"axis": "TRIGGERS", "invert": False}, "yaw": {"axis": "RIGHT_X", "invert": False}}
BUTTONS = {"arm": "START", "disarm": "BACK", "mode_manual": "X", "mode_stabilized": "Y",
           "gain_up": "DPAD_UP", "gain_down": "DPAD_DOWN", "tool_1_toggle": "A",
           "tool_2_toggle": "B", "tool_3_toggle": "RB"}
TOOLS = [{"name": "Gripper", "output": 1, "off": -1.0, "on": 1.0},
         {"name": "Gripper rotate", "output": 2, "off": 0.0, "on": 1.0},
         {"name": "Lights", "output": 3, "off": -1.0, "on": 1.0}]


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
    views: list = field(default_factory=lambda: [f"test:{i}" for i in range(1, 9)])
    controls: Controls = field(default_factory=Controls)
    tools: list = field(default_factory=lambda: copy.deepcopy(TOOLS))

    def validate(self):
        """Raise ValueError with a readable reason if something cannot be used."""
        c = self.controls
        if not self.address.strip():
            raise ValueError("Vehicle address is empty")
        if len(self.views) > MAX_VIEWS or not all(isinstance(v, str) for v in self.views):
            raise ValueError(f"At most {MAX_VIEWS} camera views")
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
        for tool in self.tools:
            if not (1 <= tool["output"] <= 6 and tool["on"] != tool["off"]
                    and -1 <= tool["on"] <= 1 and -1 <= tool["off"] <= 1 and tool["name"]):
                raise ValueError("Tool needs a name, output 1 to 6, and different on/off values in -1..1")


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
