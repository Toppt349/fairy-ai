"""Top-level desktop companion: a black floating capsule that opens into one card for each situation.

`scene` picks the card, `face` what the closed capsule shows, `place` gives both their size and shape on every frame.
The look (colours, the soft corner, the painted parts) is in `island_view.py`.
"""

import ctypes
import re
from ctypes import wintypes
from math import acos, atan2, ceil, cos, hypot, pi, sin, tanh, tau
from time import monotonic
from types import SimpleNamespace

from PySide6.QtCore import (
    QEasingCurve,
    QElapsedTimer,
    QEvent,
    QMimeData,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QImage,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRegion,
    QShortcut,
    QTextBlockFormat,
    QTextCursor,
    QTextDocument,
    QTextLayout,
    QTextOption,
)
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import desktop_control as control
from . import effects, island_pixels, loader25d, previews, thinking3d
from .companion import idle_seconds
from .core import FairyError
from .eye_motion import AnimatedEye
from .fullscreen import full_screen_app
from .icons import icon
from .idle_stage import Stage
from .island_music import MusicState
from .island_view import (
    EDGE,
    INK,
    OK,
    WARN,
    Answer,
    Switch,
    Wave,
    blend,
    island_style,
    press,
    rim_brush,
    soft_rect,
)
from .rich_text import show_markdown
from .spring import Spring
from .thai_text import plain, word_breaks
from .widgets import append_sources, button, enable_source_links
from .window_tools import (
    live_control,
    live_muted,
    live_session_active,
    speaks,
    toggle_live_session,
    toggle_speech,
)

CLOSED_HEIGHT = 38
IDLE_WIDTH = 84  # Closed with nothing to tell: only the eye
WORDS_MAX = 300  # The most room words get on the closed capsule
EXPANDED_WIDTH = 360
PAD = 14  # Between the card and the edge of the Island
OPEN_RADIUS = 32
EYE_CLOSED, EYE_OPEN = 26, 42
FACE_GONE = 0.35  # How far open the Island is when the closed face gives way to the card
BUTTON_HEIGHT = 38
FIELD_HEIGHT = EYE_OPEN  # They stand side by side
ROUND, BESIDE = 34, 8  # A round button and the space before it
FOCUS_GRACE = (
    6.0  # Seconds an empty, focused prompt keeps the island open once the pointer has left
)
DROP_WIDTH, DROP_HEIGHT = 310, 84  # The size the capsule stretches to for a dropped file
MAGNET_RANGE = 140  # Pixels around the island where a dragged file makes it open early
NOTICE_SECONDS = 2600
MARKS = re.compile(r"[*`]+|^#+ ", re.MULTILINE)  # Markdown in an answer that is still being written
REPLY_STAY = 7500  # Milliseconds a finished answer stays open
REPLY_FRESH = 120  # Seconds an answer (or why it failed) is what the island opens with
TOP_GAP = 8  # Default space between the screen's top edge and the island; 0 is flush with the edge
TOP_GAP_MAX = 48
HOVER_MARGIN = 8
HOVER_DELAY = 240  # Long enough that passing over it on the way to a browser tab does not open it
REPLY_MAX_HEIGHT = 118  # Four compact lines (scrollable when longer)
PEEK_ROWS = 2  # Lines of an answer on the card that opens by itself
# The rim takes the colour of what matters right now; nothing glows while Fairy is idle.
AURA = {
    "listening": OK,  # The microphone takes requests without the name
    "camera": WARN,  # The camera is live (a privacy signal, with the small camera beside the island)
    "control": WARN,  # Fairy uses the mouse and the keyboard
    "working": INK.accent,
    "complete": OK,  # A reply just finished (fades back after a few seconds)
    "hand": INK.accent,  # Hand control is on and following the hand
    "hand_paused": "#8FA3B8",  # Hand control is on but paused
}
# The colour at the other side of the rim
PARTNER = {OK: INK.accent, INK.accent: INK.violet, WARN: "#FF8F5C"}


class NoHands:
    """What the island sees of hand control before the camera service exists."""

    enabled = False
    controller = SimpleNamespace(paused=True, label="", cursor=(0.5, 0.5))


NO_HANDS = NoHands()
SHINE_MS = 950
DROWSY_AFTER = 180  # Seconds without the user touching the PC before the island gets sleepy
STRETCH_SPEED = 1800  # Pointer speed (pixels a second) at which the island is stretched the most
# Press compression in logical pixels, and the stop button that buds off the capsule as a drop of its own.
SQUISH_WIDTH = 14
SQUISH_HEIGHT = 5
BUD_RADIUS = 19
BUD_GAP = 8
BRIDGE_REACH = 1.3


def metaball(c1, r1, c2, r2, *, spread=0.5, handle=2.4):
    """Bezier neck between two circles, empty once they are far enough apart."""
    d = hypot(c2.x() - c1.x(), c2.y() - c1.y())
    if r1 <= 0 or r2 <= 0 or d <= abs(r1 - r2) or d > r1 + r2 * BRIDGE_REACH:
        return None

    def clamp_acos(value):
        return acos(max(-1.0, min(1.0, value)))

    u1 = u2 = 0.0
    if d < r1 + r2:
        u1 = clamp_acos((r1 * r1 + d * d - r2 * r2) / (2 * r1 * d))
        u2 = clamp_acos((r2 * r2 + d * d - r1 * r1) / (2 * r2 * d))
    between = atan2(c2.y() - c1.y(), c2.x() - c1.x())
    widest = clamp_acos((r1 - r2) / d)
    a1 = between + u1 + (widest - u1) * spread
    a2 = between - u1 - (widest - u1) * spread
    a3 = between + pi - u2 - (pi - u2 - widest) * spread
    a4 = between - pi + u2 + (pi - u2 - widest) * spread

    def at(center, radius, angle):
        return QPointF(center.x() + radius * cos(angle), center.y() + radius * sin(angle))

    p1, p2, p3, p4 = at(c1, r1, a1), at(c1, r1, a2), at(c2, r2, a3), at(c2, r2, a4)
    reach = min(spread * handle, hypot(p1.x() - p3.x(), p1.y() - p3.y()) / (r1 + r2))
    reach *= min(1.0, d * 2 / (r1 + r2))
    path = QPainterPath(p1)
    path.cubicTo(at(p1, r1 * reach, a1 - pi / 2), at(p3, r2 * reach, a3 + pi / 2), p3)
    path.lineTo(p4)
    path.cubicTo(at(p4, r2 * reach, a4 - pi / 2), at(p2, r1 * reach, a2 + pi / 2), p2)
    path.closeSubpath()
    return path


def first_rows(text, font, width, rows=PEEK_ROWS):
    """As much of `text` as fits in `rows` lines, with "…" when there is more."""
    text = word_breaks(text)
    layout = QTextLayout(text, font)
    layout.beginLayout()
    start = 0
    for _ in range(rows):
        line = layout.createLine()
        if not line.isValid():
            return text
        line.setLineWidth(width)
        start = line.textStart()
    layout.endLayout()
    return text[:start] + QFontMetrics(font).elidedText(text[start:], Qt.TextElideMode.ElideRight, width)


def stop_icon(color, dpr):
    pix = QPixmap(round(16 * dpr), round(16 * dpr))
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawRoundedRect(QRectF(4, 4, 8, 8), 2.2, 2.2)
    p.end()
    return QIcon(pix)


def mix(base, other, amount):
    """`base` moved `amount` (0..1) of the way toward `other`; `base` itself when there is no other colour."""
    if other is None or amount <= 0:
        return QColor(base)
    a, b = QColor(base).toRgb(), QColor(other).toRgb()
    k = min(1.0, amount)
    return QColor(
        round(a.red() + (b.red() - a.red()) * k),
        round(a.green() + (b.green() - a.green()) * k),
        round(a.blue() + (b.blue() - a.blue()) * k),
        round(a.alpha() + (b.alpha() - a.alpha()) * k),
    )


