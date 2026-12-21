"""Runs the cameras in use. One thread per source, even when several views show it."""
from VortexCameras.OpenCvCamera import OpenCvCamera


class CameraManager:
    def __init__(self, factory=OpenCvCamera):
        self._factory = factory
        self._cameras = {}

    def apply(self, sources):
        """Start new sources and stop dropped ones. Unchanged streams are not touched."""
        wanted = {s.strip() for s in sources if s.strip()}
        for source in set(self._cameras) - wanted:
            self._cameras.pop(source).stop(wait=False)
        for source in wanted - set(self._cameras):
            camera = self._factory(source)
            self._cameras[source] = camera
            camera.start()

    def get(self, source):
        return self._cameras.get(source.strip())

    def stop(self):
        for camera in self._cameras.values():
            camera.stop(wait=False)
        self._cameras.clear()
