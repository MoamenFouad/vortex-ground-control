"""Onboard tools. Each one switches a PX4 actuator output between -1 (off) and 1 (on)."""


class ToolManager:
    def __init__(self, outputs, vehicle):
        self.outputs = outputs
        self.states = [False] * len(outputs)      # last command, the vehicle sends no feedback
        self._vehicle = vehicle

    def toggle(self, index):
        """True when a command was sent. A tool with output 0 is not connected."""
        if not self.outputs[index]:
            return False
        self.states[index] = not self.states[index]
        self._vehicle.setActuator(self.outputs[index], 1.0 if self.states[index] else -1.0)
        return True
