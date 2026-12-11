import re
from math import cos, pi, sin

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QMimeData,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QUrl,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QTabBar,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .eye_motion import AnimatedEye
from .icons import icon, pixmap
from .liquid import Flow, paint_glass, paint_ripple
from .liquid_drag import LiquidMover
from .research import public_url
from .rich_text import show_markdown
from .spring import Spring
from .thai_text import plain, word_breaks


class WheelGuard(QObject):
    """The mouse wheel only scrolls the page: it never changes a choice, a number, a slider or a tab by accident.

    Without this, rolling the wheel over a drop-down in a long page changes its value instead of scrolling.
    The control is not allowed to see the wheel; the page that holds it gets it instead.
    """

    CONTROLS = (QComboBox, QAbstractSpinBox, QSlider, QTabBar)

    @staticmethod
    def page_of(widget):
        """The scrolling page (a scroll area) the widget sits in, if any."""
        parent = widget.parentWidget()
        while parent is not None:
            if isinstance(parent, QAbstractScrollArea):
                return parent
            parent = parent.parentWidget()
        return None

    @classmethod
    def control_of(cls, widget):
        """The control a widget belongs to: itself, or the control whose text box it is (a spin box's number)."""
        if isinstance(widget, cls.CONTROLS):
            return widget
        parent = widget.parentWidget()
        if isinstance(widget, QLineEdit) and isinstance(parent, (QAbstractSpinBox, QComboBox)):
            return parent
        return None

    def eventFilter(self, watched, event):  # noqa: N802 (Qt name)
        if event.type() != QEvent.Type.Wheel or not isinstance(watched, QWidget):
            return False
        control = self.control_of(watched)
        if control is None:
            return False
        page = self.page_of(control)
        if page is not None:
            viewport = page.viewport()
            here = event.globalPosition()
            QApplication.sendEvent(
                viewport,
                QWheelEvent(
                    QPointF(viewport.mapFromGlobal(here.toPoint())),
                    here,
                    event.pixelDelta(),
                    event.angleDelta(),
                    event.buttons(),
                    event.modifiers(),
                    event.phase(),
                    event.inverted(),
                ),
            )
        event.accept()
        return True  # The control itself never sees it


_guard: WheelGuard | None = None


def guard_wheel() -> None:
    """Turn the protection on for the whole app (once)."""
    global _guard
    app = QApplication.instance()
    if app is not None and _guard is None:
        _guard = WheelGuard(app)
        app.installEventFilter(_guard)


def enable_source_links(browser):
    browser.source_urls = set()

    def clicked(url):
        if url.scheme() == "fairy-deck":  # A link under a presentation: open, save or show it
            host = browser.window()
            host = getattr(host, "main", host)
            if hasattr(host, "deck_action"):
                host.deck_action(url.toString())
        elif url in browser.source_urls:
            QDesktopServices.openUrl(url)

    browser.anchorClicked.connect(clicked)


def append_sources(browser, sources, t):
    browser.source_urls.clear()
    if not sources:
        return
    cursor = QTextCursor(browser.document())
    cursor.movePosition(QTextCursor.MoveOperation.End)
    cursor.insertBlock()
    cursor.insertText(t("web_sources"), QTextCharFormat())
    for index, (title, raw, date, kind) in enumerate(sources, 1):
        if public_url(raw) is None:
            continue
        browser.source_urls.add(QUrl(raw))
        link = QTextCharFormat()
        link.setAnchor(True)
        link.setAnchorHref(raw)
        link.setFontUnderline(True)
        window = browser.window()
        colors = window.main.colors if hasattr(window, "main") else window.colors
        link.setForeground(QColor(colors.accent))
        cursor.insertBlock()
        stamp = f" · {t('web_' + kind)} {date}" if date and kind in ("published", "updated") else ""
        cursor.insertText(f"[{index}] {title}{stamp}", link)
        cursor.insertBlock()
        cursor.insertText(raw, link)


def label(text: str, **properties: bool) -> QLabel:
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    for name, value in properties.items():
        item.setProperty(name, value)
    return item


def button(text: str, **properties: bool) -> QPushButton:
    item = ActionButton(text)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    for name, value in properties.items():
        item.setProperty(name, value)
    return item


def reveal_label(widget, enabled):
    if not enabled or not widget.isVisible():
        return
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", effect, duration=150)
    animation.setStartValue(0.35)
    animation.setEndValue(1.0)
    animation.finished.connect(lambda: widget.setGraphicsEffect(None))
    animation.start()


