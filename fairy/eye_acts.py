"""The eye's bigger moments: dozing off and waking, a glitch on an error, a sway to music and a squash on landing.

No Qt here: time and events become a `Body`, which `AnimatedEye` draws on top of its everyday `Pose` (see eye_life.py).
"""

from dataclasses import dataclass
from math import pi, sin
from random import Random

from .eye_life import ease
from .spring import Spring

DROWSY = 20.0  # Seconds of nodding off before she is asleep
WAKING = 0.6  # Seconds the lid takes to open again
SWAY_PERIOD = 1.9  # One sway of the music, in seconds (a gentle, fixed tempo: no beat is listened for)
TILT_MOST = 6.0  # Degrees
GLITCH = ((0.15, 1.0), (0.22, 0.2), (0.42, None))  # (until, value); None fades the last 0.2 s from 0.8 to 0


def snap(value: float) -> float:
    return 0.0 if abs(value) < 0.002 else value


@dataclass(frozen=True)
class Body:
    lid: float = 0.0  # Extra eyelid on top of the blink: 0 open, 1 shut
    glitch: float = 0.0  # 0 to 1
    squash: tuple[float, float] = (1.0, 1.0)  # Width and height factors
    sway: float = 0.0  # -1 to 1 sideways
    tilt: float = 0.0  # Degrees
    smile: float = 0.0  # The lower lid comes up, 0 to 1
    glint: bool = True  # Off while the glint is out of the eye (idle_acts.py)

    @property
    def rest(self) -> bool:
        return self == Body()


class Acts:
    def __init__(self, sleep_after: float = 300.0, rng: Random | None = None):
        self.sleep_after = sleep_after
        self.rng = rng or Random()
        self.state = "awake"  # awake, drowsy, asleep or waking
        self.last = None
        self.lid = 0.0
        self.music = 0.0  # How much of the sway is showing, 0 to 1
        self.period = SWAY_PERIOD  # Seconds per sway, eased towards twice the beat of the music
        self.phase = 0.0
        self.woke_at = None
        self.glitch_at = None
        self.pop = Spring(520, 14, tolerance=0.0015)  # Height squash: negative squashes, positive stretches

    def poke(self, kind: str, now: float) -> None:
        """Real events: "error" glitches, "land" and "toss" squash, "wake" gives a small lift."""
        if kind == "error":
            self.glitch_at = now
        elif kind == "land":
            self.pop.velocity -= 4.4
        elif kind == "toss":
            self.pop.velocity += 1.6
        elif kind == "beat":
            self.pop.velocity += 0.9
        elif kind == "wake":
            self.pop.velocity += 1.4

    def decide(self, now: float, idle: float, busy: bool) -> str:
        if busy or idle < self.sleep_after - DROWSY:
            if self.state in ("drowsy", "asleep"):
                self.woke_at = now
                self.pop.velocity += 1.4
                return "waking"
            if self.state == "waking" and now - self.woke_at < WAKING:
                return "waking"
            return "awake"
        return "asleep" if idle >= self.sleep_after else "drowsy"

    def glitching(self, now: float) -> float:
        if self.glitch_at is None:
            return 0.0
        age = now - self.glitch_at
        for until, value in GLITCH:
            if age < until:
                if value is None:
                    return 0.8 * (1 - (age - 0.22) / 0.2)
                return value
        self.glitch_at = None
        return 0.0

    def step(
        self, now: float, idle_seconds: float, playing: bool, busy: bool, tempo: float | None = None
    ) -> Body:
        # A long gap (hidden, asleep) is one ordinary frame, not a replay of what was missed.
        seconds = 0.0 if self.last is None else max(0.0, min(0.1, now - self.last))
        self.last = now
        self.state = self.decide(now, idle_seconds, busy)
        goal = {"asleep": 0.88, "drowsy": 0.35}.get(self.state, 0.0)
        self.lid = snap(ease(self.lid, goal, seconds, 2.2 if goal else 5.5))
        self.music = snap(ease(self.music, 1.0 if playing and self.state == "awake" else 0.0, seconds, 2.0))
        self.pop.advance(seconds)
        goal_period = min(3.2, max(1.0, 2 * tempo)) if tempo else SWAY_PERIOD  # One side to the other per beat
        self.period = ease(self.period, goal_period, seconds, 1.5)
        self.phase += seconds * 2 * pi / self.period  # Adding up keeps the sway smooth when the tempo changes
        swing = sin(self.phase)
        tilt = TILT_MOST * sin(self.phase / 2) * self.music
        push = self.pop.value
        return Body(
            lid=self.lid,
            glitch=self.glitching(now),
            squash=(snap(1 - 0.5 * push) if push else 1.0, snap(1 + push) if push else 1.0),
            sway=snap(swing * self.music),
            tilt=snap(tilt),
        )
