import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fairy.camera import handcontrol as hc
from fairy.camera.geometry import hand_size
from fairy.camera.handcontrol import Action, ControlSettings, HandController
from fairy.camera.mouse import DesktopArea, DryRunMouse, InputCoordinator, WindowsMouse
from fairy.displays import Display
from tests.test_vision import hand

STEP = 1 / 30


def shape(out=(), at=(0.5, 0.4), pinch=None, label="Right", scale=1.0):
    """A hand with these fingers out, its index tip at `at` and an optional thumb contact."""
    points = hand(out, label)
    tip = points[8]
    # Put the hand where we want it (the index tip at `at`) and scale it about the tip.
    moved = [((x - tip[0]) * scale + at[0], (y - tip[1]) * scale + at[1]) for x, y in points]
    if pinch:
        target = moved[{"index": 8, "middle": 12, "ring": 16, "pinky": 20}[pinch]]
        moved[4] = (target[0] + 0.004, target[1] + 0.004)
    return SimpleNamespace(points=moved, label=label)


class Run:
    """Drives a controller with a steady 30 pictures a second and collects what it asked for."""

    def __init__(self, controller=None):
        self.c = controller or HandController()
        self.now = 100.0
        self.actions: list[Action] = []

    def feed(self, hands, seconds):
        for _ in range(max(1, round(seconds / STEP))):
            self.actions += self.c.update(hands, self.now)
            self.now += STEP

    def kinds(self):
        return [a.kind for a in self.actions]

    def clear(self):
        self.actions.clear()


def active(controller=None) -> Run:
    run = Run(controller)
    run.feed(
        [shape(("index", "middle", "ring", "pinky", "thumb"))], hc.RESUME_HOLD + 0.2
    )  # Palm held
    assert not run.c.paused
    run.clear()
    return run


POINT = ("index",)
TWO = ("index", "middle")


def swipe_hand(at=(0.5, 0.4), label="Right"):
    hand = shape(("index", "middle", "ring", "pinky"), at=at, label=label)
    # Turning the hand away foreshortens the projected knuckle span.
    hand.points = [(at[0] + (x - at[0]) * 0.25, y) for x, y in hand.points]
    return hand


class AlternativeClickTests(unittest.TestCase):
    def mode(self, mode, **mapping):
        return active(HandController(ControlSettings(mapping={"left_click": mode, **mapping})))

    def test_pinky_clicks_once_until_released_and_index_pinch_still_drags(self):
        run = self.mode("pinky")
        point, pinky = shape(POINT), shape(POINT, pinch="pinky")
        run.feed([point], 0.3)
        run.feed([pinky], 1.0)
        self.assertEqual(run.kinds().count("click"), 1)
        run.feed([point], 0.2)
        run.feed([pinky], 0.2)
        self.assertEqual(run.kinds().count("click"), 2)
        run.feed([point], 0.2)
        run.feed([shape(POINT, pinch="index")], 0.15)
        run.feed([point], 0.2)
        self.assertEqual(run.kinds().count("click"), 2)
        run.feed([shape(POINT, pinch="index")], 0.6)
        run.feed([point], 0.2)
        self.assertIn("down", run.kinds())
        self.assertIn("up", run.kinds())
        run.feed([shape(TWO, pinch="middle")], 0.2)
        self.assertIn("right", run.kinds())

    def test_dwell_cancels_on_movement_and_rearms_at_another_target(self):
        run = self.mode("dwell")
        start, target = shape(POINT), shape(POINT, at=(0.57, 0.4))
        run.feed([start], 0.5)
        self.assertIn("%", run.c.label)
        run.feed([target], 0.5)
        self.assertNotIn("click", run.kinds())
        run.feed([target], 1.5)
        self.assertEqual(run.kinds().count("click"), 1)
        run.feed([start], 1.5)
        self.assertEqual(run.kinds().count("click"), 2)

    def test_dwell_survives_short_dropouts_but_clicks_only_on_a_visible_hand(self):
        run = self.mode("dwell", two_hands="zoom")
        point = shape(POINT)
        second = shape(POINT, at=(0.67, 0.4), label="Left")
        run.feed([point, second], 0.70)
        run.feed([], 0.10)
        self.assertNotIn("click", run.kinds())
        run.feed([point, second], 0.25)
        self.assertEqual(run.kinds().count("click"), 1)
        self.assertNotIn("zoom", run.kinds())

    def test_long_dropout_invalidates_unfinished_dwell(self):
        run = self.mode("dwell")
        point = shape(POINT)
        run.feed([point], 0.65)
        run.feed([], 0.25)
        run.feed([point], 0.3)
        self.assertNotIn("click", run.kinds())

    def test_dwell_pinky_contact_doubles_once_at_the_aim_and_cancels_the_timer(self):
        run = self.mode("dwell")
        point, pinky = shape(POINT), shape(POINT, pinch="pinky")
        run.feed([point], 0.55)
        target = run.c.cursor
        run.feed([pinky], STEP)
        run.feed([], 2 * STEP)
        self.assertNotIn("double_click", run.kinds())
        run.feed([pinky], 0.9)
        run.feed([point], 1.2)
        self.assertEqual(
            [a for a in run.actions if a.kind == "double_click"], [Action("double_click", *target)]
        )
        self.assertNotIn("click", run.kinds())

    def test_completed_dwell_disallows_an_extra_double_at_the_same_target(self):
        run = self.mode("dwell")
        run.feed([shape(POINT)], 1.0)
        run.feed([shape(POINT, pinch="pinky")], 0.4)
        self.assertEqual(run.kinds().count("click"), 1)
        self.assertNotIn("double_click", run.kinds())

    def test_offhand_click_preserves_aim_even_if_hand_order_changes(self):
        run = self.mode("offhand", two_hands="zoom")
        point = shape(POINT)
        open_hand = shape(POINT, at=(0.72, 0.4), label="Left")
        pinch = shape(POINT, at=(0.72, 0.4), label="Left", pinch="index")
        run.feed([point], 0.2)
        target = run.c.cursor
        run.feed([pinch, point], 0.2)
        self.assertNotIn("click", run.kinds())  # The second hand arrived already closed
        run.feed([point, open_hand], 0.2)
        run.feed([pinch, point], 0.6)
        clicks = [action for action in run.actions if action.kind == "click"]
        self.assertEqual(clicks, [Action("click", *target)])
        self.assertNotIn("zoom", run.kinds())
        run.feed([pinch], 0.15)  # Lose the aiming hand briefly
        run.feed([pinch, point], 0.4)
        self.assertEqual(run.kinds().count("click"), 1)

    def test_bend_clicks_at_the_previous_target_when_index_straightens(self):
        run = self.mode("bend")
        point, folded = shape(POINT), SimpleNamespace(points=shape(POINT).points[:], label="Right")
        folded.points[7] = folded.points[6]
        folded.points[8] = folded.points[5]
        self.assertEqual(hc.posture(folded.points), "fist")
        run.feed([point], 0.35)
        target = run.c.cursor
        run.feed([folded], 0.15)
        self.assertNotIn("click", run.kinds())
        run.feed([point], 0.5)
        self.assertEqual([a for a in run.actions if a.kind == "click"], [Action("click", *target)])
        run.feed([folded], 0.65)
        self.assertTrue(run.c.paused)
        self.assertEqual(run.kinds().count("click"), 1)


