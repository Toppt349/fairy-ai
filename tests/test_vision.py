import importlib.util
import os
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import numpy as np
from PySide6.QtWidgets import QApplication

from fairy.camera import analysis as analysis_module
from fairy.camera import camera as camera_module
from fairy.camera import geometry, gestures, models
from fairy.camera.analysis import (
    Analysis,
    AnalysisWorker,
    Analyzer,
    Settings,
)
from fairy.camera.models import ModelStore
from fairy.camera.page import place
from fairy.camera.trackers import ModelMissing, RawFace, RawHand, RawPose
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow
from tests import OWN_DATA

# --- synthetic hands ---------------------------------------------------------------------------------------

# A right hand, fingers up, palm to the camera, in the mirror view (thumb side on the left of the picture).
BASE = {
    0: (0.50, 0.85),
    1: (0.44, 0.78),
    5: (0.44, 0.62),
    9: (0.50, 0.60),
    13: (0.56, 0.62),
    17: (0.61, 0.66),
}
UP = {  # pip, dip, tip of a finger held out, going up from its base
    "index": [(0.44, 0.52), (0.44, 0.45), (0.44, 0.39)],
    "middle": [(0.50, 0.50), (0.50, 0.43), (0.50, 0.37)],
    "ring": [(0.56, 0.52), (0.56, 0.45), (0.56, 0.40)],
    "pinky": [(0.61, 0.57), (0.61, 0.51), (0.61, 0.46)],
}
CURLED = {  # the same fingers folded into the palm
    "index": [(0.44, 0.55), (0.45, 0.60), (0.46, 0.64)],
    "middle": [(0.50, 0.53), (0.50, 0.58), (0.50, 0.63)],
    "ring": [(0.56, 0.55), (0.56, 0.60), (0.55, 0.65)],
    "pinky": [(0.61, 0.60), (0.60, 0.64), (0.59, 0.68)],
}
THUMB_OUT = [(0.38, 0.70), (0.31, 0.62), (0.25, 0.54)]
THUMB_IN = [(0.42, 0.73), (0.47, 0.69), (0.51, 0.66)]


def hand(out=(), label="Right", palm=True):
    """21 landmarks for a hand with these fingers out ("thumb", "index", ...)."""
    points = [None] * 21
    for index, point in BASE.items():
        points[index] = point
    for name, start in (("index", 6), ("middle", 10), ("ring", 14), ("pinky", 18)):
        for offset, point in enumerate((UP if name in out else CURLED)[name]):
            points[start + offset] = point
    for offset, point in enumerate(THUMB_OUT if "thumb" in out else THUMB_IN):
        points[2 + offset] = point
    flip = (
        label == "Left"
    ) == palm  # A left hand seen palm-on is the mirror of the right hand's picture
    if flip:
        points = [(1.0 - x, y) for x, y in points]
    return points


class GeometryTests(unittest.TestCase):
    def test_which_fingers_are_out(self):
        cases = {
            ("thumb", "index", "middle", "ring", "pinky"): 5,
            (): 0,
            ("index", "middle"): 2,
            ("thumb",): 1,
            ("index",): 1,
            ("index", "middle", "ring"): 3,
        }
        for out, expected in cases.items():
            with self.subTest(out=out):
                self.assertEqual(geometry.count_out(hand(out)), expected)
                self.assertEqual({k for k, v in geometry.fingers(hand(out)).items() if v}, set(out))

    def test_it_does_not_depend_on_which_way_the_hand_is_turned(self):
        for angle in (0, 35, 90, 180, 250):
            points = hand(("index", "middle"))
            c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
            turned = [
                (0.5 + (x - 0.5) * c - (y - 0.7) * s, 0.7 + (x - 0.5) * s + (y - 0.7) * c)
                for x, y in points
            ]
            with self.subTest(angle=angle):
                self.assertEqual(geometry.count_out(turned), 2)

    def test_it_does_not_depend_on_how_far_the_hand_is(self):
        small = [
            (0.5 + (x - 0.5) * 0.4, 0.5 + (y - 0.6) * 0.4)
            for x, y in hand(("index", "middle", "ring", "pinky"))
        ]
        self.assertEqual(geometry.count_out(small), 4)

    def test_the_palm_or_the_back_of_the_hand_faces_the_camera(self):
        self.assertTrue(geometry.palm_faces_camera(hand(label="Right"), "Right"))
        self.assertTrue(geometry.palm_faces_camera(hand(label="Left"), "Left"))
        self.assertFalse(geometry.palm_faces_camera(hand(label="Right", palm=False), "Right"))
        self.assertFalse(geometry.palm_faces_camera(hand(label="Left", palm=False), "Left"))

    def test_pinch_and_its_two_thresholds(self):
        closed = hand(("index",))
        pinching = list(closed)
        pinching[4] = (pinching[8][0] + 0.01, pinching[8][1] + 0.02)
        self.assertGreater(geometry.pinch_ratio(closed), 0.38)
        self.assertLess(geometry.pinch_ratio(pinching), 0.28)
        switch = geometry.Hysteresis(geometry.PINCH_ON, geometry.PINCH_OFF)
        self.assertEqual(
            [switch.update(v) for v in (0.5, 0.3, 0.25, 0.3, 0.35, 0.4, 0.3)],
            [False, False, True, True, True, False, False],
        )

    def test_direction(self):
        self.assertEqual(geometry.direction((0.5, 0.5), (0.6, 0.5)), "right")
        self.assertEqual(geometry.direction((0.5, 0.5), (0.4, 0.52)), "left")
        self.assertEqual(geometry.direction((0.5, 0.5), (0.5, 0.4)), "up")
        self.assertEqual(geometry.direction((0.5, 0.5), (0.5, 0.6)), "down")
        self.assertEqual(geometry.direction((0.5, 0.5), (0.51, 0.51)), "still")

    def test_smoothing_removes_jitter_but_follows_a_real_move(self):
        smooth = geometry.OneEuro()
        rng = np.random.default_rng(1)
        noisy = [0.5 + rng.normal(0, 0.01) for _ in range(60)]
        out = [smooth(v, i / 30) for i, v in enumerate(noisy)]
        self.assertLess(np.std(out[10:]), np.std(noisy[10:]) * 0.6)
        mover = geometry.OneEuro()
        track = [mover(0.2 if i < 20 else 0.8, i / 30) for i in range(40)]
        self.assertGreater(track[-1], 0.75)  # It caught up with the jump
        self.assertGreater(track[23], 0.4)  # ...quickly, not slowly

    def test_the_landmark_smoother_resets_when_the_number_of_points_changes(self):
        smooth = geometry.Smoother()
        self.assertEqual(len(smooth([(0.1, 0.1)] * 21, 0.0)), 21)
        smooth([(0.2, 0.2)] * 21, 0.1)
        self.assertEqual(len(smooth([(0.3, 0.3)] * 5, 0.2)), 5)
        smooth.reset()
        self.assertEqual(smooth.filters, [])

    def test_head_turn_angles(self):
        identity = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        self.assertEqual([round(a) for a in geometry.rotation_angles(identity)], [0, 0, 0])
        t = np.radians(30)
        turned = [
            [np.cos(t), 0, np.sin(t), 0],
            [0, 1, 0, 0],
            [-np.sin(t), 0, np.cos(t), 0],
            [0, 0, 0, 1],
        ]
        yaw, pitch, roll = geometry.rotation_angles(turned)
        self.assertAlmostEqual(abs(yaw), 30, delta=1)
        self.assertAlmostEqual(pitch, 0, delta=1)
        self.assertAlmostEqual(roll, 0, delta=1)


