"""Does each stick reach the thrusters? PX4 SITL as a BlueROV2 Heavy, 8 thrusters.

The thrusters are disconnected from the physics, like an ROV clamped on a bench,
because the built-in simulator models air, not water. So this checks stick to
thruster only, not how the ROV moves. Simulator only.

Run: PX4_DIR=/path/to/PX4-Autopilot python tests/px4_rov_check.py   (after make px4_sitl_default)
"""
import math
import os
import re
import subprocess
import sys
import tempfile
import time

from VortexInterfaces.VehicleInterface import Telemetry
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle

BUILD = os.path.join(os.environ["PX4_DIR"], "build/px4_sitl_default")
SETUP = {"PX4_SYS_AUTOSTART": "1022", "PX4_SIMULATOR": "sihsim", "PX4_SIM_MODEL": "quadx",
         "PX4_PARAM_SIH_VEHICLE_TYPE": "0", "PX4_PARAM_EKF2_GPS_DELAY": "0", "PX4_PARAM_SENS_EN_GPSSIM": "1",
         "PX4_PARAM_SENS_EN_BAROSIM": "1", "PX4_PARAM_SENS_EN_MAGSIM": "1"}
STICKS = {"surge": (0.5, 0, 0, 0), "sway": (0, 0.5, 0, 0), "heave": (0, 0, 0.5, 0), "yaw": (0, 0, 0, 0.5)}


def px4(command, *args):
    return subprocess.run([f"{BUILD}/bin/px4-{command}", *args], capture_output=True, text=True, timeout=10).stdout


def thrusters():
    values = re.search(r"control: \[(.*?)\]", px4("listener", "actuator_motors", "-n", "1")).group(1).split(",")[:8]
    return [0.0 if math.isnan(float(v)) else float(v) for v in values]


def main():
    results, now = [], [Telemetry()]

    def step(name, ok, detail=""):
        results.append(bool(ok))
        print("PASS" if ok else "FAIL", name, detail, flush=True)

    with tempfile.TemporaryDirectory() as folder:
        process = subprocess.Popen([f"{BUILD}/bin/px4", "-d", f"{BUILD}/etc"], cwd=folder, env={**os.environ, **SETUP},
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        vehicle = PymavlinkVehicle()
        vehicle.setTelemetryCallback(lambda t: now.__setitem__(0, t))
        vehicle.setMessageCallback(lambda text: print("     vehicle:", text))
        try:
            time.sleep(12)
            px4("pwm_out_sim", "stop")
            vehicle.start()
            time.sleep(4)
            step("Connected", now[0].connected)
            vehicle.setMode("MANUAL")
            time.sleep(1)
            vehicle.setArmed(True)
            time.sleep(3)
            step("Armed in Manual", now[0].armed)
            neutral = thrusters()
            step("Centred sticks: thrusters stopped", max(map(abs, neutral)) < 0.01, neutral)
            for name, stick in STICKS.items():
                vehicle.setManualControl(*stick)
                time.sleep(0.7)
                forward = thrusters()
                vehicle.setManualControl(*(-v for v in stick))
                time.sleep(0.7)
                backward = thrusters()
                change = max(abs(a - b) for a, b in zip(forward, backward))
                step(f"{name.capitalize()} stick reaches the thrusters", change > 0.1, [round(v, 2) for v in forward])
        finally:
            vehicle.stop()
            process.terminate()
            process.wait(timeout=10)
    print("ALL PASS" if all(results) else "NOT ALL PASS")
    sys.exit(not all(results))


if __name__ == "__main__":
    main()
