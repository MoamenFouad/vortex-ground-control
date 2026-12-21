"""Xbox controller through SDL's GameController API.

SDL gives every pad the same Xbox button names on Windows, macOS and Linux, so
no per-OS button numbers are needed. State is polled, joystick events stay
blocked: with pygame 2.6 on macOS those events crash with KeyError.
Poll from the main thread, macOS requires it.
"""
import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # no pygame window, Qt owns the screen
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
os.environ.setdefault("SDL_NO_SIGNAL_HANDLERS", "1")   # keep Ctrl+C working

import pygame
from pygame._sdl2 import controller as sdl

from VortexInterfaces.ControllerInterface import ControllerInterface, ControllerState

AXES = {"LEFT_X": pygame.CONTROLLER_AXIS_LEFTX, "LEFT_Y": pygame.CONTROLLER_AXIS_LEFTY,
        "RIGHT_X": pygame.CONTROLLER_AXIS_RIGHTX, "RIGHT_Y": pygame.CONTROLLER_AXIS_RIGHTY}
BUTTONS = {"A": pygame.CONTROLLER_BUTTON_A, "B": pygame.CONTROLLER_BUTTON_B,
           "X": pygame.CONTROLLER_BUTTON_X, "Y": pygame.CONTROLLER_BUTTON_Y,
           "LB": pygame.CONTROLLER_BUTTON_LEFTSHOULDER, "RB": pygame.CONTROLLER_BUTTON_RIGHTSHOULDER,
           "BACK": pygame.CONTROLLER_BUTTON_BACK, "START": pygame.CONTROLLER_BUTTON_START,
           "L3": pygame.CONTROLLER_BUTTON_LEFTSTICK, "R3": pygame.CONTROLLER_BUTTON_RIGHTSTICK,
           "DPAD_UP": pygame.CONTROLLER_BUTTON_DPAD_UP, "DPAD_DOWN": pygame.CONTROLLER_BUTTON_DPAD_DOWN,
           "DPAD_LEFT": pygame.CONTROLLER_BUTTON_DPAD_LEFT, "DPAD_RIGHT": pygame.CONTROLLER_BUTTON_DPAD_RIGHT}
RESCAN_POLLS = 50   # look for a new controller about once a second at 50 Hz


class XboxController(ControllerInterface):
    def __init__(self):
        pygame.display.init()
        pygame.joystick.init()
        sdl.init()
        pygame.event.set_blocked(None)
        self._pad = None
        self._countdown = 0

    def poll(self):
        pygame.event.pump()
        try:
            if self._pad is not None and not self._pad.attached():
                self._pad.quit()
                self._pad = None
            if self._pad is None and not self._findPad():
                return ControllerState()
            axes = {name: max(-1.0, self._pad.get_axis(i) / 32767) for name, i in AXES.items()}
            left = self._pad.get_axis(pygame.CONTROLLER_AXIS_TRIGGERLEFT) / 32767
            right = self._pad.get_axis(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) / 32767
            axes["TRIGGERS"] = right - left
            pressed = frozenset(n for n, i in BUTTONS.items() if self._pad.get_button(i))
            return ControllerState(True, self._pad.name, axes, pressed)
        except pygame.error:
            self._pad = None
            return ControllerState()

    def _findPad(self):
        self._countdown -= 1
        if self._countdown > 0:
            return False
        self._countdown = RESCAN_POLLS
        for index in range(sdl.get_count()):
            if sdl.is_controller(index):
                self._pad = sdl.Controller(index)
                return True
        return False

    def close(self):
        if self._pad is not None:
            self._pad.quit()
            self._pad = None
        sdl.quit()
        pygame.joystick.quit()


def main():
    """Print live controller values, to check the hardware without the GUI."""
    pad = XboxController()
    print("Move the sticks and press buttons. Ctrl+C to stop.")
    try:
        while True:
            s = pad.poll()
            text = " ".join(f"{k}={v:+.2f}" for k, v in s.axes.items()) if s.connected else "no controller"
            print(f"\r{s.name} {text} {' '.join(sorted(s.buttons))}".ljust(118), end="", flush=True)
            pygame.time.wait(50)
    except KeyboardInterrupt:
        print()
    finally:
        pad.close()
