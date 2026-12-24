"""The memory brain: every memory as a glowing point inside a model brain you can turn and zoom.

It is 3D drawn by hand with QPainter (rotation, perspective, depth sorting, depth-dimmed colours), so it needs
no GPU library. Points sit where their category lives in the brain, lines join related memories
(`memory_graph.links`), and small lights travel along the lines of the memory you select.
"""

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from . import memory_care
from . import memory_graph as graph

CAMERA = 2.7  # Distance of the viewer from the middle of the brain, in brain units
CATEGORY_COLORS = {
    "profile": "#62E6FF",
    "likes": "#FF8FB1",
    "work": "#F5A25D",
    "projects": "#A68BFA",
    "tech": "#5AA9F5",
    "habits": "#C3E36B",
    "people": "#FF6E7C",
    "goals": "#3FB67A",
    "events": "#FFD166",
    "feelings": "#E58AF0",
    "health": "#7FD4C1",
    "style": "#F2F0A1",
    "other": "#93A0BD",
}
SPIN_SPEED = 0.22  # Radians per second while nobody is touching it


def rotate(point, yaw: float, pitch: float):
    x, y, z = point
    x1 = x * math.cos(yaw) + z * math.sin(yaw)
    z1 = -x * math.sin(yaw) + z * math.cos(yaw)
    y2 = y * math.cos(pitch) - z1 * math.sin(pitch)
    z2 = y * math.sin(pitch) + z1 * math.cos(pitch)
    return x1, y2, z2


