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
    press(pad, waitFor, "DPAD_UP")                # Arm
    assert waitFor(lambda: robot.armed and station.armLabel.text() == "ARMED")
    pad.set(RIGHT_Y=-1.0, RIGHT_X=1.0, LEFT_X=-1.0, LEFT_Y=1.0)
    assert waitFor(lambda: robot.manual == (1000, 1000, 0, -1000))
    assert station._gauges["fourThrusters"] == (100, "arrow-up") and station._gauges["upDownThrusters"] == (100, "download")
    assert waitFor(lambda: float(station.depthValueLabel.text()) > 0.3)
    before, start = robot.manualCount, time.monotonic()
    waitFor(lambda: False, 1)
    assert (robot.manualCount - before) / (time.monotonic() - start) > 20
    pad.state = type(pad.state)()                 # controller unplugged
    assert waitFor(lambda: robot.manual == (0, 0, 500, 0))
    assert station.controllerLabel.text() == "No controller" and station._gauges["fourThrusters"] == (0, "")


def test_servo_on_the_triggers(station, robot, pad, waitFor):
    pad.set(RT=1.0)
    assert waitFor(lambda: robot.actuators.get(6) == 1.0) and station._gauges["servo"] == (100, "chevrons-right")
    pad.set(LT=1.0)
    assert waitFor(lambda: robot.actuators.get(6) == -1.0) and station._gauges["servo"] == (100, "chevrons-left")
    pad.set()
    assert waitFor(lambda: robot.actuators.get(6) == 0.0)
    assert "actuator" not in station.messageLabel.text()             # the servo must not hide other messages


def test_readings(station, robot, waitFor):
    assert waitFor(lambda: station.phValueLabel.text() == "7.2" and station.headingValueLabel.text() == "0")
    assert "15.8 V 87%" in station.stateLabel.text() and station.gainValueLabel.text() == "100"


def test_screen_buttons(station, robot, waitFor):
    station.armButton.click()
    assert waitFor(lambda: robot.armed and not station.armButton.isEnabled())
    station.disarmButton.click()
    assert waitFor(lambda: not robot.armed)
    for mode in ("STABILIZED", "MISSION", "ALTITUDE", "MANUAL"):
        station.modeButtons[mode].click()
        assert waitFor(lambda: robot.mode == mode and station.modeButtons[mode].isChecked())
        assert sum(button.isChecked() for button in station.modeButtons.values()) == 1


def test_controller_buttons(station, robot, pad, waitFor):
    press(pad, waitFor, "RB")
    assert waitFor(lambda: station.altitudeHoldButton.isChecked())
    press(pad, waitFor, "BACK")
    assert waitFor(lambda: station.stabilizeButton.isChecked() and not station.altitudeHoldButton.isChecked())
    for gain in ("25", "50", "75", "100"):
        press(pad, waitFor, "START")
        assert station.gainValueLabel.text() == gain
    for page, button in ((station.secondHomePage, station.cameraButton), (station.mainHomePage, station.homeButton)):
        press(pad, waitFor, "L3")                 # CameraSwitch
        assert station.homePageStackedWidget.currentWidget() is page and button.isChecked()


def test_tools(station, robot, pad, waitFor):
    press(pad, waitFor, "X")                      # Led
    assert waitFor(lambda: robot.actuators == {1: 1.0}) and station.ledButton.isChecked()
    station.fluidSuctionButton.click()
    assert waitFor(lambda: robot.actuators == {1: 1.0, 4: 1.0}) and station.fluidSuctionButton.isChecked()
    station.ledButton.click()
    assert waitFor(lambda: robot.actuators == {1: -1.0, 4: 1.0}) and not station.ledButton.isChecked()


def test_vehicle_can_come_and_go(station, port, waitFor):
    for _ in range(2):                            # started after the GUI, then restarted
        vehicle = FakeVehicle(f"udpout:127.0.0.1:{port}").start()
        assert waitFor(lambda: station.linkLabel.text() == "Vehicle connected")
        assert waitFor(lambda: station.depthValueLabel.text() != "--")
        vehicle.stop()
        assert waitFor(lambda: station.linkLabel.text() == "Waiting for vehicle" and station.depthValueLabel.text() == "--")


def test_pages_and_menu(station, waitFor):
    body, cameras = station.mainBodyStackedWidget, station.homePageStackedWidget
    station.cameraButton.click()
    assert body.currentWidget() is station.homePage and cameras.currentWidget() is station.secondHomePage
    station.settingsButton.click()
    assert body.currentWidget() is station.settingsPage and station.settingsButton.isChecked()
    station.homeButton.click()
    assert body.currentWidget() is station.homePage and cameras.currentWidget() is station.mainHomePage
    menu = station.mainBodyLeftButtonsFrame
    width = menu.width()
    station.navigationButton.click()
    assert waitFor(lambda: menu.width() == 46)
    station.navigationButton.click()
    assert waitFor(lambda: menu.width() == width)
    station.maximizeButton.click()
    assert station.isMaximized()
    station.maximizeButton.click()
    assert not station.isMaximized()


