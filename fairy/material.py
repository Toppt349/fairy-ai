"""Request the Windows 11 desktop material when available."""

import ctypes
import sys
from ctypes import wintypes


def _colorref(color):
    color = color.lstrip("#")
    red, green, blue = (int(color[index : index + 2], 16) for index in (0, 2, 4))
    return red | green << 8 | blue << 16


def style_titlebar(window, colors):
    """Match a native dialog caption to the Fairy palette on Windows 11."""
    if sys.platform != "win32" or sys.getwindowsversion().build < 22000:
        return
    hwnd = wintypes.HWND(int(window.winId()))
    shell = colors.shell.lstrip("#")
    dark = sum(int(shell[index : index + 2], 16) for index in (0, 2, 4)) < 384
    for attribute, value in (
        (20, int(dark)),  # DWMWA_USE_IMMERSIVE_DARK_MODE
        (34, _colorref(colors.line)),  # DWMWA_BORDER_COLOR
        (35, _colorref(colors.shell)),  # DWMWA_CAPTION_COLOR
        (36, _colorref(colors.text)),  # DWMWA_TEXT_COLOR
    ):
        setting = ctypes.c_int(value)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, attribute, ctypes.byref(setting), ctypes.sizeof(setting)
        )


def apply_backdrop(window):
    if sys.getwindowsversion().build < 22621:
        return
    # DWMWA_SYSTEMBACKDROP_TYPE: NONE (1) or TRANSIENTWINDOW (3). The acrylic fills the whole rectangle, which would show
    # square corners behind the window's own rounded ones, so it is used only where the corners are square anyway.
    square = window.isMaximized() or window.isFullScreen()
    material = ctypes.c_int(3 if window.quality == "Premium" and square else 1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(
        wintypes.HWND(int(window.winId())), 38, ctypes.byref(material), ctypes.sizeof(material)
    )
