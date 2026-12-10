"""The floating eye's movement: a slow drift with no gravity, soft bounces off the screen's edges, a glide after a throw.

No Qt here, so the movement can be tested on its own (see orb.py for the window).
"""

from math import cos, exp, hypot, sin
from random import Random

EDGE = 80.0  # Within this many pixels of an edge she is gently steered away from it
BOUNCE = 0.6  # Speed kept after hitting an edge
EASE = 0.9  # How fast her velocity settles on the drift (per second): a throw glides for a few seconds
SUBSTEP = 0.008


class OrbBody:
    def __init__(self, x: float, y: float, size: int = 96, cruise: float = 40.0, rng: Random | None = None):
        rng = rng or Random()
        self.x, self.y, self.size, self.cruise = float(x), float(y), size, cruise
        self.vx = self.vy = 0.0
        self.held = False  # Being dragged: the pointer moves her, not the drift
        self.clock = 0.0
        self.phase = rng.uniform(0, 100)

    def throw(self, vx: float, vy: float) -> None:
        self.vx, self.vy = float(vx), float(vy)

    def wanted(self, area) -> tuple[float, float]:
        """The drift: a slowly turning heading, nudged away from the edges, always `cruise` long."""
        t, p = self.clock, self.phase
        heading = p + 1.7 * sin(0.21 * t) + 1.1 * sin(0.13 * t + 1.0) + 0.7 * sin(0.37 * t + 2 * p)
        wx, wy = cos(heading), sin(heading)
        left, top, right, bottom = area
        half = self.size / 2
        wx += max(0.0, (EDGE - (self.x - half - left)) / EDGE) - max(0.0, (EDGE - (right - half - self.x)) / EDGE)
        wy += max(0.0, (EDGE - (self.y - half - top)) / EDGE) - max(0.0, (EDGE - (bottom - half - self.y)) / EDGE)
        length = hypot(wx, wy) or 1.0
        return self.cruise * wx / length, self.cruise * wy / length

    def step(self, dt: float, area) -> str | None:
        """Move by `dt` seconds inside `area` (left, top, right, bottom); "wall" when she bounced."""
        hit = None
        while dt > 1e-9:
            part = min(dt, SUBSTEP)
            dt -= part
            self.clock += part
            if self.held:
                continue
            wx, wy = self.wanted(area)
            k = 1 - exp(-EASE * part)
            self.vx += (wx - self.vx) * k
            self.vy += (wy - self.vy) * k
            self.x += self.vx * part
            self.y += self.vy * part
            if self.keep_inside(area):
                hit = "wall"
        return hit

    def keep_inside(self, area) -> bool:
        left, top, right, bottom = area
        half = self.size / 2
        bounced = False
        if self.x < left + half:
            self.x, self.vx, bounced = left + half, abs(self.vx) * BOUNCE, True
        elif self.x > right - half:
            self.x, self.vx, bounced = right - half, -abs(self.vx) * BOUNCE, True
        if self.y < top + half:
            self.y, self.vy, bounced = top + half, abs(self.vy) * BOUNCE, True
        elif self.y > bottom - half:
            self.y, self.vy, bounced = bottom - half, -abs(self.vy) * BOUNCE, True
        return bounced
