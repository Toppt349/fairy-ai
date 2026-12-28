"""What Fairy does on the closed Island when nobody needs her: small scenes, played in her own character.

She is composed and deadpan: proud without showing off, now and then caught at something, and then nothing happened.
Each scene is a function of time that changes a `Frame` (the capsule, the eye, and what is drawn behind and before
her), so the same moment always gives the same picture. `Whims` decides when one is played and `Chase` follows the
pointer; `idle_stage.py` puts them on the Island. Lengths are logical pixels from the middle of the resting capsule.
"""

from dataclasses import dataclass, fields, replace
from functools import lru_cache
from math import atan2, cos, degrees, exp, hypot, pi, sin
from random import Random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainterPath, QRadialGradient

from .eye_acts import Body
from .eye_life import BLINK, CLOSING, Pose
from .island_view import INK
from .thinking3d import TAU, WHITE, chance, disc, fill, glow, ink, pen, smooth, spark, wings

WIDTH, HEIGHT = 84, 38  # The resting capsule
FLOOR = 14.2  # Where a ball touches the capsule's lower edge
COMPOSED = 0.36  # How far the lids are down when she looks as if nothing had happened
ACCENT, VIOLET = (QColor(tone).getRgb()[:3] for tone in (INK.accent, INK.violet))


# -- values along time -------------------------------------------------------------------------------


def clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def mix(a, b, k):
    return a + (b - a) * k


EASE = {
    "even": lambda k: k,
    "both": smooth,
    "in": lambda k: k * k,
    "out": lambda k: 1 - (1 - k) ** 2,
    "back": lambda k: 1 + 2.9 * (k - 1) ** 3 + 1.9 * (k - 1) ** 2,  # A little too far, and back
}


def keys(t, *moments):
    """A value along moments: (second, value) or (second, value, how it gets there)."""
    if t <= moments[0][0]:
        return moments[0][1]
    for before, after in zip(moments, moments[1:]):
        if t < after[0]:
            how = after[2] if len(after) > 2 else "both"
            return mix(before[1], after[1], EASE[how]((t - before[0]) / (after[0] - before[0])))
    return moments[-1][1]


def along(t, way):
    """A smooth path through places: (second, x, y)."""
    if t <= way[0][0]:
        return way[0][1:]
    if t >= way[-1][0]:
        return way[-1][1:]
    i = next(n for n in range(len(way) - 1) if t < way[n + 1][0])
    a, b, before, after = way[i], way[i + 1], way[max(0, i - 1)], way[min(len(way) - 1, i + 2)]
    long = b[0] - a[0]
    k = (t - a[0]) / long
    place = []
    for n in (1, 2):
        leave = (b[n] - before[n]) / (b[0] - before[0]) * long
        reach = (after[n] - a[n]) / (after[0] - a[0]) * long
        place.append(
            (2 * k**3 - 3 * k * k + 1) * a[n] + (k**3 - 2 * k * k + k) * leave
            + (3 * k * k - 2 * k**3) * b[n] + (k**3 - k * k) * reach
        )
    return tuple(place)


def ring(t, at, size, speed=26, fade=7):
    """A wobble that begins at `at` and dies away."""
    return size * exp(-fade * (t - at)) * sin(speed * (t - at)) if t >= at else 0.0


def bump(t, at, wide):
    return exp(-(((t - at) / wide) ** 2))


def span(t, start, end, soft=0.2):
    """1 between two moments, with soft ends inside them."""
    return clamp((t - start) / soft) * clamp((end - t) / soft)


def blink(t, at):
    age = t - at
    if not 0 < age < BLINK:
        return 0.0
    return sin(pi / 2 * age / CLOSING) if age < CLOSING else cos(pi / 2 * (age - CLOSING) / (BLINK - CLOSING))


# -- one moment --------------------------------------------------------------------------------------