class GestureTests(unittest.TestCase):
    def looks(self, label, score=0.9, hand="Right"):
        return {hand: (label, score)}

    def test_a_gesture_needs_several_looks_in_a_row_and_fires_once(self):
        filt = gestures.GestureFilter(min_frames=4)
        events = [filt.update(self.looks("Thumb_Up"), t) for t in (0.0, 0.1, 0.2)]
        self.assertEqual(events, [[], [], []])
        self.assertIsNone(filt.stable("Right"))
        fired = filt.update(self.looks("Thumb_Up"), 0.3)
        self.assertEqual([(e.hand, e.gesture) for e in fired], [("Right", "Thumb_Up")])
        self.assertEqual(filt.stable("Right"), "Thumb_Up")
        self.assertEqual(
            filt.update(self.looks("Thumb_Up"), 0.4), []
        )  # Holding it is not a new event

    def test_a_flickering_shape_never_becomes_a_gesture(self):
        filt = gestures.GestureFilter(min_frames=4)
        events = []
        for i, label in enumerate(["Thumb_Up", "Open_Palm"] * 10):
            events += filt.update(self.looks(label), i * 0.1)
        self.assertEqual(events, [])
        self.assertIsNone(filt.stable("Right"))

    def test_a_low_confidence_look_does_not_count_and_breaks_the_run(self):
        filt = gestures.GestureFilter(min_frames=3, min_score=0.6)
        events = []
        for i, score in enumerate([0.9, 0.9, 0.3, 0.9, 0.9]):
            events += filt.update(self.looks("Victory", score), i * 0.1)
        self.assertEqual(events, [])
        self.assertEqual(len(filt.update(self.looks("Victory", 0.9), 0.5)), 1)

    def test_cooldown_stops_repeats_but_a_later_one_fires(self):
        filt = gestures.GestureFilter(min_frames=2, release_frames=2, cooldown=1.5)
        fired = 0
        stamp = 0.0
        for cycle in range(3):
            for _ in range(2):
                fired += len(filt.update(self.looks("Open_Palm"), stamp))
                stamp += 0.1
            for _ in range(2):  # A different shape ends it
                filt.update(self.looks("Closed_Fist"), stamp)
                stamp += 0.1
        self.assertEqual(fired, 1)  # The two repeats came within the cooldown
        stamp += 2.0
        again = 0
        for _ in range(2):
            again += len(filt.update(self.looks("Open_Palm"), stamp))
            stamp += 0.1
        self.assertEqual(again, 1)

    def test_one_odd_look_does_not_end_a_stable_gesture_but_several_do(self):
        filt = gestures.GestureFilter(min_frames=2, release_frames=3)
        filt.update(self.looks("Open_Palm"), 0.0)
        filt.update(self.looks("Open_Palm"), 0.1)
        filt.update(self.looks(None), 0.2)
        self.assertEqual(filt.stable("Right"), "Open_Palm")
        filt.update(self.looks("Open_Palm"), 0.3)
        self.assertEqual(filt.stable("Right"), "Open_Palm")
        for i in range(3):
            filt.update(self.looks("None"), 0.4 + i * 0.1)
        self.assertIsNone(filt.stable("Right"))

    def test_hands_are_tracked_separately_and_a_hand_that_leaves_is_forgotten(self):
        filt = gestures.GestureFilter(min_frames=2)
        for t in (0.0, 0.1):
            fired = filt.update({"Left": ("Victory", 0.9), "Right": ("Thumb_Up", 0.9)}, t)
        self.assertEqual(
            {(e.hand, e.gesture) for e in fired}, {("Left", "Victory"), ("Right", "Thumb_Up")}
        )
        filt.update({"Left": ("Victory", 0.9)}, 0.2)
        self.assertIsNone(filt.stable("Right"))
        self.assertEqual(filt.stable("Left"), "Victory")

    def test_names_are_in_thai(self):
        self.assertEqual(gestures.gesture_name("Thumb_Up"), "ยกนิ้วโป้ง")
        self.assertEqual(gestures.gesture_name("Open_Palm"), "ฝ่ามือเปิด")
        self.assertEqual(gestures.gesture_name(None), "")
        self.assertEqual(gestures.gesture_name("Something"), "Something")

    def test_a_wave_is_an_open_hand_going_side_to_side(self):
        wave = gestures.WaveDetector()
        fired = [
            wave.update(0.5 + 0.1 * np.sin(2 * np.pi * 1.6 * (i / 10)), i / 10, True)
            for i in range(16)
        ]
        self.assertEqual(sum(fired), 1)
        slow = gestures.WaveDetector()
        self.assertFalse(
            any(slow.update(0.3 + 0.02 * i, i / 10, True) for i in range(16))
        )  # A drift
        jitter = gestures.WaveDetector()
        rng = np.random.default_rng(2)
        self.assertFalse(
            any(jitter.update(0.5 + rng.normal(0, 0.01), i / 10, True) for i in range(40))
        )
        fist = gestures.WaveDetector()
        self.assertFalse(
            any(
                fist.update(0.5 + 0.1 * np.sin(2 * np.pi * 1.6 * (i / 10)), i / 10, False)
                for i in range(16)
            )
        )

    def test_arms_raised_counts_wrists_above_shoulders_and_ignores_unseen_ones(self):
        points = [(0.5, 0.5, 1.0)] * 33
        points[11], points[12] = (0.4, 0.5, 1.0), (0.6, 0.5, 1.0)
        points[15], points[16] = (0.3, 0.3, 0.9), (0.7, 0.7, 0.9)
        self.assertEqual(gestures.arms_raised(points).raised, 1)
        points[16] = (0.7, 0.3, 0.9)
        self.assertEqual(gestures.arms_raised(points).raised, 2)
        points[16] = (0.7, 0.3, 0.2)  # The wrist is not really seen
        self.assertEqual(gestures.arms_raised(points).raised, 1)
        self.assertFalse(gestures.arms_raised([(0, 0, 1)] * 5).seen)

    def test_a_pose_must_hold_before_it_counts(self):
        pose = gestures.PoseFilter(min_frames=3)
        self.assertEqual([pose.update(2) for _ in range(4)], [0, 0, 2, 2])
        self.assertEqual([pose.update(0) for _ in range(3)], [2, 2, 0])
        self.assertEqual([pose.update(v) for v in (1, 0, 1, 0)], [0, 0, 0, 0])


