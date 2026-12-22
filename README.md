# Vortex Ground Control

Modular ground control GUI for an ROV: Xbox controller, up to 8 camera views, onboard tools, settings, and a PyMAVLink link to PX4.

![GUI connected to PX4 SITL](docs/px4_sitl.png)

*Real PX4 SITL v1.16.0 and 8 H.264 test streams. The controller is simulated.*

## Status

| Ticket item | State | Checked with |
|---|---|---|
| Xbox controller manual control | Done | tried by hand with a real Xbox controller (22 Dec 2026, by Moamen). The automatic PX4 SITL flights used a simulated controller |
| Up to 8 camera streams | Done, **physical cameras not tested yet** | 8 H.264 network streams (640x360, 25 fps) shown at about 25 fps each; one stopped and restarted without touching the others. Also 8 generated 720p sources at 22 to 28 fps |
| Settings page | Done | save, reload, broken file, press to bind |
| PyMAVLink with PX4 SITL | Done | real PX4 SITL v1.16.0, see [the report](docs/px4_check_report.md) |
| Real-time telemetry | Done | real PX4 SITL, 295 messages/s |
| Responsive under load | Done | flying PX4 SITL + 8 network streams: longest GUI pause 76 ms on 2 CPU cores |
| Clean, modular code | Done | one package per part, interfaces between them |
| Setup and usage docs | Done | this file |

47 automatic tests pass (`pytest`). The network video test needs ffmpeg.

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
make px4_sitl gz_x500        # or, without Gazebo: make px4_sitl sihsim_quadx
```

Close QGroundControl first, it uses the same port (UDP 14550). Then, in another terminal, run the automatic check:

```bash
vortexsimcheck --simulator
```

It connects, reads the firmware version, changes mode, arms, climbs, pitches, turns, lands, and writes `px4_check_report.md` with PASS or FAIL for each step. Only use it on a simulator. It uses the same link code as the GUI.

After that, start `vortexstation` and fly with the controller. On a multicopter choose **Altitude** mode before arming: there a centred stick means "hold height", in Manual it means half throttle. The GUI can be started before or after the simulator.

If PX4 ignores the sticks, check that `COM_RC_IN_MODE` is 1 (PX4 SITL sets this by default).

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
    ui/               Qt Designer files
tests/
```

**Data flow:** controller (polled 50 Hz) -> mapper -> `StationEvents` -> vehicle thread -> `MANUAL_CONTROL` 30 Hz -> PX4. Telemetry comes back from the vehicle thread as Qt signals, 20 Hz.

## ROV window

```bash
vortexrov
```

![ROV window](docs/rov_window.png)

*Layout demo: the numbers are made up and the video is drawn. [Here it is flying real PX4 SITL](docs/rov_px4_sitl.png) with 8 test streams and a simulated controller.*

A second window for driving the ROV. It uses the same link, controller and settings as `vortexstation`, which is unchanged.

- **Large main camera** with heading, depth, horizon and warnings on the video. Click a small camera to bring it up.
- **Depth of the last 5 minutes**, deepest point, armed time, and **tether turns** counted from the heading, so the tether can be untwisted.
- **ROV from above** shows what the sticks ask for, not the measured movement.
- **Arm needs a 0.8 s hold**, Disarm is one click. START on the controller still arms at once.
- **Warnings:** link lost, no controller while armed, battery under 20%, PX4 older than 1.18.

| Key | Action | Key | Action |
|---|---|---|---|
| 1 to 8 | choose the camera | F | video only |
| S | save a picture to `Pictures/Vortex ROV` | H | overlay on or off |

## Editing the layout in Qt Designer

The layouts are Qt Designer files in `src/VortexStation/ui/`. The Python page with the same name loads them, so there is no code to generate: save in Designer and start the GUI again.

| File | Shows |
|---|---|
| `MainWindow.ui` | window, status labels, tabs (the pages are added in code) |
| `PilotPage.ui` | side panel and camera area |
| `ToolsPage.ui`, `ToolCard.ui` | tools page, and one card that is repeated per tool |
| `SettingsPage.ui` | settings |
| `RovWindow.ui`, `RovPilotPage.ui` | the ROV window and its pilot page |

- **Do not rename objects** (objectName): the code finds them by name.
- **Empty areas in Designer are normal:** camera views, horizon and stick bars are drawn in code (`widgets.py`, `rovWidgets.py`), and the lists in Settings are filled in code.
- **Colours** are in `style.py` and `rovStyle.py`, so Designer shows the plain look.

## Design decisions

- **Camera threads keep only the newest frame.** A slow screen skips frames, so delay cannot build up.
- **One thread owns the MAVLink socket.** Buttons put commands in a queue.
- **Mode buttons light up only when the vehicle confirms** in its heartbeat, not when clicked.
- **Safety:** controller unplugged means neutral is sent. While binding a button, no action is sent. Old commands are never replayed after a reconnect.
- **MANUAL_CONTROL.z:** PX4 reads 0 to 1000, so 500 is "no vertical thrust". x, y, r are -1000 to 1000.
- **Arming:** PX4 denies arming in Manual and Stabilized unless throttle is low, and a centred ROV stick is not low. The link holds z at 0 for 0.3 s, sends arm, and goes back to the sticks as soon as PX4 answers.
- **Polling, not joystick events:** those events crash in pygame 2.6 on macOS.

## Not done yet

- Test with physical cameras (see Status).
- Test on an underwater vehicle. The SITL runs used a quadcopter.
- Depth is `LOCAL_POSITION_NED.z`. On the real ROV it should come from the pressure sensor.
- ROV use needs PX4 1.18 or newer. See [ROV testing](docs/ROV_TESTING.md).
- No video recording.

## References

- PX4: [simulation](https://docs.px4.io/main/en/simulation/), [manual control](https://docs.px4.io/main/en/config/manual_control.html), [generic actuators](https://docs.px4.io/v1.16/en/payloads/generic_actuator_control.html), [MANUAL_CONTROL handling in v1.16.0](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/mavlink/mavlink_receiver.cpp)
- MAVLink: [manual control protocol](https://mavlink.io/en/services/manual_control.html)
- Team playlist: [Software Brain Dump for MATE](https://www.youtube.com/playlist?list=PL0doULSqXxV7snG3qS92mKIuGyIPi4okX)
