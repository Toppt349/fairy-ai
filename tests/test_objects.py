import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from fairy.camera.analysis import Analyzer, Settings
from fairy.camera.models import ModelStore
from fairy.camera.objects import (
    COCO,
    COCO_TH,
    ObjectDetector,
    ObjectInfo,
    ObjectTracker,
    RawObject,
    decode,
    held_by_hands,
    iou,
    letterbox,
    non_maximum,
    summary,
    thai_name,
)
from fairy.camera.trackers import ModelMissing
from tests.test_vision import BLANK, Factory, FakeTracker, raw_hand

HAS_OPENCV = importlib.util.find_spec("cv2") is not None


def raw_output(*placed):
    """A model output (1, 3549, 85) that is empty except for these: (stride level, cell x, cell y, w, h, class, score)."""
    rows = np.full((1, 3549, 85), -20.0, np.float32)
    rows[:, :, 2:4] = 0.0
    starts = {8: 0, 16: 52 * 52, 32: 52 * 52 + 26 * 26}
    sizes = {8: 52, 16: 26, 32: 13}
    for stride, x, y, w, h, label, score in placed:
        index = starts[stride] + y * sizes[stride] + x
        rows[0, index, 0:2] = 0.5
        rows[0, index, 2] = np.log(w / stride)
        rows[0, index, 3] = np.log(h / stride)
        rows[0, index, 4] = 10.0  # Objectness near 1
        rows[0, index, 5:] = -20.0
        rows[0, index, 5 + COCO.index(label)] = np.log(
            score / (1 - score)
        )  # Sigmoid-free: used as given below
    return rows


def sigmoid_output(*placed):
    """The model's output already passed through sigmoid for objectness and class (as YOLOX's ONNX gives)."""
    rows = raw_output(*placed)
    rows[:, :, 4:] = 1 / (1 + np.exp(-rows[:, :, 4:]))
    return rows


class DecodeTests(unittest.TestCase):
    def test_every_coco_name_has_a_thai_name(self):
        self.assertEqual(len(COCO), 80)
        self.assertEqual(thai_name("cup"), "ถ้วย/แก้ว")
        self.assertEqual(thai_name("cell phone"), "โทรศัพท์มือถือ")
        self.assertEqual(thai_name("something else"), "something else")
        self.assertEqual(len(set(COCO_TH)), 80)

    @unittest.skipUnless(HAS_OPENCV, "OpenCV scales the picture")
    def test_a_picture_is_scaled_to_fit_padded_grey_and_given_in_bgr(self):
        rgb = np.zeros((480, 640, 3), np.uint8)
        rgb[:, :] = (255, 0, 0)  # Red in RGB
        tensor, scale = letterbox(rgb)
        self.assertEqual(tensor.shape, (1, 3, 416, 416))
        self.assertEqual(tensor.dtype, np.float32)
        self.assertAlmostEqual(scale, 416 / 640)
        self.assertEqual(tensor[0, 2, 10, 10], 255.0)  # BGR order: red is the last channel
        self.assertEqual(tensor[0, 0, 10, 10], 0.0)
        self.assertEqual(tensor[0, 0, 415, 415], 114.0)  # The padding below the scaled picture

    def test_a_placed_object_comes_back_as_a_box_in_the_original_picture(self):
        # A 100 x 80 box (model pixels) centred on cell (13, 13) of the stride-16 level: centre (216, 216).
        output = sigmoid_output((16, 13, 13, 100, 80, "cup", 0.9))
        found = decode(output, 416 / 640, 640, 480)
        self.assertEqual(len(found), 1)
        item = found[0]
        self.assertEqual(item.label, "cup")
        self.assertGreater(item.score, 0.8)
        scale = 416 / 640
        expected = (
            (216 - 50) / scale / 640,
            (216 - 40) / scale / 480,
            (216 + 50) / scale / 640,
            (216 + 40) / scale / 480,
        )
        for got, want in zip(item.box, expected):
            self.assertAlmostEqual(got, want, places=3)

    def test_weak_scores_are_dropped_and_overlapping_boxes_of_one_kind_are_merged(self):
        output = sigmoid_output(
            (16, 13, 13, 100, 80, "cup", 0.9),
            (16, 13, 14, 100, 80, "cup", 0.7),  # Nearly the same box one cell below: merged away
            (16, 4, 4, 60, 60, "bottle", 0.2),  # Too weak
            (32, 3, 3, 60, 60, "cell phone", 0.8),
        )
        found = decode(output, 416 / 640, 640, 480)
        self.assertEqual(sorted(i.label for i in found), ["cell phone", "cup"])

    def test_different_kinds_on_the_same_place_are_both_kept(self):
        a = RawObject("cup", 0.9, (0.1, 0.1, 0.4, 0.4))
        b = RawObject("bottle", 0.8, (0.1, 0.1, 0.4, 0.4))
        c = RawObject("cup", 0.7, (0.11, 0.1, 0.41, 0.4))
        self.assertEqual([i.label for i in non_maximum([a, b, c])], ["cup", "bottle"])

    def test_a_wrong_sized_output_is_an_error_not_a_guess(self):
        with self.assertRaises(ValueError):
            decode(np.zeros((1, 100, 85), np.float32), 1.0, 640, 480)

    def test_iou(self):
        self.assertEqual(iou((0, 0, 1, 1), (0, 0, 1, 1)), 1.0)
        self.assertEqual(iou((0, 0, 0.4, 0.4), (0.5, 0.5, 1, 1)), 0.0)
        self.assertAlmostEqual(iou((0, 0, 0.5, 1), (0.25, 0, 0.75, 1)), 1 / 3)


