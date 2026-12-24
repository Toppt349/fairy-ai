"""Hologram mode: the camera picture full screen, tinted like a projection, with glowing hands, tagged things and floating panels.

Everything is drawn from what Fairy Vision already finds (hands, objects). The panels (time, this PC, Fairy, what the camera
sees) can be moved with a pinch of the real hand or with the mouse; the hand only moves panels inside this window, it never
touches the real mouse or any other program. Nothing is saved or sent. Esc closes it.
"""

import math
import time
from dataclasses import dataclass, field
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from .. import mascot
from .ar_view import CYAN, Canvas
from .holo_windows import (
    GONE_SECONDS,
    MAX_CARDS,
    SHOT_SECONDS,
    TAP_PIXELS,
    TAP_SECONDS,
    InvokeWorker,
    ShotWorker,
    find_window,
)
from .holo_windows import (
    start as run_worker,
)
from .page import lines, place

MIN_SCALE, MAX_SCALE = 0.4, 2.5
EASE = 0.4  # Share of the way to the newest position covered each frame (about 33 ms)
SOURCE = "โหมดโฮโลแกรม"
GRAB_MARGIN = 14  # Pixels around a panel in which a pinch still takes it
PANEL = (230, 120)


@dataclass(eq=False)
class Panel:
    key: str
    title: str
    cx: float  # Centre, 0..1 of the window
    cy: float
    w: float = PANEL[0]
    h: float = PANEL[1]
    lines: list = field(default_factory=list)
    scale: float = 1.0
    sx: float | None = (
        None  # What is drawn: eases toward cx, cy, scale between the hand's (slower) pictures
    )
    sy: float | None = None
    ss: float | None = None

    def rect(self, size, shown: bool = False) -> QRectF:
        eased = shown and self.sx is not None
        cx, cy, scale = (self.sx, self.sy, self.ss) if eased else (self.cx, self.cy, self.scale)
        w, h = self.w * scale, self.h * scale
        return QRectF(cx * size[0] - w / 2, cy * size[1] - h / 2, w, h)

    def ease(self, k: float) -> None:
        if self.sx is None:
            self.sx, self.sy, self.ss = self.cx, self.cy, self.scale
        self.sx += (self.cx - self.sx) * k
        self.sy += (self.cy - self.sy) * k
        self.ss += (self.scale - self.ss) * k


@dataclass(eq=False)
class WindowCard(Panel):
    """A real program window: its picture, where it is on the screen, and the thread that takes the pictures."""

    target: object = None
    image: object = None
    where: tuple | None = None  # (left, top, right, bottom) of the window in physical pixels
    gone_since: float | None = None
    worker: object = None

    def close_box(self, size, shown: bool = False) -> QRectF:
        box = self.rect(size, shown)
        return QRectF(box.right() - 28, box.top() + 5, 22, 22)

    def content(self, size, shown: bool = False) -> QRectF:
        scale = self.ss if shown and self.ss is not None else self.scale
        return self.rect(size, shown).adjusted(6 * scale, 32 * scale, -6 * scale, -6 * scale)

    def screen_point(self, size, x: float, y: float):
        """The physical screen point under a point of the card, or None outside the picture."""
        box = self.content(size)
        if self.where is None or not box.contains(x, y):
            return None
        left, top, right, bottom = self.where
        return left + (x - box.left()) / box.width() * (right - left), top + (
            y - box.top()
        ) / box.height() * (bottom - top)


def clamp_scale(value: float) -> float:
    return min(MAX_SCALE, max(MIN_SCALE, value))


def panel_at(panels, x: float, y: float, size) -> Panel | None:
    """The topmost panel under a point (later panels are on top)."""
    for panel in reversed(panels):
        if (
            panel.rect(size)
            .adjusted(-GRAB_MARGIN, -GRAB_MARGIN, GRAB_MARGIN, GRAB_MARGIN)
            .contains(x, y)
        ):
            return panel
    return None


