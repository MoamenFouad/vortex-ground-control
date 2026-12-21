"""Automatic check against a running PX4 simulator, through the same link class the GUI uses.

It arms, climbs, pitches, turns and lands. For a SIMULATED multicopter only
(make px4_sitl gz_x500), never for a real vehicle.
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

from VortexInterfaces.VehicleInterface import Telemetry
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle


class SimCheck:
    def __init__(self, address):
        self.now = Telemetry()
        self.messages = []
        self.results = []
        self.vehicle = PymavlinkVehicle(address)
        self.vehicle.setTelemetryCallback(lambda t: setattr(self, "now", t))
        self.vehicle.setMessageCallback(self._message)

    def _message(self, text):
        self.messages.append(text)
        print(f"      vehicle: {text}")

    def step(self, name, condition, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not condition():
            time.sleep(0.02)
        ok = bool(condition())
        self.results.append((name, ok))
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
        return ok

    def firmware(self):
        return next((m for m in self.messages if m.startswith("Firmware version")), None)

    def run(self):
        """True when every step passed. Always lands and disarms at the end."""
        v = self.vehicle
        v.start()
        try:
            if not self.step("Connected", lambda: self.now.connected, 60):
                return False
            self.step("Firmware version received (the stand-in has none)", self.firmware, 5)
            self.step("Telemetry over 20 messages/s", lambda: self.now.messages_per_second > 20, 5)
            for mode in ("STABILIZED", "ALTITUDE"):
                v.setMode(mode)
                self.step(f"Mode {mode}", lambda: self.now.mode == mode, 5)
            time.sleep(1)
            v.setArmed(True)
            if not self.step("Armed", lambda: self.now.armed, 6):
                return False
            start = self.now
            v.setManualControl(0, 0, 0.6, 0)
            self.step("Stick up: climbs 1 m", lambda: self.now.depth < start.depth - 1, 15)
            v.setManualControl(0.4, 0, 0, 0)
            self.step("Stick forward: nose goes down", lambda: self.now.pitch < -3, 5)
            v.setManualControl(0, 0, 0, 0.5)
            heading = self.now.heading
            self.step("Yaw right: heading grows", lambda: 10 < (self.now.heading - heading) % 360 < 180, 6)
            v.setManualControl(0, 0, 0, 0)
            time.sleep(1)
            v.setMode("LAND")
            self.step("Lands and disarms", lambda: not self.now.armed, 60)
            return all(ok for _, ok in self.results)
        finally:
            v.setManualControl(0, 0, 0, 0)
            if self.now.armed:
                v.setMode("LAND")
                time.sleep(1)
            v.stop()

    def report(self):
        lines = ["# PX4 simulator check", "", f"{datetime.now():%Y-%m-%d %H:%M}, {self.firmware() or 'no firmware version'}", ""]
        lines += [f"- {'PASS' if ok else 'FAIL'}: {name}" for name, ok in self.results]
        return "\n".join(lines + ["", "Vehicle messages:", ""] + [f"- {m}" for m in self.messages]) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator", action="store_true", help="confirm this is a simulator: it will arm and fly")
    parser.add_argument("--address", default="udpin:0.0.0.0:14550")
    parser.add_argument("--report", default="px4_check_report.md")
    args = parser.parse_args()
    if not args.simulator:
        parser.error("this arms and flies the vehicle. Add --simulator if it is really a simulator")
    check = SimCheck(args.address)
    ok = check.run()
    Path(args.report).write_text(check.report())
    print(f"\n{'All passed' if ok else 'Not passed'}, report: {args.report}")
    sys.exit(not ok)