def test_double_click_makes_a_camera_big(station, waitFor):
    view = station.views[3]
    waitFor(lambda: False, 0.2)
    small = view.width()
    QTest.mouseDClick(view, Qt.LeftButton)
    assert waitFor(lambda: view.width() > 1.8 * small) and not station.views[0].isVisible()
    QTest.mouseDClick(view, Qt.LeftButton)
    assert waitFor(lambda: abs(view.width() - small) < 3) and station.views[0].isVisible()


@pytest.mark.parametrize("first", (0, 4))
def test_cameras_and_gui_stay_responsive(station, robot, waitFor, first):
    """All eight sources run, the four on the open page are drawn."""
    (station.cameraButton if first else station.homeButton).click()
    waitFor(lambda: False, 1)
    gaps, last = [], [time.monotonic()]

    def tick():
        now = time.monotonic()
        gaps.append(now - last[0])
        last[0] = now
    timer = QTimer(interval=5, timeout=tick)
    timer.start()
    views = station.views[first:first + 4]
    frames = [v.framesShown for v in views]
    start = time.monotonic()
    waitFor(lambda: False, 5)
    seconds = time.monotonic() - start
    rates = [(v.framesShown - f) / seconds for v, f in zip(views, frames)]
    print(f"\nview fps {min(rates):.1f} to {max(rates):.1f}, longest GUI gap {max(gaps) * 1000:.0f} ms")
    assert min(rates) > 15 and max(gaps) < 0.25


def test_camera_settings(station, waitFor):
    good = station.cameras.get("test:1")
    station.settingsButton.click()
    station.cameraSettingsButton.click()
    station.camera2SourceLineEdit.setText('"/no/such/video.mp4"')
    station.camera3LocationComboBox.setCurrentText("Camera5")      # shown in another place
    station.saveCameraButton.click()
    assert station.messageLabel.text() == "Not saved. Two cameras are in the place Camera5"
    station.camera5LocationComboBox.setCurrentText("None")
    station.saveCameraButton.click()
    assert station.messageLabel.text() == "Settings saved" and station.homeButton.isChecked()
    assert station.cameras.get("test:1") is good                   # running streams are not restarted
    assert [v.source for v in station.views[:5]] == ["test:1", "/no/such/video.mp4", "", "test:4", "test:3"]
    assert station.cameras.get("test:5") is None
    assert waitFor(lambda: "No signal" in station.cameras.get("/no/such/video.mp4").status())
    assert SettingsStore(station.store.path).load().locations == [1, 2, 5, 4, 0, 6, 7, 8]


def test_controller_settings(station, robot, pad, waitFor):
    station.settingsButton.click()
    station.controllerSettingsButton.click()
    pad.set(["DPAD_UP"], RIGHT_Y=-1.0)            # looking up a button must not arm or move
    assert waitFor(lambda: station.DPAD_UP_Row.property("pressed") is True and station.RIGHT_Y_Row.property("pressed") is True)
    waitFor(lambda: False, 0.7)
    assert not robot.armed and robot.manual == (0, 0, 500, 0)
    pad.set()
    assert waitFor(lambda: station.DPAD_UP_Row.property("pressed") is False)
    station.R3_ComboBox.setCurrentText("Arm")
    station.DPAD_UP_ComboBox.setCurrentText("None")
    station.LEFT_Y_ComboBox.setCurrentText("Surge")
    station.RIGHT_Y_ComboBox.setCurrentText("Heave")
    station.saveControllerButton.click()
    press(pad, waitFor, "DPAD_UP")
    waitFor(lambda: False, 0.5)
    assert not robot.armed
    press(pad, waitFor, "R3")
    assert waitFor(lambda: robot.armed)
    pad.set(LEFT_Y=-1.0)
    assert waitFor(lambda: robot.manual == (1000, 0, 500, 0))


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
    station.tool5OutputComboBox.setCurrentText("1")
    station.gainSpinBox.setValue(0.5)
    station.saveGeneralButton.click()
    station.floatingDebrisButton.click()
    assert waitFor(lambda: robot.actuators == {1: 1.0}) and not station.ledButton.isEnabled()
    press(pad, waitFor, "X")                      # Led has no output now
    assert not station.ledButton.isChecked() and robot.actuators == {1: 1.0}
    pad.set(RIGHT_Y=-1.0)
    assert waitFor(lambda: robot.manual[0] == 500) and station.gainValueLabel.text() == "50"
    station.generalSettingsButton.click()
    station.addressLineEdit.setText("udpin:127.0.0.1:1")
    station.saveGeneralButton.click()
    assert waitFor(lambda: station.linkLabel.text() == "Waiting for vehicle")
