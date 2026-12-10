"""Is some other program covering a whole monitor (a game, a video)? Then Fairy's floating bits step aside."""

import ctypes
from ctypes import wintypes


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("monitor", wintypes.RECT),
        ("work", wintypes.RECT),
        ("flags", wintypes.DWORD),
    ]


def full_screen_app(monitor_of: int, ignore: tuple[int, ...]) -> bool:
    """True when the foreground window covers the whole monitor that window `monitor_of` is on.

    Native pixels for both rectangles, so mixed-DPI screens work. `ignore` lists Fairy's own windows;
    the desktop and the taskbar never count.
    """
    api = ctypes.windll.user32
    hwnd = api.GetForegroundWindow()
    name = ctypes.create_unicode_buffer(128)
    api.GetClassNameW(hwnd, name, 128)
    bounds = wintypes.RECT()
    if not api.GetWindowRect(hwnd, ctypes.byref(bounds)):
        return False
    info = MonitorInfo()
    info.size = ctypes.sizeof(info)
    monitor = api.MonitorFromWindow(monitor_of, 2)
    if not api.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return False
    r = info.monitor
    return (
        hwnd not in ignore
        and name.value not in ("Progman", "WorkerW", "Shell_TrayWnd")
        and bounds.left <= r.left
        and bounds.right >= r.right
        and bounds.top <= r.top
        and bounds.bottom >= r.bottom
    )
