"""Whole GUI against real PX4 SITL with 8 network streams. The controller is simulated.

Run: PX4_DIR=/path/to/PX4-Autopilot python tests/px4_gui_check.py   (after make px4_sitl_default, needs ffmpeg)
"""
import os,sys,time,subprocess,math
os.environ["QT_QPA_PLATFORM"]="offscreen"
sys.path.insert(0, os.path.dirname(__file__))
BUILD = os.path.join(os.environ['PX4_DIR'], 'build/px4_sitl_default')
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
app=QApplication([]); app.setStyle("Fusion")
from conftest import FakePad
from test_network_video import sender,freePort
from VortexStation.VortexStation import VortexMainWindow
from VortexSettings.Settings import *
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle, M
def px4(): return subprocess.Popen([BUILD + "/bin/px4", "-d", BUILD + "/etc"],env={**os.environ,"PX4_SIM_MODEL":"sihsim_quadx"},stdout=open("gui_px4.log","a"),stderr=subprocess.STDOUT)
def wait(c,s):
    e=time.monotonic()+s
    while time.monotonic()<e:
        app.processEvents()
        if c(): return True
        time.sleep(.003)
    return False
ok=True
def step(n,c,s):
    global ok
    r=wait(c,s); ok&=r; print("PASS" if r else "FAIL",n,flush=True)
ports=[freePort() for _ in range(8)]; snd=[sender(p) for p in ports]
if os.path.exists("g.json"): os.remove("g.json")
st=SettingsStore("g.json"); st.save(Settings(sources=[f"udp://127.0.0.1:{p}?timeout=2000000" for p in ports]))
pad=FakePad(); w=VortexMainWindow(st,pad,PymavlinkVehicle); w.show(); msgs=[]
w.pyqtVehicle.messageReceived.connect(msgs.append)
last=[None]; w.pyqtVehicle.telemetryChanged.connect(lambda t:last.__setitem__(0,t)); T=lambda:last[0]
def press(b): pad.set([b]); pad.state.name="Simulated pad"; wait(lambda:False,.1); pad.set(); pad.state.name="Simulated pad"
step("Cameras 1 to 4 live",lambda:all(v.framesShown>20 for v in w.views[:4]),40); w.cameraButton.click(); step("Cameras 5 to 8 live",lambda:all(v.framesShown>20 for v in w.views[4:]),40); w.homeButton.click()
p=px4()   # GUI already open
try:
    step("PX4 started after the GUI: connects",lambda:T().connected,40)
    wait(lambda:False,10); pad.set()
    press("BACK"); step("Stabilize button confirmed",lambda:T().mode=="STABILIZED",5); wait(lambda:False,1)
    press("DPAD_UP"); step("D-pad up arms in Stabilized with centred sticks",lambda:T().armed,5)
    press("DPAD_DOWN"); step("D-pad down disarms",lambda:not T().armed,5)
    wait(lambda:False,2)
    w.modeButtons["MANUAL"].click(); step("Manual button confirmed",lambda:T().mode=="MANUAL",5)
    wait(lambda:False,1); press("DPAD_UP"); step("D-pad up arms in Manual",lambda:T().armed,5); press("DPAD_DOWN"); step("disarm",lambda:not T().armed,8)
    wait(lambda:False,2)
    press("RB"); step("RB: AltitudeHold",lambda:T().mode=="ALTITUDE",5)
    n=len(msgs); press("A"); step("Gripper command accepted by PX4",lambda:any("set actuator: accepted" in m for m in msgs[n:]),4)
    press("DPAD_UP"); step("armed",lambda:T().armed,5); d=T().depth
    n=len(msgs); pad.set(RT=1.0); pad.state.name="Simulated pad"; step("Servo command not refused",lambda:w._gauges["servo"][0]==100,2); wait(lambda:False,1); step("no servo error from PX4",lambda:not any("actuator" in m for m in msgs[n:]),1)
    pad.set(LEFT_Y=-1.0); pad.state.name="Simulated pad"; step("left stick up climbs",lambda:T().depth<d-1.5,15)
    gaps=[];l=[time.monotonic()]
    def tick():
        t=time.monotonic(); gaps.append(t-l[0]); l[0]=t
    q=QTimer(interval=5,timeout=tick); q.start()
    f=[v.framesShown for v in w.views[:4]]; s=time.monotonic()
    pad.set(RIGHT_Y=-.7,LEFT_X=.5); pad.state.name="Simulated pad"
    step("right stick pitches forward",lambda:T().pitch<-3,5); wait(lambda:False,6); q.stop()
    e=time.monotonic()-s; r=[(v.framesShown-a)/e for v,a in zip(w.views[:4],f)]
    print(f"fps {min(r):.1f}-{max(r):.1f}, longest gap {max(gaps)*1000:.0f} ms, telemetry {T().messages_per_second:.0f}/s")
    w.homeButton.click(); wait(lambda:False,1); w.grab().save("px4_gui.png")
    pad.state=type(pad.state)(); step("controller unplugged: levels out",lambda:abs(T().pitch)<2,6)
    p.kill(); p.wait(); step("PX4 killed: GUI shows it",lambda:not T().connected,8)
    p=px4(); step("PX4 restarted: GUI reconnects",lambda:T().connected,40)
finally:
    p.kill(); [x.kill() for x in snd]; w.close()
print("ALL PASS" if ok else "NOT ALL PASS"); print([m for m in msgs if "enied" in m or "rror" in m])
