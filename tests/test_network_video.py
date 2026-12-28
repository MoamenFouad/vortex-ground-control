"""Eight real H.264 streams over the network at once. Needs ffmpeg."""
import shutil
import socket
import subprocess
import time

import pytest

from VortexSettings.Settings import Settings, SettingsStore
from VortexStation.VortexStation import VortexMainWindow
from VortexVehicle.PymavlinkVehicle import PymavlinkVehicle


def freePort():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def sender(port):
    return subprocess.Popen(["ffmpeg", "-loglevel", "error", "-re", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25",
                             "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-g", "25",
                             "-threads", "1", "-f", "mpegts", f"udp://127.0.0.1:{port}?pkt_size=1316"])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_eight_h264_streams(app, pad, port, tmp_path, waitFor):
    ports = [freePort() for _ in range(8)]
    senders = [sender(p) for p in ports]
    store = SettingsStore(tmp_path / "s.json")
    store.save(Settings(address=f"udpin:127.0.0.1:{port}",
                        sources=[f"udp://127.0.0.1:{p}?timeout=2000000" for p in ports]))
    window = VortexMainWindow(store, pad, PymavlinkVehicle)
    window.show()
    views = window.views
    try:
        rates = []
        for button, page in ((window.cameraButton, views[4:]), (window.homeButton, views[:4])):
            button.click()                             # all eight are received, the open page is drawn
            assert waitFor(lambda: all(v.framesShown > 25 for v in page), 40)
            before, start = [v.framesShown for v in page], time.monotonic()
            waitFor(lambda: False, 5)
            rates += [(v.framesShown - b) / (time.monotonic() - start) for v, b in zip(page, before)]
        print(f"\nnetwork view fps {min(rates):.1f} to {max(rates):.1f}")
        assert min(rates) > 15
        senders[0].kill()                              # one camera dies, the rest continue
        assert waitFor(lambda: "Live" != window.cameras.get(views[0].source).status(), 15)
        before = views[1].framesShown
        assert waitFor(lambda: views[1].framesShown > before + 25, 5)
        senders[0] = sender(ports[0])                  # and it comes back by itself
        before = views[0].framesShown
        assert waitFor(lambda: views[0].framesShown > before + 10, 20)
        window.grab().save(str(tmp_path / "network.png"))
    finally:
        window.close()
        for process in senders:
            process.kill()
            process.wait()
