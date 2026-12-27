"""Fairy's icon beside the clock: her eye with a small sign of what she does, and the black panel a press opens.

The panel looks like the Dynamic Island (`island_view`) and shows the same moment; its buttons call what the Island's
buttons call, so there is one way to pause, stop, allow or switch something.
"""

from functools import lru_cache
from time import monotonic

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPointF,
    QRect,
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
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .eye_motion import AnimatedEye
from .icons import icon
from .island import PARTNER, FairyIsland
from .island_view import (
    EDGE,
    FILL_UP,
    INK,
    OK,
    WARN,
    Switch,
    island_style,
    press,
    rim_brush,
    soft_rect,
)
from .mascot import eye_image
from .thai_text import word_breaks
from .window_tools import live_session_active, toggle_live_session

WIDTH = 300
PAD = 16
EYE = 42
MARGIN = 12  # Between the panel and the edges of the screen
REOPEN = 0.4  # Seconds: the press on the icon that closed the panel must not open it again
SIZES = (16, 20, 24, 28, 32, 40, 48, 64)  # What Windows asks for from 100% to 400%
BUSY = ("waiting", "streaming", "web_search", "web_read", "web_compare", "web_classify", "sums", "pondering")
TONES = {
    "ready": INK.text, "think": INK.violet, "listen": OK, "control": WARN, "pause": WARN, "ask": WARN,
    "bad": INK.danger,
}  # fmt: skip


def moment(main) -> str:
    """The one word for what Fairy does now; what needs the user comes first."""
    island, worker, voice = main.island, main.worker, getattr(main, "voice", None)
    if (
        not island.confirm_bar.isHidden()
        or island.question is not None
        or island.attention
        or main.approval_dialog is not None
    ):
        return "ask"
    if worker is not None and worker.desktop:
        return "pause" if worker.desktop_paused else "control"
    if island.state.startswith("desktop_"):
        return "control"
    if worker is not None or main.deck_worker is not None or island.state in BUSY:
        return "think"
    if island.state == "error":
        return "bad"
    if live_session_active(main) or (
        voice is not None and not voice.read_only and voice.state not in ("off", "paused")
    ):
        return "listen"
    return "ready"