def fade_in(window, enabled=True):
    if not enabled:
        return
    animation = QVariantAnimation(window, duration=125)
    animation.setStartValue(0.82)
    animation.setEndValue(1.0)
    animation.valueChanged.connect(window.setWindowOpacity)
    animation.finished.connect(animation.deleteLater)
    animation.start()


class ActionButton(QPushButton):
    """Animate the hover underline only during pointer transitions."""

    def enterEvent(self, event):
        super().enterEvent(event)
        if (
            self.property("chrome")
            or not self.isEnabled()
            or not getattr(self.window(), "motion_enabled", True)
        ):
            return
        if not hasattr(self, "hover_motion"):
            self.hover_motion = QVariantAnimation(self, duration=130)
            self.hover_motion.setStartValue(0.0)
            self.hover_motion.setEndValue(1.0)
            self.hover_motion.valueChanged.connect(lambda _: self.update())
        self.hover_motion.start()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.underMouse() and hasattr(self, "hover_motion"):
            p = QPainter(self)
            p.setPen(self.palette().text().color())
            length = round((self.width() - 24) * float(self.hover_motion.currentValue() or 0))
            p.drawLine(12, self.height() - 4, 12 + length, self.height() - 4)


class NavButton(QPushButton):
    """Sidebar entry with an icon; collapses to the icon with its name as a tooltip."""

    # Shown to screen readers on the entry for the page or section in view.
    current_hint = ""

    def __init__(self, icon_name, *, checkable=False, selectable=False):
        super().__init__("")
        self.icon_name = icon_name
        self.full_text = ""
        self.narrow = False
        # Page and section entries mark the current one without becoming check boxes.
        self.selectable = selectable
        self.current = False
        self.setProperty("nav", True)
        self.setProperty("current", False)
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        self.setFixedHeight(34)
        self.toggled.connect(lambda _: self.recolor())

    def setChecked(self, on):
        if not self.selectable:
            super().setChecked(on)
            return
        if on != self.current:
            self.current = on
            self.setProperty("current", on)
            self.style().unpolish(self)
            self.style().polish(self)
            self.recolor()
        self.setAccessibleDescription(self.current_hint if on else "")

    def isChecked(self):
        return self.current if self.selectable else super().isChecked()

    def set_label(self, text):
        self.full_text = text
        self.setAccessibleName(text)
        self.apply_width()

    def set_narrow(self, narrow):
        if narrow != self.narrow:
            self.narrow = narrow
            self.setProperty("narrow", narrow)
            self.style().unpolish(self)
            self.style().polish(self)
            self.apply_width()

    def apply_width(self):
        self.setText("" if self.narrow else "  " + self.full_text)
        self.setToolTip(self.full_text if self.narrow else "")

    def recolor(self):
        colors = self.window().colors
        tone = colors.accent if self.isChecked() else colors.muted
        self.setIcon(icon(self.icon_name, tone, 18, self.devicePixelRatioF()))