class PostureTests(unittest.TestCase):
    def test_what_the_fingers_say(self):
        self.assertEqual(hc.posture(shape(()).points), "fist")
        self.assertEqual(hc.posture(shape(POINT).points), "point")
        self.assertEqual(hc.posture(shape(TWO).points), "two")
        self.assertEqual(hc.posture(shape(("index", "middle", "ring", "pinky")).points), "palm")
        self.assertEqual(hc.posture(shape(("index", "ring")).points), "other")


class StartAndPauseTests(unittest.TestCase):
    def test_it_starts_paused_and_moves_nothing_until_an_open_palm_is_held(self):
        run = Run()
        self.assertTrue(run.c.paused)
        run.feed([shape(POINT)], 1.0)
        self.assertEqual(run.actions, [])  # Pointing while paused does nothing
        run.feed([shape(("index", "middle", "ring", "pinky"))], hc.RESUME_HOLD - 0.3)
        self.assertTrue(run.c.paused)  # Not held long enough
        run.feed([shape(("index", "middle", "ring", "pinky"))], 0.5)
        self.assertFalse(run.c.paused)
        self.assertEqual(run.kinds()[0], "resume")  # (and then the open hand follows its fingertip)

    def test_a_fist_held_pauses_and_a_short_fist_does_not(self):
        run = active()
        run.feed([shape(())], hc.PAUSE_HOLD - 0.25)
        self.assertFalse(run.c.paused)
        run.feed([shape(POINT)], 0.3)  # The fist opened again
        run.feed([shape(())], hc.PAUSE_HOLD + 0.2)
        self.assertTrue(run.c.paused)
        self.assertIn("pause", run.kinds())

    def test_pausing_lets_go_of_a_held_button_first(self):
        run = active()
        run.feed([shape(POINT, pinch="index")], hc.HOLD_TO_DRAG + 0.3)
        self.assertTrue(run.c.held)
        run.clear()
        run.c.pause()  # Same call a fist makes
        self.assertFalse(run.c.held)
        self.assertEqual(run.c.paused, True)

    def test_the_mapping_can_switch_pausing_off(self):
        settings = ControlSettings(mapping={**hc.DEFAULT_MAPPING, "fist": "none"})
        run = active(HandController(settings))
        run.feed([shape(())], 2.0)
        self.assertFalse(run.c.paused)


class CursorTests(unittest.TestCase):
    def test_each_aim_point_maps_to_the_expected_landmark(self):
        hand = shape(("index", "middle", "ring", "pinky", "thumb"))
        for target, index in (
            ("thumb", 4),
            ("index", 8),
            ("middle", 12),
            ("ring", 16),
            ("pinky", 20),
        ):
            with self.subTest(target=target):
                controller = HandController(ControlSettings(mapping={"aim_point": target}))
                controller.resume()
                moves = controller.update([hand], 100.0)
                self.assertEqual(moves, [Action("move", *controller.raw_point(hand.points[index]))])

    def test_middle_finger_can_aim_without_raising_index(self):
        settings = ControlSettings(
            mapping={"aim_point": "middle", "move": "point", "left_click": "dwell"}
        )
        run = active(HandController(settings))
        hand = shape(("middle",))
        run.feed([hand], 0.9)
        target = run.c.raw_point(hand.points[12])
        self.assertEqual([a for a in run.actions if a.kind == "click"], [Action("click", *target)])

    def test_palm_aim_stays_put_when_only_an_index_joint_moves(self):
        run = active(HandController(ControlSettings(mapping={"aim_point": "palm"})))
        hand = shape(("index",))
        run.feed([hand], 0.5)
        start = run.c.cursor
        moved = shape(("index",))
        x, y = moved.points[8]
        moved.points[8] = (x + 0.018, y)
        run.feed([moved], 0.5)
        self.assertEqual(run.c.cursor, start)

    def test_pointing_moves_the_cursor_through_the_active_zone(self):
        run = active()
        x0, y0, x1, y1 = run.c.settings.zone
        run.feed([shape(POINT, at=(x0, y0))], 0.5)
        left_top = run.c.cursor
        run.feed([shape(POINT, at=(x1, y1))], 1.0)
        right_bottom = run.c.cursor
        self.assertLess(left_top[0], 0.1)
        self.assertLess(left_top[1], 0.1)
        self.assertGreater(right_bottom[0], 0.9)
        self.assertGreater(right_bottom[1], 0.9)
        self.assertTrue(
            all(0 <= v <= 1 for a in run.actions if a.kind == "move" for v in (a.x, a.y))
        )

    def test_jitter_is_smoothed_but_a_real_move_is_followed(self):
        run = active()
        centre = run.c.settings.zone
        mid = ((centre[0] + centre[2]) / 2, (centre[1] + centre[3]) / 2)
        run.feed([shape(POINT, at=mid)], 0.5)
        run.clear()
        # A hand shaking by about a pixel of a 640 px picture.
        for i in range(40):
            run.feed([shape(POINT, at=(mid[0] + (0.0015 if i % 2 else -0.0015), mid[1]))], STEP)
        xs = [a.x for a in run.actions if a.kind == "move"]
        raw_range = 0.003 / (centre[2] - centre[0])
        self.assertLess(max(xs) - min(xs), raw_range * 0.6)  # Quieter than the raw shake
        # And a real move arrives within a few pictures, not seconds later.
        run.clear()
        run.feed([shape(POINT, at=(mid[0] + 0.15, mid[1]))], 0.25)
        self.assertGreater(run.c.cursor[0], 0.65)

    def test_sensitivity_makes_the_same_hand_move_go_further(self):
        low, high = active(), active(HandController(ControlSettings(sensitivity=2.0)))
        zone = low.c.settings.zone
        point = (zone[0] + (zone[2] - zone[0]) * 0.65, (zone[1] + zone[3]) / 2)
        for run in (low, high):
            run.feed([shape(POINT, at=point)], 1.0)
        self.assertGreater(high.c.cursor[0], low.c.cursor[0] + 0.1)
        self.assertLessEqual(high.c.cursor[0], 1.0)

    def test_with_the_pointing_only_setting_other_hand_shapes_do_not_move_the_cursor(self):
        run = active(
            HandController(ControlSettings(mapping={**hc.DEFAULT_MAPPING, "move": "point"}))
        )
        run.feed([shape(("index", "ring"))], 0.5)
        run.feed([shape(("index", "middle", "ring", "pinky"))], 0.5)
        self.assertNotIn("move", run.kinds())


