"""How the eye behaves from moment to moment. No Qt here: it turns time and a state into a pose."""

from dataclasses import dataclass
from math import cos, exp, pi, sin
from random import Random

BLINK = 0.22  # Seconds: closes quickly, opens a little slower
CLOSING = 0.08


@dataclass(frozen=True)
class Pose:
    dx: float = 0.0  # Where it looks, -1 to 1
    dy: float = 0.0
    lag_x: float = 0.0  # The small orb follows a moment later
    lag_y: float = 0.0
    breath: float = 0.0  # -1 to 1
    blink: float = 0.0  # 0 open, 1 closed
    turn: float = 0.0  # Degrees the inner rings are turned
    orbit: float = 0.0  # Degrees the orb has travelled round
    pulse: float = 0.0  # 0 to 1, with a voice


def ease(current: float, target: float, seconds: float, rate: float) -> float:
    return target + (current - target) * exp(-rate * seconds)


class Life:
    def __init__(self, rng: Random | None = None):
        self.rng = rng or Random()
        self.last = None
        self.look = (0.0, 0.0)  # Where the next glance goes
        self.x = self.y = self.lag_x = self.lag_y = 0.0
        self.turn = self.orbit = self.pulse = 0.0
        self.glance_at = self.blink_at = None
        self.blinking = None

    def step(
        self, now: float, mode: str = "idle", level: float = 0.0, feeling: str = "calm"
    ) -> Pose:
        """mode: idle, listening, thinking, working or speaking. level: loudness heard, 0 to 1.
        feeling: calm, happy, sleepy or focused; it only shows while idle."""
        # A long gap (hidden, asleep) is one ordinary frame, not a replay of what was missed.
        seconds = 0.0 if self.last is None else max(0.0, min(0.1, now - self.last))
        if self.glance_at is None or self.last is None or now - self.last > 1:
            self.glance_at = now + self.rng.uniform(0.6, 2.0)
            self.blink_at = now + self.rng.uniform(1.0, 3.5)
            self.blinking = None
        self.last = now
        if now >= self.glance_at:
            self.glance(now, mode, feeling)
        self.x = ease(self.x, self.look[0], seconds, 22)  # A quick jump, then rest
        self.y = ease(self.y, self.look[1], seconds, 22)
        self.lag_x = ease(self.lag_x, self.x, seconds, 7)
        self.lag_y = ease(self.lag_y, self.y, seconds, 7)
        if mode == "thinking":
            turn = 7 * sin(now * 1.1)
        elif mode == "working":
            turn = 4 * sin(now * 2.3)
        else:
            turn = 1.2 * sin(now * 0.37)
        self.turn = ease(self.turn, turn, seconds, 6)
        if mode in ("thinking", "working"):
            speed = (150 + 90 * sin(now * 1.7)) * (-1 if mode == "working" else 1)
            self.orbit = (self.orbit + speed * seconds) % 360
        else:  # Home by the shorter way round
            away = (self.orbit + 180) % 360 - 180
            home = ease(away, 0.0, seconds, 4)
            self.orbit = (away + max(-360 * seconds, min(360 * seconds, home - away))) % 360
        if mode == "listening":
            pulse = max(0.0, min(1.0, level))
        elif mode == "speaking":
            pulse = 0.6 * abs(sin(now * 7.3)) + 0.4 * abs(sin(now * 12.1 + 1))
        else:
            pulse = 0.0
        self.pulse = ease(self.pulse, pulse, seconds, 18)
        return Pose(
            self.x,
            self.y,
            self.lag_x,
            self.lag_y,
            sin(now * 2 * pi / 4.6),
            max(self.eyelid(now), 0.32 if feeling == "sleepy" and mode == "idle" else 0.0),
            self.turn,
            self.orbit,
            self.pulse,
        )

    def glance(self, now: float, mode: str, feeling: str = "calm"):
        rng = self.rng
        if mode == "thinking":  # Up and to a side, as if looking something up
            self.look = (rng.choice((-1, 1)) * rng.uniform(0.35, 0.7), -rng.uniform(0.25, 0.6))
            wait = rng.uniform(0.9, 2.2)
        elif mode in ("listening", "speaking"):  # Attention stays on the user
            self.look = (rng.uniform(-0.15, 0.15), rng.uniform(-0.1, 0.1))
            wait = rng.uniform(1.2, 3.0)
        elif mode == "working":
            self.look = (rng.uniform(-0.7, 0.7), rng.uniform(-0.2, 0.35))
            wait = rng.uniform(0.4, 1.1)
        else:
            away = rng.random() < 0.55
            reach = rng.uniform(0.35, 0.8) if away else rng.uniform(0.0, 0.12)
            angle = rng.uniform(0, 2 * pi)
            self.look = (reach * cos(angle), 0.6 * reach * sin(angle))
            wait = rng.uniform(1.1, 4.2)
            narrower = {"focused": 0.35, "sleepy": 0.5}.get(feeling, 1.0)
            self.look = (self.look[0] * narrower, self.look[1] * narrower)
            wait *= {"sleepy": 1.6, "happy": 0.7}.get(feeling, 1.0)
        self.glance_at = now + wait

    def eyelid(self, now: float) -> float:
        if self.blinking is None and now >= self.blink_at:
            self.blinking = now
            twice = self.rng.random() < 0.18
            self.blink_at = now + (BLINK + 0.12 if twice else self.rng.uniform(2.4, 6.8))
        if self.blinking is None:
            return 0.0
        age = now - self.blinking
        if age >= BLINK:
            self.blinking = None
            return 0.0
        if age < CLOSING:
            return max(0.02, sin(pi / 2 * age / CLOSING))
        return max(0.02, cos(pi / 2 * (age - CLOSING) / (BLINK - CLOSING)))
