"""Controlling the mouse with a hand: the gesture state machine (no Qt, no Windows, so it can be tested with made-up hands).

Every picture the analyser finishes gives `HandController.update(hands, now)` the 21 landmarks of each hand (in the mirror
view, so moving the hand right moves the cursor right). It returns the mouse `Action`s for that moment; something else
(`mouse.py`, through its `InputCoordinator`) carries them out. The design follows what works for webcam mice in general (a
One-Euro filter on the cursor, an active zone, a cursor that freezes while a click is made, pinch distances measured in
hand sizes, gestures that must hold for a few moments, cooldowns), informed by the MIT-licensed project
https://github.com/Khansuhai/hand-gesture-control; the code here is Fairy's own.

Gestures (the mapping of the five at the end can be changed):
  index finger out, others folded    move the cursor
  thumb + index pinch, short         left click (a second one soon after is the second click of a double click)
  thumb + index pinch, held          press and hold: drag; letting go drops
  thumb + middle pinch               right click
  index + middle out, moving up/down scroll
  fist held                          pause        open palm held     resume
  two hands, index fingers apart     zoom (off by default)

Safety built into the logic: it starts paused; a held button is released the moment the hand is lost, the control is
paused, or it is stopped; the cursor never moves while a click is being made.
"""

from dataclasses import dataclass, field

from .geometry import Hysteresis, OneEuro, dist, fingers, hand_size

# The mapping of gestures to what they do. Only these choices are accepted for each.
MAPPING_CHOICES = {
    "pinch": ("left", "right", "none"),
    "pinch_middle": ("right", "left", "none"),
    "two_fingers": ("scroll", "none"),
    "fist": ("pause", "none"),
    "palm": ("resume", "none"),
    "two_hands": ("none", "zoom"),
    "move": ("any", "point"),
}
DEFAULT_MAPPING = {
    "pinch": "left",
    "pinch_middle": "right",
    "two_fingers": "scroll",
    "fist": "pause",
    "palm": "resume",
    "two_hands": "none",
    "move": "any",  # The cursor follows the index fingertip whenever a hand is seen (not only when pointing)
}

PINCH_ON, PINCH_OFF = (
    0.24,
    0.36,
)  # Fingertip gap in hand sizes (wider off than on, so it does not flicker)
HOLD_TO_DRAG = 0.35  # Seconds a pinch is held before it becomes a drag
DOUBLE_WINDOW = 0.45  # A second short pinch within this is the second click of a double click
DOUBLE_NEAR = 0.04  # ... and must be this close to the first (screen share)
FAST_MOVE = 0.9  # Screens a second: a pinch begun while the hand sweeps faster than this is not taken as a click
REGAIN_HOLD = 0.3  # Seconds after the hand comes back before it may click
EDGE = 0.05  # Share of the zone at each side that already counts as the edge of the screen
SPIKE = 0.3  # Screens: a single-picture jump this big waits for the next picture to confirm it
LOST_AFTER = 0.35  # Seconds without a hand before a held button is let go
PAUSE_HOLD = 0.5  # Seconds a fist is held to pause
RESUME_HOLD = 0.7  # Seconds an open palm is held to resume
POSTURE_HOLD = 0.1  # Seconds a hand shape must stay before it counts
RIGHT_COOLDOWN = 0.6
SCROLL_GAIN = 26.0  # Wheel notches for a hand movement of the whole picture height
ZOOM_STEP = (
    0.04  # Change of the distance between two hands (share of the picture) for one zoom step
)
ZOOM_COOLDOWN = 0.12


@dataclass(frozen=True)
class Action:
    kind: str  # move, down, up, click, right, scroll, zoom, pause, resume, lost
    x: float = 0.0  # Screen position, 0..1 of the screen
    y: float = 0.0
    amount: float = 0.0  # Wheel notches (scroll, zoom)
    count: int = 1  # click: 2 when it is the second of a double click


@dataclass
class ControlSettings:
    sensitivity: float = 1.0  # 1 maps the active zone to the screen; more moves the cursor further for the same hand move
    zone: tuple = (
        0.32,
        0.28,
        0.68,
        0.62,
    )  # The part of the picture (x0, y0, x1, y1) that covers the whole screen
    mapping: dict = field(default_factory=lambda: dict(DEFAULT_MAPPING))
    smooth: float = (
        0.5  # 0 follows the hand as quickly as possible .. 1 is the steadiest (more filtering)
    )

    def cutoff(self) -> float:
        """The cursor filter's calm-when-slow cutoff (Hz): 2.0 quick, 1.0 in the middle, 0.5 steady."""
        return 2.0 * 0.25 ** max(0.0, min(1.0, self.smooth))

    def dead_zone(self) -> float:
        """The share of the screen a trembling hand may move without the cursor following."""
        return 0.003 * 3.33 ** max(0.0, min(1.0, self.smooth))

    def glide(self) -> float:
        """Seconds the real cursor takes to catch up with the newest position."""
        return 0.01 * 5.0 ** max(0.0, min(1.0, self.smooth))

    pinch_ease: float = (
        1.0  # 0.7 strict (fingers must be closer) .. 1.4 easy (a looser pinch counts)
    )

    def action_for(self, gesture: str) -> str:
        chosen = self.mapping.get(gesture, DEFAULT_MAPPING[gesture])
        return chosen if chosen in MAPPING_CHOICES[gesture] else DEFAULT_MAPPING[gesture]


