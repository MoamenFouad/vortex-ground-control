"""The whole VortexUI window against a MAVLink stand-in (not PX4 SITL)."""
import sys
import time
from pathlib import Path

import pytest
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtTest import QTest

from VortexSettings.Settings import Settings, SettingsStore
from VortexStation.VortexStation import VortexMainWindow
from VortexVehicle.FakeVehicle import FakeVehicle
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
import export_ui


@pytest.fixture
def station(app, pad, port, tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    settings = Settings(address=f"udpin:127.0.0.1:{port}")
    settings.controls.gain = 1.0
    store.save(settings)
    window = VortexMainWindow(store, pad, PymavlinkVehicle)
    window.show()
    yield window
    window.close()


@pytest.fixture
def robot(station, port, waitFor):
    vehicle = FakeVehicle(f"udpout:127.0.0.1:{port}").start()
    assert waitFor(lambda: station.linkLabel.text() == "Vehicle connected")
    yield vehicle
    vehicle.stop()


def press(pad, waitFor, button):
    pad.set([button])
    waitFor(lambda: False, 0.1)
    pad.set()
    waitFor(lambda: False, 0.1)


def withoutComments(path):
    return [line for line in Path(path).read_text(encoding="utf-8").splitlines() if not line.startswith("#")]


def test_exported_python_matches_the_design(tmp_path):
    """Fails when form.ui was changed in Designer but not exported: run python tools/export_ui.py"""
    export_ui.export(tmp_path)
    assert withoutComments(tmp_path / "UI_MainWindow.py") == withoutComments(export_ui.STATION / "UI_MainWindow.py")


def test_designer_6_names_are_understood():
    xml = "<set>Qt::AlignmentFlag::AlignRight|Qt::AlignmentFlag::AlignVCenter</set><string>a::b::c</string>"
    assert export_ui.qt5Names(xml) == "<set>Qt::AlignRight|Qt::AlignVCenter</set><string>a::b::c</string>"


def test_fly_with_controller(station, robot, pad, waitFor):
    press(pad, waitFor, "START")
    assert waitFor(lambda: robot.armed and station.armLabel.text() == "ARMED")
    pad.set(LEFT_Y=-1.0, LEFT_X=1.0, RIGHT_X=-1.0, TRIGGERS=-1.0)
    assert waitFor(lambda: robot.manual == (1000, 1000, 0, -1000))
    assert station.fourThrustersDial.values == (1.0, 1.0, -1.0) and station.upDownThrustersDial.values == (-1.0,)
    assert waitFor(lambda: float(station.depthValue.text().split()[0]) > 0.3)
    before, start = robot.manualCount, time.monotonic()
    waitFor(lambda: False, 1)
    assert (robot.manualCount - before) / (time.monotonic() - start) > 20
    pad.state = type(pad.state)()                 # controller unplugged
    assert waitFor(lambda: robot.manual == (0, 0, 500, 0))
    assert station.controllerLabel.text() == "No controller"


def test_screen_buttons(station, robot, waitFor):
    station.armButton.click()
    assert waitFor(lambda: robot.armed and not station.armButton.isEnabled())
    station.disarmButton.click()
    assert waitFor(lambda: not robot.armed)
    for mode in ("STABILIZED", "MISSION", "ALTITUDE", "MANUAL"):
        station.modeButtons[mode].click()
        assert waitFor(lambda: robot.mode == mode and station.modeButtons[mode].isChecked())


def test_tools(station, robot, pad, waitFor):
    press(pad, waitFor, "X")                      # Led
    assert waitFor(lambda: robot.actuators == {1: 1.0}) and station.ledButton.isChecked()
    station.liftBagButton.click()
    assert waitFor(lambda: robot.actuators == {1: 1.0, 4: 1.0}) and station.liftBagButton.isChecked()
    station.ledButton.click()
    assert waitFor(lambda: robot.actuators == {1: -1.0, 4: 1.0}) and not station.ledButton.isChecked()
    press(pad, waitFor, "LB")                     # FluidSuction has no output yet
    assert not station.fluidSuctionButton.isEnabled() and not station.fluidSuctionButton.isChecked()
    assert robot.actuators == {1: -1.0, 4: 1.0}


def test_vehicle_can_come_and_go(station, port, waitFor):
    for _ in range(2):                            # started after the GUI, then restarted
        vehicle = FakeVehicle(f"udpout:127.0.0.1:{port}").start()
        assert waitFor(lambda: station.linkLabel.text() == "Vehicle connected")
        assert waitFor(lambda: station.depthValue.text() != "--")
        vehicle.stop()
        assert waitFor(lambda: station.linkLabel.text() == "Waiting for vehicle" and station.depthValue.text() == "--")


def test_pages_and_menu(station, waitFor):
    for button, page in ((station.cameraButton, station.cameraPage), (station.settingsButton, station.settingsPage),
                         (station.homeButton, station.homePage)):
        button.click()
        assert station.bodyStackedWidget.currentWidget() is page and button.isChecked()
    width = station.menuFrame.width()
    station.menuButton.click()
    assert waitFor(lambda: station.menuFrame.width() == 46)
    station.menuButton.click()
    assert waitFor(lambda: station.menuFrame.width() == width)
    station.maximizeButton.click()
    assert station.isMaximized()
    station.maximizeButton.click()
    assert not station.isMaximized()


def test_double_click_puts_a_camera_on_home(station, waitFor):
    station.cameraButton.click()
    QTest.mouseDClick(station.views[4], Qt.LeftButton)
    assert station.bodyStackedWidget.currentWidget() is station.homePage and station.homeButton.isChecked()
    assert station.homeCameraView.source == "test:5"
    assert waitFor(lambda: station.homeCameraView.framesShown > 10)


def test_eight_cameras_and_gui_stays_responsive(station, robot, waitFor):
    station.cameraButton.click()
    waitFor(lambda: False, 1)
    gaps, last = [], [time.monotonic()]

    def tick():
        now = time.monotonic()
        gaps.append(now - last[0])
        last[0] = now
    timer = QTimer(interval=5, timeout=tick)
    timer.start()
    frames = [v.framesShown for v in station.views]
    start = time.monotonic()
    waitFor(lambda: False, 5)
    seconds = time.monotonic() - start
    rates = [(v.framesShown - f) / seconds for v, f in zip(station.views, frames)]
    print(f"\nview fps {min(rates):.1f} to {max(rates):.1f}, longest GUI gap {max(gaps) * 1000:.0f} ms")
    assert min(rates) > 15 and max(gaps) < 0.25


def test_camera_settings(station, waitFor):
    good = station.cameras.get("test:1")
    station.settingsButton.click()
    station.cameraSettingsButton.click()
    station.camera2SourceComboBox.setCurrentText("/no/such/video.mp4")
    station.camera3LocationComboBox.setCurrentText("Camera1")      # one camera in two places
    station.camera4LocationComboBox.setCurrentText("None")
    station.saveCameraButton.click()
    assert station.messageLabel.text() == "Settings saved"
    assert station.cameras.get("test:1") is good                   # running streams are not restarted
    assert [v.source for v in station.views[:4]] == ["test:1", "/no/such/video.mp4", "test:1", ""]
    assert station.cameras.get("test:3") is None and station.cameras.get("test:4") is None
    station.cameraButton.click()
    assert waitFor(lambda: "No signal" in station.cameras.get("/no/such/video.mp4").status())
    assert waitFor(lambda: station.views[2].framesShown > 10)
    assert SettingsStore(station.store.path).load().locations[:4] == [1, 2, 1, 0]


def test_controller_settings(station, robot, pad, waitFor):
    station.settingsButton.click()
    station.controllerSettingsButton.click()
    pad.set(["START"], LEFT_Y=-1.0)               # looking up a button must not arm or move
    assert waitFor(lambda: station.START_Row.property("pressed") is True)
    waitFor(lambda: False, 0.7)
    assert not robot.armed and robot.manual == (0, 0, 500, 0)
    pad.set()
    assert waitFor(lambda: station.START_Row.property("pressed") is False)
    station.L3_ComboBox.setCurrentText("Arm")
    station.saveControllerButton.click()
    assert station.messageLabel.text() == "Not saved. Arm is on two buttons: START and L3"
    station.START_ComboBox.setCurrentText("None")
    station.surgeInvertCheckBox.setChecked(False)
    station.saveControllerButton.click()
    station.homeButton.click()
    press(pad, waitFor, "START")
    waitFor(lambda: False, 0.5)
    assert not robot.armed
    press(pad, waitFor, "L3")
    assert waitFor(lambda: robot.armed)
    pad.set(LEFT_Y=-1.0)
    assert waitFor(lambda: robot.manual[0] == -1000)


def test_unsaved_changes_are_dropped(station):
    station.settingsButton.click()
    station.generalSettingsButton.click()
    station.addressLineEdit.setText("wrong")
    station.settingsButton.click()
    station.generalSettingsButton.click()
    assert station.addressLineEdit.text() == station.settings.address


def test_general_settings(station, robot, pad, waitFor):
    station.settingsButton.click()
    station.generalSettingsButton.click()
    station.tool1OutputComboBox.setCurrentText("None")
    station.tool7OutputComboBox.setCurrentText("1")
    station.gainSpinBox.setValue(0.5)
    station.saveGeneralButton.click()
    station.homeButton.click()
    station.fluidSuctionButton.click()
    assert waitFor(lambda: robot.actuators == {1: 1.0}) and not station.ledButton.isEnabled()
    pad.set(LEFT_Y=-1.0)
    assert waitFor(lambda: robot.manual[0] == 500)
    press(pad, waitFor, "DPAD_UP")
    assert station.gainLabel.text() == "Gain 60%"
    station.addressLineEdit.setText("udpin:127.0.0.1:1")
    station.saveGeneralButton.click()
    assert waitFor(lambda: station.linkLabel.text() == "Waiting for vehicle")