class AnyHandTests(unittest.TestCase):
    def test_by_default_the_cursor_follows_the_fingertip_of_any_open_hand_shape(self):
        run = active()
        for out in (("index", "middle", "ring", "pinky"), ("index", "ring"), ("index",), ()):
            run.clear()
            run.feed([shape(out, at=(0.45, 0.4))], 0.3)
            run.feed([shape(out, at=(0.6, 0.45))], 0.4)
            moved = [a for a in run.actions if a.kind == "move"]
            if out == ():
                self.assertEqual(moved, [], "a fist is the pause: it never moves the cursor")
            else:
                self.assertTrue(moved, out)
                self.assertGreater(run.c.cursor[0], 0.5, out)

    def test_two_fingers_still_scroll_instead_of_moving(self):
        run = active()
        run.feed([shape(TWO, at=(0.5, 0.5))], 0.4)
        for i in range(12):
            run.feed([shape(TWO, at=(0.5, 0.5 - i * 0.01))], STEP)
        self.assertIn("scroll", run.kinds())
        self.assertNotIn("move", run.kinds())


class ClickTests(unittest.TestCase):
    def test_world_landmarks_keep_pinch_working_after_tilting_left_or_right(self):
        def tilted(sample, angle):
            c, s = math.cos(angle), math.sin(angle)
            ox, oy = sample.points[9]
            sample.world_points = [
                (x, y, -(x - ox) * s + (y - oy) * s * 0.2) for x, y in sample.points
            ]
            sample.world_points = [(ox + (x - ox) * c, y, z) for x, y, z in sample.world_points]
            sample.points = [(x, y) for x, y, _ in sample.world_points]
            return sample

        for angle in (-0.9, 0.9):
            with self.subTest(angle=angle):
                run = active()
                opened = tilted(shape(POINT), angle)
                grip = tilted(shape(POINT, pinch="index"), angle)
                run.feed([opened], 0.4)
                self.assertIn("move", run.kinds())
                run.feed([grip], 0.15)
                run.feed([opened], 0.25)
                self.assertEqual(run.kinds().count("click"), 1)

    def test_overlap_on_camera_does_not_click_when_fingers_are_apart_in_depth(self):
        run = active()
        lookalike = shape(POINT, pinch="index")
        lookalike.world_points = [
            # A whole hand apart. (Half a hand is what the model reads for fingertips that do touch.)
            (x, y, 0.25 if i == 4 else 0)
            for i, (x, y) in enumerate(lookalike.points)
        ]
        run.feed([shape(POINT)], 0.5)
        run.feed([lookalike], 0.2)
        run.feed([shape(POINT)], 0.3)
        self.assertNotIn("click", run.kinds())
        self.assertNotIn("down", run.kinds())

    def aim(self, run, at=(0.5, 0.4)):
        run.feed([shape(POINT, at=at)], 0.6)
        run.clear()

    def test_a_short_pinch_is_one_left_click_where_the_hand_was_aimed(self):
        run = active()
        self.aim(run)
        aimed = run.c.cursor
        run.feed(
            [shape(POINT, at=(0.5, 0.4), pinch="index")], 0.2
        )  # The pinch moves the fingertip a little
        run.feed([shape(POINT, at=(0.52, 0.43), pinch="index")], 0.05)
        run.feed([shape(POINT)], 0.2)  # Open again
        clicks = [a for a in run.actions if a.kind == "click"]
        self.assertEqual(len(clicks), 1)
        self.assertEqual(clicks[0].count, 1)
        self.assertAlmostEqual(clicks[0].x, aimed[0], delta=0.03)
        self.assertAlmostEqual(clicks[0].y, aimed[1], delta=0.03)
        self.assertEqual(run.kinds()[0], "click")  # No cursor movement while it pinched
        self.assertNotIn("down", run.kinds())

    def test_two_quick_pinches_are_a_double_click(self):
        run = active()
        self.aim(run)
        for _ in range(2):
            run.feed([shape(POINT, pinch="index")], 0.15)
            run.feed([shape(POINT)], 0.15)
        clicks = [a for a in run.actions if a.kind == "click"]
        self.assertEqual([a.count for a in clicks], [1, 2])

    def test_relaxed_curled_hand_can_double_pinch_without_raising_other_fingers(self):
        settings = ControlSettings(mapping={"aim_point": "palm", "fist": "none"}, pinch_ease=0.8)
        run = active(HandController(settings))
        rested = shape(())
        pressed = shape((), pinch="index")
        self.assertEqual(hc.posture(pressed.points), "fist")
        run.feed([rested], 0.5)
        for _ in range(2):
            run.feed([pressed], 0.12)
            run.feed([rested], 0.16)
        clicks = [a for a in run.actions if a.kind == "click"]
        self.assertEqual([a.count for a in clicks], [1, 2])
        self.assertNotIn("down", run.kinds())

    def test_second_pinch_lands_at_first_click_with_palm_aim_and_zoom_enabled(self):
        settings = ControlSettings(mapping={"aim_point": "palm", "two_hands": "zoom"})
        run = active(HandController(settings))
        other_hand = shape(("index", "middle", "ring", "pinky"), at=(0.74, 0.4), label="Left")

        def feed(x, pinch, duration):
            run.feed([shape(POINT, at=(x, 0.4), pinch=pinch), other_hand], duration)

        feed(0.5, None, 0.5)
        feed(0.5, "index", 0.13)
        feed(0.51, None, 0.24)
        feed(0.51, "index", 0.13)
        feed(0.51, None, 0.17)
        clicks = [a for a in run.actions if a.kind == "click"]
        self.assertEqual([a.count for a in clicks], [1, 2])
        self.assertEqual((clicks[0].x, clicks[0].y), (clicks[1].x, clicks[1].y))
        self.assertGreater(abs(run.c.pinch_at[0] - clicks[0].x), 0.01)
        self.assertNotIn("zoom", run.kinds())
        self.assertNotIn("down", run.kinds())

    def test_two_pinches_far_apart_in_time_are_two_single_clicks(self):
        run = active()
        self.aim(run)
        run.feed([shape(POINT, pinch="index")], 0.15)
        run.feed([shape(POINT)], hc.DOUBLE_WINDOW + 0.3)
        run.feed([shape(POINT, pinch="index")], 0.15)
        run.feed([shape(POINT)], 0.2)
        self.assertEqual([a.count for a in run.actions if a.kind == "click"], [1, 1])

    def test_a_pinch_that_flickers_at_the_threshold_is_one_pinch(self):
        run = active()
        self.aim(run)
        # The thumb hovers between the on and off distances: hysteresis keeps it one pinch.
        for _ in range(3):
            run.feed([shape(POINT, pinch="index")], STEP)
            hand_ = shape(POINT, pinch="index")
            hand_.points[4] = (
                hand_.points[8][0] + 0.07,
                hand_.points[8][1],
            )  # Slightly open, still inside "off"
            run.feed([hand_], STEP)
        run.feed([shape(POINT)], 0.3)
        self.assertEqual(len([a for a in run.actions if a.kind == "click"]), 1)

    def test_pinch_size_is_relative_to_the_hand(self):
        far = active()
        near = active()
        for run, scale in ((far, 0.5), (near, 1.6)):
            run.feed([shape(POINT, scale=scale)], 0.6)
            run.clear()
            run.feed([shape(POINT, pinch="index", scale=scale)], 0.15)
            run.feed([shape(POINT, scale=scale)], 0.2)
            self.assertEqual([a.kind for a in run.actions if a.kind == "click"], ["click"], scale)

    def test_thumb_and_middle_pinch_is_a_right_click_with_a_cooldown(self):
        run = active()
        self.aim(run)
        run.feed([shape(TWO[:1] + ("middle",), pinch="middle")], 0.2)
        self.assertEqual(run.kinds().count("right"), 1)  # Held does not repeat
        run.feed([shape(POINT)], 0.1)
        run.feed(
            [shape(("index", "middle"), pinch="middle")], 0.1
        )  # Again at once: inside the cooldown
        self.assertEqual(run.kinds().count("right"), 1)
        run.feed([shape(POINT)], hc.RIGHT_COOLDOWN + 0.2)
        run.feed([shape(("index", "middle"), pinch="middle")], 0.2)
        self.assertEqual(run.kinds().count("right"), 2)

    def test_curled_middle_contact_wins_over_nearby_index_but_resting_hand_does_not_click(self):
        settings = ControlSettings(mapping={"aim_point": "palm", "fist": "none"}, pinch_ease=1.25)
        run = active(HandController(settings))
        resting = shape(())
        contact = shape((), pinch="middle")
        mx, my = contact.points[12]
        contact.points[4] = (mx + 0.018, my)
        contact.points[8] = (mx + 0.057, my)
        self.assertEqual(hc.posture(contact.points), "fist")
        run.feed([resting], 0.5)
        aimed = run.c.cursor
        self.assertNotIn("right", run.kinds())
        run.feed([contact], 0.8)
        run.feed([resting], 0.2)
        self.assertEqual([a for a in run.actions if a.kind == "right"], [Action("right", *aimed)])
        self.assertNotIn("click", run.kinds())
        self.assertNotIn("down", run.kinds())

    def test_the_mapping_can_swap_or_disable_the_buttons(self):
        settings = ControlSettings(
            mapping={**hc.DEFAULT_MAPPING, "pinch": "right", "pinch_middle": "none"}
        )
        run = active(HandController(settings))
        self.aim(run)
        run.feed([shape(POINT, pinch="index")], 0.15)
        run.feed([shape(POINT)], 0.2)
        self.assertEqual(run.kinds().count("right"), 1)
        self.assertNotIn("click", run.kinds())
        run.clear()
        run.feed([shape(("index", "middle"), pinch="middle")], 0.5)
        self.assertNotIn("right", run.kinds())

    def test_ring_finger_can_right_click_once_while_the_hand_is_curled(self):
        settings = ControlSettings(
            mapping={"aim_point": "palm", "pinch_middle": "ring_right", "fist": "none"}
        )
        run = active(HandController(settings))
        run.feed([shape(())], 0.3)
        target = run.c.cursor
        run.feed([shape((), pinch="middle")], 0.2)
        run.feed([shape((), pinch="ring")], 0.8)
        run.feed([shape(())], 0.2)
        (right,) = [a for a in run.actions if a.kind == "right"]
        self.assertLess(math.dist((right.x, right.y), target), 0.001)
        self.assertNotIn("click", run.kinds())


