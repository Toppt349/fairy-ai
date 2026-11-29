"""Fairy's simulated feelings. No Qt and no model: rules turn what happens into a few numbers.

They only colour how she looks and when she adds a line of her own. They never fall low because of the
user or while the user is away, and they change nothing about permissions or answers.
"""

import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

BASE_CHEER, BASE_FOCUS = 0.6, 0.0
FLOOR = 0.35  # Cheer never drops below this
CHEER_HALF, FOCUS_HALF = 40 * 60, 6 * 60  # Seconds to go half the way back
KEPT_REASONS = 8
THANKS = re.compile(r"ขอบคุณ|ขอบใจ|\bthanks?\b|thank you", re.I)
PRAISE = re.compile(r"เก่ง|ฉลาด|สุดยอด|เยี่ยม|น่ารัก|\bgood job\b|well done|\bawesome\b", re.I)
NOT_PRAISE = re.compile(r"ไม่(?:เก่ง|ฉลาด|เยี่ยม|น่ารัก)")


@dataclass(frozen=True)
class Feeling:
    energy: float
    cheer: float
    closeness: float
    focus: float

    @property
    def mood(self) -> str:
        """sleepy, focused, happy or calm."""
        if self.focus > 0.5:
            return "focused"
        if self.energy < 0.4:
            return "sleepy"
        return "happy" if self.cheer > 0.72 else "calm"


def energy_at(hour: int) -> float:
    if 6 <= hour < 9:
        return 0.7
    if 9 <= hour < 18:
        return 0.85
    if 18 <= hour < 23:
        return 0.6
    return 0.35 if hour in (23, 0, 1) else 0.2


class Mind:
    def __init__(self, file: Path | None) -> None:
        self.file = file
        self.reset(save=False)
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
            self.cheer, self.focus, self.closeness = (
                min(1.0, max(0.0, float(data[name]))) for name in ("cheer", "focus", "closeness")
            )
            self.at = datetime.fromisoformat(data["at"]) if data["at"] else None
            self.reasons = [(str(a), str(b)) for a, b in data["reasons"]][-KEPT_REASONS:]
        except (AttributeError, OSError, ValueError, TypeError, KeyError):
            self.reset(save=False)

    def reset(self, save: bool = True) -> None:
        self.cheer, self.focus, self.closeness = BASE_CHEER, BASE_FOCUS, 0.0
        self.at: datetime | None = None
        self.reasons: list[tuple[str, str]] = []
        if save:
            self.save()

    def save(self) -> None:
        if self.file is None:
            return
        data = {
            "cheer": self.cheer,
            "focus": self.focus,
            "closeness": self.closeness,
            "at": self.at.isoformat() if self.at else "",
            "reasons": self.reasons,
        }
        try:
            self.file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass  # Feelings are not worth an error

    def settled(self, now: datetime) -> tuple[float, float]:
        """(cheer, focus) after drifting back for the time that has passed."""
        seconds = max(0.0, (now - self.at).total_seconds()) if self.at else 0.0
        return (
            BASE_CHEER + (self.cheer - BASE_CHEER) * 0.5 ** (seconds / CHEER_HALF),
            BASE_FOCUS + (self.focus - BASE_FOCUS) * 0.5 ** (seconds / FOCUS_HALF),
        )

    def feel(self, now: datetime) -> Feeling:
        cheer, focus = self.settled(now)
        return Feeling(energy_at(now.hour), cheer, self.closeness, focus)

    def change(self, now: datetime, why: str = "", cheer: float = 0.0, focus: float | None = None):
        self.cheer, self.focus = self.settled(now)
        self.cheer = min(1.0, max(FLOOR, self.cheer + cheer))
        if focus is not None:
            self.focus = focus
        self.at = now
        if why:
            self.reasons = [*self.reasons, (f"{now:%H:%M}", why)][-KEPT_REASONS:]
        self.save()

    def heard(self, prompt: str, now: datetime) -> None:
        """A message from the user: talking together makes her more familiar; kind words cheer her."""
        self.closeness = min(1.0, self.closeness + 0.004)
        if PRAISE.search(prompt) and not NOT_PRAISE.search(prompt):
            self.change(now, "คุณชม", cheer=0.18)
        elif THANKS.search(prompt):
            self.change(now, "คุณขอบคุณ", cheer=0.12)
        else:
            self.change(now)

    def finished(self, worked: bool, now: datetime) -> None:
        if worked:
            self.change(now, "งานสำเร็จ", cheer=0.05)
        else:
            self.change(now, "งานไม่สำเร็จ", cheer=-0.08)

    def working(self, now: datetime) -> None:
        self.change(now, "กำลังทำงานให้", focus=0.9)
