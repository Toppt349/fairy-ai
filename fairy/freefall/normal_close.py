"""Targeted normal window closure adapted from Open Skydive (MIT).

Only the explicitly named foreground app may be closed. WM_CLOSE keeps
Windows' normal save and confirmation dialogs intact.
"""

import ctypes
import re
from ctypes import wintypes
from pathlib import PureWindowsPath

from .. import apps

ALIASES = {
    "notepad": {"notepad.exe"},
    "calculator": {"calculator.exe", "calculatorapp.exe"},
    "calc": {"calculator.exe", "calculatorapp.exe"},
    "เครื่องคิดเลข": {"calculator.exe", "calculatorapp.exe"},
    "paint": {"mspaint.exe", "paintapp.exe"},
    "chrome": {"chrome.exe"},
    "google chrome": {"chrome.exe"},
    "edge": {"msedge.exe"},
    "microsoft edge": {"msedge.exe"},
    "firefox": {"firefox.exe"},
    "visual studio code": {"code.exe"},
    "vscode": {"code.exe"},
    "word": {"winword.exe"},
    "excel": {"excel.exe"},
    "powerpoint": {"powerpnt.exe"},
    "spotify": {"spotify.exe"},
}


def requested_app(goal):
    match = re.fullmatch(
        r"(?:close\s+(?:the\s+)?|(?:(?:กด|คลิก)(?:ที่)?\s*(?:ปุ่ม)?\s*(?:กากบาท)?\s*(?:เพื่อ)?)?ปิด(?:แอป|โปรแกรม|หน้าต่าง)?\s*)(.+?)"
        r"(?:\s*(?:ที่)?(?:ด้าน|มุม)?(?:ขวาบน|บนขวา))?(?:\s*(?:please|ครับ|ค่ะ|หน่อย))?",
        goal.strip(),
        re.I,
    )
    if not match:
        return None
    name = match[1].strip().casefold()
    return name if name in ALIASES else None


def matches_app(hwnd, name):
    if not hwnd or name not in ALIASES:
        return False
    row = apps.app_windows().get(hwnd)
    if not row:
        return False
    path = apps.process_path(apps.window_pid(hwnd))
    if not path or path.casefold() != row[1].casefold():
        return False
    if PureWindowsPath(path).name.casefold() == "applicationframehost.exe":
        return any(
            PureWindowsPath(p).name.casefold() in ALIASES[name]
            for p in apps.window_process_paths(hwnd)
        )
    return PureWindowsPath(path).name.casefold() in ALIASES[name]


def post_close(hwnd):
    # ctypes signatures prevent truncating 64-bit HWNDs.
    api = ctypes.WinDLL("user32", use_last_error=True)
    api.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    api.PostMessageW.restype = wintypes.BOOL
    if not api.PostMessageW(hwnd, 0x0010, 0, 0):
        raise ctypes.WinError(ctypes.get_last_error())


def window_exists(hwnd):
    api = ctypes.WinDLL("user32", use_last_error=True)
    api.IsWindow.argtypes = [wintypes.HWND]
    api.IsWindow.restype = wintypes.BOOL
    return bool(api.IsWindow(hwnd))
