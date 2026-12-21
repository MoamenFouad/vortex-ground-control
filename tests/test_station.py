"""The whole window against a MAVLink stand-in (not PX4 SITL)."""
import time

import pytest
from PyQt5.QtCore import QTimer

from VortexSettings.Settings import Settings, SettingsStore
from VortexStation.MainWindow import MainWindow
from VortexVehicle.FakeVehicle import FakeVehicle
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle


@pytest.fixture
def station(app, pad, port, tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    settings = Settings(address=f"udpin:127.0.0.1:{port}")
    settings.controls.gain = 1.0
    store.save(settings)
    window = MainWindow(store, pad, PymavlinkVehicle)
    window.show()
    yield window
    window.close()


@pytest.fixture
def robot(station, port):
    vehicle = FakeVehicle(f"udpout:127.0.0.1:{port}").start()
    yield vehicle
    vehicle.stop()


def press(pad, waitFor, button):
    pad.set([button])
    waitFor(lambda: False, 0.1)
    pad.set()
    waitFor(lambda: False, 0.1)


def test_fly_with_controller(station, robot, pad, waitFor):
    assert waitFor(lambda: "connected" in station.linkLabel.text())
    press(pad, waitFor, "START")
    assert waitFor(lambda: robot.armed and station.armLabel.text() == "ARMED")
    pad.set(LEFT_Y=-1.0, LEFT_X=1.0, RIGHT_X=-1.0, TRIGGERS=-1.0)
    assert waitFor(lambda: robot.manual == (1000, 1000, 0, -1000))
    assert waitFor(lambda: float(station.pilotPage.values["Depth"].text().split()[0]) > 0.3)
    before, start = robot.manualCount, time.monotonic()
    waitFor(lambda: False, 1)
    assert (robot.manualCount - before) / (time.monotonic() - start) > 20
    pad.state = type(pad.state)()                 # controller unplugged
    assert waitFor(lambda: robot.manual == (0, 0, 500, 0))
    assert station.padLabel.text() == "No controller"


def test_mode_buttons_follow_the_vehicle(station, robot, waitFor):
    assert waitFor(lambda: "connected" in station.linkLabel.text())
    for mode in ("STABILIZED", "MISSION", "MANUAL"):
        station.pilotPage.modeButtons[mode].click()
        assert waitFor(lambda: robot.mode == mode and station.pilotPage.modeButtons[mode].isChecked())


def test_tools_reach_the_vehicle(station, robot, pad, waitFor):
    assert waitFor(lambda: "connected" in station.linkLabel.text())
    press(pad, waitFor, "A")
    assert waitFor(lambda: robot.actuators == {1: 1.0})
    station.toolsPage._cards[2]["slider"].setValue(50)
    assert waitFor(lambda: robot.actuators == {1: 1.0, 3: 0.5})


def test_vehicle_can_come_and_go(station, port, waitFor):
    for _ in range(2):                            # started after the GUI, then restarted
        vehicle = FakeVehicle(f"udpout:127.0.0.1:{port}").start()
        assert waitFor(lambda: "connected" in station.linkLabel.text())
        vehicle.stop()
        assert waitFor(lambda: station.linkLabel.text() == "Waiting for vehicle")


def test_eight_cameras_and_gui_stays_responsive(station, robot, waitFor):
    assert len(station.pilotPage.views) == 8
    waitFor(lambda: False, 1)
    gaps, last = [], [time.monotonic()]

    def tick():
        now = time.monotonic()
        gaps.append(now - last[0])
        last[0] = now
    timer = QTimer(interval=5, timeout=tick)
    timer.start()
    frames = [v.framesShown for v in station.pilotPage.views]
    start = time.monotonic()
    waitFor(lambda: False, 5)
    seconds = time.monotonic() - start
    rates = [(v.framesShown - f) / seconds for v, f in zip(station.pilotPage.views, frames)]
    print(f"\nview fps {min(rates):.1f} to {max(rates):.1f}, longest GUI gap {max(gaps) * 1000:.0f} ms")
    assert min(rates) > 15 and max(gaps) < 0.25


def test_dead_camera_does_not_touch_others(station, waitFor):
    good = station.cameras.get("test:1")
    s = station.settingsPage
    s.viewEdits[1].setText("/no/such/video.mp4")
    s.viewEdits[2].setText("test:1")              # one source in two views
    s._save()
    assert station.cameras.get("test:1") is good  # not restarted
    assert waitFor(lambda: "No signal" in station.cameras.get("/no/such/video.mp4").status())
    shown = station.pilotPage.views[2].framesShown
    assert waitFor(lambda: station.pilotPage.views[2].framesShown > shown + 10)


def test_press_to_bind_saves_and_does_not_fly(station, robot, pad, waitFor):
    assert waitFor(lambda: "connected" in station.linkLabel.text())
    station.settingsPage.stopBinding()
    pad.set()
    waitFor(lambda: False, 0.1)
    station.settingsPage._bindButtons[("button", "tool_1_toggle")].click()
    waitFor(lambda: False, 0.1)
    press(pad, waitFor, "START")                  # START arms, but not while binding
    assert station.settingsPage.buttonBoxes["tool_1_toggle"].currentText() == "START"
    assert not robot.armed
    station.settingsPage._save()
    assert "used twice" in station.settingsPage.message.text()
    station.settingsPage.buttonBoxes["arm"].setCurrentText("L3")
    station.settingsPage._save()
    assert SettingsStore(station.store.path).load().controls.buttons["arm"] == "L3"
    press(pad, waitFor, "L3")
    assert waitFor(lambda: robot.armed)


def test_new_address_reconnects(station, robot, waitFor):
    assert waitFor(lambda: "connected" in station.linkLabel.text())
    station.settingsPage.address.setText("udpin:127.0.0.1:1")
    station.settingsPage._save()
    assert waitFor(lambda: station.linkLabel.text() == "Waiting for vehicle")