class BrainView(QWidget):
    selected = Signal(int)  # The id of the chosen memory, or 0 when none

    def __init__(self, main, parent=None):
        super().__init__(parent)
        self.main = main
        self.items = []
        self.links: list[graph.Link] = []
        self.positions: dict[int, tuple[float, float, float]] = {}
        self.shell = graph.brain_points()
        self.wire = graph.brain_wire()
        self.by_id = {}
        self.strong: dict[int, float] = {}
        self.yaw, self.pitch, self.zoom = 0.6, 0.18, 1.0
        self.hover = self.chosen = 0
        self.only: set[str] | None = None  # Categories to show bright; None = all
        self.drag_from = None
        self.moved = 0.0
        self.paused_until = 0.0
        self.clock = time.monotonic()
        self.shown: list[tuple[int, float, float, float, float]] = []  # id, x, y, radius, depth
        self.setMinimumHeight(330)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self.tick)

    # -- data -------------------------------------------------------------------------------------

    def set_items(self, items) -> None:
        self.items = list(items)
        self.by_id = {item.id: item for item in self.items}
        self.positions = {item.id: graph.place(item) for item in self.items}
        # A memory that was long unused and is minor looks a little fainter; nothing is deleted
        self.strong = {
            item.id: memory_care.strength(item) if hasattr(item, "last_used") else 1.0
            for item in self.items
        }
        self.links = graph.links(self.items)
        if self.chosen not in self.by_id:
            self.chosen = 0
        if self.hover not in self.by_id:
            self.hover = 0
        text = self.main.t("brain_summary", n=len(self.items), m=len(self.links))
        self.setAccessibleName(self.main.t("brain_title"))
        self.setAccessibleDescription(text)
        self.update()

    def select(self, memory_id: int) -> None:
        memory_id = memory_id if memory_id in self.by_id else 0
        if memory_id != self.chosen:
            self.chosen = memory_id
            self.selected.emit(memory_id)
        self.update()

    def filter(self, categories) -> None:
        self.only = set(categories) if categories else None
        self.update()

    def neighbours(self) -> set[int]:
        return graph.neighbours(self.links, self.chosen) if self.chosen else set()

    # -- animation --------------------------------------------------------------------------------

    def animating(self) -> bool:
        return self.main.motion_enabled and self.isVisible()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()

    def sync(self):
        if self.animating():
            if not self.timer.isActive():
                self.clock = time.monotonic()
                self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def tick(self):
        now = time.monotonic()
        dt = min(0.1, now - self.clock)
        self.clock = now
        if self.drag_from is None and now > self.paused_until:
            self.yaw += SPIN_SPEED * dt * (0.4 if self.chosen else 1.0)
        self.update()

    # -- drawing ----------------------------------------------------------------------------------

    def project(self, point):
        x, y, z = rotate(point, self.yaw, self.pitch)
        scale = min(self.width(), self.height()) * 0.8 * self.zoom
        factor = CAMERA / (CAMERA - z)
        return (
            self.width() / 2 + x * scale * factor,
            self.height() * 0.5 - y * scale * factor,
            z,
            factor,
        )

    def paintEvent(self, event):
        colors = self.main.colors
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
        )
        dark = QColor(colors.text).lightness() > 128
        self.paint_glow(painter, colors, dark)
        self.paint_shell(painter, colors, dark)
        if not self.items:
            painter.setPen(QColor(colors.muted))
            painter.setFont(QFont(painter.font().family(), 12))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.main.t("brain_empty"))
            painter.end()
            return
        near = self.neighbours()
        screen = {item_id: self.project(pos) for item_id, pos in self.positions.items()}
        self.paint_links(painter, colors, screen, near, dark)
        self.paint_nodes(painter, colors, screen, near, dark)
        painter.end()

    def paint_shell(self, painter, colors, dark):
        """The brain itself: a faint grid over its surface and a dusting of points."""
        line = QColor(colors.accent)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for run in self.wire:
            seen = [self.project(point) for point in run]
            depth = sum(p[2] for p in seen) / len(seen)
            line.setAlpha(
                round((10 if dark else 14) + (34 if dark else 40) * (0.5 + 0.5 * depth / 0.7))
            )
            painter.setPen(QPen(line, 0.8))
            path = QPainterPath(QPointF(seen[0][0], seen[0][1]))
            for x, y, _, _ in seen[1:]:
                path.lineTo(x, y)
            painter.drawPath(path)
        dot = QColor(colors.accent)
        painter.setPen(Qt.PenStyle.NoPen)
        for point in self.shell:
            x, y, z, factor = self.project(point)
            dot.setAlpha(round(30 + 90 * (0.5 + 0.5 * z / 0.8)))
            painter.setBrush(dot)
            painter.drawEllipse(QPointF(x, y), 1.3 * factor, 1.3 * factor)

    def paint_glow(self, painter, colors, dark):
        centre = QPointF(self.width() / 2, self.height() / 2)
        radius = min(self.width(), self.height()) * 0.62 * self.zoom
        glow = QRadialGradient(centre, radius)
        tone = QColor(colors.violet)
        tone.setAlpha(46 if dark else 30)
        glow.setColorAt(0, tone)
        tone.setAlpha(0)
        glow.setColorAt(1, tone)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(centre, radius, radius)

    def curve(self, a, b):
        """The 3D control point that makes a link bow outwards, away from the middle."""
        mid = tuple((a[i] + b[i]) / 2 for i in range(3))
        ux, uy, uz = graph.unit(*mid)
        return mid[0] + ux * 0.1, mid[1] + uy * 0.1, mid[2] + uz * 0.1

    def paint_links(self, painter, colors, screen, near, dark):
        now = time.monotonic()
        spotlight = self.chosen
        order = sorted(self.links, key=lambda k: screen[k.a][2] + screen[k.b][2])
        for link in order:
            pa, pb = self.positions[link.a], self.positions[link.b]
            sa, sb = screen[link.a], screen[link.b]
            ca = self.project(self.curve(pa, pb))
            lit = spotlight in (link.a, link.b)
            dim = bool(spotlight) and not lit
            if self.only and not (
                self.by_id[link.a].category in self.only or self.by_id[link.b].category in self.only
            ):
                dim = True
            depth = 0.5 + 0.5 * (sa[2] + sb[2]) / 1.6
            alpha = (16 if dim else (150 if lit else 40 + 90 * link.weight)) * (0.55 + 0.45 * depth)
            tone = QColor(CATEGORY_COLORS[self.by_id[link.a].category])
            tone.setAlpha(max(6, min(255, round(alpha))))
            path = QPainterPath(QPointF(sa[0], sa[1]))
            path.quadTo(QPointF(ca[0], ca[1]), QPointF(sb[0], sb[1]))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(tone, 0.8 + 1.8 * link.weight + (0.9 if lit else 0)))
            painter.drawPath(path)
            if self.animating() and (lit or (not spotlight and (link.a + link.b) % 7 == 0)):
                self.paint_pulse(painter, path, tone, now, link, lit)

    def paint_pulse(self, painter, path, tone, now, link, lit):
        """A small light running along a link: the thought passing from one memory to the next."""
        phase = (now * (0.55 if lit else 0.3) + (link.a * 0.37 + link.b * 0.21)) % 1.0
        spot = path.pointAtPercent(phase)
        glow = QColor(tone)
        glow.setAlpha(230 if lit else 130)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(spot, 2.6 if lit else 1.8, 2.6 if lit else 1.8)
        halo = QColor(tone)
        halo.setAlpha(50)
        painter.setBrush(halo)
        painter.drawEllipse(spot, 6.0 if lit else 4.0, 6.0 if lit else 4.0)

    def paint_nodes(self, painter, colors, screen, near, dark):
        self.shown = []
        pulse = 0.5 + 0.5 * math.sin(time.monotonic() * 3.2) if self.animating() else 0.5
        for item_id, (x, y, z, factor) in sorted(screen.items(), key=lambda row: row[1][2]):
            item = self.by_id[item_id]
            radius = (3.0 + 0.95 * item.importance) * factor * min(1.4, 0.7 + 0.3 * self.zoom)
            muted = bool(self.chosen) and item_id != self.chosen and item_id not in near
            if self.only and item.category not in self.only:
                muted = True
            depth = 0.45 + 0.55 * (0.5 + 0.5 * z / 0.8)
            tone = QColor(CATEGORY_COLORS[item.category])
            faint = 0.6 + 0.4 * self.strong.get(item_id, 1.0)
            tone.setAlpha(round((55 if muted else 255 * faint) * min(1.0, depth)))
            if item_id in (self.chosen, self.hover) or item_id in near:
                halo = QColor(tone)
                halo.setAlpha(round(60 + 50 * pulse) if item_id == self.chosen else 55)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(halo)
                painter.drawEllipse(QPointF(x, y), radius * 2.4, radius * 2.4)
            painter.setPen(QPen(QColor(colors.surface), 1.1))
            painter.setBrush(tone)
            painter.drawEllipse(QPointF(x, y), radius, radius)
            spark = QColor(255, 255, 255, 0 if muted else 120)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(spark)
            painter.drawEllipse(
                QPointF(x - radius * 0.3, y - radius * 0.3), radius * 0.28, radius * 0.28
            )
            self.shown.append((item_id, x, y, radius, z))
        for item_id in (self.chosen, self.hover):
            if item_id and item_id in screen:
                x, y = screen[item_id][0], screen[item_id][1]
                self.paint_label(
                    painter, colors, self.by_id[item_id].text, x, y, item_id == self.chosen
                )

    def paint_label(self, painter, colors, text, x, y, strong):
        font = QFont()
        font.setFamilies(["IBM Plex Sans Thai", "Leelawadee UI", "Segoe UI"])
        font.setPixelSize(13)
        font.setBold(strong)
        metrics = QFontMetricsF(font)
        shown = metrics.elidedText(text, Qt.TextElideMode.ElideRight, min(260, self.width() * 0.6))
        width, height = metrics.horizontalAdvance(shown) + 18, metrics.height() + 10
        left = min(max(6, x + 12), self.width() - width - 6)
        top = min(max(6, y - height - 8), self.height() - height - 6)
        box = QRectF(left, top, width, height)
        fill = QColor(colors.surface)
        fill.setAlpha(235)
        painter.setPen(QPen(QColor(colors.accent if strong else colors.line), 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(box, 9, 9)
        painter.setFont(font)
        painter.setPen(QColor(colors.text))
        painter.drawText(box, int(Qt.AlignmentFlag.AlignCenter), shown)

    # -- mouse and keys ---------------------------------------------------------------------------

    def node_at(self, x, y) -> int:
        best, found = 14.0, 0
        for item_id, nx, ny, radius, _ in self.shown:
            distance = math.hypot(nx - x, ny - y) - radius
            if distance < best:
                best, found = distance, item_id
        return found

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_from = event.position()
            self.moved = 0.0
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.setFocus()

    def mouseMoveEvent(self, event):
        position = event.position()
        if self.drag_from is not None:
            delta = position - self.drag_from
            self.drag_from = position
            self.moved += abs(delta.x()) + abs(delta.y())
            self.yaw += delta.x() * 0.011
            self.pitch = max(-1.2, min(1.2, self.pitch + delta.y() * 0.011))
            self.update()
            return
        found = self.node_at(position.x(), position.y())
        if found != self.hover:
            self.hover = found
            self.setCursor(
                Qt.CursorShape.PointingHandCursor if found else Qt.CursorShape.OpenHandCursor
            )
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.drag_from is None:
            return
        self.drag_from = None
        self.paused_until = time.monotonic() + 2.5
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        if self.moved < 5:
            found = self.node_at(event.position().x(), event.position().y())
            self.select(found if found != self.chosen else 0)

    def wheelEvent(self, event):
        self.zoom = max(0.55, min(2.4, self.zoom * (1.0015 ** event.angleDelta().y())))
        self.update()
        event.accept()

    def leaveEvent(self, event):
        self.hover = 0
        QToolTip.hideText()
        self.update()

    def keyPressEvent(self, event):
        ids = sorted(self.by_id)
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right) and ids:
            step = 1 if event.key() == Qt.Key.Key_Right else -1
            index = ids.index(self.chosen) + step if self.chosen in ids else (0 if step > 0 else -1)
            self.select(ids[index % len(ids)])
        elif event.key() == Qt.Key.Key_Escape:
            self.select(0)
        elif event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom = min(2.4, self.zoom * 1.12)
            self.update()
        elif event.key() == Qt.Key.Key_Minus:
            self.zoom = max(0.55, self.zoom / 1.12)
            self.update()
        else:
            super().keyPressEvent(event)