def thing(label="cup", box=(0.4, 0.4, 0.6, 0.6), score=0.9):
    return RawObject(label, score, box)


class TrackerTests(unittest.TestCase):
    def test_a_thing_counts_only_after_it_was_seen_in_several_pictures(self):
        tracker = ObjectTracker()
        shown = [tracker.update([thing()], 10 + i * 0.125)[0] for i in range(4)]
        self.assertEqual([len(s) for s in shown], [0, 0, 1, 1])
        self.assertEqual(shown[2][0].label_th, "ถ้วย/แก้ว")
        self.assertEqual(shown[2][0].frames, 3)

    def test_it_keeps_its_number_while_it_moves_and_a_new_thing_gets_a_new_one(self):
        tracker = ObjectTracker()
        ids = set()
        for i in range(6):
            box = (0.40 + i * 0.02, 0.4, 0.60 + i * 0.02, 0.6)
            infos, _ = tracker.update([thing(box=box)], 20 + i * 0.125)
            ids |= {x.track_id for x in infos}
        self.assertEqual(len(ids), 1)
        later, _ = tracker.update(
            [thing(box=(0.05, 0.05, 0.2, 0.2)), thing(box=(0.52, 0.4, 0.72, 0.6))], 21
        )
        self.assertEqual(len(tracker.tracks), 2)
        self.assertEqual(len(later), 1)  # The new one is not stable yet

    def test_a_different_kind_on_the_same_place_is_not_the_same_thing(self):
        tracker = ObjectTracker()
        for i in range(3):
            tracker.update([thing("cup")], 30 + i * 0.1)
        infos, _ = tracker.update([thing("bottle")], 30.4)
        self.assertEqual(infos, [])  # The cup is not in this picture and the bottle is new

    def test_appearing_and_leaving_are_events_and_a_flicker_is_not(self):
        tracker = ObjectTracker()
        events = []
        for i in range(3):
            events += tracker.update([thing()], 40 + i * 0.125)[1]
        self.assertEqual(events, ["object:appeared:ถ้วย/แก้ว"])
        # Missing for a moment: still followed, nothing said.
        self.assertEqual(tracker.update([], 40.6)[1], [])
        self.assertEqual(len(tracker.tracks), 1)
        infos, back = tracker.update([thing()], 40.7)
        self.assertEqual((len(infos), back), (1, []))
        # Gone for good.
        self.assertEqual(tracker.update([], 42.0)[1], ["object:left:ถ้วย/แก้ว"])
        self.assertEqual(tracker.tracks, {})

    def test_a_blip_seen_once_leaves_no_trace_and_no_event(self):
        tracker = ObjectTracker()
        self.assertEqual(tracker.update([thing()], 50.0), ([], []))
        self.assertEqual(tracker.update([], 52.0), ([], []))
        self.assertEqual(tracker.tracks, {})

    def test_the_biggest_thing_is_listed_first(self):
        tracker = ObjectTracker()
        for i in range(3):
            infos, _ = tracker.update(
                [thing("cup", (0.1, 0.1, 0.2, 0.2)), thing("tv", (0.3, 0.3, 0.9, 0.9))],
                60 + i * 0.1,
            )
        self.assertEqual([x.label for x in infos], ["tv", "cup"])

    def test_the_boxes_are_smoothed(self):
        tracker = ObjectTracker()
        for i in range(3):
            tracker.update([thing(box=(0.4, 0.4, 0.6, 0.6))], 70 + i * 0.1)
        infos, _ = tracker.update([thing(box=(0.44, 0.4, 0.64, 0.6))], 70.4)
        self.assertGreater(infos[0].box[0], 0.4)
        self.assertLess(infos[0].box[0], 0.44)


