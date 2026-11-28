"""On-demand hand measurements for the local rehearsal, independent of Qt and mouse input."""

from dataclasses import dataclass
from math import atan2, degrees, dist, hypot

from .geometry import FINGERS, hand_size, palm_faces_camera
from .handcontrol import LOST_AFTER, gesture_landmarks

UPDATE_INTERVAL = 0.12


@dataclass(frozen=True)
class Reading:
    status: str
    visible_hands: int
    losses: int
    controller: str
    thresholds: tuple[float, float]
    side: str = ""
    facing: str = ""
    tilt: int | None = None
    lean: int = 0
    gaps: tuple[float, ...] = ()
    last_action: str = ""


def palm_tilt(points) -> int | None:
    """Estimate how far the palm plane is turned from the image plane, from 3D landmarks."""
    if not points:
        return None
    ax, ay, az = (b - a for a, b in zip(points[0], points[5], strict=True))
    bx, by, bz = (b - a for a, b in zip(points[0], points[17], strict=True))
    nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    lateral = hypot(nx, ny)
    return round(degrees(atan2(lateral, abs(nz)))) if hypot(lateral, nz) > 1e-9 else None


class HandDiagnostics:
    def __init__(self):
        self.frame_at = self.seen_at = None
        self.hand = None
        self.visible_hands = 0
        self.losses = 0
        self.problem = False
        self.missing = False
        self.next_update = 0.0
        self.reading = None
        self.last_action = ""

    def count_loss(self, now):
        if self.seen_at is not None and not self.missing and now - self.seen_at >= LOST_AFTER:
            self.losses += 1
            self.missing = True

    def observe(self, hand, visible_hands, now, *, problem=False):
        self.count_loss(now)
        self.hand, self.visible_hands, self.frame_at = hand, visible_hands, now
        self.problem = problem
        if hand is not None:
            self.seen_at, self.missing = now, False

    def refresh(self, now, controller, mirrored=True) -> bool:
        if now < self.next_update:
            return False
        self.next_update = now + UPDATE_INTERVAL
        self.count_loss(now)
        thresholds = (round(controller.pinch_index.on, 2), round(controller.pinch_index.off, 2))
        fresh = self.frame_at is not None and now - self.frame_at < LOST_AFTER
        hand = self.hand if fresh else None
        visible = self.visible_hands if fresh else 0
        if hand is not None:
            points = gesture_landmarks(hand)
            size = hand_size(points)
            gaps = tuple(
                round(dist(points[4], points[FINGERS[finger][-1]]) / size, 2)
                for finger in ("index", "middle", "ring", "pinky")
            )
            tilt = palm_tilt(getattr(hand, "world_points", ()))
            facing = "palm" if palm_faces_camera(hand.points, hand.label) else "back"
            if tilt is not None and tilt >= 65:
                facing = "edge"
            wrist, base = hand.points[0], hand.points[9]
            dx, dy = base[0] - wrist[0], base[1] - wrist[1]
            lean = round(degrees(atan2(dx if mirrored else -dx, -dy)))
            reading = Reading(
                "tracked",
                visible,
                self.losses,
                controller.state,
                thresholds,
                hand.label,
                facing,
                tilt,
                lean,
                gaps,
                self.last_action,
            )
        else:
            status = "waiting"
            if fresh:
                status = "model" if self.problem else "unselected" if visible else "missing"
            elif self.frame_at is not None:
                status = "stale"
            reading = Reading(
                status,
                visible,
                self.losses,
                controller.state,
                thresholds,
                last_action=self.last_action,
            )
        changed = reading != self.reading
        self.reading = reading
        return changed
