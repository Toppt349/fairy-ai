import unittest
from types import SimpleNamespace

from fairy.camera import handcontrol as hc
from fairy.camera.handcontrol import Action, ControlSettings, HandController
from fairy.camera.mouse import DryRunMouse, InputCoordinator, WindowsMouse
from tests.test_vision import hand

STEP = 1 / 30


def shape(out=(), at=(0.5, 0.4), pinch=None, label="Right", scale=1.0):
    """A hand with these fingers out, its index tip at `at`, optionally pinching (thumb tip onto "index" or "middle")."""
    points = hand(out, label)
    tip = points[8]
    # Put the hand where we want it (the index tip at `at`) and scale it about the tip.
    moved = [((x - tip[0]) * scale + at[0], (y - tip[1]) * scale + at[1]) for x, y in points]
    if pinch in ("index", "middle"):
        target = moved[8 if pinch == "index" else 12]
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


class DragTests(unittest.TestCase):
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


class ScrollAndZoomTests(unittest.TestCase):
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
            size = hc.hand_size(wide.points)
            wide.points[4] = (wide.points[8][0] + ratio_gap * size, wide.points[8][1])
            run.feed([wide], 0.15)
            run.feed([shape(POINT)], 0.2)
            return run.kinds().count("click")

        self.assertEqual(loose(0.7), 0)
        self.assertEqual(loose(1.25), 1)


if __name__ == "__main__":
    unittest.main()