# --- the analyzer with stand-in trackers ------------------------------------------------------------------


class FakeTracker:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []
        self.closed = False

    def detect(self, rgb, stamp):
        self.calls.append(stamp)
        item = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(item, Exception):
            raise item
        return item

    def close(self):
        self.closed = True


class Factory:
    def __init__(self, **by_layer):
        self.by_layer, self.made = by_layer, []

    def __call__(self, layer, settings):
        made = self.by_layer[layer]
        if isinstance(made, Exception):
            raise made
        self.made.append(layer)
        return made


def raw_hand(out=(), label="Right", gesture=None, score=0.9):
    return RawHand(label, 0.95, hand(out, label), gesture, score)


BLANK = np.zeros((48, 64, 3), np.uint8)


class AnalyzerTests(unittest.TestCase):
    def setUp(self):
        self.now = [100.0]
        self.clock = lambda: self.now[0]

    def run_pictures(self, analyzer, settings, count, step=0.125):
        out = []
        for _ in range(count):
            out.append(analyzer.process(BLANK, settings))
            self.now[0] += step
        return out

    def test_only_the_layers_that_are_on_are_made_and_run(self):
        hands, pose = FakeTracker([[]]), FakeTracker([None])
        factory = Factory(hands=hands, pose=pose, face=FakeTracker([None]))
        analyzer = Analyzer(factory, self.clock)
        result = analyzer.process(BLANK, Settings(frozenset({"hands"})))
        self.assertEqual(factory.made, ["hands"])
        self.assertEqual(len(hands.calls), 1)
        self.assertEqual(pose.calls, [])
        self.assertEqual(result.layers, ("hands",))
        self.assertEqual(set(result.latency), {"hands"})
        self.assertEqual((result.width, result.height), (64, 48))

    def test_hand_control_receives_world_geometry_and_keeps_image_coordinates(self):
        points = hand(("index",))
        world_points = tuple((x / 4, y / 4, i / 1000) for i, (x, y) in enumerate(points))
        raw = RawHand("Right", 0.9, points, world_points=world_points)
        analyzer = Analyzer(Factory(hands=FakeTracker([[raw]])), self.clock)
        result = analyzer.process(BLANK, Settings(frozenset({"hands"}), "control"))
        self.assertEqual(result.hands[0].world_points, world_points)
        self.assertEqual(result.hands[0].points, points)

    def test_hand_control_keeps_a_hand_through_a_missed_picture_and_a_wrong_side(self):
        def seen(x, label="Right"):
            return [RawHand(label, 0.9, [(a + x, b) for a, b in hand(("index",))])]

        pictures = [seen(0.0)] * 4 + [seen(0.02, "Left"), [], seen(0.02, "Left")]
        analyzer = Analyzer(Factory(hands=FakeTracker(pictures)), self.clock)
        results = self.run_pictures(
            analyzer, Settings(frozenset({"hands"}), "control"), len(pictures), 1 / 30
        )
        rest = results[0].hands[0].points[8][0]
        for result in (results[4], results[6]):
            (found,) = result.hands
            self.assertEqual(found.label, "Right")
            self.assertLess(found.points[8][0], rest + 0.0199)  # Still smoothed
        self.assertEqual(results[5].hands, [])

    def test_times_given_to_the_models_always_rise_even_if_the_clock_stands_still(self):
        hands = FakeTracker([[]])
        analyzer = Analyzer(Factory(hands=hands), self.clock)
        for _ in range(5):
            analyzer.process(BLANK, Settings(frozenset({"hands"})))
        self.assertEqual(hands.calls, sorted(set(hands.calls)))
        self.assertEqual(len(hands.calls), 5)

    def test_turning_a_layer_off_gives_its_model_back(self):
        hands = FakeTracker([[]])
        analyzer = Analyzer(Factory(hands=hands), self.clock)
        analyzer.process(BLANK, Settings(frozenset({"hands"})))
        self.assertFalse(hands.closed)
        analyzer.process(BLANK, Settings(frozenset()))
        self.assertTrue(hands.closed)
        self.assertEqual(analyzer.trackers, {})

    def test_a_missing_model_is_reported_and_the_other_layers_still_work(self):
        factory = Factory(
            hands=ModelMissing("gestures"), pose=FakeTracker([RawPose([(0.5, 0.5, 1.0)] * 33)])
        )
        analyzer = Analyzer(factory, self.clock)
        result = analyzer.process(BLANK, Settings(frozenset({"hands", "pose"})))
        self.assertEqual(result.problems, {"hands": "model_missing:gestures"})
        self.assertIsNotNone(result.pose)
        again = analyzer.process(BLANK, Settings(frozenset({"hands", "pose"})))
        self.assertEqual(again.problems, {"hands": "model_missing:gestures"})
        analyzer.process(
            BLANK, Settings(frozenset({"pose"}))
        )  # Switched off: the problem is forgotten
        self.assertEqual(analyzer.problems, {})

    def test_a_tracker_that_fails_is_closed_and_does_not_stop_the_rest(self):
        broken = FakeTracker([RuntimeError("boom")])
        factory = Factory(hands=broken, pose=FakeTracker([None]))
        analyzer = Analyzer(factory, self.clock)
        result = analyzer.process(BLANK, Settings(frozenset({"hands", "pose"})))
        self.assertEqual(result.problems["hands"], "error:RuntimeError")
        self.assertTrue(broken.closed)
        self.assertIn("pose", result.latency)

    def test_a_model_that_will_not_load_is_a_problem_not_a_crash(self):
        analyzer = Analyzer(Factory(face=OSError("bad file")), self.clock)
        result = analyzer.process(BLANK, Settings(frozenset({"face"})))
        self.assertEqual(result.problems, {"face": "load_failed:OSError"})

    def test_fingers_palm_and_the_gesture_become_stable_after_several_pictures(self):
        thumbs = [raw_hand(("thumb",), gesture="Thumb_Up")]
        analyzer = Analyzer(Factory(hands=FakeTracker([thumbs])), self.clock)
        results = self.run_pictures(analyzer, Settings(frozenset({"hands"})), 5)
        first, last = results[0].hands[0], results[-1].hands[0]
        self.assertEqual((first.label, first.count, first.fingers["thumb"]), ("Right", 1, True))
        self.assertTrue(first.palm_faces_camera)
        self.assertIsNone(first.stable)
        self.assertEqual(last.stable, "Thumb_Up")
        self.assertEqual([e for r in results for e in r.events], ["gesture:Right:Thumb_Up"])

    def test_two_hands_get_their_own_keys_and_a_second_hand_of_one_side_does_not_overwrite(self):
        two = [
            raw_hand(("index",), "Left"),
            raw_hand((), "Right"),
            raw_hand(("index", "middle"), "Right"),
        ]
        analyzer = Analyzer(Factory(hands=FakeTracker([two])), self.clock)
        result = analyzer.process(BLANK, Settings(frozenset({"hands"})))
        self.assertEqual([h.key for h in result.hands], ["Left", "Right", "Right2"])
        self.assertEqual([h.count for h in result.hands], [1, 0, 2])

    def test_a_pinch_is_recognised_with_its_own_label(self):
        points = hand(("index",))
        points[4] = (points[8][0] + 0.01, points[8][1] + 0.02)
        pinching = [RawHand("Right", 0.9, points, "None", 0.0)]
        analyzer = Analyzer(Factory(hands=FakeTracker([pinching])), self.clock)
        results = self.run_pictures(analyzer, Settings(frozenset({"hands"})), 6)
        self.assertTrue(results[-1].hands[0].pinching)
        self.assertEqual(results[-1].hands[0].stable, "Pinch")
        self.assertIn("gesture:Right:Pinch", [e for r in results for e in r.events])

    def test_a_wave_becomes_a_gesture(self):
        analyzer = Analyzer(Factory(hands=FakeTracker([[]])), self.clock)
        frames = []
        for i in range(30):
            x = 0.5 + 0.12 * np.sin(2 * np.pi * 1.6 * i * 0.1)
            points = [
                (px - 0.5 + x, py) for px, py in hand(("thumb", "index", "middle", "ring", "pinky"))
            ]
            frames.append([RawHand("Right", 0.9, points, "Open_Palm", 0.9)])
        analyzer.trackers["hands"] = SimpleNamespace(
            detect=lambda rgb, stamp, it=iter(frames): next(it), close=lambda: None
        )
        events = []
        for _ in frames:
            events += analyzer.process(BLANK, Settings(frozenset({"hands"}))).events
            self.now[0] += 0.1
        self.assertIn("gesture:Right:Wave", events)

    def test_the_hand_that_leaves_is_forgotten(self):
        tracker = FakeTracker(
            [
                [raw_hand(("thumb",), gesture="Thumb_Up")],
                [raw_hand(("thumb",), gesture="Thumb_Up")],
                [],
                [],
            ]
        )
        analyzer = Analyzer(Factory(hands=tracker), self.clock)
        self.run_pictures(analyzer, Settings(frozenset({"hands"})), 4)
        self.assertEqual(analyzer.smoothers, {})
        self.assertEqual(analyzer.previous, {})
        self.assertEqual(analyzer.gesture_filter.tracks, {})

    def test_the_body_and_the_face(self):
        points = [(0.5, 0.5, 1.0)] * 33
        points[11], points[12] = (0.4, 0.5, 1.0), (0.6, 0.5, 1.0)
        points[15], points[16] = (0.3, 0.3, 0.9), (0.7, 0.3, 0.9)
        t = np.radians(40)
        matrix = [
            [np.cos(t), 0, np.sin(t), 0],
            [0, 1, 0, 0],
            [-np.sin(t), 0, np.cos(t), 0],
            [0, 0, 0, 1],
        ]
        straight = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
        face_away, face_front = (
            RawFace([(0.5, 0.5)] * 478, matrix),
            RawFace([(0.5, 0.5)] * 478, straight),
        )
        analyzer = Analyzer(
            Factory(pose=FakeTracker([RawPose(points)]), face=FakeTracker([face_away, face_front])),
            self.clock,
        )
        settings = Settings(frozenset({"pose", "face"}))
        results = self.run_pictures(analyzer, settings, 5)
        self.assertEqual(results[0].pose.raised, 2)
        self.assertEqual(results[0].pose.stable_raised, 0)  # Not held long enough yet
        self.assertEqual(results[-1].pose.stable_raised, 2)
        self.assertFalse(results[0].face.facing_camera)
        self.assertTrue(results[1].face.facing_camera)
        self.assertEqual(len(results[1].face.points), 478)

    def test_no_pose_and_no_face_are_just_none(self):
        analyzer = Analyzer(Factory(pose=FakeTracker([None]), face=FakeTracker([None])), self.clock)
        result = analyzer.process(BLANK, Settings(frozenset({"pose", "face"})))
        self.assertEqual((result.pose, result.face), (None, None))


