"""A small box beside the Dynamic Island that pops up when music starts: the song, three buttons and a bigger lyric
that fills with light as it is sung, like karaoke.

It is its own little window that follows the island (like the camera box) and sits on the right of it, or on the left
when the camera box already is there or there is no room. It reads only what island_music.MusicState already
reads (the title, artist and position Windows reports); nothing extra leaves the PC.
"""

from math import atan2, degrees, hypot, pi, sin, tau
from time import monotonic

from PySide6.QtCore import QEasingCurve, QEvent, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication, QInputDialog, QWidget

from .core import FairyError
from .icons import icon
from .island_music import clock, line_timing, lyric_next, parse_time, split_words

CARD_WIDTH = 318
CARD_HEIGHT = 172
GAP = 10  # Between the island and the box
SLIDE = 26  # How far it slides in from the island
POP = 0.5  # Seconds a word takes to ease into place
FLASH = 0.9  # Seconds its first soft flash of light takes to settle
FADE = 0.2  # Seconds the line that was sung fades away
LINGER = 6.0  # Seconds it stays after the music stops or pauses
BUTTON = 28
PAD = 18  # Clear margin round the box, so it has room to stretch like a drop while it is dragged
VOLUME_WIDTH = 40  # The open slider, in pixels
MINI = 58  # The folded box: a round button with a note


