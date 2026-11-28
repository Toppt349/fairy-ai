import unittest

from fairy.camera.hand_diagnostics import HandDiagnostics
from fairy.camera.handcontrol import HandController
from tests.test_handcontrol import POINT, shape


class HandDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.controller = HandController()
        self.diagnostics = HandDiagnostics()

    def test_3d_palm_angle_and_each_thumb_gap_use_the_selected_hand(self):
        reading = self.diagnostics
        hand = shape(POINT, pinch="ring")
        hand.world_points = tuple((0.0, y, x) for x, y in hand.points)
        reading.observe(hand, 2, 1.0)
        self.assertTrue(reading.refresh(1.0, self.controller))
        data = reading.reading
        self.assertEqual((data.status, data.visible_hands, data.side), ("tracked", 2, "Right"))
        self.assertEqual((data.facing, data.tilt), ("edge", 90))
        self.assertEqual(len(data.gaps), 4)
        self.assertEqual(data.gaps[2], min(data.gaps))
        self.assertEqual(
            data.thresholds, (self.controller.pinch_index.on, self.controller.pinch_index.off)
        )

    def test_2d_fallback_and_mirror_direction_follow_the_preview(self):
        reading = self.diagnostics
        hand = shape(POINT)
        x, y = hand.points[0]
        hand.points[9] = (x + 0.08, y - 0.08)
        reading.observe(hand, 1, 1.0)
        reading.refresh(1.0, self.controller)
        self.assertIsNone(reading.reading.tilt)
        self.assertEqual(reading.reading.lean, 45)
        reading.refresh(1.2, self.controller, mirrored=False)
        self.assertEqual(reading.reading.lean, -45)

    def test_tracking_loss_counts_once_and_ignores_brief_gaps(self):
        reading = self.diagnostics
        hand = shape(POINT)
        reading.observe(hand, 1, 1.0)
        self.assertTrue(reading.refresh(1.0, self.controller))
        reading.observe(None, 0, 1.04)
        self.assertFalse(reading.refresh(1.04, self.controller))
        reading.observe(hand, 1, 1.1)
        reading.observe(None, 0, 1.3)
        reading.refresh(1.3, self.controller)
        self.assertEqual((reading.reading.status, reading.losses), ("missing", 0))
        reading.refresh(1.5, self.controller)
        self.assertEqual((reading.reading.status, reading.losses), ("missing", 1))
        reading.refresh(1.7, self.controller)
        self.assertEqual((reading.reading.status, reading.losses), ("stale", 1))
        self.assertEqual(reading.reading.gaps, ())
        reading.observe(hand, 1, 2.0)
        reading.refresh(2.4, self.controller)
        self.assertEqual((reading.reading.status, reading.losses), ("stale", 2))
