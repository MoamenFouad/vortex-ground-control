"""Small MAVLink stand-in for tests and GUI demos. It is NOT PX4 SITL.

It speaks the same messages as PX4 (heartbeat, attitude, position, battery,
command acks) and moves when it gets MANUAL_CONTROL while armed.
"""
import argparse
import math
import os
import threading
import time

os.environ.setdefault("MAVLINK20", "1")
from pymavlink import mavutil

from VortexVehicle import Px4Modes

M = mavutil.mavlink


class FakeVehicle:
    def __init__(self, address="udpout:127.0.0.1:14550"):
        self.address = address
        self.armed = False
        self.mode = "MANUAL"
        self.manual = (0, 0, 500, 0)
        self.manualCount = 0
        self.actuators = {}
        self.roll = self.pitch = self.yaw = self.depth = 0.0
        self._stop = threading.Event()

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self.run, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=2)

    def run(self):
        link = mavutil.mavlink_connection(self.address, source_system=1, source_component=1)
        start = time.monotonic()
        tick = 0
        while not self._stop.wait(0.02):
            try:
                while (m := link.recv_match(blocking=False)) is not None:
                    self._handle(link, m)
            except ConnectionError:   # the GUI is not listening yet
                pass
            self._move(0.02)
            ms = int((time.monotonic() - start) * 1000)
            x, y, z, r = self.manual if self.armed else (0, 0, 500, 0)
            link.mav.attitude_send(ms, math.radians(self.roll), math.radians(self.pitch),
                                   math.radians(self.yaw), 0, 0, 0)
            link.mav.local_position_ned_send(ms, 0, 0, self.depth, x / 1000, y / 1000, 0)
            if tick % 25 == 0:
                link.mav.heartbeat_send(M.MAV_TYPE_SUBMARINE, M.MAV_AUTOPILOT_PX4,
                                        M.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED |
                                        (M.MAV_MODE_FLAG_SAFETY_ARMED if self.armed else 0),
                                        Px4Modes.encode(self.mode), M.MAV_STATE_ACTIVE)
                link.mav.sys_status_send(0, 0, 0, 0, 15800, -1, 87, 0, 0, 0, 0, 0, 0)
                link.mav.named_value_float_send(ms, b"PH", 7.2)
            tick += 1
        link.close()

    def _move(self, dt):
        x, y, z, r = self.manual if self.armed else (0, 0, 500, 0)
        self.roll += (y * 0.03 - self.roll) * 4 * dt
        self.pitch += (-x * 0.02 - self.pitch) * 4 * dt
        self.yaw = (self.yaw + r * 0.06 * dt) % 360
        self.depth = max(0.0, self.depth - (z - 500) / 500 * dt)

    def _handle(self, link, m):
        if m.get_type() == "MANUAL_CONTROL":
            self.manual = (m.x, m.y, m.z, m.r)
            self.manualCount += 1
        elif m.get_type() == "COMMAND_LONG":
            result = M.MAV_RESULT_ACCEPTED
            if m.command == M.MAV_CMD_COMPONENT_ARM_DISARM:
                # Same rule as PX4 v1.16 Commander.cpp: these modes need low throttle to arm.
                if m.param1 == 1 and self.mode in ("MANUAL", "STABILIZED", "ACRO") and self.manual[2] >= 100:
                    result = M.MAV_RESULT_TEMPORARILY_REJECTED
                    link.mav.statustext_send(M.MAV_SEVERITY_CRITICAL, b"Arming denied: high throttle")
                else:
                    self.armed = m.param1 == 1
            elif m.command == M.MAV_CMD_DO_SET_MODE:
                self.mode = Px4Modes.decode(int(m.param2) << 16 | int(m.param3) << 24)
                if self.mode == "LAND":
                    self.armed = False
            elif m.command == M.MAV_CMD_DO_SET_ACTUATOR:
                for i in range(1, 7):
                    value = getattr(m, f"param{i}")
                    if not math.isnan(value):
                        self.actuators[i] = value
            link.mav.command_ack_send(m.command, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", default="udpout:127.0.0.1:14550")
    vehicle = FakeVehicle(parser.parse_args().address)
    print(f"Fake vehicle (not PX4) sending to {vehicle.address}. Ctrl+C to stop.")
    try:
        vehicle.run()
    except KeyboardInterrupt:
        pass
