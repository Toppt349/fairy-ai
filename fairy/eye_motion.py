"""Bounded, composited movements of the original orbital emblem."""

from functools import lru_cache
from math import atan2, cos, degrees, exp, hypot, pi, sin

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from .companion import idle_seconds
from .eye_acts import Acts, Body
from .eye_life import Life, Pose
from .mascot import eye_image
from .spring import Spring

# Positions measured on the supplied square image. Keep the outer silhouette registered.
CENTER = (0.491, 0.492)
GLINT = (0.577, 0.614)
IRIS_RADIUS = 0.270
PUPIL_RADIUS = 0.093
GLINT_RADIUS = 0.065
THINKING = ("waiting", "web_classify", "pondering")
WORKING = ("streaming", "web_search", "web_read", "web_compare")


def smootherstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


TINTS = {}


def tinted(source, color):
    """A copy of the art in one flat colour (same shape), for the glitch's split copies."""
    key = (source.cacheKey(), color)
    if key not in TINTS:
        if len(TINTS) > 8:
            TINTS.clear()
        copy = QPixmap(source)
        p = QPainter(copy)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(copy.rect(), QColor(color))
        p.end()
        TINTS[key] = copy
    return TINTS[key]


def disk(cx, cy, r):
    path = QPainterPath()
    path.addEllipse(QPointF(cx, cy), r, r)
    return path


def cut(source, path):
    result = QPixmap(source.size())
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, source)
    painter.end()
    return result


@lru_cache(maxsize=1)
def eye_layers():
    return split_layers(eye_image())


def split_layers(source):
    if source.isNull():
        return ()
    width, height = source.width(), source.height()
    cx, cy = CENTER[0] * width, CENTER[1] * height
    hx, hy = GLINT[0] * width, GLINT[1] * height
    pupil_r = PUPIL_RADIUS * width
    glint_r = GLINT_RADIUS * width
    inner = disk(cx, cy, IRIS_RADIUS * width)
    entire = QPainterPath()
    entire.addRect(QRectF(source.rect()))
    outer = cut(source, entire.subtracted(disk(cx, cy, IRIS_RADIUS * width - 1.5)))
    # Reconstruct only the surfaces normally hidden by moving pieces, using
    # the opposite side of the same ring and the cyan pixels beside the pupil.
    backing = source.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    original = backing.copy()
    for y in range(int(hy - glint_r) - 2, int(hy + glint_r) + 3):
        for x in range(int(hx - glint_r) - 2, int(hx + glint_r) + 3):
            if hypot(x - hx, y - hy) < glint_r + 1:
                # Match the adjacent texture along the same concentric ring.
                angle = atan2(y - cy, x - cx)
                radius = hypot(x - cx, y - cy)
                center_angle = atan2(hy - cy, hx - cx)
                edges = []
                for offset in (-0.66, 0.66):
                    theta = center_angle + offset
                    edges.append(
                        original.pixelColor(
                            round(cx + radius * cos(theta)), round(cy + radius * sin(theta))
                        )
                    )
                mix = max(0.0, min(1.0, 0.5 + (angle - center_angle) / 1.32))
                left, right = edges
                backing.setPixelColor(
                    x,
                    y,
                    QColor(
                        *(round(a + (b - a) * mix) for a, b in zip(left.getRgb(), right.getRgb()))
                    ),
                )
    pupil = cut(QPixmap.fromImage(backing), disk(cx, cy, pupil_r))
    for y in range(int(cy - pupil_r) - 2, int(cy + pupil_r) + 3):
        for x in range(int(cx - pupil_r) - 2, int(cx + pupil_r) + 3):
            dx, dy = x - cx, y - cy
            distance = hypot(dx, dy)
            if distance <= pupil_r + 1:
                factor = (pupil_r + 2) / max(0.01, distance)
                backing.setPixel(
                    x, y, backing.pixel(round(cx + dx * factor), round(cy + dy * factor))
                )
    iris = cut(QPixmap.fromImage(backing), inner)
    glint = cut(source, disk(hx, hy, glint_r + 1))
    glow = QPixmap(source.size())
    glow.fill(Qt.GlobalColor.transparent)
    brush = QRadialGradient(QPointF(cx, cy), width * 0.50)
    brush.setColorAt(0, Qt.GlobalColor.transparent)
    brush.setColorAt(0.86, QColor(95, 208, 255, 110))
    brush.setColorAt(1, Qt.GlobalColor.transparent)
    p = QPainter(glow)
    p.fillRect(glow.rect(), brush)
    p.end()
    return outer, iris, pupil, glint, glow