@dataclass
class Frame:
    w: float = WIDTH
    h: float = HEIGHT
    x: float = 0.0  # The capsule itself moves
    y: float = 0.0
    rim: float = 0.0  # Light running round the edge, 0 to 1
    eye_x: float = 0.0
    eye_y: float = 0.0
    turn: float = 0.0  # Radians the whole eye is turned
    sx: float = 1.0
    sy: float = 1.0
    lx: float = 0.0  # Where she looks, -1 to 1, and the glint a moment later
    ly: float = 0.0
    tx: float = 0.0
    ty: float = 0.0
    lid: float = 0.0
    smile: float = 0.0  # The lower lid comes up
    pupil: float = 1.0
    breath: float = 0.0
    rings: float = 0.0
    glint: bool = True  # Off while the glint is out of the eye
    under: object = None  # Draws behind her, over(painter) before her
    over: object = None

    @classmethod
    def at_rest(cls, pose: Pose, lid: float) -> "Frame":
        """Her everyday look at this moment, which every scene starts from and returns to."""
        return cls(
            lx=pose.dx, ly=pose.dy, tx=pose.lag_x, ty=pose.lag_y,
            lid=max(pose.blink, lid), breath=pose.breath, rings=pose.turn,
        )

    def look(self, x, y, k=1.0):
        x, y = clamp(x, -1, 1), clamp(y, -1, 1)
        self.lx, self.ly = mix(self.lx, x, k), mix(self.ly, y, k)
        self.tx, self.ty = mix(self.tx, x, k), mix(self.ty, y, k)

    def glance(self, side, k):
        """A look to a side that can be seen at this size: the rings move only a pixel, so she moves with them."""
        self.look(side, 0, k)
        self.eye_x += 4.5 * side * k

    def compose(self, k):
        """Straight ahead, lids a little down: her face for "nothing happened"."""
        self.look(0, 0, k)
        self.lid = max(self.lid, COMPOSED * k)

    def stretch(self, up):
        """Taller and thinner (above 0), or flat and wide."""
        self.sy, self.sx = 1 + up, 1 - up

    def draw_over(self, more):
        first = self.over
        self.over = (lambda p: (first(p), more(p))) if first else more

    def toward(self, rest: "Frame", k: float) -> "Frame":
        """This moment, played only `k` of the way from her everyday look."""
        if k >= 1:
            return self
        return replace(
            self,
            **{
                f.name: mix(getattr(rest, f.name), getattr(self, f.name), k)
                for f in fields(self) if f.name not in ("glint", "under", "over")
            },
        )

    def pose(self) -> Pose:
        return Pose(self.lx, self.ly, self.tx, self.ty, self.breath, turn=self.rings, pulse=(self.pupil - 1) / 0.16)

    def body(self) -> Body:
        return Body(
            lid=clamp(self.lid), squash=(self.sx, self.sy), tilt=degrees(self.turn),
            smile=clamp(self.smile), glint=self.glint,
        )


# -- things in the scenes ----------------------------------------------------------------------------


def burst(p, x, y, age, count, reach):
    if not 0 <= age <= 1:
        return
    for i in range(count):
        a = TAU * (i + chance(i + 9)) / count
        far = reach * (0.55 + 0.45 * chance(i + 31)) * (1 - exp(-4.5 * age))
        spark(
            p, x + far * cos(a), y + 0.55 * far * sin(a) + 6 * age * age,
            2.6 * (1 - 0.5 * age), (WHITE, ACCENT, VIOLET)[i % 3], 1 - age,
        )


def swirl(t, f, k):
    """Dizzy: the look goes round and three stars circle her head."""
    if k <= 0:
        return
    f.look(cos(t * 10) * 0.85, sin(t * 10) * 0.85, k)
    f.turn += 0.12 * k * sin(t * 7)

    def stars(p):
        for i in range(3):
            a = t * 4.2 + i * TAU / 3
            spark(p, f.eye_x + 17 * cos(a), f.eye_y - 9 + 4.5 * sin(a), 2.6, VIOLET if i % 2 else ACCENT, k * (0.65 + 0.35 * sin(a)))

    f.draw_over(stars)


@lru_cache(maxsize=1)
def letter_z():
    font = QFont()
    font.setPixelSize(12)
    font.setWeight(QFont.Weight.DemiBold)
    path = QPainterPath()
    path.addText(0, 0, font, "z")
    return path.translated(-path.boundingRect().center())


# -- the scenes --------------------------------------------------------------------------------------

