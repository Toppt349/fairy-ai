"""Which way of pressing a control works in which app, kept only on this PC.

Fairy first presses a control through UI Automation (no mouse) and falls back to the mouse. If, in one app, the first
way has failed twice for a control and never worked, the next job goes straight to the mouse; a failure older than
30 days is forgotten, so an updated app is tried again. Only the app, the control's role and name, the way and a time
are kept: no text and nothing from the screen, and controls with private-looking names are not kept.
"""

import re

SKIP_AFTER = 2
FORGET_DAYS = 30
NAME_MAX = 60
PRIVATE = re.compile(r"password|passcode|pin\b|cvv|card number|รหัส|บัตร|พาสเวิร์ด", re.I)


def app_of(window: str) -> str:
    """The program's name: the last part of a title such as "notes.txt - Notepad"."""
    return window.rsplit(" - ", 1)[-1].strip()[:40]


def worth_keeping(name: str) -> bool:
    return 0 < len(name) <= NAME_MAX and not PRIVATE.search(name)


class Routes:
    def __init__(self, rows=(), now: float | None = None):
        import time

        self.now = time.time() if now is None else now
        self.rows = {(r[0], r[1], r[2], r[3]): (r[4], r[5], r[7]) for r in rows}

    def skip(self, app: str, role: str, name: str, route: str = "uia") -> bool:
        ok, fail, at = self.rows.get((app, role, name, route), (0, 0, 0))
        return ok == 0 and fail >= SKIP_AFTER and self.now - at <= FORGET_DAYS * 86400