@lru_cache(maxsize=1)
def island_layers():
    source = eye_image()
    return (
        split_layers(source.scaledToWidth(72, Qt.TransformationMode.SmoothTransformation))
        if not source.isNull()
        else ()
    )


@lru_cache(maxsize=4)
def sized_layers(width):
    """Layers pre-scaled to the displayed size, so each frame composites small pixmaps."""
    source = eye_image()
    if source.isNull() or width >= source.width():
        return eye_layers()
    return split_layers(source.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation))


def ripple(age, layer):
    """Damped overshoot, travelling from the large iris to the glint."""
    u = age - 0.022 * layer
    return sin(23 * u) * exp(-6 * u) if 0 < u < 1 else 0.0


@lru_cache(maxsize=1)
def crown():
    """The four points in the 480-unit design grid. Only this path turns."""
    path = QPainterPath()
    for i in range(4):
        a = -0.982 + i * pi / 2
        for j in range(33):
            angle = a - pi / 2 + 0.2 + (pi / 2 - 0.4) * j / 32
            point = QPointF(156 * cos(angle), 156 * sin(angle))
            if i or j:
                path.lineTo(point)
            else:
                path.moveTo(point)
        path.lineTo(187 * cos(a), 187 * sin(a))
    path.closeSubpath()
    return path