HOPS = (  # From second, to second, where the ball lands (None: home), how high it flies
    (0.9, 1.5, (18, FLOOR), -13),
    (1.5, 2.15, (33, FLOOR), -11),
    (2.15, 2.75, (46, FLOOR), -3),
    (2.75, 3.4, (20, FLOOR), -13),
    (3.4, 3.95, (-11, 3), -9),  # Headed back by her
    (3.95, 4.7, (32, FLOOR), -13),
    (4.7, 5.25, (10, FLOOR), -2),
    (5.25, 5.95, None, -14),
)
LANDINGS = [(end, place) for _, end, place, _ in HOPS if place and place[1] == FLOOR]


def ball_at(t, home):
    start = home
    for begin, end, place, high in HOPS:
        stop = place or home
        if t < end:
            k = clamp((t - begin) / (end - begin))
            top = 2 * high - (start[1] + stop[1]) / 2
            return mix(start[0], stop[0], k), (1 - k) ** 2 * start[1] + 2 * k * (1 - k) * top + k * k * stop[1]
        start = stop
    return home


def juggle(t, f):
    """The glint jumps out and is kept in the air, without effort; it goes home and she takes no applause."""
    f.w = keys(t, (0, 84), (0.55, 134, "back"), (7.6, 134), (8.1, 84, "back"))
    f.eye_x = keys(t, (0, 0), (0.55, -34), (7.6, -34), (8.1, 0)) + 6 * bump(t, 3.95, 0.09)
    home = (f.eye_x + 2.2, 3.2)
    x, y = ball_at(t, home)
    f.h += sum(ring(t, end, 1.7, 30, 9) for end, _ in LANDINGS)
    f.stretch(ring(t, 5.95, 0.16, 24, 6) - 0.12 * bump(t, 0.82, 0.09))
    f.look((x - f.eye_x) / 30, y / 15, span(t, 0.8, 6.1, 0.15))
    f.lid = mix(f.lid, 0.24, span(t, 0.7, 6.1, 0.15))
    proud = span(t, 6.3, 7.7, 0.25)
    f.compose(proud)
    f.look(0, -0.3, proud)  # Chin up
    f.eye_y -= 1.4 * proud
    f.smile = 0.3 * proud
    f.lid = max(f.lid, blink(t, 7.0))
    if not 0.9 < t < 5.95:
        return
    f.glint = False
    r = keys(t, (0.9, 1.7), (1.15, 3.2), (5.6, 3.2), (5.95, 1.7))

    def ripples(p):
        for end, place in LANDINGS:
            age = t - end
            if 0 <= age <= 0.45:
                p.setPen(pen(ACCENT, 0.7, 0.7 * (1 - age / 0.45)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(place[0], 17.4), 3 + 22 * age, 0.7 + 3 * age)

    def ball(p):
        for i in range(7, -1, -1):  # Its trail first, itself last
            bx, by = ball_at(max(0.9, t - i * 0.022), home)
            alpha = 0.2 * (1 - i / 8) if i else 1.0
            skin = QRadialGradient(QPointF(bx, by), r, QPointF(bx - r * 0.35, by - r * 0.4))
            for stop, tone in ((0, WHITE), (0.6, (234, 246, 255)), (1, (159, 212, 255))):
                skin.setColorAt(stop, ink(tone, alpha))
            disc(p, bx, by, r * (1 - i * 0.05), skin)

    f.under, f.over = ripples, ball


def rolling(t):
    return keys(t, (0.6, 0), (1.2, -48), (1.45, -53), (2.35, 62, "in"), (3.6, -36, "out"), (4.6, 7), (5.3, 0))


def roll(t, f):
    """She rolls into the wall. Did anybody see that? Nobody saw that."""
    f.w = keys(t, (0, 84), (0.55, 156, "back"), (8.8, 156), (9.3, 84, "back"))
    f.eye_x = rolling(t)
    f.eye_y = keys(t, (0.55, 0), (0.8, 4.4, "in"), (5.4, 4.4), (5.8, 0, "back"))
    f.turn = f.eye_x / 12.5
    hit = bump(t, 2.37, 0.075)
    f.sx, f.sy = 1 - 0.24 * hit, 1 + 0.16 * hit
    f.x = ring(t, 2.34, 6, 24, 7)
    awake = 1 - span(t, 0.5, 8.9)
    f.look(0, 0, span(t, 0.6, 5.2))
    f.lid = max(f.lid * awake, 0.75 * bump(t, 2.42, 0.12), 0.9 * blink(t, 6.35))
    swirl(t, f, span(t, 4.9, 6.4, 0.35))
    f.glance(keys(t, (7.0, -0.95), (7.12, 0.95)), span(t, 6.45, 7.75, 0.1))
    f.compose(span(t, 7.75, 9.3, 0.15))
    f.lid = max(f.lid, blink(t, 8.3))
    speed = abs(rolling(t + 0.02) - rolling(t - 0.02)) if 1.45 < t < 2.35 else 0.0

    def rush(p):
        for i in range(4):  # Lines behind her as she speeds up
            y = f.eye_y - 9 + i * 6
            p.setPen(pen(VIOLET if i % 2 else ACCENT, 0.8, 0.5 * clamp(speed / 9)))
            p.drawLine(QPointF(f.eye_x - 14 - speed * (2.2 + chance(i + 4)), y), QPointF(f.eye_x - 14, y))
        burst(p, 74, 4, t - 2.36, 9, 26)

    f.draw_over(rush)


FLIGHT = (
    (1, 98, -4), (1.7, 62, 6), (2.3, 40, -4), (3, 16, 14), (3.6, -8, 0), (4.1, -22, -4), (4.6, -44, -5),
    (6.7, -44, -5), (7.1, -14, 6), (7.6, 28, -2), (8.3, 98, -2),
)  # fmt: skip


def visitor(t, f):
    """A butterfly. Not interesting. Not at all... and then she blinks, and it is gone."""
    opened = keys(t, (0, 0), (0.6, 1, "back"), (10.0, 1), (10.5, 0, "back"))
    f.w, f.h = mix(84, 156, opened), mix(38, 48, clamp(opened))
    x, y = along(t, FLIGHT)
    sits = span(t, 4.5, 6.7, 0.15)
    f.eye_x = -44 * opened
    f.eye_y = (f.h - 38) / 2 + 4 * clamp(opened) - 0.8 * sits
    f.look((x - f.eye_x) / 26, (y - f.eye_y) / 13, span(t, 1.1, 9.0, 0.3))
    f.pupil = 1 + 0.18 * span(t, 2.4, 6.6, 0.5)
    f.lid = max(
        f.lid * (1 - span(t, 1, 9.9)),
        0.42 * span(t, 1.1, 2.7, 0.3),  # Only from the corner of her eye
        blink(t, 5.35), blink(t, 6.6),
        0.5 * span(t, 8.9, 9.7, 0.3),  # A pity
    )  # fmt: skip
    f.stretch(ring(t, 6.62, 0.12, 28, 8) - 0.1 * bump(t, 4.66, 0.09) - 0.05 * span(t, 8.9, 9.6, 0.3))
    f.turn = -0.1 * sin((t - 4.6) * 1.9) * sits
    f.compose(span(t, 9.6, 10.5, 0.2))
    if not 1 < t < 8.3:
        return

    def butterfly(p):
        for i in range(1, 9):
            bx, by = along(t - i * 0.07, FLIGHT)
            if hypot(bx - x, by - y) > 3:
                spark(p, bx, by + i * 0.5 + 3, 1.7, VIOLET if i % 2 else ACCENT, 0.55 * (1 - i / 9))
        p.save()
        p.translate(x + 1.8 * sin((t - 4.6) * 1.9) * sits, y + 2.2 * sin(t * 9) * (1 - sits))
        p.rotate(degrees(clamp((along(t + 0.06, FLIGHT)[0] - x) * 0.11, -0.5, 0.5)))
        wings(p, 7.6, mix(t * 4.8, t, sits), ACCENT, VIOLET)
        p.restore()

    f.over = butterfly


def dizzy(t, f):
    """The pointer went round too often. She shakes it off and lets you know what she thinks of that."""
    swirl(t, f, span(t, 0, 1.6, 0.15))
    f.eye_x = ring(t, 1.6, 4.5, 34, 6)
    f.look(0, 0, span(t, 1.55, 3.4, 0.1))
    f.lid = max(f.lid * (1 - span(t, 0, 3.4)), 0.92 * span(t, 1.6, 1.95, 0.08), 0.5 * span(t, 2.0, 3.4, 0.15))


def peek(t, f):
    """She watches from the corners. Seen? She was here all along."""
    f.w = keys(t, (0, 84), (0.5, 126, "back"), (7.3, 126), (7.8, 84, "back"))
    left = t < 3.3
    if t < 0.95:
        f.eye_y = keys(t, (0.45, 0), (0.6, -3), (0.95, 36, "in"))
    elif t < 5.35:
        f.eye_x, f.turn = (-36, 0.22) if left else (38 + 1.2 * sin(t * 26) * span(t, 4.3, 4.8, 0.1), -0.26)
        if left:
            f.eye_y = keys(t, (1.35, 36), (1.8, 15, "back"), (2.75, 15), (3, 36, "in"))
            f.look(keys(t, (2.05, -0.9), (2.2, 0.9)), -0.35)
        else:
            f.eye_y = keys(t, (3.5, 36), (3.85, 13, "back"), (4.85, 13), (5.05, 36, "in"))
            f.look(keys(t, (4.1, 0.8), (4.25, -0.95)), -0.35)
        f.lid = blink(t, 2.4 if left else 4.45)
    else:
        f.eye_y = keys(t, (5.35, 36), (5.75, 0, "back")) + ring(t, 5.75, -3.5, 17, 5)
        f.stretch(ring(t, 5.62, 0.2, 22, 6))
        f.look(0, 0.1)
        f.pupil = 1 + 0.14 * span(t, 5.3, 6.5, 0.3)
        f.lid = blink(t, 6.95)
        f.compose(span(t, 6.4, 7.8, 0.2))
        f.over = lambda p: burst(p, 0, 0, t - 5.6, 12, 46)


DOZING = 6.9  # The second of `sleepy` at which she is really asleep


def sleepy(t, f):
    """A yawn, a nod, a start. She was not asleep. Then she is."""
    yawn, sleep = smooth(span(t, 1.7, 3.5, 0.6)), span(t, DOZING, 18.6, 0.4)
    air = sin((t - 7) * TAU / 3)
    f.w = 1.6 * air * sleep + keys(
        t, (1.7, 84), (2.5, 76), (3.4, 76), (3.8, 88, "back"), (DOZING, 84), (7.6, 116, "back"), (18, 116), (18.6, 84)
    )
    f.h += 9 * yawn + ring(t, 3.55, -2, 18, 5) + 0.8 * air * sleep
    nod = keys(t, (4.3, 0), (5.6, 5.5, "in"), (5.72, -2.5, "out"), (6.1, 0))
    f.eye_x = keys(t, (DOZING, 0), (7.6, -30), (18, -30), (18.6, 0))
    f.eye_y = (f.h - 38) / 2 + nod
    f.sy, f.sx = 1 + 0.13 * yawn + 0.025 * air * sleep, 1 - 0.07 * yawn
    f.turn = (0.05 * nod if t < 5.72 else 0) + 0.1 * sleep
    f.look(0, keys(t, (1, 0), (2.4, -0.9), (3.6, 0.2), (5.6, 0.7), (5.72, -0.2), (7, 0.4)), clamp((t - 0.8) / 0.4))
    if 5.72 < t < 6.7:
        f.glance(sin((t - 5.72) * 9) * 0.8, span(t, 5.72, 6.7, 0.1))  # Who saw that?
    heavy = keys(
        t, (0.8, 0), (1.6, 0.35), (2.4, 0.86), (3.4, 0.86), (3.8, 0.3), (5.6, 0.86, "in"), (5.7, 0), (6.6, 0.15), (7.3, 0.93)
    )
    f.lid = max(heavy, f.lid if t < 0.8 or t >= DOZING else 0)
    if sleep <= 0:
        return

    def letters(p):
        path = letter_z()
        for i in range(12):
            k = (t - 7.4 - i * 0.85) / 2.5
            if not 0 < k < 1:
                continue
            p.save()
            p.translate(-12 + 56 * k, 6 - 15 * k + 2 * sin(k * 8 + i))
            p.rotate(degrees(0.25 * sin(k * 6 + i)))
            size = (6 + 7 * k) / 12
            p.scale(size, size)
            p.fillPath(path, ink(ACCENT, 0.95 * sleep * min(1, 5 * k, 2.5 * (1 - k))))
            p.restore()

    f.over = letters


def wash(p, *tones):
    light = QLinearGradient(0, -19, 0, 19)
    for i, tone in enumerate(tones):
        light.setColorAt(i / (len(tones) - 1), QColor(tone))
    p.fillRect(QRectF(-90, -30, 180, 60), light)


def cloud(p, x, y, size, alpha):
    shape = QPainterPath()
    shape.setFillRule(Qt.FillRule.WindingFill)
    for dx, dy, r in ((0, 0, 5), (6, -2, 6), (13, 0, 4.6), (6, 2, 5)):
        shape.addEllipse(QPointF(x + dx * size, y + dy * size), r * size, r * size)
    p.fillPath(shape, ink(WHITE, alpha))


def day(p, t, high):
    wash(p, "#2b6fd0", "#6fc0f5")
    p.setPen(pen((255, 236, 170), 1.1, 0.75))
    for i in range(10):
        a, r = i * TAU / 10 + t * 0.35, 10.5 + 0.9 * sin(t * 3 + i)
        p.drawLine(
            QPointF(38 + r * cos(a), high + r * sin(a)), QPointF(38 + (r + 3) * cos(a), high + (r + 3) * sin(a))
        )
    glow(p, 38, high, 25, (255, 226, 140), 0.8)
    disc(p, 38, high, 7.5, QColor("#ffe08a"))
    cloud(p, 4 - t * 1.6, 10, 0.75, 0.85)
    cloud(p, 56 - t * 2.4, 13, 0.6, 0.7)


def dusk(p, t, high):
    wash(p, "#3a2a78", "#c4567a", "#ff9d5c")
    glow(p, 38, high, 29, (255, 170, 90), 0.8)
    disc(p, 38, high, 8.5, QColor("#ffd18a"))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen((40, 16, 60), 1, 0.85))
    for i in range(3):  # Birds on their way home
        x, y = 58 - 21 * (t - 0.5) + i * 8, -9 + i * 2.6 + sin(t * 2 + i)
        up = 2.4 + 1.1 * sin(t * 9 + i)
        bird = QPainterPath(QPointF(x - 3.4, y - up * 0.6))
        bird.quadTo(x - 1.4, y - up, x, y)
        bird.quadTo(x + 1.4, y - up, x + 3.4, y - up * 0.6)
        p.drawPath(bird)