class DragTests(unittest.TestCase):
    def test_fist_drags_from_the_aimed_point_then_opens_to_drop(self):
        settings = ControlSettings(mapping={"drag": "fist"})
        run = active(HandController(settings))
        run.feed([shape(POINT)], 0.4)
        target = run.c.cursor
        run.clear()
        run.feed([shape((), at=(0.5, 0.48))], 0.65)
        self.assertEqual([a for a in run.actions if a.kind == "down"], [Action("down", *target)])
        self.assertAlmostEqual(run.c.cursor[0], target[0])
        self.assertAlmostEqual(run.c.cursor[1], target[1])
        run.feed([shape((), at=(0.58, 0.48))], 0.3)
        self.assertGreater(run.c.cursor[0], target[0] + 0.10)
        run.feed([shape(POINT)], 0.2)
        self.assertEqual(run.kinds().count("up"), 1)
        self.assertNotIn("pause", run.kinds())

    def test_fist_drag_mode_keeps_curled_index_click_and_ring_right_click(self):
        settings = ControlSettings(mapping={"drag": "fist", "pinch_middle": "ring_right"})
        run = active(HandController(settings))
        run.feed([shape((), pinch="index")], 0.2)
        run.feed([shape(POINT)], 0.2)
        run.feed([shape((), pinch="ring")], 0.5)
        self.assertEqual(
            [kind for kind in run.kinds() if kind in ("click", "right", "down")], ["click", "right"]
        )

    def test_a_brief_middle_contact_does_not_interrupt_an_active_drag(self):
        run = active()
        pressed = shape((), pinch="index")
        run.feed([pressed], 0.6)
        self.assertTrue(run.c.held)
        run.clear()
        run.feed([shape((), pinch="middle")], 2 * STEP)
        run.feed([pressed], 0.3)
        self.assertTrue(run.c.held)
        self.assertNotIn("right", run.kinds())
        self.assertNotIn("up", run.kinds())

    def test_fast_curled_drag_survives_a_bad_frame_and_ignores_the_other_hand(self):
        settings = ControlSettings(mapping={"aim_point": "palm"}, pinch_ease=0.8)
        run = active(HandController(settings))
        run.feed([shape((), at=(0.42, 0.4), pinch="index")], 0.65)
        self.assertTrue(run.c.held)
        start = run.c.cursor
        run.clear()
        run.feed([shape((), at=(0.49, 0.4))], STEP)  # Momentary apparent release
        run.feed([shape((), at=(0.70, 0.4), label="Left")], 0.10)
        run.feed([shape((), at=(0.57, 0.4), pinch="index")], 0.2)
        self.assertTrue(run.c.held)
        self.assertNotIn("up", run.kinds())
        self.assertGreater(run.c.cursor[0], start[0] + 0.20)
        run.feed([shape((), at=(0.57, 0.4))], 0.2)
        self.assertEqual(run.kinds().count("up"), 1)
        self.assertFalse(run.c.held)

    def test_a_held_pinch_presses_drags_and_a_release_drops(self):
        run = active()
        run.feed([shape(POINT, at=(0.4, 0.4))], 0.6)
        run.clear()
        run.feed([shape(POINT, at=(0.4, 0.4), pinch="index")], hc.HOLD_TO_DRAG + 0.15)
        self.assertEqual(run.kinds().count("down"), 1)
        self.assertTrue(run.c.held)
        start = run.c.cursor
        run.feed([shape(POINT, at=(0.6, 0.5), pinch="index")], 0.8)  # Carried while pinching
        self.assertGreater(run.c.cursor[0], start[0] + 0.15)
        self.assertIn("move", run.kinds())
        run.feed([shape(POINT, at=(0.6, 0.5))], 0.2)  # Let go
        self.assertEqual(run.kinds().count("up"), 1)
        self.assertFalse(run.c.held)
        self.assertNotIn("click", run.kinds())  # A drag is not also a click

    def test_the_press_happens_where_it_was_aimed_not_where_the_pinch_moved_the_finger(self):
        run = active()
        run.feed([shape(POINT, at=(0.5, 0.4))], 0.6)
        aimed = run.c.cursor
        run.clear()
        run.feed([shape(POINT, at=(0.53, 0.44), pinch="index")], hc.HOLD_TO_DRAG + 0.15)
        down = next(a for a in run.actions if a.kind == "down")
        self.assertAlmostEqual(down.x, aimed[0], delta=0.03)

    def test_losing_the_hand_while_dragging_releases_at_once(self):
        run = active()
        run.feed([shape(POINT, pinch="index")], hc.HOLD_TO_DRAG + 0.3)
        self.assertTrue(run.c.held)
        run.clear()
        run.feed([], hc.LOST_AFTER + 0.1)
        self.assertEqual(run.kinds().count("up"), 1)
        self.assertFalse(run.c.held)
        self.assertIn("lost", run.kinds())
        self.assertEqual(run.c.label, "ไม่เห็นมือ")

    def test_a_blink_of_lost_tracking_shorter_than_the_limit_keeps_the_drag(self):
        run = active()
        run.feed([shape(POINT, pinch="index")], hc.HOLD_TO_DRAG + 0.3)
        run.clear()
        run.feed([], hc.LOST_AFTER - 0.1)
        run.feed([shape(POINT, pinch="index")], 0.2)
        self.assertNotIn("up", run.kinds())
        self.assertTrue(run.c.held)

    def test_stop_releases_everything_and_leaves_it_paused(self):
        run = active()
        run.feed([shape(POINT, pinch="index")], hc.HOLD_TO_DRAG + 0.3)
        actions = run.c.stop()
        self.assertEqual([a.kind for a in actions][:1], ["up"])
        self.assertTrue(run.c.paused)
        self.assertFalse(run.c.held)
        self.assertEqual(run.c.update([shape(POINT)], run.now), [])  # Paused: nothing happens


