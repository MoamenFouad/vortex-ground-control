"""PX4 link over PyMAVLink. One thread owns the socket, everything else goes through a queue.

The link never needs restarting: with no heartbeat it keeps listening, so the
simulator or the robot can be started before or after the GUI.
"""
import math
import os
import queue
import threading
import time
from dataclasses import replace

os.environ.setdefault("MAVLINK20", "1")
from pymavlink import mavutil

from VortexInterfaces.VehicleInterface import Telemetry, VehicleInterface
from VortexVehicle import Px4Modes

M = mavutil.mavlink
HEARTBEAT_TIMEOUT = 3.0
MANUAL_PERIOD = 1 / 30
TELEMETRY_PERIOD = 1 / 20
ARM_LOW_TIME = 0.3      # seconds of low z before the arm command
ARM_TIMEOUT = 1.5
ROV_FIRMWARE = (1, 18)     # first PX4 release with surge, sway and heave on the sticks
STREAMS = {M.MAVLINK_MSG_ID_ATTITUDE: 20, M.MAVLINK_MSG_ID_LOCAL_POSITION_NED: 10,
           M.MAVLINK_MSG_ID_VFR_HUD: 5, M.MAVLINK_MSG_ID_SYS_STATUS: 2}


def clamp(value):
    return max(-1.0, min(1.0, float(value)))