SHOT = 1.9  # When the star falls


def falling(t):
    k = clamp((t - SHOT) / 0.75)
    return mix(70, -22, k), mix(-15, 8, k)


def night(p, t, _high):
    wash(p, "#070b2a", "#1b2260")
    for i in range(26):
        x, y = -26 + 96 * chance(i + 70), -17 + 33 * chance(i + 140)
        light = 0.45 + 0.5 * sin(t * (1.5 + 2 * chance(i)) + i)
        spark(p, x, y, 0.7 + 1.1 * chance(i + 7), WHITE if i % 5 else ACCENT, light)
    glow(p, 50, -4, 22, (255, 240, 200), 0.35)
    disc(p, 50, -4, 6.6, QColor("#fff3cf"))
    disc(p, 53.2, -5.8, 5.9, QColor("#0c1138"))
    gone = (t - SHOT) / 0.75
    if 0 < gone < 1.35:
        (x, y), alpha = falling(t), clamp((1.35 - gone) / 0.35)
        tail = QLinearGradient(x, y, x + 26, y - 6.5)
        tail.setColorAt(0, ink(WHITE, alpha))
        tail.setColorAt(1, ink(ACCENT, 0))
        line = pen(WHITE, 1.5)
        line.setBrush(tail)
        p.setPen(line)
        p.drawLine(QPointF(x, y), QPointF(x + 26, y - 6.5))
        spark(p, x, y, 3.4, WHITE, alpha)


