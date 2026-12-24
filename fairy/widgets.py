import re
from math import pi, sin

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
    QTranslator,
    QUrl,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QLinearGradient,
    QPainter,
    QPen,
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
    QStyledItemDelegate,
    QTabBar,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .eye_motion import AnimatedEye
from .icons import icon, pixmap
from .liquid_drag import LiquidMover
from .research import public_url
from .rich_text import show_markdown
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


class BoxWords(QTranslator):
    """The buttons of Qt's own question boxes in Thai; Qt ships no Thai translation."""

    WORDS = {"OK": "ตกลง", "Cancel": "ยกเลิก", "&Yes": "ใช่", "&No": "ไม่", "Close": "ปิด"}

    def translate(self, context, source, disambiguation=None, n=-1):
        return self.WORDS.get(source) if context == "QPlatformTheme" else None

    def isEmpty(self):  # noqa: N802 (Qt name)
        return False


_words: BoxWords | None = None


def translate_boxes(language: str) -> None:
    global _words
    app = QApplication.instance()
    if language == "th" and _words is None:
        _words = BoxWords(app)
        app.installTranslator(_words)
    elif language != "th" and _words is not None:
        app.removeTranslator(_words)
        _words = None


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
        colors = window.colors if hasattr(window, "colors") else window.main.colors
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
    at_end = False  # The switch stands after the words, at the right edge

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
        room = self.TRACK_WIDTH + self.GAP
        return self.fontMetrics().boundingRect(
            0, 0, max(40, width - room), 2000, Qt.TextFlag.TextWordWrap, self.text()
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
            if self.text()
            else self.TRACK_WIDTH + 1
        )
        return QSize(width, self.heightForWidth(width))

    def minimumSizeHint(self):
        room = (
            self.GAP + 80 if self.text() else 0
        )  # The words may stand in a label beside the switch
        return QSize(self.TRACK_WIDTH + 1 + room, self.TRACK_HEIGHT + 6)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        colors = self.window().colors
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1.0 if self.isEnabled() else 0.5)
        top = min(3.0, (self.height() - self.TRACK_HEIGHT) / 2)
        start = self.width() - self.TRACK_WIDTH - 3 if self.at_end else 0.5
        track = QRectF(start, top, self.TRACK_WIDTH, self.TRACK_HEIGHT)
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
        room = self.TRACK_WIDTH + self.GAP
        p.drawText(
            QRectF(0 if self.at_end else room, 0, self.width() - room, self.height()),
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


class FormRows(QWidget):
    """A form with a hairline between its rows. A note belongs to the row above it."""

    GAP = 17

    def __init__(self):
        super().__init__()
        self.setObjectName("settingsRows")
        self.form = form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(self.GAP)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setPen(QColor(self.window().colors.line))
        role = QFormLayout.ItemRole
        first = True
        for row in range(self.form.rowCount()):
            found = (
                self.form.itemAt(row, r)
                for r in (role.SpanningRole, role.LabelRole, role.FieldRole)
            )
            items = [item for item in found if item is not None and not item.isEmpty()]
            if not items:
                continue
            head = items[0].widget()
            if head is not None and head.property("note"):
                continue
            if not first:
                y = min(item.geometry().top() for item in items) - self.GAP // 2 - 1
                p.drawLine(0, y, self.width(), y)
            first = False


def section_card(title):
    """A card with one group of settings: (card, its title label or None, its rows)."""
    card = QWidget()
    card.setObjectName("settingsCard")
    card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    body = QVBoxLayout(card)
    body.setContentsMargins(20, 16, 20, 18)
    body.setSpacing(14)
    head = label(title, cardTitle=True) if title else None
    if head is not None:
        body.addWidget(head)
    rows = FormRows()
    body.addWidget(rows)
    return card, head, rows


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
        # The delegate a drop-down brings paints the chosen row black, whatever the style sheet says.
        self.setItemDelegate(QStyledItemDelegate(self))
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


class Greeting(QWidget):
    """The home page's eye beside the words of its layout; it follows the pointer over them."""

    def __init__(self, main):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.eye = AnimatedEye(self, main)

    def event(self, event):
        if event.type() == QEvent.Type.HoverMove:
            self.eye.look_at(self.mapToGlobal(event.position().toPoint()))
        elif event.type() == QEvent.Type.HoverLeave:
            self.eye.look_at(None)
        return super().event(event)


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
