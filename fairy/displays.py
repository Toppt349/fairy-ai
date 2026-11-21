"""The monitors Windows reports, and which of them the screen agent may control."""

import ctypes
from ctypes import wintypes
from typing import NamedTuple

ALL = "all"
SEPARATOR = "|"


class Display(NamedTuple):
    device: str  # For example \\.\DISPLAY1; the same name Windows-MCP lists.
    left: int
    top: int
    right: int
    bottom: int
    primary: bool

    @property
    def width(self):
        return self.right - self.left

    @property
    def height(self):
        return self.bottom - self.top


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("monitor", wintypes.RECT),
        ("work", wintypes.RECT),
        ("flags", wintypes.DWORD),
        ("device", wintypes.WCHAR * 32),
    ]


def list_displays():
    """Active monitors in physical pixels, left to right."""
    found = []

    @ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        wintypes.LPARAM,
    )
    def visit(monitor, _dc, _rect, _data):
        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        if ctypes.windll.user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            box = info.monitor
            found.append(
                Display(info.device, box.left, box.top, box.right, box.bottom, bool(info.flags & 1))
            )
        return True

    ctypes.windll.user32.EnumDisplayMonitors(None, None, visit, 0)
    return sorted(found, key=lambda d: (d.left, d.top))


def choice(preference):
    """The allowed device names from the saved preference, or None for every display."""
    names = {name for name in (preference or ALL).split(SEPARATOR) if name}
    return None if not names or ALL in names else frozenset(names)


def saved(everything, devices):
    """The preference text for the Settings choice."""
    return ALL if everything or not devices else SEPARATOR.join(sorted(devices))
