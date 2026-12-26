"""Fairy's pointer: every action has its sign, it comes to rest, and it never moves where a screen capture sees it."""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from fairy import ai_cursor, desktop_control
from fairy.freefall.drive import DriveExecutor

KINDS = ("glide", "click", "right", "double", "uia_click", "press", "type", "key", *ai_cursor.WAYS)


class PointerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.now = 50.0
        for target, name, value in (
            (ai_cursor, "physical_to_logical", lambda x, y: (float(x), float(y))),
            (ai_cursor, "native_flags", lambda window: None),
            (ai_cursor, "time", SimpleNamespace(perf_counter=lambda: self.now)),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def cursor(self, unseen=True, motion=True):
        with patch.object(ai_cursor, "unseen", return_value=unseen):
            cursor = ai_cursor.AICursor(motion=motion)
        self.addCleanup(cursor.hide_now)
        return cursor

    def run_for(self, cursor, seconds):
        for _ in range(round(seconds / 0.016)):
            self.now += 0.016
            cursor.tick(self.now)

    def picture(self, cursor):
        image = QImage(cursor.size(), QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(0)
        cursor.render(image, renderFlags=cursor.RenderFlag.DrawChildren)
        return image

    def test_every_action_looks_different_and_works_without_motion(self):
        for motion in (True, False):
            seen = []
            for kind in KINDS:
                cursor = self.cursor(motion=motion)
                cursor.handle(kind, 400, 300)
                self.run_for(cursor, 0.3)
                seen.append(self.picture(cursor))
            same = [
                (KINDS[a], KINDS[b]) for a in range(len(KINDS)) for b in range(a) if seen[a] == seen[b]
            ]
            self.assertEqual(same, [("uia_click", "click")], motion)  # A press without the mouse is a press

    def test_a_press_is_drawn_when_the_arrow_arrives_not_before(self):
        cursor = self.cursor()
        cursor.handle("glide", 100, 100)
        self.run_for(cursor, 1)
        cursor.handle("click", 1500, 900)
        self.run_for(cursor, 0.05)
        self.assertEqual(cursor.ripples, [])
        self.run_for(cursor, 0.35)
        self.assertEqual([r[:3] for r in cursor.ripples], [("click", 1500, 900)])

    def test_a_long_action_keeps_its_sign_until_it_is_over_and_a_short_one_can_be_seen(self):
        cursor = self.cursor()
        cursor.handle("type", 400, 300)
        self.run_for(cursor, 5)
        self.assertEqual(cursor.act, "type")
        cursor.handle("rest", 0, 0)
        self.run_for(cursor, 0.05)
        self.assertEqual(cursor.act, "")
        cursor.handle("key", 0, 0)
        self.assertEqual((cursor.x.target, cursor.y.target), (400, 300))  # Keys have no place: it stays
        cursor.handle("rest", 0, 0)
        self.run_for(cursor, 0.3)
        self.assertEqual(cursor.act, "key")
        self.run_for(cursor, 0.6)
        self.assertEqual(cursor.act, "")

    def test_a_drag_holds_until_it_is_let_go(self):
        cursor = self.cursor()
        cursor.handle("press", 100, 100)
        cursor.handle("glide", 300, 100)
        self.run_for(cursor, 1)
        self.assertEqual((cursor.pressed_at, cursor.act), ((100, 100), "press"))
        cursor.handle("release", 0, 0)
        self.run_for(cursor, 1)
        self.assertEqual((cursor.pressed_at, cursor.act), (None, ""))
        self.assertEqual(cursor.squish.value, 1.0)

    def test_where_captures_see_it_nothing_moves_while_fairy_looks(self):
        hidden, seen = self.cursor(), self.cursor(unseen=False)
        for cursor in (hidden, seen):
            cursor.handle("click", 400, 300)
            self.run_for(cursor, 4)
        self.assertEqual(hidden.timer.interval(), ai_cursor.RESTING)  # The calm light around the eye
        self.assertFalse(seen.timer.isActive())
        other = self.cursor(unseen=False)
        other.handle("scroll_down", 400, 300)  # Two captures are compared to see whether the page moved
        self.assertFalse(other.isVisible())

    def test_words_stand_beside_the_eye_only_where_captures_do_not_see_them(self):
        hidden, seen = self.cursor(motion=False), self.cursor(unseen=False, motion=False)
        for cursor in (hidden, seen):
            cursor.handle("click", 100, 100)
            self.run_for(cursor, 2)
        plain = self.picture(hidden)
        self.assertEqual(self.picture(seen), plain)
        for cursor in (hidden, seen):
            cursor.say("กดปุ่ม “บันทึก” ในหน้าต่างที่มีชื่อยาวมาก", 3, 7)
            self.run_for(cursor, 0.1)
        self.assertEqual(self.picture(seen), plain)
        self.assertNotEqual(self.picture(hidden), plain)
        self.assertTrue(hidden.words.endswith("…"))
        self.assertLess(hidden.long.value, 175)
        hidden.say("")
        self.run_for(hidden, 0.1)
        self.assertEqual(self.picture(hidden), plain)

    def test_the_capsule_stays_on_the_screen_at_its_right_and_lower_edge(self):
        cursor = self.cursor(motion=False)
        area = QApplication.primaryScreen().geometry()
        cursor.handle("click", area.right() - 10, area.bottom() - 10)
        cursor.say("กดปุ่มเริ่ม", 1, 2)
        self.run_for(cursor, 2)
        picture = self.picture(cursor)
        black = [
            (x + cursor.geometry().x(), y + cursor.geometry().y())
            for x in range(0, picture.width(), 2)
            for y in range(0, picture.height(), 2)
            if picture.pixelColor(x, y).name() == "#000000" and picture.pixelColor(x, y).alpha() == 255
        ]
        self.assertTrue(black)
        self.assertTrue(all(area.contains(*place) for place in black))

    def test_it_goes_away_and_comes_back(self):
        cursor = self.cursor()
        cursor.handle("click", 400, 300)
        self.run_for(cursor, 1)
        cursor.handle("hide", 0, 0)
        self.assertTrue(cursor.idle.isActive() and cursor.isVisible())
        cursor.leave()
        self.run_for(cursor, 0.6)
        self.assertFalse(cursor.isVisible() or cursor.timer.isActive())
        cursor.handle("glide", 20, 20)
        self.assertTrue(cursor.isVisible() and not cursor.leaving)


class EventTests(unittest.TestCase):
    """What the hands of Fairy tell the pointer."""

    def test_the_drive_shows_typing_keys_scrolling_and_dragging(self):
        focused = SimpleNamespace(focused=True, x=70, y=80)
        hands = SimpleNamespace(agent=Mock(), planner=SimpleNamespace(elements=[focused]))

        def shown(verb, args=None, step=None):
            hands.agent.point.reset_mock()
            DriveExecutor.show_input(hands, verb, args or {}, step or {})
            return [call.args for call in hands.agent.point.call_args_list]

        self.assertEqual(shown("type"), [("type", (70, 80))])
        self.assertEqual(shown("press"), [("key", (0, 0))])
        self.assertEqual(shown("click"), [])  # Shown before, once the target was checked
        self.assertEqual(shown("drag", step={"from": [1, 2], "to": [3, 4]}), [("press", [1, 2]), ("glide", [3, 4])])
        for across, along, way in ((0, 5, "down"), (0, -5, "up"), (-5, 0, "left"), (5, 0, "right")):
            step = {"x": 9, "y": 8}
            self.assertEqual(shown("scroll", {"dx": across, "dy": along}, step), [("scroll_" + way, (9, 8))])

    def test_a_simple_order_shows_its_key_too(self):
        session = SimpleNamespace(
            target=1, status=AsyncMock(), call=AsyncMock(return_value={"content": []}), tools=frozenset()
        )

        class Connection:
            async def __aenter__(self):
                return session

            async def __aexit__(self, *_):
                return None

        shown = []
        with (
            patch.object(desktop_control, "initial_control", AsyncMock()),
            patch.object(desktop_control.desktop_shortcuts, "check_focus"),
        ):
            plan = desktop_control.Command("shortcut", "ctrl+r")
            result = asyncio.run(
                desktop_control.execute(plan, Mock(), connect=Connection, cursor=lambda *event: shown.append(event))
            )
        self.assertEqual(result, ("desktop_shortcut_sent", "ctrl+r"))
        self.assertEqual(shown, [("key", 0, 0), ("rest", 0, 0)])


if __name__ == "__main__":
    unittest.main()
