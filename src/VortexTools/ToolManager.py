"""Onboard tools (gripper, lights...). Each one drives a PX4 actuator output."""


class ToolManager:
    def __init__(self, tools, vehicle):
        self.tools = tools
        self._vehicle = vehicle
        self.values = [tool["off"] for tool in tools]
        self.changed = lambda: None      # called after every command

    def set(self, index, value):
        tool = self.tools[index]
        self.values[index] = value
        self._vehicle.setActuator(tool["output"], value)
        self.changed()

    def isOn(self, index):
        tool = self.tools[index]
        middle = (tool["on"] + tool["off"]) / 2
        return (self.values[index] - middle) * (tool["on"] - tool["off"]) > 0

    def toggle(self, index):
        if index >= len(self.tools):
            return
        tool = self.tools[index]
        self.set(index, tool["off"] if self.isOn(index) else tool["on"])