def paint_sign(p: QPainter, kind: str) -> None:
    """The sign on a 16×16 grid. Each has its own shape, so it does not depend on seeing the colour."""
    ink = QColor("#10131C")
    p.setPen(QPen(ink, 1.5))  # A dark edge: on a light taskbar the signs were pale
    p.setBrush(QColor(TONES[kind]))
    if kind == "control":
        arrow = QPainterPath(QPointF(2, 1.4))
        for x, y in ((14.6, 7.2), (9.4, 9.3), (7.3, 14.6)):
            arrow.lineTo(x, y)
        arrow.closeSubpath()
        p.drawPath(arrow)
    elif kind == "pause":
        p.drawRoundedRect(QRectF(1.6, 1.6, 5.4, 12.8), 1.6, 1.6)
        p.drawRoundedRect(QRectF(9, 1.6, 5.4, 12.8), 1.6, 1.6)
    else:
        p.drawEllipse(QPointF(8, 8), 7, 7)
        p.setPen(QPen(ink, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if kind == "think":
            for x in (4.6, 8, 11.4):
                p.drawPoint(QPointF(x, 8))
        elif kind == "ask":
            p.drawLine(QPointF(8, 4.2), QPointF(8, 8.4))
            p.drawPoint(QPointF(8, 11.8))
        elif kind == "bad":
            p.drawLine(QPointF(5.6, 5.6), QPointF(10.4, 10.4))
            p.drawLine(QPointF(10.4, 5.6), QPointF(5.6, 10.4))


@lru_cache(maxsize=16)
def tray_icon(kind: str) -> QIcon:
    """Fairy's own eye, a little smaller when a sign stands at its lower right."""
    made = QIcon()
    eye = eye_image()
    for size in SIZES:
        pix = QPixmap(size, size)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        room = size if kind == "ready" else round(size * 0.88)
        smooth = Qt.TransformationMode.SmoothTransformation
        p.drawPixmap(0, 0, eye.scaled(room, room, Qt.AspectRatioMode.KeepAspectRatio, smooth))
        if kind != "ready":
            side = size * 0.6
            p.translate(size - side, size - side)
            p.scale(side / 16, side / 16)
            paint_sign(p, kind)
        p.end()
        made.addPixmap(pix)
    return made


class TrayPanel(QWidget):
    """What a press on the icon opens. It closes when the user presses anywhere else."""

    def __init__(self, main):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.main, self.island = main, main.island
        self.colors = INK
        self.setWindowTitle("Fairy")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(  # The last row: quiet words, with a light only under the pointer
            island_style()
            + f"""QPushButton#trayFoot {{ background: transparent; color: {INK.muted}; }}
            QPushButton#trayFoot:hover {{ background: {FILL_UP}; color: {INK.text}; }}"""
        )
        self.setFixedWidth(WIDTH)
        self.kind = "ready"
        self.closed_at = -10.0
        self.near = QRect()  # The icon, in screen coordinates
        self.rise = QVariantAnimation(self, duration=240)
        self.rise.setStartValue(0.0)
        self.rise.setEndValue(1.0)
        self.rise.setEasingCurve(QEasingCurve.Type.OutBack)
        self.rise.valueChanged.connect(self.risen)
        QShortcut(QKeySequence("Esc"), self, activated=self.hide)

        card = QVBoxLayout(self)
        card.setContentsMargins(PAD, PAD, PAD, 10)
        card.setSpacing(12)
        head = QHBoxLayout()
        head.setSpacing(12)
        self.eye = AnimatedEye(self, main, interactive=True)
        self.eye.setFixedSize(EYE, EYE)
        head.addWidget(self.eye)
        words = QVBoxLayout()
        words.setSpacing(0)
        self.title, self.line, self.text = QLabel(), QLabel(), QLabel()
        for item, name in ((self.title, "Title"), (self.line, "Kind"), (self.text, "Words")):
            item.setObjectName("island" + name)
            item.setTextFormat(Qt.TextFormat.PlainText)
        self.text.setWordWrap(True)
        words.addWidget(self.title)
        words.addWidget(self.line)
        head.addLayout(words, 1)
        self.gear = press("", round=True)
        self.gear.setFixedSize(34, 34)
        self.gear.setIcon(icon("settings", INK.text, 20, 2))
        self.gear.setIconSize(QSize(20, 20))
        head.addWidget(self.gear)
        card.addLayout(head)
        card.addWidget(self.text)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        card.addWidget(self.progress)

        self.switches = QWidget()
        strip = QHBoxLayout(self.switches)
        strip.setContentsMargins(0, 2, 0, 0)
        strip.setSpacing(0)
        self.live, self.screen_control, self.web, self.show_island = (
            Switch(glyph, INK.accent) for glyph in ("voice", "desktop", "web", "island")
        )
        for chip, action in (
            (self.live, lambda: toggle_live_session(main)),
            (self.screen_control, main.toggle_desktop_control),
            (self.web, main.toggle_web),
            (self.show_island, self.toggle_island),
        ):
            chip.clicked.connect(lambda _=False, run=action: (run(), self.sync()))
            strip.addWidget(chip)
        card.addWidget(self.switches)

        big = FairyIsland.big_button
        self.deny = big("close", lambda: self.leave(lambda: self.island._resolve_confirmation(False)))
        self.allow = big("check", lambda: self.leave(lambda: self.island._resolve_confirmation(True)), tone="accent")
        self.pause = big("", self.press_pause)
        self.halt = big("", lambda: (main.stop_response(), self.sync()), tone="stop")
        self.chat = big("chat", lambda: self.leave(self.island.open_chat))
        self.fresh = big("plus", lambda: self.leave(self.new_chat))
        self.stop = big("stop", lambda: (main.stop_response(), self.sync()))
        for row in ((self.deny, self.allow), (self.pause, self.halt), (self.chat, self.fresh, self.stop)):
            card.addLayout(FairyIsland.row(*row))
        self.room, self.quit = press("", small=True), press("", small=True)
        self.room.setObjectName("trayFoot")
        self.quit.setObjectName("trayFoot")
        self.room.setIcon(icon("home", INK.muted, 16, 2))
        self.room.clicked.connect(lambda: self.leave(main.open_workroom))
        self.quit.clicked.connect(lambda: self.leave(main.quit_fairy))
        self.gear.clicked.connect(lambda: self.leave(self.open_settings))
        foot = QHBoxLayout()
        foot.addWidget(self.room)
        foot.addStretch()
        foot.addWidget(self.quit)
        card.addLayout(foot)
        FairyIsland.tab_only(self)

    # -- what the buttons do ---------------------------------------------------------------------------

    def leave(self, action) -> None:
        """Close first: what follows opens a window or gives the screen back to the user's program."""
        self.hide()
        action()

    def new_chat(self) -> None:
        self.island.open_chat()
        self.main.new_chat()

    def open_settings(self) -> None:
        self.island.open_chat()
        self.main.open_settings()

    def press_pause(self) -> None:
        going_on = self.kind == "pause"
        if going_on:
            self.hide()  # Fairy goes on in the program behind
        self.main.pause_desktop()
        self.sync()

    def toggle_island(self) -> None:
        shown = not self.island.isVisible()
        self.main.island_toggle.setChecked(shown)
        self.main.toggle_island(shown)  # The switch may have been there already
        if shown:
            self.island.show()  # `toggle_island` leaves it hidden while the chat is away

    # -- what it shows ---------------------------------------------------------------------------------

    def words(self) -> tuple[str, str, str]:
        """(title, small line, longer text) for this moment."""
        t, island, profile = self.main.t, self.island, self.main.profile
        done, total = island.step
        step = t("island_step", n=done, total=total) if total else ""
        model = profile.model or t("unconfigured")
        if profile.model:
            model += " · " + t("local" if profile.local else "tray_online")
        if self.kind == "ask":
            if not island.confirm_bar.isHidden():
                return t("island_needs_permission"), "", island.confirm_label.accessibleName()
            if island.question is not None:
                return t("island_attention_ask"), "", island.question.text
            if island.attention:
                return t("island_attention_" + island.attention), "", island.live
            return t("island_needs_permission"), "", ""
        if self.kind in ("control", "pause"):
            title = t("island_controlling" if self.kind == "control" else "island_paused")
            return title, step, island.live
        if self.kind == "think":
            state = island.state if island.state in BUSY else "waiting"
            return t("island_thinking" if state == "waiting" else state), model, ""
        if self.kind == "bad":
            return t("error"), model, island.why
        if self.kind == "listen":
            live = live_session_active(self.main)
            return t("tray_live" if live else "tray_mic"), model, ""
        return t("tray_ready"), model, ""

    def sync(self) -> None:
        main, t = self.main, self.main.t
        self.kind = kind = moment(main)
        title, line, text = self.words()
        FairyIsland.set_ink(self.title, TONES[kind])
        room = WIDTH - 2 * PAD - EYE - 12 - 12 - 34
        for item, said in ((self.title, title), (self.line, line)):
            item.ensurePolished()
            item.setText(item.fontMetrics().elidedText(said, Qt.TextElideMode.ElideMiddle, room))
            item.setToolTip(said if item.text() != said else "")
            item.setVisible(bool(said))
        confirming = not self.island.confirm_bar.isHidden()
        most = 600 if confirming else 160  # What is to be allowed is read whole
        long = text if len(text) <= most else text[:most].rstrip() + "…"
        FairyIsland.set_ink(self.text, INK.text if kind == "ask" else INK.muted)
        self.text.setText(word_breaks(long))
        self.text.setToolTip(text if long != text else "")
        done, total = self.island.step
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(min(done, max(1, total)))

        worker = main.worker
        desktop = worker is not None and bool(worker.desktop)
        idle = worker is None and main.deck_worker is None
        for chip, name, on, free in (
            (self.live, "tray_live_switch", live_session_active(main), True),
            (self.screen_control, "island_q_control", main.store.preference("desktop_control") == "1", idle),
            (self.web, "island_q_web", main.store.preference("web_mode", "auto") != "offline", idle),
            (self.show_island, "tray_island", self.island.isVisible(), True),
        ):
            chip.setText(t(name))
            chip.setAccessibleName(t(name))
            chip.setChecked(on)
            chip.setEnabled(free)
            chip.setIcon(icon(chip.glyph, chip.ink(), 18, self.devicePixelRatioF()))
        for item, name in (
            (self.pause, "desktop_resume" if kind == "pause" else "desktop_pause"),
            (self.halt, "desktop_stop"),
            (self.chat, "tray_open"),
            (self.fresh, "tray_new"),
            (self.stop, "tray_stop"),
            (self.room, "workroom"),
            (self.quit, "tray_quit"),
        ):
            item.setText(t(name))
            item.setAccessibleName(t(name))
        for mine, theirs in ((self.deny, self.island.deny_btn), (self.allow, self.island.approve_btn)):
            mine.setText(theirs.text())
            mine.setAccessibleName(theirs.accessibleName())
        self.gear.setToolTip(t("open_settings_short"))
        self.gear.setAccessibleName(t("open_settings_short"))
        self.gear.setEnabled(idle)
        for item, shown in (
            (self.text, bool(text)),
            (self.progress, desktop and total > 0 and not confirming),
            (self.switches, not desktop and kind not in ("ask", "control", "pause")),
            (self.deny, confirming),
            (self.allow, confirming and long == text),  # Never allowed from a request that is cut short here
            (self.pause, desktop and not confirming),
            (self.halt, desktop and not confirming),
            (self.fresh, idle and kind != "ask"),
            (self.stop, not idle and not desktop and not confirming),
        ):
            item.setVisible(shown)
        first = kind in ("ready", "listen", "bad") or (kind == "ask" and not confirming and not desktop)
        if self.chat.property("tone") != ("accent" if first else ""):
            FairyIsland.set_tone(self.chat, "accent" if first else "")
            self.chat.setIcon(icon("chat", INK.ink if first else INK.text, 18, 2))
        self.fit()
        self.update()

    def fit(self) -> None:
        """As high as what it shows; it grows away from the taskbar."""
        layout = self.layout()
        layout.invalidate()
        layout.activate()
        height = layout.heightForWidth(WIDTH) if layout.hasHeightForWidth() else layout.sizeHint().height()
        if height != self.height():
            self.setFixedHeight(height)
            if self.isVisible():
                self.move(self.place())

    # -- where and when --------------------------------------------------------------------------------

    def place(self) -> QPoint:
        """Beside the icon and inside the screen, on whichever side the taskbar is."""
        screen = QApplication.screenAt(self.near.center()) or QApplication.primaryScreen()
        free = screen.availableGeometry().adjusted(MARGIN, MARGIN, -MARGIN, -MARGIN)
        x = self.near.center().x() - self.width() // 2
        low = self.near.center().y() > screen.geometry().center().y()
        y = free.bottom() - self.height() + 1 if low else free.top()
        return QPoint(max(free.left(), min(x, free.right() - self.width() + 1)), max(free.top(), y))

    def open_at(self, near: QRect) -> None:
        self.near = near
        self.sync()
        self.move(self.place())
        if self.main.motion_enabled:
            self.risen(0.0)
            self.rise.start()
        self.show()
        self.raise_()
        self.setFocus()  # Tab begins at the first button, and no button is lit before that
        self.activateWindow()  # So that a press elsewhere is noticed, and Esc and Tab work

    def risen(self, value: float) -> None:
        self.setWindowOpacity(max(0.0, min(1.0, value * 1.6)))
        place = self.place()
        self.move(place.x(), place.y() + round(16 * (1 - value)))

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.hide()
        super().changeEvent(event)

    def hideEvent(self, event) -> None:
        self.rise.stop()
        self.setWindowOpacity(1.0)
        self.closed_at = monotonic()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        shape = soft_rect(rect, 28)
        p.fillPath(shape, QColor(INK.shell))
        p.setPen(QPen(EDGE, 1.2))
        p.drawPath(shape)
        if self.kind != "ready":
            tone = QColor(TONES[self.kind])
            partner = QColor(PARTNER.get(tone.name().upper(), tone))
            p.setPen(QPen(rim_brush(rect, tone, partner, 1.0, 200), 1.6))
            p.drawPath(shape)


class FairyTray(QSystemTrayIcon):
    def __init__(self, main):
        super().__init__(tray_icon("ready"), main)
        self.main = main
        self.kind = "ready"
        self.panel = TrayPanel(main)
        self.activated.connect(self.pressed)
        self.watch = QTimer(self, interval=1000)  # The microphone changes without telling the Island
        self.watch.timeout.connect(self.sync)
        self.watch.start()
        self.sync()

    def sync(self) -> None:
        """Cheap while nothing changes: Windows is told only about a new sign or new words."""
        if self.main.closing:
            return
        kind = moment(self.main)
        if kind != self.kind:
            self.kind = kind
            self.setIcon(tray_icon(kind))
        self.panel.kind = kind
        title, line, _ = self.panel.words()
        tip = "Fairy AI · " + title + (f" · {line}" if kind in ("control", "pause") and line else "")
        if tip != self.toolTip():
            self.setToolTip(tip)
        if self.panel.isVisible():
            self.panel.sync()

    def pressed(self, reason) -> None:
        reasons = QSystemTrayIcon.ActivationReason
        if reason == reasons.DoubleClick:
            self.panel.hide()
            self.main.island.open_chat()
        elif reason in (reasons.Trigger, reasons.Context):
            waiting = QApplication.activeModalWidget()
            if waiting is not None:  # It blocks every other window of Fairy; show it instead
                waiting.raise_()
                waiting.activateWindow()
            elif self.panel.isVisible():
                self.panel.hide()
            elif monotonic() - self.panel.closed_at > REOPEN:
                near = self.geometry()
                self.panel.open_at(near if near.isValid() else QRect(QCursor.pos(), QSize(1, 1)))

    def hide(self) -> None:
        self.watch.stop()
        self.panel.hide()
        super().hide()
