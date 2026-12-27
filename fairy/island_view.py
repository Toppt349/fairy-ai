"""The look of the Dynamic Island: its own black colours, the soft corner and the parts it paints itself.

The Island is black in both themes, like the one on phones: it reads the same over every wallpaper and every page.
"""

from math import cos, pi, sin, sqrt, tan

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QPushButton, QSizePolicy, QWidget

from .appearance import FONT_FAMILY, Palette, rgba, stylesheet
from .thai_text import word_breaks

INK = Palette(
    shell="#000000",
    sidebar="#000000",
    surface="#1C1D21",
    hover="#2A2C32",
    line="#33363D",
    text="#FFFFFF",
    muted="#A9B0BF",
    accent="#62E6FF",
    accent_hover="#A3F2FF",
    ink="#04131A",
    danger="#FF8792",
    hero_start="#1C1D21",
    hero_end="#000000",
    violet="#B7A0FF",
)
OK, WARN = "#3FE0A0", "#FFB938"
FILL, FILL_UP = rgba("#FFFFFF", 0.12), rgba("#FFFFFF", 0.20)
EDGE = QColor(255, 255, 255, 34)


def island_style() -> str:
    p = INK
    return stylesheet(p) + f"""
        QLabel {{ background: transparent; }}
        QLabel#islandKind {{ font-size: 13px; font-weight: 600; color: {p.muted}; }}
        QLabel#islandTitle, QLabel#islandConfirmSummary {{ font-size: 16px; font-weight: 600; }}
        QLabel#islandWords {{ font-size: 14px; color: {p.muted}; }}
        QTextBrowser#islandReplyBody {{ background: transparent; border: 0; font-size: 15px; }}
        QTextBrowser#islandReplyBody QScrollBar:vertical {{ width: 5px; background: transparent; margin: 2px 0px; border: 0; }}
        QTextBrowser#islandReplyBody QScrollBar::handle:vertical {{ background: {rgba(p.muted, 0.45)}; border-radius: 2px; min-height: 18px; }}
        QTextBrowser#islandReplyBody QScrollBar::add-line:vertical, QTextBrowser#islandReplyBody QScrollBar::sub-line:vertical {{ height: 0px; }}
        QTextBrowser#islandReplyBody QScrollBar::add-page:vertical, QTextBrowser#islandReplyBody QScrollBar::sub-page:vertical {{ background: transparent; }}
        QPushButton#islandHeader {{ text-align: left; padding: 0px 0px 0px 41px; min-height: 0px;
            background: transparent; border: none; font-size: 14px; font-weight: 600; }}
        QPushButton#islandBud {{ border-radius: 19px; padding: 0px; min-height: 0px;
            background: transparent; border: 1px solid transparent; }}
        QPushButton#islandBud:hover {{ background: {FILL_UP}; }}
        QPushButton#islandBud:focus {{ border-color: {p.accent}; }}
        QPushButton[big="true"], QPushButton[small="true"] {{ background: {FILL}; border: 2px solid transparent;
            font-weight: 600; }}
        QPushButton[big="true"] {{ border-radius: 19px; padding: 0px 14px; font-size: 14px; min-height: 34px; }}
        QPushButton[small="true"] {{ border-radius: 15px; padding: 0px 12px; font-size: 13px; min-height: 26px; }}
        QPushButton[big="true"]:hover, QPushButton[small="true"]:hover {{ background: {FILL_UP}; }}
        QPushButton[tone="accent"] {{ background: {p.accent}; color: {p.ink}; }}
        QPushButton[tone="accent"]:hover {{ background: {p.accent_hover}; }}
        QPushButton[tone="stop"] {{ background: #DB2B42; color: #FFFFFF; }}
        QPushButton[tone="stop"]:hover {{ background: #EA4358; }}
        QPushButton[big="true"]:focus, QPushButton[small="true"]:focus {{ border: 2px solid {p.text}; }}
        QPushButton[big="true"]:disabled, QPushButton[small="true"]:disabled {{ color: {p.muted}; background: {FILL}; }}
        QWidget#islandField {{ background: {FILL}; border: 1px solid transparent; border-radius: 21px; }}
        QWidget#islandField[focused="true"] {{ border-color: {p.accent}; }}
        QLineEdit#islandPrompt {{ background: transparent; border: none; font-size: 15px; padding: 0px 2px; }}
        QPushButton[round="true"] {{ background: transparent; border: 2px solid transparent; border-radius: 17px;
            padding: 0px; min-height: 30px; font-size: 13px; font-weight: 700; color: {p.accent}; }}
        QPushButton[round="true"][filled="true"] {{ background: {FILL}; }}
        QPushButton[round="true"]:hover, QPushButton[round="true"]:checked {{ background: {FILL_UP}; }}
        QPushButton[round="true"][filled="true"]:hover {{ background: {FILL_UP}; }}
        QPushButton[round="true"][tone="accent"] {{ background: {p.accent}; }}
        QPushButton[round="true"][tone="accent"]:hover {{ background: {p.accent_hover}; }}
        QPushButton[round="true"][tone="accent"]:disabled {{ background: {FILL}; }}
        QPushButton[round="true"]:focus {{ border: 2px solid {p.text}; }}
        QPushButton[quick="true"] {{ background: {FILL}; border-color: transparent; color: {p.text}; }}
        QProgressBar::chunk {{ background: {WARN}; border-radius: 2px; }}
        QProgressBar {{ background: {FILL}; min-height: 5px; max-height: 5px; border-radius: 2px; }}
    """


