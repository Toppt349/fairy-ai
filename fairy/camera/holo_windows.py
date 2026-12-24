"""Real program windows for the hologram: find one by words, take its picture, press a named button in it.

Pictures come from `screen_ask.grab_window` (only the window asked for, never the desktop, never Fairy's own) in a thread per card.
A press goes through UI Automation `Invoke`, never through the real mouse, and never on a control whose name looks risky or secret.
"""

import ctypes
import threading
from ctypes import wintypes

from PySide6.QtCore import QThread, Signal

from ..agent import RISKY, SECRET
from ..ar_screen import THRESHOLD, Target, clean_name, score, squash

SHOT_SECONDS = 1.5
MAX_CARDS = 4
GONE_SECONDS = 4.0
TAP_SECONDS = 0.4  # A pinch or click shorter than this, that did not travel, is a tap
TAP_PIXELS = 14


LIVE: set = (
    set()
)  # Threads still running: kept alive until they end, even if the view that asked is gone
LIVE_LOCK = threading.Lock()


def _release_live(worker) -> None:
    with LIVE_LOCK:
        LIVE.discard(worker)


def start(worker) -> None:
    """Run a worker that has no parent, so closing the hologram never destroys a thread that is still working."""
    with LIVE_LOCK:
        LIVE.add(worker)
    worker.finished.connect(lambda: _release_live(worker))
    worker.start()


def find_window(query: str, windows, skip=()):
    """The window whose title best matches the words (a program name works: "Chrome"), or None."""
    name = squash(clean_name(query))
    best, chosen = THRESHOLD, None
    for window in windows:
        title = clean_name(window.title)
        if not title or title.startswith("Fairy") or SECRET.search(title) or window.handle in skip:
            continue
        value = score(name, Target(0, 0, 1, 1, title, "window"), "") if name else 0.5
        if value > best or (chosen is None and not name):
            best, chosen = value, window
    return chosen


def window_rect(handle: int):
    """(left, top, right, bottom) in physical pixels, or None."""
    rect = wintypes.RECT()
    user32 = ctypes.windll.user32
    user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    if not user32.GetWindowRect(handle, ctypes.byref(rect)):
        return None
    return rect.left, rect.top, rect.right, rect.bottom


class ShotWorker(QThread):
    done = Signal(object, object)  # (QImage | None, rect | None)

    def __init__(self, target, parent=None):
        super().__init__(parent)
        self.target = target

    def run(self) -> None:
        from .. import screen_ask

        try:
            image = screen_ask.grab_window(self.target)
            rect = window_rect(self.target.handle) if image is not None else None
        except Exception:  # noqa: BLE001 - a window that cannot be painted is simply "gone"
            image = rect = None
        self.done.emit(image, rect)


def smallest_at(controls, x: float, y: float):
    """Of (control, left, top, right, bottom) rows, the smallest one that holds the point."""
    inside = [c for c in controls if c[1] <= x <= c[3] and c[2] <= y <= c[4]]
    return min(inside, key=lambda c: (c[3] - c[1]) * (c[4] - c[2]), default=None)


def controls_of(handle: int, library, limit: int = 600):
    rows = []
    root = library.ControlFromHandle(handle)

    def walk(control, depth):
        if len(rows) >= limit or depth > 30:
            return
        for child in control.GetChildren():
            if len(rows) >= limit:
                return
            if getattr(child, "IsOffscreen", False) or getattr(child, "IsPassword", False):
                continue
            box = child.BoundingRectangle
            if box.right > box.left and box.bottom > box.top:
                rows.append((child, box.left, box.top, box.right, box.bottom))
            walk(child, depth + 1)

    walk(root, 0)
    return rows


def press(control) -> bool:
    """Invoke, select or toggle: the pattern a button, list item or check box has. False when it has none."""
    for pattern, action in (
        ("GetInvokePattern", "Invoke"),
        ("GetSelectionItemPattern", "Select"),
        ("GetTogglePattern", "Toggle"),
    ):
        found = getattr(control, pattern, None)
        found = found() if found else None
        if found is not None:
            getattr(found, action)()
            return True
    return False


def invoke_at(handle: int, x: float, y: float, library, rows=None) -> str:
    """Press the named control at a physical screen point: "ok", "risky" (left for the user), "none" or "failed"."""
    rows = rows if rows is not None else controls_of(handle, library)
    named = [r for r in rows if clean_name(getattr(r[0], "Name", ""))]
    found = smallest_at(named, x, y)
    if found is None:
        return "none"
    name = clean_name(found[0].Name)
    if RISKY.search(name) or SECRET.search(name):
        return "risky"
    try:
        return "ok" if press(found[0]) else "none"
    except Exception:  # noqa: BLE001 - a control that refuses is reported, not retried
        return "failed"


class InvokeWorker(QThread):
    done = Signal(str)

    def __init__(self, handle: int, x: float, y: float, parent=None):
        super().__init__(parent)
        self.handle, self.x, self.y = handle, x, y

    def run(self) -> None:
        try:
            import uiautomation as auto

            with auto.UIAutomationInitializerInThread():
                result = invoke_at(self.handle, self.x, self.y, auto)
        except Exception:  # noqa: BLE001
            result = "failed"
        self.done.emit(result)
