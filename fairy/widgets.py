from math import cos, pi, sin

from PySide6.QtCore import QEvent, QPointF, QPropertyAnimation, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QTextDocument,
)
from PySide6.QtWidgets import (
    QComboBox,
    QGraphicsOpacityEffect,
    QLabel,
    QPushButton,
    QTextBrowser,
    QWidget,
)

from .mascot import eye_image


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


class TitleBar(QWidget):
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle is not None:
                handle.startSystemMove()

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.window().toggle_maximized()


class Select(QComboBox):
    def showPopup(self):
        super().showPopup()
        fade_in(self.view().window(), self.window().motion.isChecked())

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

    def paintEvent(self, event) -> None:
        p = self.window().colors
        painter = QPainter(self)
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
        for row in range(25):
            offset = row * 11
            curve = QPainterPath(QPointF(width * 0.38, height + offset * 0.1))
            curve.cubicTo(
                width * 0.66,
                height + offset * 0.65,
                width * 0.71 + sin(row / 12) * 40,
                -35 + offset * 1.6,
                width + 15,
                -14 + offset * 0.72,
            )
            painter.drawPath(curve)
        # Projection grid and dial are static. Qt reuses the decoded mascot bitmap.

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
        eye = eye_image()
        if not eye.isNull():
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(rim, eye, QRectF(eye.rect()))
        painter.setClipping(False)
        painter.setPen(QPen(QColor(p.line), 1))
        painter.drawPath(clip)


class RenderedMessage(QTextBrowser):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().setDocumentMargin(0)
        self.document().documentLayout().documentSizeChanged.connect(self.fit_content)
        self.setMinimumHeight(22)

    def loadResource(self, type_, name):
        return None

    def fit_content(self, size) -> None:
        self.setFixedHeight(max(22, int(size.height()) + 2))

    def event(self, event) -> bool:
        # The feed owns scrolling, including while the pointer is over a message.
        if event.type() == QEvent.Type.Wheel:
            return False
        return super().event(event)

    def display(self, content: str, *, markdown: bool) -> None:
        if markdown:
            features = QTextDocument.MarkdownFeature
            self.document().setMarkdown(
                content, features.MarkdownDialectGitHub | features.MarkdownNoHTML
            )
        else:
            self.setPlainText(content)
        self.fit_content(self.document().size())
