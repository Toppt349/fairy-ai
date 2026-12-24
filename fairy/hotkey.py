"""A short global key that stops Fairy's screen control, wherever the focus is."""

import ctypes
import re
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter

CHOICES = ("Ctrl+Alt+X", "Ctrl+Shift+X", "Ctrl+Alt+S", "Ctrl+Alt+Space", "Ctrl+Alt+Esc", "Ctrl+Shift+Space")
DEFAULT = CHOICES[0]
SCREEN_CHOICES = ("Ctrl+Alt+S", "Ctrl+Alt+A", "Ctrl+Alt+F9", "Ctrl+Alt+Space")
SCREEN_DEFAULT = SCREEN_CHOICES[0]
QUICK_CHOICES = ("Ctrl+Alt+Q", "Ctrl+Alt+W", "Ctrl+Alt+F8")
QUICK_DEFAULT = QUICK_CHOICES[0]
MODIFIERS = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "win": 0x8}
NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
HOTKEY_ID = 0x46414952  # "FAIR"
SCREEN_ID = 0x46414953
QUICK_ID = 0x46414954
NAMED = {
    "space": 0x20,
    "esc": 0x1B,
    "escape": 0x1B,
    "pause": 0x13,
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
}


def parse(spec):
    """(modifiers, virtual key) for a spec such as "Ctrl+Alt+X", or None when it is not usable."""
    parts = [part.strip().casefold() for part in re.split(r"\s*\+\s*", spec or "") if part.strip()]
    if len(parts) < 2 or any(part not in MODIFIERS for part in parts[:-1]):
        return None
    key, modifiers = parts[-1], 0
    for part in parts[:-1]:
        modifiers |= MODIFIERS[part]
    if key in NAMED:
        return modifiers, NAMED[key]
    if len(key) == 1 and key.isalnum() and key.isascii():
        return modifiers, ord(key.upper())
    return None


def label(spec):
    """The key as shown on screen, for example "Ctrl + Alt + X"."""
    return " + ".join(part.strip().capitalize() for part in spec.split("+"))


class StopHotkey(QAbstractNativeEventFilter):
    """Registers one global hotkey and calls back on the Qt thread when it is pressed."""

    def __init__(self, callback, ident=HOTKEY_ID):
        super().__init__()
        self.callback = callback
        self.ident = ident
        self.spec = ""

    def register(self, spec):
        """True when the key is now active. False if it is unusable or taken by another app."""
        self.unregister()
        parsed = parse(spec)
        if parsed is None or not ctypes.windll.user32.RegisterHotKey(
            None, self.ident, parsed[0] | NOREPEAT, parsed[1]
        ):
            return False
        self.spec = spec
        return True

    def unregister(self):
        if self.spec:
            ctypes.windll.user32.UnregisterHotKey(None, self.ident)
            self.spec = ""

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == self.ident:
                self.callback()
                return True, 0
        return False, 0
