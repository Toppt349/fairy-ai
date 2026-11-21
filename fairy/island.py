"""Top-level desktop companion. All animations run for a bounded duration."""

import ctypes
from ctypes import wintypes
from math import cos, sin, tanh, tau

from PySide6.QtCore import (
    QEasingCurve,
    QElapsedTimer,
    QEvent,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QIcon,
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
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .appearance import stylesheet
from .desktop_control import command as desktop_command
from .eye_motion import AnimatedEye
from .spring import Spring
from .widgets import append_sources, button, enable_source_links, label

COLLAPSED_WIDTH = 208
EXPANDED_WIDTH = 384
ENTRY_HEIGHT = 38
HEADER_HEIGHT = 44
CORNER_RADIUS = 21
HOVER_MARGIN = 8
HOVER_DELAY = 55
REPLY_MAX_HEIGHT = 132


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


class ReplyCard(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.highlight = 0.0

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

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.veil:
            tint = QColor(self.window().main.colors.surface)
            tint.setAlpha(round(55 * self.veil))
            QPainter(self.viewport()).fillRect(event.rect(), tint)

    def finish_markdown(self):
        document = self.document()
        features = QTextDocument.MarkdownFeature
        document.setMarkdown(
            self.toPlainText(), features.MarkdownDialectGitHub | features.MarkdownNoHTML
        )
        spacing = QTextBlockFormat()
        spacing.setLineHeight(120, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        spacing.setNonBreakableLines(False)
        block = document.begin()
        while block.isValid():
            QTextCursor(block).mergeBlockFormat(spacing)
            block = block.next()


class ActivityDots(QWidget):
    def __init__(self, island):
        super().__init__(island)
        self.island = island
        self.setFixedSize(36, 24)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.step = 0
        self.thinking = False
        self.clock = QElapsedTimer()
        self.timer = QTimer(self, interval=85)
        self.timer.timeout.connect(self.advance)
        self.hide()

    def advance(self):
        self.step = (self.step + 1) % 12
        self.update()

    def sync(self, active, *, thinking):
        if self.thinking != thinking:
            self.thinking = thinking
            self.step = 0
            self.timer.setInterval(34 if thinking else 85)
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

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        if self.thinking:
            self.paint_thought(painter)
            return
        for index in range(3):
            distance = (self.step - index * 4) % 12
            ink = QColor(self.island.main.colors.accent)
            ink.setAlpha(90 + 24 * max(0, 6 - min(distance, 12 - distance)))
            painter.setBrush(ink)
            painter.drawEllipse(QRectF(8 + index * 7, 10, 4, 4))

    def paint_thought(self, painter):
        colors = self.island.main.colors
        phase = self.clock.elapsed() / 1850 * tau if self.timer.isActive() else 0.25 * tau
        orbit = QRectF(4, 6, 28, 12)
        rim = QColor(colors.accent)
        rim.setAlpha(82)
        fill = QColor(colors.violet)
        fill.setAlpha(24)
        painter.setPen(QPen(rim, 1))
        painter.setBrush(fill)
        painter.drawEllipse(orbit)
        painter.setPen(Qt.PenStyle.NoPen)

        for index, tone in enumerate((colors.accent, colors.violet)):
            angle = phase + index * tau / 2
            depth = (1 + sin(angle)) / 2
            ink = QColor(tone)
            ink.setAlpha(round(130 + 100 * depth))
            radius = 1.4 + 0.85 * depth
            x = orbit.center().x() + 14 * cos(angle)
            y = orbit.center().y() + 6 * sin(angle)
            painter.setBrush(ink)
            painter.drawRoundedRect(QRectF(x - radius, y - radius, 2 * radius, 2 * radius), 1, 1)

        spark = QColor(colors.accent)
        spark.setAlpha(round(188 + 45 * cos(phase)))
        painter.setBrush(spark)
        y = 12 + 1.4 * sin(phase)
        path = QPainterPath()
        path.moveTo(18, y - 4)
        path.lineTo(19.25, y - 1.25)
        path.lineTo(22, y)
        path.lineTo(19.25, y + 1.25)
        path.lineTo(18, y + 4)
        path.lineTo(16.75, y + 1.25)
        path.lineTo(14, y)
        path.lineTo(16.75, y - 1.25)
        path.closeSubpath()
        painter.drawPath(path)


class FairyIsland(QWidget):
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
        self.expanded = False
        self.phase = 0.0
        self.dismissed_cursor = None
        self.hover_timer = QTimer(self, singleShot=True)
        self.hover_timer.timeout.connect(self.open_on_hover)
        self.collapse_timer = QTimer(self, singleShot=True, interval=380)
        self.collapse_timer.timeout.connect(self.collapse_if_outside)
        self.opening = Spring(490, 33)
        self.offset_x = Spring(420, 31, tolerance=0.09)
        self.offset_y = Spring(380, 29, tolerance=0.09)
        self.springs = (self.opening, self.offset_x, self.offset_y)
        self.motion = QTimer(self, interval=16, timerType=Qt.TimerType.PreciseTimer)
        self.clock = QElapsedTimer()
        self.motion.timeout.connect(self.advance_motion)
        self.press_at = None
        self.dragging = False
        self.setMouseTracking(True)
        self.eye = AnimatedEye(self, main, interactive=True)
        self.eye.setGeometry(12, 4, 36, 36)
        self.reset = QTimer(self, singleShot=True, interval=4000)
        self.reset.timeout.connect(lambda: self.set_state("idle"))
        self.reply_peek = False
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
        self.summary.setFixedHeight(32)
        self.summary.clicked.connect(self.toggle)
        self.summary.setParent(self)
        self.summary.setMouseTracking(True)
        self.summary.installEventFilter(self)
        self.model_name = label("", muted=True)
        self.model_name.setObjectName("islandModel")
        self.model_name.setTextFormat(Qt.TextFormat.PlainText)
        self.model_name.setParent(self)
        self.model_name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.mic = button("")
        self.mic.setObjectName("islandMic")
        self.mic.setParent(self)
        self.mic.pressed.connect(lambda: self.main.voice.press(island=True))
        self.mic.released.connect(lambda: self.main.voice.release())
        self.mic_style = None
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
        self.action = button("", primary=True)
        self.action.setFixedHeight(ENTRY_HEIGHT)
        self.action.clicked.connect(self.submit)
        row.addWidget(self.action)
        self.open_main = button("↗")
        self.open_main.setFixedSize(ENTRY_HEIGHT, ENTRY_HEIGHT)
        self.open_main.clicked.connect(self.open_chat)
        row.addWidget(self.open_main)
        details.addLayout(row)
        self.reply_card = ReplyCard(main)
        reply_layout = QVBoxLayout(self.reply_card)
        reply_layout.setContentsMargins(14, 10, 11, 11)
        reply_layout.setSpacing(4)
        self.reply_title = label("")
        self.reply_title.setObjectName("islandReplyTitle")
        reply_layout.addWidget(self.reply_title)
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
        self.reply_card.hide()
        details.addWidget(self.reply_card)
        self.details.hide()
        for control in (self.mic, self.entry, self.action, self.open_main, self.reply.viewport()):
            control.setMouseTracking(True)
            control.installEventFilter(self)
        QShortcut(QKeySequence("Esc"), self, activated=lambda: self.expand(False))
        self.watch = QTimer(self, interval=1200)
        self.watch.timeout.connect(self.check_fullscreen)
        self.configure()
        self.sync()
        self.eye.raise_()
        self.place(0.0)

    def configure(self):
        self.align = int(self.main.store.preference("align", "1"))
        self.scale = int(self.main.store.preference("island_scale", "100")) / 100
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
        if not self.main.isVisible() or not self.main.island_toggle.isChecked():
            return
        api = ctypes.windll.user32
        hwnd = api.GetForegroundWindow()
        name = ctypes.create_unicode_buffer(128)
        api.GetClassNameW(hwnd, name, 128)
        bounds = wintypes.RECT()
        if not api.GetWindowRect(hwnd, ctypes.byref(bounds)):
            return

        # Use native pixels for both rectangles, including on mixed-DPI screens.
        class MonitorInfo(ctypes.Structure):
            _fields_ = [
                ("size", wintypes.DWORD),
                ("monitor", wintypes.RECT),
                ("work", wintypes.RECT),
                ("flags", wintypes.DWORD),
            ]

        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        monitor = api.MonitorFromWindow(int(self.main.winId()), 2)
        if not api.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return
        r = info.monitor
        full = (
            hwnd not in (int(self.main.winId()), int(self.winId()))
            and name.value not in ("Progman", "WorkerW", "Shell_TrayWnd")
            and bounds.left <= r.left
            and bounds.right >= r.right
            and bounds.top <= r.top
            and bounds.bottom >= r.bottom
        )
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
        if (
            voice
            and voice.state in ("speaking", "listening", "transcribing")
            and not self.main.worker
        ):
            status = t("mic_" + voice.state)
        self.activity_dots.sync(
            self.state
            in ("waiting", "streaming", "web_search", "web_read", "web_compare", "web_classify")
            or self.state.startswith("desktop_")
            or (voice is not None and voice.state in ("listening", "transcribing")),
            thinking=self.state == "waiting",
        )
        self.summary.setText(status)
        self.summary.setAccessibleName("Fairy Island · " + status)
        self.summary.setToolTip(self.main.profile.model or t("unconfigured"))
        model = (
            "Windows-MCP"
            if self.main.worker and self.main.worker.desktop
            else self.main.profile.model or t("unconfigured")
        )
        self.model_name.setToolTip(model)
        self.model_name.setAccessibleName(model)
        self.fit_model()
        mic_on = bool(voice and not voice.read_only and voice.state not in ("off", "paused"))
        mic_style = (self.main.colors, mic_on, self.devicePixelRatioF())
        if mic_style != self.mic_style:
            self.mic_style = mic_style
            self.mic.setIcon(
                microphone_icon(
                    self.main.colors.accent if mic_on else self.main.colors.text,
                    self.devicePixelRatioF(),
                )
            )
        mic_state = t(
            "voice_output_only"
            if voice and voice.read_only
            else "mic_" + (voice.state if voice else "off")
        )
        self.mic.setToolTip(t("voice_hold") + " · " + mic_state)
        self.mic.setAccessibleName(t("voice_talk") + " · " + mic_state)
        self.mic.setEnabled(self.main.worker is None)
        self.entry.setPlaceholderText(
            voice.greeting() if voice and voice.state == "listening" else t("prompt")
        )
        self.entry.setAccessibleName(t("prompt"))
        busy = self.main.worker is not None
        self.entry.setEnabled(not busy)
        action = "island_send" if self.main.profile.model else "connect"
        if busy:
            action = (
                "desktop_stop"
                if self.main.worker.desktop
                else "web_stop"
                if self.main.research_state
                else "stop"
            )
        self.action.setText(t(action))
        self.open_main.setToolTip(t("chat"))
        self.open_main.setAccessibleName(t("chat"))
        self.reply_title.setText(t("island_latest_reply"))
        self.reply.setAccessibleName(t("island_latest_reply"))
        self.update()

    def begin_reply(self):
        self.reply.source_urls.clear()
        self.stop_reply_finish()
        self.expand(False)
        self.reply.clear()
        self.reply_card.hide()
        self.resize_reply_extent(0)

    def fit_reply(self):
        text_height = self.reply.document().size().height()
        self.reply.setFixedHeight(max(26, min(REPLY_MAX_HEIGHT, round(text_height) + 3)))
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
        cursor.insertText(text)
        if self.reply_card.isHidden() and self.reply.toPlainText().strip():
            self.reply_card.show()
            self.fit_reply()
            if self.isVisible():
                self.reply_peek = True
                self.expand(True)
        elif not self.reply_card.isHidden():
            self.fit_reply()
        if follow:
            scroll.setValue(scroll.maximum())

    def finish_reply(self, state, *, tail, sources=()):
        self.append_reply(tail)
        if state == "complete":
            self.reply.finish_markdown()
            append_sources(self.reply, sources, self.main.t)
            self.fit_reply()
            self.reply.verticalScrollBar().setValue(0)
            if self.reply_card.isVisible() and self.expanded and self.main.motion_enabled:
                self.paint_reply_finish(1.0)
                self.reply_finish.start()
        self.reply.setPlaceholderText(self.main.t(state))
        if self.reply_peek:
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

    def set_state(self, state):
        self.reset.stop()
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
        if self.main.worker is not None:
            self.main.stop_response()
        elif not self.main.profile.model and not desktop_command(self.entry.text()):
            self.open_chat()
            self.main.open_settings()
        elif self.entry.text().strip():
            if self.main.send(quick_prompt=self.entry.text().strip()):
                self.entry.clear()
            elif self.main.status.text():
                self.open_chat()

    def toggle(self):
        self.expand(not self.expanded)

    def fit_model(self):
        self.model_name.setText(
            self.model_name.fontMetrics().elidedText(
                self.model_name.toolTip(), Qt.TextElideMode.ElideMiddle, self.model_name.width()
            )
        )

    def settle_motion(self):
        self.motion.stop()
        self.opening.snap(float(self.expanded))
        self.offset_x.snap(0)
        self.offset_y.snap(0)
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
            if self.hit(cursor):
                self.expand(True)
        dt = min(self.clock.restart() / 1000, 0.08)
        for spring in self.springs:
            spring.advance(dt)
        self.place(self.opening.value)
        if all(s.settled for s in self.springs):
            self.motion.stop()

    def expand(self, expanded):
        self.hover_timer.stop()
        self.collapse_timer.stop()
        self.expanded = expanded
        if expanded:
            self.dismissed_cursor = None
        else:
            cursor = QCursor.pos()
            self.dismissed_cursor = cursor if self.isVisible() and self.hit(cursor) else None
            self.reply_timer.stop()
            self.reply_peek = False
            self.entry.clearFocus()
        self.details.setEnabled(expanded)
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
        width = round(
            (COLLAPSED_WIDTH + phase * (EXPANDED_WIDTH - COLLAPSED_WIDTH)) * self.scale + stretch
        )
        height = round(
            HEADER_HEIGHT
            + phase * (ENTRY_HEIGHT + 30 + self.reply_motion.currentValue())
            + pull * 0.20
        )
        x = (area.left() + 8, area.center().x() - width // 2, area.right() - width - 7)[self.align]
        resized = self.width() != width or self.height() != height
        x = max(area.left(), min(area.right() - width + 1, x + round(self.offset_x.value)))
        y = max(area.top(), area.top() + 8 + round(self.offset_y.value))
        if resized or self.x() != x or self.y() != y:
            self.setGeometry(x, y, width, height)
        header_open = phase >= 0.78
        self.summary.setGeometry(7, 3, width - (58 if header_open else 14), 32)
        self.model_name.setGeometry(54, 31, width - 130, 20)
        self.fit_model()
        self.model_name.setVisible(header_open)
        self.mic.setGeometry(width - 50, 10, 34, 34)
        self.mic.setVisible(header_open and self.expanded)
        self.activity_dots.move(width - (88 if header_open else 44), 11)
        self.eye.move(12, 4 + round(5 * phase))
        # Keep inputs at their final size while the native bounds reveal them.
        final_width = round(EXPANDED_WIDTH * self.scale)
        self.details.setGeometry(
            (width - final_width) // 2 + 16,
            57 + round(5 * (1 - phase)),
            final_width - 32,
            ENTRY_HEIGHT
            + (
                0
                if self.reply_card.isHidden()
                else self.reply_card.height() + self.details.layout().spacing()
            ),
        )
        self.reveal.setOpacity(max(0.0, min(1.0, (phase - 0.12) / 0.8)))
        self.reveal.setEnabled(self.reveal.opacity() < 1.0)
        self.details.setVisible(phase > 0 or self.expanded)
        if not resized and not self.mask().isEmpty():
            return
        outline = QPainterPath()
        outline.addRoundedRect(QRectF(self.rect()), CORNER_RADIUS, CORNER_RADIUS)
        self.setMask(QRegion(outline.toFillPolygon().toPolygon()))

    def pointer_move(self, pos):
        self.eye.look_at(pos)
        if self.press_at is None:
            return
        delta = pos - self.press_at
        if not self.dragging and delta.manhattanLength() < QApplication.startDragDistance():
            return
        self.dragging = True
        self.hover_timer.stop()
        self.collapse_timer.stop()
        if delta.y() >= 36 and not self.expanded:
            self.expand(True)
        if self.main.motion_enabled:
            self.offset_x.target = 60 * tanh(delta.x() / 92)
            self.offset_y.target = 46 * tanh(delta.y() / 76)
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
            return False
        dragged = self.dragging
        self.press_at = None
        self.dragging = False
        self.offset_x.target = self.offset_y.target = 0
        self.drive_motion()
        if dragged:
            self.summary.setDown(False)
            self.collapse_timer.start()
        return dragged

    def eventFilter(self, obj, event):
        if obj is self.summary:
            return self.handle_pointer(event)
        if event.type() == QEvent.Type.MouseMove:
            self.eye.look_at(event.globalPosition().toPoint())
        return super().eventFilter(obj, event)

    def nativeEvent(self, event_type, message):
        # Permit gestures on the header while another Windows app keeps typing focus.
        if event_type == b"windows_generic_MSG":
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0021:  # WM_MOUSEACTIVATE
                child = self.childAt(self.mapFromGlobal(QCursor.pos()))
                if child in (None, self.summary, self.model_name, self.activity_dots, self.eye):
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

    def enterEvent(self, event):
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
        if self.expanded:
            self.collapse_timer.stop()
        elif self.state != "waiting" and cursor != self.dismissed_cursor:
            self.expand(True)

    def collapse_if_outside(self):
        if not self.expanded or self.reply_peek or self.press_at is not None:
            return
        voice = getattr(self.main, "voice", None)
        if (
            voice
            and voice.island_draft
            and voice.state in ("starting", "listening", "transcribing")
        ):
            self.collapse_timer.start()
            return
        if self.isActiveWindow() and (self.entry.hasFocus() or self.reply.hasFocus()):
            return
        cursor = QCursor.pos()
        if self.hit(cursor):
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

    def hideEvent(self, event):
        self.press_at = None
        self.dragging = False
        self.summary.setDown(False)
        self.activity_dots.timer.stop()
        self.stop_reply_finish()
        self.motion.stop()
        if self.reply_motion.state() == self.reply_motion.State.Running:
            self.reply_motion.stop()
            self.reply_motion.setCurrentTime(self.reply_motion.duration())
        self.expand(False)
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self.sync()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        colors = self.main.colors
        base = QColor(colors.sidebar)
        base.setAlpha(self.main.glass_alpha if self.main.quality != "Eco" else 255)
        rect = QRectF(self.rect()).adjusted(0.75, 0.75, -0.75, -0.75)
        shape = QPainterPath()
        shape.addRoundedRect(rect, CORNER_RADIUS, CORNER_RADIUS)
        fill = QLinearGradient(rect.topLeft(), rect.bottomRight())
        edge = QLinearGradient(rect.topLeft(), rect.bottomRight())
        for stop, tone in ((0, colors.hover), (0.48, colors.sidebar), (1, colors.hero_end)):
            shade = QColor(tone)
            shade.setAlpha(base.alpha())
            fill.setColorAt(stop, shade)
        edge.setColorAt(0, QColor(colors.accent))
        edge.setColorAt(0.38, QColor(colors.line))
        edge.setColorAt(1, QColor(colors.violet))
        p.fillPath(shape, fill)
        if self.main.quality != "Eco":
            sheen = QLinearGradient(0, 0, 18, HEADER_HEIGHT)
            sheen.setColorAt(0, QColor(196, 241, 255, 23))
            sheen.setColorAt(1, QColor(196, 241, 255, 0))
            p.fillPath(shape, sheen)
        p.setPen(QPen(edge, 1))
        p.drawPath(shape)
        if self.phase < 0.78 and self.activity_dots.isHidden():
            ink = QColor(colors.muted)
            ink.setAlpha(165)
            p.setPen(QPen(ink, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(self.width() - 29, 22, self.width() - 19, 22)
