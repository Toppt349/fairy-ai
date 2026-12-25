"""Measures hand control with made-up hands: `python tools/hand_bench.py [--json out.json] [--trials 24]`.

A hand of 3D joints is posed, turned, seen through a webcam and given the shake, noise, delay and missed pictures of a
real one. What the hand tracker would report then goes through Fairy's own code (`Analyzer`, `HandControl`,
`HandController`, the glide) on a made-up clock, to a mouse that only remembers. No camera, no model, no real mouse.

The noise, the misread depth and the flipping of left and right are what the real MediaPipe hand model gave for drawn
pictures of this same hand (2026-12-25), the noise made half as large again for a webcam. Not a measurement of a real
hand: compare two versions of the code with it, do not read the numbers as what the user will feel.
"""

import argparse
import json
import math
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean, median

if __name__ == "__main__":
    sys.path.insert(
        0, os.getcwd()
    )  # The checkout it is run from, so an older one can be measured too

import numpy as np
from PySide6.QtCore import QCoreApplication, QObject, Signal

from fairy.camera import analysis as vision
from fairy.camera import handservice
from fairy.camera.mouse import DryRunMouse
from fairy.camera.trackers import RawHand

SCREEN = (1920, 1080)
GLIDE = 0.012
# Shares of the hand's size (wrist to middle knuckle) for a hand 0.18 of the picture high; a farther one is noisier.
NOISE = {"palm": 0.011, "tip": 0.020, "world": 0.022, "depth": 0.036}
NOISE_SIZE = 0.18
MISREAD = (0.0, 0.15)  # False depth between two fingertips that touch, in hand sizes ...
DEEP = (0.30, 0.55)  # ... and as the model gave it for hands seen straight from the front
FLIPS = (0.01, 0.25)  # The hand is called left instead of right: open, and closed
MISSED = 0.02  # Pictures in which the tracker finds no hand
OUTLIER = 0.01  # Pictures in which the fingers are read quite wrongly
LATENCY = (0.045, 0.012)  # From the picture to the result: mean and spread

DEFAULTS = {}
# What the user of this PC has chosen (2026-12-25)
PALM_FIST = {
    "hand_mapping": json.dumps(
        {"fist": "none", "two_hands": "zoom", "pinch": "left", "drag": "fist", "left_click": "pinch",
         "two_fingers": "scroll", "pinch_middle": "right", "aim_point": "palm", "palm": "none"}
    ),
    "hand_pinch_ease": "1.25", "hand_sensitivity": "0.91", "hand_smooth": "0.48",
}  # fmt: skip
CONFIGS = {"index+pinch drag": DEFAULTS, "palm+fist drag": PALM_FIST}

# -- the hand ---------------------------------------------------------------------------------------------------------

KNUCKLES = {"index": (-2.5, 9.0), "middle": (0.0, 9.3), "ring": (2.1, 8.8), "pinky": (4.0, 7.9)}
BONES = {"index": (4.2, 2.5, 2.1), "middle": (4.6, 2.9, 2.2), "ring": (4.3, 2.7, 2.2), "pinky": (3.3, 2.0, 1.9)}  # fmt: skip
SPLAY = {"index": -0.10, "middle": 0.0, "ring": 0.08, "pinky": 0.18}
FIRST = {"index": 5, "middle": 9, "ring": 13, "pinky": 17}
# Bend of the three joints in degrees
OUT, RELAXED, FOLDED = (8, 12, 6), (40, 55, 25), (80, 100, 55)
REACH = {"index": (38, 38, 18), "middle": (46, 42, 20), "ring": (54, 46, 24)}  # Meeting the thumb
THUMB_REST = (-5.6, 7.0, 1.5)  # Beside the index finger, not touching
THUMB_OVER = (-0.4, 7.6, 5.4)  # Laid over a fist


def mix(a, b, share):
    return tuple(u + (v - u) * share for u, v in zip(a, b))


