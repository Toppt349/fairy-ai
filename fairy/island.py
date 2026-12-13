"""Top-level desktop companion. All animations run for a bounded duration."""

import ctypes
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
    QTextOption,
)
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from . import desktop_control as control
from . import effects, island_pixels, loader25d, previews
from .appearance import stylesheet
from .attachments import chip_text
from .core import FairyError
from .eye_motion import AnimatedEye
from .fullscreen import full_screen_app
from .icons import icon
from .island_music import MusicState
from .liquid import paint_drop_glass
from .rich_text import show_markdown
from .spring import Spring
from .thai_text import plain, word_breaks
from .widgets import append_sources, button, enable_source_links

COLLAPSED_WIDTH = 208
EXPANDED_WIDTH = 384
FOCUS_GRACE = (
    6.0  # Seconds an empty, focused prompt keeps the island open once the pointer has left
)
ENTRY_HEIGHT = 38
QUICK_HEIGHT = 28
QUICK_ROW = QUICK_HEIGHT + 7  # Height of the quick-action chips plus the gap above them
LIVE_EXTRA = 64  # Extra pill width while Fairy shows what it is doing
DROP_WIDTH = 132  # How much wider and taller the pill stretches to take a dropped file
DROP_HEIGHT = 30
MAGNET_RANGE = 140  # Pixels around the island where a dragged file makes it open early
NOTICE_SECONDS = 2600
TOP_GAP = 8  # Default space between the screen's top edge and the island; 0 is flush with the edge
TOP_GAP_MAX = 48
HEADER_HEIGHT = 44
CORNER_RADIUS = 21
HOVER_MARGIN = 8
HOVER_DELAY = 55
REPLY_MAX_HEIGHT = 100
# The rim takes the colour of what matters right now; nothing pulses while Fairy is idle.
AURA = {
    "listening": "#5EE6B0",  # The microphone takes requests without the name
    "camera": "#FFC457",  # The camera is live (a privacy signal, with the small camera beside the island)
    "complete": "#7CE38B",  # A reply just finished (fades back after a few seconds)
    "hand": "#3DE0FF",  # Hand control is on and following the hand
    "hand_paused": "#8FA3B8",  # Hand control is on but paused
}
# Deeper tones for the light theme, where the bright ones would barely show on a pale pill.
AURA_LIGHT = {
    "listening": "#0E9C74",
    "camera": "#C27F00",
    "complete": "#2B9A4C",
    "hand": "#0A8FB0",
    "hand_paused": "#5E7186",
}


class NoHands:
    """What the island sees of hand control before the camera service exists."""

    enabled = False
    controller = SimpleNamespace(paused=True, label="", cursor=(0.5, 0.5))


NO_HANDS = NoHands()
SHINE_MS = 950
DROWSY_AFTER = 180  # Seconds without the user touching the PC before the island gets sleepy
STRETCH_SPEED = 1800  # Pointer speed (pixels a second) at which the island is stretched the most
ANSWER_HEIGHT = 28  # One answer button of a question
QUICK_ICON = 28
TOOL_GAP = 4
TOOL_PADDING = 4
HEADER_LEFT = 54
HEADER_RIGHT = 12
# Press compression in logical pixels, and the companion bubble that buds off the capsule.
SQUISH_WIDTH = 14
SQUISH_HEIGHT = 5
BUD_RADIUS = 15
BUD_GAP = 13
BRIDGE_REACH = 1.55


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


def microphone_icon(color, dpr):
    pix = QPixmap(round(20 * dpr), round(20 * dpr))
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawRoundedRect(QRectF(7, 2, 6, 10), 3, 3)
    p.drawArc(QRectF(4, 3, 12, 12), 180 * 16, 180 * 16)
    p.drawLine(10, 15, 10, 18)
    p.drawLine(7, 18, 13, 18)
    p.end()
    return QIcon(pix)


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