class Grabber:
    """A pinch (or a mouse button) takes the panel under the pointer, carries it, and lets go when released."""

    def __init__(self):
        self.panel: Panel | None = None
        self.offset = (0.0, 0.0)
        self.tap = None  # (panel, x, y) once a short pinch or click that did not travel has ended
        self.began = 0.0
        self.start = (0.0, 0.0)
        self.last = (0.0, 0.0)
        self.travel = 0.0

    def step(
        self, x: float, y: float, down: bool, panels: list, size, now: float | None = None
    ) -> Panel | None:
        now = time.monotonic() if now is None else now
        if not down:
            if (
                self.panel is not None
                and now - self.began <= TAP_SECONDS
                and self.travel <= TAP_PIXELS
            ):
                self.tap = (self.panel, *self.last)
            self.panel = None
            return None
        if self.panel is None:
            found = panel_at(panels, x, y, size)
            if found is None:
                return None
            self.panel = found
            self.offset = (found.cx * size[0] - x, found.cy * size[1] - y)
            self.began, self.start, self.travel = now, (x, y), 0.0
            panels.remove(found)
            panels.append(found)  # Brought to the front
        self.last = (x, y)
        self.travel = max(self.travel, math.dist(self.start, (x, y)))
        self.panel.cx = min(1.0, max(0.0, (x + self.offset[0]) / size[0]))
        self.panel.cy = min(1.0, max(0.0, (y + self.offset[1]) / size[1]))
        return self.panel


def fingertip(hand) -> tuple[float, float]:
    """Where a pinch is: between thumb tip and index tip, in 0..1 of the (mirror) picture."""
    a, b = hand.points[4], hand.points[8]
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


def stats() -> tuple[str, str]:
    try:
        import psutil

        return f"{psutil.cpu_percent(None):.0f}%", f"{psutil.virtual_memory().percent:.0f}%"
    except Exception:  # noqa: BLE001 - no psutil: the panel says so instead of guessing
        return "—", "—"


def default_panels() -> list[Panel]:
    return [
        Panel("time", "เวลา", 0.14, 0.18),
        Panel("pc", "เครื่องนี้", 0.14, 0.40),
        Panel("fairy", "Fairy", 0.86, 0.18),
        Panel("seen", "กล้องเห็น", 0.86, 0.42, h=150),
    ]