class ClosingHandTests(unittest.TestCase):
    """Hands that close the way real ones do: the fingertip comes to the thumb, and the thumb passes the fingers."""

    @staticmethod
    def pinched(share, at=(0.5, 0.4)):
        """A pointing hand whose index finger (which moves 0.05 of the picture) and thumb are this much closed."""
        found = shape(("index", "thumb"), at=at)
        x, y = at
        ends = {7: (x - 0.01, y + 0.08), 8: (x - 0.01, y + 0.05), 4: (x, y + 0.055)}
        for joint, end in ends.items():
            found.points[joint] = tuple(
                a + share * (b - a) for a, b in zip(found.points[joint], end)
            )
        return found

    def close(self, run, seconds, at=(0.5, 0.4), back=False):
        count = round(seconds / STEP)
        for i in range(1, count + 1):
            run.feed([self.pinched(1 - i / count if back else i / count, at)], STEP)

    @staticmethod
    def with_thumb(gap):
        """A pointing hand with its thumb this many hand sizes from the index fingertip."""
        found = shape(POINT)
        x, y = found.points[8]
        found.points[4] = (x, y + gap * hand_size(found.points))
        return found

    @staticmethod
    def fist(at=(0.52, 0.65), label="Right"):
        """The hand of `shape(POINT)` closed where it was, the thumb across the fingers, its tip by the ring finger."""
        found = shape((), at=at, label=label)
        found.points[4] = (at[0] + 0.125, at[1] + 0.02)
        return found

    def test_what_a_pinch_takes_hold_of_does_not_jump(self):
        run = active()
        run.feed([shape(POINT)], 0.6)
        aimed = run.c.cursor
        self.close(run, 0.2)
        run.feed([self.pinched(1.0)], 1.0)
        self.assertEqual(run.kinds().count("down"), 1)
        for action in run.actions[run.kinds().index("down") :]:
            self.assertLess(math.dist((action.x, action.y), aimed), 0.005)

    def test_a_slow_pinch_clicks_where_it_was_aimed(self):
        run = active()
        run.feed([shape(POINT)], 0.6)
        aimed = run.c.cursor
        self.close(run, 0.45)
        self.close(run, 0.3, back=True)
        (click,) = [a for a in run.actions if a.kind != "move"]
        self.assertEqual(click.kind, "click")
        self.assertLess(math.dist((click.x, click.y), aimed), 0.005)

    def test_a_pinch_let_go_between_two_pictures_at_the_drag_limit_still_clicks(self):
        run = active()
        run.feed([shape(POINT)], 0.6)
        for late in (0.0, 0.17, 0.33):
            run.c.update([shape(POINT, pinch="index")], run.now + late)
        run.now += 0.41
        run.feed([shape(POINT)], 0.1)
        self.assertEqual([k for k in run.kinds() if k != "move"], ["click"])

    def test_a_closing_fist_grabs_without_a_click(self):
        run = active(HandController(ControlSettings(mapping={"drag": "fist", "fist": "none"})))
        run.feed([shape(POINT)], 0.6)
        for finger in ("index", "middle"):  # The thumb passes them
            run.feed([shape((), at=(0.52, 0.65), pinch=finger)], 2 * STEP)
        run.feed([self.fist()], 0.8)
        run.feed([shape(POINT)], 0.4)
        self.assertEqual([k for k in run.kinds() if k != "move"], ["down", "up"])

    def test_a_closing_fist_pauses_without_a_click(self):
        run = active()
        run.feed([shape(POINT)], 0.6)
        for finger in ("index", "middle"):  # The thumb passes them
            run.feed([shape((), at=(0.52, 0.65), pinch=finger)], 2 * STEP)
        run.feed([self.fist()], 1.0)
        self.assertEqual([k for k in run.kinds() if k != "move"], ["pause"])

    def test_a_dragging_fist_may_be_called_the_other_hand(self):
        run = active(HandController(ControlSettings(mapping={"drag": "fist", "fist": "none"})))
        run.feed([shape(POINT)], 0.6)
        run.feed([self.fist()], 0.5)
        self.assertTrue(run.c.held)
        for i in range(1, 16):
            left = SimpleNamespace(points=self.fist((0.52 + 0.01 * i, 0.65)).points, label="Left")
            run.feed([left], STEP)
        self.assertTrue(run.c.held)
        self.assertGreater(run.c.cursor[0], 0.75)

    def test_a_touch_the_model_reads_as_a_gap_clicks_but_a_resting_thumb_does_not(self):
        run = active()
        run.feed([self.with_thumb(1.0)], 0.5)
        run.feed([self.with_thumb(0.40)], 0.15)
        run.feed([self.with_thumb(1.0)], 0.3)
        self.assertEqual(run.kinds().count("click"), 1)
        run.feed([self.with_thumb(0.53)], 1.0)
        run.feed([self.with_thumb(0.40)], STEP)  # One bad picture
        run.feed([self.with_thumb(0.53)], 1.0)
        self.assertEqual(run.kinds().count("click"), 1)
        self.assertNotIn("down", run.kinds())

    def test_a_thumb_that_rests_by_the_middle_finger_after_a_click_is_no_right_click(self):
        def resting(gap):
            found = shape(TWO)
            x, y = found.points[12]
            found.points[4] = (x + gap * hand_size(found.points), y)
            return found

        run = active()
        run.feed([resting(0.55)], 0.8)
        run.feed([shape(TWO, pinch="index")], 0.15)
        run.feed([resting(0.42)], 0.6)
        self.assertEqual([k for k in run.kinds() if k != "move"], ["click"])

    def test_fingers_that_part_slowly_do_not_click_twice(self):
        run = active()
        run.feed([self.with_thumb(1.0)], 0.5)
        for gap in (0.3, 0.2, 0.1, 0.1, 0.3, 0.37, 0.38, 0.4, 0.41, 0.39, 0.5, 0.7):
            run.feed([self.with_thumb(gap)], STEP)
        self.assertEqual([k for k in run.kinds() if k != "move"], ["click"])

    def test_one_picture_that_shows_a_small_gap_does_not_split_a_pinch(self):
        run = active()
        run.feed([self.with_thumb(1.0)], 0.5)
        for gap in (0.2, 0.1, 0.1, 0.4, 0.1, 0.1, 0.7):
            run.feed([self.with_thumb(gap)], STEP)
        self.assertEqual([k for k in run.kinds() if k != "move"], ["click"])

    def test_a_pinch_survives_a_camera_that_stalls(self):
        run = active()
        run.feed([self.with_thumb(0.1)], 0.1)
        run.now += 1.0  # No pictures at all, so nothing was let go either
        run.feed([self.with_thumb(0.4)], STEP)
        self.assertEqual([k for k in run.kinds() if k != "move"], ["click"])

    def test_a_small_move_draws_the_cursor_along_without_steps(self):
        run = active()
        run.feed([shape(POINT)], 0.6)
        start = run.c.cursor[0]
        run.clear()
        for i in range(1, 61):
            run.feed([shape(POINT, at=(0.5 + 0.00015 * i, 0.4))], STEP)
        moves = [start] + [a.x for a in run.actions]
        self.assertGreater(moves[-1] - start, 0.015)
        self.assertLess(max(b - a for a, b in zip(moves, moves[1:])), 0.002)


