"""Is some other program covering a whole monitor (a game, a video)? Then Fairy's floating bits step aside."""

import ctypes
import os
from ctypes import wintypes


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("monitor", wintypes.RECT),
        ("work", wintypes.RECT),
        ("flags", wintypes.DWORD),
    ]


def _fills(api, hwnd, monitor) -> bool:
    name = ctypes.create_unicode_buffer(128)
    api.GetClassNameW(hwnd, name, 128)
    bounds = wintypes.RECT()
    if not api.GetWindowRect(hwnd, ctypes.byref(bounds)):
        return False
    info = MonitorInfo()
    info.size = ctypes.sizeof(info)
    if not api.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return False
    r = info.monitor
    return (
        name.value not in ("Progman", "WorkerW", "Shell_TrayWnd")
        and bounds.left <= r.left
        and bounds.right >= r.right
        and bounds.top <= r.top
        and bounds.bottom >= r.bottom
    )


def full_screen_app(monitor_of: int, ignore: tuple[int, ...]) -> bool:
    """True when the foreground window covers the whole monitor that window `monitor_of` is on.

    Native pixels for both rectangles, so mixed-DPI screens work. `ignore` lists Fairy's own windows;
    the desktop and the taskbar never count.
    """
    api = ctypes.windll.user32
    hwnd = api.GetForegroundWindow()
    return hwnd not in ignore and _fills(api, hwnd, api.MonitorFromWindow(monitor_of, 2))


def screen_covered() -> bool:
    """True when another program fills a whole monitor, also while the user types to Fairy on top of it (a game).

    shortcut: a game in a smaller window or minimised is not seen; read each program's graphics use if that matters.
    """
    api, dwm, found = ctypes.windll.user32, ctypes.windll.dwmapi, []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(hwnd, _):
        owner, hidden = wintypes.DWORD(), wintypes.DWORD()
        if api.IsWindowVisible(hwnd) and not api.IsIconic(hwnd) and _fills(api, hwnd, api.MonitorFromWindow(hwnd, 2)):
            api.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            dwm.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(hidden), 4)  # Kept but not drawn
            through = api.GetWindowLongW(hwnd, -20) & 0x20  # A see-through layer, such as a graphics card's overlay
            if owner.value != os.getpid() and not hidden.value and not through:
                found.append(hwnd)
        return not found

    api.EnumWindows(look, 0)
    return bool(found)
