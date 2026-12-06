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
TRAITS = ("warmth", "playfulness", "curiosity", "directness")
TRAIT_STEP, TRAIT_RANGE = 0.0005, (0.2, 0.8)  # A trait moves very slowly and never to an extreme
DRIVES = ("social", "curious", "helpful")
DRIVE_HALF = 6 * 3600  # Seconds for curiosity and the wish to help to fade by half
SOCIAL_PER_HOUR = 0.1  # Wanting company rises while the user is away; it never makes her sad
NUDGE_AT = (
    0.6  # A drive this high may start a message of her own (only if the user switched that on)
)
QUESTION = re.compile(r"[?？]|ไหม|หรือเปล่า|ยังไง|อะไร|ทำไม|เมื่อไร|ที่ไหน|\bwhy\b|\bhow\b|\bwhat\b", re.I)
LAUGH = re.compile(
    r"555|ฮ่า|ขำ|\bhaha|\blol\b", re.I
)  # The user enjoyed a joke: she may joke a little more
BLUNT = re.compile(r"ตรง ๆ|ตรงๆ|สั้น ๆ|สั้นๆ|กระชับ|ตรงประเด็น|\bbrief|\bshort\b|\bto the point", re.I)
THANKS = re.compile(r"ขอบคุณ|ขอบใจ|\bthanks?\b|thank you", re.I)
PRAISE = re.compile(r"เก่ง|ฉลาด|สุดยอด|เยี่ยม|น่ารัก|\bgood job\b|well done|\bawesome\b", re.I)
NOT_PRAISE = re.compile(r"ไม่(?:เก่ง|ฉลาด|เยี่ยม|น่ารัก)")


def clamp_trait(value) -> float:
    return min(TRAIT_RANGE[1], max(TRAIT_RANGE[0], float(value)))


def unit_value(value) -> float:
    return min(1.0, max(0.0, float(value)))


@dataclass(frozen=True)
class Feeling:
    energy: float
    cheer: float
    closeness: float
    focus: float
    social: float = 0.0
    curious: float = 0.0
    helpful: float = 0.0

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
            # Older files have no traits or drives; they start from the middle
            for name in TRAITS:
                self.traits[name] = clamp_trait(data.get("traits", {}).get(name, 0.5))
            self.curious = unit_value(data.get("curious", 0.0))
            self.helpful = unit_value(data.get("helpful", 0.0))
            self.heard_at = (
                datetime.fromisoformat(data["heard_at"]) if data.get("heard_at") else None
            )
        except (AttributeError, OSError, ValueError, TypeError, KeyError):
            self.reset(save=False)

    def reset(self, save: bool = True) -> None:
        self.cheer, self.focus, self.closeness = BASE_CHEER, BASE_FOCUS, 0.0
        self.at: datetime | None = None
        self.reasons: list[tuple[str, str]] = []
        self.traits = dict.fromkeys(TRAITS, 0.5)
        self.curious = self.helpful = 0.0
        self.heard_at: datetime | None = None  # When the user last wrote, for the wish for company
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
            "traits": self.traits,
            "curious": self.curious,
            "helpful": self.helpful,
            "heard_at": self.heard_at.isoformat() if self.heard_at else "",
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
        curious, helpful = self.drives_at(now)
        return Feeling(
            energy_at(now.hour), cheer, self.closeness, focus, self.social(now), curious, helpful
        )

    def drives_at(self, now: datetime) -> tuple[float, float]:
        """(curious, helpful) after fading for the time since the last change; they settle back to nothing."""
        seconds = max(0.0, (now - self.at).total_seconds()) if self.at else 0.0
        fade = 0.5 ** (seconds / DRIVE_HALF)
        return self.curious * fade, self.helpful * fade

    def social(self, now: datetime) -> float:
        """The wish for company: grows while the user is away (a day at most), and is gone after they talk."""
        if self.heard_at is None:
            return 0.0
        hours = max(0.0, (now - self.heard_at).total_seconds()) / 3600
        return min(1.0, SOCIAL_PER_HOUR * min(hours, 10.0))

    def grow(self, trait: str, amount: float = TRAIT_STEP) -> None:
        self.traits[trait] = clamp_trait(self.traits[trait] + amount)

    @property
    def playful_factor(self) -> float:
        """0.7 .. 1.3: how much more or less often her own lines come."""
        return 0.7 + 0.6 * self.traits["playfulness"]

    def change(self, now: datetime, why: str = "", cheer: float = 0.0, focus: float | None = None):
        self.cheer, self.focus = self.settled(now)
        self.curious, self.helpful = self.drives_at(now)
        if cheer > 0:
            cheer *= 0.7 + 0.6 * self.traits["warmth"]  # A warmer nature is cheered a little more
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
        self.heard_at = now
        if PRAISE.search(prompt) and not NOT_PRAISE.search(prompt):
            self.grow("warmth")
            self.change(now, "คุณชม", cheer=0.18)
        elif THANKS.search(prompt):
            self.grow("warmth")
            self.change(now, "คุณขอบคุณ", cheer=0.12)
        else:
            self.change(now)
        # After change(), which fades the drives up to now
        if QUESTION.search(prompt):
            self.curious = min(1.0, self.curious + 0.04 * (0.5 + self.traits["curiosity"]))
            self.grow("curiosity")
        if LAUGH.search(prompt):
            self.grow("playfulness")
        if BLUNT.search(prompt):
            self.grow("directness")
        self.save()

    def finished(self, worked: bool, now: datetime) -> None:
        if worked:
            self.change(now, "งานสำเร็จ", cheer=0.05)
        else:
            self.change(now, "งานไม่สำเร็จ", cheer=-0.08)
        self.helpful = min(1.0, max(0.0, self.helpful + (-0.2 if worked else 0.25)))
        self.save()

    def working(self, now: datetime) -> None:
        self.change(now, "กำลังทำงานให้", focus=0.9)

    def initiative(
        self, now: datetime, last: datetime | None, cooldown_hours: float = 4.0
    ) -> str | None:
        """Which wish, if any, may start a short message of her own now: "social", "helpful" or "curious".

        Only a caller that was told by the user to allow it asks; a recent message of her own or a recent
        message from the user (they are busy) keeps her quiet.
        """
        if last is not None and (now - last).total_seconds() < cooldown_hours * 3600:
            return None
        if self.heard_at is not None and (now - self.heard_at).total_seconds() < 600:
            return None
        feeling = self.feel(now)
        ranked = sorted(
            (
                ("social", feeling.social),
                ("helpful", feeling.helpful),
                ("curious", feeling.curious),
            ),
            key=lambda pair: -pair[1],
        )
        name, value = ranked[0]
        return name if value >= NUDGE_AT else None
