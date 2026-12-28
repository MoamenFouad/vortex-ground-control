# Vortex Ground Control

Modular ground control GUI for an ROV: Xbox controller, up to 8 camera views, onboard tools, settings, and a PyMAVLink link to PX4.

![GUI connected to PX4 SITL](docs/px4_sitl.png)

*Real PX4 SITL v1.16.0 and 8 H.264 test streams. The controller is simulated.*

The interface is designed in Qt Designer and exported to Python, following the final VortexUI from the team's videos (Controller 14 and Camera Implementation 1).

## Design first, then export

```
form.ui, resources.qrc  --(python tools/export_ui.py)-->  UI_MainWindow.py, resources_rc.py  -->  VortexStation.py
```

1. Open `src/VortexStation/form.ui` in Qt Designer or Qt Creator. `pip install pyside6` includes Designer: `pyside6-designer src/VortexStation/form.ui`
2. Change the design and save.
3. Run `python tools/export_ui.py`
4. Start `vortexstation`

- **Never edit `UI_MainWindow.py` or `resources_rc.py` by hand.** The next export overwrites them.
- **Use the export tool, not `pyuic5` alone.** Qt Designer 6 saves some names that `pyuic5` exports as Python that does not run. The tool converts them.
- **Do not rename objects** (objectName), `VortexStation.py` finds them by name. For a new button, add its action there.
- Camera pictures are drawn in `widgets.py`, so Designer shows them as empty areas. The dials are styled frames, as in the videos.
- A test fails when `form.ui` was changed but not exported.

| Page | |
|---|---|
| Home | Cameras 1 to 4. Double-click one to make it big |
| Camera | Cameras 5 to 8, with the same side panel |
| Settings | controller, cameras, general |

Side panel: three dials (four thrusters, up and down, servo) with the direction inside, the tools, AltitudeHold and Stabilize, and Gain, PH, Heading, Depth. The dials show what the sticks ask for, not measured thrust. An orange border means on.

![Camera page](docs/camera_page.png)
![Controller settings](docs/controller_settings.png)

## Status

| Ticket item | State | Checked with |
|---|---|---|
| Xbox controller manual control | Done | tried by hand with a real Xbox controller (22 Dec 2026, by Moamen) on the earlier version of the GUI, **to repeat on this one**. The automatic PX4 SITL flights used a simulated controller |
| Up to 8 camera streams | Done, **physical cameras not tested yet** | 8 H.264 network streams (640x360, 25 fps) received at once, the 4 on the open page shown at 25 fps each; one stopped and restarted without touching the others. Also 8 generated 720p sources at 29 fps |
| Settings page | Done | save, reload, broken file, two cameras in one place, two tools on one output |
| PyMAVLink with PX4 SITL | Done | real PX4 SITL v1.16.0 with this GUI (`tests/px4_gui_check.py`). [First report](docs/px4_check_report.md), made with the earlier GUI |
| Real-time telemetry | Done | real PX4 SITL, 304 messages/s |
| Responsive under load | Done | flying PX4 SITL + 8 network streams: longest GUI pause 17 ms on 2 CPU cores |
| Clean, modular code | Done | one package per part, interfaces between them |
| Setup and usage docs | Done | this file |

52 automatic tests pass (`pytest`). The network video test needs ffmpeg.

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

After that, start `vortexstation` and fly with the controller. On a multicopter choose **AltitudeHold** before arming: there a centred stick means "hold height", in Manual it means half throttle. The GUI can be started before or after the simulator.

If PX4 ignores the sticks, check that `COM_RC_IN_MODE` is 1 (PX4 SITL sets this by default).

### Tools

Tools use `MAV_CMD_DO_SET_ACTUATOR`. In QGroundControl, Actuators page, give the output the function *Peripheral via Actuator Set 1* to *6*. The same number goes in Settings, General settings.

The tool names come from the team's VortexUI. **The output numbers 1 to 6 are placeholders** until the real wiring is known. A tool switches on with one press and off with the next. In the videos it is on only while the button is held.

**PH** shows `--` until something sends it. The GUI reads a MAVLink `NAMED_VALUE_FLOAT` called `PH`, for example from the companion computer.

## Default controls

| Control | Action | Control | Action |
|---|---|---|---|
| Right stick up / down | Surge | A | RightGripper |
| Right stick left / right | Sway | B | LeftGripper |
| Left stick up / down | Heave | X | Led |
| Left stick left / right | Yaw | Y | FloatingDebris |
| RT / LT | Servo | LB | FluidSuction |
| Menu | Gain 25, 50, 75, 100 | RB | AltitudeHold |
| Left stick press | CameraSwitch | View | Stabilize |
| D-pad up / down | **Arm / Disarm** | D-pad left | Manual |