class ReplyBrowser(QTextBrowser):
    veil = 0.0

    def loadResource(self, type_, name):
        return None

    def createMimeDataFromSelection(self):
        data = QMimeData()
        data.setText(plain(self.textCursor().selection().toPlainText()))
        return data

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.veil:
            tint = QColor(INK.accent)
            tint.setAlpha(round(55 * self.veil))
            QPainter(self.viewport()).fillRect(event.rect(), tint)
        scroll = self.verticalScrollBar()
        if scroll.maximum() - scroll.value() > 4:  # More below: the last line fades instead of being cut in two
            box = self.viewport().rect()
            fade = QLinearGradient(0, box.bottom() - 26, 0, box.bottom())
            fade.setColorAt(0, QColor(0, 0, 0, 0))
            fade.setColorAt(1, QColor(INK.shell))
            QPainter(self.viewport()).fillRect(box.adjusted(0, box.height() - 26, 0, 0), fade)

    def finish_markdown(self, colors=None):
        document = self.document()
        document.setIndentWidth(18)
        text = plain(self.toPlainText())
        if colors is not None:
            show_markdown(
                document,
                text,
                colors,
                max(240, min(520, self.viewport().width())),
                ratio=self.devicePixelRatioF(),
            )
        else:
            features = QTextDocument.MarkdownFeature
            document.setMarkdown(
                word_breaks(text), features.MarkdownDialectGitHub | features.MarkdownNoHTML
            )
        spacing = QTextBlockFormat()
        spacing.setLineHeight(104, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        spacing.setNonBreakableLines(False)
        spacing.setTopMargin(0)
        spacing.setBottomMargin(1)
        block = document.begin()
        while block.isValid():
            QTextCursor(block).mergeBlockFormat(spacing)
            block = block.next()


class ActivityDots(QWidget):
    """The small picture at the right of the capsule: Fairy thinking or working, the steps done, music, the voice level…

    Thinking and working are the 3D picture the user chose (`thinking3d`) and music is sound bars in the cover's
    colours (`loader25d`). While Fairy thinks or works and the card is open, a click shows the next 3D picture.
    """

    WIDTH, HEIGHT = 44, 30
    CHOSEN = ("thinking", "working")  # The modes that show the picture the user chose

    def __init__(self, island):
        super().__init__(island)
        self.island = island
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.step = 0
        self.level = 0.0
        self.mode = None  # One of PICTURES, or None
        self.shape = thinking3d.DEFAULT
        self.cover_data = b""
        self.cover = None  # The song's picture, for "music"
        self.clock = QElapsedTimer()
        self.timer = QTimer(self, interval=34)
        self.timer.timeout.connect(self.advance)
        self.hide()

    @property
    def thinking(self):
        return self.mode == "thinking"

    def advance(self):
        self.step += 1
        self.update()

    def sync(self, active, *, thinking=False, mode=None):
        """`mode` names the picture; with only `thinking` given, busy work shows as "working"."""
        mode = mode or ("thinking" if thinking else "working")
        chosen = mode in self.CHOSEN
        if self.mode != mode:
            if not (chosen and self.mode in self.CHOSEN):  # From thinking to working the picture runs on
                self.step = 0
                self.clock.start()
            self.mode = mode
        self.setVisible(active)
        if chosen:
            self.shape = thinking3d.known(self.island.pref("thinking_shape", thinking3d.DEFAULT))
        # Closed, a press on it opens or drags the island like the rest of the capsule
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, not (chosen and self.island.expanded)
        )
        self.name_shape()
        still = mode in ("check", "camera", "steps")
        if self.isVisible() and self.island.main.motion_enabled and not still:
            if not self.timer.isActive():
                self.clock.start()
                self.timer.start()
        else:
            self.timer.stop()
            self.step = 0
        self.update()

    def name_shape(self):
        t = self.island.main.t
        self.setToolTip(t("shape_next", name=t("shape_" + self.shape)) if self.mode in self.CHOSEN else "")

    def mousePressEvent(self, event):
        event.accept()  # Not the start of a drag of the island

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self.rect().contains(event.position().toPoint()):
            return
        self.shape = thinking3d.after(self.shape)
        main = self.island.main
        try:
            main.store.set_preference("thinking_shape", self.shape)
        except FairyError:
            pass  # Shown now all the same; only not remembered
        page = getattr(main, "settings_page", None)
        if page is not None:
            page.shapes.choose(self.shape)
        self.name_shape()
        self.update()

    def set_cover(self, data: bytes) -> None:
        if data != self.cover_data:
            self.cover_data = data
            self.cover = QImage.fromData(data) if data else None
            self.update()

    def music_bands(self) -> list[float] | None:
        """The five sound bands playing right now (`beat.py`); None when the speakers cannot be read."""
        values, when = getattr(getattr(self.island.main, "beat", None), "bands", (None, 0.0))
        fresh = self.timer.isActive() and values is not None and monotonic() - when < 0.5
        if not fresh:
            return None
        try:
            strength = int(self.island.pref("beat_strength", "100")) / 100
        except ValueError:
            strength = 1.0
        return [min(1.0, value * strength) for value in values]

    def seconds(self):
        """Animation time; a calm fixed moment while motion is off."""
        if self.timer.isActive():
            return self.clock.elapsed() / 1000
        return thinking3d.STILL if self.mode in self.CHOSEN else 0.8

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(0, 0, self.WIDTH, self.HEIGHT)
        if self.mode in ("listening", "speaking"):
            hearing = self.mode == "listening"
            level = max(0.22 if self.island.mic_hearing else 0.0, self.level)
            self.paint_level(painter, level if hearing else self.speech_level(), listening=hearing)
        elif self.mode == "music":
            loader25d.paint_music(painter, rect, self.seconds(), INK, self.cover, self.music_bands())
        elif self.mode == "steps":
            self.paint_steps(painter, rect.center())
        elif self.mode in ("check", "camera"):
            tone = OK if self.mode == "check" else WARN
            picture = icon(self.mode, tone, 20, self.devicePixelRatioF())
            picture.paint(painter, 12, 5, 20, 20)
        elif self.mode in self.CHOSEN:
            thinking3d.paint(painter, rect, self.seconds(), INK, self.shape)

    def paint_steps(self, painter, centre):
        """A ring that fills with the steps done."""
        done, total = self.island.step
        ring = QRectF(centre.x() - 9, centre.y() - 9, 18, 18)
        track = QColor(WARN)
        track.setAlpha(70)
        painter.setPen(QPen(track, 3.4))
        painter.drawEllipse(ring)
        painter.setPen(QPen(QColor(WARN), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(ring, 90 * 16, -round(360 * 16 * min(1.0, done / max(1, total))))

    def speech_level(self):
        """While Fairy reads aloud: a calm moving level. The speech engine reports no level, so this is drawn, not measured."""
        t = self.step / 12 * tau
        return 0.38 + 0.2 * sin(t) * sin(t * 0.37 + 1.0) + 0.1 * sin(t * 2.3)

    def paint_level(self, painter, level, *, listening: bool = False):
        """Four bars that follow the microphone level (green) or Fairy's speech (accent)."""
        shape = (0.55, 1.0, 0.8, 0.45)
        base = QColor(OK if listening else INK.accent)
        for index, weight in enumerate(shape):
            wobble = 0.82 + 0.18 * sin((self.step + index * 3) / 12 * tau)
            height = 4 + 16 * min(1.0, level * weight * wobble * 1.65)
            ink = QColor(base)
            ink.setAlpha(175 + round(80 * min(1.0, level * 2)))
            painter.setBrush(ink)
            painter.drawRoundedRect(QRectF(10 + index * 7, 15 - height / 2, 4, height), 2, 2)


class FairyIsland(QWidget):
    gap = TOP_GAP  # Space above the island, from the "island_gap" setting
    flush = False  # Touching the screen's top edge: the top corners are square so it grows out of the edge

    def __init__(self, main):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.main = main
        self.setWindowTitle("Fairy Island")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.colors = INK  # The Island's own; the theme of the main window does not change it
        self.setStyleSheet(island_style())
        self.scale = 1.0
        self.state = "idle"
        self.heard_live = ""
        self.mic_hearing = False
        self.heard_timer = QTimer(self, singleShot=True, interval=2400)
        self.heard_timer.timeout.connect(self.clear_live_voice)
        self.turn_notes = set()  # What this turn has already put in the diary
        self.expanded = False
        self.phase = 0.0
        self.dismissed_cursor = None
        self.idle_since = 0.0
        self.hover_timer = QTimer(self, singleShot=True)
        self.hover_timer.timeout.connect(self.open_on_hover)
        self.collapse_timer = QTimer(self, singleShot=True, interval=420)
        self.collapse_timer.timeout.connect(self.collapse_if_outside)
        self.opening = Spring(230, 22)
        self.wide = Spring(300, 25, tolerance=0.09)  # Width of the closed capsule
        self.tall = Spring(210, 21, tolerance=0.09)  # Height of the open card
        self.side = Spring(240, 24, tolerance=0.004)  # The closed eye: 0 in the middle, 1 at the left end
        self.swap = Spring(160, 25, tolerance=0.004, value=1.0, target=1.0)  # A new card fades in
        self.offset_x = Spring(420, 31, tolerance=0.09)
        self.offset_y = Spring(380, 29, tolerance=0.09)
        # Press compression overshoots a little on release, like a soft bubble.
        self.squish = Spring(720, 18, tolerance=0.002)  # Wobbles like water
        self.glow = Spring(260, 27, tolerance=0.004)
        self.drop = Spring(420, 24, tolerance=0.003)
        self.bud = Spring(120, 15, tolerance=0.003)
        self.stretch = Spring(330, 13, tolerance=0.004)  # Pulled along the drag, then wobbles back
        self.drowsy = Spring(120, 22, tolerance=0.004)  # 0 awake, 1 sleepy
        self.stretch_dir = (1.0, 0.0)
        self.stretch_clock = QElapsedTimer()
        self.stretch_from = None
        self.stretch_rest = QTimer(self, singleShot=True, interval=70)
        self.stretch_rest.timeout.connect(self.relax_stretch)
        self.sleep_timer = QTimer(self, interval=4000)
        self.sleep_timer.timeout.connect(self.check_drowsy)
        self.tint = Spring(
            240, 26, tolerance=0.004
        )  # How strongly the rim shows the state's colour
        self.aura_color = None
        self.lean_x = Spring(170, 22, tolerance=0.01)  # Towards a pointer elsewhere on the screen, -1 to 1
        self.lean_y = Spring(170, 22, tolerance=0.01)
        self.springs = (
            self.opening,
            self.wide,
            self.tall,
            self.side,
            self.swap,
            self.offset_x,
            self.offset_y,
            self.squish,
            self.glow,
            self.drop,
            self.bud,
            self.stretch,
            self.drowsy,
            self.tint,
            self.lean_x,
            self.lean_y,
        )
        self.align = 1
        self.pill = QRectF(0, 0, IDLE_WIDTH, CLOSED_HEIGHT)
        self.wide.snap(IDLE_WIDTH)
        self.bud_center = QPointF()
        self.bud_radius = 0.0
        self.bud_anchor = (QPointF(), 0.0)
        self.mask_key = None
        self.task_worker = None
        self.task_clock = QElapsedTimer()
        self.task_tick = QTimer(self, interval=1000)
        self.task_tick.timeout.connect(self.show_model_line)
        self.model_title = ""
        self.model_text = ""
        # What Fairy is doing right now, shown on the pill: a step line, progress and alerts.
        self.live = ""
        self.step = (0, 0)
        self.attention = ""
        self.question = None  # The question Fairy is waiting on, shown with answer buttons
        self.shown = "ask"  # The card in view, see `scene`
        self.dots_end = PAD  # The moving picture's distance from the right edge of the open card
        self.asked = ""  # What the user asked, over the answer
        self.why = ""  # Why the last answer failed
        self.reply_on = False  # An answer has words to show
        self.reply_at = -1000.0  # When it was finished
        self.more_on = False  # The second row of switches is open
        self.asking = False  # The user went on to a new question although an answer is there
        self._confirm_callback = None
        self._confirm_risk = "medium"
        self.mic_tick = QTimer(self, interval=500)
        self.mic_tick.timeout.connect(self.sync)
        # Dropping files: the pill stretches into a drop zone while a file is dragged over it.
        self.setAcceptDrops(True)
        self.drop_over = False
        self.drop_hint = False
        self.press_origin = None
        self.notice = ""
        self.notice_timer = QTimer(self, singleShot=True, interval=NOTICE_SECONDS)
        self.notice_timer.timeout.connect(self.clear_notice)
        self.ripple_at = QPointF()
        self.ripple = QVariantAnimation(self, duration=560)
        self.ripple.setStartValue(0.0)
        self.ripple.setEndValue(1.0)
        self.ripple.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.ripple.valueChanged.connect(lambda _: self.update())
        # One soft band of light crosses the pill when a reply is complete.
        self.shine = QVariantAnimation(self, duration=SHINE_MS)
        self.shine.setStartValue(0.0)
        self.shine.setEndValue(1.0)
        self.shine.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.shine.valueChanged.connect(lambda _: self.update())
        self.drop_clock = QElapsedTimer()
        self.drop_clock.start()
        self.drop_tick = QTimer(self, interval=16, timerType=Qt.TimerType.PreciseTimer)
        self.drop_tick.timeout.connect(self.update)
        self.magnet = QTimer(self, interval=60)
        self.magnet.timeout.connect(self.poll_magnet)
        self.holo_level = 0.0  # Pixel-hologram shimmer strength, eased toward holo_goal()
        self.holo_tick = QTimer(self, interval=33)
        self.holo_tick.timeout.connect(self.advance_holo)
        self.motion = QTimer(self, interval=16, timerType=Qt.TimerType.PreciseTimer)
        self.clock = QElapsedTimer()
        self.motion.timeout.connect(self.advance_motion)
        self.press_at = None
        self.dragging = False
        self.setMouseTracking(True)
        self.eye = AnimatedEye(self, main, interactive=True)
        self.eye.setGeometry(29, 6, EYE_CLOSED, EYE_CLOSED)
        self.badge = None  # The special day's mark (`celebrate.py`)
        self.stage = Stage(self)  # What she does when nobody needs her
        self.reset = QTimer(self, singleShot=True, interval=4000)
        self.reset.timeout.connect(lambda: self.set_state("idle"))
        self.typed_here = False  # The question being answered was typed here
        self.reply_peek = False
        self.brief = False  # Open by itself, with the first lines of the answer only
        self.copy_flash = QTimer(self, singleShot=True, interval=1300)
        self.copy_flash.timeout.connect(self.sync)
        self.reply_timer = QTimer(self, singleShot=True)
        self.reply_timer.timeout.connect(self.end_reply_peek)
        self.reply_finish = QVariantAnimation(self, duration=280)
        self.reply_finish.setStartValue(1.0)
        self.reply_finish.setEndValue(0.0)
        self.reply_finish.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.reply_finish.valueChanged.connect(self.paint_reply_finish)

        self.summary = press("")
        self.summary.setObjectName("islandHeader")
        self.summary.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.summary.clicked.connect(self.toggle)
        self.summary.setParent(self)
        self.summary.setMouseTracking(True)
        self.summary.installEventFilter(self)
        self.mic = press("", round=True, tone="accent")
        self.mic.setObjectName("islandMic")
        self.mic.pressed.connect(lambda: self.main.voice.press(island=True))
        self.mic.released.connect(self.release_mic)
        self.bud_button = press("")
        self.bud_button.setObjectName("islandBud")
        self.bud_button.setIcon(stop_icon(INK.danger, 2))
        self.bud_button.setIconSize(QSize(20, 20))
        self.bud_button.setParent(self)
        self.bud_button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.bud_button.clicked.connect(self.main.stop_response)
        self.bud_button.hide()
        self.activity_dots = ActivityDots(self)
        self._build_card()
        # Drops reach the island itself, not the text fields inside it.
        for inner in (self.entry, self.reply, self.reply.viewport()):
            inner.setAcceptDrops(False)
        for tracked in (*self.findChildren(QPushButton), self.entry, self.tool_strip, self.reply.viewport()):
            if tracked is not self.summary:
                tracked.setMouseTracking(True)
                tracked.installEventFilter(self)
        self.esc_shortcut = QShortcut(QKeySequence("Esc"), self, activated=self._on_escape)
        self.watch = QTimer(self, interval=2000)
        self.watch.timeout.connect(self.check_fullscreen)
        self.tab_only()
        self.configure()
        self.sync()
        self.activity_dots.raise_()  # Over the open card, so a click reaches it
        self.eye.raise_()
        self.place(0.0)

    def _build_card(self):
        """Everything an open Island can show, one under the other; `arrange` shows what the moment needs."""
        self.details = QWidget(self)
        self.reveal = QGraphicsOpacityEffect(self.details)
        self.details.setGraphicsEffect(self.reveal)
        card = QVBoxLayout(self.details)
        card.setContentsMargins(0, 0, 0, 0)
        card.setSpacing(10)

        self.head = QWidget()
        self.head.setMinimumHeight(EYE_OPEN)
        head = QHBoxLayout(self.head)
        head.setContentsMargins(EYE_OPEN + 12, 0, 0, 0)
        head.setSpacing(8)
        text = QVBoxLayout()
        text.setSpacing(1)
        self.kind, self.title, self.confirm_label, self.words = QLabel(), QLabel(), QLabel(), QLabel()
        for item, name in (
            (self.kind, "Kind"), (self.title, "Title"), (self.confirm_label, "ConfirmSummary"), (self.words, "Words")
        ):
            item.setObjectName("island" + name)
            item.setTextFormat(Qt.TextFormat.PlainText)
            item.setWordWrap(True)
        text.addStretch()
        text.addWidget(self.kind)
        text.addWidget(self.title)
        text.addWidget(self.confirm_label)
        text.addWidget(self.words)
        text.addStretch()
        head.addLayout(text, 1)
        self.dots_room = QWidget()  # The moving picture floats over it
        self.dots_room.setFixedWidth(ActivityDots.WIDTH)
        head.addWidget(self.dots_room)
        ends = QHBoxLayout()
        ends.setContentsMargins(0, (EYE_OPEN - ROUND) // 2, 0, 0)
        ends.setSpacing(BESIDE)
        self.reply_copy = self.round_button("copy", self.copy_reply)
        self.open_main = self.round_button("chat", self.open_chat)
        self.halt = self.round_button("", self.submit)
        self.halt.setIcon(stop_icon(INK.danger, 2))
        for item in (self.reply_copy, self.open_main, self.halt):
            ends.addWidget(item, 0, Qt.AlignmentFlag.AlignTop)
        head.addLayout(ends)
        card.addWidget(self.head)

        self.reply_card = QWidget()
        inside = QVBoxLayout(self.reply_card)
        inside.setContentsMargins(0, 0, 0, 0)
        self.reply = ReplyBrowser()
        self.reply.setObjectName("islandReplyBody")
        self.reply.setOpenLinks(False)
        self.reply.setOpenExternalLinks(False)
        enable_source_links(self.reply)
        self.reply.document().setDocumentMargin(1)
        self.reply.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.reply.setTabChangesFocus(True)
        self.reply.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inside.addWidget(self.reply)
        card.addWidget(self.reply_card)

        self.ask_bar = QWidget()  # The answers to a question
        QVBoxLayout(self.ask_bar).setContentsMargins(0, 0, 0, 0)
        self.ask_bar.layout().setSpacing(8)
        card.addWidget(self.ask_bar)

        self.confirm_bar = QWidget()
        confirm = QVBoxLayout(self.confirm_bar)
        confirm.setContentsMargins(0, 0, 0, 0)
        confirm.setSpacing(10)
        self.deny_btn = self.big_button("close", lambda: self._resolve_confirmation(False))
        self.approve_btn = self.big_button(
            "check", lambda: self._resolve_confirmation(True), tone="accent"
        )
        confirm.addLayout(self.row(self.deny_btn, self.approve_btn))
        self.confirm_bar.hide()
        card.addWidget(self.confirm_bar)

        self.wave = Wave(self.activity_dots)
        card.addWidget(self.wave)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(5)
        card.addWidget(self.progress)

        self.field = QWidget()
        self.field.setObjectName("islandField")
        self.field.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.field.setFixedHeight(FIELD_HEIGHT)
        field = QHBoxLayout(self.field)
        field.setContentsMargins(4, 0, 4, 0)
        field.setSpacing(2)
        self.attach_button = press("", round=True)
        self.attach_button.setIcon(icon("plus", INK.text, 20, 2))
        self.attach_button.clicked.connect(lambda: self.main.attach_text())
        self.entry = QLineEdit()
        self.entry.setObjectName("islandPrompt")
        self.entry.returnPressed.connect(self.submit)
        self.entry.textChanged.connect(self.typed)
        self.files_button = press("", round=True)
        self.files_button.setCheckable(True)
        self.files_button.setIcon(icon("attach", INK.accent, 18, 2))
        self.files_button.clicked.connect(self.toggle_files)
        self.files_button.hide()
        self.files_shown = False  # Whether the list of attached files is open under the entry
        self.mic.setIcon(icon("voice", INK.ink, 20, 2))
        self.send = press("", round=True, tone="accent")
        self.send.setIcon(icon("send", INK.ink, 20, 2))
        self.send.clicked.connect(self.submit)
        self.send.hide()
        for item in (self.attach_button, self.entry, self.files_button, self.mic, self.send):
            if item is not self.entry:
                item.setFixedSize(34, 34)
                item.setIconSize(QSize(18, 18))
            field.addWidget(item, int(item is self.entry))
        self.field_row = QWidget()  # With nothing to tell, the eye stands before the field and there is no heading
        beside = QHBoxLayout(self.field_row)
        beside.setContentsMargins(0, 0, 0, 0)
        beside.setSpacing(6)
        beside.addWidget(self.field, 1)
        self.chat_button = press("", round=True)
        self.chat_button.setFixedSize(34, 34)
        self.chat_button.setIcon(icon("chat", INK.text, 20, 2))
        self.chat_button.setIconSize(QSize(20, 20))
        self.chat_button.clicked.connect(self.open_chat)
        beside.addWidget(self.chat_button)
        self.sound = self.round_button("volume", lambda: toggle_speech(self.main))
        self.again = self.round_button("dots", self.ask_again)
        beside.addWidget(self.sound)
        beside.addWidget(self.again)
        card.addWidget(self.field_row)
        self.file_bar = QWidget()
        QHBoxLayout(self.file_bar).setContentsMargins(0, 0, 0, 0)
        self.file_bar.layout().setSpacing(6)
        self.file_bar.setFixedHeight(30)
        self.file_bar.hide()
        card.addWidget(self.file_bar)

        self.actions = QWidget()
        self.pause = self.round_button("pause", self.main.pause_desktop)
        self.stop_hint = QLabel()
        self.stop_hint.setObjectName("islandKind")
        self.stop_hint.setWordWrap(True)  # Never cut short
        self.action = self.big_button("", self.press_action)
        does = QHBoxLayout(self.actions)
        does.setContentsMargins(0, 0, 0, 0)
        does.setSpacing(10)
        does.addWidget(self.pause)
        does.addWidget(self.stop_hint, 1)
        does.addWidget(self.action)
        card.addWidget(self.actions)

        self.trouble = QWidget()
        self.fix = self.big_button("settings", self.open_provider)
        self.retry = self.big_button("refresh", self.try_again, tone="accent")
        self.trouble.setLayout(self.row(self.fix, self.retry))
        card.addWidget(self.trouble)
        self.last_answer = press("", small=True)
        self.last_answer.setFixedHeight(30)
        self.last_answer.clicked.connect(self.show_last_answer)
        card.addWidget(self.last_answer)

        self.tool_strip = QWidget()
        both = QVBoxLayout(self.tool_strip)
        both.setContentsMargins(0, 0, 0, 0)
        both.setSpacing(8)
        self.strips = QHBoxLayout(), QHBoxLayout()  # What is used most, and what "more" opens
        for strip in self.strips:
            strip.setSpacing(0)
            both.addLayout(strip)
        self.tool_buttons = []
        for name, glyph, tone, action in (
            ("q_mic", "listen", OK, lambda: self.press_listening()),
            ("q_speech", "volume", OK, lambda: toggle_speech(self.main)),
            ("q_control", "desktop", WARN, lambda: self.main.toggle_desktop_control()),
            ("q_more", "dots", INK.text, lambda: self.toggle_more()),
            ("q_web", "web", INK.accent, lambda: self.main.toggle_web()),
            ("q_hand", "hand", INK.accent, lambda: self.main.toggle_hand_control()),
            ("q_hand_pause", "pause", INK.accent, lambda: self.hand_control().toggle_pause()),
            ("q_music", "music", INK.violet, lambda: self.toggle_music_box()),
            ("q_input", "listen", OK, self.toggle_live_input),
            ("q_live", "spark", OK, lambda: toggle_live_session(self.main)),  # Last: it leaves the row while it is on
        ):
            chip = Switch(glyph, tone)
            self.strips[len(self.tool_buttons) > 3].addWidget(chip, 1)
            chip.clicked.connect(lambda _=False, run=action: run())
            setattr(self, name, chip)
            self.tool_buttons.append(chip)
        self.strips[1].addStretch()  # Keeps the second row under the columns of the first
        card.addWidget(self.tool_strip)
        # Tab goes through the card as the eye does, from the top down.
        stops = (
            self.reply_copy, self.open_main, self.halt, self.reply, self.deny_btn, self.approve_btn,
            self.attach_button, self.entry, self.files_button, self.mic, self.send, self.chat_button,
            self.sound, self.again, self.pause, self.action,
            self.fix, self.retry, self.last_answer, *self.tool_buttons,
        )
        for one, following in zip(stops, stops[1:], strict=False):
            QWidget.setTabOrder(one, following)
        self.music = MusicState(
            self
        )  # What is playing and its lyrics; the box beside the island shows them
        self.music.line_changed.connect(self.sync)
        self.details.hide()

    @staticmethod
    def row(*items):
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        for item in items:
            layout.addWidget(item, 1)
        return layout

    @staticmethod
    def big_button(glyph, action, **properties):
        item = press("", big=True, **properties)
        item.setFixedHeight(BUTTON_HEIGHT)
        if glyph:
            item.setIcon(icon(glyph, INK.ink if properties.get("tone") == "accent" else INK.text, 18, 2))
            item.setIconSize(QSize(18, 18))
        item.clicked.connect(lambda: action())
        return item

    @staticmethod
    def round_button(glyph, action):
        item = press("", round=True, filled=True)
        item.setFixedSize(ROUND, ROUND)
        item.setIconSize(QSize(18, 18))
        if glyph:
            item.setIcon(icon(glyph, INK.text, 18, 2))
        item.clicked.connect(lambda: action())
        return item

    @staticmethod
    def set_ink(item, colour):
        style = f"color: {colour};"
        if item.styleSheet() != style:
            item.setStyleSheet(style)

    @staticmethod
    def set_tone(item, tone):
        if item.property("tone") != tone:
            item.setProperty("tone", tone)
            item.style().unpolish(item)
            item.style().polish(item)

    def tab_only(self, root=None):
        """Buttons in the island take the keyboard focus from Tab only, never from a click, so
        clicking one does not leave a blue focus frame inside the island."""
        for item in (root or self).findChildren(QPushButton):
            item.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def configure(self):
        self.align = int(self.main.store.preference("align", "1"))
        self.scale = int(self.main.store.preference("island_scale", "100")) / 100
        self.reply.setFixedWidth(self.card_width())
        try:
            self.gap = max(
                0, min(TOP_GAP_MAX, int(self.main.store.preference("island_gap", str(TOP_GAP))))
            )
        except ValueError:
            self.gap = TOP_GAP
        enabled = self.main.store.preference("pin", "1") == "1"
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if visible:
            self.show()
        self.watch.setInterval(1200)
        if self.main.store.preference("hide_full", "0") == "1":
            self.watch.start()
        else:
            self.watch.stop()
        self.fit_card()
        self.fit_face()
        self.place(self.phase)

    def card_width(self):
        return round(EXPANDED_WIDTH * self.scale) - 2 * PAD

    def check_fullscreen(self):
        if not self.main.island_toggle.isChecked():
            return
        own = (int(self.main.winId()), int(self.winId()))
        full = full_screen_app(own[0], own)
        self.setVisible(not full)

    def sync(self):
        t = self.main.t
        self.motion_enabled = self.main.motion_enabled
        if not self.motion_enabled and self.motion.isActive():
            self.settle_motion()
        status = t("island_thinking" if self.state == "waiting" else self.state)
        voice = getattr(self.main, "voice", None)
        busy = (
            self.state
            in ("waiting", "streaming", "web_search", "web_read", "web_compare", "web_classify", "sums", "pondering")
            or self.state.startswith("desktop_")
            or (voice is not None and voice.state in ("listening", "transcribing", "speaking"))
        )
        track = self.main.playing_track()
        music = track is not None and not busy and not self.main.worker
        if (
            voice
            and voice.state in ("speaking", "listening", "transcribing")
            and not self.main.worker
        ):
            status = t("mic_" + voice.state)
        if voice and not self.main.worker:
            left = voice.seconds_left()
            if left is not None:
                status = t("mic_countdown", seconds=left)
            elif voice.state == "armed" and self.state == "idle":
                status = t("mic_armed")
        if live_session_active(self.main) and getattr(self.main, "_live_mic_muted", False):
            status = t("mic_paused")
        if self.cloud_hears() and status == t("idle"):
            status = t("mic_listening")
        elif music and self.state in ("idle", "complete") and not self.live:
            status = "Fairy"
        elif self.state == "idle" and self.camera_live() and status == t("idle"):
            status = t("island_camera_live")  # Said in words too, not only by the rim's colour
        hands = self.hand_control()
        if (
            hands.enabled
            and self.state == "idle"
            and not self.main.worker
            and status in (t("idle"), t("island_camera_live"))
        ):
            status = t("island_hand_on", gesture=hands.controller.label or "…")
        desktop_busy = bool(
            (self.main.worker and getattr(self.main.worker, "desktop", None))
            or self.state.startswith("desktop_")
        )
        mic_listening = bool(voice is not None and voice.state == "listening" and not (live_session_active(self.main) and getattr(self.main, "_live_mic_muted", False)))
        if self.main.worker and self.live:
            done, total = self.step
            # The count comes first so a long step name is the part that gets shortened.
            prefix = ("Control · " if t.language == "en" else "คุมจอ · ") if desktop_busy else ""
            status = prefix + (f"{done}/{total} · " if total else "") + self.live
            if desktop_busy and mic_listening:
                status += " · Listening" if t.language == "en" else " · ฟังอยู่"
        elif desktop_busy:
            base_ctl = "Controlling screen" if t.language == "en" else "กำลังคุมหน้าจอ"
            if mic_listening:
                status = f"{base_ctl} · Listening" if t.language == "en" else f"{base_ctl} · ฟังอยู่"
            elif status in (t("idle"), t("waiting"), t("island_thinking")):
                status = base_ctl
        if self.heard_live:
            status = self.heard_live
        elif self.mic_hearing:
            status = "Hearing you…" if t.language == "en" else "กำลังฟังคุณพูด…"
        if self.notice:
            status = self.notice
        if self.attention:
            status = t("island_attention_" + self.attention)
        # The mic window counts down in whole seconds, so refresh twice a second while it runs.
        if voice and voice.seconds_left() is not None and self.isVisible():
            self.mic_tick.start()
        else:
            self.mic_tick.stop()
        self.set_aura(self.aura_for(voice))
        self.eye_follows_state()
        self.status_text = status
        self.summary.setAccessibleName("Fairy Island · " + status)
        self.summary.setToolTip(
            self.notice or (music and track.line()) or self.main.profile.model or t("unconfigured")
        )  # A long notice is read in full here; while music plays, the song's name
        words, tone, picture = self.face(track if music else None)
        self.face_words, self.face_picture = words, picture
        self.set_ink(self.summary, tone)
        self.activity_dots.set_cover(track.cover if music else b"")
        # Open, the picture stays only where something is going on that the card does not draw itself.
        moving = not self.expanded or (self.main.worker is not None and self.question is None and self.confirm_bar.isHidden())
        self.activity_dots.sync(bool(picture) and moving, mode=picture)
        self.model_title = (
            "Freefall"
            if self.main.worker and self.main.worker.desktop
            else self.main.profile.model or t("unconfigured")
        )
        worker = self.main.worker
        if worker is not self.task_worker:
            # Time the real request owned by MainWindow, from the moment Fairy starts it.
            self.task_worker = worker
            self.task_clock.start()
        if worker is not None and self.isVisible():
            self.task_tick.start()
        else:
            self.task_tick.stop()
        self.show_model_line()
        mic_on = bool(voice and not voice.read_only and voice.state not in ("off", "paused"))
        mic_state = t(
            "voice_output_only"
            if voice and voice.read_only
            else "mic_" + (voice.state if voice else "off")
        )
        self.mic.setToolTip(t("voice_hold") + " · " + mic_state)
        self.mic.setAccessibleName(t("voice_talk") + " · " + mic_state)
        self.mic.setEnabled(self.main.worker is None or bool(voice and voice.voice_turn))
        idle = self.main.worker is None
        hands = self.hand_control()
        hand_can_resume = hands.enabled and hands.island_can_resume()
        dpr = self.devicePixelRatioF()
        try:
            aloud = speaks(self.main)
        except FairyError:  # The app is shutting down and storage is closed
            aloud = False
        speech = "live_sound_off" if aloud else "live_sound_on"  # What a press does
        live = live_session_active(self.main)  # Its stop stands in the first row, in the place of the name switch
        muted = getattr(self.main, "_live_mic_muted", False)
        mic_action = "island_mic_enable" if muted else "island_mic_disable"
        self.sound.setToolTip(t(speech + "_tip"))
        self.sound.setAccessibleName(t(speech + "_tip"))
        self.sound.setIcon(icon("volume" if aloud else "mute", INK.text, 18, dpr))
        for chip, name, text, checked in (
            (
                self.q_mic,
                "tray_live_switch" if live else "island_n_mic",
                "island_q_live_stop" if live else "island_q_mic",
                mic_on or live,
            ),
            (self.q_input, mic_action, mic_action, not muted),
            (self.q_live, "tray_live_switch", "island_q_live", False),
            (self.q_speech, "island_n_speech", speech + "_tip", aloud),
            (self.q_control, "island_q_control", "island_q_control", self.pref("desktop_control") == "1"),
            (self.q_more, "island_n_more", "island_q_more", self.more_on),
            (self.q_web, "island_q_web", "island_q_web", self.pref("web_mode", "auto") != "offline"),
            (self.q_music, "island_n_music", "island_q_music", self.pref("music_card", "1") == "1"),
            (
                self.q_hand,
                "island_n_hand",
                "island_q_hand_resume"
                if hand_can_resume
                else "island_q_hand_stop"
                if hands.enabled
                else "island_q_hand",
                hands.enabled,
            ),
            (
                self.q_hand_pause,
                "island_n_hand_resume" if hands.controller.paused else "island_n_hand_pause",
                "island_q_hand_resume" if hands.controller.paused else "island_q_hand_pause",
                hands.enabled and hands.controller.paused,
            ),
        ):
            chip.setText(t(name))
            chip.setToolTip(t(text))
            chip.setAccessibleName(t(text))
            chip.setChecked(checked)
            glyph = "play" if chip is self.q_hand_pause and hands.controller.paused else chip.glyph
            if chip is self.q_speech and not aloud:
                glyph = "mute"
            if chip is self.q_mic and live:
                glyph = self.q_live.glyph
            chip.setIcon(icon(glyph, chip.ink(), chip.iconSize().width(), dpr))
            chip.setEnabled(
                idle
                or (live and chip in (self.q_mic, self.q_input))
                or chip in (self.q_hand, self.q_hand_pause, self.q_music, self.q_speech, self.q_more)
            )  # Stopping is never blocked; the music box and her voice can be switched any time
        first, second = self.strips
        home = first if hands.enabled else second  # While the hand is in control, its stop is always in view
        if home.indexOf(self.q_hand) < 0:
            home.insertWidget(3 if hands.enabled else 1, self.q_hand, 1)
        self.q_input.setVisible(live)
        self.q_web.setVisible(self.more_on)
        self.q_hand.setVisible(self.more_on or hands.enabled)
        self.q_hand_pause.setVisible(self.more_on and hands.enabled)
        self.q_music.setVisible(self.more_on and bool(getattr(self.main, "music_on", False)))
        self.q_live.setVisible(self.more_on and not live)
        # Asked of the buttons, not with itemAt(): PySide keeps what itemAt() gives after Qt has deleted it (the
        # hand's button changes rows), and the next object made at that address crashes the program.
        below = sum(second.indexOf(chip) >= 0 and not chip.isHidden() for chip in self.tool_buttons)
        second.setStretch(second.count() - 1, max(0, first.count() - below))
        self.tool_strip.setAccessibleName(t("island_tools"))
        if not self.copy_flash.isActive():
            self.show_copied(False)
        for item, name in (
            (self.attach_button, "attach"),
            (self.send, "island_send"),
            (self.open_main, "island_open_chat"),
            (self.chat_button, "island_open_chat"),
            (self.again, "island_tools"),
            (self.fix, "open_settings_short"),
            (self.retry, "island_retry"),
            (self.last_answer, "island_last_answer"),
        ):
            item.setAccessibleName(t(name))
            if item in (self.attach_button, self.send, self.chat_button, self.open_main, self.again):
                item.setToolTip(t(name))
            else:
                item.setText(t(name))
        self.entry.setPlaceholderText(
            t("island_own_answer")
            if self.question is not None
            else t("island_ask_more")
            if self.scene() == "reply"
            else t("island_prompt")
        )
        self.entry.setAccessibleName(t("prompt"))
        busy = self.main.worker is not None
        self.entry.setEnabled(not busy)
        desktop = busy and self.main.worker.desktop is not None
        resting = desktop and self.main.worker.desktop_paused
        self.pause.setIcon(icon("play" if resting else "pause", INK.text, 18, 2))
        self.pause.setToolTip(t("desktop_resume" if resting else "desktop_pause"))
        self.pause.setAccessibleName(self.pause.toolTip())
        action = "island_send" if self.main.profile.model else "connect"
        if self.main.voice_window_worker is not None:
            action = "stop"
        if busy:
            action = (
                "desktop_stop"
                if self.main.worker.desktop
                else "web_stop"
                if self.main.research_state
                else "stop"
            )
        for item in (self.bud_button, self.halt):
            item.setToolTip(t(action))
            item.setAccessibleName(t(action))
        self.reply.setAccessibleName(t("island_latest_reply"))
        self.arrange()
        said = t("island_listen_stop" if self.shown == "listen" else action)
        self.action.setText(t("island_stop") if desktop else said)
        self.action.setAccessibleName(said)
        self.action.setIcon(icon("stop", "#FFFFFF", 18, 2) if desktop else QIcon())
        self.set_tone(
            self.action, "stop" if desktop else "accent" if action == "connect" and self.shown == "ask" else ""
        )
        self.fit_face()
        self.set_bud(busy and not self.expanded)
        self.update()
        if tray := getattr(self.main, "tray", None):  # The icon beside the clock tells the same moment
            tray.sync()

    # -- what the closed capsule shows -----------------------------------------------------------------

    def face(self, track):
        """(words, their colour, the small picture) for the closed capsule: words only for what must be read."""
        t = self.main.t
        voice = getattr(self.main, "voice", None)
        said = voice.state if voice is not None else "off"
        worker = self.main.worker
        if not self.confirm_bar.isHidden():
            return t("island_needs_permission"), WARN, ""
        if self.attention:
            return (
                t("island_attention_" + self.attention),
                INK.accent if self.attention == "ask" else WARN,
                "",
            )
        if self.notice:
            return self.notice, INK.text, ""
        if (worker is not None and worker.desktop) or self.state.startswith("desktop_"):
            # That Fairy is at work, and no sentence over the screen it works on; a green rim says that it hears.
            if worker is not None and worker.desktop_paused:
                return t("island_paused"), WARN, "steps" if self.step[1] else ""
            done, total = self.step
            return f"{done}/{total}" if total else "", WARN, "working"
        if self.heard_live or self.mic_hearing:
            return "" if live_control(self.main) else self.heard_live, INK.text, "listening"
        if worker is not None or self.state in ("waiting", "streaming") or self.state.startswith("web_"):
            return "", INK.text, "thinking" if self.state == "waiting" else "working"
        if said in ("listening", "speaking"):
            return "", INK.text, said
        if said == "transcribing":
            return "", INK.text, "working"
        if self.cloud_hears():
            return "", INK.text, "listening"
        if self.state == "error":
            return t("error"), INK.danger, ""
        if self.state == "complete":
            return "", INK.text, "check"
        hands = self.hand_control()
        if hands.enabled:
            words = t("island_hand_on", gesture=hands.controller.label or "…")
            return words, AURA["hand_paused" if hands.controller.paused else "hand"], ""
        if track is not None:
            # The box beside the Island shows the words of the song; without it they are here.
            card = getattr(self.main, "music_card", None)
            beside = card is not None and card.isVisible()
            return "" if beside else self.music.current, INK.text, "music"
        if self.camera_live():
            return "", INK.text, "camera"
        return "", INK.text, ""

    def fit_face(self):
        """The closed capsule is as wide as what it shows."""
        self.summary.ensurePolished()
        metrics = self.summary.fontMetrics()
        words = metrics.elidedText(
            getattr(self, "face_words", ""), Qt.TextElideMode.ElideRight, round(WORDS_MAX * self.scale)
        )
        self.summary.setText("" if self.expanded else words.replace("&", "&&"))
        picture = getattr(self, "face_picture", "")
        if words or picture:
            width = 41 + metrics.horizontalAdvance(words) + (ActivityDots.WIDTH + 10 if picture else 15)
        else:
            width = IDLE_WIDTH * self.scale
        self.spring_to(self.side, float(bool(words or picture)))
        self.spring_to(self.wide, round(width))

    # -- what the open Island shows ----------------------------------------------------------------------

    def scene(self):
        """Which card this moment needs."""
        voice = getattr(self.main, "voice", None)
        worker = self.main.worker
        if not self.confirm_bar.isHidden():
            return "confirm"
        if self.question is not None:
            return "question"
        if self.brief and self.reply_on:
            return "reply"
        if worker is not None and worker.desktop:
            return "control"
        if worker is not None or self.main.voice_window_worker is not None:
            return "reply" if self.reply_on else "think"
        if (
            voice is not None
            and voice.island_draft  # The words go to this box
            and voice.state in ("starting", "listening", "transcribing")
            and not getattr(self.main, "_live_session_active", False)
            and not self.mic.isDown()  # Held to talk: the button must stay under the finger
        ):
            return "listen"
        fresh = (
            self.reply_peek
            or monotonic() - self.reply_at < REPLY_FRESH
            or (self.expanded and self.shown in ("reply", "error"))  # Never taken away while being read
        )
        writing = self.entry.text().strip() and self.shown != "reply"  # Under an answer it is written there
        if self.asking or writing or not fresh:
            return "ask"
        return "error" if self.why else "reply" if self.reply_on else "ask"

    def heading(self, scene):
        """(small line, its colour, large line, dim line) at the top of the card."""
        t = self.main.t
        voice = getattr(self.main, "voice", None)
        kind, tone, words = "", INK.accent, self.notice
        if scene == "ask":
            title = ""  # The field says it; a heading only when there is news
            if voice is not None and voice.state in ("listening", "transcribing", "speaking"):
                kind, tone = self.status_text, OK
        elif scene == "listen":
            kind, tone = self.status_text, OK
            title = self.entry.text().strip()
            words = "" if title else t("island_listen_hint")
        elif scene == "think":
            kind = t("island_thinking" if self.state in ("waiting", "idle") else self.state)
            if self.main.worker is not None and self.task_clock.isValid():
                kind += " " + t("island_elapsed", seconds=self.task_clock.elapsed() // 1000)
            title = self.asked
            words = words or self.live
        elif scene == "reply":
            busy = self.main.worker is not None
            kind = t("island_answering") if busy else t("island_answer") if self.brief else ""
            tone = INK.accent if self.main.worker is not None else OK
            title = "" if self.brief else self.asked or t("island_latest_reply")
        elif scene == "control":
            kind, tone = t("island_controlling"), WARN
            done, total = self.step
            if self.main.worker.desktop_paused:
                kind = t("desktop_paused")
            elif total:
                kind += " · " + t("island_step", n=done, total=total)
            title = self.live or t(self.state if self.state.startswith("desktop_") else "status_working")
            words = words or self.heard_live
            if self.mic_hearing and not words:
                words = self.status_text
        elif scene == "question":
            kind, title = t("island_attention_ask"), self.question.text
            words = self.question.note
        elif scene == "confirm":
            high = self._confirm_risk == "high"
            kind = t("island_confirm_title") + (" · " + t("island_risk_high") if high else "")
            tone, title = INK.danger if high else WARN, ""  # What it is about stands under it, whole
        else:
            kind, tone, title = t("error"), INK.danger, self.why
        if self.attention and self.attention != "ask":
            kind, tone = t("island_attention_" + self.attention), WARN
        most = 90 if scene in ("think", "reply") else 120 if scene == "question" else 400
        title = title if len(title) <= most else title[:most].rstrip() + "…"
        return kind, tone, title, words

    def arrange(self):
        """Put the card this moment needs in the open Island, and nothing else."""
        scene = self.scene()
        if scene != self.shown and self.expanded and self.main.motion_enabled and self.isVisible():
            self.swap.value, self.swap.target = 0.0, 1.0
            self.drive_motion()
        self.shown = scene
        kind, tone, title, words = self.heading(scene)
        busy = self.main.worker is not None or self.main.voice_window_worker is not None
        whole = scene == "reply" and not self.brief
        ends = (  # The round buttons at the end of the heading
            (self.reply_copy, whole and not busy),
            (self.open_main, (whole or scene == "error") and not busy),
            (self.halt, busy and (whole or scene == "think")),
        )
        room = self.card_width() - EYE_OPEN - 12 - sum(ROUND + BESIDE for _, shown in ends if shown)
        beside = 0 if self.activity_dots.isHidden() else ActivityDots.WIDTH + BESIDE
        self.dots_end = PAD + (ROUND + BESIDE if ends[2][1] else 0)
        if scene == "reply" and self.brief:
            self.words.ensurePolished()
            said = " ".join(MARKS.sub("", plain(self.reply.toPlainText())).split())
            words = first_rows(words or said, self.words.font(), room - beside)
        elif scene == "question" and words:
            self.words.ensurePolished()
            cleaned = " ".join(MARKS.sub("", plain(words)).split())
            words = first_rows(cleaned, self.words.font(), room - beside)
        elif scene in ("reply", "control", "think"):  # One line, the answer or the screen needs the room
            self.title.ensurePolished()
            title = self.title.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight, room - beside)
        self.set_ink(self.kind, tone)
        self.set_ink(self.words, INK.text if scene == "reply" and self.brief else INK.muted)
        for item, text in ((self.kind, kind), (self.title, title), (self.words, words)):
            item.setText(word_breaks(text))
            item.setAccessibleName(text)
            item.setVisible(bool(text))
        self.kind.setToolTip(self.model_text if scene == "think" else "")
        self.title.setToolTip(self.asked if scene in ("think", "reply") else self.live if scene == "control" else "")
        control_on = scene == "control"
        ask = scene == "ask"
        more = whole and not busy  # Under a finished answer the next question can be written at once
        headed = not ask or bool(kind or words)
        done, total = self.step
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(min(done, max(1, total)))
        typing = self.entry.hasFocus()
        for item, shown in (
            (self.head, headed),
            *ends,
            (self.confirm_label, scene == "confirm"),
            (self.dots_room, not self.activity_dots.isHidden()),
            (self.reply_card, whole),
            (self.ask_bar, scene == "question"),
            (self.wave, scene == "listen"),
            (self.progress, control_on and total > 0),
            (self.field_row, ask or more or scene == "question"),
            (self.field, ask or more or scene == "question"),
            (self.chat_button, ask),
            (self.sound, more),
            (self.again, more),
            (self.file_bar, (ask or more) and self.files_shown and bool(self.main.attachments)),
            (
                self.actions,
                scene in ("control", "listen") or (ask and not self.main.profile.model),
            ),
            (self.pause, control_on),
            (self.stop_hint, control_on),
            (self.trouble, scene == "error"),
            (self.retry, bool(self.asked)),
            (self.last_answer, ask and self.reply_on),
            (self.tool_strip, ask),
        ):
            item.setVisible(shown)
        self.field_row.layout().setContentsMargins(0 if headed else EYE_OPEN + 8, 0, 0, 0)
        if typing and self.field.isHidden():
            self.setFocus()  # Not the next button: a focused button would hold the Island open
        self.fit_card()

    def fit_card(self):
        """The open Island is as high as its card."""
        for item in (self.kind, self.title, self.words, self.confirm_label):
            item.ensurePolished()
        self.tool_strip.layout().activate()  # Its rows remember their height from before a switch was hidden
        self.tool_strip.updateGeometry()
        layout = self.details.layout()
        layout.invalidate()
        width = self.card_width()
        height = layout.heightForWidth(width) if layout.hasHeightForWidth() else layout.sizeHint().height()
        self.card_height = max(EYE_OPEN, height)
        self.spring_to(self.tall, self.card_height + 2 * PAD)

    def spring_to(self, spring, target):
        """Move a spring, or put it in place at once while motion is off or nobody sees the Island."""
        spring.target = float(target)
        if spring.settled:
            return
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            spring.snap(spring.target)
            self.place(self.phase)

    def typed(self, text):
        self.main.wake_local_model()
        self.send.setVisible(bool(text.strip()))
        self.mic.setVisible(not text.strip())
        if self.shown == "listen":
            self.arrange()

    def release_mic(self):
        self.main.voice.release()
        self.sync()

    def paint_drop(self, p, shape):
        """A glowing dashed zone with a bobbing file arrow and "Drop files here"."""
        colors = INK
        strength = max(0.0, min(1.0, self.drop.value))
        time = self.drop_clock.elapsed() / 1000
        p.save()
        p.setClipPath(shape)
        if self.phase > FACE_GONE:
            cover = QColor(INK.shell)
            cover.setAlpha(round(215 * strength))
            p.fillPath(shape, cover)
        glow = QColor(colors.accent)
        glow.setAlpha(round((26 + 20 * sin(time * 4)) * strength * (1.5 if self.drop_over else 1)))
        p.fillPath(shape, glow)
        pen = QPen(QColor(colors.accent), 1.6, Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([3.2, 3.2])
        pen.setDashOffset(-time * 6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        edge = QColor(colors.accent)
        edge.setAlpha(round(235 * strength))
        pen.setColor(edge)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        zone = self.pill.adjusted(6, 6, -6, -6)
        p.drawPath(soft_rect(zone, self.radius - 6))
        p.restore()
        # A page with an arrow that bobs down, so the target reads as "put it here".
        bob = 2.2 * sin(time * 6) * strength
        centre = QPointF(self.pill.center().x() - 52, self.pill.center().y())
        ink = QColor(INK.text)
        ink.setAlpha(round(235 * strength))
        p.setPen(
            QPen(
                ink, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin
            )
        )
        page = QPainterPath()
        page.moveTo(centre.x() - 6, centre.y() - 9)
        page.lineTo(centre.x() + 2, centre.y() - 9)
        page.lineTo(centre.x() + 6, centre.y() - 5)
        page.lineTo(centre.x() + 6, centre.y() + 9)
        page.lineTo(centre.x() - 6, centre.y() + 9)
        page.closeSubpath()
        p.drawPath(page)
        p.drawLine(
            QPointF(centre.x(), centre.y() - 3 + bob), QPointF(centre.x(), centre.y() + 5 + bob)
        )
        p.drawLine(
            QPointF(centre.x() - 3, centre.y() + 2 + bob), QPointF(centre.x(), centre.y() + 5 + bob)
        )
        p.drawLine(
            QPointF(centre.x() + 3, centre.y() + 2 + bob), QPointF(centre.x(), centre.y() + 5 + bob)
        )
        font = p.font()
        font.setPixelSize(15)
        font.setBold(True)
        p.setFont(font)
        message = self.main.t("drop_release" if self.drop_over else "drop_hint")
        box = QRectF(centre.x() + 14, centre.y() - 12, self.pill.width() - 80, 24)
        p.drawText(box, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, message)

    def paint_shine(self, p, shape):
        """A soft diagonal band of light that crosses the pill once."""
        t = self.shine.currentValue()
        width = max(60.0, self.pill.width() * 0.28)
        x = self.pill.left() - width + (self.pill.width() + 2 * width) * t
        band = QLinearGradient(
            x, self.pill.top(), x + width, self.pill.top() + self.pill.height() * 0.6
        )
        peak = round(70 * sin(pi * t))
        band.setColorAt(0.0, QColor(255, 255, 255, 0))
        band.setColorAt(0.5, QColor(255, 255, 255, peak))
        band.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.save()
        p.setClipPath(shape)
        p.fillPath(shape, band)
        p.restore()

    def paint_ripple(self, p, shape):
        """Two rings that spread from the place the file was dropped."""
        t = self.ripple.currentValue()
        p.save()
        p.setClipPath(shape)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for lag, tone, width in (
            (0.0, INK.accent, 2.6),
            (0.18, INK.violet, 1.8),
        ):
            step = max(0.0, min(1.0, (t - lag) / (1 - lag)))
            if step <= 0:
                continue
            ring = QColor(tone)
            ring.setAlpha(round(210 * (1 - step)))
            p.setPen(QPen(ring, width))
            radius = 8 + 130 * step
            p.drawEllipse(self.ripple_at, radius, radius * 0.7)
        p.restore()

    def set_drop(self, target):
        """Stretch the pill into a drop zone (1.0), a hint that one is near (0.55), or relax it."""
        self.drop.target = float(target)
        active = target > 0 or self.drop.value > 0.01
        if active:
            self.drop_tick.start()
        else:
            self.drop_tick.stop()
        self.spring_to(self.drop, target)
        if target == 0:
            QTimer.singleShot(420, self.finish_drop)

    def finish_drop(self):
        if self.drop.target == 0 and self.drop.value < 0.02:
            self.drop_tick.stop()
            self.sync()

    @staticmethod
    def dropped_files(mime):
        return (
            [url.toLocalFile() for url in mime.urls() if url.isLocalFile()]
            if mime.hasUrls()
            else []
        )

    def dragEnterEvent(self, event):
        if self.dropped_files(event.mimeData()):
            event.acceptProposedAction()
            if not self.drop_over:
                self.drop_over = True
                self.eye.react("wake")
            self.set_drop(1.0)
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if self.dropped_files(event.mimeData()):
            event.acceptProposedAction()
            # The eye follows the file being carried.
            self.eye.glance(
                *(lambda v: (v.x() / 40.0, v.y() / 40.0))(
                    event.position() - QPointF(self.width() / 2, self.height() / 2)
                ),
                seconds=0.6,
            )

    def dragLeaveEvent(self, event):
        self.drop_over = False
        self.set_drop(0.55 if self.drop_hint else 0.0)

    def dropEvent(self, event):
        files = self.dropped_files(event.mimeData())
        if not files:
            event.ignore()
            return
        event.acceptProposedAction()
        self.drop_over = self.drop_hint = False
        self.ripple_at = QPointF(event.position())
        self.ripple.stop()
        self.ripple.start()
        self.set_drop(0.0)
        effects.play("drop")
        self.main.take_files(files)

    def pref(self, key, default=""):
        """A saved setting, or the default while the app is shutting down and storage is closed."""
        try:
            return self.main.store.preference(key, default)
        except FairyError:
            return default

    def poll_magnet(self):
        """Open the drop zone early when something is dragged near the island.

        Windows does not say that a file is being dragged until the pointer is over a window,
        so this watches for a held left button that has moved and is close to the island.
        """
        if self.pref("island_magnet", "1") != "1":
            return
        busy = self.main.worker is not None or self.drop_over or self.press_at is not None
        if busy or not self.isVisible() or self.expanded:
            return
        held = bool(ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000)
        cursor = QCursor.pos()
        if not held:
            self.press_origin = None
            if self.drop_hint:
                self.drop_hint = False
                self.set_drop(0.0)
            return
        if self.press_origin is None:
            self.press_origin = (cursor, self.drop_clock.elapsed())
            return
        origin, since = self.press_origin
        dragged = (
            cursor - origin
        ).manhattanLength() > 28 and self.drop_clock.elapsed() - since > 150
        reach = self.geometry().adjusted(
            -MAGNET_RANGE, -MAGNET_RANGE // 2, MAGNET_RANGE, MAGNET_RANGE
        )
        if dragged and reach.contains(cursor) and not self.drop_hint:
            self.drop_hint = True
            self.set_drop(0.55)
        elif self.drop_hint and not reach.contains(cursor):
            self.drop_hint = False
            self.set_drop(0.0)

    def show_attached(self, added, errors):
        """Say what was attached, or why a file was not, on the pill for a moment."""
        t = self.main.t
        if errors:
            self.notice = self.main.error_text(errors[0])
            self.eye.react("error")
        elif added:
            self.notice = (
                t("attached_one", name=added[0].name)
                if len(added) == 1
                else t("attached_many", count=len(added))
            )
            self.eye.react("success")
        else:
            return
        self.notice_timer.start()
        self.sync()

    def say_notice(self, text, ms=NOTICE_SECONDS):
        """A short message on the pill for a moment (for example, that something was remembered)."""
        self.notice = text
        effects.play("notice")
        self.eye.react("success")
        self.eye.glance(0, 0.9, 1.4)  # A glance down at the words that appeared
        self.notice_timer.start(ms)
        self.sync()

    def clear_notice(self):
        self.notice = ""
        self.sync()

    def toggle_files(self):
        """Open or close the list of attached files, where each can be taken off."""
        self.files_shown = bool(self.main.attachments) and not self.files_shown
        self.sync_files()

    def sync_files(self):
        """Chips for the attached files inside the expanded island; the island grows to fit."""
        layout = self.file_bar.layout()
        while layout.count():
            item = layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        count = max(1, len(self.main.attachments))
        room = (self.card_width() - 6 * (count - 1)) // count - 40
        letters = QFont(self.font())  # The chips' own size, see quick="true" in the style
        letters.setPixelSize(12)
        for index, item in enumerate(self.main.attachments):
            picture = 24 if item.kind == "image" else 0
            name = QFontMetrics(letters).elidedText(
                item.name, Qt.TextElideMode.ElideMiddle, max(20, room - picture)
            )
            chip = button(f"{name}  ×".replace("&", "&&"), quick=True)
            chip.setProperty("warn", item.secret)
            chip.setToolTip(self.main.t("attach_remove", name=item.name))
            chip.setAccessibleName(self.main.t("attach_remove", name=item.name))
            chip.clicked.connect(lambda _=False, i=index: self.main.remove_attachment(i))
            previews.decorate(chip, item)
            layout.addWidget(chip)
        layout.addStretch()
        self.tab_only(self.file_bar)
        has_files = bool(self.main.attachments)
        if not has_files:
            self.files_shown = False
        count = len(self.main.attachments)
        self.files_button.setVisible(has_files)
        self.files_button.setChecked(self.files_shown)
        self.files_button.setText(str(count) if count > 1 else "")
        names = ", ".join(item.name for item in self.main.attachments)
        self.files_button.setToolTip(self.main.t("island_files", n=count, names=names))
        self.files_button.setAccessibleName(self.main.t("island_files", n=count, names=names))
        self.arrange()

    def toggle_live_input(self):
        if not live_session_active(self.main):
            return
        muted = not getattr(self.main, "_live_mic_muted", False)
        self.main._live_mic_muted = muted
        cloud = getattr(self.main, "gemini_live_worker", None)
        if cloud is not None:
            cloud.set_input_muted(muted)
        voice = self.main.voice
        if voice.process:
            if muted:
                voice.end_command()
                voice.cancel_draft()
            voice.write("input_muted", muted)
        self.sync()

    def press_listening(self):
        """The first switch: waiting for the name, or the end of the live assistant while that is on."""
        if live_session_active(self.main):
            toggle_live_session(self.main)
        else:
            self.main.toggle_mic()

    def toggle_more(self):
        """Open or close the second row of switches."""
        self.more_on = not self.more_on
        self.sync()

    def set_progress(self, text, number, total):
        """What Fairy is about to do on the PC, with the step number out of the allowed steps."""
        self.live, self.step = text, (number, total)
        self.sync()
        self.update()

    def set_detail(self, text):
        """Progress of the web search: the page being read and how many are done."""
        self.live, self.step = f"{self.main.t('web_read')} {text}", (0, 0)
        self.sync()

    def clear_live(self):
        self.live, self.step = "", (0, 0)
        self.sync()
        self.update()

    def set_level(self, value):
        self.activity_dots.level = max(value, self.activity_dots.level * 0.55)
        self.activity_dots.update()

    def set_attention(self, kind):
        """Keep the pill open on a step that needs the user, until they look at it."""
        self.attention = kind
        effects.play("alert")
        self.eye.react("error")
        self.sync()
        if self.isVisible():
            self.reply_timer.stop()
            self.peek()

    def show_question(self, question):
        """Open with the question and its answers, each on its own line; it stays until answered."""
        self.question = question
        layout = self.ask_bar.layout()
        while layout.count():
            old = layout.takeAt(0).widget()
            old.hide()
            old.setParent(None)
            old.deleteLater()
        needs = [Answer.need(number, option) for number, option in enumerate(question.options, 1)]
        gap, width, count = 8, self.card_width(), len(needs)
        if sum(needs) + gap * (count - 1) <= width:
            per = count  # Short answers stand side by side
        else:
            per = 2 if count > 2 and max(needs) <= (width - gap) // 2 else 1
        for start in range(0, count, max(1, per)):
            line = QWidget()
            beside = QHBoxLayout(line)
            beside.setContentsMargins(0, 0, 0, 0)
            beside.setSpacing(gap)
            for number, option in list(enumerate(question.options, 1))[start : start + per]:
                chip = Answer(number, option, width, short=per > 1)
                chip.clicked.connect(lambda _=False, answer=option: self.main.answer_question(answer))
                beside.addWidget(chip, needs[number - 1] if per == count else 1)
            layout.addWidget(line)
        self.tab_only(self.ask_bar)
        self.attention = "ask"
        self.sync()
        if self.isVisible():
            self.reply_timer.stop()
            self.expand(True)
            self.reply_peek = True

    def clear_question(self):
        if self.question is None:
            return
        self.question = None
        if self.attention == "ask":
            self.attention = ""
        self.sync()

    def ask_confirmation(
        self,
        summary: str,
        *,
        approve_label: str = "",
        deny_label: str = "",
        risk_level: str = "medium",
        callback=None,
    ) -> None:
        """Open with what Fairy wants to do and two buttons; it stays until one is pressed."""
        if self._confirm_callback is not None:
            prev = self._confirm_callback
            self._confirm_callback = None
            prev(False)
        self._confirm_callback = callback
        self._confirm_risk = risk_level
        high = risk_level == "high"
        self.set_tone(self.approve_btn, "stop" if high else "accent")  # A risky yes must not look like the usual one
        self.approve_btn.setIcon(icon("check", "#FFFFFF" if high else INK.ink, 18, 2))
        self.confirm_label.setText(word_breaks(summary))
        self.confirm_label.setAccessibleName(summary)
        for item, text in (
            (self.approve_btn, approve_label or self.main.t("island_approve")),
            (self.deny_btn, deny_label or self.main.t("island_deny")),
        ):
            item.setText(text.replace("&", "&&"))
            item.setAccessibleName(text)
        self.confirm_bar.show()
        self.reply_timer.stop()
        self.collapse_timer.stop()
        self.expand(True)

    def _resolve_confirmation(self, approved: bool) -> None:
        cb = self._confirm_callback
        self._confirm_callback = None
        self.confirm_bar.hide()
        self.confirm_label.clear()
        self.sync()
        if cb is not None:
            cb(approved)

    def clear_confirmation(self) -> None:
        """Dismiss the inline confirmation bar and deny any unresolved callback."""
        if self._confirm_callback is None and self.confirm_bar.isHidden():
            return
        self._resolve_confirmation(False)

    def _on_escape(self) -> None:
        if not self.confirm_bar.isHidden() or self._confirm_callback is not None:
            self._resolve_confirmation(False)
        self.expand(False)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._on_escape()
            event.accept()
            return
        if self.question is not None and self.expanded and event.text().isdigit():
            number = int(event.text())
            if 1 <= number <= len(self.question.options):
                self.main.answer_question(self.question.options[number - 1])
                event.accept()
                return
        super().keyPressEvent(event)

    def show_copied(self, done):
        text = self.main.t("island_copied" if done else "island_copy")
        self.reply_copy.setToolTip(text)
        self.reply_copy.setAccessibleName(text)
        self.reply_copy.setIcon(icon("check" if done else "copy", OK if done else INK.text, 18, 2))

    def copy_reply(self):
        QApplication.clipboard().setText(plain(self.reply.toPlainText()))
        self.show_copied(True)
        self.copy_flash.start()

    # -- drowsy after a long quiet while --------------------------------------------------------------

    def idle_seconds(self):
        return idle_seconds()

    def check_drowsy(self):
        quiet = (
            self.main.worker is None
            and not self.expanded
            and self.state in ("idle", "complete", "cancelled")
            and getattr(getattr(self.main, "voice", None), "state", "off")
            in ("off", "armed", "paused")
            and not self.camera_live()
            and not self.cloud_hears()
        )
        asleep = bool(
            quiet
            and self.main.motion_enabled
            and self.isVisible()
            and self.idle_seconds() >= DROWSY_AFTER
        )
        self.set_drowsy(asleep)

    def set_drowsy(self, asleep):
        target = 1.0 if asleep else 0.0
        if self.drowsy.target == target:
            return
        self.drowsy.target = target
        self.eye.set_lid(0.7 if asleep else 0.0)
        if not asleep and self.main.motion_enabled and self.isVisible():
            # Woken: a startled bounce and wide eyes.
            self.eye.pop.velocity += 2.4
            self.eye.dilate.velocity += 1.6
            self.eye.drive_reactions()
        self.spring_to(self.drowsy, target)

    # -- the eye follows what happens ---------------------------------------------------------------

    def eye_follows_state(self):
        """A squint while Fairy thinks; wide eyes otherwise. (The pointer, drops and notices glance separately.)"""
        if self.drowsy.target > 0:
            return
        thinking = self.state == "waiting" and self.main.worker is not None
        self.eye.set_lid(0.22 if thinking else 0.0)

    def set_live_voice(
        self,
        mic_state: str | None = None,
        *,
        heard: str | None = None,
        level: float | None = None,
    ) -> None:
        """Show live mid-task voice/hearing cues directly inside Fairy Island (zero overlap)."""
        if mic_state == "hearing":
            self.mic_hearing = True
            self.heard_timer.stop()
        elif mic_state == "heard":
            self.mic_hearing = False
            self.heard_timer.start()
        elif mic_state in ("", "listening"):
            self.mic_hearing = False
            if mic_state == "":
                self.heard_live = ""
        if heard is not None:
            self.heard_live = " ".join(heard.split())[:52]
            if self.heard_live and mic_state != "hearing":
                self.heard_timer.start()
        if level is not None:
            self.set_level(level)
        self.sync()

    def clear_live_voice(self) -> None:
        self.heard_timer.stop()
        self.mic_hearing = False
        self.heard_live = ""
        self.sync()

    def aura_for(self, voice):
        """The colour the rim should take now, or None for the normal accent rim."""
        if self.state == "error":
            return QColor(INK.danger)
        if not self.confirm_bar.isHidden():
            return QColor(AURA["control"])
        heard = voice is not None and voice.state in ("listening", "transcribing")
        if self.mic_hearing or heard or self.cloud_hears():
            return QColor(AURA["listening"])
        if (self.main.worker and getattr(self.main.worker, "desktop", None)) or self.state.startswith(
            "desktop_"
        ):
            return QColor(AURA["control"])
        if self.main.worker is not None or self.question is not None:
            return QColor(AURA["working"])
        if self.hand_control().enabled:
            hands = self.hand_control()
            return QColor(AURA["hand_paused" if hands.controller.paused else "hand"])
        if self.camera_live():
            return QColor(AURA["camera"])
        if self.state == "complete":
            return QColor(AURA["complete"])
        return None

    def hand_control(self):
        """The hand-control service, or an inert stand-in while the window is still being built."""
        camera = getattr(self.main, "camera", None)
        return camera.hands if camera is not None else NO_HANDS

    def cloud_hears(self):
        """Gemini Live is on: the microphone, and in Control mode the screen, leave this PC. `voice` knows nothing of it."""
        return getattr(self.main, "gemini_live_worker", None) is not None and not (live_session_active(self.main) and getattr(self.main, "_live_mic_muted", False))

    def hand_gesture(self, state, text):
        """The eye answers what the hand really did (a click presses it, a drag looks along, a stop closes it)."""
        if state in ("click", "right", "drop"):
            self.eye.react("press")
        elif state in ("drag", "scroll", "zoom"):
            self.eye.react("wake")
        elif state == "lost":
            self.eye.react("error")
        elif state == "paused":
            self.eye.glance(0, 0.6, 0.8)
        cursor = self.hand_control().controller.cursor
        if self.hand_control().enabled and state in ("point", "drag"):
            self.eye.glance((cursor[0] - 0.5) * 2, (cursor[1] - 0.5) * 2, 0.4)
        self.sync()

    def camera_live(self):
        camera = getattr(self.main, "camera", None)
        live = camera is not None and getattr(camera, "state", "") == "live"
        if live != getattr(self, "camera_was_live", False):
            self.camera_was_live = live
            if live:
                # The small camera appears at the island's side: the eye looks at it, wide awake.
                self.set_drowsy(False)
                self.eye.glance(-0.9 if self.align == 2 else 0.9, 0.0, 1.3)
        return live

    def set_aura(self, color):
        if color is not None:
            self.aura_color = color
        self.spring_to(self.tint, 1.0 if color is not None else 0.0)

    def begin_reply(self, asked=""):
        """A new request: `asked` is what the user wrote, shown over the answer."""
        self.clear_question()
        self.attention = self.why = ""
        self.asked = " ".join(asked.split())
        self.asking = self.reply_on = self.brief = False
        self.reply.source_urls.clear()
        self.stop_reply_finish()
        self.reply.clear()
        self.expand(False)

    def fit_reply(self):
        """The whole answer when it fits, with a scroll bar only when it really is longer than the card may be."""
        text_height = self.reply.document().size().height()
        screen = (self.main.screen() or QApplication.primaryScreen()).availableGeometry().height()
        most = max(100, min(REPLY_MAX_HEIGHT, screen - 260))
        self.reply.setFixedHeight(max(26, min(most, round(text_height) + 4)))
        self.reply.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
            if text_height + 4 > most
            else Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.reply_card.updateGeometry()  # Or the card is measured with the height the answer had before
        self.fit_card()

    def append_reply(self, text):
        if not text:
            return
        scroll = self.reply.verticalScrollBar()
        follow = scroll.maximum() - scroll.value() < 8
        cursor = QTextCursor(self.reply.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(word_breaks(text))
        first = not self.reply_on and bool(self.reply.toPlainText().strip())
        if first:
            self.reply_on = True
            self.arrange()
        self.fit_reply()
        if first and not (self.main.worker is not None and self.main.worker.desktop):
            self.offer_reply()
        elif self.brief:
            self.arrange()
        if follow:
            scroll.setValue(scroll.maximum())

    def offer_reply(self):
        """With the big chat in view the answer is read there; the capsule stays small."""
        if self.reply_on and self.isVisible() and (self.typed_here or not self.main.chat_on_screen()):
            self.peek()

    def peek(self):
        """Open by itself, small: pointing at it or a press on it shows the whole answer."""
        reading = self.expanded and not self.brief  # The user has it open already
        self.reply_peek = True
        self.expand(True, brief=not reading)

    def read_on(self):
        """From the small card to the whole answer. From now on it closes when the pointer leaves."""
        self.reply_peek = False
        self.attention = "" if self.question is None else self.attention
        self.expand(True)

    def finish_reply(self, state, *, tail, sources=(), question=None, stay=0):
        self.append_reply(tail)
        self.reply_at = monotonic()
        if state == "complete":
            self.reply.finish_markdown(INK)
            append_sources(self.reply, sources, self.main.t)
            self.fit_reply()
            self.reply.moveCursor(QTextCursor.MoveOperation.Start)  # Qt scrolls to the cursor when first shown
            self.reply.verticalScrollBar().setValue(0)
            if self.reply_card.isVisible() and self.expanded and self.main.motion_enabled:
                self.paint_reply_finish(1.0)
                self.reply_finish.start()
        self.reply.setPlaceholderText(self.main.t(state))
        if question is not None:
            # What is copied is the question itself, not the ASK: lines it was written in.
            self.reply.setPlainText(word_breaks(self.main.question_text(question)))
            self.show_question(question)
            return
        worker = self.main.worker
        if state == "complete" and worker is not None and worker.desktop:
            aloud = live_session_active(self.main) or getattr(worker, "live_task", False)
            if live_muted(self.main) or not aloud:
                self.offer_reply()
        if self.brief:
            self.arrange()
        if self.reply_peek:
            self.reply_timer.start(max(REPLY_STAY, stay))

    def paint_reply_finish(self, strength):
        self.reply.veil = strength
        self.reply.viewport().update()

    def stop_reply_finish(self):
        self.reply_finish.stop()
        self.paint_reply_finish(0.0)

    def ask_again(self):
        """On to a new question: the field instead of the answer, ready to type."""
        self.asking = True
        self.reply_peek = False
        self.reply_timer.stop()
        self.expand(True)
        self.activateWindow()
        self.entry.setFocus()

    def show_last_answer(self):
        self.asking = False
        self.reply_at = monotonic()
        self.sync()

    def end_reply_peek(self):
        self.reply_peek = False
        self.collapse_if_outside()

    def note_turn(self, state):
        """Write what this turn did into Fairy's diary: once per kind of work, and how it ended."""
        kind = (
            "search"
            if state in ("web_search", "web_read")
            else "desktop"
            if state.startswith("desktop_")
            else {"complete": "chat", "error": "error"}.get(state)
        )
        if kind and kind not in self.turn_notes:
            self.turn_notes.add(kind)
            self.main.note_activity(kind)
        if state in ("complete", "error", "cancelled"):
            self.turn_notes.clear()

    def set_state(self, state):
        self.reset.stop()
        if state == "error" and state != self.state:
            self.why = self.main.status.text() or self.main.t("error")
            self.reply_at = monotonic()
            self.asking = False
        if state != self.state:
            self.note_turn(state)
        if state != self.state and state in ("complete", "error"):
            self.eye.react("success" if state == "complete" else "error")
            if state == "error":
                effects.play("error")
            if (
                state == "complete"
                and self.isVisible()
                and self.main.motion_enabled
                and self.main.quality != "Eco"
            ):
                self.shine.stop()
                self.shine.start()
        failed = state == "error" and state != self.state
        self.state = state
        self.sync()
        if failed and self.isVisible() and (self.typed_here or not self.main.chat_on_screen()):
            self.reply_peek = True  # Say why where the user asked
            self.expand(True)
            self.reply_timer.start(REPLY_STAY)
        if self.isVisible() and self.main.motion_enabled:
            self.eye.start_motion()
        if state in {"complete", "error", "cancelled"}:
            self.reset.start()

    def open_chat(self):
        self.main.close_settings()
        if self.main.isMinimized():
            self.main.showNormal()
        self.main.show()
        self.main.keep_on_screen()  # It may be open already, half under the taskbar
        self.main.raise_()
        self.main.activateWindow()
        self.main.input.setFocus()
        self.expand(False)

    def submit(self):
        if self.main.worker is not None or self.main.voice_window_worker is not None:
            self.main.stop_response()
        elif not self.main.profile.model and not self.main.model_free_prompt(self.entry.text()):
            self.open_provider()
        elif self.entry.text().strip():
            if self.ask(self.entry.text().strip()) and self.main.voice_window_worker is None:
                self.entry.clear()

    def ask(self, text):
        """Send a request; when it cannot go out the chat opens, where it says why."""
        sent = self.main.send(quick_prompt=text)
        if not sent and self.main.status.text():
            self.open_chat()
        return sent

    def try_again(self):
        if self.asked and self.main.worker is None:
            self.ask(self.asked)

    def open_provider(self):
        self.open_chat()
        self.main.open_settings(section="provider")

    def press_action(self):
        if self.shown != "listen":
            self.submit()
            return
        voice = self.main.voice
        voice.end_talk() if voice.armed else voice.stop()
        self.sync()

    def toggle(self):
        """A press on the closed capsule: open, ready to type."""
        self.expand(True)
        if not self.field.isHidden():
            self.activateWindow()
            self.entry.setFocus()

    def toggle_music_box(self) -> None:
        """The ♪ chip: show or hide the music box beside the island (it still only appears while something plays)."""
        on = self.pref("music_card", "1") == "1"
        self.main.store.set_preference("music_card", "0" if on else "1")
        self.music.prefs_at = -10.0
        self.music.refresh()
        self.main.music_card.check()
        self.sync()

    def show_model_line(self):
        text = shown = self.model_title
        if self.main.worker is not None and self.task_clock.isValid():
            seconds = self.task_clock.elapsed() // 1000
            text = shown = f"{text} · {self.main.t('island_elapsed', seconds=seconds)}"
            if self.main.worker.desktop and control.STOP_KEYS:
                shown = self.main.t("island_stop_key", keys=control.STOP_KEYS)  # Whole, never cut
                text += " · " + shown
        self.model_text = shown
        self.stop_hint.setText(shown)
        self.stop_hint.setToolTip(text)
        if self.shown == "think":  # The seconds go on between two changes
            self.kind.setText(word_breaks(self.heading("think")[0]))

    def set_bud(self, shown):
        self.spring_to(self.bud, 1.0 if shown else 0.0)

    def press_feedback(self, pressed):
        self.squish.target = 1.0 if pressed else 0.0
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            self.squish.snap(0.0)
        if pressed:
            self.eye.react("press")

    def hover_feedback(self, inside):
        self.glow.target = 1.0 if inside else 0.0
        if self.main.motion_enabled and self.isVisible() and self.main.quality != "Eco":
            self.drive_motion()
        else:
            self.glow.snap(0.0)
            self.update()

    def settle_motion(self):
        self.motion.stop()
        self.opening.snap(float(self.expanded))
        for spring in (self.offset_x, self.offset_y, self.squish, self.glow, self.stretch):
            spring.snap(0)
        for spring in (self.wide, self.tall, self.side, self.swap, self.bud, self.tint, self.drowsy, self.lean_x, self.lean_y):
            spring.snap(spring.target)
        self.shine.stop()
        self.place(self.opening.value)

    def drive_motion(self):
        if not self.motion.isActive() and any(not s.settled for s in self.springs):
            self.clock.start()
            self.motion.start()

    def advance_motion(self):
        if (
            not self.expanded
            and self.opening.value > 0
            and self.state != "waiting"
            and self.press_at is None
            and self.dismissed_cursor is None
        ):
            # Windows can coalesce enter events during consecutive native resizes.
            cursor = QCursor.pos()
            if self.hit(cursor) and not self.over_bud(cursor):
                self.expand(True)
        dt = min(self.clock.restart() / 1000, 0.08)
        glowing = not self.glow.settled
        for spring in self.springs:
            spring.advance(dt)
        self.place(self.opening.value)
        if glowing:
            self.update()
        if all(s.settled for s in self.springs):
            self.motion.stop()

    def expand(self, expanded, brief=False):
        self.hover_timer.stop()
        self.collapse_timer.stop()
        changed = expanded != self.expanded
        if changed and self.isVisible():
            effects.play("open" if expanded else "close")
        self.expanded = expanded
        unfolded = expanded and not brief and (changed or self.brief)
        if expanded:
            if changed:
                self.more_on = False
            self.brief = brief  # Closing, it keeps the card that it closes with
            if changed and not self.reply_peek and monotonic() - self.reply_at >= REPLY_FRESH:
                self.shown = "ask"  # An old answer is one press away; the island opens for a new question
            self.details.show()  # Before the first frame, so the field can take the typing
            self.idle_since = monotonic()
            if self.isVisible():
                self.collapse_timer.start()  # Opened under the pointer: a missed leave event must not leave it open
            self.dismissed_cursor = None
        else:
            if changed and self.shown == "error":
                self.why = ""  # Read
            self.attention = ""
            cursor = QCursor.pos()
            self.dismissed_cursor = cursor if self.isVisible() and self.hit(cursor) else None
            self.reply_timer.stop()
            self.reply_peek = False
            self.entry.clearFocus()
        self.details.setEnabled(expanded)
        self.opening.target = float(expanded)
        # Opening springs a little too far and back, closing does not.
        self.opening.stiffness, self.opening.damping = (230, 22) if expanded else (300, 32)
        self.sync()
        if unfolded and self.shown == "reply":  # The answer was written while its box was hidden and had no width
            self.details.layout().activate()
            self.reply_card.layout().activate()
            self.fit_reply()
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            self.settle_motion()

    def place(self, phase):
        self.phase = phase
        opened = max(0.0, min(1.0, phase))
        screen = self.main.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        pull = abs(self.offset_y.value)
        stretch = abs(self.offset_x.value) * 0.17 - pull * 0.16
        drop = self.drop.value * (1 - opened)
        swell = max(0.0, self.glow.value) * (1 - opened)  # It grows a little under the pointer
        closed_height = blend(drop, CLOSED_HEIGHT, DROP_HEIGHT)
        base_height = (
            blend(phase, closed_height, min(self.tall.value, area.height() - self.gap - 16))
            + pull * 0.20
            + 4 * swell
        )
        press = self.squish.value
        pull_x = abs(self.stretch_dir[0]) * self.stretch.value
        pull_y = abs(self.stretch_dir[1]) * self.stretch.value
        # Along the drag it lengthens, across it it thins (the volume stays about the same);
        # sleepiness makes it a little smaller.
        closed_width = blend(drop, self.wide.value, max(DROP_WIDTH, self.wide.value))
        final_width = round(EXPANDED_WIDTH * self.scale)
        # An idle scene may need more room and moves the capsule; following the pointer she leans a little.
        wider, taller, move_x, move_y = (part * (1 - opened) for part in self.stage.room())
        lean_x, lean_y = self.lean_x.value * (1 - opened), self.lean_y.value * (1 - opened)
        width = round(
            blend(phase, closed_width, final_width)
            + wider
            + 5 * abs(lean_x)
            + stretch
            + 12 * swell
            - SQUISH_WIDTH * press
            + 40 * pull_x
            - 14 * pull_y
            - 8 * self.drowsy.value * (1 - opened)
        )
        height = round(base_height + taller - SQUISH_HEIGHT * press - 7 * pull_x + 14 * pull_y)
        self.radius = blend(opened, height / 2 if drop < 0.01 else 24, OPEN_RADIUS)
        # The stop button buds from the end that faces the open screen side.
        side = -1 if self.align == 2 else 1
        r1 = min(CLOSED_HEIGHT, height) / 2
        center_y = r1
        grown = self.bud.value
        r2 = BUD_RADIUS * (0.6 + 0.4 * max(0.0, min(1.0, grown))) if grown > 0.001 else 0.0
        travel = max(0.0, grown) * (r1 + BUD_GAP + BUD_RADIUS)
        extra = max(0, ceil(travel - r1 + r2 + 1)) if r2 else 0
        left = extra if side < 0 else 0
        self.pill = QRectF(left, 0, width, height)
        anchor_x = left + width - r1 if side > 0 else left + r1
        self.bud_anchor = (QPointF(anchor_x, center_y), r1)
        self.bud_center = QPointF(anchor_x + side * travel, center_y)
        self.bud_radius = r2
        total = width + extra
        x = (area.left() + 8, area.center().x() - width // 2, area.right() - width - 7)[self.align]
        shift = round(move_x + 3 * lean_x)
        x = max(area.left(), min(area.right() - total + 1, x - left + round(self.offset_x.value) + shift))
        self.flush = (
            self.gap == 0 and self.offset_y.value < 1
        )  # Dragged down, it is a floating capsule again
        top = area.top() + self.gap + round(self.offset_y.value)
        y = max(area.top(), top + round((base_height + taller - height) / 2) + round(move_y + 2 * max(0.0, lean_y)))
        if self.flush:
            y = (
                area.top()
            )  # Pressing or stretching changes the height only; the island stays on the edge
        # Where the middle of the resting capsule is, so that what a scene draws does not shake as the capsule grows.
        self.stage.origin = QPointF(left + width // 2 - shift, top + CLOSED_HEIGHT / 2 - y)
        resized = self.width() != total or self.height() != height
        if resized or self.x() != x or self.y() != y:
            self.setGeometry(x, y, total, height)
        # The eye is at its place in the card before the words beside it appear.
        eye = round(blend(opened, EYE_CLOSED, EYE_OPEN))
        at_left = max(self.side.value, min(1.0, self.drop.value * 3))
        self.eye.setGeometry(
            left + round(blend(min(1.0, opened * 2.4), blend(at_left, (width - eye) / 2, 6 + 12 * drop), PAD) + 7 * lean_x),
            round(blend(opened, (min(height, closed_height + 6) - eye) / 2, PAD) + 1.5 * lean_y),
            eye,
            eye,
        )
        if self.badge is not None:
            corner = self.stage.eye_at() + QPointF(eye / 2 - 10, -eye / 2 - 4)
            self.badge.move(round(corner.x()), max(0, round(corner.y())))
        size = round(2 * r2)
        self.bud_button.setGeometry(
            round(self.bud_center.x() - r2), round(center_y - r2), size, size
        )
        self.bud_button.setVisible(grown > 0.55 and self.main.worker is not None)
        closed = phase < FACE_GONE
        # Hidden while held, the pressed button would lose the drag that opens the Island.
        self.summary.setGeometry(left, 0, width, min(height, CLOSED_HEIGHT + 6))
        self.summary.setVisible((closed and self.drop.value < FACE_GONE) or self.press_at is not None)
        self.activity_dots.move(
            left + width - (8 if closed else self.dots_end) - ActivityDots.WIDTH,
            round((height - ActivityDots.HEIGHT) / 2) if closed else PAD + 7,
        )
        # The card keeps its final size while the outline reveals it.
        self.details.setGeometry(
            left + PAD,
            PAD + round(6 * (1 - opened)),
            final_width - 2 * PAD,
            getattr(self, "card_height", EYE_OPEN),
        )
        seen = max(0.0, min(1.0, (phase - 0.4) / 0.5)) * min(1.0, self.swap.value)
        self.reveal.setOpacity(seen * (1 - max(0.0, min(1.0, self.drop.value))))
        self.reveal.setEnabled(self.reveal.opacity() < 1.0)
        self.details.setVisible(phase > 0 or self.expanded)
        key = (total, height, left, round(self.radius, 1), round(self.bud_center.x(), 1), round(r2, 1), self.flush)
        if key == self.mask_key and not self.mask().isEmpty():
            return
        self.mask_key = key
        region = QRegion()
        # One pixel larger than the painted shape: a mask has hard steps, the painted edge is smooth.
        for polygon in self.outline(-1.0).toFillPolygons():
            region = region.united(QRegion(polygon.toPolygon()))
        self.setMask(region)
        if not resized:
            self.update()

    def outline(self, inset=0.0):
        """The silhouette: the capsule, the stop drop and the neck between them."""
        shape = soft_rect(
            self.pill.adjusted(inset, inset, -inset, -inset),
            max(1.0, self.radius - inset),
            square_top=self.flush,  # Attached to the screen edge
        )
        if self.bud_radius:
            radius = self.bud_radius - inset
            bubble = QPainterPath()
            bubble.addEllipse(self.bud_center, radius, radius)
            shape = shape.united(bubble)
            anchor, r1 = self.bud_anchor
            around = max(0.0, inset)  # The mask's extra pixel must not close the gap between them
            neck = metaball(anchor, r1 - around, self.bud_center, self.bud_radius - around)
            if neck is not None:
                shape = shape.united(neck)
        return shape

    def pointer_move(self, pos):
        self.eye.look_at(pos)
        if self.press_at is None:
            return
        delta = pos - self.press_at
        if not self.dragging and delta.manhattanLength() < QApplication.startDragDistance():
            return
        if not self.dragging:
            self.press_feedback(False)
        self.dragging = True
        self.hover_timer.stop()
        self.collapse_timer.stop()
        self.pull_on_drag(pos)
        if delta.y() >= 36 and not self.expanded:
            self.expand(True)
        if delta.y() <= -40 and self.expanded:
            self.expand(False)
        if self.main.motion_enabled:
            self.offset_x.target = 60 * tanh(delta.x() / 92)
            self.offset_y.target = 46 * tanh(delta.y() / 76)
            self.drive_motion()

    def pull_on_drag(self, pos):
        """The faster the island is dragged, the more it stretches along the drag; it wobbles back when it slows."""
        if not self.main.motion_enabled or self.main.quality == "Eco":
            return
        if self.stretch_from is not None:
            moved = pos - self.stretch_from
            seconds = max(0.008, self.stretch_clock.restart() / 1000)
            speed = hypot(moved.x(), moved.y()) / seconds
            if speed > 1:
                self.stretch_dir = (
                    moved.x() / hypot(moved.x(), moved.y()),
                    moved.y() / hypot(moved.x(), moved.y()),
                )
                self.stretch.target = min(1.0, speed / STRETCH_SPEED)
        else:
            self.stretch_clock.start()
        self.stretch_from = pos
        self.stretch_rest.start()
        self.drive_motion()

    def relax_stretch(self):
        self.stretch.target = 0.0
        self.drive_motion()

    def handle_pointer(self, event):
        kind = event.type()
        if kind == QEvent.Type.MouseMove:
            self.pointer_move(event.globalPosition().toPoint())
            return self.dragging
        if (
            kind not in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease)
            or event.button() != Qt.MouseButton.LeftButton
        ):
            return False
        if kind == QEvent.Type.MouseButtonPress:
            self.press_at = event.globalPosition().toPoint()
            self.hover_timer.stop()
            self.press_feedback(True)
            return False
        self.press_feedback(False)
        dragged = self.dragging
        self.press_at = None
        self.dragging = False
        self.stretch_from = None
        self.stretch.target = 0.0
        self.offset_x.target = self.offset_y.target = 0
        self.drive_motion()
        if dragged:
            self.summary.setDown(False)
            self.place(self.phase)  # The header steps aside for the card it was pulled open to
            self.collapse_timer.start()
        return dragged

    def eventFilter(self, obj, event):
        if obj is self.summary:
            return self.handle_pointer(event)
        if obj is self.entry and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self.field.setProperty("focused", event.type() == QEvent.Type.FocusIn)
            self.field.style().unpolish(self.field)
            self.field.style().polish(self.field)
        if obj is self.bud_button and event.type() in (
            QEvent.Type.Enter,
            QEvent.Type.MouseMove,
        ):
            self.hover_timer.stop()  # Aiming at stop: the island must not open and take the button away
        if event.type() == QEvent.Type.MouseMove:
            self.eye.look_at(event.globalPosition().toPoint())
        return super().eventFilter(obj, event)

    def nativeEvent(self, event_type, message):
        # Permit gestures on the header while another Windows app keeps typing focus.
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0021:  # WM_MOUSEACTIVATE
                child = self.childAt(self.mapFromGlobal(QCursor.pos()))
                if (
                    child is None
                    or isinstance(child, QLabel)
                    or type(child) is QWidget
                    or child in (self.summary, self.activity_dots, self.eye, self.bud_button)
                ):
                    return True, 3  # MA_NOACTIVATE, still deliver the mouse event
        return super().nativeEvent(event_type, message)

    def mouseMoveEvent(self, event):
        self.handle_pointer(event)
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):
        self.handle_pointer(event)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if not self.handle_pointer(event) and event.button() == Qt.MouseButton.LeftButton:
            if not self.expanded:
                self.toggle()
            elif self.brief:
                self.read_on()
        super().mouseReleaseEvent(event)

    def hit(self, cursor):
        return self.mask().contains(self.mapFromGlobal(cursor))

    def over_bud(self, cursor) -> bool:
        """The pointer is on (or just next to) the red stop bubble. Opening the island there would make the
        bubble vanish under the pointer, so the island stays closed until the pointer moves off it."""
        if not self.bud_radius or self.bud_button.isHidden():
            return False
        point = QPointF(self.mapFromGlobal(cursor))
        reach = self.bud_radius + 6
        centre = self.bud_center
        return hypot(point.x() - centre.x(), point.y() - centre.y()) <= reach

    def enterEvent(self, event):
        self.set_drowsy(False)  # The pointer arriving wakes it at once
        self.hover_feedback(True)
        if self.press_at is None and (self.expanded or self.state != "waiting"):
            self.eye.look_at(event.globalPosition().toPoint())
            # Geometry and mask changes can deliver an enter event during a frame.
            # Recheck after that frame and reverse immediately if already closing.
            if self.phase > 0 and not (self.expanded and self.brief):
                self.open_on_hover()
            else:
                self.hover_timer.start(HOVER_DELAY)
        super().enterEvent(event)

    def leaveEvent(self, event):
        cursor = QCursor.pos()
        if not self.hit(cursor):
            self.hover_feedback(False)
            self.eye.look_at(None)
            self.hover_timer.stop()
            if cursor != self.dismissed_cursor:
                self.dismissed_cursor = None
            if self.expanded and not self.collapse_timer.isActive():
                self.collapse_timer.start()
        super().leaveEvent(event)

    def open_on_hover(self):
        cursor = QCursor.pos()
        if self.press_at is not None or not self.isVisible() or not self.hit(cursor):
            return
        if self.over_bud(cursor):
            return
        if self.expanded:
            if not self.collapse_timer.isActive():
                self.collapse_timer.start()
            if self.brief:
                self.read_on()
        elif self.state != "waiting" and cursor != self.dismissed_cursor:
            self.expand(True)

    def collapse_if_outside(self):
        if not self.expanded or self.reply_peek or self.press_at is not None:
            return
        if self.attention or self.question is not None or not self.confirm_bar.isHidden():
            return  # Waiting for an answer: it stays until the user deals with it
        voice = getattr(self.main, "voice", None)
        if (
            voice
            and voice.island_draft
            and not live_session_active(self.main)
            and voice.state in ("starting", "listening", "transcribing")
        ):
            self.collapse_timer.start()
            return
        focus = QApplication.focusWidget()
        cursor = QCursor.pos()
        if self.hit(cursor):
            self.idle_since = monotonic()
            self.collapse_timer.start()  # Still under the pointer: look again, never wait for a click
            return
        # A half-written message keeps it open; a focused but empty box only for a few seconds after the
        # pointer was last here (long enough to start typing after a shortcut), so it never pins it open.
        if (
            self.isActiveWindow()
            and focus is not None
            and self.isAncestorOf(focus)
            and (
                (focus is self.entry and (self.entry.text().strip() or monotonic() - self.idle_since < FOCUS_GRACE))
                or (focus is not self.entry and self.testAttribute(Qt.WidgetAttribute.WA_KeyboardFocusChange))
            )
        ):
            self.collapse_timer.start()
            return
        margin = HOVER_MARGIN
        outline = QPainterPath()
        outline.addRoundedRect(
            QRectF(self.rect()).adjusted(-margin, -margin, margin, margin),
            self.radius + margin,
            self.radius + margin,
        )
        if outline.contains(self.mapFromGlobal(cursor)):
            # The pointer can leave the margin without another native leave event.
            self.collapse_timer.start()
            return
        self.expand(False)

    def holo_goal(self) -> float:
        """Full shimmer while Fairy works, a softer one under the pointer, none when idle, off, in Eco or with motion off."""
        if (
            not self.main.motion_enabled
            or self.main.quality == "Eco"
            or self.main.island_holo not in island_pixels.INTENSITY
        ):
            return 0.0
        calm = (
            0.35 if self.phase >= FACE_GONE else 1.0
        )  # An open island is for reading: the shimmer steps back
        if self.main.worker is not None:
            return calm
        return 0.4 * calm * max(0.0, min(1.0, self.glow.value))

    def advance_holo(self) -> None:
        goal, before = self.holo_goal(), self.holo_level
        self.holo_level += (goal - before) * 0.12  # About a third of a second to rise or fade
        if abs(goal - self.holo_level) < 0.01:
            self.holo_level = goal
        if self.holo_level > 0 or before > 0 or self.turning():
            self.update()

    def turning(self):
        """The light runs around the rim while Fairy works."""
        return self.main.worker is not None and self.main.motion_enabled and self.main.quality != "Eco"

    def paint_holo(self, p, shape, rect) -> None:
        header = QRectF(
            rect.left(), rect.top(), rect.width(), min(rect.height(), EYE_OPEN + 2 * PAD)
        )
        island_pixels.paint(
            p,
            shape,
            header,
            QColor(INK.accent),
            monotonic(),
            self.holo_level,
            self.main.island_holo,
        )

    def hideEvent(self, event):
        self.expand(False)
        self.holo_tick.stop()
        self.holo_level = 0.0
        self.sleep_timer.stop()
        self.magnet.stop()
        self.stage.poller.stop()
        self.stage.finish()
        self.drop_hint = self.drop_over = False
        self.press_origin = None
        self.press_at = None
        self.dragging = False
        self.summary.setDown(False)
        self.activity_dots.timer.stop()
        self.task_tick.stop()
        self.stop_reply_finish()
        self.motion.stop()
        self.squish.snap(0)
        self.glow.snap(0)
        super().hideEvent(event)

    def showEvent(self, event):
        self.magnet.start()
        self.stage.poller.start()
        self.holo_tick.start()
        self.sleep_timer.start()
        super().showEvent(event)
        self.sync()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = self.pill.adjusted(0.75, 0.75, -0.75, -0.75)
        shape = self.outline(0.75)
        body = QColor(INK.shell)
        body.setAlpha(self.main.glass_alpha if self.main.quality != "Eco" else 255)
        p.fillPath(shape, body)
        if self.holo_level > 0.01:
            self.paint_holo(p, shape, rect)
        self.stage.paint(p, shape, rect)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(EDGE, 1.2))
        p.drawPath(shape)
        lit = max(0.0, min(1.0, self.tint.value)) if self.aura_color is not None else 0.0
        if lit > 0.01:
            # The state's colour runs around the rim and lights the inside a little, so it reads at a glance.
            partner = QColor(PARTNER.get(self.aura_color.name().upper(), self.aura_color))
            degrees = monotonic() * -140 % 360 if self.turning() else 200
            p.save()
            p.setClipPath(shape)
            if self.main.quality != "Eco":
                p.setPen(QPen(rim_brush(rect, self.aura_color, partner, 0.28 * lit, degrees), 7))
                p.drawPath(shape)
            p.restore()
            p.setPen(QPen(rim_brush(rect, self.aura_color, partner, lit, degrees), 1.6))
            p.drawPath(shape)
        if self.shine.state() == QVariantAnimation.State.Running:
            self.paint_shine(p, shape)
        if self.drop.value > 0.02:
            self.paint_drop(p, shape)
        if self.ripple.state() == QVariantAnimation.State.Running:
            self.paint_ripple(p, shape)
        voice = getattr(self.main, "voice", None)
        if self.phase < FACE_GONE and voice is not None and voice.state == "armed" and not self.side.target:
            # The microphone is open and waits for the name: said by a small green light.
            dot = QColor(OK)
            dot.setAlphaF(1 - 0.55 * self.drowsy.value)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(dot)
            p.drawEllipse(QPointF(self.pill.right() - 14, self.pill.center().y()), 3.5, 3.5)