# --- models and the worker --------------------------------------------------------------------------------------


class Reply:
    def __init__(self, data, length=None):
        self.data, self.position = data, 0
        self.headers = {"Content-Length": str(len(data) if length is None else length)}

    def read(self, size):
        chunk = self.data[self.position : self.position + size]
        self.position += size
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class ModelStoreTests(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        self.folder = Path(self.base.name) / "models"

    def store(self, data, length=None):
        self.requests = []

        def opener(request, timeout=0):
            self.requests.append(request.full_url)
            return Reply(data, length)

        return ModelStore(self.folder, opener)

    def test_the_official_files_and_their_sizes(self):
        self.assertEqual(
            set(models.MODELS),
            {"hands", "gestures", "pose", "face", "objects", *models.VLM_KEYS},
        )
        for key, model in models.MODELS.items():
            if key == "objects" or key in models.VLM_KEYS:
                continue
            self.assertTrue(
                (models.BASE + model.path).startswith(
                    "https://storage.googleapis.com/mediapipe-models/"
                )
            )
            self.assertTrue(model.filename.endswith(".task"))
        self.assertEqual(models.total_megabytes(), 308.8)
        self.assertEqual(models.total_megabytes(["pose", "face"]), 9.6)

    def test_a_download_is_checked_and_kept_under_its_real_name(self):
        data = os.urandom(2_500_000)
        store = self.store(data)
        seen = []
        path = store.download("pose", lambda done, total: seen.append((done, total)))
        self.assertEqual(path.read_bytes(), data)
        self.assertEqual(seen[-1], (len(data), len(data)))
        self.assertTrue(store.has("pose"))
        self.assertEqual(
            store.missing(), ["hands", "gestures", "face", "objects", *models.VLM_KEYS]
        )
        self.assertEqual(self.requests, [models.BASE + models.MODELS["pose"].path])
        self.assertFalse(list(self.folder.glob("*.part")))

    def test_the_object_model_comes_from_the_yolox_release_and_must_match_its_checksum(self):
        import hashlib

        data = os.urandom(2_000_000)
        model = models.MODELS["objects"]
        self.assertTrue(
            model.url.startswith("https://github.com/Megvii-BaseDetection/YOLOX/releases/")
        )
        self.assertEqual(len(model.sha256), 64)
        self.assertIn("Apache-2.0", model.licence)
        # A file that does not match the pinned checksum is refused and nothing is kept.
        store = self.store(data)
        with self.assertRaises(OSError) as caught:
            store.download("objects")
        self.assertIn("checksum", str(caught.exception))
        self.assertEqual(list(self.folder.glob("*")), [])
        # The same file with its checksum pinned is accepted, and the request went to the release address.
        pinned = models.ModelFile(
            "objects", "yolox_tiny.onnx", "", 19.3, "x", model.url, hashlib.sha256(data).hexdigest()
        )
        with patch.dict(models.MODELS, {"objects": pinned}):
            store.download("objects")
        self.assertTrue(store.has("objects"))
        self.assertEqual(self.requests[-1], model.url)

    def test_a_redirect_to_another_host_is_refused(self):
        class Elsewhere(Reply):
            def geturl(self):
                return "https://evil.example/yolox_tiny.onnx"

        def opener(request, timeout=0):
            return Elsewhere(os.urandom(2_000_000), None)

        with self.assertRaises(OSError) as caught:
            ModelStore(self.folder, opener).download("objects")
        self.assertIn("not allowed", str(caught.exception))
        self.assertEqual(list(self.folder.glob("*")), [])

    def test_a_cut_off_or_tiny_download_leaves_nothing_behind(self):
        for data, length in ((os.urandom(2_000_000), 3_000_000), (b"tiny", None)):
            store = self.store(data, length)
            with self.assertRaises(OSError):
                store.download("face")
            self.assertFalse(store.has("face"))
            self.assertEqual(list(self.folder.glob("*")), [])

    def test_a_network_error_is_an_oserror_and_only_the_official_host_is_allowed(self):
        def broken(request, timeout=0):
            raise OSError("offline")

        with self.assertRaises(OSError):
            ModelStore(self.folder, broken).download("hands")
        with patch.object(models, "BASE", "http://example.com/"), self.assertRaises(OSError):
            self.store(b"x" * 2_000_000).download("hands")
        self.assertEqual(self.requests, [])

    def test_the_downloader_thread_fetches_only_what_is_missing_and_reports_errors(self):
        app = QApplication.instance() or QApplication([])
        store = self.store(os.urandom(1_500_000))
        store.download("pose")
        results = {}
        thread = models.Downloader(store, ["pose", "face", "nonsense"])
        thread.finished_all.connect(lambda ok, errors: results.update(ok=ok, errors=errors))
        thread.start()
        end = time.time() + 10
        while "ok" not in results and time.time() < end:
            app.processEvents()
            time.sleep(0.01)
        thread.wait(2000)
        self.assertEqual(results, {"ok": ["face"], "errors": {}})
        self.assertEqual(len(self.requests), 2)  # The pose file was not fetched again


class WorkerTests(unittest.TestCase):
    def test_the_picture_given_to_the_models_is_the_mirror_view_in_rgb(self):
        frame = np.zeros((4, 6, 3), np.uint8)
        frame[:, :3] = (0, 0, 255)  # BGR red on the left
        frame[:, 3:] = (255, 0, 0)  # BGR blue on the right
        rgb = AnalysisWorker.prepare(frame)
        self.assertEqual(tuple(rgb[0, 5]), (255, 0, 0))  # Red moved to the right
        self.assertEqual(tuple(rgb[0, 0]), (0, 0, 255))
        self.assertTrue(rgb.flags["C_CONTIGUOUS"])

    def test_the_thread_takes_the_newest_picture_only_once_and_gives_the_models_back(self):
        app = QApplication.instance() or QApplication([])
        frames = {"stamp": 1.0}
        results, closed = [], []

        class Fake(Analyzer):
            def close(self):
                closed.append(True)

        def newest():
            return BLANK.copy(), frames["stamp"]

        analyzer = Fake(Factory(hands=FakeTracker([[]])))
        worker = AnalysisWorker(
            newest, lambda: analyzer, lambda: Settings(frozenset({"hands"}), "premium")
        )
        worker.analysis.connect(results.append)
        worker.start()
        deadline = time.time() + 5
        while len(results) < 1 and time.time() < deadline:
            app.processEvents()
            time.sleep(0.01)
        time.sleep(0.4)  # The same picture stays the newest: it must not be analysed again
        app.processEvents()
        self.assertEqual(len(results), 1)
        frames["stamp"] = 2.0
        deadline = time.time() + 5
        while len(results) < 2 and time.time() < deadline:
            app.processEvents()
            time.sleep(0.01)
        self.assertEqual(len(results), 2)
        worker.stop()
        self.assertEqual(closed, [True])
        self.assertFalse(worker.isRunning())

    def test_a_thread_with_nothing_switched_on_does_no_analysis(self):
        calls = []
        worker = AnalysisWorker(
            lambda: calls.append(1), lambda: Analyzer(Factory()), lambda: Settings()
        )
        worker.start()
        time.sleep(0.4)
        worker.stop()
        self.assertEqual(calls, [])


# --- the whole thing in the window, with simulated pictures ----------------------------------------------------


class FakeCamera:
    def __init__(self, w=640, h=480):
        self.size, self.released, self.n = (w, h), False, 0

    def isOpened(self):  # noqa: N802
        return not self.released

    def read(self):
        time.sleep(0.01)
        self.n += 1
        frame = np.zeros((self.size[1], self.size[0], 3), np.uint8)
        frame[:, : self.size[0] // 2] = (0, 0, 255)
        return True, frame

    def release(self):
        self.released = True


def until(condition, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        QApplication.processEvents()
        if condition():
            return True
        time.sleep(0.01)
    return False


class WindowCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        patcher = patch.multiple(camera_module, RECONNECT_WAITS=(0.01,), MAX_READ_FAILURES=3)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.store = Storage(base / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        for name, value in {
            "reply_sound": "0",
            "music_island": "0",
            "camera_fps": "30",
            "camera_permission": "always",
        }.items():
            self.store.set_preference(name, value)
        folder = patch.object(
            MainWindow, "code_data_dir", staticmethod(lambda: base / "app" / "code")
        )
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Test-{uuid4()}"))
        self.window.resized.timeout.disconnect()  # Some tests lay it out larger than the pretend screen
        self.window.motion_enabled = False
        self.window.show()
        self.addCleanup(self.window.close)
        self.camera = self.window.camera
        self.opened = []
        self.camera.factory = lambda i, w, h, f: (
            self.opened.append(FakeCamera(w, h)) or self.opened[-1]
        )
        self.camera.lister = lambda: [camera_module.CameraInfo(0, "Fake")]
        self.addCleanup(self.camera.shutdown)
        self.vision = self.camera.vision
        self.trackers = {
            "hands": FakeTracker([[raw_hand(("thumb",), gesture="Thumb_Up")]]),
            "pose": FakeTracker([None]),
            "face": FakeTracker([None]),
        }
        self.vision.factory = lambda layer, settings: self.trackers[layer]

    def go_live(self):
        self.camera.open("test")
        self.assertTrue(until(lambda: self.camera.state == "live"))


class VisionControllerTests(WindowCase):
    def test_nothing_is_analysed_until_a_layer_is_on_and_the_camera_is_live(self):
        self.vision.set_layer("hands", True)
        self.assertIsNone(self.vision.worker)  # The camera is closed
        self.go_live()
        self.assertIsNotNone(self.vision.worker)
        self.assertTrue(until(lambda: self.vision.last is not None))
        self.assertEqual(self.vision.last.layers, ("hands",))
        self.assertEqual(len(self.vision.last.hands), 1)
        self.assertEqual(self.trackers["pose"].calls, [])  # Not asked for

    def test_closing_the_camera_stops_the_analysis_and_returns_the_models(self):
        self.vision.set_layer("hands", True)
        self.go_live()
        self.assertTrue(until(lambda: self.vision.last is not None))
        self.camera.close("test")
        self.assertIsNone(self.vision.worker)
        self.assertIsNone(self.vision.last)
        self.assertTrue(self.trackers["hands"].closed)

    def test_a_thread_that_is_slow_to_stop_is_never_destroyed_while_it_runs(self):
        import shiboken6

        release = threading.Event()
        tracker = self.trackers["hands"]
        real_close = tracker.close

        def slow_close():  # A model that is slow to give back
            release.wait(5)
            real_close()

        tracker.close = slow_close
        self.vision.set_layer("hands", True)
        self.go_live()
        self.assertTrue(until(lambda: self.vision.last is not None))
        slow = self.vision.worker
        began = time.monotonic()
        self.vision.stop(wait=False)  # The window must not wait for it
        self.assertLess(time.monotonic() - began, 0.5)
        self.assertTrue(shiboken6.isValid(slow))
        self.assertTrue(
            slow.isRunning()
        )  # Still giving the model back: not deleted under its own feet
        release.set()
        self.assertTrue(until(lambda: not shiboken6.isValid(slow)))  # Deleted once it is done

    def test_layers_can_be_switched_while_the_camera_runs_and_the_model_is_returned(self):
        self.go_live()
        self.assertIsNone(self.vision.worker)
        self.vision.set_layer("pose", True)
        self.vision.set_layer("hands", True)
        self.assertTrue(
            until(lambda: self.vision.last is not None and "hands" in self.vision.last.layers)
        )
        self.vision.set_layer("hands", False)
        self.assertTrue(until(lambda: self.trackers["hands"].closed))
        self.assertTrue(
            until(lambda: self.vision.last is not None and self.vision.last.layers == ("pose",))
        )
        self.vision.set_layer("pose", False)
        self.assertIsNone(self.vision.worker)

    def test_the_settings_the_thread_reads_are_a_snapshot_not_the_database(self):
        reads = []
        original = self.store.preference

        def spy(name, default=""):
            reads.append(threading.current_thread() is threading.main_thread())
            return original(name, default)

        self.vision.set_layer("hands", True)
        self.go_live()
        self.assertTrue(until(lambda: self.vision.last is not None))
        with patch.object(self.store, "preference", spy):
            time.sleep(0.5)
            QApplication.processEvents()
        self.assertTrue(all(reads), "the analysing thread read the database")

    def test_the_profile_sets_the_pace_and_changing_it_is_remembered(self):
        self.assertEqual(self.vision.profile, "balanced")
        self.vision.set_profile("eco")
        self.assertEqual(self.vision.settings().profile, "eco")
        self.vision.set_profile("nonsense")
        self.assertEqual(self.vision.profile, "eco")
        self.assertEqual(
            [
                (p.key, p.hertz, p.hands)
                for p in (analysis_module.PROFILES[k] for k in analysis_module.CHOOSABLE)
            ],
            [("eco", 4.0, 1), ("balanced", 8.0, 2), ("premium", 14.0, 2)],
        )

    def test_turning_a_layer_on_or_off_is_written_in_the_audit_trail(self):
        self.vision.set_layer("hands", True, "ทดสอบ")
        self.vision.set_layer("hands", True, "ทดสอบ")  # No change: no new line
        self.vision.set_layer("hands", False, "ทดสอบ")
        entries = [e for e in self.camera.audit.entries() if e["action"] == "analysis"]
        self.assertEqual(len(entries), 2)
        self.assertIn("เปิดการตรวจจับ", entries[1]["detail"])
        self.assertIn("ปิดการตรวจจับ", entries[0]["detail"])

    def test_nothing_is_saved_while_analysing(self):
        self.vision.set_layer("hands", True)
        self.go_live()
        self.assertTrue(until(lambda: self.vision.last is not None))
        self.camera.close("test")
        names = {p.name for p in self.camera.folder.rglob("*") if p.is_file()}
        self.assertEqual(names, {"audit.jsonl"})


class VisionPageTests(WindowCase):
    def setUp(self):
        super().setUp()
        self.window.nav["vision"].click()
        self.page = self.window.vision_page
        self.base_models = Path(self.base.name) / "models"
        self.vision.models = ModelStore(self.base_models, self.opener)
        self.requests = []

    def opener(self, request, timeout=0):
        self.requests.append(request.full_url)
        return Reply(os.urandom(1_200_000))

    def test_a_layer_without_its_model_asks_before_downloading_and_says_what(self):
        with patch.object(self.window, "confirm", return_value=False) as ask:
            self.page.layer_toggles["pose"].setChecked(True)
        self.assertFalse(self.page.layer_toggles["pose"].isChecked())
        body = ask.call_args.args[1]
        self.assertIn("pose_landmarker_lite.task", body)
        self.assertIn("storage.googleapis.com", body)
        self.assertIn("5.8 MB", body)
        self.assertEqual(self.requests, [])
        self.assertNotIn("pose", self.vision.layers())

    def test_a_yes_downloads_then_turns_the_layer_on_and_writes_it_down(self):
        with patch.object(self.window, "confirm", return_value=True):
            self.page.layer_toggles["pose"].setChecked(True)
        self.assertTrue(
            until(lambda: self.page.downloader is None and "pose" in self.vision.layers())
        )
        self.assertTrue(self.vision.models.has("pose"))
        self.assertTrue(self.page.layer_toggles["pose"].isChecked())
        self.assertEqual(self.requests, [models.BASE + models.MODELS["pose"].path])
        details = " ".join(
            e["detail"]
            for e in self.camera.audit.entries()
            if e["action"] in {"download", "analysis"}
        )
        self.assertIn("pose_landmarker_lite.task", details)
        self.assertIn("ดาวน์โหลดเสร็จแล้ว", self.page.detect_note.text())

    def test_a_failed_download_says_so_and_does_not_turn_anything_on(self):
        def broken(request, timeout=0):
            raise OSError("offline")

        self.vision.models.opener = broken
        with patch.object(self.window, "confirm", return_value=True):
            self.page.layer_toggles["face"].setChecked(True)
        self.assertTrue(until(lambda: self.page.downloader is None))
        self.assertIn("ดาวน์โหลดไม่สำเร็จ", self.page.detect_note.text())
        self.assertNotIn("face", self.vision.layers())
        self.assertTrue(any(e["action"] == "error" for e in self.camera.audit.entries()))

    def test_with_the_model_present_the_toggle_just_turns_the_layer_on(self):
        for key in ("gestures",):
            self.vision.models.folder.mkdir(parents=True, exist_ok=True)
            self.vision.models.path(key).write_bytes(os.urandom(1_100_000))
        with patch.object(self.window, "confirm", side_effect=AssertionError("asked")):
            self.page.layer_toggles["hands"].setChecked(True)
        self.assertIn("hands", self.vision.layers())

    def test_what_is_seen_is_described_in_thai_and_nothing_invented(self):
        points = [(0.5, 0.5, 1.0)] * 33
        found = Analysis(1.0, 640, 480, ("hands", "pose", "face"))
        self.page.show_seen(None)
        self.assertEqual(self.page.seen.text(), "")
        self.vision.set_layer("hands", True)
        self.vision.set_layer("pose", True)
        self.vision.set_layer("face", True)
        self.page.show_seen(found)
        text = self.page.seen.text()
        self.assertIn("ไม่เห็นมือ", text)
        self.assertIn("ไม่เห็นร่างกาย", text)
        self.assertIn("ไม่เห็นใบหน้า", text)
        raw = raw_hand(("index", "middle"), "Left", "Victory")
        found.hands = [
            analysis_module.HandInfo(
                "Left",
                "Left",
                0.9,
                raw.points,
                geometry.fingers(raw.points),
                2,
                True,
                "Victory",
                0.9,
                "Victory",
            )
        ]
        found.pose = analysis_module.PoseInfo(points, 1, 1)
        found.face = analysis_module.FaceInfo([(0.5, 0.5)] * 478, True, (1.0, 2.0, 0.0))
        found.latency = {"hands": 12.5}
        self.page.show_seen(found)
        text = self.page.seen.text()
        self.assertIn("มือซ้าย: 2 นิ้ว (ชี้ กลาง) · ฝ่ามือหันเข้ากล้อง · ท่า: ชูสองนิ้ว", text)
        self.assertIn("ยกแขน 1 ข้าง", text)
        self.assertIn("ไม่ระบุตัวตน", text)
        self.assertIn("มือและท่าทาง 12.5 ms", text)

    def test_the_overlay_follows_the_mirror_setting_and_is_drawn_only_when_wanted(self):
        self.assertEqual(place((0.25, 0.5), True, 10, 20, 400, 200), (110.0, 120.0))
        self.assertEqual(place((0.25, 0.5), False, 10, 20, 400, 200), (310.0, 120.0))
        self.vision.set_layer("hands", True)
        self.go_live()
        self.assertTrue(until(lambda: self.vision.last is not None))
        self.assertTrue(until(lambda: self.page.preview.image is not None))
        self.assertFalse(self.page.preview.grab().isNull())
        self.vision.set_overlay(False)
        self.assertFalse(self.vision.overlay)
        self.assertFalse(self.page.preview.grab().isNull())
        self.vision.set_overlay(True)
        self.camera.set_option("mirror", False)
        self.assertFalse(self.page.preview.grab().isNull())

    def test_the_object_layer_asks_naming_the_yolox_file_its_source_and_its_licence(self):
        self.assertIn("objects", self.page.layer_toggles)
        with patch.object(self.window, "confirm", return_value=False) as ask:
            self.page.layer_toggles["objects"].setChecked(True)
        body = ask.call_args.args[1]
        self.assertIn("yolox_tiny.onnx", body)
        self.assertIn("github.com/Megvii-BaseDetection/YOLOX", body)
        self.assertIn("Apache-2.0", body)
        self.assertIn("19.3 MB", body)
        self.assertEqual(self.requests, [])
        self.assertNotIn("objects", self.vision.layers())

    def test_objects_in_view_are_listed_boxed_and_the_object_held_is_named(self):
        from fairy.camera.objects import ObjectInfo, thai_name

        self.vision.set_layer("hands", True)  # The page shows nothing while every layer is off
        found = analysis_module.Analysis(1.0, 64, 48, ("hands", "objects"))
        cup = ObjectInfo(1, "cup", thai_name("cup"), 0.9, (0.2, 0.2, 0.4, 0.5), 5, True)
        person = ObjectInfo(2, "person", thai_name("person"), 0.8, (0.5, 0.1, 0.9, 0.9), 5, True)
        found.objects = [person, cup]
        found.holding = [(cup, "Right")]
        self.page.show_seen(found)
        text = self.page.seen.text()
        self.assertIn("เห็นวัตถุ: คน, ถ้วย/แก้ว", text)
        self.assertIn("ตำแหน่งของมือขวาทับกับ “ถ้วย/แก้ว”", text)
        empty = analysis_module.Analysis(2.0, 64, 48, ("objects",))
        self.page.show_seen(empty)
        self.assertIn("ยังไม่เห็นวัตถุที่รู้จัก", self.page.seen.text())
        # Drawing the boxes over the preview does not fail, mirrored or not.
        self.go_live()
        self.assertTrue(until(lambda: self.page.preview.image is not None))
        self.vision.last = found
        self.assertFalse(self.page.preview.grab().isNull())
        self.camera.set_option("mirror", False)
        self.assertFalse(self.page.preview.grab().isNull())

    def test_the_page_fits_any_window_stacking_the_settings_under_the_picture_when_narrow(self):
        page = self.page

        def check(width, height, stacked):
            self.window.resize(width, height)
            until(lambda: page.stacked is stacked)
            QApplication.processEvents()
            viewport = page.page_scroll.viewport()
            content = page.page_scroll.widget()
            # Nothing runs past the right edge: the page is never wider than its window...
            self.assertLessEqual(content.width(), viewport.width())
            # ...and the settings column is never wider than the room it is given.
            self.assertLessEqual(page.side_holder.width(), page.side_scroll.viewport().width() + 1)
            return viewport, content

        # Wide: side by side, the page fits the window and the camera button is in view.
        viewport, content = check(1366, 768, False)
        self.assertEqual(content.height(), viewport.height())
        bottom = page.toggle.mapTo(content, page.toggle.rect().bottomLeft()).y()
        self.assertLessEqual(bottom, viewport.height())
        # Narrow (1366x768 at 150 %: about 911x512): stacked, the page scrolls to reach the settings.
        viewport, content = check(911, 512, True)
        self.assertGreater(content.height(), viewport.height())
        self.assertGreaterEqual(page.preview.height(), 200)
        self.assertGreater(
            page.side_scroll.mapTo(content, page.side_scroll.rect().topLeft()).y(),
            page.preview.mapTo(content, page.preview.rect().bottomLeft()).y(),
        )
        # And back.
        check(1366, 768, False)

    def test_the_local_vision_model_switch_asks_naming_its_files_source_and_limits(self):
        with patch.object(self.window, "confirm", return_value=False) as ask:
            self.page.vlm_toggle.setChecked(True)
        body = ask.call_args.args[1]
        for needle in (
            "smolvlm2_vision_int8.onnx",
            "smolvlm2_decoder_int8.onnx",
            "huggingface.co/HuggingFaceTB/SmolVLM2-256M-Video-Instruct",
            "Apache-2.0",
            "263.7 MB",
            "ภาษาอังกฤษ",
        ):
            self.assertIn(needle, body)
        self.assertFalse(self.page.vlm_toggle.isChecked())  # Declined: it stays off
        self.assertEqual(self.requests, [])
        self.assertFalse(self.vision.vlm_on())

    def test_a_yes_downloads_the_vlm_files_then_switches_it_on(self):
        plain = {k: replace(m, sha256="") for k, m in models.MODELS.items()}
        with (
            patch.dict(models.MODELS, plain),
            patch.object(self.window, "confirm", return_value=True),
        ):
            self.page.vlm_toggle.setChecked(True)
            self.assertTrue(
                until(
                    lambda: (
                        self.page.downloader is None
                        and self.vision.store.preference("vision_vlm") == "1"
                    )
                )
            )
        self.assertEqual(len(self.requests), 4)
        self.assertTrue(all("huggingface.co/HuggingFaceTB" in url for url in self.requests))
        self.assertTrue(self.vision.vlm_on())
        self.assertTrue(self.page.vlm_toggle.isChecked())
        self.vision.set_vlm(False)
        self.assertFalse(self.vision.vlm_on())
        details = " ".join(
            e["detail"]
            for e in self.camera.audit.entries()
            if e["action"] in {"download", "analysis"}
        )
        self.assertIn("smolvlm2_vision_int8.onnx", details)
        self.assertIn("โมเดลมองภาพในเครื่อง", details)

    def test_the_download_button_shows_what_is_still_missing(self):
        self.page.fill_detection()
        self.assertFalse(self.page.download_button.isHidden())
        self.assertIn(
            "37.3 MB", self.page.download_button.text()
        )  # gestures + pose + face + objects
        self.assertIn("Apache-2.0", self.page.models_note.text())
        self.vision.models.folder.mkdir(parents=True, exist_ok=True)
        for key in ("gestures", "pose", "face", "objects"):
            self.vision.models.path(key).write_bytes(os.urandom(1_100_000))
        self.page.fill_detection()
        self.assertTrue(self.page.download_button.isHidden())


# --- the real MediaPipe models (skipped when they are not installed or not downloaded) -------------------------


def real_models() -> ModelStore | None:
    if importlib.util.find_spec("mediapipe") is None:
        return None
    store = ModelStore(OWN_DATA / "vision" / "models")
    return store if not store.missing(["gestures", "pose", "face"]) else None


@unittest.skipUnless(real_models(), "Install mediapipe and download the models first")
class RealModelTests(unittest.TestCase):
    def test_real_trackers_load_run_on_pictures_with_nothing_in_them_and_close(self):
        store = real_models()
        analyzer = Analyzer(analysis_module.default_factory(store))
        settings = Settings(frozenset({"hands", "pose", "face"}), "balanced", True)
        blank = np.full((480, 640, 3), 90, np.uint8)
        noise = np.random.default_rng(0).integers(0, 255, (480, 640, 3), dtype=np.uint8)
        for picture in (blank, noise, blank):
            result = analyzer.process(picture, settings)
            self.assertEqual(result.problems, {})
            self.assertEqual((result.hands, result.pose, result.face), ([], None, None))
            self.assertEqual(set(result.latency), {"hands", "pose", "face"})
        analyzer.close()
        self.assertEqual(analyzer.trackers, {})

    def test_the_hand_only_model_works_without_the_gesture_model(self):
        store = real_models()
        if not store.has("hands"):
            self.skipTest("hand_landmarker.task is not downloaded")
        from fairy.camera.trackers import HandTracker

        tracker = HandTracker(store, gestures=False, hands=1)
        self.assertEqual(tracker.detect(np.full((240, 320, 3), 90, np.uint8), 1000), [])
        tracker.close()

    def test_a_missing_model_file_is_reported_by_name(self):
        from fairy.camera.trackers import PoseTracker

        with tempfile.TemporaryDirectory() as empty, self.assertRaises(ModelMissing) as caught:
            PoseTracker(ModelStore(empty))
        self.assertEqual(caught.exception.key, "pose")


if __name__ == "__main__":
    unittest.main()
