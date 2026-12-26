"""The floating eye: Fairy's eye on its own small window that drifts around the screen (no gravity), can be
dragged and thrown, sleeps when she does, and steps aside while another program fills the screen.

The movement itself is in orb_physics.py. It is off until "orb" is switched on in Settings.
"""

from time import monotonic

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QRegion
from PySide6.QtWidgets import QMenu, QWidget

from . import effects
from .eye_motion import AnimatedEye
from .fullscreen import full_screen_app
from .orb_physics import OrbBody

SIZE = 96
SAMPLE_WINDOW = 0.08  # Seconds of pointer movement that decide how hard she is thrown
MOST_THROW = 3000.0
SLEEP_SLOWER = 0.4  # Her drift while she sleeps, as a share of the usual


class Orb(QWidget):
    def __init__(self, main, *, clock=monotonic, covered=None):
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.main, self.clock = main, clock
        self.covered = covered or self.other_app_fills_screen
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(SIZE, SIZE)
        self.setMask(QRegion(0, 0, SIZE, SIZE, QRegion.RegionType.Ellipse))  # Everything else is click-through
        self.eye = AnimatedEye(self, main)
        self.eye.setGeometry(0, 0, SIZE, SIZE)
        self.home = QGuiApplication.primaryScreen()
        area = self.area_rect()
        self.body = OrbBody(area[2] - 160, area[3] - 160, SIZE)
        self.last = clock()
        self.samples: list[tuple[float, QPoint]] = []
        self.grab_offset = QPoint()
        self.frames = QTimer(self, timerType=Qt.TimerType.PreciseTimer)
        self.frames.timeout.connect(self.tick)
        self.watch = QTimer(self, interval=1000)  # Setting, full-screen apps and screens, once a second
        self.watch.timeout.connect(self.refresh)
        self.watch.start()
        self.place()

    def other_app_fills_screen(self) -> bool:
        own = (int(self.main.winId()), int(self.winId()))
        return full_screen_app(int(self.winId()), own)

    def area_rect(self) -> tuple[int, int, int, int]:
        r = self.home.availableGeometry()
        return r.left(), r.top(), r.left() + r.width(), r.top() + r.height()

    def wanted(self) -> bool:
        try:
            on = self.main.store.preference("orb", "0") == "1"
        except Exception:  # noqa: BLE001 (a closing store only means "not now")
            return False
        return on and self.main.motion_enabled and not self.covered()

    def refresh(self) -> None:
        if self.home not in QGuiApplication.screens():  # Her screen was unplugged
            self.home = QGuiApplication.primaryScreen()
            area = self.area_rect()
            self.body.x, self.body.y = (area[0] + area[2]) / 2, (area[1] + area[3]) / 2
            self.place()
        if self.wanted():
            if not self.isVisible():
                self.last = self.clock()
                self.show()
            interval = 16 if getattr(self.main, "quality", "") == "Premium" else 33
            if self.frames.interval() != interval or not self.frames.isActive():
                self.frames.start(interval)
        elif self.isVisible():
            self.hide()
            self.frames.stop()

    def tick(self) -> None:
        now = self.clock()
        dt = max(0.0, min(0.1, now - self.last))
        self.last = now
        asleep = self.eye.acts.state == "asleep"
        self.body.cruise = 40.0 * (SLEEP_SLOWER if asleep else 1.0)
        if not self.body.held:
            self.body.step(dt, self.area_rect())
            self.place()

    def place(self) -> None:
        target = QPoint(round(self.body.x - SIZE / 2), round(self.body.y - SIZE / 2))
        if target != self.pos():
            self.move(target)

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        here = event.globalPosition().toPoint()
        self.body.held = True
        self.body.throw(0, 0)
        self.grab_offset = here - QPoint(round(self.body.x), round(self.body.y))
        self.samples = [(self.clock(), here)]
        self.eye.react("press")

    def mouseMoveEvent(self, event) -> None:
        if not self.body.held:
            return
        here = event.globalPosition().toPoint()
        now = self.clock()
        self.samples = [s for s in self.samples if now - s[0] <= 0.2] + [(now, here)]
        left, top, right, bottom = self.area_rect()
        half = SIZE / 2
        self.body.x = min(max(here.x() - self.grab_offset.x(), left + half), right - half)
        self.body.y = min(max(here.y() - self.grab_offset.y(), top + half), bottom - half)
        self.place()

    def mouseReleaseEvent(self, event) -> None:
        if not self.body.held:
            return
        self.body.held = False
        now = self.clock()
        recent = [s for s in self.samples if now - s[0] <= SAMPLE_WINDOW + 1e-9]
        if len(recent) >= 2 and recent[-1][0] - recent[0][0] > 0.01:
            span = recent[-1][0] - recent[0][0]
            vx = (recent[-1][1].x() - recent[0][1].x()) / span
            vy = (recent[-1][1].y() - recent[0][1].y()) / span
            scale = min(1.0, MOST_THROW / max(1.0, (vx * vx + vy * vy) ** 0.5))
            self.body.throw(vx * scale, vy * scale)
            effects.play("close")
            self.eye.acts.poke("toss", self.eye.life_clock.elapsed() / 1000)
        self.last = now

    def menu(self) -> QMenu:
        """Right-click: open Fairy, or her room."""
        menu = QMenu(self)
        menu.addAction(self.main.t("tray_open")).triggered.connect(self.open_fairy)
        menu.addAction(self.main.t("workroom")).triggered.connect(self.main.open_workroom)
        return menu

    def contextMenuEvent(self, event) -> None:
        self.menu().exec(event.globalPos())

    def open_fairy(self) -> None:
        self.main.showNormal()
        self.main.keep_on_screen()
        self.main.raise_()
        self.main.activateWindow()

    def mouseDoubleClickEvent(self, event) -> None:
        self.open_fairy()

    def shutdown(self) -> None:
        self.watch.stop()
        self.frames.stop()
        self.close()