These are the team's defaults. Arm, Disarm and Manual are added on the D-pad, which the team leaves free: PX4 needs them. Everything can be changed in Settings, Controller, the sticks and triggers too. Press a button there to find its row. The vehicle ignores the controller while that page is open. **Gain starts at 100. Lower it in General settings before a first test.**

## Camera sources

| Text in Settings | Meaning |
|---|---|
| `0` | webcam number |
| `rtsp://...` or a file path | network stream or video file |
| `PIPELINE ! appsink` | GStreamer into OpenCV. Needs an OpenCV built with GStreamer, the pip version is not |
| `test:1` | generated picture |

**Source** says what a camera is, **Location** says where it is shown: Camera1 to Camera4 are on Home, Camera5 to Camera8 on the Camera page.

## Structure

Same pattern as the team workspace: interface, plain Python class, Qt wrapper, event slots.

```
src/
  VortexInterfaces/   contracts: controller, vehicle, camera
  VortexController/   Xbox reading (SDL), deadzone/expo/gain, bindings
  VortexVehicle/      PyMAVLink link, PX4 modes, MAVLink stand-in
  VortexCameras/      one thread per source, manager
  VortexTools/        tools on PX4 actuator outputs
  VortexSettings/     JSON settings, saved and validated
  VortexStation/
    form.ui, resources.qrc, icons/     the design, edit this in Qt Designer
    UI_MainWindow.py, resources_rc.py  exported, do not edit
    VortexStation.py                   the window, connects everything
    PyqtController.py, PyqtControllerEvents.py, PyqtVehicle.py, SettingsForm.py, widgets.py
tools/export_ui.py
tests/
```

**Data flow:** controller (polled 50 Hz) -> mapper -> `PyqtControllerEvents` -> vehicle thread -> `MANUAL_CONTROL` 30 Hz -> PX4. Telemetry comes back from the vehicle thread as Qt signals, 20 Hz.

## Design decisions

- **Camera threads keep only the newest frame.** A slow screen skips frames, so delay cannot build up.
- **One thread owns the MAVLink socket.** Buttons put commands in a queue.
- **Mode buttons light up only when the vehicle confirms** in its heartbeat, not when clicked.
- **Safety:** controller unplugged means neutral is sent. On the controller settings page the vehicle gets neutral and no actions. Old commands are never replayed after a reconnect.
- **MANUAL_CONTROL.z:** PX4 reads 0 to 1000, so 500 is "no vertical thrust". x, y, r are -1000 to 1000.
- **Arming:** PX4 denies arming in Manual and Stabilized unless throttle is low, and a centred ROV stick is not low. The link holds z at 0 for 0.3 s, sends arm, and goes back to the sticks as soon as PX4 answers.
- **Polling, not joystick events:** those events crash in pygame 2.6 on macOS.

## Not done yet

- **PWM or not:** the team's videos turn the sticks into PWM (1100 to 1900) and only print it, the vehicle side is not in the videos. This GUI sends MAVLink MANUAL_CONTROL to PX4. To confirm with the team.
- PH has only been tested with the MAVLink stand-in, the servo and tools only on simulators.
- Test with physical cameras (see Status).
- Test on an underwater vehicle. The SITL runs used a quadcopter.
- Depth is `LOCAL_POSITION_NED.z`. On the real ROV it should come from the pressure sensor.
- ROV use needs PX4 1.18 or newer. See [ROV testing](docs/ROV_TESTING.md).
- No video recording.

## References

- PX4: [simulation](https://docs.px4.io/main/en/simulation/), [manual control](https://docs.px4.io/main/en/config/manual_control.html), [generic actuators](https://docs.px4.io/v1.16/en/payloads/generic_actuator_control.html), [MANUAL_CONTROL handling in v1.16.0](https://github.com/PX4/PX4-Autopilot/blob/v1.16.0/src/modules/mavlink/mavlink_receiver.cpp)
- MAVLink: [manual control protocol](https://mavlink.io/en/services/manual_control.html)
- Icons: [Feather](https://feathericons.com) (MIT), colours: [Dracula](https://draculatheme.com). The controller picture is our own drawing.
- [Notes on the 16 videos](docs/BRAIN_DUMP_NOTES.md)
- Team playlist: [Software Brain Dump for MATE](https://www.youtube.com/playlist?list=PL0doULSqXxV7snG3qS92mKIuGyIPi4okX)