class ScrollAndZoomTests(unittest.TestCase):
    def test_side_swipe_scrolls_one_burst_each_way_without_moving_the_cursor(self):
        run = active(HandController(ControlSettings(mapping={"two_fingers": "side_swipe"})))
        run.feed([shape(POINT)], 0.3)
        target = run.c.cursor
        run.clear()
        for height in (0.5, 0.47, 0.44, 0.41, 0.37, 0.32):
            run.feed([swipe_hand((0.5, height), label="Left")], STEP)
        run.feed([swipe_hand((0.5, 0.32), label="Left")], 0.35)
        for height in (0.35, 0.39, 0.42, 0.45):
            run.feed([swipe_hand((0.5, height), label="Left")], STEP)
        self.assertEqual(
            run.actions,
            [
                Action("scroll", *target, amount=hc.SWIPE_NOTCHES),
                Action("scroll", *target, amount=-hc.SWIPE_NOTCHES),
            ],
        )

    def test_side_swipe_rejects_a_frontal_hand_horizontal_swipe_and_one_frame_spike(self):
        run = active(HandController(ControlSettings(mapping={"two_fingers": "side_swipe"})))
        for height in (0.5, 0.46, 0.4, 0.36):
            run.feed([shape(("index", "middle", "ring", "pinky"), at=(0.5, height))], STEP)
        for x in (0.4, 0.44, 0.48, 0.52):
            run.feed([swipe_hand((x, 0.45))], STEP)
        run.feed([swipe_hand((0.52, 0.30))], STEP)
        run.feed([swipe_hand((0.52, 0.45))], 0.4)
        self.assertNotIn("scroll", run.kinds())

    def test_side_swipe_restarts_dwell_after_returning_to_point(self):
        settings = ControlSettings(mapping={"two_fingers": "side_swipe", "left_click": "dwell"})
        run = active(HandController(settings))
        run.feed([shape(POINT)], 0.6)
        run.feed([swipe_hand()], 0.9)
        self.assertEqual(run.c.label, "พร้อมปัดขึ้น–ลง")
        run.feed([shape(POINT)], 0.35)
        self.assertNotIn("click", run.kinds())
        run.feed([shape(POINT)], 0.6)
        self.assertEqual(run.kinds().count("click"), 1)

    def test_small_palm_jitter_does_not_scroll_and_lowering_middle_resumes_aim(self):
        run = active(HandController(ControlSettings(mapping={"left_click": "dwell"}, smooth=1.0)))
        run.feed([shape(POINT)], 0.55)
        run.feed([shape(TWO)], 0.3)
        start = run.c.cursor
        run.clear()
        for frame in range(30):
            jitter = 0.006 if frame % 2 else -0.006
            run.feed([shape(TWO, at=(0.5, 0.40 + jitter))], STEP)
        self.assertEqual(run.c.cursor, start)
        self.assertEqual(run.actions, [])
        run.feed([shape(POINT)], STEP)
        self.assertEqual(run.kinds(), ["move"])
        run.feed([shape(POINT)], 0.8)
        self.assertEqual(run.kinds().count("click"), 1)

    def test_two_fingers_moving_up_and_down_scroll_without_moving_the_cursor(self):
        run = active()
        run.feed([shape(TWO, at=(0.5, 0.5))], 0.4)
        self.assertNotIn("scroll", run.kinds())  # Held still: nothing
        for i in range(12):
            run.feed([shape(TWO, at=(0.5, 0.5 - i * 0.01))], STEP)  # The hand rises
        up = sum(a.amount for a in run.actions if a.kind == "scroll")
        self.assertGreater(up, 0)
        run.clear()
        for i in range(12):
            run.feed([shape(TWO, at=(0.5, 0.38 + i * 0.01))], STEP)  # The hand sinks
        down = sum(a.amount for a in run.actions if a.kind == "scroll")
        self.assertLess(down, 0)
        self.assertNotIn("move", run.kinds())

    def test_zoom_is_off_unless_the_mapping_turns_it_on(self):
        far, near = (
            [shape(POINT, at=(0.2, 0.4)), shape(POINT, at=(0.8, 0.4))],
            [shape(POINT, at=(0.35, 0.4)), shape(POINT, at=(0.65, 0.4))],
        )
        run = active()
        run.feed(near, 0.3)
        run.feed(far, 0.3)
        self.assertNotIn("zoom", run.kinds())
        on = active(
            HandController(ControlSettings(mapping={**hc.DEFAULT_MAPPING, "two_hands": "zoom"}))
        )
        on.feed(near, 0.3)
        on.feed(far, 0.3)
        self.assertIn("zoom", on.kinds())
        self.assertGreater(sum(a.amount for a in on.actions if a.kind == "zoom"), 0)