def posture(points) -> str:
    """What the hand's fingers say, without the thumb: "fist", "palm", "point", "two" or "other"."""
    shape = fingers(points)
    out = [shape[name] for name in ("index", "middle", "ring", "pinky")]
    if not any(out):
        return "fist"
    if all(out):
        return "palm"
    if out == [True, False, False, False]:
        return "point"
    if out == [True, True, False, False]:
        return "two"
    return "other"


class HandController:
    def __init__(self, settings: ControlSettings | None = None):
        self.settings = settings or ControlSettings()
        self.paused = True  # Always starts paused
        self.state = "paused"
        self.label = ""  # What the HUD says (Thai)
        self.cursor = (0.5, 0.5)
        self.tip = None  # The index fingertip in the picture, for the HUD
        self.held = False  # The left button is held down
        self.pinch_amount = 0.0  # 0 open .. 1 closed, for the HUD
        self.reset_tracking()

    # -- housekeeping ------------------------------------------------------------------------------------------

    def reset_tracking(self):
        cutoff = self.settings.cutoff()
        self.filter_x, self.filter_y = OneEuro(cutoff, 40.0), OneEuro(cutoff, 40.0)
        ease = max(0.5, min(1.6, self.settings.pinch_ease))
        self.pinch_index = Hysteresis(PINCH_ON * ease, PINCH_OFF * ease)
        self.pinch_middle = Hysteresis(PINCH_ON * ease, PINCH_OFF * ease)
        self.motion = []  # (time, fingertip on the screen) of the last moments, for the sweep check
        self.spike_seen = False
        self.followed = None  # Where the followed hand's index tip was, to keep to the same hand
        self.last_out = None  # The cursor position last handed out, for the dead zone
        self.settle_until = 0.0  # No clicking before this time (just after the hand came back)
        self.shape = "none"
        self.shape_since = 0.0
        self.pinch_since = None
        self.pinch_at = self.cursor
        self.trail = []  # (time, cursor) of the last moments, to find where the hand was aimed before it pinched
        self.last_click = None  # (time, position)
        self.last_right = -9.0
        self.last_seen = None
        self.scroll_from = None
        self.scroll_carry = 0.0
        self.zoom_from = None
        self.last_zoom = -9.0
        self.middle_down = False

    def release(self) -> list[Action]:
        """Let go of anything held. Used by every way of stopping."""
        out = []
        if self.held:
            out.append(Action("up", *self.cursor))
            self.held = False
        self.pinch_since = None
        self.middle_down = False
        return out

    def pause(self, now: float = 0.0) -> list[Action]:
        out = self.release()
        if not self.paused:
            out.append(Action("pause", *self.cursor))
        self.paused = True
        self.state = "paused"
        self.label = "หยุดชั่วคราว"
        self.reset_tracking()
        return out

    def resume(self) -> list[Action]:
        if not self.paused:
            return []
        self.paused = False
        self.state = "idle"
        self.label = "พร้อมควบคุม"
        self.reset_tracking()
        return [Action("resume", *self.cursor)]

    def stop(self) -> list[Action]:
        """Emergency or normal stop: release everything and go back to paused."""
        out = self.pause()
        self.label = ""
        self.tip = None
        return out

    # -- one picture ----------------------------------------------------------------------------------------------

    def raw_point(self, point):
        """The fingertip in the picture mapped through the active zone and sensitivity to the screen (0..1), unfiltered."""
        x0, y0, x1, y1 = self.settings.zone
        nx = (point[0] - x0) / max(1e-6, x1 - x0)
        ny = (point[1] - y0) / max(1e-6, y1 - y0)
        gain = max(0.3, min(3.0, self.settings.sensitivity))
        nx, ny = 0.5 + (nx - 0.5) * gain, 0.5 + (ny - 0.5) * gain
        # The outer 5 % of the zone is the screen's edge: reaching a corner needs less reach.
        nx, ny = (nx - EDGE) / (1 - 2 * EDGE), (ny - EDGE) / (1 - 2 * EDGE)
        return max(0.0, min(1.0, nx)), max(0.0, min(1.0, ny))

    def screen_point(self, point, now: float):
        """The fingertip in the picture to a smoothed cursor position on the screen (0..1)."""
        nx, ny = self.raw_point(point)
        # One picture that jumps far from where the cursor was, and is not confirmed by the next, is a detection slip.
        if self.last_out is not None and self.filter_x.value is not None:
            jump = dist((nx, ny), (self.filter_x.value, self.filter_y.value))
            if jump > SPIKE and not self.spike_seen:
                self.spike_seen = True
                return self.last_out
        self.spike_seen = False
        point = (self.filter_x(nx, now), self.filter_y(ny, now))
        if self.last_out is not None and dist(point, self.last_out) < self.settings.dead_zone():
            point = self.last_out  # Only trembling: the cursor stays
        else:
            self.last_out = point
        self.trail = [t for t in self.trail if now - t[0] < 0.4] + [(now, point)]
        return point

    def pick(self, hands):
        """The hand to follow: the one nearest to where the followed hand just was (the left/right label can flip
        between pictures), else the right hand when seen, else the first."""
        if not hands:
            return None
        if self.followed is not None and len(hands) > 1:
            return min(hands, key=lambda h: dist(h.points[8], self.followed))
        right = [h for h in hands if getattr(h, "label", "") == "Right"]
        return (right or list(hands))[0]

    def update(self, hands, now: float) -> list[Action]:
        hand = self.pick(hands)
        if hand is None:
            return self.no_hand(now)
        if self.state == "lost":
            self.state, self.label = "idle", "พร้อมควบคุม"
            self.settle_until = (
                now + REGAIN_HOLD
            )  # A hand that just came back may not click at once
        self.last_seen = now
        points = hand.points
        kind = posture(points)
        if kind != self.shape:
            self.shape, self.shape_since = kind, now
        held_for = now - self.shape_since
        self.tip = points[8]
        self.followed = points[8]
        self.motion = [m for m in self.motion if now - m[0] <= 0.3] + [
            (
                now,
                self.raw_point(points[9]),
            )  # The palm: a pinch moves the fingertip but not the palm
        ]
        if self.paused:
            return self.while_paused(kind, held_for)
        out = self.maybe_pause(kind, held_for)
        if out:
            return out
        if len(hands) >= 2 and self.settings.action_for("two_hands") == "zoom":
            return self.zoom(hands, now)  # Two hands zooming: the cursor stays where it is
        return self.use_hand(points, kind, held_for, now)

    def no_hand(self, now: float) -> list[Action]:
        if self.last_seen is None or now - self.last_seen < LOST_AFTER:
            return []
        out = self.release()
        if self.state not in ("paused", "lost"):
            self.state = "lost"
            self.label = "ไม่เห็นมือ"
            out.append(Action("lost", *self.cursor))
        self.tip = None
        self.reset_tracking()
        self.last_seen = None if self.state == "paused" else now
        return out

    def while_paused(self, kind, held_for) -> list[Action]:
        self.label = (
            "หยุดชั่วคราว: แบมือค้างไว้เพื่อเริ่ม"
            if self.settings.action_for("palm") == "resume"
            else "หยุดชั่วคราว"
        )
        if (
            kind == "palm"
            and held_for >= RESUME_HOLD
            and self.settings.action_for("palm") == "resume"
        ):
            return self.resume()
        return []

    def maybe_pause(self, kind, held_for) -> list[Action]:
        if (
            kind == "fist"
            and held_for >= PAUSE_HOLD
            and self.settings.action_for("fist") == "pause"
        ):
            return self.pause()
        return []

    def zoom(self, hands, now: float) -> list[Action]:
        a, b = hands[0].points[8], hands[1].points[8]
        gap = dist(a, b)
        if self.zoom_from is None:
            self.zoom_from = gap
            return []
        change = gap - self.zoom_from
        if abs(change) >= ZOOM_STEP and now - self.last_zoom >= ZOOM_COOLDOWN:
            self.zoom_from, self.last_zoom = gap, now
            self.state, self.label = "zoom", "ซูม"
            return [Action("zoom", *self.cursor, amount=1.0 if change > 0 else -1.0)]
        return []

    def use_hand(self, points, kind, held_for, now) -> list[Action]:
        out: list[Action] = []
        size = hand_size(points)
        ratio_index = dist(points[4], points[8]) / size
        ratio_middle = dist(points[4], points[12]) / size
        ease = max(0.5, min(1.6, self.settings.pinch_ease))
        # A curled finger rests near the thumb by nature: a fist is never a pinch, and the middle finger
        # must be out to count as a right-click pinch.
        pinching = (
            self.pinch_index.update(ratio_index if kind != "fist" else 9.0)
            and self.settings.action_for("pinch") != "none"
        )
        middle = (
            self.pinch_middle.update(ratio_middle if fingers(points)["middle"] else 9.0)
            and not pinching
        )
        self.pinch_amount = max(
            0.0, min(1.0, (PINCH_OFF * ease - ratio_index) / (PINCH_OFF * ease - 0.1))
        )
        # A pinch begun while the hand is just regaining or sweeping across is not a click.
        if pinching and not self.held and (now < self.settle_until or self.sweeping(now)):
            pinching = False
            self.pinch_since = None  # Not a click: dropped without one
        # Pinch (left button): short is a click, held is a drag.
        if pinching:
            out += self.pinching(points, now)
            return out
        out += self.unpinch(now)
        if middle and self.settings.action_for("pinch_middle") != "none":
            if not self.middle_down and now - self.last_right >= RIGHT_COOLDOWN:
                self.middle_down = True
                self.last_right = now
                self.state, self.label = "right", "คลิกขวา"
                button = self.settings.action_for("pinch_middle")
                out.append(Action("right" if button == "right" else "click", *self.cursor))
            return out
        self.middle_down = False
        if (
            kind == "two"
            and held_for >= POSTURE_HOLD
            and self.settings.action_for("two_fingers") == "scroll"
        ):
            out += self.scrolling(points, now)
            return out
        self.scroll_from = None
        self.zoom_from = None
        follows = self.settings.action_for("move") == "any"
        # A fist is the pause and two fingers the scroll; any other hand shape follows when "any" is chosen.
        if kind == "point" or self.state == "drag" or (follows and kind in ("other", "palm")):
            x, y = self.screen_point(points[8], now)
            self.cursor = (x, y)
            self.state, self.label = "point", "ชี้" if kind == "point" else "ตามมือ"
            out.append(Action("move", x, y))
        elif kind == "two":
            pass  # Waiting to see whether it becomes a scroll
        elif kind == "fist":
            self.state, self.label = "idle", "กำมือค้างไว้เพื่อหยุด"
        elif kind == "palm":
            self.state, self.label = "idle", "พร้อมควบคุม"
        return out

    def pinching(self, points, now: float) -> list[Action]:
        out = []
        if self.pinch_since is None:
            # The pinch just began: freeze the cursor where it was aimed, so the click lands there.
            self.pinch_since, self.pinch_at = now, self.aimed(now)
            self.state, self.label = "pinch", "จีบ"
            return out
        if self.held:
            x, y = self.screen_point(points[8], now)
            self.cursor = (x, y)
            self.state, self.label = "drag", "ลาก"
            out.append(Action("move", x, y))
        elif now - self.pinch_since >= HOLD_TO_DRAG and self.settings.action_for("pinch") == "left":
            self.held = True
            self.filter_x.value = self.filter_y.value = (
                None  # Follow the fingertip freshly from here
            )
            out.append(Action("down", *self.pinch_at))
            self.state, self.label = "drag", "จับลาก"
        return out

    def sweeping(self, now: float) -> bool:
        """The cursor has been travelling fast in the last moments."""
        recent = [(t, p) for t, p in self.motion if now - t <= 0.15]
        if len(recent) < 2:
            return False
        (t0, a), (t1, b) = recent[0], recent[-1]
        return t1 > t0 and dist(a, b) / (t1 - t0) > FAST_MOVE

    def aimed(self, now: float):
        """Where the cursor was a moment before the pinch (reaching for the thumb moves the fingertip a little)."""
        earlier = [position for stamp, position in self.trail if now - stamp >= 0.12]
        return earlier[-1] if earlier else self.cursor

    def unpinch(self, now: float) -> list[Action]:
        out = []
        if self.pinch_since is None:
            return out
        began, self.pinch_since = self.pinch_since, None
        if self.held:
            self.held = False
            out.append(Action("up", *self.cursor))
            self.state, self.label = "idle", "วาง"
        elif now - began < HOLD_TO_DRAG:
            second = (
                self.last_click is not None
                and now - self.last_click[0] <= DOUBLE_WINDOW
                and dist(self.last_click[1], self.pinch_at) <= DOUBLE_NEAR
            )
            button = self.settings.action_for("pinch")
            kind = "click" if button == "left" else "right"
            out.append(Action(kind, *self.pinch_at, count=2 if second else 1))
            self.last_click = None if second else (now, self.pinch_at)
            self.state, self.label = "click", "ดับเบิลคลิก" if second else "คลิก"
        return out

    def scrolling(self, points, now: float) -> list[Action]:
        height = (points[8][1] + points[12][1]) / 2
        self.state, self.label = "scroll", "เลื่อน"
        if self.scroll_from is None:
            self.scroll_from = height
            return []
        moved = (self.scroll_from - height) * SCROLL_GAIN * max(0.3, self.settings.sensitivity)
        self.scroll_from = height
        self.scroll_carry += moved
        whole = int(self.scroll_carry)
        if whole == 0:
            return []
        self.scroll_carry -= whole
        return [Action("scroll", *self.cursor, amount=float(whole))]