class MusicCard(QWidget):
    def __init__(self, island):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.island = island
        self.main = island.main
        self.page = island.music
        self.setObjectName("musicCard")
        self.setWindowTitle("Fairy Music")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.drag_from = (
            None  # While the box is being dragged: where inside it the pointer holds it
        )
        self.moved = False
        self.free = None  # (x, y) once the user has dragged it somewhere; None: beside the island
        try:
            x, y = self.main.store.preference("music_card_pos", "").split(",")
            self.free = (int(x), int(y))
        except ValueError:
            pass
        self.folded = self.main.store.preference("music_card_mini", "0") == "1"
        self.fold = 1.0 if self.folded else 0.0  # 0 open ... 1 folded, animated
        self.apply_fold()
        self.fold_glide = QVariantAnimation(self, duration=300)
        self.fold_glide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.fold_glide.valueChanged.connect(self.fold_moved)
        self.side = 1
        self.slide = 1.0
        self.hiding = False
        self.hover = None
        self.quiet_since = None  # When the music last stopped, for the short linger
        self.shown = ""
        self.before = ""
        self.before_at = 0.0
        self.glide = QVariantAnimation(self, duration=420)
        self.glide.setStartValue(0.0)
        self.glide.setEndValue(1.0)
        self.glide.setEasingCurve(QEasingCurve.Type.OutBack)
        self.glide.valueChanged.connect(self.slid)
        self.liquid = False  # Following the pointer like a drop while dragged
        self.target = (0.0, 0.0)
        self.pos_f = (0.0, 0.0)
        self.vel = (0.0, 0.0)
        self.volume_drag, self.volume_before = False, 0.6
        self.volume_open, self.volume_until = (
            0.0,
            0.0,
        )  # How far the slider is out (0..1), and until when it is kept out
        self.scrub = None  # While the progress line is being dragged: the share (0..1) it points at
        self.toast_text = ""
        self.toast_until = 0.0  # The wheel nudges the lyric timing and says so for a moment
        self.animating = False  # Set while painting: a word is still easing in, or a line is fading
        self.ticks = 0
        self.frames = QTimer(
            self, interval=16
        )  # ~60 fps, but it only repaints while something moves
        self.frames.timeout.connect(self.frame)
        self.layouts = {}  # (line, width) -> its words laid out once, not on every frame
        self.watch = QTimer(self, interval=250)
        self.watch.timeout.connect(self.check)
        self.watch.start()
        island.installEventFilter(self)

    def lyric_area(self) -> QRectF:
        return QRectF(18, 62, CARD_WIDTH - 24, 70)

    def frame(self) -> None:
        """Repaint only the lyric area while words move; the rest (the progress line) a few times a second."""
        self.ticks += 1
        moving = self.glide_volume()
        if self.liquid:
            self.liquid_step(0.016)
            self.update()
        elif self.fold_glide.state() == QVariantAnimation.State.Running:
            self.update()
        elif moving:
            self.update()
        elif self.animating:
            self.update((self.lyric_area().translated(PAD, PAD)).toAlignedRect())
        elif self.ticks % 15 == 0:
            self.update()

    # -- when it shows -----------------------------------------------------------------------------

    def wanted(self) -> bool:
        if not (getattr(self.main, "music_on", False) and self.page.card_on):
            return False
        if not self.island.isVisible():
            return False
        if self.main.playing_track() is not None:
            self.quiet_since = None
            return True
        if self.quiet_since is None:
            self.quiet_since = monotonic()
        return self.isVisible() and monotonic() - self.quiet_since < LINGER

    def check(self) -> None:
        want = self.wanted()
        if want and (not self.isVisible() or self.hiding):
            self.appear()
        elif not want and self.isVisible() and not self.hiding:
            self.vanish()

    def appear(self) -> None:
        self.hiding = False
        animate = self.main.motion_enabled
        self.slide = 0.0 if animate else 1.0
        self.setWindowOpacity(0.0 if animate else 1.0)
        if not self.isVisible():
            self.show()
        self.follow()
        self.frames.start()
        if animate:
            self.glide.stop()
            self.glide.start()

    def vanish(self) -> None:
        if self.main.motion_enabled:
            self.hiding = True
            self.glide.stop()
            self.glide.start()
        else:
            self.frames.stop()
            self.hide()

    def slid(self, value) -> None:
        eased = float(value)
        if self.hiding:
            self.slide = 1.0 - min(1.0, eased)
            self.setWindowOpacity(max(0.0, 1.0 - min(1.0, eased)))
            self.follow()
            if eased >= 1.0:
                self.hiding = False
                self.frames.stop()
                self.hide()
            return
        self.slide = (
            eased  # OutBack overshoots a little: the box springs out past its place and settles
        )
        self.setWindowOpacity(max(0.0, min(1.0, eased * 1.6)))
        self.follow()

    # -- following the island ----------------------------------------------------------------------

    def follow(self) -> None:
        if not self.isVisible():
            return
        rect = self.island.frameGeometry()
        screen = self.island.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        bw, bh = (
            self.width() - 2 * PAD,
            self.height() - 2 * PAD,
        )  # The box itself, without its clear margin
        if self.free is not None:  # Put there by hand: stays there, kept on a screen
            for other in QApplication.screens():
                if other.availableGeometry().contains(QPointF(*self.free).toPoint()):
                    area = other.availableGeometry()
                    break
            x = max(area.left() - PAD, min(area.right() - bw + 1 + PAD, self.free[0]))
            y = max(area.top() - PAD, min(area.bottom() - bh + 1 + PAD, self.free[1]))
            self.go(x, y)
            return
        camera = getattr(self.main, "island_camera", None)
        camera_side = camera.side if camera is not None and camera.isVisible() else 0
        room_right = area.right() - rect.right() - GAP
        self.side = -1 if camera_side == 1 else 1
        if self.side == 1 and room_right < bw:
            self.side = -1
        room_left = rect.left() - area.left() - GAP
        slide = round((1.0 - self.slide) * SLIDE) * -self.side
        y = rect.top() - 6
        if (self.side == 1 and room_right < bw) or (self.side == -1 and room_left < bw):
            # A narrow screen: under the island instead, never on top of it.
            x = rect.center().x() - bw // 2
            y = rect.bottom() + GAP - 6
        else:
            x = rect.right() + GAP if self.side == 1 else rect.left() - GAP - bw
            x += slide
        x = max(area.left(), min(area.right() - bw + 1, x))
        y = max(area.top(), min(area.bottom() - bh, y))
        self.go(x - PAD, y - PAD)

    def go(self, x, y) -> None:
        """Put the window at (x, y). While the box is being dragged it follows like a drop of water instead:
        see liquid_step."""
        if self.drag_from is not None and self.moved and self.main.motion_enabled:
            self.target = (float(x), float(y))
            if not self.liquid:
                self.liquid = True
                self.pos_f = (float(self.x()), float(self.y()))
            return
        if self.liquid:  # Placed some other way: stop the wobble
            self.liquid = False
            self.vel = (0.0, 0.0)
        if self.x() != x or self.y() != y:
            self.move(x, y)

    def liquid_step(self, dt: float) -> None:
        """A soft spring pulls the box to where the pointer holds it; it trails, stretches along its speed and
        wobbles a little after it is let go."""
        tx, ty = self.target
        px, py = self.pos_f
        vx, vy = self.vel
        stiff, damp = 430.0, 25.0
        vx += (stiff * (tx - px) - damp * vx) * dt
        vy += (stiff * (ty - py) - damp * vy) * dt
        px, py = px + vx * dt, py + vy * dt
        self.pos_f, self.vel = (px, py), (vx, vy)
        if (
            abs(tx - px) < 0.3
            and abs(ty - py) < 0.3
            and abs(vx) + abs(vy) < 6
            and self.drag_from is None
        ):
            self.liquid = False
            self.vel = (0.0, 0.0)
            px, py = tx, ty
        self.move(round(px), round(py))

    def eventFilter(self, watched, event):  # noqa: N802 (Qt name)
        if watched is self.island and event.type() in (
            QEvent.Type.Move,
            QEvent.Type.Resize,
            QEvent.Type.Show,
            QEvent.Type.Hide,
        ):
            self.follow()
        return False

    # -- the buttons -------------------------------------------------------------------------------

    def apply_fold(self) -> None:
        full = (CARD_WIDTH + 12 + 2 * PAD, CARD_HEIGHT + 12 + 2 * PAD)
        mini = (MINI + 12 + 2 * PAD, MINI + 12 + 2 * PAD)
        self.setFixedSize(
            *(round(a + (b - a) * self.fold) for a, b in zip(full, mini, strict=True))
        )

    def fold_moved(self, value) -> None:
        self.fold = float(value)
        self.apply_fold()
        self.follow()
        self.update()

    def set_folded(self, folded: bool) -> None:
        """Fold the box to a round note button, or open it again; remembered for the next time."""
        if folded == self.folded:
            return
        self.folded = folded
        try:
            self.main.store.set_preference("music_card_mini", "1" if folded else "0")
        except FairyError:
            pass
        self.fold_glide.stop()
        if self.main.motion_enabled:
            self.fold_glide.setStartValue(self.fold)
            self.fold_glide.setEndValue(1.0 if folded else 0.0)
            self.fold_glide.start()
        else:
            self.fold = 1.0 if folded else 0.0
            self.apply_fold()
            self.follow()
            self.update()

    def fold_rect(self) -> QRectF:
        return QRectF(16, 16, 22, 22)

    def buttons(self) -> dict[str, QRectF]:
        right, top = self.width() - 2 * PAD - 18, 18
        names = ("next", "playpause", "previous")
        return {
            name: QRectF(right - (i + 1) * BUTTON - i * 5, top, BUTTON, BUTTON)
            for i, name in enumerate(names)
        }

    def progress_y(self) -> float:
        return 6 + CARD_HEIGHT - 14

    def rail_rect(self) -> QRectF:
        """The progress line with room above and below it to hit: click or drag anywhere on it to jump there."""
        return QRectF(6 + 46, self.progress_y() - 10, CARD_WIDTH - 92, 20)

    def elapsed_rect(self) -> QRectF:
        return QRectF(6 + 6, self.progress_y() - 10, 40, 20)

    def volume_icon_rect(self) -> QRectF:
        return QRectF(6 + 10, 6 + CARD_HEIGHT - 50, 26, 22)

    def volume_rect(self) -> QRectF:
        """The volume slider (of the player itself): press or drag anywhere on it. It is only the speaker until the
        pointer comes near it, and folds back by itself when it has not been used for a moment."""
        return QRectF(6 + 36, 6 + CARD_HEIGHT - 50, 12 + VOLUME_WIDTH * self.volume_open, 22)

    def volume_share(self, point: QPointF) -> float:
        rect = self.volume_rect().adjusted(6, 0, -6, 0)
        return max(0.0, min(1.0, (point.x() - rect.left()) / max(1.0, rect.width())))

    def glide_volume(self) -> bool:
        """Ease the slider open or shut; True while it is still moving."""
        keep = self.volume_drag or self.hover == "volume" or monotonic() < self.volume_until
        goal = 1.0 if keep else 0.0
        if abs(goal - self.volume_open) < 0.01:
            changed, self.volume_open = self.volume_open != goal, goal
            return changed
        self.volume_open += (goal - self.volume_open) * (0.22 if self.main.motion_enabled else 1.0)
        return True

    def share_at(self, point: QPointF) -> float:
        rail = self.rail_rect()
        return max(0.0, min(1.0, (point.x() - rail.left()) / rail.width()))

    def ask_time(self) -> None:
        """Click the time at the left of the progress line to type exactly where to go: "1:30", "90", "1m30"."""
        t = self.main.t
        track = self.page.track()
        if track is None or not track.title:
            return
        text, ok = QInputDialog.getText(
            self, t("music_goto_title"), t("music_goto_label"), text=clock(track.now())
        )
        if not ok:
            return
        seconds = parse_time(text)
        if seconds is None:
            self.toast_text, self.toast_until = t("music_goto_bad"), monotonic() + 2.0
            self.update()
            return
        self.page.seek(seconds)

    def local(self, event) -> QPointF:
        return event.position() - QPointF(PAD, PAD)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (Qt name)
        if self.drag_from is not None and event.buttons() & Qt.MouseButton.LeftButton:
            here = event.globalPosition().toPoint()
            if (
                self.moved
                or (here - self.drag_from - self.frameGeometry().topLeft()).manhattanLength() > 4
            ):
                self.moved = True
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                target = here - self.drag_from
                self.free = (target.x(), target.y())
                self.follow()
            return
        if self.scrub is not None:
            self.scrub = self.share_at(self.local(event))
            self.update()
            return
        if self.volume_drag:
            self.page.set_volume(self.volume_share(self.local(event)))
            self.update()
            return
        if self.fold > 0.5:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            return
        here = self.local(event)
        found = next((n for n, r in self.buttons().items() if r.contains(here)), None)
        if found is None and (
            (self.volume_open > 0.5 and self.volume_rect().contains(here))
            or self.volume_icon_rect().contains(here)
        ):
            found = "volume"
        if found is None and (
            self.rail_rect().contains(here) or self.elapsed_rect().contains(here)
        ):
            found = "rail"
        if found is None and self.fold_rect().contains(self.local(event)):
            found = "fold"
        if found != self.hover:
            self.hover = found
            self.setCursor(
                Qt.CursorShape.PointingHandCursor if found else Qt.CursorShape.OpenHandCursor
            )
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt name)
        self.hover = None
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt name)
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.moved = False
        if self.fold <= 0.5:
            if self.fold_rect().adjusted(-4, -4, 4, 4).contains(self.local(event)):
                self.set_folded(True)
                return
            for name, rect in self.buttons().items():
                if rect.contains(self.local(event)):
                    self.page.press(name)
                    return
            if self.volume_icon_rect().contains(self.local(event)):
                level = self.page.level
                self.volume_until = monotonic() + 2.0
                self.page.set_volume(self.volume_before if level == 0 else 0.0)
                if level:
                    self.volume_before = level
                self.update()
                return
            if self.volume_open > 0.5 and self.volume_rect().contains(self.local(event)):
                self.volume_drag = True
                self.page.set_volume(self.volume_share(self.local(event)))
                self.update()
                return
            track = self.page.track()
            if track is not None and track.duration:
                if self.elapsed_rect().contains(self.local(event)):
                    self.ask_time()
                    return
                if self.rail_rect().contains(self.local(event)):
                    self.scrub = self.share_at(self.local(event))
                    self.update()
                    return
        # Anywhere else: drag the box where you like (a plain click on the folded button opens it).
        self.drag_from = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt name)
        if self.volume_drag:
            self.volume_drag = False
            self.volume_until = monotonic() + 2.0
            self.update()
            return
        if self.scrub is not None:
            share, self.scrub = self.scrub, None
            track = self.page.track()
            if track is not None and track.duration:
                self.page.seek(share * track.duration)
            self.update()
            return
        if self.drag_from is None:
            return
        self.drag_from = None
        if self.moved:
            self.remember_place()
        elif self.fold > 0.5:
            self.set_folded(False)
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt name)
        """Scroll over the box to move the lyrics earlier (up) or later (down) by 0.05 s a notch."""
        steps = event.angleDelta().y() / 120
        if not steps or self.fold > 0.5:
            return
        page = self.page
        page.offset = max(-1.5, min(1.5, round(page.offset + 0.05 * steps, 2)))
        try:
            self.main.store.set_preference("music_lyrics_offset", str(round(page.offset * 1000)))
        except FairyError:
            pass
        page.prefs_at = monotonic()  # Not read back from the store for a while
        self.toast_text, self.toast_until = "", monotonic() + 1.6
        self.update()
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (Qt name)
        """Double click on the open box: back to its place beside the island."""
        if self.fold <= 0.5 and self.free is not None:
            self.free = None
            self.remember_place()
            self.follow()

    def remember_place(self) -> None:
        value = "" if self.free is None else f"{self.free[0]},{self.free[1]}"
        try:
            self.main.store.set_preference("music_card_pos", value)
        except FairyError:
            pass

    # -- looks -------------------------------------------------------------------------------------

    def font_of(self, pixels: int, bold: bool = False) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(pixels)
        font.setBold(bold)
        return font

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt name)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        colors = self.main.colors
        track = self.page.track()
        painter.translate(PAD, PAD)
        self.stretch(painter)
        rect = QRectF(6, 6, self.width() - 2 * PAD - 12, self.height() - 2 * PAD - 12)
        radius = 24 - (24 - MINI / 2) * self.fold
        shape = QPainterPath()
        shape.addRoundedRect(rect, radius, radius)
        fill = QLinearGradient(rect.topLeft(), rect.bottomRight())
        glass = self.main.glass_alpha if self.main.quality != "Eco" else 255
        for stop, tone in ((0, colors.hover), (0.5, colors.sidebar), (1, colors.hero_end)):
            shade = QColor(tone)
            shade.setAlpha(min(255, glass))
            fill.setColorAt(stop, shade)
        painter.fillPath(shape, fill)
        edge = QLinearGradient(rect.topLeft(), rect.bottomRight())
        edge.setColorAt(0, QColor(colors.accent))
        edge.setColorAt(1, QColor(colors.violet))
        painter.setPen(QPen(edge, 1.2))
        painter.drawPath(shape)
        if self.fold > 0.55:  # Folded: just the note, breathing a little while it plays
            painter.setOpacity(min(1.0, (self.fold - 0.55) / 0.45))
            playing = track is not None and track.playing
            breath = 0.5 + 0.5 * sin(monotonic() * tau / 1.6) if playing else 0.0
            ring = QColor(colors.accent)
            ring.setAlphaF(0.18 + 0.22 * breath)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ring)
            painter.drawEllipse(rect.center(), MINI / 2 - 7 + 3 * breath, MINI / 2 - 7 + 3 * breath)
            pic = icon("music", colors.accent, 20, self.devicePixelRatioF())
            pic.paint(
                painter, QRectF(rect.center().x() - 11, rect.center().y() - 11, 22, 22).toRect()
            )
            return
        if self.fold > 0.0 or track is None or not track.title:
            return
        rect = QRectF(6, 6, CARD_WIDTH, CARD_HEIGHT)
        fold = self.fold_rect()
        if self.hover == "fold":
            painter.setPen(Qt.PenStyle.NoPen)
            soft = QColor(colors.text)
            soft.setAlpha(30)
            painter.setBrush(soft)
            painter.drawEllipse(fold)
        painter.setPen(
            QPen(QColor(colors.muted), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        painter.drawLine(
            QPointF(fold.center().x() - 4, fold.center().y()),
            QPointF(fold.center().x() + 4, fold.center().y()),
        )
        text_left = 46
        text_right = min(r.left() for r in self.buttons().values()) - 8
        self.elided(
            painter,
            track.title,
            QRectF(text_left, 17, text_right - text_left, 18),
            self.font_of(13, True),
            colors.text,
        )
        by = " · ".join(p for p in (track.artist, track.app) if p)
        self.elided(
            painter,
            by,
            QRectF(text_left, 35, text_right - text_left, 15),
            self.font_of(11),
            colors.muted,
        )
        for name, button in self.buttons().items():
            main = name == "playpause"
            if main or self.hover == name:
                painter.setPen(Qt.PenStyle.NoPen)
                tint = QColor(colors.accent)
                if not main:
                    tint.setAlpha(60)
                painter.setBrush(tint)
                painter.drawEllipse(button)
            glyph = ("pause" if track.playing else "play") if main else name
            pic = icon(glyph, colors.ink if main else colors.text, 16, self.devicePixelRatioF())
            pic.paint(painter, button.adjusted(6, 6, -6, -6).toRect())
        self.paint_lyrics(painter, track, rect)
        self.paint_volume(painter)
        if track.duration:
            self.paint_progress(painter, track, rect)

    def stretch(self, painter) -> None:
        """While it moves fast the whole box (text too) stretches along its direction and thins across, a little like
        water; the stretch follows the speed, so it shrinks back with a wobble when the pointer lets go."""
        vx, vy = self.vel
        speed = hypot(vx, vy)
        if not self.liquid or speed < 20:
            return
        pull = min(0.16, speed / 9000)
        centre = QPointF((self.width() - 2 * PAD) / 2, (self.height() - 2 * PAD) / 2)
        painter.translate(centre)
        painter.rotate(degrees(atan2(vy, vx)))
        painter.scale(1.0 + pull, 1.0 - 0.7 * pull)
        painter.rotate(-degrees(atan2(vy, vx)))
        painter.translate(-centre)

    def elided(self, painter, text, rect, font, color) -> None:
        painter.setFont(font)
        painter.setPen(QColor(color))
        shown = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, int(rect.width()))
        painter.drawText(
            rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), shown
        )

    def paint_lyrics(self, painter, track, rect) -> None:
        colors = self.main.colors
        t = self.main.t
        area = QRectF(rect.left() + 14, rect.top() + 56, rect.width() - 28, 62)
        lines = self.page.lyrics.lines
        if not lines:
            message = "music_lyrics_none" if self.page.allowed else "music_lyrics_off"
            self.elided_center(painter, t(message), area, self.font_of(12), colors.muted)
            return
        now = track.now() + self.page.offset
        words, elapsed, span = line_timing(lines, now)
        clock_now = monotonic()
        if words != self.shown:
            self.before, self.before_at = (
                self.shown,
                clock_now,
            )  # The old line fades out as the new one starts
            self.shown = words
        fading = self.before and clock_now - self.before_at < FADE
        line_area = QRectF(area.left(), area.top(), area.width(), 34)
        if fading:
            gone = (clock_now - self.before_at) / FADE
            self.rest_line(
                painter, self.before, line_area.translated(0, -7 * gone), 0.6 * (1.0 - gone) ** 2
            )
        if not words:
            self.elided_center(painter, "♪", area, self.font_of(20, True), colors.muted)
        else:
            self.pop_line(painter, words, line_area, elapsed, span)
        last = span * (1.0 - 1.0 / max(1, len(words))) + POP + FLASH
        toast = monotonic() < self.toast_until
        if toast:
            self.elided_center(
                painter,
                self.toast_text or t("music_shift", s=f"{self.page.offset:+.2f}"),
                QRectF(area.left(), area.top() - 8, area.width(), 14),
                self.font_of(10),
                colors.accent,
            )
        self.animating = toast or bool(fading) or (bool(words) and 0.0 <= elapsed < last)
        ahead = lyric_next(lines, now)
        if ahead:
            dim = QColor(colors.muted)
            dim.setAlphaF(0.8)
            self.elided_center(
                painter,
                ahead,
                QRectF(area.left(), area.top() + 40, area.width(), 20),
                self.font_of(12),
                dim,
            )

    def elided_center(self, painter, text, rect, font, color) -> None:
        painter.setFont(font)
        painter.setPen(QColor(color))
        shown = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, int(rect.width()))
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), shown)

    def layout(self, words, width):
        """The words of a line fitted to the width, with each word's path and its place in the line; done once per line."""
        key = (words, round(width))
        found = self.layouts.get(key)
        if found is not None:
            return found
        size = 19
        font = self.font_of(size, True)
        while size > 12 and QFontMetrics(font).horizontalAdvance(words) > width:
            size -= 1
            font = self.font_of(size, True)
        metrics = QFontMetrics(font)
        text = "".join(split_words(words))
        if (
            metrics.horizontalAdvance(text) > width
        ):  # Still too long: the end is cut, the words keep their places
            text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, int(width))
        total = metrics.horizontalAdvance(text)
        baseline = (metrics.ascent() - metrics.descent()) / 2
        letters = max(1, len(text.replace(" ", "")))
        items, position, done = [], 0, 0
        for token in split_words(text):
            word = token.rstrip()
            x = -total / 2 + metrics.horizontalAdvance(text[:position])
            path = QPainterPath()
            path.addText(QPointF(x, baseline), font, word)
            items.append((path, path.boundingRect().center(), done / letters))
            position += len(token)
            done += len(word)
        if len(self.layouts) > 6:
            self.layouts.clear()
        self.layouts[key] = items
        return items

    def rest_line(self, painter, words, rect, alpha) -> None:
        """A finished line, fully lit and still, fading away."""
        painter.save()
        painter.translate(rect.center())
        painter.setOpacity(max(0.0, alpha) * 0.7)
        painter.setPen(Qt.PenStyle.NoPen)
        lit = QColor(self.main.colors.text)
        for path, _centre, _share in self.layout(words, rect.width()):
            painter.fillPath(path, lit)
        painter.restore()

    def pop_line(self, painter, words, rect, elapsed, span) -> None:
        """The words ease in one after another as they are sung: each rises a few pixels, grows a little and fades in,
        with a soft flash of light that rests as a faint glow. Words not sung yet wait as a faint outline."""
        colors = self.main.colors
        faint = QColor(colors.muted)
        faint.setAlphaF(0.28)
        accent = QColor(colors.accent)
        painter.save()
        painter.translate(rect.center())
        painter.setPen(Qt.PenStyle.NoPen)
        for path, centre, share in self.layout(words, rect.width()):
            age = elapsed - span * share
            if age < 0:
                painter.fillPath(path, faint)
                continue
            grow = min(1.0, age / POP)
            ease = 1.0 - (1.0 - grow) ** 3  # Smooth out, no overshoot
            soft = 1.0 + 0.04 * sin(grow * pi)  # Only the barest swell on the way
            scale = (0.88 + 0.12 * ease) * soft
            flash = max(0.0, 1.0 - age / FLASH) ** 2
            painter.save()
            painter.translate(centre.x(), centre.y() + 4 * (1.0 - ease))
            painter.scale(scale, scale)
            painter.translate(-centre)
            painter.setOpacity(min(1.0, age / 0.18))
            halo = QColor(accent)
            halo.setAlphaF(0.10 + 0.22 * flash)
            painter.setPen(
                QPen(
                    halo,
                    5.0,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.fillPath(
                path,
                QColor(colors.text).lighter(100 + round(25 * flash))
                if flash < 0.3
                else accent.lighter(112),
            )
            painter.restore()
        painter.restore()

    def paint_progress(self, painter, track, rect) -> None:
        colors = self.main.colors
        y = rect.bottom() - 14
        left, right = rect.left() + 46, rect.right() - 46
        scrubbing = self.scrub is not None
        painter.setPen(Qt.PenStyle.NoPen)
        rail = QColor(colors.muted)
        rail.setAlpha(60)
        painter.setBrush(rail)
        thick = 5.0 if scrubbing or self.hover == "rail" else 3.0
        painter.drawRoundedRect(
            QRectF(left, y - thick / 2, right - left, thick), thick / 2, thick / 2
        )
        share = self.scrub if scrubbing else min(1.0, track.now() / track.duration)
        painter.setBrush(QColor(colors.accent))
        painter.drawRoundedRect(
            QRectF(left, y - thick / 2, (right - left) * share, thick), thick / 2, thick / 2
        )
        if scrubbing or self.hover == "rail":
            painter.drawEllipse(QPointF(left + (right - left) * share, y), 5.5, 5.5)
        shown = self.scrub * track.duration if scrubbing else track.now()
        painter.setPen(QColor(colors.accent if scrubbing else colors.muted))
        painter.setFont(self.font_of(10, scrubbing))
        painter.drawText(
            QRectF(rect.left() + 8, y - 8, 34, 16),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            clock(shown),
        )
        painter.setPen(QColor(colors.muted))
        painter.setFont(self.font_of(10))
        painter.drawText(
            QRectF(right + 6, y - 8, 36, 16),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            clock(track.duration),
        )

    def paint_volume(self, painter) -> None:
        colors = self.main.colors
        level = self.page.level
        icon_rect = self.volume_icon_rect()
        pic = icon(
            "mute" if level == 0 else "volume",
            colors.accent if self.hover == "volume" else colors.muted,
            16,
            self.devicePixelRatioF(),
        )
        pic.paint(
            painter, QRectF(icon_rect.center().x() - 9, icon_rect.center().y() - 9, 18, 18).toRect()
        )
        if self.volume_open < 0.05:
            return
        painter.save()
        painter.setOpacity(painter.opacity() * self.volume_open)
        rect = self.volume_rect().adjusted(6, 0, -6, 0)
        y = rect.center().y()
        faint = QColor(colors.muted)
        faint.setAlpha(70)
        painter.setPen(QPen(faint, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        x = rect.left() + rect.width() * level
        painter.setPen(
            QPen(QColor(colors.accent), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        painter.drawLine(QPointF(rect.left(), y), QPointF(x, y))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors.text))
        painter.drawEllipse(
            QPointF(x, y), 5.5 if self.volume_drag else 4.5, 5.5 if self.volume_drag else 4.5
        )
        painter.restore()