class HoloView(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main, self.camera = main, main.camera
        self.setWindowTitle(main.t("holo_title"))
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.image = None
        self.found = None
        self.panels = default_panels()
        self.grabber = Grabber()
        self.pointer = None  # The hand's pinch point in window pixels, for drawing
        self.note, self.note_until = "", 0.0  # A short line at the bottom (what a tap did, why not)
        self.spread = (
            None  # (distance between two pinching hands, card scale) when the scaling began
        )
        self.opened_here = self.released = False
        self.layers_here: list[str] = []
        self.eye = mascot.eye_image()
        self.started = time.monotonic()
        self.motion = bool(getattr(main, "motion_enabled", True))
        self.timer = QTimer(self, interval=1000)
        self.timer.timeout.connect(self.fill_panels)
        self.sweep = QTimer(self, interval=33)
        self.sweep.timeout.connect(self.tick)
        self.hand_goal: list = []  # Landmarks of the newest picture, and what is drawn (eased toward them)
        self.hand_now: list = []
        self.pointer_now = None
        self.layer = None  # Scan lines and vignette, drawn once per window size
        self.camera.frame.connect(self.on_frame)
        self.camera.vision.result.connect(self.on_result)
        self.fill_panels()

    # -- life --------------------------------------------------------------------------------

    def start(self) -> bool:
        """Open the camera through its usual question, switch on the layers that are there, then go full screen."""
        if not self.camera.active:
            self.opened_here = self.camera.open(SOURCE)
        if (
            not self.camera.active
        ):  # open() only starts the camera: it is "opening" for a moment, "live" a bit later
            return False
        vision = self.camera.vision
        for layer in ("hands", "objects"):
            if not vision.missing_for(layer):
                if self.camera.store.preference(f"vision_{layer}", "0") != "1":
                    self.layers_here.append(layer)
                vision.set_layer(layer, True, SOURCE)
        self.showFullScreen()
        self.setFocus()
        self.timer.start()
        if self.motion:
            self.sweep.start()
        return True

    def closeEvent(self, event) -> None:
        self.release()
        super().closeEvent(event)

    def release(self) -> None:
        """Stop listening and give back what this window switched on (once, however it ends)."""
        if self.released:
            return
        self.released = True
        self.timer.stop()
        self.sweep.stop()
        for signal, slot in (
            (self.camera.frame, self.on_frame),
            (self.camera.vision.result, self.on_result),
        ):
            try:
                signal.disconnect(slot)
            except (RuntimeError, TypeError):
                pass
        for layer in self.layers_here:
            self.camera.vision.set_layer(layer, False, SOURCE)
        if self.opened_here:
            self.camera.close(SOURCE)

    # -- what the camera gives ---------------------------------------------------------------

    def on_frame(self, image) -> None:
        self.image = image
        if not self.motion:
            self.update()

    def size_pair(self) -> tuple[float, float]:
        return float(self.width()), float(self.height())

    def picture_rect(self) -> tuple[float, float, float, float]:
        """Where the picture lands when it covers the whole window (left, top, width, height)."""
        if self.image is None or self.image.isNull():
            return 0.0, 0.0, float(self.width()), float(self.height())
        scale = max(self.width() / self.image.width(), self.height() / self.image.height())
        w, h = self.image.width() * scale, self.image.height() * scale
        return (self.width() - w) / 2, (self.height() - h) / 2, w, h

    def on_result(self, found) -> None:
        self.found = found
        self.hand_goal = [list(h.points) for h in found.hands]
        spots = [
            (place(fingertip(h), self.camera.mirror, *self.picture_rect()), bool(h.pinching))
            for h in found.hands[:2]
        ]
        pinching = [point for point, down in spots if down]
        if (
            len(pinching) == 2
        ):  # Two pinching hands carry the card by their middle and scale it by their spread
            (ax, ay), (bx, by) = pinching
            x, y, down = (ax + bx) / 2, (ay + by) / 2, True
            self.pointer = (x, y)
            self.step(x, y, down)
            self.scale_with(math.dist(pinching[0], pinching[1]))
        elif spots:
            (x, y), down = next((s for s in spots if s[1]), spots[0])
            self.pointer = (x, y)
            self.spread = None
            self.step(x, y, down)
        else:
            self.pointer = self.spread = None
            self.step(0, 0, False)
        if not self.motion:
            self.tick(1.0)  # no gliding when motion is off: jump to the newest positions

    def scale_with(self, spread: float) -> None:
        card = self.grabber.panel
        if card is None or spread < 20:
            return
        if self.spread is None:
            self.spread = (spread, card.scale)
        card.scale = clamp_scale(self.spread[1] * spread / self.spread[0])

    def step(self, x: float, y: float, down: bool) -> None:
        self.grabber.step(x, y, down, self.panels, self.size_pair())
        if self.grabber.tap is not None:
            tapped, self.grabber.tap = self.grabber.tap, None
            self.on_tap(*tapped)

    # -- the mouse can move and scale panels too ----------------------------------------------

    def mousePressEvent(self, event) -> None:
        self.step(event.position().x(), event.position().y(), True)
        self.update()

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.step(event.position().x(), event.position().y(), True)
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        self.step(0, 0, False)
        self.update()

    def wheelEvent(self, event) -> None:
        card = panel_at(self.panels, event.position().x(), event.position().y(), self.size_pair())
        if card is not None:
            card.scale = clamp_scale(card.scale * 1.1 ** (event.angleDelta().y() / 120))
            self.update()

    # -- real program windows ----------------------------------------------------------------

    def cards(self) -> list[WindowCard]:
        return [p for p in self.panels if isinstance(p, WindowCard)]

    def say(self, text: str, seconds: float = 4.0) -> None:
        self.note, self.note_until = text, time.monotonic() + seconds
        self.update()

    def add_window(self, query: str = "") -> bool:
        """A card for the window the words name (or the next window on top). Asks once; never Fairy's own or a secret one."""
        from .. import screen_ask

        t = self.main.t
        if len(self.cards()) >= MAX_CARDS:
            self.say(t("holo_win_full", n=MAX_CARDS))
            return False
        if self.main.store.preference("holo_windows_on", "0") != "1":
            if not self.main.confirm(
                t("holo_win_ask_title"), t("holo_win_ask_body"), t("ar_allow")
            ):
                self.say(t("holo_win_refused"))
                return False
            self.main.store.set_preference("holo_windows_on", "1")
        taken = {c.target.handle for c in self.cards()}
        target = find_window(query, screen_ask.window_targets(), skip=taken)
        if target is None:
            self.say(t("holo_win_none", what=query) if query else t("holo_win_nothing"))
            return False
        n = len(self.cards())
        card = WindowCard(
            "window", target.title, 0.5 + 0.05 * n, 0.55 + 0.04 * n, w=452, h=300, target=target
        )
        self.panels.append(card)
        self.take_shot(card)
        self.say(t("holo_win_added", title=target.title[:40]))
        return True

    def take_shot(self, card: WindowCard) -> None:
        if card.worker is not None:
            return  # The last picture of this window is still being taken (a hung program only stalls its own card)
        worker = ShotWorker(card.target)
        card.worker = worker
        worker._card = card
        worker.done.connect(self._on_shot_done)
        run_worker(worker)

    def _on_shot_done(self, image, where) -> None:
        worker = self.sender()
        card = getattr(worker, "_card", None)
        if card is not None:
            self.on_shot(card, worker, image, where)

    def on_shot(self, card: WindowCard, worker, image, where) -> None:
        if card.worker is worker:
            card.worker = None
        if self.released or card not in self.panels:
            return
        if image is None or image.isNull():
            card.gone_since = card.gone_since or time.monotonic()
        else:
            card.gone_since, card.image, card.where = None, image, where
            card.h = (
                card.w - 12
            ) * image.height() / image.width() + 38  # The card follows the window's shape
        self.update()

    def refresh_windows(self) -> None:
        now = time.monotonic()
        for card in self.cards():
            if card.gone_since is not None and now - card.gone_since > GONE_SECONDS:
                self.remove_card(card)
            elif now - getattr(card, "asked", 0.0) >= SHOT_SECONDS:
                card.asked = now
                self.take_shot(card)

    def remove_card(self, card: Panel) -> None:
        if card in self.panels:
            self.panels.remove(card)
        if self.grabber.panel is card:
            self.grabber.panel = None
        self.update()

    def on_tap(self, card: Panel, x: float, y: float) -> None:
        """A short pinch or click on a window card: × closes it; the picture presses the named button under it."""
        if not isinstance(card, WindowCard):
            return
        size = self.size_pair()
        if card.close_box(size).adjusted(-6, -6, 6, 6).contains(x, y):
            self.remove_card(card)
            return
        point = card.screen_point(size, x, y)
        if point is None:
            return
        worker = InvokeWorker(card.target.handle, *point)
        worker.done.connect(self.on_pressed)
        run_worker(worker)

    def on_pressed(self, result: str) -> None:
        if not self.released:
            self.say(self.main.t("holo_press_" + result))

    def keyPressEvent(self, event) -> None:
        key = event.key()
        cards = self.cards()
        if key == Qt.Key.Key_Escape:
            self.close()
        elif key == Qt.Key.Key_W:
            self.add_window()
        elif key in (Qt.Key.Key_Delete, Qt.Key.Key_X) and cards:
            self.remove_card(cards[-1])
        elif key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_Minus) and cards:
            cards[-1].scale = clamp_scale(
                cards[-1].scale * (0.9 if key == Qt.Key.Key_Minus else 1.1)
            )
            self.update()
        else:
            super().keyPressEvent(event)

    # -- panels ------------------------------------------------------------------------------

    def fill_panels(self) -> None:
        t = self.main.t
        now = datetime.now()
        cpu, ram = stats()
        seen = [
            o.label_th.split("/")[0] for o in (self.found.objects if self.found else []) if o.stable
        ][:6]
        text = {
            "time": [now.strftime("%H:%M:%S"), now.strftime("%d/%m/%Y")],
            "pc": [f"CPU {cpu}", f"RAM {ram}"],
            "fairy": [t("holo_mood", mood=t("mood_" + str(self.main.feeling))), t("holo_here")],
            "seen": seen or [t("holo_nothing")],
        }
        for panel in self.panels:
            panel.lines = text.get(panel.key, [])
        self.refresh_windows()
        self.update()

    # -- drawing -----------------------------------------------------------------------------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor(2, 10, 18))
        left, top, width, height = self.picture_rect()
        live = self.image is not None and self.camera.state == "live"
        if live:
            painter.drawImage(QRectF(left, top, width, height), self.image)
            painter.fillRect(self.rect(), QColor(0, 70, 105, 120))  # The projection tint
        else:
            painter.setPen(QColor(CYAN))
            painter.drawText(
                self.rect(), int(Qt.AlignmentFlag.AlignCenter), self.main.t("ar_view_closed")
            )
        painter.drawPixmap(0, 0, self.static_layer())
        self.sweep_band(painter)
        if live and self.found is not None:
            self.things(painter, (left, top, width, height))
        self.reactor(painter)
        for panel in self.panels:
            self.card(painter, panel)
        self.cursor(painter)
        if self.note and time.monotonic() < self.note_until:
            self.caption(painter, self.note)

    def static_layer(self) -> QPixmap:
        """The scan lines and the dark edges never change, so they are drawn once per window size (270 lines a frame cost 33 ms)."""
        if self.layer is None or self.layer.size() != self.size():
            layer = QPixmap(self.size())
            layer.fill(Qt.GlobalColor.transparent)
            painter = QPainter(layer)
            painter.setPen(QPen(QColor(120, 230, 255, 16), 1))
            for y in range(0, self.height(), 4):
                painter.drawLine(0, y, self.width(), y)
            gradient = QRadialGradient(self.rect().center(), max(self.width(), self.height()) * 0.7)
            gradient.setColorAt(0.55, QColor(0, 0, 0, 0))
            gradient.setColorAt(1.0, QColor(0, 6, 12, 190))
            painter.fillRect(self.rect(), gradient)
            painter.end()
            self.layer = layer
        return self.layer

    def sweep_band(self, painter) -> None:
        if self.motion:
            y = ((time.monotonic() - self.started) * 140) % (self.height() + 120) - 60
            painter.fillRect(QRectF(0, y, self.width(), 60), QColor(120, 230, 255, 14))

    def tick(self, k: float = EASE) -> None:
        """One step of easing: cards, the pinch point and the hand's lines glide to where the newest picture put them."""
        for panel in self.panels:
            panel.ease(k)
        goal = self.hand_goal
        if len(self.hand_now) == len(goal) and all(
            len(a) == len(b) for a, b in zip(self.hand_now, goal, strict=True)
        ):
            self.hand_now = [
                [
                    tuple(u + (v - u) * k for u, v in zip(p, q, strict=False))
                    for p, q in zip(a, b, strict=False)
                ]
                for a, b in zip(self.hand_now, goal, strict=True)
            ]
        else:
            self.hand_now = [list(points) for points in goal]
        if self.pointer is None:
            self.pointer_now = None
        elif self.pointer_now is None:
            self.pointer_now = self.pointer
        else:
            self.pointer_now = tuple(
                a + (b - a) * k for a, b in zip(self.pointer_now, self.pointer, strict=True)
            )
        self.update()

    def things(self, painter, rect) -> None:
        mirrored = self.camera.mirror
        for points in self.hand_now:
            painter.setPen(QPen(QColor(150, 240, 255, 235), 2.4))
            for start, end in lines()["hand"]:
                painter.drawLine(
                    QPointF(*place(points[start], mirrored, *rect)),
                    QPointF(*place(points[end], mirrored, *rect)),
                )
            painter.setBrush(QColor(255, 255, 255, 230))
            painter.setPen(Qt.PenStyle.NoPen)
            for point in points:
                painter.drawEllipse(QPointF(*place(point, mirrored, *rect)), 3.2, 3.2)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        from .ar_view import anchor

        for info in self.found.objects:
            if not info.stable:
                continue
            box = anchor(info.box, mirrored, rect)
            Canvas.brackets(self, painter, box, False)
            Canvas.tag(
                self, painter, box, f"{info.label_th.split('/')[0]} {info.score * 100:.0f}%", False
            )

    def reactor(self, painter) -> None:
        """Fairy's eye inside slowly turning rings, top centre."""
        centre = QPointF(self.width() / 2, 74)
        turn = (time.monotonic() - self.started) * 40 if self.motion else 0.0
        for radius, span, speed, alpha in (
            (54, 80, 1.0, 220),
            (44, 120, -1.6, 170),
            (34, 60, 2.2, 130),
        ):
            painter.setPen(QPen(QColor(61, 224, 255, alpha), 2.2))
            box = QRectF(centre.x() - radius, centre.y() - radius, radius * 2, radius * 2)
            for k in range(3):
                painter.drawArc(box, int((turn * speed + k * 120) * 16), int(span * 16))
        painter.setBrush(QColor(4, 16, 28, 230))
        painter.setPen(QPen(CYAN, 1.5))
        painter.drawEllipse(centre, 26, 26)
        if not self.eye.isNull():
            image = self.eye.scaled(
                44,
                44,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter.drawPixmap(
                QPointF(centre.x() - image.width() / 2, centre.y() - image.height() / 2), image
            )
        painter.setBrush(Qt.BrushStyle.NoBrush)

    def window_card(self, painter, card: WindowCard) -> None:
        size = self.size_pair()
        box = card.rect(size, True)
        held = self.grabber.panel is card
        painter.setPen(QPen(QColor(61, 224, 255, 255 if held else 200), 2.2 if held else 1.4))
        painter.setBrush(QColor(4, 20, 34, 235))
        painter.drawRoundedRect(box, 10, 10)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        font = QFont(self.font())
        font.setPixelSize(max(11, round(13 * card.scale)))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(120, 235, 255))
        title = painter.fontMetrics().elidedText(
            card.title, Qt.TextElideMode.ElideRight, int(box.width() - 52)
        )
        painter.drawText(QPointF(box.left() + 12, box.top() + 22 * card.scale), title)
        cross = card.close_box(size, True)  # A small cross: a tap on it closes the card
        painter.setPen(QPen(QColor(255, 140, 140), 2.0))
        painter.drawLine(cross.topLeft() + QPointF(5, 5), cross.bottomRight() - QPointF(5, 5))
        painter.drawLine(cross.topRight() + QPointF(-5, 5), cross.bottomLeft() + QPointF(5, -5))
        content = card.content(size, True)
        if card.image is not None:
            painter.drawImage(content, card.image)
            painter.fillRect(content, QColor(0, 80, 120, 28))
        else:
            painter.setPen(QColor(200, 240, 250))
            painter.drawText(
                content, int(Qt.AlignmentFlag.AlignCenter), self.main.t("holo_win_loading")
            )
        if card.gone_since is not None:
            painter.fillRect(content, QColor(0, 10, 18, 190))
            painter.setPen(QColor(255, 190, 120))
            painter.drawText(
                content, int(Qt.AlignmentFlag.AlignCenter), self.main.t("holo_win_gone")
            )

    def card(self, painter, panel: Panel) -> None:
        if isinstance(panel, WindowCard):
            return self.window_card(painter, panel)
        box = panel.rect(self.size_pair(), True)
        held = self.grabber.panel is panel
        painter.setPen(QPen(QColor(61, 224, 255, 255 if held else 190), 2.0 if held else 1.3))
        painter.setBrush(QColor(6, 28, 44, 170 if not held else 210))
        painter.drawRoundedRect(box, 10, 10)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        title = QFont(self.font())
        title.setPixelSize(13)
        title.setBold(True)
        painter.setFont(title)
        painter.setPen(QColor(120, 235, 255))
        painter.drawText(
            box.adjusted(14, 8, -10, 0),
            int(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft),
            panel.title.upper(),
        )
        painter.setPen(QPen(QColor(61, 224, 255, 120), 1))
        painter.drawLine(
            QPointF(box.left() + 12, box.top() + 30), QPointF(box.right() - 12, box.top() + 30)
        )
        body = QFont(self.font())
        body.setPixelSize(16)
        painter.setFont(body)
        painter.setPen(QColor("#EAFBFF"))
        for n, text in enumerate(panel.lines[:5]):
            painter.drawText(QPointF(box.left() + 14, box.top() + 54 + n * 22), text)

    def caption(self, painter, text: str) -> None:
        font = QFont(self.font())
        font.setPixelSize(16)
        painter.setFont(font)
        box = painter.boundingRect(
            QRectF(0, 0, min(self.width() - 80, 760), 200), int(Qt.TextFlag.TextWordWrap), text
        )
        box = box.adjusted(-16, -9, 16, 9)
        box.moveTo((self.width() - box.width()) / 2, self.height() - box.height() - 28)
        painter.setPen(QPen(CYAN, 1.3))
        painter.setBrush(QColor(6, 28, 44, 225))
        painter.drawRoundedRect(box, 14, 14)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)

    def cursor(self, painter) -> None:
        if self.pointer_now is None:
            return
        pinched = self.grabber.panel is not None
        radius = 9 if pinched else 14
        painter.setPen(QPen(QColor(255, 255, 255, 240), 2.0))
        painter.setBrush(QColor(61, 224, 255, 120 if pinched else 0))
        painter.drawEllipse(QPointF(*self.pointer_now), radius, radius)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.motion:
            wobble = 2.0 * math.sin((time.monotonic() - self.started) * 8)
            painter.setPen(QPen(QColor(61, 224, 255, 150), 1.2))
            painter.drawEllipse(
                QPointF(*self.pointer_now), radius + 7 + wobble, radius + 7 + wobble
            )
