"""Request the Windows 11 desktop material when available."""

import ctypes
import sys
from ctypes import wintypes


def apply_backdrop(window):
    if sys.getwindowsversion().build < 22621:
        return
    # DWMWA_SYSTEMBACKDROP_TYPE: NONE (1) or TRANSIENTWINDOW (3).
    material = ctypes.c_int(3 if window.quality == "Premium" else 1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(
        wintypes.HWND(int(window.winId())), 38, ctypes.byref(material), ctypes.sizeof(material)
    )