def joints(fingers, thumb, pinch=None, closed=0.0, contact=1.3):
    """21 points in cm, palm to the viewer (+z), fingers up (+y)."""
    points = np.zeros((21, 3))
    for name, (x, y) in KNUCKLES.items():
        bend = mix(fingers[name], REACH[name], closed) if pinch == name else fingers[name]
        at, angle = np.array([x, y, 0.0]), 0.0
        points[FIRST[name]] = at
        for bone, (length, turn) in enumerate(zip(BONES[name], bend), start=1):
            angle += math.radians(turn)
            along = np.array([math.sin(SPLAY[name]), math.cos(SPLAY[name]), 0.0]) * math.cos(angle)
            at = at + length * (along + np.array([0, 0, math.sin(angle)]))
            points[FIRST[name] + bone] = at
    tip = np.array(thumb, float)
    if pinch:
        touch = points[FIRST[pinch] + 3] + contact * np.array([-0.75, -0.45, 0.48])
        tip = tip + (touch - tip) * closed
    base = np.array([-2.0, 2.2, 0.6])
    bow = np.array([-1.0, 0.2, 0.5])
    points[1] = base
    points[2] = base + (tip - base) * 0.42 + bow
    points[3] = base + (tip - base) * 0.74 + 0.7 * bow
    points[4] = tip
    return points


def turn(points, yaw=0.0, pitch=0.0, roll=0.0):
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return points @ (rz @ rx @ ry).T


FOCAL = 0.95  # In picture heights (a webcam of about 55 degrees from top to bottom)


def project(points, wrist, aspect):
    """Picture coordinates (0..1, y down) of a hand whose wrist is at (x, y, distance) in cm."""
    depth = wrist[2] - points[:, 2]
    x = 0.5 + FOCAL * (points[:, 0] + wrist[0]) / depth / aspect
    y = 0.5 - FOCAL * (points[:, 1] + wrist[1]) / depth
    return np.stack([x, y], axis=1)


SHAPES = {
    "point": ({"index": OUT, "middle": FOLDED, "ring": FOLDED, "pinky": FOLDED}, THUMB_REST),
    "open": ({"index": OUT, "middle": OUT, "ring": OUT, "pinky": OUT}, (-7.5, 7.0, 0.5)),
    "relaxed": ({"index": (20, 25, 12), "middle": RELAXED, "ring": RELAXED, "pinky": RELAXED}, THUMB_REST),
    "loose": ({"index": OUT, "middle": RELAXED, "ring": RELAXED, "pinky": RELAXED}, (-4.2, 12.0, 2.0)),
    "fist": ({"index": FOLDED, "middle": FOLDED, "ring": FOLDED, "pinky": FOLDED}, THUMB_OVER),
}  # fmt: skip


def blend(a, b, share):
    (fa, ta), (fb, tb) = SHAPES[a], SHAPES[b]
    return {k: mix(fa[k], fb[k], share) for k in fa}, mix(ta, tb, share)


def ease(share):
    share = max(0.0, min(1.0, share))
    return share * share * (3 - 2 * share)


# -- the pretend camera, tracker and store ----------------------------------------------------------------------------


class Clock:
    now = 1000.0

    def monotonic(self):
        return self.now

    def perf_counter(self):
        return self.now


class Store:
    def __init__(self, values):
        self.values = dict(values)

    def preference(self, name, default=""):
        return self.values.get(name, default)

    def set_preference(self, name, value):
        self.values[name] = value


class Vision(QObject):
    result = Signal(object)
    override = None

    def missing_for(self, _layer):
        return []

    def nothing(self, *_args):
        pass

    set_layer = worker_restart_if_hands = refresh = nothing


class Camera(QObject):
    state_changed = Signal(str, str)
    state, mirror, fps = "live", True, 30

    def __init__(self):
        super().__init__()
        self.vision = Vision(self)

    def log(self, *_args):
        pass


class Hotkey:
    def register(self, _spec):
        return True

    def unregister(self):
        pass


