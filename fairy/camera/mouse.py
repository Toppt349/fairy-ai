"""Carrying out mouse actions on Windows, and the coordinator that decides who may move the mouse.

`WindowsMouse` uses SendInput (no extra packages). `DryRunMouse` does nothing but remember, for calibration and for
trying the gestures without touching the desktop. `InputCoordinator` is the one gate every controller goes through: only
the owner of the mouse may act, a held button is released whenever the owner changes or control stops, and Windows-MCP's
screen control and hand control can never both move the mouse.
"""

import ctypes
from ctypes import wintypes

from .handcontrol import Action

MOVE, LEFT_DOWN, LEFT_UP = 0x0001, 0x0002, 0x0004
RIGHT_DOWN, RIGHT_UP, WHEEL, ABSOLUTE = 0x0008, 0x0010, 0x0800, 0x8000
KEYEVENTF_KEYUP = 0x0002
VK_CONTROL = 0x11
WHEEL_NOTCH = 120


class MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("data", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class KeyInput(ctypes.Structure):
    _fields_ = [
        ("vk", wintypes.WORD),
        ("scan", wintypes.WORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class InputUnion(ctypes.Union):
    _fields_ = [("mi", MouseInput), ("ki", KeyInput)]


class Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", InputUnion)]


def send(*inputs) -> None:
    array = (Input * len(inputs))(*inputs)
    ctypes.windll.user32.SendInput(len(inputs), array, ctypes.sizeof(Input))


def mouse_event(flags: int, x: int = 0, y: int = 0, data: int = 0) -> Input:
    return Input(0, InputUnion(mi=MouseInput(x, y, data & 0xFFFFFFFF, flags, 0, 0)))


def key_event(vk: int, up: bool) -> Input:
    return Input(1, InputUnion(ki=KeyInput(vk, 0, KEYEVENTF_KEYUP if up else 0, 0, 0)))


class WindowsMouse:
    """The real mouse, on the primary screen."""

    real = True

    def __init__(self):
        self.left_down = False

    @staticmethod
    def absolute(x: float, y: float):
        return round(max(0.0, min(1.0, x)) * 65535), round(max(0.0, min(1.0, y)) * 65535)

    def apply(self, action: Action) -> None:
        kind = action.kind
        if kind in ("move", "down", "click", "right", "up", "scroll", "zoom"):
            ax, ay = self.absolute(action.x, action.y)
            send(mouse_event(MOVE | ABSOLUTE, ax, ay))
        if kind == "down":
            self.left_down = True
            send(mouse_event(LEFT_DOWN))
        elif kind == "up":
            self.left_down = False
            send(mouse_event(LEFT_UP))
        elif kind == "click":
            send(mouse_event(LEFT_DOWN), mouse_event(LEFT_UP))
        elif kind == "right":
            send(mouse_event(RIGHT_DOWN), mouse_event(RIGHT_UP))
        elif kind == "scroll" and action.amount:
            send(mouse_event(WHEEL, data=round(action.amount * WHEEL_NOTCH)))
        elif kind == "zoom" and action.amount:
            send(
                key_event(VK_CONTROL, False),
                mouse_event(WHEEL, data=round(action.amount * WHEEL_NOTCH)),
                key_event(VK_CONTROL, True),
            )

    def release_all(self) -> None:
        if self.left_down:
            self.left_down = False
            send(mouse_event(LEFT_UP))
        send(key_event(VK_CONTROL, True))  # Harmless when it is not down


class DryRunMouse:
    """Does nothing to the desktop: it only remembers what would have been done."""

    real = False

    def __init__(self):
        self.log: list[Action] = []
        self.left_down = False

    def apply(self, action: Action) -> None:
        self.log.append(action)
        if action.kind == "down":
            self.left_down = True
        elif action.kind == "up":
            self.left_down = False

    def release_all(self) -> None:
        self.left_down = False


class InputCoordinator:
    """The owner of the mouse is none, "hand" or "mcp" (Windows-MCP's screen control). Never both at once."""

    def __init__(self, mouse, notify=None):
        self.mouse = mouse
        self.owner = "none"
        self.notify = notify or (lambda event: None)
        self.stopped = False

    def claim_hand(self) -> bool:
        """Hand control asks to be the owner. Refused while Windows-MCP has the mouse."""
        if self.owner == "mcp":
            return False
        self.owner = "hand"
        return True

    def release_hand(self) -> None:
        self.mouse.release_all()
        if self.owner == "hand":
            self.owner = "none"

    def mcp_begin(self) -> None:
        """Windows-MCP is about to act: hand control lets go of everything and stays out of the way."""
        if self.owner == "hand":
            self.mouse.release_all()
            self.notify("handed_to_mcp")
        self.owner = "mcp"

    def mcp_end(self) -> None:
        """Windows-MCP is done. The mouse is free; hand control comes back only when the user asks (resume)."""
        if self.owner == "mcp":
            self.owner = "none"
            self.notify("mcp_done")

    def emergency_stop(self) -> None:
        self.mouse.release_all()
        self.owner = "none"
        self.notify("emergency_stop")

    def apply(self, action: Action) -> bool:
        """Carry out an action of the hand controller if it owns the mouse. False when it was refused."""
        if self.owner != "hand":
            return False
        self.mouse.apply(action)
        return True
