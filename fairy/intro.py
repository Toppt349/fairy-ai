"""The opening: Fairy's eye floats up, leaps at the Island, bounces once and drops into it with small waves.

It plays once when the app starts, never takes a click, and is skipped when motion is off.
"""

from math import atan2, cos, degrees, pi, sin
from random import Random

from PySide6.QtCore import QElapsedTimer, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from . import effects
from .mascot import eye_image

RISE, READY, LEAP, HOP, WAVE = 1.25, 0.28, 0.40, 0.46, 0.95  # Seconds of each part, in this order
HIT = RISE + READY + LEAP  # The first touch
LAND = HIT + HOP  # She is home: the Island's own eye takes over
END = LAND + WAVE
BIG, SMALL = 148.0, 36.0  # Her size while floating, and in the Island
TRAIL = 16


def settle(t: float) -> float:
    """0..1 that shoots a little past 1 and comes back."""
    t = max(0.0, min(1.0, t))
    return 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2


def pose(t: float, start: QPointF, home: QPointF) -> tuple[QPointF, float, float, float, float]:
    """Where the eye is at second `t`: (centre, size, width factor, height factor, opacity)."""
    if t < RISE:
        k = t / RISE
        up = 1 - (1 - k) ** 3
        centre = start + QPointF(20 * sin(k * 2 * pi) * (1 - k), 130 * (1 - up))
        return centre, BIG * (0.25 + 0.75 * settle(k)), 1.0, 1.0, min(1.0, k * 3)
    t -= RISE
    if t < READY:  # She crouches before the leap
        dip = sin(t / READY * pi / 2) ** 2
        return start + QPointF(0, 26 * dip), BIG, 1 + 0.16 * dip, 1 - 0.20 * dip, 1.0
    t -= READY
    if t < LEAP:
        k = t / LEAP
        go = k**2.4
        low = start + QPointF(0, 26)
        crouch = max(0.0, 1 - k * 5)
        fast = sin(k * pi) * 0.5 + k * 0.1
        return (
            low + (home - low) * go,
            BIG + (SMALL * 1.25 - BIG) * go,
            1 + 0.16 * crouch - 0.28 * fast,
            1 - 0.20 * crouch + 0.50 * fast,
            1.0,
        )
    t -= LEAP
    if t < HOP:  # Off the Island and back: gravity turned upside down
        k = t / HOP
        away = 4 * k * (1 - k)
        flat = max(0.0, 1 - k * 6) + max(0.0, k * 6 - 5)
        size = SMALL * (1.25 - 0.25 * k) + 14 * away
        return home + QPointF(0, 70 * away), size, 1 + 0.22 * flat, 1 - 0.22 * flat, 1.0
    return home, SMALL, 1.0, 1.0, 0.0