class World:
    """One person before one webcam. `run(seconds, pose)` lets time pass; `pose(t)` says what the hand does."""

    def __init__(self, seed, fps, config, *, distance=55.0, yaw=0.0, pitch=0.0, aspect=16 / 9, clean=False,
                 misread=MISREAD):  # fmt: skip
        self.random = random.Random(seed)
        self.noise = np.random.default_rng(seed)
        self.fps, self.clean, self.aspect = fps, clean, aspect
        self.distance, self.yaw, self.pitch = distance, yaw, pitch
        self.clock = Clock()
        handservice.time = self.clock
        self.camera = Camera()
        self.hands = handservice.HandControl(self.camera, Store(config))
        self.hands.hotkey = Hotkey()
        self.mouse = DryRunMouse()
        self.hands.mouse_factory = lambda _dry: self.mouse
        assert self.hands.enable()
        self.hands.glide_timer.stop()
        self.hands.resume()
        self.found = []
        self.analyzer = vision.Analyzer(lambda *_: self, self.clock.monotonic)
        self.settings = vision.Settings(frozenset({"hands"}), "control", False, 0.3)
        self.picture = np.zeros((4, 4, 3), np.uint8)
        self.aim = self.hands.controller.settings.action_for("aim_point")
        self.phase = [self.random.uniform(0, math.tau) for _ in range(6)]
        self.misread = 0.0 if clean else self.random.uniform(*misread)
        self.next_picture = self.next_glide = self.clock.now
        self.due = []
        self.trace = []  # (time, x, y) of the cursor on the screen, 0..1
        self.seen = 0
        self.lost = lambda _t: False

    def detect(self, _rgb, _stamp):
        return self.found

    def close(self):
        pass

    def place(self, at, shape="point"):
        """Where the wrist must be (cm) for this shape's aiming point to stand at the screen position `at`."""
        settings = self.hands.controller.settings
        x0, y0, x1, y1 = settings.zone
        gain, edge = settings.sensitivity, 0.05
        nx, ny = ((v * (1 - 2 * edge) + edge - 0.5) / gain + 0.5 for v in at)
        want = np.array([x0 + nx * (x1 - x0), y0 + ny * (y1 - y0)])
        points = turn(joints(*SHAPES[shape]), self.yaw, self.pitch)
        wrist = np.array([0.0, 0.0, self.distance])
        for _ in range(6):
            miss = want - self.aimed(project(points, wrist, self.aspect))
            wrist[0] += miss[0] * self.aspect * self.distance / FOCAL
            wrist[1] -= miss[1] * self.distance / FOCAL
        return wrist

    def aimed(self, picture):
        if self.aim == "palm":
            return (picture[0] + picture[9]) / 2
        return picture[8]

    def body(self, t):
        """The arm is never quite still: a slow drift of millimetres and a tremble of about 9 Hz (cm)."""
        if self.clean:
            return np.zeros(3)
        p = self.phase
        return np.array(
            [0.10 * math.sin(1.9 * t + p[0]) + 0.05 * math.sin(4.3 * t + p[1]) + 0.025 * math.sin(56 * t + p[2]),
             0.10 * math.sin(1.6 * t + p[3]) + 0.05 * math.sin(5.1 * t + p[4]) + 0.025 * math.sin(59 * t + p[5]),
             0.0]
        )  # fmt: skip

    def look(self, t, pose):
        """What the tracker says of the hand at time t."""
        wrist, points = pose(t)
        points = turn(points, self.yaw, self.pitch)
        wrist = np.asarray(wrist, float) + self.body(t)
        picture = project(points, wrist, self.aspect)
        world, flip = points * [1, -1, -1] / 100, False
        if not self.clean:
            if self.lost(t) or self.random.random() < MISSED:
                return []
            size = math.dist(points[0], points[9])
            shake = self.noise.normal(0, 1, (21, 3)) * NOISE_SIZE / (FOCAL * size / wrist[2])
            gaps = [math.dist(points[4], points[tip]) / size for tip in (8, 12, 16)]
            finger = gaps.index(min(gaps))
            closed = max(0.0, min(1.0, (0.7 - gaps[finger]) / 0.4))
            chain = FIRST[("index", "middle", "ring")[finger]]
            world[[chain + 2, chain + 3], 2] += self.misread * closed * size / 100
            flip = self.random.random() < FLIPS[closed > 0.5]
            spread = np.full((21, 1), NOISE["palm"])
            spread[[4, 8, 12, 16, 20, 3, 7, 11, 15, 19]] = NOISE["tip"]
            seen = FOCAL * size / wrist[2] * spread * shake[:, :2]
            picture = picture + seen / [self.aspect, 1]
            world = world + shake * [NOISE["world"], NOISE["world"], NOISE["depth"]] * size / 100
            if self.random.random() < OUTLIER:
                world[[3, 4, 7, 8]] += self.noise.normal(0, 0.12 * size / 100, (4, 3))
                picture[[3, 4, 7, 8]] += self.noise.normal(
                    0, 0.12 * FOCAL * size / wrist[2], (4, 2)
                )
        return [RawHand("Left" if flip else "Right", 0.9, [tuple(p) for p in picture.tolist()], None, 0.0,
                        tuple(tuple(p) for p in world.tolist()))]  # fmt: skip

    def run(self, seconds, pose):
        """`pose(t)` gives (wrist, joints) at t seconds from now."""
        began = self.clock.now
        while self.clock.now < began + seconds:
            due = self.due[0][0] if self.due else math.inf
            now = min(self.next_picture, self.next_glide, due)
            self.clock.now = max(self.clock.now, now)
            if now == due:
                _, stamp, found = self.due.pop(0)
                self.found = found
                arrived, self.clock.now = (
                    self.clock.now,
                    stamp,
                )  # The tracker reads its clock at the start
                result = self.analyzer.process(self.picture, self.settings)
                result.stamp, self.clock.now = stamp, arrived
                self.hands.on_result(result)
                self.seen += 1
            elif now == self.next_picture:
                wait = LATENCY[0] if self.clean else max(0.02, self.random.gauss(*LATENCY))
                ready = max(now + wait, self.due[-1][0] + 0.001 if self.due else 0)
                self.due.append((ready, now, self.look(now - began, pose)))
                swing = 0 if self.clean else self.random.uniform(-0.15, 0.15)
                self.next_picture = now + (1 + swing) / self.fps
            else:
                self.hands.glide_step()
                self.next_glide = now + GLIDE
            x, y = self.hands.shown or self.hands.controller.cursor
            self.trace.append((self.clock.now, x, y))

    def did(self, since=0):
        """The button actions since that place in the log."""
        kinds = ("click", "double_click", "right", "down", "up", "pause", "scroll", "zoom")
        return [a for a in self.mouse.log[since:] if a.kind in kinds]


