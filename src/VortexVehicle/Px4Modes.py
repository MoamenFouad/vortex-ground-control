"""PX4 packs its flight mode in HEARTBEAT.custom_mode: main mode in byte 2, sub mode in byte 3."""
MODES = {"MANUAL": (1, 0), "ALTITUDE": (2, 0), "POSITION": (3, 0), "HOLD": (4, 3),
         "MISSION": (4, 4), "RETURN": (4, 5), "LAND": (4, 6), "ACRO": (5, 0),
         "OFFBOARD": (6, 0), "STABILIZED": (7, 0)}
MANUAL_MODES = ["MANUAL", "STABILIZED", "ALTITUDE", "POSITION"]
AUTONOMOUS_MODES = ["HOLD", "MISSION", "OFFBOARD"]
_NAMES = {v: k for k, v in MODES.items()}


def encode(mode):
    main, sub = MODES[mode]
    return main << 16 | sub << 24


def decode(custom_mode):
    main, sub = custom_mode >> 16 & 0xFF, custom_mode >> 24 & 0xFF
    return _NAMES.get((main, sub)) or _NAMES.get((main, 0)) or f"MODE {main}.{sub}"
