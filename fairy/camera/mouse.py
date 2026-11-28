"""Carrying out mouse actions on Windows, and the coordinator that decides who may move the mouse.

`WindowsMouse` uses SendInput (no extra packages). `DryRunMouse` does nothing but remember, for calibration and for
trying the gestures without touching the desktop. `InputCoordinator` is the one gate every controller goes through: only
the owner of the mouse may act, a held button is released whenever the owner changes or control stops, and Windows-MCP's
screen control and hand control can never both move the mouse.
"""

import ctypes
from ctypes import wintypes

from ..displays import list_displays
from .handcontrol import Action

MOVE, LEFT_DOWN, LEFT_UP = 0x0001, 0x0002, 0x0004
RIGHT_DOWN, RIGHT_UP, WHEEL, ABSOLUTE = 0x0008, 0x0010, 0x0800, 0x8000
VIRTUAL_DESKTOP = 0x4000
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


class DesktopArea:
    """The physical desktop shared by normalized mouse actions and the Qt HUD."""

    def __init__(self, displays=()):
        self.displays = tuple(sorted(displays, key=lambda d: (d.left, d.top)))
        self.left = min((d.left for d in self.displays), default=0)
        self.top = min((d.top for d in self.displays), default=0)
        self.width = max((d.right for d in self.displays), default=1) - self.left
        self.height = max((d.bottom for d in self.displays), default=1) - self.top

    @classmethod
    def current(cls):
        try:
            return cls(list_displays())
        except (AttributeError, OSError):  # No Win32 display enumeration
            return cls()

    def point(self, x: float, y: float):
        """Snap a point in the space between staggered screens onto the closest real screen."""
        px = self.left + round(max(0.0, min(1.0, x)) * (self.width - 1))
        py = self.top + round(max(0.0, min(1.0, y)) * (self.height - 1))
        nearest = None
        for display in self.displays:
            dx = max(display.left, min(display.right - 1, px))
            dy = max(display.top, min(display.bottom - 1, py))
            distance = (dx - px) ** 2 + (dy - py) ** 2
            if distance == 0:
                return display, px, py
            if nearest is None or distance < nearest[0]:
                nearest = distance, display, dx, dy
        return nearest[1:] if nearest else (None, px, py)

    def absolute(self, x: float, y: float) -> tuple[int, int]:
        _, px, py = self.point(x, y)
        # Aim at the center of the physical pixel in the 16-bit SendInput grid.
        ax = int((px - self.left + 0.5) * 65536 / self.width)
        ay = int((py - self.top + 0.5) * 65536 / self.height)
        return ax, ay


class WindowsMouse:
    """The real mouse, across the Windows virtual desktop."""

    real = True

    def __init__(self, desktop=None):
        self.left_down = False
        self.desktop = desktop

    @staticmethod
    def absolute(x: float, y: float):
        return round(max(0.0, min(1.0, x)) * 65535), round(max(0.0, min(1.0, y)) * 65535)

    def apply(self, action: Action) -> None:
        kind = action.kind
        if kind in ("move", "down", "click", "double_click", "right", "up", "scroll", "zoom"):
            if self.desktop and self.desktop.displays:
                ax, ay = self.desktop.absolute(action.x, action.y)
                send(mouse_event(MOVE | ABSOLUTE | VIRTUAL_DESKTOP, ax, ay))
            else:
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
        elif kind == "double_click":
            send(*(mouse_event(flag) for flag in (LEFT_DOWN, LEFT_UP, LEFT_DOWN, LEFT_UP)))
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

    def __init__(self, *, record=True):
        self.log: list[Action] = []
        self.left_down = False
        self.record = record

    def apply(self, action: Action) -> None:
        if self.record:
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