class LostTrackingTests(unittest.TestCase):
    def test_no_hand_for_a_while_says_so_once(self):
        run = active()
        run.feed([shape(POINT)], 0.5)
        run.clear()
        run.feed([], 1.5)
        self.assertEqual(run.kinds().count("lost"), 1)
        run.feed([shape(POINT)], 0.3)
        self.assertEqual(run.c.label, "ชี้")  # Back to work when the hand returns


class OutputTests(unittest.TestCase):
    def test_virtual_desktop_projects_gaps_and_supports_a_monitor_on_the_left(self):
        left = Display("left", -1280, -220, 0, 680, False)
        main = Display("main", 0, 0, 1920, 1080, True)
        desktop = DesktopArea([main, left])
        self.assertEqual(desktop.point(0, 0), (left, -1280, -220))
        self.assertEqual(desktop.point(1, 1), (main, 1919, 1079))
        self.assertEqual(desktop.point(0.1, 1), (left, -960, 679))
        self.assertEqual(desktop.point(0.8, 0), (main, 1279, 0))

    def test_windows_drag_and_click_targets_follow_both_monitors(self):
        from fairy.camera import mouse

        main = Display("main", 0, 0, 1920, 1080, True)
        right = Display("right", 1920, 0, 3840, 1080, False)
        desktop = DesktopArea([main, right])
        real = WindowsMouse(desktop)
        with patch.object(mouse, "send") as sender:
            for kind, x in (("down", 0.3), ("move", 0.6), ("up", 0.8), ("right", 0.9)):
                real.apply(Action(kind, x, 0.5))
        packets = [event.u.mi for call in sender.call_args_list for event in call.args]
        moves = [event for event in packets if event.flags & mouse.MOVE]
        self.assertTrue(all(event.flags & mouse.VIRTUAL_DESKTOP for event in moves))
        self.assertEqual(
            [event.dx * desktop.width // 65536 for event in moves],
            [desktop.point(x, 0.5)[1] for x in (0.3, 0.6, 0.8, 0.9)],
        )
        self.assertEqual(
            [event.flags for event in packets if not event.flags & mouse.MOVE],
            [mouse.LEFT_DOWN, mouse.LEFT_UP, mouse.RIGHT_DOWN, mouse.RIGHT_UP],
        )
        self.assertFalse(real.left_down)

    def test_actions_become_real_input_events_with_the_right_numbers(self):
        sent = []
        import fairy.camera.mouse as mouse

        original = mouse.send
        mouse.send = lambda *inputs: sent.extend(inputs)
        try:
            real = WindowsMouse()
            real.apply(Action("move", 0.5, 0.25))
            real.apply(Action("down", 1.0, 0.0))
            self.assertTrue(real.left_down)
            real.apply(Action("up", 0.0, 1.0))
            real.apply(Action("scroll", 0.5, 0.5, amount=-2))
            real.apply(Action("click", 0.1, 0.1))
            real.apply(Action("right", 0.3, 0.3))
            real.apply(Action("double_click", 0.2, 0.2))
        finally:
            mouse.send = original
        moves = [
            i.u.mi for i in sent if i.type == 0 and i.u.mi.flags == mouse.MOVE | mouse.ABSOLUTE
        ]
        self.assertEqual((moves[0].dx, moves[0].dy), (round(0.5 * 65535), round(0.25 * 65535)))
        self.assertEqual((moves[1].dx, moves[1].dy), (65535, 0))
        flags = [i.u.mi.flags for i in sent if i.type == 0]
        self.assertIn(mouse.LEFT_DOWN, flags)
        self.assertIn(mouse.LEFT_UP, flags)
        self.assertEqual(flags[-7:-5], [mouse.RIGHT_DOWN, mouse.RIGHT_UP])
        self.assertEqual(
            flags[-4:], [mouse.LEFT_DOWN, mouse.LEFT_UP, mouse.LEFT_DOWN, mouse.LEFT_UP]
        )
        wheel = next(i.u.mi for i in sent if i.type == 0 and i.u.mi.flags == mouse.WHEEL)
        self.assertEqual(wheel.data - (1 << 32), -240)  # Two notches down (the field is unsigned)

    def test_release_all_lets_go_of_a_held_button(self):
        sent = []
        import fairy.camera.mouse as mouse

        original = mouse.send
        mouse.send = lambda *inputs: sent.extend(inputs)
        try:
            real = WindowsMouse()
            real.apply(Action("down", 0.5, 0.5))
            sent.clear()
            real.release_all()
        finally:
            mouse.send = original
        self.assertFalse(real.left_down)
        self.assertTrue(any(i.type == 0 and i.u.mi.flags == mouse.LEFT_UP for i in sent))


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.mouse = DryRunMouse()
        self.events = []
        self.coordinator = InputCoordinator(self.mouse, self.events.append)

    def test_only_the_owner_moves_the_mouse(self):
        move = Action("move", 0.5, 0.5)
        self.assertFalse(self.coordinator.apply(move))  # Nobody owns it yet
        self.assertTrue(self.coordinator.claim_hand())
        self.assertTrue(self.coordinator.apply(move))
        self.assertEqual(self.mouse.log, [move])

    def test_windows_mcp_taking_over_releases_a_held_button_and_blocks_the_hand(self):
        self.coordinator.claim_hand()
        self.coordinator.apply(Action("down", 0.5, 0.5))
        self.assertTrue(self.mouse.left_down)
        self.coordinator.mcp_begin()
        self.assertFalse(self.mouse.left_down)  # Let go at the change of owner
        self.assertEqual(self.events, ["handed_to_mcp"])
        self.assertFalse(self.coordinator.claim_hand())  # The hand cannot take it back by itself
        self.assertFalse(self.coordinator.apply(Action("move", 0.1, 0.1)))
        self.coordinator.mcp_end()
        self.assertEqual(self.coordinator.owner, "none")  # Free, but hand control must ask again
        self.assertTrue(self.coordinator.claim_hand())

    def test_the_emergency_stop_releases_and_frees_everything(self):
        self.coordinator.claim_hand()
        self.coordinator.apply(Action("down", 0.5, 0.5))
        self.coordinator.emergency_stop()
        self.assertFalse(self.mouse.left_down)
        self.assertEqual(self.coordinator.owner, "none")
        self.assertIn("emergency_stop", self.events)


class SteadinessTests(unittest.TestCase):
    def test_a_single_wild_picture_does_not_throw_the_cursor_but_a_real_jump_does_arrive(self):
        run = active()
        run.feed([shape(POINT, at=(0.45, 0.4))], 0.8)
        steady = run.c.cursor
        run.clear()
        run.feed([shape(POINT, at=(0.75, 0.6))], STEP)  # One slip of the detector
        run.feed([shape(POINT, at=(0.45, 0.4))], 0.3)
        moved = [a for a in run.actions if a.kind == "move"]
        self.assertTrue(all(abs(a.x - steady[0]) < 0.08 for a in moved))
        run.feed([shape(POINT, at=(0.75, 0.6))], 0.4)  # A real jump, seen twice, is followed
        self.assertGreater(run.c.cursor[0], steady[0] + 0.3)

    def test_two_hands_do_not_swap_when_the_labels_flip(self):
        run = active()
        mine, other = (0.4, 0.4), (0.8, 0.4)
        run.feed([shape(POINT, at=mine, label="Right"), shape(POINT, at=other, label="Left")], 0.6)
        before = run.c.cursor
        # The detector now calls my hand "Left" and the other one "Right".
        run.feed([shape(POINT, at=other, label="Right"), shape(POINT, at=mine, label="Left")], 0.5)
        self.assertAlmostEqual(run.c.cursor[0], before[0], delta=0.05)

    def test_the_cursor_catches_up_with_a_quick_hand_in_a_fraction_of_a_second(self):
        run = active()
        run.feed([shape(POINT, at=(0.4, 0.4))], 0.8)
        start = run.c.cursor[0]
        goal = start + 0.3  # The hand moves a third of the screen's width at once
        frames = 0
        while run.c.cursor[0] < start + 0.9 * (goal - start) and frames < 60:
            run.feed([shape(POINT, at=(0.4 + 0.3 * (0.58), 0.4))], STEP)
            frames += 1
        self.assertLess(frames, 8, "about a quarter of a second at 30 pictures a second")

    def test_a_trembling_hand_inside_the_dead_zone_leaves_the_cursor_alone(self):
        run = active()
        mid = (0.5, 0.4)
        run.feed([shape(POINT, at=mid)], 0.6)
        run.clear()
        for i in range(30):
            run.feed([shape(POINT, at=(mid[0] + (0.0008 if i % 2 else -0.0008), mid[1]))], STEP)
        xs = {round(a.x, 5) for a in run.actions if a.kind == "move"}
        self.assertLessEqual(len(xs), 2)  # Almost no movement came out of the tremble

    def test_a_pinch_while_the_hand_sweeps_across_is_not_a_click(self):
        run = active()
        run.feed([shape(POINT, at=(0.35, 0.4))], 0.3)
        run.clear()
        for i in range(8):  # A fast sweep, pinching on the way
            run.feed([shape(POINT, at=(0.35 + i * 0.04, 0.4), pinch="index")], STEP)
        run.feed([shape(POINT, at=(0.65, 0.4))], 0.3)
        self.assertNotIn("click", run.kinds())
        self.assertNotIn("down", run.kinds())

    def test_a_hand_that_just_came_back_cannot_click_at_once(self):
        run = active()
        run.feed([shape(POINT)], 0.5)
        run.feed([], hc.LOST_AFTER + 0.2)
        self.assertEqual(run.c.state, "lost")
        run.clear()
        run.feed([shape(POINT, pinch="index")], 0.15)  # Back, and pinching straight away
        run.feed([shape(POINT)], 0.2)
        self.assertNotIn("click", run.kinds())
        run.feed([shape(POINT)], 0.4)  # Settled: now a pinch counts
        run.feed([shape(POINT, pinch="index")], 0.15)
        run.feed([shape(POINT)], 0.2)
        self.assertEqual(run.kinds().count("click"), 1)

    def test_the_pinch_ease_decides_how_loose_a_pinch_still_counts(self):
        def loose(ease):
            run = active(HandController(ControlSettings(pinch_ease=ease)))
            run.feed([shape(POINT)], 0.6)
            run.clear()
            wide = shape(POINT, pinch="index")
            ratio_gap = (
                0.30  # Fingertips 0.3 hand sizes apart: between the strict and the easy limit
            )
            size = hand_size(wide.points)
            wide.points[4] = (wide.points[8][0] + ratio_gap * size, wide.points[8][1])
            run.feed([wide], 0.15)
            run.feed([shape(POINT)], 0.2)
            return run.kinds().count("click")

        self.assertEqual(loose(0.7), 0)
        self.assertEqual(loose(1.25), 1)


if __name__ == "__main__":
    unittest.main()