def pixels(a, b):
    return math.hypot((a[0] - b[0]) * SCREEN[0], (a[1] - b[1]) * SCREEN[1])


def still(world, at, shape="point"):
    wrist, points = world.place(at, shape), joints(*SHAPES[shape])
    return lambda _t: (wrist, points)


# -- the measurements: each returns one trial's numbers ---------------------------------------------------------------


def rest(seed, fps, config):
    """Holding the hand still: how far the cursor strays, and how much it wanders in a second."""
    world = World(seed, fps, config)
    aim = still(world, (0.4 + 0.2 * (seed % 5) / 4, 0.5))
    world.run(1.5, aim)
    mark = len(world.trace)
    world.run(3.0, aim)
    path = [(x, y) for _, x, y in world.trace[mark:]]
    centre = (mean(p[0] for p in path), mean(p[1] for p in path))
    away = sorted(pixels(p, centre) for p in path)
    travel = sum(pixels(a, b) for a, b in zip(path, path[1:])) / 3.0
    return {"stray_px": away[int(0.95 * len(away))], "wander_px_s": travel}


def lag(seed, fps, config):
    """A move of 40 % of the screen in 0.45 s: how late the cursor is halfway, and when it is nearly there."""
    world = World(seed, fps, config)
    a, b = world.place((0.3, 0.5)), world.place((0.7, 0.5))
    points = joints(*SHAPES["point"])
    world.run(1.2, lambda _t: (a, points))
    began = world.clock.now
    mark = len(world.trace)
    world.run(1.4, lambda t: (a + (b - a) * ease(t / 0.45), points))
    start, end = world.trace[mark - 1][1], mean(x for _, x, _ in world.trace[-20:])

    def reached(share):
        goal = start + (end - start) * share
        return next(t for t, x, _ in world.trace[mark:] if x >= goal) - began

    return {"lag_ms": 1000 * (reached(0.5) - 0.225), "arrive_ms": 1000 * (reached(0.95) - 0.45)}


def aim_at(seed, fps, config):
    """The person steers the cursor to a 24 px target by eye: seconds until it stays there for 0.4 s."""
    world = World(seed, fps, config)
    draw = random.Random(seed + 999)
    goal = (0.5 + draw.uniform(-0.12, 0.12), 0.5 + draw.uniform(-0.12, 0.12))
    hand = np.array([0.5 + draw.choice((-1, 1)) * 0.22, 0.45])
    points = joints(*SHAPES["point"])
    world.run(1.0, lambda _t: (world.place(tuple(hand)), points))
    began, held = world.clock.now, None
    while world.clock.now - began < 6.0:
        # The eye is 0.18 s late; the hand closes the gap at a rate, and never moves by less than a hair.
        late = world.clock.now - 0.18
        seen = next(((x, y) for t, x, y in reversed(world.trace) if t <= late), world.trace[0][1:])
        gap = np.array(goal) - seen
        step = gap * 3.2 / 60
        if pixels(gap, (0, 0)) > 6:
            hand = hand + step
        wrist = world.place(tuple(hand))
        world.run(1 / 60, lambda _t: (wrist, points))
        inside = pixels(world.trace[-1][1:], goal) <= 12
        held = (held or world.clock.now) if inside else None
        if held and world.clock.now - held >= 0.4:
            return {"aim_s": held - began, "aim_failed": 0}
    return {"aim_s": 6.0, "aim_failed": 1}


