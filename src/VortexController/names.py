"""Names shared by the mapper, the settings file and the settings page. They follow the team's VortexUI."""
AXIS_NAMES = ["RIGHT_Y", "RIGHT_X", "LEFT_Y", "LEFT_X", "RT", "LT"]
BUTTON_NAMES = ["A", "B", "Y", "X", "LB", "RB", "START", "BACK", "L3", "R3",
                "DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT"]
MOTIONS = {"surge": "Surge", "sway": "Sway", "heave": "Heave", "yaw": "Yaw", "servo": "Servo"}
TOOL_NAMES = ["Led", "RightGripper", "LeftGripper", "FluidSuction", "FloatingDebris"]
OUTPUT_NAMES = [*TOOL_NAMES, "Servo"]
ACTIONS = {**{f"tool_{i}": name for i, name in enumerate(TOOL_NAMES, 1)},
           "mode_altitude": "AltitudeHold", "mode_stabilized": "Stabilize", "mode_manual": "Manual",
           "gain": "Gain", "camera_switch": "CameraSwitch", "arm": "Arm", "disarm": "Disarm"}
GAIN_STEPS = [0.25, 0.5, 0.75, 1.0]