class PymavlinkVehicle(VehicleInterface):
    def __init__(self, address="udpin:0.0.0.0:14550"):
        self.address = address
        self._telemetry = Telemetry()
        self._onTelemetry = lambda t: None
        self._onMessage = lambda text: None
        self._manual = (0.0, 0.0, 0.0, 0.0)
        self._commands = queue.Queue()
        self._stop = threading.Event()
        self._thread = None
        self._link = None
        self._target = None
        self._lastHeartbeat = 0.0
        self._armStart = None      # time the arming sequence began, None = not arming
        self._armSent = False
        self._isRov = False
        self._reportActuator = True

    # ---- called from the GUI thread ----
    def setTelemetryCallback(self, callback):
        self._onTelemetry = callback

    def setMessageCallback(self, callback):
        self._onMessage = callback

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="mavlink", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)

    def setManualControl(self, surge, sway, heave, yaw):
        self._manual = (clamp(surge), clamp(sway), clamp(heave), clamp(yaw))

    def setArmed(self, armed):
        self._command(M.MAV_CMD_COMPONENT_ARM_DISARM, float(armed))   # arming is delayed, see _updateArming

    def setMode(self, mode):
        main, sub = Px4Modes.MODES[mode]
        self._command(M.MAV_CMD_DO_SET_MODE, M.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, main, sub)

    def setActuator(self, index, value, report=True):
        self._reportActuator = report
        # Six outputs per command; NaN tells PX4 to leave that output alone.
        params = [math.nan] * 6
        params[index - 1] = clamp(value)
        self._command(M.MAV_CMD_DO_SET_ACTUATOR, *params, 0)

    def _command(self, command, *params):
        if not self._telemetry.connected:
            self._onMessage("Not connected, command ignored")
            return
        self._commands.put((command, list(params) + [0] * (7 - len(params))))

    # ---- link thread ----
    def _run(self):
        while not self._stop.is_set():
            try:
                self._link = mavutil.mavlink_connection(self.address, source_system=255,
                                                        source_component=M.MAV_COMP_ID_MISSIONPLANNER)
                self._serve()
            except Exception as error:   # bad address, unplugged serial cable: report and retry
                self._setDisconnected()
                self._onMessage(f"Link error: {error}")
                self._stop.wait(2)
            finally:
                if self._link is not None:
                    self._link.close()
                    self._link = None

    def _serve(self):
        nextManual = nextTelemetry = nextHeartbeat = rateStart = time.monotonic()
        count = 0
        while not self._stop.is_set():
            message = self._link.recv_match(blocking=True, timeout=0.01)
            while message is not None:
                count += 1
                self._handle(message)
                message = self._link.recv_match(blocking=False)
            now = time.monotonic()
            if self._telemetry.connected and now - self._lastHeartbeat > HEARTBEAT_TIMEOUT:
                self._setDisconnected()
                self._onMessage("Vehicle lost, waiting for heartbeat")
            if now - rateStart >= 1:
                self._telemetry = replace(self._telemetry, messages_per_second=count / (now - rateStart))
                count, rateStart = 0, now
            if self._telemetry.connected:
                if now >= nextHeartbeat:
                    self._link.mav.heartbeat_send(M.MAV_TYPE_GCS, M.MAV_AUTOPILOT_INVALID, 0, 0, 0)
                    nextHeartbeat = now + 1
                self._updateArming(now)
                if now >= nextManual:
                    self._sendManual()
                    nextManual = now + MANUAL_PERIOD
                self._sendCommands()
            if now >= nextTelemetry:
                self._onTelemetry(self._telemetry)
                nextTelemetry = now + TELEMETRY_PERIOD

    def _sendManual(self):
        surge, sway, heave, yaw = self._manual if self._armStart is None else (0, 0, -1, 0)
        # x, y, r are -1000..1000. z is 0..1000 with 500 as "no vertical thrust".
        self._link.mav.manual_control_send(self._target[0], int(surge * 1000), int(sway * 1000),
                                           int(500 + heave * 500), int(yaw * 1000), 0)

    def _sendCommands(self):
        while not self._commands.empty():
            command, params = self._commands.get()
            if command == M.MAV_CMD_COMPONENT_ARM_DISARM:
                self._armStart, self._armSent = (time.monotonic() if params[0] else None), False
                if params[0]:
                    continue
            self._link.mav.command_long_send(*self._target, command, 0, *params)

    def _updateArming(self, now):
        """PX4 denies arming in Manual and Stabilized unless throttle is low (z under 100), and a
        centred ROV stick is z = 500. So hold z at 0, send arm, and return to the sticks on the answer."""
        if self._armStart is None:
            return
        if self._telemetry.armed or now - self._armStart > ARM_TIMEOUT:
            self._armStart = None
        elif not self._armSent and now - self._armStart >= ARM_LOW_TIME:
            self._armSent = True
            self._link.mav.command_long_send(*self._target, M.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)

    def _setDisconnected(self):
        self._armStart = None
        self._telemetry = Telemetry()
        self._target = None
        while not self._commands.empty():   # never replay an old command after a reconnect
            self._commands.get()
        self._onTelemetry(self._telemetry)

    def _handle(self, m):
        kind = m.get_type()
        if kind == "HEARTBEAT":
            self._handleHeartbeat(m)
        elif self._target is None or m.get_srcSystem() != self._target[0]:
            return
        elif kind == "ATTITUDE":
            self._telemetry = replace(self._telemetry, roll=math.degrees(m.roll), pitch=math.degrees(m.pitch),
                                      heading=math.degrees(m.yaw) % 360)
        elif kind == "LOCAL_POSITION_NED":
            self._telemetry = replace(self._telemetry, depth=m.z,
                                      speed=math.sqrt(m.vx ** 2 + m.vy ** 2 + m.vz ** 2))
        elif kind == "SYS_STATUS":
            volts = 0.0 if m.voltage_battery == 65535 else m.voltage_battery / 1000
            self._telemetry = replace(self._telemetry, voltage=volts, battery=m.battery_remaining)
        elif kind == "NAMED_VALUE_FLOAT" and m.name.upper() == "PH":
            self._telemetry = replace(self._telemetry, ph=m.value)
        elif kind == "STATUSTEXT":
            self._onMessage(m.text)
        elif kind == "AUTOPILOT_VERSION":
            v = m.flight_sw_version
            self._onMessage(f"Firmware version {v >> 24}.{v >> 16 & 255}.{v >> 8 & 255}")
            if self._isRov and (v >> 24, v >> 16 & 255) < ROV_FIRMWARE:
                self._onMessage("Warning: PX4 before 1.18 cannot drive an ROV with these sticks. See docs/ROV_TESTING.md")
        elif kind == "COMMAND_ACK":
            self._handleAck(m)

    def _handleHeartbeat(self, m):
        if m.type == M.MAV_TYPE_GCS or m.autopilot == M.MAV_AUTOPILOT_INVALID:
            return
        source = (m.get_srcSystem(), m.get_srcComponent())
        if self._target not in (None, source):
            return
        isNew = self._target is None
        self._target = source
        self._lastHeartbeat = time.monotonic()
        self._telemetry = replace(self._telemetry, connected=True, mode=Px4Modes.decode(m.custom_mode),
                                  armed=bool(m.base_mode & M.MAV_MODE_FLAG_SAFETY_ARMED))
        if isNew:
            self._isRov = m.type == M.MAV_TYPE_SUBMARINE and m.autopilot == M.MAV_AUTOPILOT_PX4
            if m.autopilot != M.MAV_AUTOPILOT_PX4:
                self._onMessage("Warning: this autopilot is not PX4, mode names may be wrong")
            self._onMessage(f"Connected to vehicle {source[0]}")
            self._link.mav.command_long_send(*source, M.MAV_CMD_REQUEST_MESSAGE, 0,
                                             M.MAVLINK_MSG_ID_AUTOPILOT_VERSION, 0, 0, 0, 0, 0, 0)
            for message_id, hz in STREAMS.items():
                self._link.mav.command_long_send(*source, M.MAV_CMD_SET_MESSAGE_INTERVAL, 0,
                                                 message_id, 1e6 / hz, 0, 0, 0, 0, 0)

    def _handleAck(self, m):
        if m.command == M.MAV_CMD_COMPONENT_ARM_DISARM:
            self._armStart = None        # answered: back to the sticks at once
        if m.command in (M.MAV_CMD_SET_MESSAGE_INTERVAL, M.MAV_CMD_REQUEST_MESSAGE) and m.result == M.MAV_RESULT_ACCEPTED:
            return
        if m.command == M.MAV_CMD_DO_SET_ACTUATOR and m.result == M.MAV_RESULT_ACCEPTED and not self._reportActuator:
            return
        command = M.enums["MAV_CMD"].get(m.command)
        result = M.enums["MAV_RESULT"].get(m.result)
        short = lambda e, prefix: e.name.replace(prefix, "").replace("_", " ").lower() if e else "unknown"
        self._onMessage(f"{short(command, 'MAV_CMD_')}: {short(result, 'MAV_RESULT_')}")
