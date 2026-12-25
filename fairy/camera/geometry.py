"""Hand geometry and smoothing, from landmarks only (no camera, no model): which fingers are out, which way the palm
faces, how close a pinch is, which way a hand moves.

Landmarks are (x, y) pairs in the picture's own units (0 to 1, y downwards) as MediaPipe gives them for a hand: 0 is
the wrist, 1-4 the thumb, 5-8 the index finger, 9-12 the middle, 13-16 the ring and 17-20 the little finger.
"""

from math import atan2, hypot, pi, sqrt
from math import dist as landmark_dist

WRIST = 0
FINGERS = {
    "thumb": (1, 2, 3, 4),
    "index": (5, 6, 7, 8),
    "middle": (9, 10, 11, 12),
    "ring": (13, 14, 15, 16),
    "pinky": (17, 18, 19, 20),
}
FINGER_NAMES_TH = {"thumb": "โป้ง", "index": "ชี้", "middle": "กลาง", "ring": "นาง", "pinky": "ก้อย"}
STRAIGHT = 0.5  # How aligned a finger's two bones must be (cosine) to call it straight
THUMB_REACH = (
    0.55  # How far the thumb tip must be from the index finger's base, in hand sizes, to be out
)
PINCH_ON = 0.28  # Thumb tip to index tip, in hand sizes
PINCH_OFF = 0.38
FOLDED = 1.25  # A fingertip nearer to the wrist than this (hand sizes) lies in the palm
TOUCH = 0.46  # The widest gap that can still be a touch; a thumb resting beside the finger reads 0.5 and more
SHRUNK = 0.5  # ... if it is at most this share of the widest gap
SHRINK_TIME = 0.6  # ... of the last this many seconds
PARTED = 0.13  # Fingers that touched have parted when their gap has grown by this
DEPTH_TRUST = (
    0.5  # The model guesses depth: it saw fingertips that touch as half a hand apart (2026-12-25)
)


def dist(a, b) -> float:
    return hypot(a[0] - b[0], a[1] - b[1])


def hand_size(points) -> float:
    """The wrist to the middle finger's base: a length that grows and shrinks with the hand's distance."""
    return max(landmark_dist(points[WRIST], points[9]), 1e-6)


def aligned(a, b, c) -> float:
    """Cosine of the turn at b going from a to b to c: 1 is straight on, 0 is a right angle, negative is folded back."""
    first = tuple(v - u for u, v in zip(a, b))
    second = tuple(v - u for u, v in zip(b, c))
    length = hypot(*first) * hypot(*second)
    return sum(u * v for u, v in zip(first, second)) / length if length > 1e-9 else 1.0


def reach(points, tip: int) -> float:
    """From the wrist to a fingertip in hand sizes: about 1.8 held out, 1.3 and more in a pinch, 1 and less folded."""
    return landmark_dist(points[tip], points[WRIST]) / hand_size(points)


def shut(points, slack: float = 0.0) -> bool:
    """A closed hand: all fingertips lie near the wrist, the index finger's (which may be pinching) surely."""
    tips = [reach(points, tip) for tip in (8, 12, 16, 20)]
    return (
        tips[0] < FOLDED + slack
        and sum(tips) / 4 < FOLDED + 0.05 + slack
        and max(tips) < FOLDED + 0.3 + slack
    )


def finger_out(points, name: str) -> bool:
    base, middle, upper, tip = (points[i] for i in FINGERS[name])
    if name == "thumb":
        reach = landmark_dist(tip, points[5]) / hand_size(points)
        return (
            aligned(base, middle, upper) > STRAIGHT
            and aligned(middle, upper, tip) > STRAIGHT
            and reach > THUMB_REACH
        )
    farther = landmark_dist(tip, points[WRIST]) > landmark_dist(middle, points[WRIST]) * 1.05
    return (
        aligned(base, middle, tip) > STRAIGHT and aligned(middle, upper, tip) > STRAIGHT and farther
    )


def fingers(points) -> dict[str, bool]:
    return {name: finger_out(points, name) for name in FINGERS}


def count_out(points) -> int:
    return sum(fingers(points).values())


def palm_faces_camera(points, label: str) -> bool:
    """True when the palm (not the back of the hand) is towards the camera.

    The picture is the mirror view and `label` is the hand as the user would name it. Seen palm-on, a right hand has
    its thumb side (index finger base) to the left of the little finger base when the fingers point up, a left hand
    the other way round: the sign of the cross product of the two base directions tells which.
    """
    wrist = points[WRIST]
    index, little = points[5], points[17]
    cross = (index[0] - wrist[0]) * (little[1] - wrist[1]) - (index[1] - wrist[1]) * (
        little[0] - wrist[0]
    )
    return cross > 0 if label == "Right" else cross < 0


def tip_gap(points, tip: int) -> float:
    """From the thumb's tip to another fingertip, in hand sizes. Depth (when there is any) counts for less."""
    across, down, *depth = (b - a for a, b in zip(points[4], points[tip]))
    return hypot(across, down, *(DEPTH_TRUST * d for d in depth)) / hand_size(points)


