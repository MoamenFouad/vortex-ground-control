import json

import pytest

from VortexController.ControlMapper import ControlMapper, shape
from VortexInterfaces.ControllerInterface import ControllerState
from VortexSettings.Settings import Controls, Settings, SettingsStore
from VortexTools.ToolManager import ToolManager
from VortexVehicle import Px4Modes


def test_shape_limits():
    assert shape(0.05, 0.1, 0.3) == 0
    assert shape(1, 0.1, 0.3) == 1
    assert shape(-1, 0.1, 0.3) == -1
    assert 0 < shape(0.11, 0.1, 0) < 0.02      # no jump at the edge of the deadzone


def test_mapping_uses_direction_and_gain(pad):
    pad.set(RIGHT_Y=-1.0, LEFT_Y=1.0, LT=1.0)
    motion = ControlMapper(Controls(gain=0.5)).motion(pad.state)
    assert motion == {"surge": 0.5, "sway": 0.0, "heave": -0.5, "yaw": 0.0, "servo": -0.5}


def test_two_sticks_on_one_motion(pad):
    controls = Controls()
    controls.axes["RIGHT_Y"] = "heave"
    controls.axes["LEFT_X"] = ""
    pad.set(RIGHT_Y=-1.0, LEFT_Y=-1.0, LEFT_X=1.0)
    motion = ControlMapper(controls).motion(pad.state)
    assert (motion["heave"], motion["surge"], motion["yaw"]) == (1.0, 0.0, 0.0)


def test_no_controller_means_neutral():
    assert set(ControlMapper(Controls()).motion(ControllerState()).values()) == {0.0}


def test_button_fires_once_per_press(pad):
    mapper = ControlMapper(Controls())
    pad.set(["DPAD_UP"])
    assert mapper.pressedActions(pad.state) == ["arm"]
    assert mapper.pressedActions(pad.state) == []


@pytest.mark.parametrize("mode", Px4Modes.MODES)
def test_px4_modes_round_trip(mode):
    assert Px4Modes.decode(Px4Modes.encode(mode)) == mode


def test_px4_mode_numbers():
    assert Px4Modes.encode("MANUAL") == 65536 and Px4Modes.encode("MISSION") == 67371008


def test_settings_survive_restart(tmp_path):
    s = Settings(address="udpin:0.0.0.0:1", locations=[2, 1, 0, 3, 5, 6, 7, 8])
    s.sources[0], s.sources[1] = "0", ""
    s.controls.buttons["L3"] = "arm"
    SettingsStore(tmp_path / "s.json").save(s)
    assert SettingsStore(tmp_path / "s.json").load() == s
    assert [s.sourceAt(place) for place in (1, 2, 3, 4)] == ["", "0", "test:4", ""]


@pytest.mark.parametrize("text", ["{half", "[]", json.dumps({"controls": {"gain": 9}}), json.dumps({"sources": 3}), json.dumps({"locations": [9] * 8})])
def test_broken_settings_fall_back(tmp_path, text):
    store = SettingsStore(tmp_path / "s.json")
    store.path.write_text(text)
    assert store.load() == Settings()
    assert store.warning and store.path.with_suffix(".broken").exists()


def test_two_cameras_in_one_place_are_refused(tmp_path):
    with pytest.raises(ValueError):
        SettingsStore(tmp_path / "s.json").save(Settings(locations=[1, 1, 3, 4, 5, 6, 7, 8]))


def test_tool_toggle():
    class Vehicle:
        sent = []
        def setActuator(self, *a): self.sent.append(a)
    tools = ToolManager([2, 0], Vehicle())
    assert tools.toggle(0) and tools.toggle(0) and not tools.toggle(1)     # output 0 is not connected
    assert Vehicle.sent == [(2, 1.0), (2, -1.0)] and tools.states == [False, False]


def test_two_tools_cannot_share_an_output():
    with pytest.raises(ValueError):
        Settings(outputs=[1, 1, 0, 0, 0, 0]).validate()
