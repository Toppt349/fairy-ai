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
from math import copysign
from math import dist as landmark_dist

from .geometry import Hysteresis, OneEuro, dist, finger_out, fingers, hand_size, pinch_ratio

# The mapping of gestures to what they do. Only these choices are accepted for each.
AIM_TIPS = {"thumb": 4, "index": 8, "middle": 12, "ring": 16, "pinky": 20}
AIM_POINTS_TH = {
    "index": "ปลายนิ้วชี้",
    "middle": "ปลายนิ้วกลาง",
    "ring": "ปลายนิ้วนาง",
    "pinky": "ปลายนิ้วก้อย",
    "thumb": "ปลายนิ้วโป้ง",
    "palm": "กลางฝ่ามือ",
}
MAPPING_CHOICES = {
    "left_click": ("pinch", "pinky", "dwell", "offhand", "bend"),
    "aim_point": tuple(AIM_POINTS_TH),
    "pinch": ("left", "right", "none"),
    "pinch_middle": ("right", "ring_right", "left", "none"),
    "two_fingers": ("scroll", "side_swipe", "none"),
    "fist": ("pause", "none"),
    "palm": ("resume", "none"),
    "two_hands": ("none", "zoom"),
    "move": ("any", "point"),
    "drag": ("on", "fist", "off"),
}
DEFAULT_MAPPING = {
    "left_click": "pinch",
    "aim_point": "index",
    "pinch": "left",
    "pinch_middle": "right",
    "two_fingers": "scroll",
    "fist": "pause",
    "palm": "resume",
    "two_hands": "none",
    "drag": "on",  # Holding the pinch presses and drags (its own switch, apart from the click)
    "move": "any",  # The cursor follows the index fingertip whenever a hand is seen (not only when pointing)
}

PINCH_ON, PINCH_OFF = (
    0.24,
    0.36,
)  # Fingertip gap in hand sizes (wider off than on, so it does not flicker)
HOLD_TO_DRAG = 0.35  # Seconds a pinch is held before it becomes a drag
FIST_TO_DRAG = 0.28
DRAG_RELEASE_CONFIRM = 0.105  # One blurry frame must not let go of a drag
DRAG_RELABEL_NEAR = 0.08  # Accept a handedness flip only near the same palm
DOUBLE_WINDOW = 0.45  # A second short pinch within this is the second click of a double click
DOUBLE_NEAR = 0.04  # ... and must be this close to the first (screen share)
FAST_MOVE = 0.9  # Screens a second: a pinch begun while the hand sweeps faster than this is not taken as a click
REGAIN_HOLD = 0.3  # Seconds after the hand comes back before it may click
EDGE = 0.05  # Share of the zone at each side that already counts as the edge of the screen
SPIKE = 0.3  # Screens: a single-picture jump this big waits for the next picture to confirm it
LONG_CLICK = 1.5  # With dragging off, a pinch held up to this long is still one click
LOST_AFTER = 0.35  # Seconds without a hand before a held button is let go
PAUSE_HOLD = 0.5  # Seconds a fist is held to pause
RESUME_HOLD = 0.7  # Seconds an open palm is held to resume
POSTURE_HOLD = 0.1  # Seconds a hand shape must stay before it counts
RIGHT_COOLDOWN = 0.6
CURLED_SECONDARY_LIMIT = 0.12
SCROLL_GAIN = 44.0  # Base wheel gain per picture height
SCROLL_DEAD_ZONE = 0.012  # Ignore small vertical palm movement
SWIPE_EDGE_ON = 0.38  # Projected palm width relative to its length
SWIPE_DISTANCE = 0.052  # Share of the camera picture height
SWIPE_WINDOW = 0.30
SWIPE_REST = 0.18
SWIPE_NOTCHES = 3
SIDE_SWIPE_TH = "หันฝ่ามือด้านข้าง แล้วปัดขึ้นหรือลง"
ZOOM_STEP = (
    0.04  # Change of the distance between two hands (share of the picture) for one zoom step
)
ZOOM_COOLDOWN = 0.12
ALT_PINCH_HOLD = 0.06
ALT_FRAME_GAP = 0.22
DWELL_HOLD = 0.75
DWELL_RADIUS = 0.022
DWELL_REARM = 0.030
DWELL_RAW_LIMIT = 0.065
DWELL_DOUBLE_TH = "ชี้เล็งแล้วแตะโป้งกับนิ้วก้อยก่อนตัวนับครบเพื่อดับเบิลคลิก"
BEND_MIN, BEND_MAX = 0.05, 0.42