class ReplyCard(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.highlight = 0.0
        self.corner = None  # A small button kept in the top right corner

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.corner is not None:
            self.corner.move(self.width() - self.corner.width() - 6, 6)

    def paintEvent(self, event):
        colors = self.main.colors
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        shape = QPainterPath()
        shape.addRoundedRect(rect, 15, 15)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        fill = QLinearGradient(rect.topLeft(), rect.bottomRight())
        surface = QColor(colors.hover)
        surface.setAlpha(225)
        fill.setColorAt(0, surface)
        fill.setColorAt(1, QColor(colors.surface))
        painter.fillPath(shape, fill)
        painter.setPen(QColor(colors.line))
        painter.drawPath(shape)
        painter.setClipPath(shape)
        edge = QLinearGradient(rect.left(), 0, rect.right(), 0)
        for stop, color, alpha in (
            (0, colors.accent, 0),
            (0.26, colors.accent, 160),
            (0.70, colors.violet, 130),
            (1, colors.violet, 0),
        ):
            ink = QColor(color)
            ink.setAlpha(min(255, round(alpha * (1 + 0.55 * self.highlight))))
            edge.setColorAt(stop, ink)
        painter.fillRect(QRectF(0, 0, rect.width() + 1, 2), edge)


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
            tint = QColor(self.window().main.colors.surface)
            tint.setAlpha(round(55 * self.veil))
            QPainter(self.viewport()).fillRect(event.rect(), tint)

    def finish_markdown(self, colors=None):
        document = self.document()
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
        spacing.setLineHeight(120, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        spacing.setNonBreakableLines(False)
        block = document.begin()
        while block.isValid():
            QTextCursor(block).mergeBlockFormat(spacing)
            block = block.next()


class ActivityDots(QWidget):
    """The header's small moving picture: Fairy thinking, Fairy working, music playing, or the mic level.

    Thinking and working are 2.5D blocks, music is sound bars in the cover's colours (`loader25d`); the microphone shows level bars.
    """

    WIDTH, HEIGHT = 44, 30

    def __init__(self, island):
        super().__init__(island)
        self.island = island
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.step = 0
        self.level = 0.0
        self.mode = None  # "thinking", "working", "music" or None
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
        if self.mode != mode:
            self.mode = mode
            self.step = 0
            self.clock.start()
        self.setVisible(active)
        if self.isVisible() and self.island.main.motion_enabled:
            if not self.timer.isActive():
                self.clock.start()
                self.timer.start()
        else:
            self.timer.stop()
            self.step = 0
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
        return {"thinking": 0.4, "working": 0.3, "music": 0.8}.get(self.mode, 0.0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        voice = getattr(self.island.main, "voice", None)
        if (
            voice is not None
            and voice.state in ("listening", "speaking")
            and not self.island.main.worker
        ):
            self.paint_level(
                painter, self.level if voice.state == "listening" else self.speech_level()
            )
            return
        rect = QRectF(0, 0, self.WIDTH, self.HEIGHT)
        colors = self.island.main.colors
        if self.mode == "music":
            loader25d.paint_music(painter, rect, self.seconds(), colors, self.cover, self.music_bands())
        elif self.mode == "thinking":
            loader25d.paint_thinking(painter, rect, self.seconds(), colors)
        else:
            loader25d.paint_working(painter, rect, self.seconds(), colors)

    def speech_level(self):
        """While Fairy reads aloud: a calm moving level. The speech engine reports no level, so this is drawn, not measured."""
        t = self.step / 12 * tau
        return 0.38 + 0.2 * sin(t) * sin(t * 0.37 + 1.0) + 0.1 * sin(t * 2.3)

    def paint_level(self, painter, level):
        """Four bars that follow the microphone level (listening) or a calm wave (speaking)."""
        shape = (0.55, 1.0, 0.8, 0.45)
        for index, weight in enumerate(shape):
            wobble = 0.82 + 0.18 * sin((self.step + index * 3) / 12 * tau)
            height = 3 + 17 * min(1.0, level * weight * wobble * 1.6)
            ink = QColor(self.island.main.colors.accent)
            ink.setAlpha(150 + round(90 * min(1.0, level * 2)))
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
        self.applied_colors = None
        self.state = "idle"
        self.turn_notes = set()  # What this turn has already put in the diary
        self.expanded = False
        self.phase = 0.0
        self.dismissed_cursor = None
        self.idle_since = 0.0
        self.hover_timer = QTimer(self, singleShot=True)
        self.hover_timer.timeout.connect(self.open_on_hover)
        self.collapse_timer = QTimer(self, singleShot=True, interval=380)
        self.collapse_timer.timeout.connect(self.collapse_if_outside)
        self.opening = Spring(490, 33)
        self.offset_x = Spring(420, 31, tolerance=0.09)
        self.offset_y = Spring(380, 29, tolerance=0.09)
        # Press compression overshoots a little on release, like a soft bubble.
        self.squish = Spring(720, 18, tolerance=0.002)  # Wobbles like water
        self.glow = Spring(260, 27, tolerance=0.004)
        self.wide = Spring(380, 30, tolerance=0.09)
        self.drop = Spring(420, 24, tolerance=0.003)
        self.files_open = Spring(380, 30, tolerance=0.003)
        self.bud = Spring(330, 19, tolerance=0.003)
        self.stretch = Spring(330, 13, tolerance=0.004)  # Pulled along the drag, then wobbles back
        self.drowsy = Spring(120, 22, tolerance=0.004)  # 0 awake, 1 sleepy
        self.stretch_dir = (1.0, 0.0)
        self.stretch_clock = QElapsedTimer()
        self.stretch_from = None
        self.stretch_rest = QTimer(self, singleShot=True, interval=70)
        self.stretch_rest.timeout.connect(self.relax_stretch)
        self.sleep_timer = QTimer(self, interval=2000)
        self.sleep_timer.timeout.connect(self.check_drowsy)
        self.tint = Spring(
            240, 26, tolerance=0.004
        )  # How strongly the rim shows the state's colour
        self.aura_color = None
        self.springs = (
            self.opening,
            self.offset_x,
            self.offset_y,
            self.squish,
            self.glow,
            self.bud,
            self.wide,
            self.drop,
            self.files_open,
            self.tint,
            self.stretch,
            self.drowsy,
        )
        self.align = 1
        self.pill = QRectF(0, 0, COLLAPSED_WIDTH, HEADER_HEIGHT)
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
        self.eye.setGeometry(12, 4, 36, 36)
        self.badge = None  # The special day's mark (`celebrate.py`)
        self.reset = QTimer(self, singleShot=True, interval=4000)
        self.reset.timeout.connect(lambda: self.set_state("idle"))
        self.typed_here = False  # The question being answered was typed here
        self.reply_peek = False
        self.copy_flash = QTimer(self, singleShot=True, interval=1300)
        self.copy_flash.timeout.connect(self.sync)
        self.reply_timer = QTimer(self, singleShot=True, interval=7500)
        self.reply_timer.timeout.connect(self.end_reply_peek)
        self.reply_motion = QVariantAnimation(self, duration=200)
        self.reply_motion.setStartValue(0.0)
        self.reply_motion.setEndValue(0.0)
        self.reply_motion.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.reply_motion.valueChanged.connect(lambda _: self.place(self.phase))
        self.reply_finish = QVariantAnimation(self, duration=280)
        self.reply_finish.setStartValue(1.0)
        self.reply_finish.setEndValue(0.0)
        self.reply_finish.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.reply_finish.valueChanged.connect(self.paint_reply_finish)

        self.summary = button("", flat=True)
        self.summary.setObjectName("islandHeader")
        self.summary.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.summary.clicked.connect(self.toggle)
        self.summary.setParent(self)
        self.summary.setMouseTracking(True)
        self.summary.installEventFilter(self)
        self.mic = button("")
        self.mic.setObjectName("islandMic")
        self.mic.setParent(self)
        self.mic.pressed.connect(lambda: self.main.voice.press(island=True))
        self.mic.released.connect(lambda: self.main.voice.release())
        self.mic_style = None
        self.talk_icon = QIcon()
        self.activity_in_mic = None
        self.bud_button = button("", flat=True)
        self.bud_button.setObjectName("islandBud")
        self.bud_button.setParent(self)
        self.bud_button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.bud_button.clicked.connect(self.main.stop_response)
        self.bud_button.hide()
        self.bud_style = None
        self.activity_dots = ActivityDots(self)
        self.details = QWidget(self)
        self.reveal = QGraphicsOpacityEffect(self.details)
        self.details.setGraphicsEffect(self.reveal)
        details = QVBoxLayout(self.details)
        details.setContentsMargins(0, 0, 0, 0)
        details.setSpacing(7)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setObjectName("islandPrompt")
        self.entry.setFixedHeight(ENTRY_HEIGHT)
        self.entry.returnPressed.connect(self.submit)
        row.addWidget(self.entry, 1)
        self.files_button = button("", qbtn=True)
        self.files_button.setCheckable(True)
        self.files_button.setFixedSize(ENTRY_HEIGHT, ENTRY_HEIGHT)
        self.files_button.setIconSize(QSize(18, 18))
        self.files_button.clicked.connect(self.toggle_files)
        self.files_button.hide()
        row.addWidget(self.files_button)
        self.files_shown = False  # Whether the list of attached files is open under the entry
        self.pause = button("")
        self.pause.setFixedHeight(ENTRY_HEIGHT)
        self.pause.clicked.connect(self.main.pause_desktop)
        self.pause.hide()
        row.addWidget(self.pause)
        self.action = button("", primary=True)
        self.action.setFixedHeight(ENTRY_HEIGHT)
        self.action.clicked.connect(self.submit)
        row.addWidget(self.action)
        self.open_main = button("↗")
        self.open_main.setFixedSize(ENTRY_HEIGHT, ENTRY_HEIGHT)
        self.open_main.clicked.connect(self.open_chat)
        row.addWidget(self.open_main)
        details.addLayout(row)
        self.quick_buttons = []
        self.tool_strip = QWidget(self)
        self.tool_strip.setObjectName("islandToolStrip")
        self.tool_strip.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        strip = QHBoxLayout(self.tool_strip)
        strip.setContentsMargins(TOOL_PADDING, 3, TOOL_PADDING, 3)
        strip.setSpacing(TOOL_GAP)
        for name, glyph, action in (
            ("q_hand_pause", "pause", lambda: self.hand_control().toggle_pause()),
            ("q_hand", "hand", lambda: self.main.toggle_hand_control()),
            ("q_mic", "listen", lambda: self.main.toggle_mic()),
            ("q_control", "desktop", lambda: self.main.toggle_desktop_control()),
            ("q_web", "web", lambda: self.main.toggle_web()),
            ("q_music", "music", lambda: self.toggle_music_box()),
        ):
            chip = button("", qbtn=True)
            chip.setCheckable(True)
            chip.setFixedSize(QUICK_ICON, QUICK_ICON)
            chip.setIconSize(QSize(16, 16))
            chip.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            chip.glyph = glyph
            strip.addWidget(chip)
            chip.clicked.connect(lambda _=False, run=action: run())
            setattr(self, name, chip)
            self.quick_buttons.append(chip)
        # The model's name under "Fairy" is the way to the models page.
        self.q_models = button("", flat=True)
        self.q_models.setObjectName("islandModelLink")
        self.q_models.setParent(self)
        self.q_models.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.q_models.clicked.connect(lambda: self.open_models())
        self.q_models.hide()
        self.quick_buttons.append(self.q_models)
        self.tool_buttons = (
            self.q_hand_pause,
            self.q_hand,
            self.q_mic,
            self.q_control,
            self.q_web,
            self.q_music,
        )
        self.music = MusicState(
            self
        )  # What is playing and its lyrics; the box beside the island shows them
        self.music.line_changed.connect(self.sync)
        self.file_bar = QWidget()
        self.file_bar.setObjectName("islandFileBar")
        QHBoxLayout(self.file_bar).setContentsMargins(0, 0, 0, 0)
        self.file_bar.layout().setSpacing(6)
        self.file_bar.setFixedHeight(QUICK_HEIGHT)
        self.file_bar.hide()
        details.addWidget(self.file_bar)
        self.reply_card = ReplyCard(main)
        reply_layout = QVBoxLayout(self.reply_card)
        reply_layout.setContentsMargins(13, 8, 32, 9)
        reply_layout.setSpacing(5)
        self.reply_copy = button("", qbtn=True)
        self.reply_copy.setFixedSize(24, 24)
        self.reply_copy.setIconSize(QSize(14, 14))
        self.reply_copy.setParent(self.reply_card)
        self.reply_copy.clicked.connect(self.copy_reply)
        self.reply_card.corner = self.reply_copy
        self.reply = ReplyBrowser()
        self.reply.setObjectName("islandReplyBody")
        self.reply.setOpenLinks(False)
        self.reply.setOpenExternalLinks(False)
        enable_source_links(self.reply)
        self.reply.document().setDocumentMargin(1)
        self.reply.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.reply.setTabChangesFocus(True)
        self.reply.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        reply_layout.addWidget(self.reply)
        self.ask_bar = QWidget()  # The answers to a question, inside the reply card
        QVBoxLayout(self.ask_bar).setContentsMargins(0, 2, 0, 0)
        self.ask_bar.layout().setSpacing(4)
        self.ask_bar.hide()
        reply_layout.addWidget(self.ask_bar)
        self.reply_card.hide()
        details.addWidget(self.reply_card)
        self.details.hide()
        # Drops reach the island itself, not the text fields inside it.
        for inner in (self.entry, self.reply, self.reply.viewport()):
            inner.setAcceptDrops(False)
        for tracked in (
            self.mic,
            self.entry,
            self.pause,
            self.action,
            self.open_main,
            self.reply_copy,
            self.files_button,
            self.tool_strip,
            self.bud_button,
            *self.quick_buttons,
            self.reply.viewport(),
        ):
            tracked.setMouseTracking(True)
            tracked.installEventFilter(self)
        QShortcut(QKeySequence("Esc"), self, activated=lambda: self.expand(False))
        self.watch = QTimer(self, interval=1200)
        self.watch.timeout.connect(self.check_fullscreen)
        self.tab_only()
        order = (
            self.summary,
            self.q_models,
            *self.tool_buttons,
            self.mic,
            self.entry,
            self.files_button,
            self.pause,
            self.action,
            self.open_main,
        )
        for before, after in zip(order, order[1:]):
            QWidget.setTabOrder(before, after)
        self.configure()
        self.sync()
        self.eye.raise_()
        self.place(0.0)

    def tab_only(self, root=None):
        """Buttons in the island take the keyboard focus from Tab only, never from a click, so
        clicking one does not leave a blue focus frame inside the island."""
        for item in (root or self).findChildren(QPushButton):
            item.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def configure(self):
        self.align = int(self.main.store.preference("align", "1"))
        self.scale = int(self.main.store.preference("island_scale", "100")) / 100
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
        self.place(self.phase)

    def check_fullscreen(self):
        if not self.main.island_toggle.isChecked():
            return
        own = (int(self.main.winId()), int(self.winId()))
        full = full_screen_app(own[0], own)
        self.setVisible(not full)

    def sync(self):
        t = self.main.t
        if self.applied_colors != self.main.colors:
            self.applied_colors = self.main.colors
            self.setStyleSheet(stylesheet(self.main.colors))
        self.motion_enabled = self.main.motion_enabled
        if not self.motion_enabled and self.motion.isActive():
            self.settle_motion()
        status = t("island_thinking" if self.state == "waiting" else self.state)
        voice = getattr(self.main, "voice", None)
        busy = (
            self.state
            in ("waiting", "streaming", "web_search", "web_read", "web_compare", "web_classify")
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
        if music and self.state in ("idle", "complete") and not self.live:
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
        if self.main.worker and self.live:
            done, total = self.step
            # The count comes first so a long step name is the part that gets shortened.
            status = (f"{done}/{total} · " if total else "") + self.live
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
        shows_more = (self.main.worker and self.live) or self.attention or self.notice
        self.set_wide(LIVE_EXTRA if shows_more else 0)
        self.activity_dots.set_cover(track.cover if music else b"")
        self.activity_dots.sync(
            busy or music,
            mode="music" if music else ("thinking" if self.state == "waiting" else "working"),
        )
        self.status_text = status
        self.summary.setAccessibleName("Fairy Island · " + status)
        self.summary.setToolTip(
            self.notice or (music and track.line()) or self.main.profile.model or t("unconfigured")
        )  # A long notice is read in full here; while music plays, the song's name
        self.model_title = (
            "Windows-MCP"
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
        mic_style = (self.main.colors, mic_on, self.devicePixelRatioF())
        if mic_style != self.mic_style:
            self.mic_style = mic_style
            self.talk_icon = microphone_icon(
                self.main.colors.accent if mic_on else self.main.colors.text,
                self.devicePixelRatioF(),
            )
            self.activity_in_mic = None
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
        colors, dpr = self.main.colors, self.devicePixelRatioF()
        for chip, text, checked in (
            (self.q_mic, "island_q_mic", mic_on),
            (self.q_control, "island_q_control", self.pref("desktop_control") == "1"),
            (self.q_web, "island_q_web", self.pref("web_mode", "auto") != "offline"),
            (self.q_music, "island_q_music", self.pref("music_card", "1") == "1"),
            (
                self.q_hand,
                "island_q_hand_resume"
                if hand_can_resume
                else "island_q_hand_stop"
                if hands.enabled
                else "island_q_hand",
                hands.enabled,
            ),
            (
                self.q_hand_pause,
                "island_q_hand_resume" if hands.controller.paused else "island_q_hand_pause",
                hands.enabled and hands.controller.paused,
            ),
        ):
            chip.setToolTip(t(text))
            chip.setAccessibleName(t(text))
            chip.setChecked(checked)
            glyph, color = chip.glyph, colors.accent if checked else colors.text
            if chip is self.q_hand_pause and hands.controller.paused:
                glyph = "play"
            chip.setIcon(icon(glyph, color, 16, dpr))
            chip.setEnabled(
                idle or chip in (self.q_hand, self.q_hand_pause, self.q_music)
            )  # Stopping is never blocked; the music box can be switched any time
        self.tool_strip.setAccessibleName(t("island_tools"))
        self.q_models.setEnabled(idle)
        if not self.copy_flash.isActive():
            self.reply_copy.setToolTip(t("island_copy"))
            self.reply_copy.setAccessibleName(t("island_copy"))
            self.reply_copy.setIcon(icon("copy", colors.muted, 14, dpr))
        self.entry.setPlaceholderText(
            voice.greeting() if voice and voice.state == "listening" else t("prompt")
        )
        self.entry.setAccessibleName(t("prompt"))
        busy = self.main.worker is not None
        self.entry.setEnabled(not busy)
        desktop = busy and self.main.worker.desktop is not None
        self.pause.setVisible(desktop)
        self.pause.setText(
            t("desktop_resume" if desktop and self.main.worker.desktop_paused else "desktop_pause")
        )
        bud_style = (self.main.colors, self.devicePixelRatioF())
        if bud_style != self.bud_style:
            self.bud_style = bud_style
            self.bud_button.setIcon(stop_icon(self.main.colors.danger, self.devicePixelRatioF()))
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
        self.action.setText(t(action))
        self.bud_button.setToolTip(t(action))
        self.bud_button.setAccessibleName(t(action))
        self.set_bud(busy and not self.expanded)
        self.open_main.setToolTip(t("chat"))
        self.open_main.setAccessibleName(t("chat"))
        self.reply.setAccessibleName(t("island_latest_reply"))
        self.place_header(round(self.pill.left()), round(self.pill.width()), self.phase)
        self.update()

    def paint_drop(self, p, shape):
        """A glowing dashed zone with a bobbing file arrow and "Drop files here"."""
        colors = self.main.colors
        strength = max(0.0, min(1.0, self.drop.value))
        time = self.drop_clock.elapsed() / 1000
        p.save()
        p.setClipPath(shape)
        if self.phase > 0.2:
            cover = QColor(colors.sidebar)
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
        p.drawRoundedRect(zone, CORNER_RADIUS - 6, CORNER_RADIUS - 6)
        p.restore()
        # A page with an arrow that bobs down, so the target reads as "put it here".
        bob = 2.2 * sin(time * 6) * strength
        centre = QPointF(
            self.pill.center().x() - (46 if self.phase < 0.2 else 62), self.pill.center().y()
        )
        if self.phase > 0.2:
            centre.setY(self.pill.top() + 46)
        ink = QColor(colors.text)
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
        font.setPixelSize(13)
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
            (0.0, self.main.colors.accent, 2.6),
            (0.18, self.main.colors.violet, 1.8),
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
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            self.drop.snap(float(target))
            self.place(self.phase)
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
        for index, item in enumerate(self.main.attachments):
            chip = button(f"{chip_text(item, 18)}  ×", quick=True)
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
        self.files_button.setIcon(
            icon("attach", self.main.colors.accent, 18, self.devicePixelRatioF())
        )
        self.files_button.setText(str(count) if count > 1 else "")
        names = ", ".join(item.name for item in self.main.attachments)
        self.files_button.setToolTip(self.main.t("island_files", n=count, names=names))
        self.files_button.setAccessibleName(self.main.t("island_files", n=count, names=names))
        self.file_bar.setVisible(has_files and self.files_shown)
        self.files_open.target = 1.0 if has_files and self.files_shown else 0.0
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            self.files_open.snap(self.files_open.target)
            self.place(self.phase)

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
            self.reply_peek = True
            self.expand(True)
            self.reply_peek = True

    def show_question(self, question):
        """Pop open with the question and up to three answer buttons; it stays until answered."""
        self.question = question
        layout = self.ask_bar.layout()
        for old in self.ask_bar.findChildren(QPushButton):
            old.hide()
            old.setParent(None)
            old.deleteLater()
        while layout.count():
            layout.takeAt(0)
        shown = question.options[:4]
        chip_metrics = self.fontMetrics()
        short = all(len(option) <= 12 for option in shown) and len(shown) <= 3
        row = QHBoxLayout()
        row.setSpacing(6)
        buttons = []
        for option in shown:
            room = max(
                120, self.width() - 70
            )  # A long answer is shortened with "…", the full text is the tooltip
            chip = button(
                chip_metrics.elidedText(option, Qt.TextElideMode.ElideRight, room).replace(
                    "&", "&&"
                ),
                quick=True,
                ask=True,
                answer=not short,
            )
            chip.setToolTip(option)
            chip.setAccessibleName(option)
            chip.setFixedHeight(ANSWER_HEIGHT)
            chip.clicked.connect(lambda _=False, answer=option: self.main.answer_question(answer))
            buttons.append(chip)
        if len(question.options) != len(shown) or not question.options:
            other = button(self.main.t("ask_other"), quick=True, ask=True, answer=not short)
            other.setFixedHeight(ANSWER_HEIGHT)
            other.clicked.connect(lambda: (self.expand(True), self.entry.setFocus()))
            buttons.append(other)
        if short:
            for chip in buttons:
                row.addWidget(chip)
            row.addStretch()
            layout.addLayout(row)
        else:
            for chip in buttons:
                layout.addWidget(chip)
        self.ask_bar.setFixedHeight(
            (
                ANSWER_HEIGHT * (1 if short else len(buttons))
                + 4 * (0 if short else len(buttons) - 1)
            )
            + 2
        )
        self.tab_only(self.ask_bar)
        self.ask_bar.setVisible(True)
        self.attention = "ask"
        self.sync()
        if self.isVisible():
            self.reply_timer.stop()
            self.reply_peek = True
            self.expand(True)
            self.reply_peek = True
            self.attention = "ask"
            self.sync()
        self.fit_reply()

    def clear_question(self):
        if self.question is None:
            return
        self.question = None
        self.ask_bar.setVisible(False)
        if self.attention == "ask":
            self.attention = ""
        if not self.reply_card.isHidden():
            self.fit_reply()

    def copy_reply(self):
        QApplication.clipboard().setText(plain(self.reply.toPlainText()))
        colors, dpr = self.main.colors, self.devicePixelRatioF()
        self.reply_copy.setToolTip(self.main.t("island_copied"))
        self.reply_copy.setAccessibleName(self.main.t("island_copied"))
        self.reply_copy.setIcon(icon("check", colors.accent, 14, dpr))
        self.copy_flash.start()

    def open_models(self):
        self.open_chat()
        self.main.navigate("models")

    def fit_summary(self):
        """Shorten the status line to the room the pill has now (it changes when the pill opens or closes)."""
        centered = self.summary.property("centered")
        reserve = 100 if centered else 4
        growth = int((self.wide.target - self.wide.value) * (1 - self.phase)) if centered else 0
        self.summary.setText(
            self.summary.fontMetrics()
            .elidedText(
                getattr(self, "status_text", ""),
                Qt.TextElideMode.ElideRight,
                max(0, self.summary.width() + growth - reserve),
            )
            .replace("&", "&&")
        )

    # -- drowsy after a long quiet while --------------------------------------------------------------

    def idle_seconds(self):
        """Seconds since the user last touched the keyboard or mouse."""

        class LastInput(ctypes.Structure):
            _fields_ = [("size", wintypes.UINT), ("time", wintypes.DWORD)]

        info = LastInput(ctypes.sizeof(LastInput), 0)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        return max(0.0, (ctypes.windll.kernel32.GetTickCount() - info.time) / 1000)

    def check_drowsy(self):
        quiet = (
            self.main.worker is None
            and not self.expanded
            and self.state in ("idle", "complete", "cancelled")
            and getattr(getattr(self.main, "voice", None), "state", "off")
            in ("off", "armed", "paused")
            and not self.camera_live()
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
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            self.drowsy.snap(target)
            self.place(self.phase)

    # -- the eye follows what happens ---------------------------------------------------------------

    def eye_follows_state(self):
        """A squint while Fairy thinks; wide eyes otherwise. (The pointer, drops and notices glance separately.)"""
        if self.drowsy.target > 0:
            return
        thinking = self.state == "waiting" and self.main.worker is not None
        self.eye.set_lid(0.22 if thinking else 0.0)

    def aura_for(self, voice):
        """The colour the rim should take now, or None for the normal accent rim."""
        tones = AURA_LIGHT if QColor(self.main.colors.shell).lightness() > 128 else AURA
        if self.state == "error":
            return QColor(self.main.colors.danger)
        if voice is not None and voice.state in ("listening", "transcribing"):
            return QColor(tones["listening"])
        if self.hand_control().enabled:
            hands = self.hand_control()
            return QColor(tones["hand_paused" if hands.controller.paused else "hand"])
        if self.camera_live():
            return QColor(tones["camera"])
        if self.state == "complete":
            return QColor(tones["complete"])
        return None

    def hand_control(self):
        """The hand-control service, or an inert stand-in while the window is still being built."""
        camera = getattr(self.main, "camera", None)
        return camera.hands if camera is not None else NO_HANDS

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
        target = 1.0 if color is not None else 0.0
        if self.tint.target == target and (color is None or color == self.aura_color):
            return
        self.tint.target = target
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            self.tint.snap(target)
            self.update()

    def set_wide(self, extra):
        if self.wide.target == float(extra):
            return
        self.wide.target = float(extra)
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            self.wide.snap(float(extra))
            self.place(self.phase)

    def begin_reply(self):
        self.clear_question()
        self.attention = ""
        self.reply.source_urls.clear()
        self.stop_reply_finish()
        self.expand(False)
        self.reply.clear()
        self.reply_card.hide()
        self.resize_reply_extent(0)

    def fit_reply(self):
        text_height = self.reply.document().size().height()
        self.reply.setFixedHeight(max(26, min(REPLY_MAX_HEIGHT, round(text_height) + 4)))
        # A scroll bar only when the text really is longer than the card can show.
        self.reply.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
            if text_height + 4 > REPLY_MAX_HEIGHT
            else Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        card_height = self.reply_card.layout().sizeHint().height()
        self.reply_card.setFixedHeight(card_height)
        self.resize_reply_extent(card_height + self.details.layout().spacing())

    def resize_reply_extent(self, height):
        target = float(height)
        if self.reply_motion.endValue() == target:
            return
        current = self.reply_motion.currentValue()
        self.reply_motion.stop()
        self.reply_motion.setStartValue(current)
        self.reply_motion.setEndValue(target)
        if (self.expanded or self.phase > 0) and self.isVisible() and self.main.motion_enabled:
            self.reply_motion.start()
        else:
            self.reply_motion.setCurrentTime(self.reply_motion.duration())
            self.place(self.phase)

    def append_reply(self, text):
        if not text:
            return
        scroll = self.reply.verticalScrollBar()
        follow = scroll.maximum() - scroll.value() < 8
        cursor = QTextCursor(self.reply.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(word_breaks(text))
        if self.reply_card.isHidden() and self.reply.toPlainText().strip():
            self.reply_card.show()
            self.fit_reply()
            # With the big chat in view the answer is read there; the pill stays small.
            if self.isVisible() and (self.typed_here or not self.main.chat_on_screen()):
                self.reply_peek = True
                self.expand(True)
        elif not self.reply_card.isHidden():
            self.fit_reply()
        if follow:
            scroll.setValue(scroll.maximum())

    def finish_reply(self, state, *, tail, sources=(), question=None):
        self.append_reply(tail)
        if state == "complete":
            self.reply.finish_markdown(self.main.colors)
            append_sources(self.reply, sources, self.main.t)
            self.fit_reply()
            self.reply.verticalScrollBar().setValue(0)
            if self.reply_card.isVisible() and self.expanded and self.main.motion_enabled:
                self.paint_reply_finish(1.0)
                self.reply_finish.start()
        self.reply.setPlaceholderText(self.main.t(state))
        if question is not None:
            # Show the question itself, not the ASK: lines it was written in, with buttons below.
            self.reply.setPlainText(word_breaks(self.main.question_text(question)))
            self.fit_reply()
            self.show_question(question)
        elif self.reply_peek:
            self.reply_timer.start()

    def paint_reply_finish(self, strength):
        self.reply_card.highlight = self.reply.veil = strength
        self.reply_card.update()
        self.reply.viewport().update()

    def stop_reply_finish(self):
        self.reply_finish.stop()
        self.paint_reply_finish(0.0)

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
        self.state = state
        self.sync()
        if self.isVisible() and self.main.motion_enabled:
            self.eye.start_motion()
        if state in {"complete", "error", "cancelled"}:
            self.reset.start()

    def open_chat(self):
        if self.main.isMinimized():
            self.main.showNormal()
        self.main.show()
        self.main.raise_()
        self.main.activateWindow()
        self.main.input.setFocus()
        self.expand(False)

    def submit(self):
        if self.main.worker is not None or self.main.voice_window_worker is not None:
            self.main.stop_response()
        elif not self.main.profile.model and not self.main.model_free_prompt(self.entry.text()):
            self.open_chat()
            self.main.open_settings()
        elif self.entry.text().strip():
            if self.main.send(quick_prompt=self.entry.text().strip()):
                if self.main.voice_window_worker is None:
                    self.entry.clear()
            elif self.main.status.text():
                self.open_chat()

    def toggle(self):
        self.expand(not self.expanded)

    def toggle_music_box(self) -> None:
        """The ♪ chip: show or hide the music box beside the island (it still only appears while something plays)."""
        on = self.pref("music_card", "1") == "1"
        self.main.store.set_preference("music_card", "0" if on else "1")
        self.music.prefs_at = -10.0
        self.music.refresh()
        self.main.music_card.check()
        self.sync()

    def show_model_line(self):
        text = self.model_title
        if self.main.worker is not None and self.task_clock.isValid():
            seconds = self.task_clock.elapsed() // 1000
            text = f"{text} · {self.main.t('island_elapsed', seconds=seconds)}"
            if self.main.worker.desktop and control.STOP_KEYS:
                text += " · " + self.main.t("island_stop_key", keys=control.STOP_KEYS)
        self.model_text = text
        name = f"{self.main.t('island_q_models')} · {self.model_text}"
        self.q_models.setToolTip(name)
        self.q_models.setAccessibleName(name)
        self.fit_model()

    def fit_model(self):
        self.q_models.setText(
            self.q_models.fontMetrics()
            .elidedText(
                self.model_text,
                Qt.TextElideMode.ElideMiddle,
                max(0, self.q_models.width() - 4),
            )
            .replace("&", "&&")
        )

    def set_bud(self, shown):
        self.bud.target = 1.0 if shown else 0.0
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        elif not self.bud.settled:
            self.bud.snap(self.bud.target)
            self.place(self.phase)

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
        self.offset_x.snap(0)
        self.offset_y.snap(0)
        self.squish.snap(0)
        self.glow.snap(0)
        self.bud.snap(self.bud.target)
        self.tint.snap(self.tint.target)
        self.stretch.snap(0)
        self.drowsy.snap(self.drowsy.target)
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

    def expand(self, expanded):
        self.hover_timer.stop()
        self.collapse_timer.stop()
        if expanded != self.expanded and self.isVisible():
            effects.play("open" if expanded else "close")
        self.expanded = expanded
        if expanded:
            self.idle_since = monotonic()
            if self.isVisible() and self.hit(QCursor.pos()):
                self.collapse_timer.start()  # Opened under the pointer: a missed leave event must not leave it open
            self.dismissed_cursor = None
        else:
            self.attention = ""
            cursor = QCursor.pos()
            self.dismissed_cursor = cursor if self.isVisible() and self.hit(cursor) else None
            self.reply_timer.stop()
            self.reply_peek = False
            self.entry.clearFocus()
        self.details.setEnabled(expanded)
        self.bud.target = float(self.main.worker is not None and not expanded)
        self.opening.target = float(expanded)
        self.opening.damping = (31 if self.main.quality == "Premium" else 33) if expanded else 43
        if self.main.motion_enabled and self.isVisible():
            self.drive_motion()
        else:
            self.settle_motion()

    def place(self, phase):
        self.phase = phase
        screen = self.main.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        pull = abs(self.offset_y.value)
        stretch = abs(self.offset_x.value) * 0.17 - pull * 0.16
        base_height = (
            HEADER_HEIGHT
            + phase
            * (
                ENTRY_HEIGHT
                + 30
                + self.reply_motion.currentValue()
                + self.files_open.value * QUICK_ROW
            )
            + self.drop.value * DROP_HEIGHT * (1 - phase)
            + pull * 0.20
        )
        press = self.squish.value
        pull_x = abs(self.stretch_dir[0]) * self.stretch.value
        pull_y = abs(self.stretch_dir[1]) * self.stretch.value
        # Along the drag it lengthens, across it it thins (the volume stays about the same);
        # a little; sleepiness makes it a little smaller.
        width = round(
            (
                COLLAPSED_WIDTH
                + (self.wide.value + self.drop.value * DROP_WIDTH) * (1 - phase)
                + phase * (EXPANDED_WIDTH - COLLAPSED_WIDTH)
            )
            * self.scale
            + stretch
            - SQUISH_WIDTH * press
            + 40 * pull_x
            - 14 * pull_y
            - 12 * self.drowsy.value * (1 - phase)
        )
        height = round(base_height - SQUISH_HEIGHT * press - 7 * pull_x + 14 * pull_y)
        # The stop bubble buds from the capsule end that faces the open screen side.
        side = -1 if self.align == 2 else 1
        r1 = min(CORNER_RADIUS, height / 2)
        center_y = min(height, HEADER_HEIGHT) / 2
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
        x = max(area.left(), min(area.right() - total + 1, x - left + round(self.offset_x.value)))
        self.flush = (
            self.gap == 0 and self.offset_y.value < 1
        )  # Dragged down, it is a floating capsule again
        y = max(
            area.top(),
            area.top() + self.gap + round(self.offset_y.value) + round((base_height - height) / 2),
        )
        if self.flush:
            y = (
                area.top()
            )  # Pressing or stretching changes the height only; the island stays on the edge
        resized = self.width() != total or self.height() != height
        if resized or self.x() != x or self.y() != y:
            self.setGeometry(x, y, total, height)
        self.place_header(left, width, phase)
        self.eye.move(left + 12, 4 + round(5 * phase))
        if self.badge is not None:
            self.badge.move(self.eye.x() + 24, self.eye.y() - 2)
        size = round(2 * r2)
        self.bud_button.setGeometry(
            round(self.bud_center.x() - r2), round(center_y - r2), size, size
        )
        self.bud_button.setVisible(grown > 0.55 and self.main.worker is not None)
        # Keep inputs at their final size while the native bounds reveal them.
        final_width = round(EXPANDED_WIDTH * self.scale)
        self.details.setGeometry(
            left + (width - final_width) // 2 + 16,
            57 + round(5 * (1 - phase)),
            final_width - 32,
            ENTRY_HEIGHT
            + round(self.files_open.value * QUICK_ROW)
            + (
                0
                if self.reply_card.isHidden()
                else self.reply_card.height() + self.details.layout().spacing()
            ),
        )
        self.reveal.setOpacity(max(0.0, min(1.0, (phase - 0.12) / 0.8)))
        self.reveal.setEnabled(self.reveal.opacity() < 1.0)
        self.details.setVisible(phase > 0 or self.expanded)
        key = (total, height, left, round(self.bud_center.x(), 1), round(r2, 1), self.flush)
        if key == self.mask_key and not self.mask().isEmpty():
            return
        self.mask_key = key
        region = QRegion()
        for polygon in self.outline().toFillPolygons():
            region = region.united(QRegion(polygon.toPolygon()))
        self.setMask(region)
        if not resized:
            self.update()

    def place_header(self, left, width, phase):
        header_open = phase >= 0.78
        hands_on = self.hand_control().enabled
        music_on = bool(getattr(self.main, "music_on", False))
        mic_left = left + width - HEADER_RIGHT - ActivityDots.WIDTH
        text_left = left + HEADER_LEFT

        def strip_for(count):
            wide = count * QUICK_ICON + (count - 1) * TOOL_GAP + 2 * TOOL_PADDING
            return wide, mic_left - 7 - wide

        count = len(self.tool_buttons) - int(not hands_on) - int(not music_on)
        strip_width, strip_left = strip_for(count)
        if music_on and strip_left - text_left < 50:
            # Narrow island: the ♪ chip gives way so the model name and the other tools keep their room.
            music_on = False
            strip_width, strip_left = strip_for(count - 1)
        self.q_music.setVisible(music_on)
        tools_open = header_open and self.expanded and strip_left - text_left >= 50

        self.q_hand_pause.setVisible(hands_on)
        self.tool_strip.setGeometry(strip_left, 11, strip_width, QUICK_ICON + 6)
        self.tool_strip.setVisible(tools_open)
        self.mic.setGeometry(mic_left, 10, ActivityDots.WIDTH, 36)
        self.mic.setVisible(tools_open)

        centered = not header_open
        if self.summary.property("centered") != centered:
            self.summary.setProperty("centered", centered)
            self.summary.style().unpolish(self.summary)
            self.summary.style().polish(self.summary)
        if header_open:
            edge = strip_left - 6 if tools_open else mic_left - 6
            text_width = max(0, edge - text_left)
            self.summary.setGeometry(text_left, 7, text_width, 22)
            self.q_models.setGeometry(text_left, 30, text_width, 19)
            self.fit_model()
        else:
            self.summary.setGeometry(left + 7, 3, width - 14, 32)
        self.q_models.setVisible(header_open and self.expanded)
        self.fit_summary()

        stretching = self.drop.value > 0.35 and not header_open
        self.summary.setVisible(not stretching)
        if stretching:
            self.activity_dots.hide()
        use_mic_slot = tools_open and not self.activity_dots.isHidden()
        if self.activity_in_mic != use_mic_slot:
            self.activity_in_mic = use_mic_slot
            self.mic.setIcon(QIcon() if use_mic_slot else self.talk_icon)
        self.activity_dots.move(
            mic_left if header_open else left + width - 52, 13 if header_open else 8
        )

    def outline(self, inset=0.0):
        """The glass silhouette: capsule, stop bubble and the gooey neck between them."""
        shape = QPainterPath()
        shape.addRoundedRect(
            self.pill.adjusted(inset, inset, -inset, -inset),
            CORNER_RADIUS - inset,
            CORNER_RADIUS - inset,
        )
        if self.flush:  # Square top corners: the capsule is attached to the screen edge
            top = QRectF(
                self.pill.left() + inset,
                self.pill.top() + inset,
                self.pill.width() - 2 * inset,
                CORNER_RADIUS,
            )
            flat = QPainterPath()
            flat.addRect(top.intersected(self.pill.adjusted(inset, inset, -inset, -inset)))
            shape = shape.united(flat)
        if self.bud_radius:
            radius = self.bud_radius - inset
            bubble = QPainterPath()
            bubble.addEllipse(self.bud_center, radius, radius)
            shape = shape.united(bubble)
            anchor, r1 = self.bud_anchor
            neck = metaball(anchor, r1 - inset, self.bud_center, radius)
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
            self.collapse_timer.start()
        return dragged

    def eventFilter(self, obj, event):
        if obj is self.summary:
            return self.handle_pointer(event)
        if obj is self.tool_strip and event.type() in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
        ):
            return True  # Padding inside the toolbar is inert, like the disabled tools.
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
                if child in (
                    None,
                    self.summary,
                    self.tool_strip,
                    self.activity_dots,
                    self.eye,
                    self.bud_button,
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
            self.toggle()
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
            if self.phase > 0:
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
            self.collapse_timer.stop()
        elif self.state != "waiting" and cursor != self.dismissed_cursor:
            self.expand(True)

    def collapse_if_outside(self):
        if not self.expanded or self.reply_peek or self.press_at is not None:
            return
        if self.attention or not self.ask_bar.isHidden():
            return  # Waiting for an answer: it stays until the user deals with it
        voice = getattr(self.main, "voice", None)
        if (
            voice
            and voice.island_draft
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
                focus is not self.entry
                or self.entry.text().strip()
                or monotonic() - self.idle_since < FOCUS_GRACE
            )
        ):
            self.collapse_timer.start()
            return
        margin = HOVER_MARGIN
        outline = QPainterPath()
        outline.addRoundedRect(
            QRectF(self.rect()).adjusted(-margin, -margin, margin, margin),
            CORNER_RADIUS + margin,
            CORNER_RADIUS + margin,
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
            0.35 if self.phase >= 0.78 else 1.0
        )  # An open island is for reading: the shimmer steps back
        if self.main.worker is not None:
            return calm
        return 0.4 * calm * max(0.0, min(1.0, self.glow.value))

    def advance_holo(self) -> None:
        goal, before = self.holo_goal(), self.holo_level
        self.holo_level += (goal - before) * 0.12  # About a third of a second to rise or fade
        if abs(goal - self.holo_level) < 0.01:
            self.holo_level = goal
        if self.holo_level > 0 or before > 0:
            self.update()

    def paint_holo(self, p, shape, rect) -> None:
        header = QRectF(rect.left(), rect.top(), rect.width(), min(rect.height(), HEADER_HEIGHT))
        island_pixels.paint(
            p,
            shape,
            header,
            QColor(self.main.colors.accent),
            monotonic(),
            self.holo_level,
            self.main.island_holo,
        )

    def hideEvent(self, event):
        self.holo_tick.stop()
        self.holo_level = 0.0
        self.sleep_timer.stop()
        self.magnet.stop()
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
        if self.reply_motion.state() == self.reply_motion.State.Running:
            self.reply_motion.stop()
            self.reply_motion.setCurrentTime(self.reply_motion.duration())
        self.expand(False)
        super().hideEvent(event)

    def showEvent(self, event):
        self.magnet.start()
        self.holo_tick.start()
        self.sleep_timer.start()
        super().showEvent(event)
        self.sync()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        colors = self.main.colors
        base = QColor(colors.sidebar)
        base.setAlpha(self.main.glass_alpha if self.main.quality != "Eco" else 255)
        rect = self.pill.adjusted(0.75, 0.75, -0.75, -0.75)
        shape = self.outline(0.75)
        fill = QLinearGradient(rect.topLeft(), rect.bottomRight())
        edge = QLinearGradient(rect.topLeft(), rect.bottomRight())
        for stop, tone in ((0, colors.hover), (0.48, colors.sidebar), (1, colors.hero_end)):
            shade = QColor(tone)
            # Glass: a little of the desktop shows through (never in Eco, which stays solid).
            see = {"clear": 0.80, "frosted": 0.97}.get(colors.finish, 1.0)
            see = 1.0 if self.main.quality == "Eco" else see
            shade.setAlpha(round(base.alpha() * see))
            fill.setColorAt(stop, shade)
        glow = max(0.0, min(1.0, self.glow.value))
        line = QColor(colors.line).toRgb()
        lit = QColor(colors.accent).toRgb()
        tint = max(0.0, min(1.0, self.tint.value)) if self.aura_color is not None else 0.0
        edge.setColorAt(0, mix(QColor(colors.accent), self.aura_color, tint))
        edge.setColorAt(
            0.38,
            QColor(
                round(line.red() + (lit.red() - line.red()) * 0.45 * glow),
                round(line.green() + (lit.green() - line.green()) * 0.45 * glow),
                round(line.blue() + (lit.blue() - line.blue()) * 0.45 * glow),
            ),
        )
        edge.setColorAt(1, mix(QColor(colors.violet), self.aura_color, tint * 0.8))
        p.fillPath(shape, fill)
        if self.main.quality != "Eco":
            paint_drop_glass(p, shape, rect, colors, glow)
            sheen = QLinearGradient(0, 0, 18, HEADER_HEIGHT)
            sheen.setColorAt(0, QColor(196, 241, 255, round(23 + 22 * glow)))
            sheen.setColorAt(1, QColor(196, 241, 255, 0))
            p.fillPath(shape, sheen)
            if glow > 0.01:
                # A soft inner rim lights up under the pointer; the mask clips the outside.
                rim = QColor(colors.accent)
                rim.setAlphaF(0.22 * glow)
                p.save()
                p.setClipPath(shape)
                p.setPen(QPen(rim, 4))
                p.drawPath(shape)
                p.restore()
        if tint > 0.01 and self.main.quality != "Eco":
            # The state's colour also lights a soft inner rim, so it reads at a glance.
            rim = QColor(self.aura_color)
            rim.setAlphaF(0.30 * tint)
            p.save()
            p.setClipPath(shape)
            p.setPen(QPen(rim, 3.5))
            p.drawPath(shape)
            p.restore()
        if self.holo_level > 0.01:
            self.paint_holo(p, shape, rect)
        p.setPen(QPen(edge, 1.0 + 0.4 * tint))
        p.drawPath(shape)
        if self.shine.state() == QVariantAnimation.State.Running:
            self.paint_shine(p, shape)
        if self.drop.value > 0.02:
            self.paint_drop(p, shape)
        if self.ripple.state() == QVariantAnimation.State.Running:
            self.paint_ripple(p, shape)
        done, total = self.step
        if total and self.main.worker is not None and self.phase < 0.78:
            y = self.pill.top() + min(self.pill.height(), HEADER_HEIGHT) - 4
            start, end = self.pill.left() + 24, self.pill.right() - 24
            track = QColor(colors.line)
            track.setAlpha(120)
            p.setPen(QPen(track, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(start, y), QPointF(end, y))
            fill_color = QColor(colors.accent)
            fill_color.setAlpha(215)
            p.setPen(QPen(fill_color, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(
                QPointF(start, y), QPointF(start + (end - start) * min(1.0, done / total), y)
            )
        if self.phase < 0.78 and self.activity_dots.isHidden():
            # A small presence dot: muted when idle, the state's colour (with a soft halo) otherwise.
            centre = QPointF(self.pill.right() - 24, 22)
            p.setPen(Qt.PenStyle.NoPen)
            if tint > 0.01:
                halo = QColor(self.aura_color)
                halo.setAlphaF(0.22 * tint)
                p.setBrush(halo)
                p.drawEllipse(centre, 7.5, 7.5)
            dot = mix(QColor(colors.muted), self.aura_color, tint)
            dot.setAlpha(round((170 + 85 * tint) * (1 - 0.55 * self.drowsy.value)))
            p.setBrush(dot)
            p.drawEllipse(centre, 3.4, 3.4)
            p.setBrush(Qt.BrushStyle.NoBrush)