def press(text: str = "", **properties) -> QPushButton:
    """A button of the Island: plain, without the underline that the main window's buttons draw."""
    item = QPushButton(text)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    for name, value in properties.items():
        item.setProperty(name, value)
    return item


def soft_rect(rect: QRectF, radius: float, *, square_top: bool = False, smooth: float = 0.6) -> QPainterPath:
    """A rounded rectangle with the corner of phones: the curve starts early and has no hard joint."""
    left, top, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
    room = min(rect.width(), rect.height()) / 2
    r = min(radius, room)
    path = QPainterPath()
    if r <= 0:
        path.addRect(rect)
        return path
    smooth = min(smooth, room / r - 1)
    reach = min((1 + smooth) * r, room)  # How far from the corner the curve begins
    turn = pi / 4 * smooth
    arc = pi / 2 * (1 - smooth)
    side = sin(arc / 2) * r * sqrt(2)
    c = r * tan(pi / 8 * smooth) * cos(turn)
    d = c * tan(turn)
    b = (reach - side - c - d) / 3
    a = 2 * b
    pull = 4 / 3 * tan(arc / 4) * r  # The middle arc as one cubic curve
    q1 = (-reach + a + b + c, d)
    q2 = (q1[0] + side, q1[1] + side)
    curve = (  # The top right corner, from its upper left to its lower right, measured from the corner itself
        (-reach, 0),
        (-reach + a, 0),
        (-reach + a + b, 0),
        q1,
        (q1[0] + pull * cos(turn), q1[1] + pull * sin(turn)),
        (q2[0] - pull * sin(turn), q2[1] - pull * cos(turn)),
        q2,
        (q2[0] + d, q2[1] + c),
        (q2[0] + d, q2[1] + b + c),
        (0, reach),
    )
    corners = (  # The same curve turned a quarter each time
        (not square_top, lambda x, y: QPointF(right + x, top + y), QPointF(right, top)),
        (True, lambda x, y: QPointF(right - y, bottom + x), None),
        (True, lambda x, y: QPointF(left - x, bottom - y), None),
        (not square_top, lambda x, y: QPointF(left + y, top - x), QPointF(left, top)),
    )
    for index, (curved, at, plain) in enumerate(corners):
        points = [at(x, y) for x, y in curve] if curved else [plain]
        path.lineTo(points[0]) if index else path.moveTo(points[0])
        for n in range(1, len(points), 3):
            path.cubicTo(*points[n : n + 3])
    path.closeSubpath()
    return path


def shell(p: QPainter, rect: QRectF, radius: float | None = None, edge: QColor = EDGE) -> None:
    """The black body that everything of Fairy that floats over the screen shares; without a radius, a capsule."""
    p.setBrush(QColor(INK.shell))
    p.setPen(QPen(edge, 1.2))
    p.drawPath(soft_rect(rect, rect.height() / 2 if radius is None else radius))


def letters(size: int, weight=QFont.Weight.Medium) -> QFont:
    font = QFont(FONT_FAMILY)
    font.setPixelSize(size)
    font.setWeight(weight)
    return font


