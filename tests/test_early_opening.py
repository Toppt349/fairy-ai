"""The app an order begins with opens while the rest of the order is still being said."""

import asyncio
import threading
import unittest
from concurrent.futures import Future
from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication

from fairy import apps, window_tools
from fairy.apps import App
from fairy.desktop_control import early_launch
from fairy.voice_worker import Conversation
from tests import test_desktop as desktop

NOTEPAD = App("Notepad", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App")
CHROME = App("Google Chrome", "Chrome")
APPS = [NOTEPAD, CHROME, App("Calculator", "Calc!App"), App("Spotify", "Spotify!App"), App("Paint", "Paint!App")]


class HalfHeardTests(unittest.TestCase):
    def test_the_name_is_whole_once_its_job_has_begun(self):
        for heard, name in (
            ("เปิด Notepad แล้วพิมพ์", "Notepad"),
            ("เปิด Chrome แล้วค้นหา", "Google Chrome"),
            ("ช่วยเปิดเครื่องคิดเลขแล้วก่อน", "Calculator"),  # "กด 25" is not finished yet
            ("เปิดเครื่องคิดเลข คำนวณ", "Calculator"),
            ("เปิด Spotify แล้วเล่นเพลงที่ถูก", "Spotify"),
            ("open Notepad and type", "Notepad"),
        ):
            plan = early_launch(heard, APPS)
            self.assertEqual((plan.action, plan.target), ("launch", name), heard)

    def test_nothing_opens_for_a_name_alone_a_complaint_or_anything_else(self):
        for heard in (
            "เปิด Notepad", "เปิด Google", "เปิด Chrome แล้ว", "เปิด Chrome แล้วนะ", "เปิด Chrome แล้วไม่ขึ้น", "เปิด Chrome ไม่ได้",
            "เปิด Chrome แล้วทำไมมันช้า", "อย่าเปิด Chrome แล้วกด", "เปิด YouTube แล้วค้นหาแมว", "เปิดประตูแล้วเดินออกไป",
            "เปิดโปรแกรม Photoshop แล้วกด", "พิมพ์ว่าเปิด Notepad แล้วกด", "ปิด Notepad แล้วเปิด", "",
        ):  # fmt: skip
            self.assertIsNone(early_launch(heard, APPS), heard)


class OpenAheadTests(unittest.TestCase):
    def test_the_order_waits_for_the_app_on_its_way_and_starts_no_second_copy(self):
        windows, begun = {}, threading.Event()

        def start(app, url=None):
            begun.set()
            threading.Timer(0.4, windows.update, ({7: ("Untitled - Notepad", r"C:\x\notepad.exe")},)).start()

        with (
            patch.object(apps, "app_windows", lambda: dict(windows)),
            patch.object(apps, "foreground", lambda: 7 if windows else 1),
            patch.object(apps, "window_title", return_value="Untitled - Notepad"),
            patch.object(apps, "window_pid", return_value=99),
            patch.object(apps, "user32") as api,
            patch.object(apps, "start", side_effect=start) as started,
        ):
            api.GetWindowLongW.return_value, api.IsWindow.return_value = 0, 1
            apps.open_ahead(NOTEPAD)
            self.assertTrue(begun.wait(2))
            apps.open_ahead(NOTEPAD)  # Asked twice: still on its way
            self.assertEqual(asyncio.run(apps.launch(NOTEPAD, timeout=3)), "Untitled - Notepad")
            started.assert_called_once()

    def test_an_app_that_did_not_open_is_tried_again_by_the_order(self):
        with patch.object(apps, "app_windows", return_value={}), patch.object(apps, "user32"):
            with patch.object(apps, "start", side_effect=OSError) as started:
                apps.open_ahead(CHROME)
                with self.assertRaises(OSError):
                    asyncio.run(apps.launch(CHROME))
                self.assertEqual(started.call_count, 2)


class SpeakingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        desktop.DesktopTests.setUp(self)
        self.main = desktop.DesktopTests.window(self)
        self.main.store.set_preference("desktop_control", "1")
        window_tools.toggle_live_session(self.main, start_mic=False)
        self.assertTrue(window_tools.live_control(self.main))
        for target, value in (("installed", MagicMock(get=MagicMock(return_value=APPS))), ("open_ahead", MagicMock())):
            patcher = patch(f"fairy.voice_ui.{target}", value)
            setattr(self, target, patcher.start())
            self.addCleanup(patcher.stop)

    def say(self, *heard):
        self.main.voice.handle_event("begin", "")
        for words in heard:
            self.main.voice.handle_event("partial", words)

    def test_the_app_opens_once_while_the_order_is_being_said(self):
        self.say("เปิด Notepad", "เปิด Notepad แล้วพิมพ์", "เปิด Notepad แล้วพิมพ์สวัสดี")
        self.open_ahead.assert_called_once_with(NOTEPAD)
        self.assertIn("Notepad", self.main.status.text())
        self.say("เปิด Chrome แล้วค้นหา")
        self.assertEqual(self.open_ahead.call_args.args, (CHROME,))

    def test_only_where_the_order_itself_would_open_it_without_asking(self):
        heard = "เปิด Chrome แล้วค้นหา"
        for key, value in (
            ("desktop_control", "0"), ("drive_mode", "guide"), ("plan_preview", "1"), ("desktop_prompt", "1"), ("web_mode", "offline"),
        ):  # fmt: skip
            before = self.main.store.preference(key, "")
            self.main.store.set_preference(key, value)
            self.say(heard)
            self.main.store.set_preference(key, before or {"drive_mode": "drive", "web_mode": "auto"}.get(key, "0"))
            self.open_ahead.assert_not_called()
        self.main.ask_goal = "เปิดเพลง"  # The words are an answer
        self.say(heard)
        self.main.ask_goal = ""
        self.main.worker = MagicMock(desktop=None)  # A job is on its way
        self.say(heard)
        self.main.worker = None
        self.main.control_only = False  # Chat
        self.say(heard)
        self.open_ahead.assert_not_called()
        self.main.control_only = True
        self.say(heard)
        self.open_ahead.assert_called_once()


class PreviewTests(unittest.TestCase):
    def session(self, **options):
        self.events = []
        session = Conversation(
            {"armed": False, "live_session": True, "fast_endpoint": True, "orders": True, **options},
            notify=lambda kind, value="": self.events.append((kind, value)),
        )
        self.addCleanup(session.close)
        return session

    def previewed(self, session, words):
        """The time of the next preview after this one."""
        session.part_at = 4.4
        session.partial_job = Future()
        session.partial_job.set_result((session.generation, words))
        session.tick()
        self.assertIn(("partial", words), self.events)
        return session.part_at

    def test_an_opening_with_no_job_after_its_name_yet_is_looked_at_again_at_once(self):
        session = self.session()
        for words in ("เปิด Notepad", "แฟรี่ ช่วยเปิดเครื่องคิดเลข", "Open Notepad", "เปิดเครื่องคิดเลขแล้วค่ะ"):
            self.assertEqual(self.previewed(session, words), 0, words)
        for words in ("เปิด Notepad แล้วพิมพ์", "เปิดเพลงที่ถูกใจใน", "เลื่อนลง", "เปิดเครื่องคิดเลข คำนวณ 125 คูณ 8 บวก 40"):
            self.assertEqual(self.previewed(session, words), 4.4, words)
        self.assertEqual(self.previewed(self.session(orders=False), "เปิด Notepad"), 4.4)  # Only talking

    def test_the_final_words_wait_in_line_behind_a_preview(self):
        session = self.session()
        session.endpoint = MagicMock(in_speech=False)
        session.endpoint.process.return_value = None
        session.audio.extend(desktop_tone())
        session.partial_job = Future()  # Still running
        with patch.object(session.executor, "submit") as submit:
            for _ in range(2):
                session.feed(bytes(960))
            submit.assert_called_once()  # Not only after the whole pause
            self.assertIsNotNone(session.early_job)
        session.partial_job = None


def desktop_tone():
    from tests.test_duplex import make_tone

    return make_tone(440, 0.4)


if __name__ == "__main__":
    unittest.main()