def sky(scene, t, f):
    """The time of day outside, looked over and found to be in order."""
    f.w = keys(t, (0, 84), (0.6, 148, "back"), (6.2, 148), (6.7, 84, "back"))
    f.eye_x = keys(t, (0, 0), (0.6, -44), (6.2, -44), (6.7, 0))
    seen = span(t, 0.3, 6.5, 0.45)
    high = keys(t, (0.4, 24), (2.4, -1, "out"), (6.7, -6, "even")) if scene is day else keys(t, (0, -4), (6.7, 21, "even"))
    if scene is day:
        f.look(0.9, clamp(high / 20, -0.4, 1), span(t, 0.7, 3.8))
    elif scene is dusk:
        f.look(mix(1, -0.1, clamp((t - 0.8) / 3)), -0.5, span(t, 0.6, 4.4))
    else:
        x, y = falling(t)
        f.look((x - f.eye_x) / 34, (y - 2) / 12, span(t, 0.8, 3.6))
        f.pupil = 1 + 0.2 * span(t, SHOT - 0.1, 4.2, 0.3)
        f.lid *= 1 - span(t, 1.4, 3.6)
    f.compose(span(t, 4.4, 6.6, 0.25))
    f.eye_y += 2.4 * bump(t, 5.2, 0.16)  # One nod
    f.lid = max(f.lid, 0.6 * bump(t, 5.2, 0.16))

    def behind(p):
        p.setOpacity(p.opacity() * seen)
        scene(p, t, high)
        shade = QRadialGradient(f.eye_x, 0, 24)
        shade.setColorAt(0.5, ink((0, 0, 0), 0.38))
        shade.setColorAt(1, ink((0, 0, 0), 0))
        fill(p, shade)
        p.drawRect(QRectF(-90, -30, 180, 60))

    f.under = behind