def draw_cross(p: QPainter, centre: QPointF, reach: float = 3.8) -> None:
    p.setPen(QPen(QColor(INK.text), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for way in (1, -1):
        p.drawLine(centre + QPointF(-reach, -reach * way), centre + QPointF(reach, reach * way))


class Switch(QPushButton):
    """A round switch with its name under it, coloured while it is on."""

    CIRCLE = 36
    pressed_last = 0  # Which switch, as its id()

    def __init__(self, glyph: str, tone: str):
        super().__init__()
        self.glyph, self.tone = glyph, tone
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def sizeHint(self) -> QSize:  # The style sheet's least height for buttons would undo a fixed one
        return QSize(self.CIRCLE, self.CIRCLE + 19)

    def ink(self) -> str:
        """The colour of the picture in the circle."""
        return INK.ink if self.isChecked() else INK.text

    def mousePressEvent(self, event):
        Switch.pressed_last = id(self)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        """The first press can move the card: the second one must not reach the switch that came under the pointer."""
        if Switch.pressed_last == id(self):
            super().mouseDoubleClickEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(1.0 if self.isEnabled() else 0.45)
        circle = QRectF((self.width() - self.CIRCLE) / 2, 0, self.CIRCLE, self.CIRCLE)
        fill = QColor(self.tone) if self.isChecked() else QColor(255, 255, 255, 31)
        if self.underMouse() and self.isEnabled():
            fill = fill.lighter(112) if self.isChecked() else QColor(255, 255, 255, 51)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        shrink = 1.5 if self.isDown() else 0
        p.drawEllipse(circle.adjusted(shrink, shrink, -shrink, -shrink))
        size = self.iconSize()
        self.icon().paint(
            p,
            round(circle.center().x() - size.width() / 2),
            round(circle.center().y() - size.height() / 2),
            size.width(),
            size.height(),
        )
        if self.hasFocus():
            p.setPen(QPen(QColor(INK.text), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(circle.adjusted(1, 1, -1, -1))
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.Medium)
        p.setFont(font)
        p.setPen(QColor(INK.text if self.isChecked() else INK.muted))
        name = QFontMetrics(font).elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        p.drawText(QRectF(0, self.CIRCLE + 2, self.width(), 17), Qt.AlignmentFlag.AlignCenter, name)


class Answer(QPushButton):
    """One answer to a question: its number in a circle and the whole answer, on as many lines as it needs.

    A short one stands beside others: one line, the number without its circle.
    """

    LEFT, RIGHT, LEAST = 44, 12, 44
    SIDE, SPACE = 12, 7  # Of a short one: the empty ends, and between number and words

    @classmethod
    def need(cls, number: int, text: str) -> int:
        """The width a short one takes."""
        metrics = QFontMetrics(letters(14, QFont.Weight.DemiBold))
        words = metrics.horizontalAdvance(str(number)) + cls.SPACE + metrics.horizontalAdvance(word_breaks(text))
        return words + 2 * cls.SIDE + 2

    def __init__(self, number: int, text: str, width: int, *, short: bool = False):
        super().__init__()
        self.short = short
        self.number, self.words = number, word_breaks(text)
        self.setProperty("big", True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(text)
        self.setAccessibleName(text)
        self.letters = letters(14, QFont.Weight.DemiBold)
        room = QRectF(0, 0, width - self.LEFT - self.RIGHT, 4000).toRect()
        tall = QFontMetrics(self.letters).boundingRect(room, Qt.TextFlag.TextWordWrap, self.words).height()
        self.tall = self.LEAST if short else max(self.LEAST, tall + 14)

    def sizeHint(self) -> QSize:
        return QSize(super().sizeHint().width(), self.tall)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.short:
            metrics = QFontMetrics(self.letters)
            number = metrics.horizontalAdvance(str(self.number)) + self.SPACE
            left = (self.width() - number - metrics.horizontalAdvance(self.words)) / 2
            p.setFont(self.letters)
            for x, words, ink in ((left, str(self.number), INK.accent), (left + number, self.words, INK.text)):
                p.setPen(QColor(ink))
                p.drawText(QRectF(x, 0, self.width(), self.height()), Qt.AlignmentFlag.AlignVCenter, words)
            return
        middle = QPointF(23, self.height() / 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(INK.accent))
        p.drawEllipse(middle, 11, 11)
        p.setFont(self.letters)
        p.setPen(QColor(INK.ink))
        centre = Qt.AlignmentFlag.AlignCenter
        p.drawText(QRectF(middle.x() - 12, middle.y() - 12, 24, 24), centre, str(self.number))
        p.setPen(QColor(INK.text))
        room = QRectF(self.LEFT, 0, self.width() - self.LEFT - self.RIGHT, self.height())
        p.drawText(room, int(Qt.AlignmentFlag.AlignVCenter) | int(Qt.TextFlag.TextWordWrap), self.words)


class Wave(QWidget):
    """The microphone's level as a row of bars, tall in the middle, while Fairy listens."""

    BARS = 25

    def __init__(self, dots):
        super().__init__()
        self.dots = dots  # Holds the level
        self.step = 0
        self.setFixedHeight(36)
        self.timer = QTimer(self, interval=34)
        self.timer.timeout.connect(self.advance)

    def advance(self):
        self.step += 1
        self.dots.level *= 0.97  # Silence sinks slowly between two readings
        self.update()

    def showEvent(self, event):
        if self.dots.island.main.motion_enabled:
            self.timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        gap = self.width() / self.BARS
        level = min(1.0, self.dots.level)
        for index in range(self.BARS):
            middle = 1 - abs(2 * (index + 0.5) / self.BARS - 1)
            wobble = 0.6 + 0.4 * sin(self.step * 0.23 + index * 1.9)
            height = 5 + 29 * middle**0.7 * wobble * min(1.0, 0.08 + level * 1.2)
            ink = QColor(OK)
            ink.setAlpha(120 + round(135 * middle))
            p.setBrush(ink)
            p.drawRoundedRect(QRectF((index + 0.5) * gap - 2.5, 18 - height / 2, 5, height), 2.5, 2.5)


def rim_brush(rect: QRectF, first: QColor, second: QColor, strength: float, degrees: float):
    """Light that runs around the edge from one colour to the other; at rest only a faint line is left."""
    light = QConicalGradient(rect.center(), degrees)
    for stop, tone in ((0, first), (0.5, second), (1, first)):
        ink = QColor(tone)
        ink.setAlphaF(0.95 * strength)
        light.setColorAt(stop, ink)
    return light


def blend(value: float, start: float, end: float) -> float:
    return start + (end - start) * value

