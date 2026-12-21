# Vortex Ground Control

Modular ground control GUI for an ROV: Xbox controller, up to 8 camera views, onboard tools, settings, and a PyMAVLink link to PX4.

![Pilot page](docs/pilot.png)

*Screenshot: simulated controller and the included MAVLink stand-in, not PX4 SITL.*

## Status

| Ticket item | State | Checked with |
|---|---|---|
| Xbox controller manual control | Code done, **real controller not tested yet** | simulated controller |
| Up to 8 camera streams | Done with generated 720p streams, **real cameras not tested yet** | 8 views at about 27 fps each |
| Settings page | Done | save, reload, broken file, press to bind |
| PyMAVLink with PX4 SITL | Code done, **not run against PX4 SITL yet** | MAVLink stand-in; mode numbers and MANUAL_CONTROL scaling compared with the PX4 v1.16.0 source |
| Real-time telemetry | Done against the stand-in | same |
| Responsive under load | Done | telemetry + 8 streams, longest GUI pause 74 ms on 2 CPU cores |
| Clean, modular code | Done | one package per part, interfaces between them |
| Setup and usage docs | Done | this file |

31 automatic tests pass (`pytest`).

## Setup

Python 3.10 or newer.

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -e ".[dev]"
```

## Run

```bash
vortexcontrollertest              # check the Xbox controller alone first
vortexstation                     # the GUI
```

Without PX4, for a quick look: run `vortexfakevehicle` in a second terminal. It is a small MAVLink stand-in, **not** PX4.

### With PX4 SITL

```bash
git clone --recursive https://github.com/PX4/PX4-Autopilot.git
cd PX4-Autopilot
make px4_sitl gz_x500
```

Then in the PX4 console:

```
param set COM_RC_IN_MODE 1        # take manual control from MAVLink only
```

PX4 SITL sends to UDP 14550, which is the default address in Settings. Close QGroundControl first, it uses the same port. The GUI can be started before or after the simulator.

PX4 checks to do: connect, telemetry moves, Manual/Stabilized buttons light up, arm, sticks move the vehicle, unplug the controller (bars go to 0), stop and restart SITL (GUI reconnects by itself).

On a multicopter the heave centre means half throttle, so arm with care even in simulation.

### Tools

Tools use `MAV_CMD_DO_SET_ACTUATOR`. In QGroundControl, Actuators page, give the output the function *Peripheral via Actuator Set 1* to *6*. The same number goes in Settings.

## Default controls

| Control | Action | Control | Action |
|---|---|---|---|
| Left stick | Surge / sway | Y | Stabilized mode |
| Right stick X | Yaw | D-pad up / down | Speed gain |
| RT / LT | Up / down | A | Gripper |
| START / BACK | Arm / disarm | B | Gripper rotate |
| X | Manual mode | RB | Lights |

Everything can be changed in Settings: pick from the list, or press **Bind** and then the button or stick. Double-click a camera view to make it big.

## Camera sources

| Text in Settings | Meaning |
|---|---|
| `0` | webcam number |
| `rtsp://...` or a file path | network stream or video file |
| `gst:PIPELINE ! appsink` | GStreamer into OpenCV. Needs an OpenCV built with GStreamer, the pip version is not |
| `test:1` | generated picture |

The same source can be used in several views; it is opened only once.

## Structure

Same pattern as the team workspace: interface, plain Python class, Qt wrapper, event slots.

```
src/
  VortexInterfaces/   contracts: controller, vehicle, camera
  VortexController/   Xbox reading (SDL), deadzone/expo/gain, bindings
  VortexVehicle/      PyMAVLink link, PX4 modes, MAVLink stand-in
  VortexCameras/      one thread per source, manager
  VortexTools/        gripper, lights...
  VortexSettings/     JSON settings, saved and validated
  VortexStation/      PyQt5 only: wrappers, pages, window, StationEvents
tests/
```

**Data flow:** controller (polled 50 Hz) -> mapper -> `StationEvents` -> vehicle thread -> `MANUAL_CONTROL` 30 Hz -> PX4. Telemetry comes back from the vehicle thread as Qt signals, 20 Hz.

## Design decisions

- **Camera threads keep only the newest frame.** A slow screen skips frames, so delay cannot build up.
- **One thread owns the MAVLink socket.** Buttons put commands in a queue.
- **Mode buttons light up only when the vehicle confirms** in its heartbeat, not when clicked.
- **Safety:** controller unplugged means neutral is sent. While binding a button, no action is sent. Old commands are never replayed after a reconnect.
- **MANUAL_CONTROL.z:** PX4 reads 0 to 1000, so 500 is "no vertical thrust". x, y, r are -1000 to 1000.
- **Polling, not joystick events:** those events crash in pygame 2.6 on macOS.

## Not done yet

- Run against PX4 SITL, with a real Xbox controller, and with real cameras (see Status).
- Depth is `LOCAL_POSITION_NED.z`. On the real ROV it should come from the pressure sensor.
- No video recording.

## References

- PX4: [simulation](https://docs.px4.io/main/en/simulation/), [manual control](https://docs.px4.io/main/en/config/manual_control.html), [generic actuators](https://docs.px4.io/v1.16/en/payloads/generic_actuator_control.html), [MANUAL_CONTROL handling in v1.16.0](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/mavlink/mavlink_receiver.cpp)
- MAVLink: [manual control protocol](https://mavlink.io/en/services/manual_control.html)
- Team playlist: [Software Brain Dump for MATE](https://www.youtube.com/playlist?list=PL0doULSqXxV7snG3qS92mKIuGyIPi4okX)
