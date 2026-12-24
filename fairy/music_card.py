"""A small box beside the Dynamic Island that pops up when music starts: the song, three buttons and a bigger lyric
that fills with light as it is sung, like karaoke.

It looks like the Island (`island_view`), lit by the colours of the song's picture; folded, only the picture is left,
as a drop beside the Island. It is its own little window that follows the island (like the camera box) and sits on the right of it, or on the left
when the camera box already is there or there is no room. It reads only what island_music.MusicState already
reads (the title, artist and position Windows reports); nothing extra leaves the PC.
"""

from math import atan2, degrees, hypot, pi, sin
from time import monotonic

from PySide6.QtCore import QEasingCurve, QEvent, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication, QInputDialog, QWidget

from .core import FairyError
from .icons import icon
from .island import CLOSED_HEIGHT, EXPANDED_WIDTH, OPEN_RADIUS, mix
from .island_music import clock, line_timing, lyric_next, parse_time, split_words
from .island_view import EDGE, INK, blend, rim_brush, soft_rect
from .loader25d import cover_tones

CARD_WIDTH = EXPANDED_WIDTH
CARD_HEIGHT = 106  # And the room for the lyrics, see `lyrics_height`
INSIDE = 14  # Between the edge of the box and what is in it
COVER = 44  # The song's picture
LYRICS_TOP = 6 + INSIDE + COVER + 8
GAP = 8  # Between the island and the box
SLIDE = 26  # How far it slides in from the island
POP = 0.5  # Seconds a word takes to ease into place
FLASH = 0.9  # Seconds its first soft flash of light takes to settle
RISE = 0.3  # Seconds a new line takes to come up from below
FADE = 0.2  # Seconds the line that was sung fades away
LINGER = 6.0  # Seconds it stays after the music stops or pauses
BUTTON = 34
PAD = 18  # Clear margin round the box, so it has room to stretch like a drop while it is dragged
VOLUME_WIDTH = 68  # The open slider, in pixels
MINI = CLOSED_HEIGHT  # The folded box: a drop as high as the closed island