PACE = {"quick": (0.09, 0.06, 0.09), "normal": (0.16, 0.12, 0.16), "slow": (0.40, 0.18, 0.35)}


def pinch_pose(world, at, finger, pace, shape="point", contact=1.3):
    """Closing, holding and opening a pinch; the wrist gives a little."""
    close, hold, back = PACE[pace]
    wrist, (fingers, thumb) = world.place(at, shape), SHAPES[shape]

    def pose(t):
        closed = ease(t / close) if t < close + hold else 1 - ease((t - close - hold) / back)
        return wrist + np.array([0.1, -0.25, 0]) * closed, joints(
            fingers, thumb, finger, closed, contact
        )

    return pose, close + hold + back


def click(seed, fps, config, *, pace="normal", yaw=0.0, distance=55.0, finger="index", shape="point", times=1,
          misread=MISREAD):  # fmt: skip
    """One pinch: did it give exactly one click, and how far from where the cursor stood before the fingers moved."""
    world = World(seed, fps, config, yaw=yaw, distance=distance, misread=misread)
    draw = random.Random(seed + 77)
    at = (0.5 + draw.uniform(-0.2, 0.2), 0.5 + draw.uniform(-0.2, 0.2))
    contact = draw.uniform(1.0, 1.9)
    aim = still(world, at, shape)
    world.run(1.0 + draw.random() / fps, aim)
    before, mark = world.trace[-1][1:], len(world.mouse.log)
    for _ in range(times):
        pose, seconds = pinch_pose(world, at, finger, pace, shape, contact)
        world.run(seconds, pose)
        world.run(0.10, aim)
    world.run(0.6, aim)
    did = world.did(mark)
    wanted = ["right"] if finger != "index" else ["click"] * times
    kinds = [a.kind for a in did]
    if kinds == ["down", "up"] and pixels((did[0].x, did[0].y), (did[1].x, did[1].y)) < 4:
        kinds = ["click"]  # Pressed and let go in one place
    good = kinds == wanted and (times == 1 or did[-1].count == 2)
    out = {"ok": int(good), "missed": int(not kinds), "wrong": int(bool(kinds) and not good)}
    if good:
        out["off_px"] = pixels((did[0].x, did[0].y), before)
    return out


def idle(seed, fps, config):
    """12 s of ordinary movement without a pinch: every button action is one nobody asked for."""
    world = World(seed, fps, config)
    draw = random.Random(seed + 5)
    shapes = ["point", "relaxed", "open", "loose"]
    shape, at = "point", np.array([0.5, 0.5])
    world.run(0.8, still(world, tuple(at)))
    mark = len(world.mouse.log)
    for _ in range(8):
        following, goal = (
            draw.choice(shapes),
            np.array([draw.uniform(0.1, 0.9), draw.uniform(0.1, 0.9)]),
        )
        a, b, before = world.place(tuple(at)), world.place(tuple(goal)), shape
        seconds = draw.uniform(0.35, 0.9)
        world.run(
            1.5,
            lambda t: (
                a + (b - a) * ease(t / seconds),
                joints(*blend(before, following, ease(t / 0.25))),
            ),
        )
        shape, at = following, goal
    did = [a.kind for a in world.did(mark)]
    return {"false": sum(k in ("click", "double_click", "right", "down") for k in did)}


def fist(seed, fps, config):
    """Closing the hand for 0.9 s: pauses in the one setting, grabs and drops in the other, and does nothing else."""
    world = World(seed, fps, config)
    wrist = world.place((0.5, 0.5))
    world.run(1.0 + world.random.random() / fps, still(world, (0.5, 0.5)))
    mark = len(world.mouse.log)
    world.run(
        1.6,
        lambda t: (wrist, joints(*blend("point", "fist", ease(t / 0.2) - ease((t - 0.9) / 0.2)))),
    )
    drags = world.hands.controller.settings.action_for("drag") == "fist"
    kinds = [a.kind for a in world.did(mark)]
    return {"ok": int(kinds == (["down", "up"] if drags else ["pause"])),
            "stray": int(any(k in ("click", "right", "double_click") for k in kinds))}  # fmt: skip


