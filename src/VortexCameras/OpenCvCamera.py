"""One video source in its own thread, so a slow or dead camera cannot freeze anything else.

Source text:  0            webcam number
              rtsp://...   network stream, or a path to a video file
              PIPELINE     GStreamer pipeline ending in appsink (OpenCV built with GStreamer)
              test:1       generated picture, no camera needed
"""
import threading
import time

import cv2
import numpy as np

from VortexInterfaces.CameraInterface import CameraInterface

RETRY_SECONDS = 2


class OpenCvCamera(CameraInterface):
    def __init__(self, source):
        self.source = source.strip()
        self._frame = (0, None)
        self._status = "Off"
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=f"camera {self.source}", daemon=True)
        self._thread.start()

    def stop(self, wait=True):
        self._stop.set()
        if wait and self._thread:
            self._thread.join(timeout=2)

    def latestFrame(self):
        return self._frame

    def status(self):
        return self._status

    def _publish(self, image):
        self._frame = (self._frame[0] + 1, image)   # replacing the tuple is atomic

    def _run(self):
        if self.source.startswith("test:"):
            return self._runTestPicture()
        while not self._stop.is_set():
            self._status = "Connecting"
            capture = self._open()
            isFile = capture.get(cv2.CAP_PROP_FRAME_COUNT) > 0
            delay = 1 / (capture.get(cv2.CAP_PROP_FPS) or 30) if isFile else 0
            while capture.isOpened() and not self._stop.is_set():
                ok, image = capture.read()
                if not ok:
                    if isFile and capture.set(cv2.CAP_PROP_POS_FRAMES, 0) and capture.read()[0]:
                        continue   # loop video files
                    break
                self._status = "Live"
                self._publish(image)
                if delay:
                    self._stop.wait(delay)
            capture.release()
            self._frame = (self._frame[0] + 1, None)
            self._status = "No signal, retrying"
            self._stop.wait(RETRY_SECONDS)
        self._status = "Off"

    def _open(self):
        if self.source.isdigit():
            return cv2.VideoCapture(int(self.source))
        if self.source.startswith("gst:") or " ! " in self.source:
            return cv2.VideoCapture(self.source.removeprefix("gst:"), cv2.CAP_GSTREAMER)
        return cv2.VideoCapture(self.source)

    def _runTestPicture(self):
        number = self.source[5:] or "1"
        seed = sum(map(ord, number))
        base = np.zeros((720, 1280, 3), np.uint8)
        base[:] = (110 + seed * 13 % 60, 70 + seed * 7 % 50, 20)
        for x in range(0, 1280, 80):
            cv2.line(base, (x, 0), (x, 720), (130, 95, 40), 1)
        for y in range(0, 720, 80):
            cv2.line(base, (0, y), (1280, y), (130, 95, 40), 1)
        cv2.putText(base, f"TEST {number}", (40, 110), cv2.FONT_HERSHEY_SIMPLEX, 3, (255, 255, 255), 6, cv2.LINE_AA)
        self._status = "Live"
        start = time.monotonic()
        while not self._stop.wait(1 / 30):
            t = time.monotonic() - start
            image = base.copy()
            cv2.circle(image, (int(640 + 500 * np.sin(t + seed)), 420), 50, (90, 220, 255), -1, cv2.LINE_AA)
            cv2.putText(image, f"{t:6.1f} s", (40, 680), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (255, 255, 255), 3, cv2.LINE_AA)
            self._publish(image)
        self._status = "Off"