def leap(t, start, end, high):
    return -high * sin(pi * (t - start) / (end - start)) if start < t < end else 0.0


def welcome(t, f):
    """Master is back: she is up, she hops... and remembers herself: a bow, and a wink."""
    hop = leap(t, 0.5, 0.9, 6) + leap(t, 1.0, 1.38, 5) + leap(t, 1.48, 1.8, 3)
    f.w = keys(t, (0.1, 84), (0.5, 124, "back"), (5.6, 124), (6.1, 84, "back"))
    f.y = hop * 0.75
    for at in (0.9, 1.38, 1.8):
        f.h += ring(t, at, -2.4, 24, 9)
        f.w += ring(t, at, 5, 24, 9)
    bow = span(t, 3.3, 4.1, 0.25)
    f.eye_y = f.y + hop * 0.5 + 3.4 * smooth(bow)
    f.stretch(
        ring(t, 0.1, 0.2, 24, 7) + 0.1 * bump(t, 0.7, 0.1) + 0.08 * bump(t, 1.19, 0.1)
        - 0.12 * bump(t, 0.93, 0.05) - 0.1 * bump(t, 1.41, 0.05)
    )  # fmt: skip
    f.look(0, 0.1, span(t, -1, 6, 0.3))
    f.lid = blink(t, 0.22)
    f.smile = span(t, 0.6, 2.4, 0.16)
    f.compose(span(t, 2.5, 5.9, 0.2))
    f.look(0, 0.8, bow)
    f.lid = max(f.lid, 0.72 * bow)
    wink = span(t, 4.7, 5.15, 0.09)
    f.lid = max(f.lid, 0.96 * wink)
    f.turn = 0.16 * sin((t - 0.5) * 7.6) * span(t, 0.5, 2.1) - 0.2 * wink
    f.pupil = 1 + 0.2 * span(t, 0.1, 2.6)
    f.rim = span(t, 0.2, 3.1, 0.5)

    def sparks(p):
        burst(p, 0, 0, t - 0.55, 14, 58)
        burst(p, 0, 2, t - 1.1, 10, 52)
        shine = span(t, 4.75, 5.4, 0.15)
        spark(p, f.eye_x + 13, f.eye_y - 8, 4.6 * shine, WHITE, shine)

    f.over = sparks


