# Notes: Software Brain Dump for MATE

- Playlist: [Software Brain Dump for MATE](https://www.youtube.com/playlist?list=PL0doULSqXxV7snG3qS92mKIuGyIPi4okX), Muhammad Salem, 16 videos, about 8.5 hours
- Each part lists the key ideas, a small example, and where the idea is used in this GUI.
- Written from the videos' automatic Arabic captions and screenshots, so small details can be off.

---

## Part 1: Design before code (Controller 1)

The program is split into packages, and each one has one job:

| Package in the videos | Job | Here |
|---|---|---|
| `VortexInterfaces` | names every class must follow | `VortexInterfaces` |
| `VortexController` | reads the Xbox controller | `VortexController` |
| `VortexPilot` | moves the ROV | `VortexVehicle`, `VortexTools` |
| `VortexCameras` | reads the cameras | `VortexCameras` |
| `VortexStation` | the PyQt5 window | `VortexStation` |

**Interface:** an abstract class that fixes the method names, so one part can change without breaking the others.

```python
class VehicleInterface(ABC):
    @abstractmethod
    def setManualControl(self, surge, sway, heave, yaw): ...
```

## Part 2: The controller (Controller 2 to 4)

- pygame gives buttons, sticks (-1 to 1) and triggers.
- A `QTimer` reads it every 20 ms and sends Qt signals. The window connects slots to them.
- **Deadzone 0.1:** a stick never rests at exactly 0, so small values are ignored.
- **Proxy:** `VortexPilotProxy` has the same methods as `VortexPilot`. It changes the screen first, then calls the real one.

Motions of an ROV:

| Name | Direction | Default |
|---|---|---|
| Surge | forward, back | right stick up / down |
| Sway | right, left | right stick left / right |
| Heave | up, down | left stick up / down |
| Yaw | turn | left stick left / right |

Here: `XboxController` -> `ControlMapper` -> `PyqtController` -> `PyqtControllerEvents`.

## Part 3: The look (Controller 5 to 8)

- Menu idea from Windows Security, [Dracula](https://draculatheme.com) colours, [Feather](https://feathericons.com) icons.
- The window is built in Qt Creator from frames: `headerFrame`, `mainBodyFrame`, `footerFrame`.
- `QStackedWidget` holds the pages and shows one at a time.
- **Margin** is outside the border, **padding** is inside it.
- The dials are round frames (`border-radius` is half the width) with a `qconicalgradient`:

```css
border-radius: 58px;
background: qconicalgradient(cx:0.5, cy:0.5, angle:90, stop:0.749 #44475A, stop:0.75 #FFB86C);
```

Moving the two stops fills the ring.

## Part 4: From Designer to Python (Controller 9)

```bash
pyuic5 form.ui -o UI_MainWindow.py
pyrcc5 resources.qrc -o resources_rc.py
```

```python
class VortexMainWindow(QMainWindow, Ui_MainWindow):
    def __init__(self):
        super().__init__()
        self.setupUi(self)          # creates everything drawn in Designer
```

The generated files are never edited. Change `form.ui`, then export again.

Here: `python tools/export_ui.py` runs both commands. It also fixes the names that Qt Designer 6 writes and `pyuic5` does not understand.

## Part 5: Window behaviour (Controller 10 to 13)

| Idea | How |
|---|---|
| No system title bar | `Qt.FramelessWindowHint`, own close, minimize and maximize buttons |
| Drag the window | mouse events on `headerFrame` |
| Resize | `QSizeGrip` in the footer |
| Side menu slides | `QPropertyAnimation` on its width |
| Tool lights up | the border colour is changed from code |

## Part 6: Settings (Controller 14)

- Every button, stick and trigger can get another action from a list.
- Settings are saved to a file and loaded at the next start.
- **Gain** limits the thrust: 25, 50, 75 or 100 percent.
- Side panel: Gain, PH, Heading, Depth.

## Part 7: Cameras (Camera Implementation 1, opencv python wheel guide)

- Reading a camera can block. In the main thread it freezes the window, so every camera has its own thread.
- **Source:** a webcam number, an `rtsp://` address, a video file or a GStreamer pipeline.
- **Location:** where it is shown, Camera1 to Camera8.
- The OpenCV from pip has no GStreamer. The last video shows how to build one that has it.

---

## Beyond the videos (needed for the ticket)

| Topic | Why |
|---|---|
| PyMAVLink | The videos print PWM values. The ticket asks for PX4, so the sticks go out as `MANUAL_CONTROL` 30 times a second. |
| PX4 SITL | A real PX4 running on the computer, to test without a robot. |
| Arm and Disarm | PX4 does not move until it is armed. |
| Low throttle when arming | PX4 refuses to arm with a centred stick in Manual and Stabilized, so the link sends low throttle for 0.3 s first. |
| Newest frame only | A slow screen skips frames, so the delay does not grow. |

## Sources

- [Team playlist](https://www.youtube.com/playlist?list=PL0doULSqXxV7snG3qS92mKIuGyIPi4okX)
- [PX4 simulation](https://docs.px4.io/main/en/simulation/)
- [MAVLink manual control](https://mavlink.io/en/services/manual_control.html)
- [Qt style sheets](https://doc.qt.io/qt-5/stylesheet-reference.html)