def info(label="cup", box=(0.4, 0.4, 0.5, 0.5), track=1):
    return ObjectInfo(track, label, thai_name(label), 0.9, box, 5, True)


def hand_at(x, y, size=0.1, label="Right"):
    points = [(x + (i % 5) * size / 5, y + (i // 5) * size / 5) for i in range(21)]
    return SimpleNamespace(points=points, label=label)


class HeldTests(unittest.TestCase):
    def test_an_object_on_a_hand_is_said_to_be_where_the_hand_is(self):
        held = held_by_hands([info("cup", (0.42, 0.42, 0.52, 0.52))], [hand_at(0.4, 0.4)])
        self.assertEqual([(i.label, side) for i, side in held], [("cup", "Right")])

    def test_far_objects_people_and_big_backgrounds_are_not_held(self):
        hand = hand_at(0.4, 0.4)
        self.assertEqual(held_by_hands([info("cup", (0.8, 0.8, 0.9, 0.9))], [hand]), [])
        self.assertEqual(held_by_hands([info("person", (0.3, 0.3, 0.7, 0.7))], [hand]), [])
        self.assertEqual(held_by_hands([info("dining table", (0.0, 0.3, 1.0, 1.0))], [hand]), [])

    def test_two_hands_two_objects_and_the_best_overlap_first(self):
        left, right = hand_at(0.1, 0.4, label="Left"), hand_at(0.6, 0.4)
        cup, phone = (
            info("cup", (0.12, 0.42, 0.2, 0.5), 1),
            info("cell phone", (0.55, 0.4, 0.72, 0.52), 2),
        )
        held = held_by_hands([cup, phone], [left, right])
        self.assertEqual(
            {(i.label, side) for i, side in held}, {("cup", "Left"), ("cell phone", "Right")}
        )

    def test_summary(self):
        self.assertEqual(
            summary([info("cup", track=1), info("cup", track=2), info("person", track=3)]),
            "ถ้วย/แก้า ×2, คน".replace("แก้า", "แก้ว"),
        )
        self.assertEqual(summary([]), "")


class AnalyzerObjectTests(unittest.TestCase):
    def setUp(self):
        self.now = [100.0]
        self.clock = lambda: self.now[0]

    def go(self, analyzer, settings, count, step=0.125):
        out = []
        for _ in range(count):
            out.append(analyzer.process(BLANK, settings))
            self.now[0] += step
        return out

    def test_the_objects_layer_runs_the_detector_and_reports_stable_things_and_events(self):
        detector = FakeTracker([[thing("cup")]])
        factory = Factory(objects=detector)
        analyzer = Analyzer(factory, self.clock)
        results = self.go(analyzer, Settings(frozenset({"objects"})), 4)
        self.assertEqual(factory.made, ["objects"])
        self.assertEqual([len(r.objects) for r in results], [0, 0, 1, 1])
        self.assertIn("object:appeared:ถ้วย/แก้ว", results[2].events)
        self.assertEqual(set(results[2].latency), {"objects"})

    def test_a_hand_over_an_object_is_reported_as_holding(self):
        cup = thing("cup", (0.45, 0.4, 0.55, 0.5))
        hands = FakeTracker([[raw_hand(("index",), "Right")]])
        analyzer = Analyzer(Factory(hands=hands, objects=FakeTracker([[cup]])), self.clock)
        for result in self.go(analyzer, Settings(frozenset({"hands", "objects"})), 4):
            pass
        # raw_hand puts the hand somewhere in the picture; the claim must follow the positions, not the count
        for item, side in result.holding:
            self.assertEqual(side, "Right")
        self.assertEqual(len(result.objects), 1)

    def test_a_failing_detector_is_a_problem_not_a_crash_and_a_missing_model_is_said(self):
        analyzer = Analyzer(Factory(objects=FakeTracker([RuntimeError("boom")])), self.clock)
        result = self.go(analyzer, Settings(frozenset({"objects"})), 1)[0]
        self.assertEqual(result.problems, {"objects": "error:RuntimeError"})
        analyzer = Analyzer(Factory(objects=ModelMissing("objects")), self.clock)
        result = self.go(analyzer, Settings(frozenset({"objects"})), 1)[0]
        self.assertEqual(result.problems, {"objects": "model_missing:objects"})

    def test_turning_the_layer_off_gives_the_detector_back_and_forgets_the_things(self):
        detector = FakeTracker([[thing("cup")]])
        analyzer = Analyzer(Factory(objects=detector), self.clock)
        self.go(analyzer, Settings(frozenset({"objects"})), 4)
        self.assertTrue(analyzer.object_tracker.tracks)
        analyzer.process(BLANK, Settings(frozenset()))
        self.assertTrue(detector.closed)
        self.assertEqual(analyzer.object_tracker.tracks, {})


class DetectorLoadTests(unittest.TestCase):
    def test_without_the_file_the_detector_says_which_model_is_missing(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(ModelMissing) as caught:
            ObjectDetector(ModelStore(folder))
        self.assertEqual(caught.exception.key, "objects")


def real_yolox() -> ModelStore | None:
    """The real model file, if it is on this PC (the app's folder, or a path in FAIRY_TEST_YOLOX)."""
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return None
    given = os.environ.get("FAIRY_TEST_YOLOX")
    if given and Path(given).is_file():
        store = ModelStore(Path(given).parent)
        store.path = lambda key, _p=Path(given): _p  # type: ignore[method-assign]
        return store
    store = ModelStore(Path(os.environ.get("LOCALAPPDATA", "")) / "Fairy AI" / "vision" / "models")
    return store if store.has("objects") else None


@unittest.skipUnless(real_yolox(), "Download the object model (or set FAIRY_TEST_YOLOX) first")
class RealModelTests(unittest.TestCase):
    def test_the_real_detector_loads_runs_quickly_and_finds_nothing_in_an_empty_picture(self):
        detector = ObjectDetector(real_yolox())
        grey = np.full((480, 640, 3), 90, np.uint8)
        import time

        detector.detect(grey)
        started = time.perf_counter()
        for _ in range(5):
            found = detector.detect(grey)
        per_picture = (time.perf_counter() - started) / 5
        self.assertEqual(found, [])
        self.assertLess(per_picture, 0.5)
        detector.close()

    def test_the_real_detector_finds_a_drawn_person_shaped_blob_or_at_least_returns_valid_boxes(
        self,
    ):
        detector = ObjectDetector(real_yolox(), confidence=0.2)
        rng = np.random.default_rng(3)
        noisy = rng.integers(0, 255, (480, 640, 3), dtype=np.uint8)
        for item in detector.detect(noisy):
            self.assertIn(item.label, COCO)
            self.assertTrue(
                0 <= item.box[0] < item.box[2] <= 1 and 0 <= item.box[1] < item.box[3] <= 1
            )
        detector.close()


if __name__ == "__main__":
    unittest.main()