def readable(tone: QColor) -> QColor:
    """The colour, lighter if it must be to be seen on black and to carry a dark sign."""
    amount = 0.0
    seen = tone
    while 0.2126 * seen.redF() + 0.7152 * seen.greenF() + 0.0722 * seen.blueF() < 0.6 and amount < 1:
        amount += 0.1
        seen = mix(tone, "#FFFFFF", amount)
    return seen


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
        self.tall = 0.0  # 1 with room for the lyrics, 0 for only a short note about them
        self.flush = False  # The island touches the screen's top edge and so does the box: square corners there
        self.cover_song, self.cover_data, self.cover = None, b"", None
        self.tones = QColor(INK.accent), QColor(INK.violet)
        self.apply_fold()
        self.fold_glide = QVariantAnimation(self, duration=300)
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

    def lyrics_height(self) -> float:
        return blend(self.tall, 20, 54)

    def lyric_area(self) -> QRectF:
        return QRectF(6, LYRICS_TOP - 6, CARD_WIDTH, self.lyrics_height() + 10)

    def fit_lyrics(self) -> bool:
        """The box is lower for a song without lyrics; True while its height is still moving."""
        lyrics = self.page.lyrics
        goal = self.tall if lyrics.busy else float(bool(lyrics.lines))  # Between two songs it stays as it is
        if goal == self.tall:
            return False
        step = (goal - self.tall) * 0.2
        near = abs(goal - self.tall) < 0.01 or not (self.isVisible() and self.main.motion_enabled)
        self.tall = goal if near else self.tall + step
        self.apply_fold()
        self.follow()
        return True

    def frame(self) -> None:
        """Repaint only the lyric area while words move; the rest (the progress line) a few times a second."""
        self.ticks += 1
        moving = self.glide_volume() | self.fit_lyrics() | (monotonic() < self.toast_until + 0.1)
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
        self.fit_lyrics()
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
            self.flush = False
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
            self.flush = False
        else:
            x = rect.right() + 1 + GAP - 6 if self.side == 1 else rect.left() - GAP + 6 - bw
            self.flush = self.island.flush
            x += slide
        x = max(area.left(), min(area.right() - bw + 1, x))
        y = max(area.top() - 6, min(area.bottom() - bh, y))  # The box begins 6 px inside the window's margin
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
        full = (CARD_WIDTH + 12 + 2 * PAD, CARD_HEIGHT + self.lyrics_height() + 12 + 2 * PAD)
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
            # Opening springs a little too far and back, as the island does; folding does not.
            curve = QEasingCurve(QEasingCurve.Type.OutCubic if folded else QEasingCurve.Type.OutBack)
            curve.setOvershoot(0.7)
            self.fold_glide.setEasingCurve(curve)
            self.fold_glide.setStartValue(self.fold)
            self.fold_glide.setEndValue(1.0 if folded else 0.0)
            self.fold_glide.start()
        else:
            self.fold = 1.0 if folded else 0.0
            self.apply_fold()
            self.follow()
            self.update()

    def buttons(self) -> dict[str, QRectF]:
        middle, right, found = 6 + INSIDE + COVER / 2, 6 + CARD_WIDTH - INSIDE, {}
        for name, size in (("next", BUTTON), ("playpause", 38), ("previous", BUTTON)):
            found[name] = QRectF(right - size, middle - size / 2, size, size)
            right -= size + 2
        return found

    # The last row: the volume, the time, the progress line, the length and the button that folds the box.

    def row_y(self) -> float:
        return LYRICS_TOP + self.lyrics_height() + 17

    def volume_icon_rect(self) -> QRectF:
        return QRectF(6 + INSIDE - 3, self.row_y() - 11, 26, 22)

    def volume_rect(self) -> QRectF:
        """The volume slider (of the player itself): press or drag anywhere on it. It is only the speaker until the
        pointer comes near it, then the progress line makes room; it folds back when it has not been used for a moment."""
        return QRectF(6 + INSIDE + 24, self.row_y() - 11, VOLUME_WIDTH * self.volume_open, 22)

    def elapsed_rect(self) -> QRectF:
        return QRectF(self.volume_rect().right(), self.row_y() - 10, 36, 20)

    def fold_rect(self) -> QRectF:
        return QRectF(6 + CARD_WIDTH - INSIDE - 22, self.row_y() - 11, 22, 22)

    def total_rect(self) -> QRectF:
        return QRectF(self.fold_rect().left() - 42, self.row_y() - 10, 38, 20)

    def rail_rect(self) -> QRectF:
        """The progress line with room above and below it to hit: click or drag anywhere on it to jump there."""
        left = self.elapsed_rect().right() + 8
        return QRectF(left, self.row_y() - 10, self.total_rect().left() - 8 - left, 20)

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
            if self.fold_rect().adjusted(-2, -4, 4, 4).contains(self.local(event)):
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
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        return font

    def set_cover(self, song, data: bytes) -> None:
        """Take the song's picture and the two colours the box is lit with; the Island's own without a picture."""
        if data == self.cover_data or (not data and song == self.cover_song):
            return  # Windows is not asked for the picture while the song is paused
        self.cover_song = song
        self.cover_data = data
        image = QImage.fromData(data) if data else QImage()
        self.cover = None if image.isNull() else image
        self.tones = QColor(INK.accent), QColor(INK.violet)
        if self.cover is not None:
            found = sorted(cover_tones(self.cover, INK, 5), key=lambda tone: tone.saturationF(), reverse=True)
            if found[0].saturationF() > 0.2:  # A grey picture has no colour to give
                self.tones = readable(found[0]), readable(found[-1] if found[-1].saturationF() > 0.2 else found[1])

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt name)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        track = self.page.track()
        named = track is not None and bool(track.title)
        self.set_cover((track.title, track.artist) if named else None, track.cover if named else b"")
        fold = max(0.0, min(1.0, self.fold))
        painter.translate(PAD, PAD)
        self.stretch(painter)
        rect = QRectF(6, 6, self.width() - 2 * PAD - 12, self.height() - 2 * PAD - 12)
        line = rect.adjusted(0.75, 0.75, -0.75, -0.75)
        shape = soft_rect(line, blend(fold, OPEN_RADIUS, MINI / 2), square_top=self.flush)
        rich = self.main.quality != "Eco"
        body = QColor(INK.shell)
        body.setAlpha(self.main.glass_alpha if rich else 255)
        painter.fillPath(shape, body)
        playing = named and track.playing
        first, second = self.tones
        if rich and fold < 1:  # The picture's colours fall softly into the box
            for tone, at, strength in ((first, line.topLeft(), 0.30), (second, line.bottomRight(), 0.20)):
                light = QRadialGradient(at, CARD_WIDTH * 0.62)
                near, far = QColor(tone), QColor(tone)
                near.setAlphaF(strength * (1 - fold) * (1.0 if playing else 0.5))
                far.setAlphaF(0.0)
                light.setColorAt(0, near)
                light.setColorAt(1, far)
                painter.fillPath(shape, light)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(EDGE, 1.2))
        painter.drawPath(shape)
        if playing and fold < 1:  # The rim is lit while something plays, as the Island's is while Fairy works
            painter.setPen(QPen(rim_brush(line, first, second, 0.85 * (1 - fold), 200), 1.6))
            painter.drawPath(shape)
        painter.save()
        painter.setClipPath(shape, Qt.ClipOperation.IntersectClip)
        if named and fold < 0.4:
            painter.setOpacity(1 - fold / 0.4)
            self.paint_song(painter, track)
            painter.setOpacity(1.0)
        # The picture travels: in the corner of the open box, all there is of the folded one.
        end = QPointF(6 + MINI / 2, 6 + MINI / 2)  # The middle of the folded box
        small = QRectF(end.x() - 13, end.y() - 13, 26, 26)
        open_at = QRectF(6 + INSIDE, 6 + INSIDE, COVER, COVER)
        place = QRectF(
            blend(fold, open_at.x(), small.x()),
            blend(fold, open_at.y(), small.y()),
            blend(fold, COVER, 26),
            blend(fold, COVER, 26),
        )
        self.paint_cover(painter, place, blend(fold, 12, 13), playing)
        painter.restore()
        if fold > 0.6 and named and track.duration:  # Folded, a ring shows how far the song is
            painter.setOpacity((fold - 0.6) / 0.4)
            ring = QRectF(end.x() - 16, end.y() - 16, 32, 32)
            painter.setPen(QPen(QColor(255, 255, 255, 40), 2.2))
            painter.drawEllipse(ring)
            painter.setPen(QPen(first, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring, 90 * 16, -round(360 * 16 * min(1.0, track.now() / track.duration)))

    def paint_cover(self, painter, place: QRectF, radius: float, playing: bool) -> None:
        shape = QPainterPath()
        shape.addRoundedRect(place, radius, radius)
        if self.cover is None:
            fill = QLinearGradient(place.topLeft(), place.bottomRight())
            fill.setColorAt(0, mix(INK.accent, INK.shell, 0.55))
            fill.setColorAt(1, mix(INK.violet, INK.shell, 0.55))
            painter.fillPath(shape, fill)
            size = round(place.width() * 0.5)
            icon("music", INK.text, size, self.devicePixelRatioF()).paint(
                painter,
                round(place.center().x() - size / 2),
                round(place.center().y() - size / 2),
                size,
                size,
            )
        else:
            side = min(self.cover.width(), self.cover.height())  # Its middle square; a video's picture is wide
            middle = QRectF((self.cover.width() - side) / 2, (self.cover.height() - side) / 2, side, side)
            painter.save()
            painter.setClipPath(shape, Qt.ClipOperation.IntersectClip)
            painter.drawImage(place, self.cover, middle)
            painter.restore()
        if not playing:
            painter.fillPath(shape, QColor(0, 0, 0, 90))

    def paint_song(self, painter, track) -> None:
        """Everything of the open box but the picture."""
        left = 6 + INSIDE + COVER + 10
        room = min(r.left() for r in self.buttons().values()) - 8 - left
        toast = monotonic() < self.toast_until
        by = " · ".join(p for p in (track.artist, track.app) if p)
        if toast:
            by = self.toast_text or self.main.t("music_shift", s=f"{self.page.offset:+.2f}")
        bold, small = self.font_of(15, True), self.font_of(13)
        self.elided(painter, track.title, QRectF(left, 6 + INSIDE, room, 23), bold, INK.text)
        self.elided(
            painter, by, QRectF(left, 6 + INSIDE + 23, room, 20), small, self.tones[0] if toast else INK.muted
        )
        dpr = self.devicePixelRatioF()
        for name, button in self.buttons().items():
            main = name == "playpause"
            painter.setPen(Qt.PenStyle.NoPen)
            if main:
                painter.setBrush(self.tones[0].lighter(112) if self.hover == name else self.tones[0])
                painter.drawEllipse(button)
            elif self.hover == name:
                painter.setBrush(QColor(255, 255, 255, 51))
                painter.drawEllipse(button)
            glyph = ("pause" if track.playing else "play") if main else name
            picture = icon(glyph, INK.ink if main else INK.text, 18, dpr)
            picture.paint(painter, round(button.center().x() - 9), round(button.center().y() - 9), 18, 18)
        self.paint_lyrics(painter, track)
        self.paint_volume(painter)
        if track.duration:
            self.paint_progress(painter, track)
        fold = self.fold_rect()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 51 if self.hover == "fold" else 31))
        painter.drawEllipse(fold)
        painter.setPen(QPen(QColor(INK.text), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        middle = fold.center()
        painter.drawLine(QPointF(middle.x() - 4, middle.y()), QPointF(middle.x() + 4, middle.y()))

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

    def paint_lyrics(self, painter, track) -> None:
        area = QRectF(6 + INSIDE, LYRICS_TOP, CARD_WIDTH - 2 * INSIDE, self.lyrics_height())
        lines = self.page.lyrics.lines
        if not lines:
            message = "none" if self.page.allowed else "off"
            if self.page.lyrics.busy:
                message = "finding"
            self.elided_center(
                painter, self.main.t("music_lyrics_" + message), area, self.font_of(13), INK.muted
            )
            self.animating = False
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
        rise = min(1.0, (clock_now - self.before_at) / RISE) if self.main.motion_enabled else 1.0
        rise = 1.0 - (1.0 - rise) ** 3
        fading = self.before and clock_now - self.before_at < FADE
        line_area = QRectF(area.left(), area.top(), area.width(), 34)
        if fading:
            gone = (clock_now - self.before_at) / FADE
            self.rest_line(
                painter,
                self.before,
                self.room_for(self.before, area, line_area).translated(0, -12 * gone),
                0.6 * (1.0 - gone) ** 2,
            )
        two_rows = False
        if not words:
            self.elided_center(painter, "♪", line_area, self.font_of(20, True), INK.muted)
        else:
            place = self.room_for(words, area, line_area)
            two_rows = place is area
            self.pop_line(painter, words, place.translated(0, 16 * (1.0 - rise)), elapsed, span)
        last = span * (1.0 - 1.0 / max(1, len(words))) + POP + FLASH
        self.animating = rise < 1.0 or bool(fading) or (bool(words) and 0.0 <= elapsed < last)
        ahead = "" if two_rows else lyric_next(lines, now)
        if ahead:
            dim = QColor(INK.muted)
            dim.setAlphaF(0.85 * rise)
            below = QRectF(area.left(), area.top() + 34 + 8 * (1.0 - rise), area.width(), 20)
            self.elided_center(painter, ahead, below, self.font_of(13), dim)

    def room_for(self, words, area, line_area):
        """A line that needs two rows takes the place of the next line too."""
        return area if words and self.layout(words, area.width())[1] else line_area

    def elided_center(self, painter, text, rect, font, color) -> None:
        painter.setFont(font)
        painter.setPen(QColor(color))
        shown = QFontMetrics(font).elidedText(text, Qt.TextElideMode.ElideRight, int(rect.width()))
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), shown)

    def layout(self, words, width):
        """(the words with their paths and their place in the line, whether they need two rows); done once per line."""
        key = (words, round(width))
        found = self.layouts.get(key)
        if found is not None:
            return found
        tokens = split_words(words)

        def measure(size, *rows):
            metrics = QFontMetrics(self.font_of(size, True))
            return max(metrics.horizontalAdvance("".join(row)) for row in rows)

        rows = [tokens]
        size = next((s for s in range(20, 15, -1) if measure(s, tokens) <= width), None)
        if size is None and len(tokens) > 1:  # Two rows of about the same length
            cut = min(range(1, len(tokens)), key=lambda at: measure(16, tokens[:at], tokens[at:]))
            rows = [tokens[:cut], tokens[cut:]]
        if size is None:
            size = next((s for s in range(17, 12, -1) if measure(s, *rows) <= width), 12)
        font = self.font_of(size, True)
        metrics = QFontMetrics(font)
        letters = max(1, sum(len(token.rstrip()) for token in tokens))
        items, done = [], 0
        for index, row in enumerate(rows):
            text = "".join(row)
            if metrics.horizontalAdvance(text) > width:  # Still too long: the end is cut
                text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, int(width))
                row = split_words(text)
            left = -metrics.horizontalAdvance(text) / 2
            baseline = (metrics.ascent() - metrics.descent()) / 2 + (index - (len(rows) - 1) / 2) * 26
            position = 0
            for token in row:
                word = token.rstrip()
                path = QPainterPath()
                path.addText(QPointF(left + metrics.horizontalAdvance(text[:position]), baseline), font, word)
                items.append((path, path.boundingRect().center(), done / letters))
                position += len(token)
                done += len(word)
        if len(self.layouts) > 6:
            self.layouts.clear()
        self.layouts[key] = items, len(rows) > 1
        return self.layouts[key]

    def rest_line(self, painter, words, rect, alpha) -> None:
        """A finished line, fully lit and still, fading away."""
        painter.save()
        painter.translate(rect.center())
        painter.setOpacity(painter.opacity() * max(0.0, alpha) * 0.7)
        painter.setPen(Qt.PenStyle.NoPen)
        lit = QColor(INK.text)
        for path, _centre, _share in self.layout(words, rect.width())[0]:
            painter.fillPath(path, lit)
        painter.restore()

    def pop_line(self, painter, words, rect, elapsed, span) -> None:
        """The words ease in one after another as they are sung: each rises a few pixels, grows a little and fades in,
        with a soft flash of light that rests as a faint glow. Words not sung yet wait as a faint outline."""
        faint = QColor(255, 255, 255, 82)
        accent, still = self.tones[0], painter.opacity()
        painter.save()
        painter.translate(rect.center())
        painter.setPen(Qt.PenStyle.NoPen)
        for path, centre, share in self.layout(words, rect.width())[0]:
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
            painter.setOpacity(still * min(1.0, age / 0.18))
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
                mix(INK.text, accent, 0.8 * flash),
            )
            painter.restore()
        painter.restore()

    def paint_progress(self, painter, track) -> None:
        rail = self.rail_rect()
        y, tone = rail.center().y(), self.tones[0]
        scrubbing = self.scrub is not None
        touched = scrubbing or self.hover == "rail"
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 41))
        thick = 7.0 if touched else 5.0
        painter.drawRoundedRect(QRectF(rail.left(), y - thick / 2, rail.width(), thick), thick / 2, thick / 2)
        share = self.scrub if scrubbing else min(1.0, track.now() / track.duration)
        painter.setBrush(tone)
        done = QRectF(rail.left(), y - thick / 2, max(thick, rail.width() * share), thick)
        painter.drawRoundedRect(done, thick / 2, thick / 2)
        if touched:
            painter.setBrush(QColor(INK.text))
            painter.drawEllipse(QPointF(rail.left() + rail.width() * share, y), 6, 6)
        shown = self.scrub * track.duration if scrubbing else track.now()
        painter.setFont(self.font_of(12, True))
        painter.setPen(tone if touched else QColor(INK.muted))
        middle = Qt.AlignmentFlag.AlignVCenter
        painter.drawText(self.elapsed_rect(), int(Qt.AlignmentFlag.AlignRight | middle), clock(shown))
        painter.setPen(QColor(INK.muted))
        painter.drawText(self.total_rect(), int(Qt.AlignmentFlag.AlignLeft | middle), clock(track.duration))

    def paint_volume(self, painter) -> None:
        level = self.page.level
        place = self.volume_icon_rect()
        picture = icon(
            "mute" if level == 0 else "volume",
            INK.text if self.hover == "volume" else INK.muted,
            18,
            self.devicePixelRatioF(),
        )
        picture.paint(painter, round(place.center().x() - 9), round(place.center().y() - 9), 18, 18)
        if self.volume_open < 0.05:
            return
        painter.save()
        painter.setOpacity(painter.opacity() * self.volume_open)
        rect = self.volume_rect().adjusted(6, 0, -6, 0)
        y = rect.center().y()
        painter.setPen(QPen(QColor(255, 255, 255, 41), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        x = rect.left() + rect.width() * level
        painter.setPen(QPen(QColor(INK.text), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(rect.left(), y), QPointF(x, y))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(INK.text))
        painter.drawEllipse(QPointF(x, y), 6, 6)
        painter.restore()
