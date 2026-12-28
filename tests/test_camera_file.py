import cv2
import numpy as np
import pytest

from VortexCameras.OpenCvCamera import OpenCvCamera


def test_video_file_plays_and_loops(tmp_path, waitFor):
    path = str(tmp_path / "clip.avi")
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 30, (320, 180))
    for i in range(15):
        writer.write(np.full((180, 320, 3), i * 10, np.uint8))
    writer.release()
    camera = OpenCvCamera(path)
    camera.start()
    assert waitFor(lambda: camera.latestFrame()[0] > 30)
    assert camera.status() == "Live"
    camera.stop()
    assert camera.status() == "Off"


@pytest.mark.parametrize("text", ("videotestsrc ! videoconvert ! appsink", "gst:videotestsrc ! videoconvert ! appsink"))
def test_pipeline_goes_to_gstreamer(monkeypatch, text):
    opened = []
    monkeypatch.setattr(cv2, "VideoCapture", lambda *a, **k: opened.append(a))
    OpenCvCamera(text)._open()
    assert opened[0][:2] == ("videotestsrc ! videoconvert ! appsink", cv2.CAP_GSTREAMER)
