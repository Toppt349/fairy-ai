"""From a stream of detections to deliberate gestures: names, stability, cooldown, waving and body poses.

A recogniser says what a hand looks like in one picture. A person who is just moving a hand around will pass through
many such shapes, so nothing here fires on a single picture: a gesture must be seen with enough confidence for several
looks in a row (stable), and once it has fired it cannot fire again for a while (cooldown). Whether a gesture is allowed
to *do* anything is decided elsewhere; this module only says what is being shown.
"""

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic

GESTURE_NAMES = {
    "Open_Palm": "ฝ่ามือเปิด",
    "Closed_Fist": "กำหมัด",
    "Pointing_Up": "ชี้ขึ้น",
    "Thumb_Up": "ยกนิ้วโป้ง",
    "Thumb_Down": "นิ้วโป้งลง",
    "Victory": "ชูสองนิ้ว (✌)",
    "ILoveYou": "ILoveYou",
    "Wave": "โบกมือ",
    "Pinch": "จีบนิ้ว",
}
NO_GESTURE = {"None", "", None}


def gesture_name(label) -> str:
    return GESTURE_NAMES.get(label, label or "")


@dataclass(frozen=True)
class GestureEvent:
    hand: str
    gesture: str
    time: float


class GestureFilter:
    """Turns per-picture labels into stable gestures and, from them, single events.

    - `min_frames`: how many looks in a row must agree (and reach `min_score`) before a gesture is stable.
    - `release_frames`: how many different looks in a row end a stable gesture (so one odd picture does not).
    - `cooldown`: seconds before the same gesture on the same hand can raise another event.
    """

    def __init__(
        self,
        min_frames=4,
        min_score=0.6,
        release_frames=3,
        cooldown=1.5,
        clock: Callable = monotonic,
    ):
        self.min_frames, self.min_score, self.release_frames, self.cooldown = (
            min_frames,
            min_score,
            release_frames,
            cooldown,
        )
        self.clock = clock
        self.tracks: dict[str, dict] = {}
        self.fired: dict[tuple[str, str], float] = {}

    def stable(self, hand: str):
        track = self.tracks.get(hand)
        return track["stable"] if track else None

    def update(
        self, looks: dict[str, tuple[str | None, float]], now: float | None = None
    ) -> list[GestureEvent]:
        """`looks` maps a hand to (label, score) for this picture; hands not in it have gone. Returns new events."""
        now = self.clock() if now is None else now
        events = []
        for hand in list(self.tracks):
            if hand not in looks:
                del self.tracks[hand]  # The hand left the picture
        for hand, (label, score) in looks.items():
            track = self.tracks.setdefault(
                hand, {"candidate": None, "count": 0, "stable": None, "other": 0}
            )
            usable = label if (label not in NO_GESTURE and score >= self.min_score) else None
            if usable is not None and usable == track["candidate"]:
                track["count"] += 1
            else:
                track["candidate"], track["count"] = usable, 1 if usable is not None else 0
            if (
                usable is not None
                and track["count"] >= self.min_frames
                and track["stable"] != usable
            ):
                track["stable"], track["other"] = usable, 0
                last = self.fired.get((hand, usable))
                if last is None or now - last >= self.cooldown:
                    self.fired[(hand, usable)] = now
                    events.append(GestureEvent(hand, usable, now))
            elif track["stable"] is not None and usable != track["stable"]:
                track["other"] += 1
                if track["other"] >= self.release_frames:
                    track["stable"], track["other"] = None, 0
            elif usable == track["stable"]:
                track["other"] = 0
        return events


class WaveDetector:
    """A wave is an open hand moving from side to side: enough turns of direction, wide enough, in a short time."""

    def __init__(self, window=1.6, amplitude=0.06, turns=3, cooldown=2.0):
        self.window, self.amplitude, self.turns, self.cooldown = window, amplitude, turns, cooldown
        self.track: list[tuple[float, float]] = []
        self.last_wave = -1e9

    def reset(self) -> None:
        self.track = []

    def update(self, x: float, now: float, open_palm: bool) -> bool:
        if not open_palm:
            self.reset()
            return False
        self.track.append((now, x))
        self.track = [(t, v) for t, v in self.track if now - t <= self.window]
        if now - self.last_wave < self.cooldown or len(self.track) < 6:
            return False
        reversals, direction, anchor = 0, 0, self.track[0][1]
        for _, value in self.track[1:]:
            step = value - anchor
            if abs(step) >= self.amplitude:
                new = 1 if step > 0 else -1
                if direction and new != direction:
                    reversals += 1
                direction, anchor = new, value
        if reversals >= self.turns:
            self.last_wave = now
            self.reset()
            return True
        return False


@dataclass(frozen=True)
class PoseState:
    raised: int  # How many arms are held up (0, 1 or 2)
    seen: bool


def arms_raised(points, minimum_visibility: float = 0.5, margin: float = 0.04) -> PoseState:
    """How many wrists are above their shoulders, from MediaPipe pose points (x, y, visibility).

    Left and right are not named: the pose model's sides swap on a mirrored picture, so only the count is reported.
    """
    if len(points) < 17:
        return PoseState(0, False)
    raised, seen = 0, False
    for shoulder, wrist in ((11, 15), (12, 16)):
        s, w = points[shoulder], points[wrist]
        if min(s[2], w[2]) < minimum_visibility:
            continue
        seen = True
        if w[1] < s[1] - margin:
            raised += 1
    return PoseState(raised, seen)


class PoseFilter:
    """The same idea for a body pose: a change counts only after it has held for several looks in a row."""

    def __init__(self, min_frames=4):
        self.min_frames = min_frames
        self.candidate, self.count, self.stable = 0, 0, 0

    def update(self, raised: int) -> int:
        if raised == self.candidate:
            self.count += 1
        else:
            self.candidate, self.count = raised, 1
        if raised != self.stable and self.count >= self.min_frames:
            self.stable = raised
        return self.stable
