"""A magnet for the hand cursor: near a button, icon or list row the cursor settles on it, so a shaky hand still hits small things.

The spots are the named controls of the window on top, found through UI Automation by `fairy/ar_screen.py` (physical pixels, like
the mouse). Nothing is read from password boxes or Fairy's own windows, nothing is saved or sent. Off unless the user switches it on;
it only ever moves the cursor, it never clicks by itself.
"""

import re

from PySide6.QtCore import QObject, QThread, QTimer, Signal

SWITCH = re.compile(
    r"^\s*(?:ช่วย)?(เปิด|ปิด)\s*(?:โหมด|ระบบ)?\s*แม่เหล็ก(?:มือ|ดึงเป้า|ดึงเข้าเป้า)?\s*(?:หน่อย|ที|ด้วย)?\s*$"
    r"|^\s*(?:turn )?(on|off)\s+(?:the )?(?:hand )?magnet\s*$",
    re.I,
)


def command(text: str) -> bool | None:
    """True to switch the hand magnet on, False to switch it off, None when the words are about something else."""
    found = SWITCH.match(text or "")
    if not found:
        return None
    return (found[1] or found[2]).lower() in ("เปิด", "on")


CATCH = 24  # Pixels around a control that already pull the cursor in
RELEASE = (
    44  # Once held, the cursor lets go only this far outside it (no flicker between neighbours)
)
WIDE = (
    220  # A control wider than this is only aligned in height: the cursor may still slide along it
)
BIGGEST = (700, 160)  # Larger things (panes, pages) are not targets
ROLES = {
    "button", "check box", "radio button", "combo box", "list item", "menu item", "tab item", "hyperlink", "tree item",
}  # fmt: skip
REFRESH_MS = 2000


def spots_from(targets) -> list[tuple[float, float, float, float]]:
    """(left, top, right, bottom) of what is worth landing on."""
    return [
        (t.x, t.y, t.x + t.w, t.y + t.h)
        for t in targets
        if t.role in ROLES and 6 <= t.w <= BIGGEST[0] and 6 <= t.h <= BIGGEST[1]
    ]


class Magnet:
    def __init__(self):
        self.spots: list[tuple[float, float, float, float]] = []
        self.lock = None

    def set_spots(self, spots) -> None:
        self.spots = list(spots)
        if self.lock not in self.spots:
            self.lock = None

    @staticmethod
    def near(spot, x, y, margin) -> bool:
        return (
            spot[0] - margin <= x <= spot[2] + margin and spot[1] - margin <= y <= spot[3] + margin
        )

    @staticmethod
    def centre(spot, x, y) -> tuple[float, float]:
        cx, cy = (spot[0] + spot[2]) / 2, (spot[1] + spot[3]) / 2
        wide = spot[2] - spot[0] > WIDE
        return (min(max(x, spot[0]), spot[2]) if wide else cx), cy

    def snap(self, x: float, y: float) -> tuple[float, float]:
        """The cursor position (physical pixels) after the pull."""
        if self.lock is not None and self.near(self.lock, x, y, RELEASE):
            return self.centre(self.lock, x, y)
        caught = [s for s in self.spots if self.near(s, x, y, CATCH)]
        if not caught:
            self.lock = None
            return x, y
        # The smallest thing under the hand wins (a button inside a toolbar), then the nearest centre
        self.lock = min(
            caught,
            key=lambda s: (
                (s[2] - s[0]) * (s[3] - s[1]),
                (x - (s[0] + s[2]) / 2) ** 2 + (y - (s[1] + s[3]) / 2) ** 2,
            ),
        )
        return self.centre(self.lock, x, y)

    def snap_unit(self, desk, x: float, y: float) -> tuple[float, float]:
        """`snap` for a position as 0..1 of the desktop (what hand actions carry)."""
        if not self.spots or desk.width <= 1 or desk.height <= 1:
            return x, y
        px, py = desk.left + x * (desk.width - 1), desk.top + y * (desk.height - 1)
        sx, sy = self.snap(px, py)
        return (sx - desk.left) / (desk.width - 1), (sy - desk.top) / (desk.height - 1)


class SpotWorker(QThread):
    found = Signal(list)

    def run(self) -> None:
        try:
            from .. import ar_screen, screen_ask

            window, _why = ar_screen.top_window(screen_ask.window_targets())
            spots = spots_from(ar_screen.scan_window(window.handle)) if window is not None else []
        except Exception:  # noqa: BLE001 - a window that cannot be read simply gives no magnet
            spots = []
        self.found.emit(spots)


class MagnetScan(QObject):
    """Looks at the top window every couple of seconds while hand control is on, and hands the spots to the magnet."""

    def __init__(self, magnet: Magnet, parent=None):
        super().__init__(parent)
        self.magnet, self.worker = magnet, None
        self.timer = QTimer(self, interval=REFRESH_MS)
        self.timer.timeout.connect(self.refresh)

    def start(self) -> None:
        self.timer.start()
        self.refresh()

    def stop(self) -> None:
        self.timer.stop()
        self.magnet.set_spots([])

    def refresh(self) -> None:
        if self.worker is not None:
            return  # The last look is still going
        self.worker = SpotWorker(self)
        self.worker.found.connect(self.take)
        self.worker.start()

    def take(self, spots) -> None:
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.wait()
            worker.deleteLater()
        if self.timer.isActive():  # A look that ends after the stop is dropped
            self.magnet.set_spots(spots)