def drag(seed, fps, config, *, speed=0.6, gap=0.0, yaw=0.0, misread=MISREAD):
    """Grab, carry 35 % of the screen, wait, let go. `gap` hides the hand that long on the way."""
    world = World(seed, fps, config, yaw=yaw, misread=misread)
    fist = world.hands.controller.settings.action_for("drag") == "fist"
    draw = random.Random(seed + 31)
    start = (0.3, 0.5 + draw.uniform(-0.1, 0.1))
    a, b = world.place(start), world.place((start[0] + 0.35, start[1]))
    fingers, thumb = SHAPES["point"]
    contact = draw.uniform(1.0, 1.9)

    def grip(closed):
        if fist:
            return joints(*blend("point", "fist", closed))
        return joints(fingers, thumb, "index", closed, contact)

    world.run(1.0 + draw.random() / fps, still(world, start))
    before, mark = world.trace[-1][1:], len(world.mouse.log)
    world.run(1.1, lambda t: (a, grip(ease(t / 0.18))))
    down = next((x for x in world.did(mark) if x.kind == "down"), None)
    grabbed = world.trace[-1][1:]
    if gap:
        world.lost = lambda t: 0.25 <= t < 0.25 + gap
    world.run(speed + 1.0, lambda t: (a + (b - a) * ease(t / speed), grip(1.0)))
    world.lost = lambda _t: False
    early = not world.hands.controller.held
    carried = world.trace[-1][1:]
    world.run(0.7, lambda t: (b, grip(1 - ease(t / 0.18))))
    did = world.did(mark)
    kinds = [x.kind for x in did]
    good = kinds == ["down", "up"] and not early
    out = {"ok": int(good), "let_go": int(early and "down" in kinds), "no_grab": int("down" not in kinds),
           "extra": int(sum(k != "up" for k in kinds) > 1)}  # fmt: skip
    if down is not None:
        out["grab_px"] = pixels((down.x, down.y), before)
        out["jump_px"] = pixels(
            grabbed, before
        )  # How far the thing moved although the hand did not
    if good:
        out["drop_px"] = pixels((did[-1].x, did[-1].y), carried)
    return out


CASES = {
    "rest": (rest, {}),
    "lag": (lag, {}),
    "aim": (aim_at, {}),
    "click quick": (click, {"pace": "quick"}),
    "click normal": (click, {}),
    "click slow": (click, {"pace": "slow"}),
    "click turned 40": (click, {"yaw": 40}),
    "click turned -50": (click, {"yaw": -50}),
    "click near": (click, {"distance": 35.0}),
    "click far": (click, {"distance": 95.0}),
    "click relaxed": (click, {"shape": "relaxed"}),
    "click misread": (click, {"misread": DEEP}),
    "double click": (click, {"times": 2, "pace": "quick"}),
    "right click": (click, {"finger": "middle", "shape": "relaxed"}),
    "idle": (idle, {}),
    "fist": (fist, {}),
    "drag": (drag, {}),
    "drag fast": (drag, {"speed": 0.3}),
    "drag turned 40": (drag, {"yaw": 40}),
    "drag hidden 0.2 s": (drag, {"gap": 0.2}),
}


def trial(job):
    name, config, fps, seed = job
    measure, options = CASES[name]
    QCoreApplication.instance() or QCoreApplication([])
    return job, measure(seed, fps, CONFIGS[config], **options)


def main():
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--json")
    options.add_argument("--trials", type=int, default=24)
    options.add_argument("--only", default="", help="cases whose name holds this")
    options.add_argument("--fps", default="10,15,30")
    chosen = options.parse_args()
    rates = [int(v) for v in chosen.fps.split(",")]
    names = [name for name in CASES if chosen.only in name]
    jobs = [
        (n, c, f, s) for n in names for c in CONFIGS for f in rates for s in range(chosen.trials)
    ]
    found = {}
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        for (name, config, fps, _), numbers in pool.map(trial, jobs, chunksize=8):
            for key, value in numbers.items():
                found.setdefault(f"{config} | {name} | {fps}", {}).setdefault(key, []).append(value)
    table = {}
    for row, numbers in found.items():
        table[row] = {}
        for key, values in numbers.items():
            share = key in (
                "ok",
                "missed",
                "wrong",
                "let_go",
                "no_grab",
                "extra",
                "aim_failed",
                "stray",
            )
            middle = (
                100 * mean(values) if share else mean(values) if key == "false" else median(values)
            )
            table[row][key + ("_%" if share else "")] = round(middle, 2)
    for row, numbers in table.items():
        print(f"{row:46}", "  ".join(f"{k} {v:g}" for k, v in numbers.items()))
    if chosen.json:
        Path(chosen.json).write_text(json.dumps(table, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