class StatusCard(QPushButton):
    """Dashboard card painted from real state: icon, title, value, detail and an optional meter."""

    def __init__(self, icon_name):
        super().__init__("")
        self.icon_name = icon_name
        self.title = self.value = self.detail = ""
        self.state = None
        self.meter = None
        self.lift = 0.0
        self.setObjectName("statusCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.motion = QVariantAnimation(self, duration=180)
        self.motion.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.motion.valueChanged.connect(self.set_lift)
        self.squash = Spring(420, 14)
        self.ripple = Spring(26, 11, tolerance=0.01)
        self.touch = QPointF()
        self.flow = Flow(self, (self.squash, self.ripple), self.update)

    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self.touch = event.position()
            self.squash.target = 1.0
            self.ripple.snap(0.0)
            self.ripple.target = 1.0
            self.flow.go()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.squash.target = 0.0
        self.flow.go()

    def set_content(self, title, value, detail="", *, state=None, meter=None):
        self.title, self.value, self.detail = title, value, detail
        self.setAccessibleDescription(detail)
        self.state, self.meter = state, meter
        self.setText(f"{title}\n{value}")
        self.setAccessibleName(f"{title} · {value}" + (f" · {detail}" if detail else ""))
        self.update()

    def set_lift(self, value):
        self.lift = float(value)
        self.update()

    def hover(self, inside):
        target = 1.0 if inside and self.isEnabled() else 0.0
        if not getattr(self.window(), "motion_enabled", True):
            self.motion.stop()
            self.set_lift(target)
            return
        self.motion.stop()
        self.motion.setStartValue(self.lift)
        self.motion.setEndValue(target)
        self.motion.start()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.hover(True)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.hover(False)

    def paintEvent(self, event):
        colors = self.window().colors
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        lift = self.lift * 2 - (1.5 if self.isDown() else 0)
        rect = QRectF(self.rect()).adjusted(3.5, 3.5 - lift, -3.5, -5.5 - lift)
        give = self.squash.value  # Pressed: wider and flatter, then it springs back
        rect.adjust(-2.5 * give, 2.0 * give, 2.5 * give, -1.0 * give)
        p.setOpacity(1.0 if self.isEnabled() else 0.55)
        paint_glass(p, rect, colors, 22, lift=self.lift, focus=self.hasFocus())
        paint_ripple(p, rect, colors, 22, self.touch, self.ripple.value)
        dpr = self.devicePixelRatioF()
        badge = QRectF(rect.left() + 12, rect.top() + 12, 34, 34)
        tint = QColor(colors.accent)
        tint.setAlpha(30)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tint)
        p.drawEllipse(badge)  # A drop of colour holding the icon
        p.drawPixmap(
            QRectF(badge.center().x() - 9, badge.center().y() - 9, 18, 18),
            pixmap(self.icon_name, colors.accent, 18, dpr),
            QRectF(0, 0, 18 * dpr, 18 * dpr),
        )
        if self.state is not None:
            dot = QColor(colors.accent if self.state else colors.muted)
            dot.setAlpha(255 if self.state else 140)
            p.setBrush(dot)
            p.drawEllipse(QPointF(rect.right() - 16, rect.top() + 18), 3.5, 3.5)
        text_left = badge.right() + 12
        width = rect.right() - 16 - text_left
        font = p.font()
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Medium)
        p.setFont(font)
        p.setPen(QColor(colors.muted))
        p.drawText(
            QRectF(text_left, rect.top() + 10, width - 14, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            p.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, round(width - 14)),
        )
        font.setPixelSize(16)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(QColor(colors.text))
        p.drawText(
            QRectF(text_left, rect.top() + 28, width, 24),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            p.fontMetrics().elidedText(self.value, Qt.TextElideMode.ElideMiddle, round(width)),
        )
        detail_top = rect.top() + 50
        if self.meter is not None:
            track = QRectF(text_left, rect.bottom() - 7, width, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(colors.hover))
            p.drawRoundedRect(track, 2, 2)
            level = QRectF(track)
            level.setWidth(max(5.0, track.width() * max(0.0, min(1.0, self.meter))))
            bar = QLinearGradient(level.topLeft(), level.topRight())
            bar.setColorAt(0, QColor(colors.accent))
            bar.setColorAt(1, QColor(colors.violet))
            p.setBrush(bar)
            p.drawRoundedRect(level, 2, 2)
            detail_top -= 3
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Normal)
        p.setFont(font)
        p.setPen(QColor(colors.muted))
        p.drawText(
            QRectF(text_left, detail_top, width, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            p.fontMetrics().elidedText(self.detail, Qt.TextElideMode.ElideRight, round(width)),
        )


def eye_avatar(size, dpr):
    """The user's original eye artwork as a small static chat avatar."""
    from .mascot import eye_image

    source = eye_image()
    holder = QLabel()
    holder.setFixedSize(size, size)
    holder.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    if not source.isNull():
        scaled = source.scaledToWidth(round(size * dpr), Qt.TransformationMode.SmoothTransformation)
        scaled.setDevicePixelRatio(dpr)
        holder.setPixmap(scaled)
    return holder


class Toggle(QCheckBox):
    """A switch that keeps the QCheckBox API; the knob slides when motion is on."""

    TRACK_WIDTH = 40
    TRACK_HEIGHT = 22
    GAP = 12

    def __init__(self, text=""):
        super().__init__(word_breaks(text))
        # Screen readers get the plain text, without the invisible Thai break marks.
        self.setAccessibleName(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.position = 0.0
        self.slide = QVariantAnimation(self, duration=160)
        self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.slide.valueChanged.connect(self.moved)
        self.toggled.connect(self.animate)
        policy = self.sizePolicy()
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def setText(self, text):
        super().setText(word_breaks(text))
        self.setAccessibleName(text)

    def moved(self, value):
        self.position = float(value)
        self.update()

    def animate(self, on):
        target = float(on)
        if getattr(self.window(), "motion_enabled", True) and self.isVisible():
            self.slide.stop()
            self.slide.setStartValue(self.position)
            self.slide.setEndValue(target)
            self.slide.start()
        else:
            self.moved(target)

    def showEvent(self, event):
        super().showEvent(event)
        if self.slide.state() != QVariantAnimation.State.Running:
            self.moved(float(self.isChecked()))

    def text_rect(self, width):
        left = self.TRACK_WIDTH + self.GAP
        return self.fontMetrics().boundingRect(
            0, 0, max(40, width - left), 2000, Qt.TextFlag.TextWordWrap, self.text()
        )

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return max(self.TRACK_HEIGHT + 6, self.text_rect(width).height() + 6)

    def sizeHint(self):
        width = (
            self.TRACK_WIDTH
            + self.GAP
            + min(420, self.fontMetrics().horizontalAdvance(self.text()))
        )
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self):
        return QSize(self.TRACK_WIDTH + self.GAP + 80, self.TRACK_HEIGHT + 6)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        colors = self.window().colors
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1.0 if self.isEnabled() else 0.5)
        top = min(3.0, (self.height() - self.TRACK_HEIGHT) / 2)
        track = QRectF(0.5, top, self.TRACK_WIDTH, self.TRACK_HEIGHT)
        off, on = QColor(colors.line), QColor(colors.accent)
        t = self.position
        fill = QColor(
            round(off.red() + (on.red() - off.red()) * t),
            round(off.green() + (on.green() - off.green()) * t),
            round(off.blue() + (on.blue() - off.blue()) * t),
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(track, self.TRACK_HEIGHT / 2, self.TRACK_HEIGHT / 2)
        knob = self.TRACK_HEIGHT - 6
        x = track.left() + 3 + t * (self.TRACK_WIDTH - knob - 6)
        shell = QColor(colors.shell)
        light = shell.lightness() > 128
        # An "off" knob is white on light themes and soft text-coloured on dark ones.
        p.setBrush(QColor(colors.ink if t > 0.5 else "#FFFFFF" if light else colors.text))
        p.drawEllipse(QRectF(x, track.top() + 3, knob, knob))
        if self.hasFocus():
            p.setPen(QPen(QColor(colors.accent), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(track.adjusted(-2.5, -2.5, 2.5, 2.5), 13, 13)
        p.setPen(QColor(colors.text))
        left = self.TRACK_WIDTH + self.GAP
        p.drawText(
            QRectF(left, 0, self.width() - left, self.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap,
            self.text(),
        )


def icon_badge(name, colors, dpr, size=34):
    badge = QLabel()
    badge.setObjectName("iconBadge")
    badge.setFixedSize(size, size)
    badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    badge.setPixmap(pixmap(name, colors.accent, 18, dpr))
    return badge


def dialog_header(name, title, subtitle, colors, dpr):
    """Icon badge, heading and an optional muted subtitle for every Fairy dialog."""
    header = QWidget()
    row = QHBoxLayout(header)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(12)
    row.addWidget(icon_badge(name, colors, dpr, 40), 0, Qt.AlignmentFlag.AlignTop)
    text = QVBoxLayout()
    text.setSpacing(2)
    heading = label(title, heading=True)
    text.addWidget(heading)
    header.subtitle = label(subtitle, muted=True)
    header.subtitle.setWordWrap(True)
    header.subtitle.setVisible(bool(subtitle))
    text.addWidget(header.subtitle)
    row.addLayout(text, 1)
    return header


def section_card(name, title, colors, dpr):
    """A glass card with an icon title and a form for one group of settings."""
    card = QWidget()
    card.setObjectName("settingsCard")
    card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    body = QVBoxLayout(card)
    body.setContentsMargins(20, 16, 20, 18)
    body.setSpacing(12)
    head = QHBoxLayout()
    head.setSpacing(10)
    head.addWidget(icon_badge(name, colors, dpr, 32))
    head.addWidget(label(title, cardTitle=True), 1)
    body.addLayout(head)
    form = QFormLayout()
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    form.setHorizontalSpacing(18)
    form.setVerticalSpacing(10)
    body.addLayout(form)
    return card, form


def center_labels(form):
    """Give each form label its field's height so the text sits on the field's centre line."""
    for row in range(form.rowCount()):
        name = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
        field = form.itemAt(row, QFormLayout.ItemRole.FieldRole)
        if name and field and name.widget() and field.widget():
            name.widget().setMinimumHeight(field.widget().sizeHint().height())
            name.widget().setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            if not field.widget().accessibleName() and hasattr(name.widget(), "text"):
                # Name the field after its visible label for UI Automation and Narrator.
                field.widget().setAccessibleName(name.widget().text())


class TitleBar(QWidget):
    def liquid(self):
        """The window's water-like mover, when the setting is on and the window is in its normal state."""
        window = self.window()
        main = getattr(window, "main", window)
        store = getattr(main, "store", None)
        if (
            store is None
            or window.isMaximized()
            or window.isFullScreen()
            or not getattr(main, "motion_enabled", False)
        ):
            return None
        try:
            if store.preference("liquid_window", "1") != "1":
                return None
        except Exception:  # noqa: BLE001 (a closing store must never stop a window being moved)
            return None
        if not hasattr(window, "liquid_mover"):
            window.liquid_mover = LiquidMover(window)
        return window.liquid_mover

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        mover = self.liquid()
        if mover is not None:
            mover.begin(event.globalPosition().toPoint())
            return
        handle = self.window().windowHandle()
        if handle is not None:
            handle.startSystemMove()

    def mouseMoveEvent(self, event) -> None:
        mover = getattr(self.window(), "liquid_mover", None)
        if mover is not None and mover.active and event.buttons() & Qt.MouseButton.LeftButton:
            mover.drag(event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event) -> None:
        mover = getattr(self.window(), "liquid_mover", None)
        if mover is not None:
            mover.end()

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.window().toggle_maximized()


class Select(QComboBox):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The list floats as a rounded card: no native frame, and the corners are see-through.
        popup = self.view().window()
        popup.setWindowFlags(
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def showPopup(self):
        super().showPopup()
        window = self.window()
        motion = getattr(window, "motion", None)
        # A dialog without the setting of its own uses the main window's.
        moving = getattr(getattr(window, "main", window), "motion_enabled", False)
        fade_in(self.view().window(), motion.isChecked() if motion else moving)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(self.window().colors.muted), 1.4))
        x, y = self.width() - 17, self.height() / 2 - 1
        painter.drawLine(QPointF(x - 4, y), QPointF(x, y + 4))
        painter.drawLine(QPointF(x, y + 4), QPointF(x + 4, y))


class Hero(QWidget):
    """A static background for the welcome panel."""

    def __init__(self, main):
        super().__init__()
        self.patch_key = None
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.eye = AnimatedEye(self, main)
        self.eye.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    def event(self, event):
        if event.type() == QEvent.Type.HoverMove:
            self.eye.look_at(self.mapToGlobal(event.position().toPoint()))
        elif event.type() == QEvent.Type.HoverLeave:
            self.eye.look_at(None)
        return super().event(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        radius = min(self.height() * 0.345, self.width() * 0.135)
        self.eye.setGeometry(
            round(self.width() * 0.795 - radius),
            round(self.height() * 0.49 - radius),
            round(2 * radius),
            round(2 * radius),
        )
        self.eye.raise_()
        if self.layout() is not None:
            # Keep text clear of the eye so its frames never touch the labels' area.
            margins = self.layout().contentsMargins()
            margins.setRight(max(24, self.width() - self.eye.x() + 12))
            self.layout().setContentsMargins(margins)

    def eye_background(self):
        rect = self.eye.geometry()
        dpr = self.devicePixelRatioF()
        key = (self.size(), rect, self.window().colors, self.window().quality, dpr)
        if self.patch_key != key:
            self.patch_key = key
            self.patch = QPixmap(round(rect.width() * dpr), round(rect.height() * dpr))
            self.patch.setDevicePixelRatio(dpr)
            self.patch.fill(QColor(self.window().colors.hero_start))
            p = QPainter(self.patch)
            p.translate(-rect.x(), -rect.y())
            self.paint_surface(p)
            p.end()
        return self.patch

    def paintEvent(self, event):
        self.paint_surface(QPainter(self))

    def paint_surface(self, painter):
        p = self.window().colors
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bounds = self.rect().adjusted(0, 0, -1, -1)
        clip = QPainterPath()
        clip.addRoundedRect(bounds, 23, 23)
        painter.setClipPath(clip)
        width, height = self.width(), self.height()
        base = QLinearGradient(0, height, width, 0)
        base.setColorAt(0, QColor(p.hero_start))
        base.setColorAt(1, QColor(p.hero_end))
        painter.fillRect(bounds, base)
        glow = QLinearGradient(width * 0.38, height * 0.85, width, 0)
        glow.setColorAt(0, QColor(135, 123, 251, 0))
        glow.setColorAt(0.48, QColor(135, 123, 251, 24))
        glow.setColorAt(1, QColor(73, 214, 249, 61))
        painter.fillRect(bounds, glow)
        stripe = QLinearGradient(width * 0.35, height, width, 0)
        stripe.setColorAt(0, QColor(158, 146, 254, 0))
        stripe.setColorAt(0.6, QColor(158, 146, 254, 53))
        stripe.setColorAt(1, QColor(114, 232, 255, 115))
        painter.setPen(QPen(stripe, 0.9))
        # Segmented light guides curve around the optical assembly.
        density = {"Eco": 4, "Balanced": 10, "Premium": 16}[self.window().quality]
        for row in range(density):
            y = height * (0.14 + 0.72 * row / density)
            x = width * (0.49 + 0.05 * sin(row))
            trace = QPainterPath(QPointF(x, y))
            trace.lineTo(x + width * 0.06, y)
            trace.lineTo(x + width * 0.12, y - height * 0.16)
            trace.lineTo(width, y - height * 0.16)
            painter.drawPath(trace)
        painter.setPen(QPen(QColor(p.accent), 2))
        painter.drawLine(QPointF(28, 1), QPointF(min(128, width * 0.2), 1))
        radius = min(height * 0.345, width * 0.135)
        cx, cy = width * 0.795, height * 0.49
        halo = QRadialGradient(QPointF(cx, cy), radius * 1.7)
        halo.setColorAt(0, QColor(52, 144, 255, 140))
        halo.setColorAt(0.7, QColor(117, 89, 255, 45))
        halo.setColorAt(1, QColor(117, 89, 255, 0))
        painter.fillRect(bounds, halo)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for step in range(64):
            angle = step * pi / 32
            a = radius * 1.11
            b = a + (8 if step % 8 == 0 else 3)
            painter.setPen(QPen(QColor(p.violet if step % 8 else p.accent), 1.25))
            painter.drawLine(
                QPointF(cx + a * cos(angle), cy + a * sin(angle)),
                QPointF(cx + b * cos(angle), cy + b * sin(angle)),
            )
        rim = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        painter.setPen(QPen(QColor(p.accent), 1))
        painter.drawArc(rim, 16 * 22, 16 * 104)
        painter.drawArc(rim, 16 * 202, 16 * 104)
        painter.setClipping(False)
        rim = QLinearGradient(0, 0, width, height)  # The same wet rim as the glass cards
        rim.setColorAt(0, QColor(255, 255, 255, 170))
        rim.setColorAt(0.4, QColor(p.line))
        rim.setColorAt(1, QColor(p.accent))
        painter.setPen(QPen(rim, 1.2))
        painter.drawPath(clip)


class ChatInput(QTextEdit):
    submitted = Signal()
    files_dropped = Signal(list)

    def canInsertFromMimeData(self, source):
        return self.local_files(source) or super().canInsertFromMimeData(source)

    def insertFromMimeData(self, source):
        if files := self.local_files(source):
            self.files_dropped.emit(files)
            return
        super().insertFromMimeData(source)

    @staticmethod
    def local_files(source):
        """The local file paths in a drop or paste, or an empty list."""
        return (
            [url.toLocalFile() for url in source.urls() if url.isLocalFile()]
            if source.hasUrls()
            else []
        )

    def __init__(self):
        super().__init__()
        self.composing = False

    def inputMethodEvent(self, event):
        self.composing = bool(event.preeditString())
        super().inputMethodEvent(event)

    def mark_card(self, focused):
        # The composer card draws the focus ring for the text field inside it.
        card = self.parentWidget()
        if card is not None:
            card.setProperty("focused", focused)
            card.style().unpolish(card)
            card.style().polish(card)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.mark_card(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.mark_card(False)

    def keyPressEvent(self, event):
        if (
            event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter}
            and event.modifiers()
            in {Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier}
            and not self.composing
        ):
            if not event.isAutoRepeat():
                self.submitted.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class CodeColors(QSyntaxHighlighter):
    tokens = re.compile(
        r"""(?P<string>"[^"\n]*"|'[^'\n]*')|(?P<comment>\#[^\n]*|//[^\n]*)|(?P<keyword>\b(?:def|class|return|if|else|elif|for|in|while|import|from|async|await|function|const|let|var|true|false|True|False|None)\b)|(?P<number>\b\d+(?:\.\d+)?\b)"""
    )

    def highlightBlock(self, text):
        if not self.currentBlock().blockFormat().hasProperty(QTextFormat.Property.BlockCodeFence):
            return
        colors = self.colors
        for match in self.tokens.finditer(text):
            ink = {
                "string": colors.accent,
                "keyword": colors.violet,
                "number": colors.accent,
                "comment": colors.muted,
            }[match.lastgroup]
            start = len(text[: match.start()].encode("utf-16-le")) // 2
            length = len(match.group().encode("utf-16-le")) // 2
            self.setFormat(start, length, QColor(ink))


PICTURE = "￼"  # What a picture inside text looks like in its plain text


class RenderedMessage(QTextBrowser):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        enable_source_links(self)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(0)
        self.document().documentLayout().documentSizeChanged.connect(self.fit_content)
        self.setMinimumHeight(22)
        self.drawings: list[str] = []  # Each chart or diagram in the reply, in words
        self.shown = None  # (content, markdown, streaming, width) as last laid out
        self.drawing_now = False  # True while the text is being set: a resize then must wait

    def loadResource(self, type_, name):
        return None

    def createMimeDataFromSelection(self):
        data = QMimeData()
        data.setText(plain(self.textCursor().selection().toPlainText()).replace(PICTURE, "[ภาพ]"))
        return data

    def copy_text(self) -> str:
        parts = iter(self.drawings)
        return re.sub(PICTURE, lambda _: next(parts, "[ภาพ]"), plain(self.toPlainText()))

    def drawing_width(self) -> int:
        return max(280, min(640, self.viewport().width()))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # A chart is drawn to the width it is shown at, so a new width needs it drawn again.
        if (
            not self.drawing_now
            and self.drawings
            and self.shown
            and self.shown[3] != self.drawing_width()
        ):
            content, markdown, streaming, _ = self.shown
            self.display(content, markdown=markdown, streaming=streaming)

    def fit_content(self, size) -> None:
        self.setFixedHeight(max(22, int(size.height()) + 2))

    def event(self, event) -> bool:
        # The feed owns scrolling, including while the pointer is over a message.
        if event.type() == QEvent.Type.Wheel:
            return False
        return super().event(event)

    def display(self, content: str, *, markdown: bool, streaming: bool = False) -> None:
        self.drawing_now = True
        try:
            self.show_content(content, markdown, streaming)
        finally:
            self.drawing_now = False
        self.fit_content(self.document().size())

    def show_content(self, content, markdown, streaming) -> None:
        if markdown:
            colors = self.window().colors
            if ("```" in content or "~~~" in content) and getattr(
                self, "highlighter", None
            ) is None:
                self.highlighter = CodeColors(self.document())
                self.highlighter.colors = colors
            width = self.drawing_width()
            self.drawings = show_markdown(
                self.document(), content, colors, width, streaming, self.devicePixelRatioF()
            )
            self.shown = (content, markdown, streaming, width)
        else:
            self.setPlainText(word_breaks(content))
            self.drawings, self.shown = [], None


class EdgeFade(QWidget):
    """A soft fade at the top or bottom edge of a scroll area, shown only when there is more to scroll to,
    so a cut-off item reads as "more below" instead of as a mistake. It lets the mouse through."""

    HEIGHT = 22

    def __init__(self, area, edge: str, color_of):
        super().__init__(area.viewport())
        self.area, self.edge, self.color_of = area, edge, color_of
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        area.verticalScrollBar().valueChanged.connect(self.refresh)
        area.verticalScrollBar().rangeChanged.connect(self.refresh)
        area.viewport().installEventFilter(self)
        self.refresh()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Resize:
            self.refresh()
        return False

    def refresh(self, *_):
        viewport = self.area.viewport()
        bar = self.area.verticalScrollBar()
        more = bar.value() > bar.minimum() if self.edge == "top" else bar.value() < bar.maximum()
        top = 0 if self.edge == "top" else viewport.height() - self.HEIGHT
        self.setGeometry(0, top, viewport.width(), self.HEIGHT)
        self.setVisible(more)
        if more:
            self.raise_()
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        solid = QColor(self.color_of())
        clear = QColor(solid)
        clear.setAlpha(0)
        solid.setAlpha(235)
        shade = QLinearGradient(0, 0, 0, self.height())
        shade.setColorAt(0, solid if self.edge == "top" else clear)
        shade.setColorAt(1, clear if self.edge == "top" else solid)
        painter.fillRect(self.rect(), shade)


class ClickToggle(QObject):
    """Turns a label into a fold switch: a left click (or Enter/Space when it has focus) calls `action`."""

    def __init__(self, widget, action):
        super().__init__(widget)
        self.action = action
        widget.setCursor(Qt.CursorShape.PointingHandCursor)
        widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        widget.installEventFilter(self)

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            self.action()
            return True
        if kind == QEvent.Type.KeyPress and event.key() in (
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Space,
        ):
            self.action()
            return True
        return False


class Fold:
    """A title that hides and shows the widget under it, marked + or − like the sidebar's groups."""

    def __init__(self, title, body, text="", *, shown=False):
        self.title, self.body, self.text = title, body, text
        ClickToggle(title, lambda: self.show(self.body.isHidden()))
        self.show(shown)

    def show(self, shown=True):
        self.body.setVisible(shown)
        self.rename(self.text)

    def rename(self, text):
        self.text = text
        self.title.setText(f"{text}  {'+' if self.body.isHidden() else '−'}")
        self.title.setAccessibleName(text)


class TypingDots(QWidget):
    """Three dots that rise and fall in turn, shown in Fairy's reply until its first words arrive.
    The animation runs only while the dots are shown, and not at all with reduced motion."""

    def __init__(self, color, *, moving=True, parent=None):
        super().__init__(parent)
        self.color = QColor(color)
        self.setFixedSize(44, 18)
        self.setAccessibleName("Fairy กำลังคิด")
        self.phase = 0.0
        self.wave = QVariantAnimation(self, duration=1100, loopCount=-1)
        self.wave.setStartValue(0.0)
        self.wave.setEndValue(1.0)
        self.wave.valueChanged.connect(self.step)
        self.moving = moving

    def step(self, value):
        self.phase = float(value)
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self.moving:
            self.wave.start()

    def hideEvent(self, event):
        self.wave.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        for index in range(3):
            # Each dot lifts a little later than the one before it.
            lift = (
                max(0.0, sin(pi * ((self.phase * 1.5 - index * 0.18) % 1.5) / 0.75))
                if self.moving
                else 0.0
            )
            tone = QColor(self.color)
            tone.setAlphaF(0.45 + 0.55 * lift)
            painter.setBrush(tone)
            painter.drawEllipse(QPointF(8 + index * 14, 11 - 4 * lift), 3.6, 3.6)


class FlowLayout(QLayout):
    """Items left to right, wrapping onto a new line when the row is full (like words in a paragraph)."""

    def __init__(self, parent=None, spacing=10):
        super().__init__(parent)
        self.items = []
        self.gap = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self.items.append(item)

    def count(self):
        return len(self.items)

    def itemAt(self, index):
        return self.items[index] if 0 <= index < len(self.items) else None

    def takeAt(self, index):
        return self.items.pop(index) if 0 <= index < len(self.items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self.arrange(QRect(0, 0, width, 0), move=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self.arrange(rect, move=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self.items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def arrange(self, rect, *, move):
        margins = self.contentsMargins()
        area = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x, y, line = area.x(), area.y(), 0
        for item in self.items:
            if item.widget() is not None and item.widget().isHidden():
                continue
            hint = item.sizeHint()
            if x + hint.width() > area.right() + 1 and line > 0:
                x, y, line = area.x(), y + line + self.gap, 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self.gap
            line = max(line, hint.height())
        return y + line - rect.y() + margins.bottom()


def scroll_body(dialog, width: int, height: int):
    """A widget that scrolls inside a dialog, which is sized to stay on a small or scaled screen."""
    body = QWidget()
    body.setObjectName("feed")
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(body)
    screen = dialog.screen().availableGeometry()
    dialog.resize(min(width, screen.width() - 40), min(height, screen.height() - 60))
    return area, body
