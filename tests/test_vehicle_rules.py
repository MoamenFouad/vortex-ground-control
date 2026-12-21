"""PX4 rules that the stand-in copies from the PX4 v1.16 source."""
import time

from VortexVehicle.FakeVehicle import FakeVehicle
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle
from VortexVehicle.SimCheck import SimCheck


def until(condition, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not condition():
        time.sleep(0.005)
    return condition()


def test_arms_with_centred_sticks_then_returns_to_neutral(port):
    robot = FakeVehicle(f"udpout:127.0.0.1:{port}").start()
    link = PymavlinkVehicle(f"udpin:127.0.0.1:{port}")
    seen = []
    link.setTelemetryCallback(seen.append)
    link.start()
    try:
        assert until(lambda: seen and seen[-1].connected)
        assert until(lambda: robot.manual[2] == 500)
        link.setArmed(True)
        assert until(lambda: robot.armed)
        armed = time.monotonic()
        assert until(lambda: robot.manual == (0, 0, 500, 0))
        assert time.monotonic() - armed < 0.2      # full down is never held after arming
        link.setArmed(False)
        assert until(lambda: not robot.armed)
        link.setArmed(True), link.setArmed(False)  # disarm cancels an arm in progress
        time.sleep(0.7)
        assert not robot.armed
    finally:
        link.stop()
        robot.stop()


def test_sim_check_passes_all_but_firmware_on_the_stand_in(port):
    robot = FakeVehicle(f"udpout:127.0.0.1:{port}")
    robot.depth = 5.0                              # room to climb, the stand-in stops at the surface
    robot.start()
    check = SimCheck(f"udpin:127.0.0.1:{port}")
    try:
        assert check.run() is False                # a stand-in must not look like PX4
        failed = [name for name, ok in check.results if not ok]
        assert failed == ["Firmware version received (the stand-in has none)"]
    finally:
        robot.stop()
