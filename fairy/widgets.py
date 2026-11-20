from math import sin

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QTextDocument
from PySide6.QtWidgets import QComboBox, QLabel, QPushButton, QTextBrowser, QWidget


def label(text: str, **properties: bool) -> QLabel:
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    for name, value in properties.items():
        item.setProperty(name, value)
    return item


def button(text: str, **properties: bool) -> QPushButton:
    item = QPushButton(text)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    for name, value in properties.items():
        item.setProperty(name, value)
    return item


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