def paint_crown(p, cx, cy, width, seconds):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(cx, cy)
    p.scale(width / 480, width / 480)
    # Cover the old points without moving the original white rim.
    enamel = QLinearGradient(0, -195, 0, 195)
    enamel.setColorAt(0, QColor("#248aff"))
    enamel.setColorAt(0.55, QColor("#0348ed"))
    enamel.setColorAt(1, QColor("#0226a8"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(enamel)
    p.drawEllipse(QPointF(), 195, 195)
    p.rotate((seconds % 15) * 24)
    ink = QRadialGradient(QPointF(), 176)
    ink.setColorAt(0.73, QColor("#0d3897"))
    ink.setColorAt(0.88, QColor("#031445"))
    ink.setColorAt(1, QColor("#020b2c"))
    p.setBrush(ink)
    edge = QPen(QColor("#45b8ff"), 1.35)
    edge.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(edge)
    p.drawPath(crown())
    p.restore()


class AnimatedEye(QWidget):
    def __init__(self, parent, main, *, interactive=False):
        super().__init__(parent)
        self.main = main
        self.still_key = None
        self.still = QPixmap()
        self.interactive = interactive
        self.tracking = False
        self.following = False  # Looking at a pointer that is somewhere else on the screen
        self.staged = False  # The Island draws it, as part of an idle scene
        self.gaze_x = Spring(360, 37, tolerance=0.004)
        self.gaze_y = Spring(360, 37, tolerance=0.004)
        # Underdamped reactions: a bounce for success and presses, a shake for errors.
        self.pop = Spring(520, 11, tolerance=0.0015)
        self.shake = Spring(900, 12, tolerance=0.0015)
        self.dilate = Spring(300, 30, tolerance=0.004)
        # How far the eyelid is down: a squint while thinking, half closed when drowsy.
        self.lid = Spring(260, 30, tolerance=0.004)
        self.reactions = (self.gaze_x, self.gaze_y, self.pop, self.shake, self.dilate, self.lid)
        self.glance_timer = QTimer(self, singleShot=True)
        self.glance_timer.timeout.connect(self.end_glance)
        self.gaze_clock = QElapsedTimer()
        self.gaze_timer = QTimer(self, interval=16, timerType=Qt.TimerType.PreciseTimer)
        self.gaze_timer.timeout.connect(self.advance_gaze)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.progress = 0.0
        self.sequence = 0
        self.elapsed = QElapsedTimer()
        self.frames = QTimer(self)
        self.frames.timeout.connect(self.advance)
        self.rest = QTimer(self, singleShot=True)
        self.rest.timeout.connect(self.start_motion)
        # The continuous small movements: glances, blinks, breathing.
        self.living = True
        self.life, self.pose = Life(), Pose()
        self.acts, self.body = Acts(), Body()  # Dozing, waking, a glitch, a sway to music, a squash
        self.acts_on, self.acts_prefs_at = True, -10.0
        self.beats_seen = 0
        self.life_clock = QElapsedTimer()
        self.life_clock.start()
        self.last_closure = 0.0
        self.reopened = -2.0
        self.alive = QTimer(self)
        self.alive.timeout.connect(self.live)

    def layers(self):
        physical = round(self.width() * self.devicePixelRatioF())
        if self.interactive and physical <= 72:
            return island_layers()
        # Round up to a 32-pixel step so window resizes reuse the same cache entry.
        return sized_layers(-(-physical // 32) * 32)

    def allowed(self):
        return (
            self.main.motion_enabled
            and (self.interactive or self.main.worker is None or not self.main.profile.local)
            and self.isVisible()
            and not self.window().isMinimized()
            and not eye_image().isNull()
        )

    def schedule(self):
        self.frames.stop()
        self.rest.stop()
        self.progress = 0.0
        self.update()
        if not self.allowed():
            self.clear_gaze()
        if self.allowed() and self.living:
            self.alive.start(self.life_interval())
        else:
            self.alive.stop()
            self.pose = Pose()
        active = self.interactive and getattr(getattr(self.main, "voice", None), "state", "") in (
            "listening",
            "speaking",
            "transcribing",
        )
        if self.allowed() and self.interactive and self.busy():
            # Real work keeps the Island eye moving; it stops with the task.
            self.rest.start(60)
        elif (
            self.allowed()
            and not self.living  # Idle life replaces the occasional burst
            and self.main.worker is None
            and (not self.interactive or self.tracking or active)
        ):
            self.rest.start(6300 if self.main.quality == "Premium" else 10000)

    def life_interval(self) -> int:
        if self.main.worker is not None and self.main.profile.local:
            return 100  # Leave the CPU to the model that is answering
        return 33 if self.main.quality == "Premium" else 50

    def mood(self) -> str:
        voice, task = self.voice_state(), self.task()
        if self.interactive and voice in ("listening", "speaking"):
            return voice
        if self.main.worker is not None and (task in THINKING or voice == "transcribing"):
            return "thinking"
        if self.main.worker is not None and (task in WORKING or task.startswith("desktop_")):
            return "working"
        return "idle"

    def read_acts_settings(self, now: float) -> None:
        """The two settings, read every 2 s and not on every frame."""
        if now - self.acts_prefs_at < 2.0:
            return
        self.acts_prefs_at = now
        store = getattr(self.main, "store", None)
        if store is None:
            return
        try:
            self.acts_on = store.preference("eye_acts", "1") == "1"
            minutes = max(1, min(30, int(store.preference("eye_sleep_minutes", "5"))))
        except (ValueError, OSError):
            return
        except Exception:  # noqa: BLE001 (a closing store must never stop the eye)
            return
        self.acts.sleep_after = minutes * 60.0

    def hear_beat(self, now: float) -> float | None:
        """The music's tempo (seconds per beat) from the beat listener, with a small bounce on each new hit."""
        tracker = getattr(getattr(self.main, "beat", None), "tracker", None)
        if tracker is None:
            return None
        if tracker.onsets != self.beats_seen:
            self.beats_seen = tracker.onsets
            self.acts.poke("beat", now)
        return tracker.period

    def live(self):
        if not self.allowed():
            self.alive.stop()
            self.pose = Pose()
            self.body = Body()
        else:
            if self.alive.interval() != self.life_interval():
                self.alive.setInterval(self.life_interval())
            dots = getattr(getattr(self.main, "island", None), "activity_dots", None)
            level = getattr(dots, "level", 0.0)
            feeling = getattr(self.main, "feeling", "calm")
            now = self.life_clock.elapsed() / 1000
            self.pose = self.life.step(now, self.mood(), level, feeling)
            self.read_acts_settings(now)
            if self.acts_on:
                track = getattr(self.main, "playing_track", None)
                playing = bool(track and track())
                tempo = self.hear_beat(now) if playing else None
                self.body = self.acts.step(now, idle_seconds(), playing, self.busy(), tempo)
            else:
                self.body = Body()
        if not self.staged:
            self.update()

    def task(self):
        island = getattr(self.main, "island", None)
        return island.state if island else "idle"

    def voice_state(self):
        return getattr(getattr(self.main, "voice", None), "state", "")

    def busy(self):
        task = self.task()
        return (
            self.main.worker is not None
            and (task in THINKING or task in WORKING or task.startswith("desktop_"))
        ) or self.voice_state() in ("listening", "speaking", "transcribing")

    def react(self, kind):
        """Spring reactions to real events; skipped when motion is reduced."""
        if not self.allowed():
            return
        if kind == "press":
            self.pop.velocity -= 1.6
        elif kind == "praise":
            self.pop.velocity += 1.8
            self.dilate.velocity += 1.1
        elif kind == "thanks":
            self.pop.velocity += 0.9
        elif kind == "success":
            self.pop.velocity += 2.8
        elif kind == "error":
            self.shake.velocity += 2.4
            self.acts.poke("error", self.life_clock.elapsed() / 1000)
        elif kind == "wake":
            # The name was heard: a quick lift and widening, like looking up.
            self.pop.velocity += 2.2
            self.dilate.velocity += 1.4
        self.drive_reactions()

    def glance(self, dx, dy, seconds=1.1):
        """Look toward something that just happened for a moment, then go back. Not while following the pointer."""
        if not self.allowed() or self.tracking:
            return
        self.gaze_x.target = max(-1.0, min(1.0, float(dx)))
        self.gaze_y.target = max(-1.0, min(1.0, float(dy)))
        self.glance_timer.start(round(seconds * 1000))
        self.drive_reactions()

    def follow(self, dx, dy):
        """Look towards the pointer wherever it is. A glance at something new and a pointer on the Island go first."""
        if not self.allowed() or self.tracking or self.glance_timer.isActive():
            return
        self.following = True
        self.gaze_x.target = max(-1.0, min(1.0, dx))
        self.gaze_y.target = max(-1.0, min(1.0, dy))
        self.drive_reactions()

    def unfollow(self):
        if self.following:
            self.following = False
            if not self.glance_timer.isActive():
                self.end_glance()

    def end_glance(self):
        if not self.tracking:
            self.gaze_x.target = self.gaze_y.target = 0.0
            self.drive_reactions()

    def set_lid(self, amount):
        """Lower the eyelid (0 open, 1 mostly closed); no change when motion is reduced."""
        if not self.allowed():
            self.lid.snap(0)
            return
        if self.lid.target != float(amount):
            self.lid.target = float(amount)
            self.drive_reactions()

    def drive_reactions(self):
        if not self.gaze_timer.isActive() and not all(s.settled for s in self.reactions):
            self.gaze_clock.start()
            self.gaze_timer.start()

    def clear_gaze(self):
        self.gaze_timer.stop()
        for spring in self.reactions:
            spring.snap(0)
        self.tracking = self.following = False

    def look_at(self, global_pos):
        if not self.allowed():
            return
        self.tracking = global_pos is not None
        dx = dy = 0
        if self.tracking:
            offset = global_pos - self.mapToGlobal(self.rect().center())
            distance = hypot(offset.x(), offset.y()) + 26
            dx, dy = offset.x() / distance, offset.y() / distance
            if not self.rest.isActive() and not self.frames.isActive():
                self.schedule()
        elif self.interactive and getattr(getattr(self.main, "voice", None), "state", "") not in (
            "listening",
            "speaking",
            "transcribing",
        ):
            self.rest.stop()
        self.gaze_x.target, self.gaze_y.target = dx, dy
        self.drive_reactions()

    def advance_gaze(self):
        if not self.allowed():
            self.clear_gaze()
        else:
            listening = self.interactive and self.voice_state() == "listening"
            self.dilate.target = 1.0 if listening else 0.0
            seconds = min(self.gaze_clock.restart() / 1000, 0.08)
            for spring in self.reactions:
                spring.advance(seconds)
            if all(spring.settled for spring in self.reactions):
                self.gaze_timer.stop()
        self.update()

    def start_motion(self):
        if not self.allowed():
            self.schedule()
            return
        self.rest.stop()
        self.layers()
        self.sequence += 1
        if self.interactive:
            listening = self.voice_state() == "listening"
            if self.dilate.target != float(listening):
                self.dilate.target = float(listening)
                self.drive_reactions()
        self.elapsed.start()
        interval = 33 if self.main.quality == "Premium" else 42
        if self.main.worker is not None and self.main.profile.local and interval > 33:
            # Leave CPU time to on-device inference while the Island eye keeps working.
            interval = 66
        self.frames.start(interval)

    def advance(self):
        if not self.allowed() or self.elapsed.elapsed() >= 1750:
            self.schedule()
            return
        self.progress = self.elapsed.elapsed() / 1750
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.schedule()

    def hideEvent(self, event):
        self.alive.stop()
        self.pose = Pose()
        self.clear_gaze()
        self.frames.stop()
        self.rest.stop()
        self.progress = 0.0
        super().hideEvent(event)

    def paintEvent(self, event):
        if self.staged:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        source = eye_image()
        if source.isNull():
            return
        t = self.progress
        pose = self.pose
        resting = (t <= 0 or t >= 1) and pose == Pose() and self.body.rest
        if resting and not any(spring.value for spring in self.reactions):
            physical_width = max(1, round(self.width() * self.devicePixelRatioF()))
            key = (source.cacheKey(), physical_width)
            if key != self.still_key:
                self.still_key = key
                self.still = source.scaledToWidth(
                    physical_width, Qt.TransformationMode.SmoothTransformation
                )
            p.drawPixmap(self.rect(), self.still)
            return
        self.draw(p, self.width(), self.height())

    def draw(self, p, width, height, pose=None, body=None):
        """The eye in motion, `width` by `height` at the painter's origin; an idle scene brings its own pose and body."""
        t = self.progress
        closed = max(0.0, min(0.85, self.lid.value)) if body is None else 0.0  # A scene decides about the lids itself
        pose, body = pose or self.pose, body or self.body
        outer, iris, pupil, glint, glow = self.layers()
        p.scale(width / outer.width(), height / outer.height())
        envelope = sin(pi * t) ** 2
        w, h = outer.width(), outer.height()
        cx, cy = CENTER[0] * w, CENTER[1] * h
        now = self.life_clock.elapsed() / 1000 if self.main.motion_enabled else 0.0
        closure = max(pose.blink, closed * 0.75, body.lid)
        if self.last_closure >= 0.64 > closure:
            self.reopened = now
        self.last_closure = closure
        age = now - self.reopened
        # Reactions move the whole emblem so the artwork itself stays unchanged.
        p.translate(cx + self.shake.value * w + body.sway * 0.02 * w, cy)
        size = 1 + 0.11 * self.pop.value + 0.008 * pose.breath
        p.scale(size * body.squash[0], size * body.squash[1])  # Outside the turn: a wall squashes her sideways
        p.rotate(body.tilt)
        p.translate(-cx, -cy)
        # Following the pointer or a reaction wins over its own wandering.
        free = 0.0 if self.tracking or self.following else 1.0
        look_x = max(-1.0, min(1.0, self.gaze_x.value + free * pose.dx))
        look_y = max(-1.0, min(1.0, self.gaze_y.value + free * pose.dy))
        dx = w * (0.048 * look_x + 0.013 * envelope * cos(self.sequence * 2.4))
        dy = h * (0.048 * look_y + 0.009 * envelope * sin(self.sequence * 2.4))
        voice = getattr(self.main, "voice", None)
        task = self.task()
        turn = 2.2 * envelope * sin(self.sequence)
        glow_strength = 0.45
        # The glint travels around the inner ring while Fairy thinks or works and
        # comes back to its original place at the end of every lap.
        orbit = 0.0
        working = self.interactive and (task in WORKING or task.startswith("desktop_"))
        if self.interactive and self.main.worker is not None and task in THINKING:
            orbit = 360 * smootherstep(t)
        elif working and self.main.worker is not None:
            orbit = -360 * smootherstep(t)
        if pose != Pose():
            orbit = pose.orbit if self.interactive or self.main.worker is not None else 0.0
        pupil_scale = 1 + 0.17 * self.dilate.value + 0.16 * pose.pulse + 0.012 * pose.breath
        glow_strength *= 1 - 0.5 * closed
        if voice and voice.state == "listening":
            dy -= h * 0.012 * envelope
            glow_strength = 0.65
        elif voice and voice.state == "speaking":
            glow_strength = 0.48 + 0.28 * sin(4 * pi * t)
        elif task == "waiting":
            turn = 3.5 * envelope
        elif (
            task.startswith("desktop_")
            or task in ("streaming", "web_classify", "web_search", "web_read", "web_compare")
            or (voice and voice.state == "transcribing")
        ):
            turn = -3.2 * envelope
            glow_strength = 0.6
        elif task == "complete":
            glow_strength = 0.9
        breathing = 0.12 + 0.08 * pose.breath + 0.3 * pose.pulse if pose != Pose() else 0.0
        p.setOpacity(min(1.0, max(glow_strength * envelope, breathing)))
        p.drawPixmap(0, 0, glow)
        p.setOpacity(1)
        p.drawPixmap(0, 0, outer)
        paint_crown(p, cx, cy, w, now)
        if body.glitch > 0:
            # The ring split into a red and a cyan copy a little apart, for a moment: a glitch, drawn from the same art.
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
            p.setOpacity(0.35 * body.glitch)
            shift = 0.025 * w * body.glitch
            p.drawPixmap(QPointF(-shift, 0), tinted(outer, "#ff2a55"))
            p.drawPixmap(QPointF(shift, 0), tinted(outer, "#00e5ff"))
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            p.setOpacity(1)
        if task == "error" and not (voice and voice.state in ("listening", "speaking")):
            # Draw over the outer ring so the warning stays visible at Island size.
            ink = QColor(getattr(self.window(), "colors", self.main.colors).danger)
            ink.setAlphaF(0.75 * max(envelope, min(1.0, abs(self.shake.value) * 12)))
            p.setPen(QPen(ink, w * 0.02))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), w * 0.446, h * 0.446)
        # The rings sit still underneath, so moving the copy above never leaves a gap.
        p.save()
        p.translate(cx, cy)
        swell = 0.005 * sin(now * 2.25) + 0.067 * ripple(age, 0)
        p.scale(1 - swell * 0.49, 1 + swell)
        p.translate(-cx, -cy)
        p.drawPixmap(0, 0, iris)
        p.save()
        p.setClipPath(disk(cx, cy, IRIS_RADIUS * w - 1.5))
        p.translate(cx + dx * 0.4, cy + dy * 0.4)  # Nearer layers move further: depth
        p.rotate(turn + pose.turn)
        wave = 0.081 * ripple(age, 1)
        p.scale(1 - wave * 0.49, 1 + wave)
        p.translate(-cx, -cy)
        p.drawPixmap(0, 0, iris)
        p.restore()
        if working and self.main.worker is not None:
            # A short scanning arc on the iris marks real tool or retrieval work.
            scan = QColor(getattr(self.window(), "colors", self.main.colors).accent)
            scan.setAlphaF(0.35 + 0.4 * envelope)
            p.setPen(QPen(scan, w * 0.022, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            radius = IRIS_RADIUS * w * 1.06
            span = QRectF(cx - radius, cy - radius, 2 * radius, 2 * radius)
            p.drawArc(span, round(-degrees(2 * pi * t) * 16), 70 * 16)
        p.save()
        p.translate(cx + dx, cy + dy)
        wave = 0.095 * ripple(age, 2) + 0.005 * sin(now * 2.25 - 0.96)
        p.scale(pupil_scale * (1 - wave * 0.49), pupil_scale * (1 + wave))
        p.translate(-cx, -cy)
        p.drawPixmap(0, 0, pupil)
        p.restore()
        p.save()
        p.translate(cx, cy)
        p.rotate(orbit)
        p.translate(-cx, -cy)
        trail_x = dx * 0.7 + free * w * 0.03 * (pose.lag_x - pose.dx)
        trail_y = dy * 0.7 + free * h * 0.03 * (pose.lag_y - pose.dy)
        if body.glint:
            wave = ripple(age, 3)
            gx, gy = GLINT[0] * w, GLINT[1] * h
            p.translate(gx + trail_x, gy + trail_y + 0.009 * w * wave)
            p.scale(1 - 0.05 * wave, 1 + 0.1 * wave)
            p.drawPixmap(QPointF(-gx, -gy), glint)
        p.restore()
        p.restore()
        self.paint_lids(p, cx, cy, 0.3125 * w, closure, body.smile)

    def paint_lids(self, p, cx, cy, radius, amount, smile=0.0):
        """Sweep a curved upper lid across the iris, keeping the lower edge fixed."""
        # Only the upper edge travels. A smile softens the curve.
        amount = max(amount, 0.18 * smile)
        if amount < 0.01:
            return
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setClipPath(disk(cx, cy, radius), Qt.ClipOperation.IntersectClip)
        y = cy + radius * (2.14 * amount - 1.04)
        arc = radius * (0.095 + 0.09 * smile)
        lid = QPainterPath(QPointF(cx - radius, cy - radius))
        lid.lineTo(cx + radius, cy - radius)
        lid.lineTo(cx + radius, y - arc)
        lid.quadTo(cx, y + arc, cx - radius, y - arc)
        lid.closeSubpath()
        shade = QLinearGradient(0, y - radius, 0, y)
        shade.setColorAt(0, QColor("#031036"))
        shade.setColorAt(0.9, QColor("#0a2969"))
        shade.setColorAt(1, QColor("#1154ac"))
        p.fillPath(lid, shade)
        p.setPen(QPen(QColor("#75ddff"), radius * 0.014))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(lid)
        p.restore()