CLICK_MODES_TH = {
    "pinch": "จีบโป้งกับชี้สั้น ๆ",
    "pinky": "โป้งแตะนิ้วก้อย",
    "dwell": "ชี้ค้างเหนือเป้าหมาย",
    "offhand": "มือหนึ่งเล็ง อีกมือจีบ",
    "bend": "ชี้แล้วงอนิ้วชี้ลง",
}
CLICK_GUIDE_TH = {
    "pinky": "ชี้ไว้ แล้วแตะปลายนิ้วโป้งกับปลายนิ้วก้อย",
    "dwell": "ชี้ค้างเหนือเป้าหมายให้ครบ 0.75 วินาที ขยับไปเป้าหมายใหม่เพื่อคลิกอีกครั้ง",
    "offhand": "ชี้เล็งด้วยมือหนึ่ง แล้วเริ่มจากแยกนิ้วโป้งกับนิ้วชี้ของอีกมือก่อนจีบ",
    "bend": "ชี้ค้างสักครู่ งอนิ้วชี้ลงสั้น ๆ แล้วชี้กลับเพื่อคลิก",
}


@dataclass(frozen=True)
class Action:
    kind: str  # move, down, up, click, double_click, right, scroll, zoom, pause, resume, lost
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


def gesture_landmarks(hand):
    return getattr(hand, "world_points", ()) or hand.points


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
        self.tip = None  # The selected aim point in the picture
        self.held = False  # The left button is held down
        self.pinch_amount = 0.0  # 0 open .. 1 closed, for the HUD
        self.active_hand = None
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
        self.followed = None  # Palm position used to keep following the same hand
        self.followed_label = ""
        self.drag_label = ""
        self.drag_release_since = None
        self.fist_since = None
        self.fist_offset = None
        self.aim_palm = None
        self.aim_label = ""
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
        self.reset_swipe()
        self.zoom_from = None
        self.last_zoom = -9.0
        self.middle_down = False
        self.alt_pinch = Hysteresis(PINCH_ON * ease, PINCH_OFF * ease)
        self.reset_click_gesture()
        self.dwell_clicked = None
        self.dwell_focus = None

    def reset_click_gesture(self):
        self.reset_alt_pinch()
        self.dwell_at = None
        self.bend_ready = None
        self.bend_started = None

    def reset_alt_pinch(self):
        self.alt_pinch.state = False
        self.alt_armed = False
        self.alt_started = None
        self.alt_target = self.cursor

    def reset_swipe(self):
        self.swipe_origin = None
        self.swipe_rest = None
        self.swipe_pending = 0

    def release(self) -> list[Action]:
        """Let go of anything held. Used by every way of stopping."""
        out = []
        if self.held:
            out.append(Action("up", *self.cursor))
            self.held = False
        self.pinch_since = None
        self.middle_down = False
        self.drag_release_since = None
        self.fist_since = None
        self.fist_offset = None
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

    def mapped_point(self, point):
        """The fingertip in the picture mapped through the active zone and sensitivity to the screen (0..1), unfiltered."""
        x0, y0, x1, y1 = self.settings.zone
        nx = (point[0] - x0) / max(1e-6, x1 - x0)
        ny = (point[1] - y0) / max(1e-6, y1 - y0)
        gain = max(0.3, min(3.0, self.settings.sensitivity))
        nx, ny = 0.5 + (nx - 0.5) * gain, 0.5 + (ny - 0.5) * gain
        # The outer 5 % of the zone is the screen's edge: reaching a corner needs less reach.
        nx, ny = (nx - EDGE) / (1 - 2 * EDGE), (ny - EDGE) / (1 - 2 * EDGE)
        return nx, ny

    def raw_point(self, point, offset=(0.0, 0.0)):
        nx, ny = self.mapped_point(point)
        return max(0.0, min(1.0, nx + offset[0])), max(0.0, min(1.0, ny + offset[1]))

    def aim_point(self, points) -> tuple[float, float]:
        target = self.settings.action_for("aim_point")
        if target == "palm":
            return tuple((wrist + middle) / 2 for wrist, middle in zip(points[0], points[9]))
        return points[AIM_TIPS[target]]

    def aim_posture(self, points, kind) -> bool:
        target = self.settings.action_for("aim_point")
        if target == "palm":
            shape = fingers(points)
            return sum(shape[name] for name in ("index", "middle", "ring", "pinky")) >= 3
        if target == "thumb" and kind == "fist":
            return finger_out(points, target)
        return kind in ("point", "other") and finger_out(points, target)

    def screen_point(self, point, now: float, offset=(0.0, 0.0)):
        """The fingertip in the picture to a smoothed cursor position on the screen (0..1)."""
        nx, ny = self.raw_point(point, offset)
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
        if self.held and self.drag_label:
            matches = [candidate for candidate in hands if candidate.label == self.drag_label]
            nearest = min(
                matches or hands, key=lambda candidate: dist(candidate.points[9], self.followed)
            )
            if matches or (
                dist(nearest.points[9], self.followed) < DRAG_RELABEL_NEAR
                and pinch_ratio(gesture_landmarks(nearest)) < self.pinch_index.off
            ):
                return nearest
            return None
        if self.followed is not None and len(hands) > 1:
            return min(hands, key=lambda h: dist(h.points[9], self.followed))
        right = [h for h in hands if getattr(h, "label", "") == "Right"]
        return (right or list(hands))[0]

    def update(self, hands, now: float) -> list[Action]:
        self.active_hand = None
        mode = self.settings.action_for("left_click")
        hand = self.pick(hands)
        if hand is None:
            return self.no_hand(now)
        if mode != "pinch" and self.last_seen is not None and now - self.last_seen > ALT_FRAME_GAP:
            self.reset_click_gesture()
            self.shape = "none"
        if mode == "offhand" and len(hands) >= 2 and not self.held:
            # Lock the aiming hand by palm position, which is steadier than a fingertip during a pinch.
            if self.aim_palm is not None:
                hand = min(hands, key=lambda candidate: dist(candidate.points[9], self.aim_palm))
            elif not self.paused:
                hand = next(
                    (
                        candidate
                        for candidate in hands
                        if self.aim_posture(
                            gesture_landmarks(candidate), posture(gesture_landmarks(candidate))
                        )
                    ),
                    hand,
                )
        elif mode == "offhand" and not self.held:
            self.reset_click_gesture()
            if (
                self.aim_palm is not None
                and hand.label != self.aim_label
                and dist(hand.points[9], self.aim_palm) > 0.15
            ):
                return self.no_hand(now)
        self.active_hand = hand
        pose = gesture_landmarks(hand)
        kind = posture(pose)
        if mode == "offhand" and (self.aim_palm is not None or self.aim_posture(pose, kind)):
            self.aim_palm = hand.points[9]
            self.aim_label = hand.label
        if self.state == "lost":
            self.state, self.label = "idle", "พร้อมควบคุม"
            self.settle_until = (
                now + REGAIN_HOLD
            )  # A hand that just came back may not click at once
        self.last_seen = now
        points = hand.points
        if kind != self.shape:
            self.shape, self.shape_since = kind, now
        held_for = now - self.shape_since
        self.tip = self.aim_point(points)
        self.followed = points[9]
        self.followed_label = hand.label
        self.motion = [m for m in self.motion if now - m[0] <= 0.3] + [
            (
                now,
                self.raw_point(points[9]),
            )  # The palm: a pinch moves the fingertip but not the palm
        ]
        if self.paused:
            return self.while_paused(kind, held_for)
        if self.settings.action_for("drag") == "fist":
            drag = self.fist_drag(points, pose, kind, now)
            if drag is not None:
                return drag
        thumb_aiming = kind == "fist" and self.aim_posture(pose, kind)
        out = (
            [] if thumb_aiming or self.pinch_since is not None else self.maybe_pause(kind, held_for)
        )
        if out:
            return out
        if self.settings.action_for("two_fingers") == "side_swipe":
            if not self.held and self.pinch_since is None and self.palm_edge_on(points, pose, kind):
                self.reset_click_gesture()
                self.dwell_focus = None
                self.zoom_from = None
                return self.swipe_scroll(points, now)
            self.reset_swipe()
        if mode == "offhand" and len(hands) >= 2 and not self.held and self.pinch_since is None:
            other = next(candidate for candidate in hands if candidate is not hand)
            if self.aim_posture(pose, kind) and pinch_ratio(pose) >= self.pinch_index.off:
                click = self.confirm_pinch(pinch_ratio(gesture_landmarks(other)), now, self.cursor)
                if click is not None:
                    return click
            else:
                self.reset_click_gesture()
        if (
            mode == "pinch"
            and len(hands) >= 2
            and self.settings.action_for("two_hands") == "zoom"
            and self.pinch_since is None
            and not self.held
            and all(
                posture(gesture_landmarks(candidate)) == "point"
                and pinch_ratio(gesture_landmarks(candidate)) >= self.pinch_index.off
                for candidate in hands
            )
        ):
            self.reset_click_gesture()
            return self.zoom(hands, now)  # Two hands zooming: the cursor stays where it is
        return self.use_hand(points, pose, kind, held_for, now)

    def no_hand(self, now: float) -> list[Action]:
        # A short detection gap can interrupt a pinch or dwell without counting as a click.
        if self.last_seen is None or now - self.last_seen > ALT_FRAME_GAP:
            self.reset_click_gesture()
            if not self.held:
                self.pinch_since = None
        self.bend_ready = self.bend_started = None
        self.fist_since = None
        self.shape = "none"
        self.scroll_from = None
        self.reset_swipe()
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
            else "พักอยู่ กดเริ่มต่อ"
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
            and self.settings.action_for("drag") != "fist"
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
            self.last_click = None
            self.zoom_from, self.last_zoom = gap, now
            self.state, self.label = "zoom", "ซูม"
            return [Action("zoom", *self.cursor, amount=1.0 if change > 0 else -1.0)]
        return []

    def secondary_gap(self, points, size, ratio_index) -> float:
        ratio_middle = landmark_dist(points[4], points[12]) / size
        button = self.settings.action_for("pinch_middle")
        if button == "none":
            return 9.0
        if button == "ring_right":
            finger = "ring"
            contact = landmark_dist(points[4], points[16]) / size
            adjacent = min(ratio_middle, landmark_dist(points[4], points[20]) / size)
        else:
            finger = "middle"
            contact = ratio_middle
            adjacent = landmark_dist(points[4], points[16]) / size
        if contact < ratio_index and (finger == "middle" or contact < adjacent):
            if finger_out(points, finger):
                return contact
            if contact <= CURLED_SECONDARY_LIMIT and contact < 0.8 * adjacent:
                # A relaxed thumb naturally lies near other folded fingers.
                return 2.1 * contact
        return 9.0

    def use_hand(self, points, pose, kind, held_for, now) -> list[Action]:
        out: list[Action] = []
        size = hand_size(pose)
        ratio_index = landmark_dist(pose[4], pose[8]) / size
        ratio_middle = landmark_dist(pose[4], pose[12]) / size
        ease = max(0.5, min(1.6, self.settings.pinch_ease))
        target = self.settings.action_for("aim_point")
        button = self.settings.action_for("pinch_middle")
        secondary = self.pinch_middle.update(self.secondary_gap(pose, size, ratio_index))
        if secondary and button != "none" and not self.held:
            self.pinch_index.state = False
            self.pinch_since = None
            self.reset_click_gesture()
            if (
                not self.middle_down
                and now >= self.settle_until
                and now - self.last_right >= RIGHT_COOLDOWN
            ):
                self.middle_down = True
                self.last_right = now
                self.last_click = None
                if button == "left":
                    return self.left_click(self.aimed(now))
                self.cursor = self.aimed(now)
                self.state, self.label = "right", "คลิกขวา"
                return [Action("right", *self.cursor)]
            return []
        self.middle_down = False
        # Curled fingers lie close to the thumb even while open. Require closer, clearly index contact.
        if not finger_out(pose, "index"):
            ratio_index = ratio_index * 1.30 if ratio_index < ratio_middle else 9.0
        pinching = self.pinch_index.update(ratio_index) and (
            self.pinch_button() != "none" or self.drag_on()
        )
        self.pinch_amount = max(
            0.0, min(1.0, (PINCH_OFF * ease - ratio_index) / (PINCH_OFF * ease - 0.1))
        )
        # A pinch begun while the hand is just regaining or sweeping across is not a click.
        if pinching and not self.held and (now < self.settle_until or self.sweeping(now)):
            pinching = False
            self.pinch_since = None  # Not a click: dropped without one
        if self.held and not pinching:
            if self.drag_release_since is None:
                self.drag_release_since = now
            if now - self.drag_release_since < DRAG_RELEASE_CONFIRM:
                return []
        self.drag_release_since = None
        # Pinch (left button): short is a click, held is a drag.
        if pinching:
            self.reset_click_gesture()
            out += self.pinching(points, now)
            return out
        out += self.unpinch(now)
        if kind != "two":
            self.scroll_from = None
            self.scroll_carry = 0.0
        click = self.alternative_click(points, pose, kind, held_for, now)
        if click is not None:
            return out + click
        if (
            kind == "two"
            and held_for >= POSTURE_HOLD
            and self.settings.action_for("two_fingers") == "scroll"
        ):
            out += self.scrolling(points)
            return out
        self.zoom_from = None
        follows = self.settings.action_for("move") == "any"
        # A fist is the pause and two fingers the scroll; any other hand shape follows when "any" is chosen.
        aiming = kind == "point" if target == "index" else self.aim_posture(pose, kind)
        relaxed_palm = (
            target == "palm" and self.settings.action_for("fist") == "none" and kind == "fist"
        )
        if (
            aiming
            or self.state == "drag"
            or (follows and (kind in ("point", "other", "palm") or relaxed_palm))
        ):
            out.append(self.move(points, kind, now))
        elif kind == "two":
            pass  # Waiting to see whether it becomes a scroll
        elif kind == "fist":
            self.state, self.label = "idle", "กำมือค้างไว้เพื่อหยุด"
        elif kind == "palm":
            self.state, self.label = "idle", "พร้อมควบคุม"
        return out

    def move(self, points, kind, now) -> Action:
        self.cursor = self.screen_point(self.aim_point(points), now)
        self.state, self.label = "point", "ชี้" if kind == "point" else "ตามมือ"
        return Action("move", *self.cursor)

    def left_click(self, target, *, double=False) -> list[Action]:
        self.cursor = target
        self.state, self.label = "click", "ดับเบิลคลิก" if double else "คลิกซ้าย"
        return [Action("double_click" if double else "click", *target)]

    def click_ready(self, now) -> bool:
        return now >= self.settle_until and not self.sweeping(now)

    def alternative_click(self, points, pose, kind, held_for, now) -> list[Action] | None:
        mode = self.settings.action_for("left_click")
        if mode == "dwell":
            if self.aim_posture(pose, kind):
                click = self.pinky_click(pose, now, double=True)
                if click is not None:
                    self.dwell_at = None
                    if click:
                        self.dwell_clicked = (
                            self.dwell_focus[0] if self.dwell_focus else self.cursor
                        )
                    return click
                return self.dwell_click(points, now)
            self.reset_alt_pinch()
            self.dwell_at = None
            self.dwell_focus = None
        elif mode == "bend":
            return self.bend_click(kind, held_for, now)
        elif mode == "pinky" and kind == "point":
            return self.pinky_click(pose, now)
        elif mode == "pinky":
            self.reset_alt_pinch()
        return None

    def pinky_click(self, points, now, *, double=False) -> list[Action] | None:
        gap = landmark_dist(points[4], points[20])
        ratio = gap / hand_size(points)
        if gap < min(landmark_dist(points[4], points[8]), landmark_dist(points[4], points[12])):
            if double and self.dwell_clicked is not None:
                return [] if self.alt_pinch.update(ratio) else None
            return self.confirm_pinch(ratio, now, self.aimed(now), double=double)
        self.reset_alt_pinch()
        # A thumb that moved clearly toward another finger has released the pinky.
        self.alt_armed = ratio >= PINCH_ON
        return None

    def confirm_pinch(self, ratio, now, target, *, double=False) -> list[Action] | None:
        if not self.alt_pinch.update(ratio):
            self.alt_started = None
            if ratio >= self.alt_pinch.off:
                self.alt_armed = True
            return None
        if not self.click_ready(now):
            self.alt_armed = False
            self.alt_started = None
        if self.alt_armed:
            if self.alt_started is None:
                self.alt_started, self.alt_target = now, target
            elif now - self.alt_started >= ALT_PINCH_HOLD:
                self.alt_armed = False
                return self.left_click(self.alt_target, double=double)
        if self.alt_armed:
            self.state, self.label = "pinch", "กำลังยืนยันการคลิก"
        elif self.state != "click":
            self.state, self.label = "point", "แยกนิ้วก่อนจีบอีกครั้ง"
        return []

    def dwell_click(self, points, now) -> list[Action]:
        move = self.move(points, "point", now)
        raw = self.raw_point(self.aim_point(points))
        focus = raw
        if self.dwell_focus is not None:
            previous, stamp = self.dwell_focus
            if dist(previous, raw) < 0.10:
                # A missed frame should not give the next noisy sample extra weight.
                share = min(0.27, (now - stamp) / 0.25)
                focus = tuple(a + share * (b - a) for a, b in zip(previous, raw))
        self.dwell_focus = (focus, now)
        if self.dwell_clicked is not None and dist(focus, self.dwell_clicked) > DWELL_REARM:
            self.dwell_clicked = None
        if self.dwell_clicked is not None or now < self.settle_until:
            self.dwell_at = None
            if self.dwell_clicked is not None:
                self.label = "ขยับไปเป้าหมายถัดไป"
            return [move]
        if dist(raw, focus) > DWELL_RAW_LIMIT:
            self.dwell_at = None
            return [move]
        radius = DWELL_RADIUS + 0.010 * self.settings.smooth
        if self.dwell_at is None or dist(focus, self.dwell_at[0]) > radius:
            self.dwell_at = (focus, now)
        elapsed = now - self.dwell_at[1]
        if elapsed >= DWELL_HOLD:
            self.dwell_clicked, self.dwell_at = focus, None
            return self.left_click(self.cursor)
        self.label = f"ชี้ค้างเพื่อคลิก {int(elapsed / DWELL_HOLD * 10) * 10}%"
        return [move]

    def bend_click(self, kind, held_for, now) -> list[Action] | None:
        if not self.click_ready(now):
            self.bend_started = self.bend_ready = None
            return None
        if kind == "point":
            began, self.bend_started = self.bend_started, None
            if began is not None and BEND_MIN <= now - began <= BEND_MAX:
                self.bend_ready = None
                return self.left_click(self.alt_target)
            if held_for >= POSTURE_HOLD:
                self.bend_ready = now
                self.alt_target = self.cursor
        elif kind == "fist" and self.bend_ready is not None:
            if self.bend_started is None and now - self.bend_ready <= REGAIN_HOLD:
                self.bend_started = now
            self.bend_ready = None
        else:
            self.bend_ready = None
            if kind != "fist":
                self.bend_started = None
        return None

    def pinching(self, points, now: float) -> list[Action]:
        out = []
        if self.pinch_since is None:
            # The pinch just began: freeze the cursor where it was aimed, so the click lands there.
            self.pinch_since, self.pinch_at = now, self.aimed(now)
            self.state, self.label = "pinch", "จีบ"
            return out
        if self.held:
            x, y = self.screen_point(self.aim_point(points), now)
            self.cursor = (x, y)
            self.state, self.label = "drag", "ลาก"
            out.append(Action("move", x, y))
        elif now - self.pinch_since >= HOLD_TO_DRAG and self.drag_on():
            self.last_click = None
            self.held = True
            self.drag_label = self.followed_label
            self.filter_x.value = self.filter_y.value = (
                None  # Follow the fingertip freshly from here
            )
            out.append(Action("down", *self.pinch_at))
            self.state, self.label = "drag", "จับลาก"
        return out

    def fist_drag(self, points, pose, kind, now) -> list[Action] | None:
        palm = tuple((a + b) / 2 for a, b in zip(points[0], points[9]))
        if self.fist_offset is not None:
            if kind == "fist":
                self.drag_release_since = None
                self.cursor = self.screen_point(palm, now, self.fist_offset)
                self.state, self.label = "drag", "ลาก · คลายมือเพื่อวาง"
                return [Action("move", *self.cursor)]
            if self.drag_release_since is None:
                self.drag_release_since = now
            if now - self.drag_release_since < DRAG_RELEASE_CONFIRM:
                return []
            self.state, self.label = "idle", "วาง"
            self.filter_x.value = self.filter_y.value = self.last_out = None
            self.trail.clear()
            self.settle_until = now + DRAG_RELEASE_CONFIRM
            return self.release()
        if kind != "fist" or finger_out(pose, "thumb"):
            self.fist_since = None
            return None
        size = hand_size(pose)
        index = landmark_dist(pose[4], pose[8]) / size
        middle = landmark_dist(pose[4], pose[12]) / size
        if (1.30 * index < self.pinch_index.on and index < middle) or (
            self.secondary_gap(pose, size, index) < self.pinch_middle.on
        ):
            self.fist_since = None
            return None
        if self.pinch_since is not None:
            return None
        if self.fist_since is None:
            if self.click_ready(now):
                self.fist_since = now
                self.reset_click_gesture()
                self.dwell_focus = None
                self.state, self.label = "idle", "กำมือค้างเพื่อจับ"
            return []
        if now - self.fist_since < FIST_TO_DRAG:
            return []
        self.reset_click_gesture()
        self.last_click = None
        self.held = True
        self.drag_label = self.followed_label
        self.fist_offset = tuple(a - b for a, b in zip(self.cursor, self.mapped_point(palm)))
        self.filter_x.value = self.filter_y.value = self.last_out = None
        self.state, self.label = "drag", "จับลาก · คลายมือเพื่อวาง"
        return [Action("down", *self.cursor)]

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

    def drag_on(self) -> bool:
        return self.settings.action_for("drag") == "on"

    def pinch_button(self) -> str:
        button = self.settings.action_for("pinch")
        if button == "left" and self.settings.action_for("left_click") != "pinch":
            return "none"
        return button

    def unpinch(self, now: float) -> list[Action]:
        out = []
        if self.pinch_since is None:
            return out
        began, self.pinch_since = self.pinch_since, None
        if self.held:
            self.held = False
            out.append(Action("up", *self.cursor))
            self.state, self.label = "idle", "วาง"
        elif self.pinch_button() == "none":
            pass  # The click is switched off: a short pinch does nothing
        elif now - began < HOLD_TO_DRAG or (not self.drag_on() and now - began < LONG_CLICK):
            second = (
                self.last_click is not None
                and now - self.last_click[0] <= DOUBLE_WINDOW
                and dist(self.last_click[1], self.pinch_at) <= DOUBLE_NEAR
            )
            button = self.pinch_button()
            kind = "click" if button == "left" else "right"
            # Windows uses a much smaller pixel tolerance than the gesture matcher.
            target = self.last_click[1] if second else self.pinch_at
            out.append(Action(kind, *target, count=2 if second else 1))
            self.last_click = None if second else (now, self.pinch_at)
            self.state, self.label = "click", "ดับเบิลคลิก" if second else "คลิก"
        return out

    def scrolling(self, points) -> list[Action]:
        height = (points[0][1] + points[9][1]) / 2
        self.state, self.label = "scroll", "พร้อมเลื่อน"
        if self.scroll_from is None:
            self.scroll_from = height
            self.scroll_carry = 0.0
            return []
        gap = self.scroll_from - height
        dead_zone = SCROLL_DEAD_ZONE + 0.005 * self.settings.smooth
        if abs(gap) <= dead_zone:
            return []
        steps = gap - copysign(dead_zone, gap)
        self.scroll_from -= steps
        gain = SCROLL_GAIN * (1 + min(abs(steps) * 10, 0.65))
        moved = steps * gain * max(0.3, self.settings.sensitivity)
        self.scroll_carry += moved
        whole = int(self.scroll_carry)
        if whole == 0:
            return []
        self.scroll_carry -= whole
        self.label = "เลื่อนขึ้น" if whole > 0 else "เลื่อนลง"
        return [Action("scroll", *self.cursor, amount=float(whole))]

    @staticmethod
    def palm_edge_on(points, pose, kind) -> bool:
        if kind not in ("palm", "other"):
            return False
        shape = fingers(pose)
        if sum(shape[name] for name in ("index", "middle", "ring", "pinky")) < 3:
            return False
        wrist, middle = points[0], points[9]
        axis_x, axis_y = middle[0] - wrist[0], middle[1] - wrist[1]
        width_x, width_y = points[17][0] - points[5][0], points[17][1] - points[5][1]
        # The transverse width shrinks when the palm turns sideways, regardless of tilt in the picture.
        length_squared = axis_x * axis_x + axis_y * axis_y
        width_across = abs(axis_x * width_y - axis_y * width_x)
        return length_squared > 1e-6 and width_across < SWIPE_EDGE_ON * length_squared

    def swipe_scroll(self, points, now: float) -> list[Action]:
        position = tuple((wrist + middle) / 2 for wrist, middle in zip(points[0], points[9]))
        self.state, self.label = "scroll", "พร้อมปัดขึ้น–ลง"
        noise = SCROLL_DEAD_ZONE + 0.006 * self.settings.smooth
        if self.swipe_rest is not None:
            old, since = self.swipe_rest
            if dist(position, old) > noise:
                self.swipe_rest = (position, now)
            elif now - since >= SWIPE_REST:
                self.swipe_rest = None
                self.swipe_origin = (position, now)
            else:
                self.label = "พักมือสั้น ๆ เพื่อปัดต่อ"
            return []

        if self.swipe_origin is None:
            self.swipe_origin = (position, now)
            return []
        (origin_x, origin_y), since = self.swipe_origin
        dx, dy = abs(position[0] - origin_x), origin_y - position[1]
        elapsed = now - since
        if elapsed > SWIPE_WINDOW or (dx > 0.025 and dx > abs(dy)):
            self.swipe_origin = (position, now)
        elif abs(dy) >= SWIPE_DISTANCE and abs(dy) >= 1.6 * dx:
            direction = 1 if dy > 0 else -1
            if direction == self.swipe_pending:
                self.swipe_rest = (position, now)
                self.swipe_pending = 0
                self.label = "ปัดขึ้น" if dy > 0 else "ปัดลง"
                return [Action("scroll", *self.cursor, amount=SWIPE_NOTCHES * direction)]
            self.swipe_pending = direction
            return []
        elif elapsed > 0.10 and max(dx, abs(dy)) < noise:
            self.swipe_origin = (position, now)
        self.swipe_pending = 0
        return []