def pinch_ratio(points) -> float:
    return tip_gap(points, 8)


class Hysteresis:
    """A switch with two thresholds so a value hovering near one does not flicker."""

    def __init__(self, on: float, off: float):
        self.on, self.off, self.state = on, off, False

    def update(self, value: float) -> bool:
        if self.state:
            self.state = value < self.off
        else:
            self.state = value < self.on
        return self.state


class Contact(Hysteresis):
    """Two fingertips meeting. The hand model reads the same touch as 0.2 hand sizes from one side and as 0.45 from
    another, so besides the fixed limits a touch is also a gap that has shrunk to well under what it just was and
    stays so for two pictures (in one picture a resting thumb can look like that too).
    (Not for a finger folded into the palm: the thumb rests near those.)"""

    def __init__(self, on: float, off: float, ease: float = 1.0):
        super().__init__(on, off)
        self.strict = min(1.0, ease) ** 2  # Who sets a strict pinch wants the fingers to meet
        self.past: list[tuple[float, float]] = []
        self.low = 0.0

    def meet(self, gap: float, now: float, folded: bool = False, seen: float | None = None) -> bool:
        """`seen` is the gap itself where `gap` is one that was judged (put apart because another finger is nearer)."""
        self.past = [(t, g) for t, g in self.past if now - t <= SHRINK_TIME]
        self.past.append((now, gap if seen is None else seen))
        if self.state:
            self.low = min(self.low, gap)
            parted = max(self.off, self.low + PARTED)
            # A small gap must last two pictures too; a clear one lets go at once.
            self.state = gap < parted or (gap < parted + PARTED and self.past[-2:][0][1] < parted)
            if not self.state:
                # A new touch must shrink from here, not from before this one.
                self.past = self.past[-1:]
        else:
            widest = max(g for _, g in self.past)
            shrunk = self.strict * min(TOUCH, SHRUNK * widest)
            twice = not folded and gap < shrunk and all(g < shrunk for _, g in self.past[-2:])
            self.state = gap < self.on or twice
            self.low = gap
        return self.state


def direction(previous, current, minimum: float = 0.03) -> str:
    """ "left", "right", "up", "down" (as drawn on screen) or "still" for a move of a point between two looks."""
    dx, dy = current[0] - previous[0], current[1] - previous[1]
    if hypot(dx, dy) < minimum:
        return "still"
    return ("right" if dx > 0 else "left") if abs(dx) >= abs(dy) else ("down" if dy > 0 else "up")


class OneEuro:
    """The One-Euro filter: smooth when slow (no jitter), quick to follow when fast (no lag)."""

    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.08, derivative_cutoff: float = 1.0):
        self.min_cutoff, self.beta, self.derivative_cutoff = min_cutoff, beta, derivative_cutoff
        self.value = None
        self.slope = 0.0
        self.stamp = None

    @staticmethod
    def alpha(cutoff: float, step: float) -> float:
        tau = 1.0 / (2 * pi * cutoff)
        return 1.0 / (1.0 + tau / max(step, 1e-6))

    def __call__(self, value: float, stamp: float) -> float:
        if self.value is None or self.stamp is None or stamp <= self.stamp:
            self.value, self.stamp = value, stamp
            return value
        step = stamp - self.stamp
        slope = (value - self.value) / step
        self.slope += self.alpha(self.derivative_cutoff, step) * (slope - self.slope)
        cutoff = self.min_cutoff + self.beta * abs(self.slope)
        self.value += self.alpha(cutoff, step) * (value - self.value)
        self.stamp = stamp
        return self.value


class Smoother:
    """Smooths every coordinate of a set of landmarks over time. `reset()` when the hand has been lost."""

    def __init__(self, **options):
        self.options = options
        self.filters: list[tuple[OneEuro, OneEuro]] = []

    def reset(self) -> None:
        self.filters = []

    def __call__(self, points, stamp: float):
        if len(self.filters) != len(points):
            self.filters = [(OneEuro(**self.options), OneEuro(**self.options)) for _ in points]
        return [
            (fx(x, stamp), fy(y, stamp))
            for (x, y), (fx, fy) in zip(points, self.filters, strict=True)
        ]


def rotation_angles(matrix) -> tuple[float, float, float]:
    """Yaw, pitch and roll in degrees from a 4x4 (or 3x3) rotation matrix. Only the size of each turn is used by callers
    (the sign depends on the camera convention), e.g. to tell whether the face is turned away."""
    r = [[float(matrix[i][j]) for j in range(3)] for i in range(3)]
    yaw = atan2(r[0][2], r[2][2])
    pitch = atan2(-r[1][2], sqrt(r[0][2] ** 2 + r[2][2] ** 2))
    roll = atan2(r[1][0], r[1][1])
    return tuple(a * 180 / pi for a in (yaw, pitch, roll))