class Intro(QWidget):
    def __init__(self, main):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.main, self.island = main, main.island
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.now, self.hits, self.leapt = 0.0, 0, False
        self.clock = QElapsedTimer()
        self.timer = QTimer(self, interval=16, timerType=Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        screen = self.island.screen().availableGeometry()
        # From the middle of the screen to the Island, wherever the user keeps it.
        middle = QPoint(screen.center().x(), screen.top() + round(screen.height() * 0.46))
        area = QRect(middle - QPoint(240, 240), QSize(480, 480))
        area = area.united(self.island.geometry().adjusted(-140, -60, 140, 140))
        area = area.intersected(screen)
        self.setGeometry(area)
        self.start = QPointF(middle - area.topLeft())
        # Two ready sizes, so small frames stay smooth without scaling the full art each time.
        dpr = self.devicePixelRatioF()
        self.art = [
            eye_image().scaledToWidth(round(s * dpr), Qt.TransformationMode.SmoothTransformation)
            for s in (SMALL * 2, BIG * 1.2)
        ]

    def play(self) -> None:
        self.island.eye.hide()
        self.clock.start()
        effects.play("rise")
        self.show()
        self.raise_()
        self.timer.start()

    def home(self) -> QPointF:
        eye = self.island.eye
        return QPointF(self.island.pos() - self.pos() + eye.geometry().center())

    def tick(self) -> None:
        # A busy start must not make her jump: one frame never skips more than 40 ms.
        self.now += min(self.clock.restart() / 1000, 0.04)
        if not self.leapt and self.now >= RISE + READY:
            self.leapt = True
            effects.play("leap")
        if self.hits == 0 and self.now >= HIT:
            self.hits = 1
            effects.play("hit")
            self.bump(11)
        if self.hits == 1 and self.now >= LAND:
            self.hits = 2
            effects.play("land")
            self.island.eye.show()
            self.island.eye.react("press")
            self.bump(20)
            self.island.ripple_at = QPointF(self.island.eye.geometry().center())
            self.island.ripple.start()
        if self.now >= END or not self.island.isVisible():
            self.finish()
        self.update()

    def bump(self, strength: float) -> None:
        self.island.squish.velocity += strength
        self.island.drive_motion()

    def finish(self) -> None:
        self.timer.stop()
        self.island.eye.show()
        self.close()
        self.deleteLater()
        self.main.opening_show = None

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        home = self.home()
        accent, violet = QColor(self.main.colors.accent), QColor(self.main.colors.violet)
        if self.now >= HIT:
            self.paint_waves(p, home, self.now - HIT, 0.45, 2, accent, violet)
        if self.now >= LAND:
            self.paint_waves(p, home, self.now - LAND, 1.0, 3, accent, violet)
            return
        if RISE + READY < self.now:
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(TRAIL, 0, -1):  # A fading tail behind the leap
                past = self.now - i * 0.008
                if past < RISE + READY:
                    continue
                centre, size, *_ = pose(past, self.start, home)
                tone = QColor(accent if i < 9 else violet)
                tone.setAlphaF(0.11 * (1 - i / (TRAIL + 1)))
                p.setBrush(tone)
                p.drawEllipse(centre, size * (0.44 - 0.018 * i), size * (0.44 - 0.018 * i))
        centre, size, wide, tall, seen = pose(self.now, self.start, home)
        glow = QRadialGradient(centre, size * 0.85)
        for stop, alpha in ((0.45, 0.34), (0.7, 0.12), (1.0, 0.0)):
            tone = QColor(accent)
            tone.setAlphaF(alpha * seen)
            glow.setColorAt(stop, tone)
        p.fillRect(QRectF(centre.x() - size, centre.y() - size, 2 * size, 2 * size), glow)
        p.setOpacity(seen)
        art = self.art[size > SMALL * 2]
        w, h = size * wide, size * tall * art.height() / art.width()
        p.translate(centre)
        if RISE + READY < self.now < HIT:  # Stretched along the way she flies, with the eye upright
            way = home - self.start - QPointF(0, 26)
            lean = degrees(atan2(way.x(), -way.y()))
            p.rotate(lean)
            p.scale(wide, tall)
            p.rotate(-lean)
            w, h = size, size * art.height() / art.width()
        p.drawPixmap(QRectF(-w / 2, -h / 2, w, h), art, QRectF(art.rect()))

    def paint_waves(self, p, home, since, strength, count, accent, violet) -> None:
        """Small waves: rings from the eye, and the Island's own outline spreading outward."""
        p.setBrush(Qt.BrushStyle.NoBrush)
        pill = self.island.pill.translated(QPointF(self.island.pos() - self.pos()))
        outside = QPainterPath()
        outside.addRect(QRectF(self.rect()))
        inside = QPainterPath()
        inside.addRoundedRect(pill, 22, 22)
        p.save()
        p.setClipPath(outside.subtracted(inside))  # The Island's words stay readable
        for i in range(count):
            k = (since - i * 0.13) / 0.62
            if not 0 < k < 1:
                continue
            spread = (1 - (1 - k) ** 3) * strength
            tone = QColor(violet if i % 2 else accent)
            tone.setAlphaF(0.75 * (1 - k) ** 1.5 * strength)
            p.setPen(QPen(tone, 0.6 + 2.2 * (1 - k)))
            grow = 34 * spread
            p.drawRoundedRect(pill.adjusted(-grow, -grow, grow, grow), 22 + grow, 22 + grow)
            tone.setAlphaF(tone.alphaF() * 0.7)
            p.setPen(QPen(tone, 0.5 + 1.6 * (1 - k)))
            p.drawEllipse(home, 18 + 58 * spread, 18 + 58 * spread)
        p.restore()


def play(main) -> Intro | None:
    """Start the opening, or None when it has nothing to land on or the user turned motion off."""
    if not (main.motion_enabled and main.island.isVisible()) or eye_image().isNull():
        main.island.eye.show()  # It was kept hidden for the opening
        return None
    main.opening_show = Intro(main)
    main.opening_show.play()
    return main.opening_show


class Burst(QWidget):
    """The Island's goodbye: it pops into a small firework and is gone, then `then` runs."""

    SECONDS = 1.25

    def __init__(self, main, then):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.main, self.then = main, then
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        island = main.island
        area = island.geometry().adjusted(-200, -120, 200, 260)
        self.setGeometry(area.intersected(island.screen().availableGeometry()))
        pill = island.pill.translated(QPointF(island.pos() - self.pos()))
        tones = [QColor(main.colors.accent), QColor(main.colors.violet), QColor("white")]
        dice = Random(7)
        self.heart = pill.center()
        self.sparks = []  # (start second, from, speed, colour, size)
        for n in range(44):  # Along the whole Island, outward
            at = QPointF(pill.left() + pill.width() * (n + 0.5) / 44, pill.center().y())
            angle = dice.uniform(0, 2 * pi)
            pace = dice.uniform(50, 210)
            side = (at.x() - pill.center().x()) * 0.9
            speed = QPointF(cos(angle) * pace + side, sin(angle) * pace + 25)
            self.sparks.append((0.0, at, speed, tones[n % 3], dice.uniform(2.4, 4.4)))
        for pop, x in ((0.22, -0.42), (0.38, 0.40)):  # Two small ones after it
            heart = pill.center() + QPointF(pill.width() * x, 62)
            for n in range(14):
                angle = 2 * pi * n / 14
                speed = QPointF(cos(angle), sin(angle)) * 120
                self.sparks.append((pop, heart, speed, tones[n % 2], 3.0))
        self.now = 0.0
        self.clock = QElapsedTimer()
        self.timer = QTimer(self, interval=16, timerType=Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)

    def play(self) -> None:
        self.main.island.watch.stop()  # It must not bring the Island back
        self.main.island.hide()
        effects.play("burst")
        self.clock.start()
        self.show()
        self.raise_()
        self.timer.start()

    def tick(self) -> None:
        self.now += min(self.clock.restart() / 1000, 0.04)
        self.update()
        if self.now >= self.SECONDS:
            self.timer.stop()
            self.close()
            self.then()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.now < 0.35:  # The flash of the pop
            flash = QRadialGradient(self.heart, 170)
            tone = QColor(self.main.colors.accent)
            tone.setAlphaF(0.55 * (1 - self.now / 0.35))
            flash.setColorAt(0, tone)
            tone.setAlphaF(0)
            flash.setColorAt(1, tone)
            p.fillRect(self.rect(), flash)
        for start, at, speed, tone, size in self.sparks:
            age = (self.now - start) / (self.SECONDS - start)
            if not 0 <= age < 1:
                continue

            def place(k):  # Air slows it down, then it falls
                return at + speed * (1 - (1 - k) ** 3) * 0.75 + QPointF(0, 70 * k * k)

            tail, head = place(max(0.0, age - 0.10)), place(age)
            for wide, strong in ((3.6, 0.22), (1.0, 1.0)):  # A soft halo, then the spark itself
                color = QColor(tone)
                color.setAlphaF(strong * (1 - age) ** 1.2)
                width = size * wide * (1 - 0.5 * age)
                p.setPen(QPen(color, width, c=Qt.PenCapStyle.RoundCap))
                p.drawLine(tail, head)


def goodbye(main, then) -> bool:
    """Play the firework and run `then` after it. False when there is none, so leave at once."""
    if getattr(main, "burst", None) is not None or effects.player is None:
        return False  # Asked twice, or not the real app
    if not (main.motion_enabled and main.island.isVisible()):
        return False
    main.burst = Burst(main, then)
    main.burst.play()
    return True
