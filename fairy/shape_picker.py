"""The settings' picture list for choosing what the Dynamic Island shows while Fairy thinks (`thinking3d`)."""

from PySide6.QtCore import QElapsedTimer, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QRadioButton, QWidget

from . import thinking3d
from .island_view import INK
from .widgets import FlowLayout


class ShapeTile(QRadioButton):
    """One picture on the Island's black, with its name. A radio button, so arrow keys and Narrator work."""

    def __init__(self, picker, key: str, name: str) -> None:
        super().__init__(name, picker)
        self.picker, self.key = picker, key
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def sizeHint(self) -> QSize:
        return QSize(126, 112)

    minimumSizeHint = sizeHint

    def hitButton(self, position) -> bool:
        return self.rect().contains(position)

    def lively(self) -> bool:
        return self.isChecked() or self.underMouse() or self.hasFocus()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        chosen = self.isChecked()
        edge = QColor(INK.accent if chosen else INK.muted)
        edge.setAlpha(255 if chosen or self.underMouse() else 0)
        painter.setPen(QPen(edge, 3 if chosen else 1.5))
        painter.setBrush(QColor(INK.shell))
        painter.drawRoundedRect(box, 20, 20)
        thinking3d.paint(
            painter, QRectF(8, 10, self.width() - 16, 64), self.picker.seconds(self), INK, self.key
        )
        painter.setPen(QColor(INK.accent if chosen else INK.text))
        painter.drawText(
            QRectF(4, 78, self.width() - 8, 26), Qt.AlignmentFlag.AlignCenter, self.text()
        )
        if self.hasFocus() and self.picker.by_keyboard:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(INK.text), 1.5))
            painter.drawRoundedRect(box.adjusted(4, 4, -4, -4), 16, 16)

    def focusInEvent(self, event) -> None:
        self.picker.by_keyboard = event.reason() != Qt.FocusReason.MouseFocusReason
        super().focusInEvent(event)


class ShapePicker(QWidget):
    """All pictures side by side. Only the chosen one and the one pointed at move, to keep the page light."""

    changed = Signal(str)

    def __init__(self, main, key: str, t) -> None:
        super().__init__()
        self.main = main
        self.by_keyboard = False
        self.setAccessibleName(t("thinking_shapes"))
        self.group = QButtonGroup(self)
        self.tiles = {}
        row = FlowLayout(self, 10)
        for name in thinking3d.KEYS:
            tile = ShapeTile(self, name, t("shape_" + name))
            self.tiles[name] = tile
            self.group.addButton(tile)
            row.addWidget(tile)
        self.choose(key)
        self.group.buttonToggled.connect(self.toggled)
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self, interval=34)
        self.timer.timeout.connect(self.advance)

    def current(self) -> str:
        return self.group.checkedButton().key

    def choose(self, key: str) -> None:
        self.tiles[thinking3d.known(key)].setChecked(True)

    def toggled(self, tile, on: bool) -> None:
        if on:
            self.changed.emit(tile.key)

    def seconds(self, tile) -> float:
        return thinking3d.STILL + (
            self.clock.elapsed() / 1000 if self.timer.isActive() and tile.lively() else 0.0
        )

    def advance(self) -> None:
        for tile in self.tiles.values():
            if tile.lively():
                tile.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self.main.motion_enabled:
            self.timer.start()

    def hideEvent(self, event) -> None:
        self.timer.stop()
        super().hideEvent(event)
