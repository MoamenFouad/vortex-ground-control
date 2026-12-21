# PX4 simulator check

Real PX4 SITL v1.16.0 (built from the PX4 source), simulated quadcopter `sihsim_quadx`.

## `vortexsimcheck`

Firmware version 1.16.0

- PASS: Connected
- PASS: Firmware version received (the stand-in has none)
- PASS: Telemetry over 20 messages/s
- PASS: Mode STABILIZED
- PASS: Mode ALTITUDE
- PASS: Armed
- PASS: Stick up: climbs 1 m
- PASS: Stick forward: nose goes down
- PASS: Yaw right: heading grows
- PASS: Lands and disarms

Vehicle messages:

- Connected to vehicle 1
- Firmware version 1.16.0
- do set mode: accepted
- do set mode: accepted
- do set mode: accepted
- do set mode: accepted
- component arm disarm: accepted
- Armed by external command
- Takeoff detected
- do set mode: accepted
- do set mode: accepted
- Landing detected
- Disarmed by landing

## Whole GUI with 8 H.264 network streams (`tests/px4_gui_check.py`)

The Xbox controller was **simulated** and the video was a test pattern, sent as H.264 network streams. PX4 and the GUI are the real programs.

- PASS: PX4 started after the GUI, connects
- PASS: START arms in Stabilized and in Manual with centred sticks, BACK disarms
- PASS: mode buttons confirmed by PX4 (Stabilized, Manual, Altitude)
- PASS: gripper command accepted by PX4 (no real actuator attached)
- PASS: right trigger climbs, left stick pitches forward
- PASS: controller unplugged, vehicle levels out
- PASS: PX4 killed and restarted, GUI reconnects by itself
- Measured in flight: 21.7 to 23.0 fps per view, longest GUI pause 76 ms, 295 MAVLink messages/s, on 2 CPU cores
