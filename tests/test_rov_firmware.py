import pytest
from pymavlink import mavutil

from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle

M = mavutil.mavlink


class Header:
    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def connect(vehicle_type, version):
    """Feed one heartbeat and one version message, return the texts shown to the pilot."""
    link, texts = PymavlinkVehicle(), []
    link.setMessageCallback(texts.append)
    link._link = type("Link", (), {"mav": Header()})()
    for m in (M.MAVLink_heartbeat_message(vehicle_type, M.MAV_AUTOPILOT_PX4, 1, 65536, 3, 3),
              M.MAVLink_autopilot_version_message(0, version[0] << 24 | version[1] << 16, 0, 0, 0,
                                                  [0] * 8, [0] * 8, [0] * 8, 0, 0, 0)):
        m._header = M.MAVLink_header(m.get_msgId(), srcSystem=1, srcComponent=1)
        link._handle(m)
    return " ".join(texts)


@pytest.mark.parametrize("vehicle_type, version, warns", [
    (M.MAV_TYPE_SUBMARINE, (1, 16), True), (M.MAV_TYPE_SUBMARINE, (1, 17), True),
    (M.MAV_TYPE_SUBMARINE, (1, 18), False), (M.MAV_TYPE_QUADROTOR, (1, 16), False)])
def test_old_px4_on_an_rov_warns(vehicle_type, version, warns):
    assert ("before 1.18" in connect(vehicle_type, version)) is warns
