"""Fairy's own time on the closed Island: she watches the pointer and, now and then, plays one of the idle scenes.

Everything stops the moment there is something to tell or to do, the user types, or the pointer comes to the Island.
"""

from datetime import datetime
from math import hypot
from time import monotonic

from PySide6.QtCore import QElapsedTimer, QObject, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QPen

from .idle_acts import HEIGHT, PARADE, SCENES, WIDTH, Chase, Frame, Whims, play
from .island_view import INK, rim_brush

FOLLOW = 1.4  # Seconds she keeps looking at a pointer that stopped
ARRIVE, LEAVE = 0.12, 0.22  # Seconds from her everyday look into a scene, and back


class Stage(QObject):
    def __init__(self, island):
        super().__init__(island)
        self.island, self.main = island, island.main
        self.whims, self.chase = Whims(), Chase()
        self.name = ""  # The scene being played
        self.frame = None
        self.level = 0.0  # How much of it shows, 0 to 1
        self.leaving = self.asked_for = False
        self.origin = QPointF()  # The middle of the resting capsule, in the Island's window (set by `place`)
        self.parade = 0
        self.on, self.read_at = True, float("-inf")
        self.clock, self.t = QElapsedTimer(), 0.0
        self.poller = QTimer(self, interval=60)
        self.poller.timeout.connect(self.poll)
        self.ticker = QTimer(self, interval=16, timerType=Qt.TimerType.PreciseTimer)
        self.ticker.timeout.connect(self.advance)

    def free(self) -> bool:
        """The Island is closed and seen, has nothing to tell, and nobody is touching it."""
        island, main = self.island, self.main
        voice = getattr(getattr(main, "voice", None), "state", "off")
        return bool(
            main.motion_enabled
            and island.eye.allowed()
            and main.worker is None
            and island.state == "idle"
            and not island.expanded
            and island.phase <= 0
            and not (island.face_words or island.face_picture)
            and voice in ("off", "armed", "paused")
            and not island.cloud_hears()
            and island.press_at is None
            and not (island.drop_hint or island.drop_over)
            and island.glow.target == 0  # The pointer is not on it
        )

    def poll(self) -> None:
        now = monotonic()
        if now - self.read_at >= 2:
            self.read_at, self.on = now, self.island.pref("island_play", "1") == "1"
        if not self.free() or not (self.on or self.asked_for):
            self.leave()
            self.look_away()
            return
        cursor = QCursor.pos()
        dizzy = self.chase.step(now, cursor.x(), cursor.y())
        following = now - self.chase.moved < FOLLOW
        away = self.island.idle_seconds()
        if self.name:
            typing = away < 0.5 and not following
            woken = self.name in ("sleepy", "snooze") and away < 1
            if not self.asked_for and (woken or (typing and self.name != "welcome")):
                self.leave()
            return
        acts = self.island.eye.acts
        name = "dizzy" if dizzy else self.whims.choose(
            now, away, datetime.now().hour,
            acts.sleep_after if self.island.eye.acts_on else None,
            getattr(self.main, "feeling", "calm"),
        )  # fmt: skip
        if name:
            self.play(name)
        elif following:
            self.follow(cursor)
        else:
            self.look_away()

    # -- the pointer -----------------------------------------------------------------------------------

    def follow(self, cursor) -> None:
        island = self.island
        far = QPointF(cursor) - QPointF(island.pos()) - self.origin
        reach = hypot(far.x(), far.y()) + 26
        x, y = far.x() / reach, far.y() / reach
        island.eye.follow(1.15 * x, 1.15 * y)
        for spring, goal in ((island.lean_x, x), (island.lean_y, y)):
            if abs(goal - spring.target) > 0.04:
                island.spring_to(spring, goal)

    def look_away(self) -> None:
        self.island.eye.unfollow()
        self.island.spring_to(self.island.lean_x, 0)
        self.island.spring_to(self.island.lean_y, 0)

    # -- a scene ---------------------------------------------------------------------------------------

    def show_next(self) -> bool:
        """Play the next scene because the user asked to see one. False while the Island is needed for something else."""
        if not self.free():
            return False
        self.finish()
        self.play(PARADE[self.parade % len(PARADE)], asked_for=True)
        self.parade += 1
        return True

    def play(self, name: str, asked_for: bool = False) -> None:
        self.look_away()
        self.name, self.asked_for = name, asked_for
        self.t, self.level, self.leaving = 0.0, 0.0, False
        self.island.eye.staged = True
        self.clock.start()
        self.ticker.start()
        self.compute()

    def leave(self) -> None:
        self.leaving = bool(self.name)

    def advance(self) -> None:
        step = min(self.clock.restart() / 1000, 0.05)  # A busy moment slows her down; it never makes her jump
        self.t += step
        if self.t >= SCENES[self.name][0]:
            self.leaving = True
        self.level = max(0.0, min(1.0, self.level + (-step / LEAVE if self.leaving else step / ARRIVE)))
        if self.leaving and self.level <= 0:
            self.finish()
            return
        self.compute()
        self.island.place(self.island.phase)
        self.island.update()

    def compute(self) -> None:
        eye = self.island.eye
        rest = Frame.at_rest(eye.pose, max(0.75 * eye.lid.value, eye.body.lid))
        self.frame = play(self.name, self.t, rest).toward(rest, self.level)

    def finish(self) -> None:
        self.ticker.stop()
        if not self.name:
            return
        self.name, self.frame, self.level = "", None, 0.0
        self.leaving = self.asked_for = False
        self.island.eye.staged = False
        self.island.place(self.island.phase)
        self.island.update()

    def room(self) -> tuple[float, float, float, float]:
        """How much wider and taller the capsule is for the scene, and how far it moved."""
        if self.frame is None:
            return 0.0, 0.0, 0.0, 0.0
        return self.frame.w - WIDTH, self.frame.h - HEIGHT, self.frame.x, self.frame.y

    def eye_at(self) -> QPointF:
        """The middle of the eye: its place on the Island, or where the scene has it."""
        home = QRectF(self.island.eye.geometry()).center()
        if self.frame is None:
            return home
        return home + (self.origin - home) * self.level + QPointF(self.frame.eye_x, self.frame.eye_y)

    def paint(self, p, shape, rect) -> None:
        """What is behind her, herself, and what is before her, all inside the capsule."""
        f = self.frame
        if f is None:
            return
        eye, at = self.island.eye, self.eye_at()

        def props(draw):
            if draw is not None:
                p.save()
                p.setOpacity(self.level)
                p.translate(self.origin)
                draw(p)
                p.restore()

        p.save()
        p.setClipPath(shape)
        props(f.under)
        p.save()
        p.translate(at.x() - eye.width() / 2, at.y() - eye.height() / 2)
        eye.draw(p, eye.width(), eye.height(), f.pose(), f.body())
        p.restore()
        props(f.over)
        p.restore()
        if f.rim > 0.01:
            light = rim_brush(rect, QColor(INK.accent), QColor(INK.violet), f.rim, self.t * 195 % 360)
            p.setPen(QPen(light, 1.7))
            p.drawPath(shape)
