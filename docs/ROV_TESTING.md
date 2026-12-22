# ROV testing

Goal: drive the real ROV from the GUI, one safe step at a time. Use the ROV window: `vortexrov`.

## Main finding: use PX4 1.18 or newer

| PX4 | Surge | Sway | Heave | Yaw | How we know |
|---|---|---|---|---|---|
| 1.16.0 | no | no | no | no | tested: `tests/px4_rov_check.py`, BlueROV2 Heavy setup in SITL |
| 1.17.0 | on the throttle stick | no | no | yes | read in the source, not run |
| 1.18.0 | yes | yes | yes | yes | read in the source, **not run yet** |

- **Why 1.16 fails:** it handles the submarine type as a multicopter in Manual mode, so the underwater controller never passes the sticks on. It still arms, which hides the problem.
- **Why 1.18 fits:** its default stick mode (`UUV_STICK_MODE` = 0) uses x = surge, y = sway, z = heave, r = yaw. That is what this GUI already sends, so no remapping is needed.
- The GUI shows a warning when it connects to an ROV with PX4 older than 1.18.
- If the ROV does not run PX4, this table does not apply and the control squad must confirm the message format.

Source: [1.16 commander](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/commander/Commander.cpp), [1.16 underwater controller](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/uuv_att_control/uuv_att_control.cpp), [1.18 underwater controller](https://github.com/PX4/PX4-Autopilot/blob/v1.18.0/src/modules/uuv_att_control/uuv_att_control.cpp).

## Stage 1: simulator

```bash
PX4_DIR=/path/to/PX4-Autopilot python tests/px4_rov_check.py
```

- [ ] All PASS on PX4 1.18

This checks stick to thruster only. The built-in simulator has no water, so it says nothing about how the ROV moves.

## Stage 2: bench, thrusters disconnected

- [ ] Ask the control squad: firmware and version, connection address, thruster layout, what happens when the link is lost
- [ ] GUI connects and shows no firmware warning
- [ ] Tilt the ROV by hand: roll, pitch and heading move the right way
- [ ] Depth and battery look right
- [ ] Arm and Disarm work, and the mode buttons light up

## Stage 3: bench, thrusters connected

**Before power:** propellers off, or the ROV clamped and everyone's hands clear. One person holds the power switch. Most thrusters must not run dry for long, so keep each test to a few seconds.

**Arming can kick the thrusters:** PX4 only arms with low throttle, so the GUI sends full "down" for about 0.3 s, until PX4 answers. Do the first arm with hands clear.

- [ ] Set speed gain to 10% in Settings
- [ ] Surge, sway, heave, yaw: the right thrusters turn, in the right direction
- [ ] Centred sticks: everything stops
- [ ] Unplug the controller: everything stops
- [ ] Close the GUI while armed: the ROV goes to its failsafe
- [ ] Unplug the tether link: the ROV goes to its failsafe
- [ ] Each tool moves the right way (Tools page, one at a time)

## Stage 4: pool

- [ ] Tether held by hand, a second person at the power switch
- [ ] 10% gain first, then 30%, then 50%
- [ ] Forward, right, up and turn right each move the correct way
- [ ] Real cameras on, 10 minutes without a freeze
- [ ] Write down every problem with the time it happened

Stop and disarm if anything moves the wrong way. Fix it with **Invert** in Settings, or with the control squad if the thruster order is wrong.
