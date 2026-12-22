"""The ROV window against the MAVLink stand-in, and the dive numbers on their own."""
import cv2
import pytest
from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtTest import QTest

from VortexInterfaces.VehicleInterface import Telemetry
from VortexSettings.Settings import Settings, SettingsStore
from VortexStation.RovWindow import RovWindow
from VortexVehicle.DiveLog import DiveLog, alerts
from VortexVehicle.FakeVehicle import FakeVehicle
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle


@pytest.fixture
def rov(app, pad, port, tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    store.save(Settings(address=f"udpin:127.0.0.1:{port}", views=["test:1", "test:2", "test:3"]))
    window = RovWindow(store, pad, PymavlinkVehicle)
    window.pilotPage.snapshotFolder = tmp_path / "pictures"
    window.show()
    window.activateWindow()
    yield window
    window.close()


@pytest.fixture
def robot(rov, port, waitFor):
    vehicle = FakeVehicle(f"udpout:127.0.0.1:{port}")
    vehicle.depth = 3.0
    vehicle.start()
    assert waitFor(lambda: rov.linkLabel.text() == "Connected")
    yield vehicle
    vehicle.stop()


def test_arm_needs_a_hold_and_disarm_one_click(rov, robot, waitFor):
    page = rov.pilotPage
    assert waitFor(page.armButton.isEnabled)
    QTest.mouseClick(page.armButton, Qt.LeftButton)
    waitFor(lambda: False, 1)
    assert not robot.armed
    QTest.mousePress(page.armButton, Qt.LeftButton)
    waitFor(lambda: False, 0.4)
    QTest.mouseRelease(page.armButton, Qt.LeftButton)     # released too early
    waitFor(lambda: False, 0.8)
    assert not robot.armed
    QTest.mousePress(page.armButton, Qt.LeftButton)
    assert waitFor(lambda: robot.armed)
    QTest.mouseRelease(page.armButton, Qt.LeftButton)
    assert waitFor(lambda: rov.armLabel.text() == "ARMED" and not page.armButton.isEnabled())
    QTest.mouseClick(page.disarmButton, Qt.LeftButton)
    assert waitFor(lambda: not robot.armed)


def test_drive_modes_and_tools(rov, robot, pad, waitFor):
    page = rov.pilotPage
    pad.set(LEFT_Y=-1.0)
    assert waitFor(lambda: page.motion.motion["surge"] == 0.5 and robot.manual[0] == 500)
    page.modeButtons["ALTITUDE"].click()
    assert waitFor(lambda: robot.mode == "ALTITUDE" and page.modeButtons["ALTITUDE"].isChecked())
    page._toolButtons[0].click()
    assert waitFor(lambda: robot.actuators == {1: 1.0})
    assert page._toolButtons[0].text() == "Gripper on" and page._toolButtons[0].isChecked()
    rov.toolsPage._cards[0].offButton.click()              # the other page changes it, both agree
    assert waitFor(lambda: robot.actuators == {1: -1.0})
    assert page._toolButtons[0].text() == "Gripper off" and not page._toolButtons[0].isChecked()
    rov.gainUpButton.click()
    assert waitFor(lambda: robot.manual[0] == 600) and rov.gainLabel.text() == "Speed 60%"


def test_cameras_keys_and_picture(rov, waitFor):
    page = rov.pilotPage
    assert waitFor(lambda: page.video.framesShown > 5 and all(v.framesShown for v in page.views))
    QTest.mouseClick(page.views[2], Qt.LeftButton, pos=QPoint(20, 20))
    assert page.video.source == "test:3" and page.views[2].selected and not page.views[0].selected
    rov.gainUpButton.setFocus()                            # keys must work wherever the last click was
    QTest.keyClick(rov.gainUpButton, Qt.Key_2)
    assert page.video.source == "test:2"
    QTest.keyClick(rov.gainUpButton, Qt.Key_F)
    assert not page.panel.isVisible() and not page.thumbs.isVisible()
    QTest.keyClick(rov, Qt.Key_F)
    assert page.panel.isVisible() and page.thumbs.isVisible()
    QTest.keyClick(rov, Qt.Key_H)
    assert not page.video.overlay
    assert waitFor(lambda: page.video.framesShown > 20)
    QTest.keyClick(rov, Qt.Key_S)
    pictures = list(page.snapshotFolder.glob("*.jpg"))
    assert len(pictures) == 1 and cv2.imread(str(pictures[0])).shape == (720, 1280, 3)


def test_keys_do_nothing_while_typing_in_settings(rov, waitFor):
    rov.tabs.setCurrentIndex(2)
    edit = rov.settingsPage.viewEdits[0]
    edit.clear()
    edit.setFocus()
    QTest.keyClicks(edit, "3hfs")
    assert edit.text() == "3hfs"
    assert rov.pilotPage.video.source == "test:1" and rov.pilotPage.video.overlay


def test_changed_settings_reach_the_pilot_page(rov, robot, waitFor):
    s = rov.settingsPage
    s.toolRows[0][0].setText("Claw")
    s.viewEdits[2].clear()
    s._save()
    page = rov.pilotPage
    assert page._toolButtons[0].text() == "Claw off" and len(page.views) == 2
    page._toolButtons[0].click()
    assert waitFor(lambda: robot.actuators == {1: 1.0})
    for edit in s.viewEdits:
        edit.clear()
    s._save()
    assert not page.views and page.video.source == ""
    waitFor(lambda: False, 0.2)                            # draws the empty state without errors


def test_link_loss_shows_no_old_numbers(rov, robot, waitFor):
    page = rov.pilotPage
    assert waitFor(lambda: page.depthLabel.text() == "3.0")
    robot.stop()
    assert waitFor(lambda: page.depthLabel.text() == "--")
    assert page.video.alerts == [(True, "Vehicle link lost, trying to reconnect")]
    assert not page.disarmButton.isEnabled()


def test_depth_reads_naturally_at_the_surface(rov):
    page = rov.pilotPage
    for depth, text in ((2.34, "2.3 m deep"), (-0.02, "0.0 m deep"), (-1.2, "1.2 m above surface")):
        page.showTelemetry(Telemetry(True, depth=depth))
        assert f"{page.depthLabel.text()} {page.depthUnit.text()}" == text


def test_dive_log():
    log = DiveLog()
    for i, heading in enumerate([350, 10, 100, 190, 280, 10]):        # one turn right, through north
        log.update(Telemetry(True, i > 1, depth=i * 0.5, heading=heading), 100 + i)
    assert log.turns == pytest.approx(380 / 360) and log.maxDepth == 2.5 and log.armedSeconds == 3
    log.update(Telemetry(), 107)
    log.update(Telemetry(True, heading=200), 108)          # turned while disconnected: not guessed
    assert log.turns == pytest.approx(380 / 360) and log.history[-2][1] is None
    log.reset()
    assert log.turns == 0 and log.maxDepth == 0
    log.update(Telemetry(True), 1000)
    assert len(log.history) == 1                           # old samples are dropped


def test_alerts():
    good = Telemetry(True, True, battery=80)
    assert alerts(good, True, "a") == []
    assert alerts(good, False, "a")[0][0] is True
    assert alerts(Telemetry(True, False, battery=80), False, "a") == []
    assert alerts(Telemetry(True, battery=15), True, "a") == [(False, "Battery at 15%, bring the ROV up")]
    assert alerts(Telemetry(True, battery=-1), True, "a") == []       # unknown is not empty
    assert "udpin" in alerts(Telemetry(), True, "udpin:x")[0][1]
    assert "1.18" in alerts(good, True, "a", oldFirmware=True)[0][1]