SCENES = {  # name: (seconds, the scene)
    "juggle": (8.4, juggle),
    "roll": (9.6, roll),
    "visitor": (10.8, visitor),
    "dizzy": (3.4, dizzy),
    "peek": (8.1, peek),
    "sleepy": (18.8, sleepy),
    "snooze": (18.8 - DOZING, lambda t, f: sleepy(t + DOZING, f)),
    "day": (7.0, lambda t, f: sky(day, t, f)),
    "dusk": (7.0, lambda t, f: sky(dusk, t, f)),
    "night": (7.0, lambda t, f: sky(night, t, f)),
    "welcome": (6.4, welcome),
}
PARADE = ("juggle", "roll", "visitor", "dizzy", "peek", "sleepy", "day", "dusk", "night", "welcome")  # To look at them


def play(name: str, t: float, rest: Frame) -> Frame:
    """The scene `name` at second `t`, from her everyday look `rest`."""
    frame = replace(rest)
    SCENES[name][1](t, frame)
    return frame


# -- when -------------------------------------------------------------------------------------------


def time_of_day(hour: int) -> str:
    return "day" if 6 <= hour < 17 else "dusk" if 17 <= hour < 19 else "night"


class Whims:
    """When she plays: now and then, only while the hands are still, and never the same scene twice in a row."""

    PLAY = {"juggle": 4, "peek": 4, "roll": 3}
    PACE = {"happy": 0.7, "focused": 1.8, "sleepy": 1.5}  # Her feeling sets how often
    QUIET = 3.0  # Seconds without a key or the mouse before something begins

    def __init__(self, rng: Random | None = None):
        self.rng = rng or Random()
        self.start = self.next = self.guest = self.snore = None
        self.last = self.part = ""
        self.slept = False

    def choose(self, now: float, away: float, hour: int, sleep_after: float | None, feeling: str = "calm") -> str:
        """The scene to begin now, or "". away: seconds since the user touched the PC. sleep_after: None, she never sleeps."""
        pick = self.rng.uniform
        if self.start is None:
            self.start, self.next, self.guest = now + 20, now + pick(40, 90), now + pick(1200, 7200)
        if sleep_after is not None and away >= sleep_after - 10:
            if not self.slept:
                self.slept, self.snore = True, now + pick(120, 240)
                return "sleepy"
            if now >= self.snore:
                self.snore = now + pick(120, 240)
                return "snooze"
            return ""
        if self.slept:
            self.slept, self.next = False, now + pick(90, 210)
            return "welcome"
        if away < self.QUIET or now < self.start:
            return ""
        part = time_of_day(hour)
        if part != self.part:
            self.part, self.next = part, max(self.next, now + pick(60, 120))
            return part
        if now < self.next:
            return ""
        self.next = now + pick(90, 210) * self.PACE.get(feeling, 1.0)
        if now >= self.guest:
            self.guest = now + pick(7200, 14400)
            return "visitor"
        names = [name for name in self.PLAY if name != self.last]
        self.last = self.rng.choices(names, [self.PLAY[name] for name in names])[0]
        return self.last


class Chase:
    """Notices the pointer moving, and when it went round and round so fast that watching it makes her dizzy."""

    ROUNDS = 2.5

    def __init__(self):
        self.place = self.heading = None
        self.moved = float("-inf")
        self.last = 0.0
        self.turned = 0.0  # Radians, one way round counts up and the other down

    def step(self, now: float, x: float, y: float) -> bool:
        self.turned *= exp(-0.5 * clamp(now - self.last, 0, 10))
        self.last = now
        if self.place is None:
            self.place = (x, y)
        dx, dy = x - self.place[0], y - self.place[1]
        if not dx and not dy:
            return False
        self.moved = now
        if hypot(dx, dy) < 6:  # Too short to tell a direction; it adds up with the next one
            return False
        self.place = (x, y)
        heading = atan2(dy, dx)
        if self.heading is not None:
            turn = (heading - self.heading + pi) % TAU - pi
            self.turned = self.turned + turn if abs(turn) < 2.2 else 0.0  # Back and forth is not round
        self.heading = heading
        if abs(self.turned) < self.ROUNDS * TAU:
            return False
        self.turned = 0.0
        return True
