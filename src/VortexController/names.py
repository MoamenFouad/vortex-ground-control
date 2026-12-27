"""Names shared by the mapper, the settings file and the settings page."""
AXIS_NAMES = ["LEFT_X", "LEFT_Y", "RIGHT_X", "RIGHT_Y", "TRIGGERS"]
BUTTON_NAMES = ["A", "B", "X", "Y", "LB", "RB", "BACK", "START", "L3", "R3",
                "DPAD_UP", "DPAD_DOWN", "DPAD_LEFT", "DPAD_RIGHT"]
MOTIONS = ["surge", "sway", "heave", "yaw"]
TOOL_NAMES = ["Led", "RightGripper", "LeftGripper", "LiftBag", "Rotating Gripper", "SampleTool", "FluidSuction"]
ACTIONS = {"arm": "Arm", "disarm": "Disarm", "mode_manual": "Manual", "mode_stabilized": "Stabilize",
           "mode_altitude": "AltitudeHold", "gain_up": "Gain up", "gain_down": "Gain down",
           **{f"tool_{i}": name for i, name in enumerate(TOOL_NAMES, 1)}}
