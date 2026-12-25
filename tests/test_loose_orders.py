"""Orders in loose words ("เสียงดังไปหน่อย") in the local live session: the small text model tells what is meant.

The model is a stand-in here; how often it is right was measured apart (see fairy/freefall/loose.py)."""

import asyncio
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fairy import desktop_control, desktop_shortcuts, sysfast
from fairy.freefall import loose, picker
from tests import test_desktop as desktop
from tests import test_freefall_brain as brain

NUMBER = {words: number for number, (_, words) in enumerate(loose.ORDERS, 1)}


class LooseOrderTests(unittest.IsolatedAsyncioTestCase):
    async def order(self, answer, said="อะไรสักอย่าง", title=""):
        with patch.object(picker, "ask", AsyncMock(return_value=answer)) as ask:
            order = await loose.order("gemma", said, title, "chrome")
        self.assertIn(said, ask.call_args.args[2])
        return order

    async def test_only_a_sure_choice_becomes_an_order(self):
        self.assertEqual(await self.order((NUMBER["ลดเสียงลง"], 0.9)), "ลดเสียงลง")
        for answer in ((NUMBER["ลดเสียงลง"], 0.5), None):
            self.assertEqual(await self.order(answer), "")
        self.assertEqual(await self.order((NUMBER[loose.AS_SAID], 0.9), "ไปหมวดกีฬา"), "ไปหมวดกีฬา")

    async def test_full_screen_is_a_key_for_a_video_and_the_window_elsewhere(self):
        full = (NUMBER[loose.FULL], 0.9)
        self.assertEqual(await self.order(full, title="แมว - YouTube - Google Chrome"), "กดคีย์ f")
        self.assertEqual(await self.order(full, title="Untitled - Notepad"), "ขยายหน้าต่าง")

    def test_every_choice_is_an_order_that_needs_no_other_model(self):
        for _, words in loose.ORDERS:
            if words not in (loose.FULL, loose.AS_SAID):
                plan = desktop_control.command(words, [])
                self.assertIn(plan and plan.action, ("media", "scroll", "shortcut", "window"), words)
        self.assertEqual(desktop_control.command("ขยายหน้าต่าง", []).value, "maximized")
        self.assertTrue(desktop_control.ordered("กดคีย์ f", spoken=True))

    def test_the_prompt_numbers_match_the_list(self):
        for number, (meaning, _) in enumerate(loose.ORDERS, 1):
            self.assertIn(f"\n{number} {meaning}", loose.PROMPT)

    def test_once_more(self):
        for said in ("อีกที", "อีกทีนึง", "ทำแบบเมื่อกี้อีกที", "เอาอีกครั้งนะ", "ขออีกรอบ", "กดอีกที"):
            self.assertTrue(loose.AGAIN.fullmatch(said), said)
        for said in ("เอาอีกจานไหม", "พรุ่งนี้ค่อยมาอีกที", "เล่นเพลงเดิมอีกที"):
            self.assertFalse(loose.AGAIN.fullmatch(said), said)

    async def test_louder_and_quieter_can_be_heard(self):
        for words, presses in (("ลดเสียงลง", 5), ("เสียงดังขึ้น", 5), ("ปิดเสียง", 1), ("เพลงก่อนหน้า", 1)):
            with patch.object(sysfast, "press_media") as press:
                await desktop_control.execute(desktop_control.command(words, []), lambda *a: None)
            self.assertEqual(press.call_count, presses, words)

    def test_zoom_stays_out_of_programs_where_the_keys_mean_something_else(self):
        for words, keys in (("ซูมเข้า", "ctrl+="), ("ขยายตัวหนังสือหน่อย", "ctrl+="), ("ซูมออก", "ctrl+-")):
            self.assertEqual(desktop_control.command(words, []).target, keys)
            self.assertIn("chrome.exe", desktop_shortcuts.SCOPES[keys])
            self.assertNotIn("winword.exe", desktop_shortcuts.SCOPES[keys])

    def test_the_site_is_told_but_not_what_the_page_is_about(self):
        window = {"foreground": 7, "window_pid": 9, "window_title": "ข่าวลับ - YouTube - Google Chrome", "process_path": r"C:\x\chrome.exe"}
        with patch.multiple(loose.apps, **{name: MagicMock(return_value=value) for name, value in window.items()}):
            self.assertEqual(loose.in_front()[1], "chrome - YouTube")
            loose.apps.process_path.return_value = r"C:\x\notepad.exe"
            self.assertEqual(loose.in_front()[1], "notepad")
            loose.apps.window_pid.return_value = loose.os.getpid()
            self.assertEqual(loose.in_front(), ("", ""))


class LiveLooseOrderTests(unittest.TestCase):
    """Through the real window and voice; the microphone, the model and the screen are stand-ins."""

    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = brain.BrainTests.window

    def setUp(self):
        brain.BrainTests.setUp(self)
        self.main = self.window()
        self.main._live_session_active = True
        self.voice = self.main.voice
        self.voice.process, self.voice.armed = MagicMock(), True
        self.addCleanup(lambda: (setattr(self.voice, "process", None), setattr(self.main, "_live_session_active", False)))
        self.answer, self.asked, self.ready = "", [], threading.Event()
        self.ready.set()

        async def order(name, said, title, program):
            self.asked.append(said)
            await asyncio.to_thread(self.ready.wait, 5)
            return self.answer

        self.enterContext(patch.object(loose, "order", order))
        self.enterContext(patch.object(loose, "in_front", return_value=("", "")))
        self.enterContext(patch.object(picker, "installed", return_value="gemma"))

    def say(self, words, answer=""):
        """What reaches the request path for these words: [(words, plan)]."""
        sent, real = [], self.main.send
        self.answer = answer

        def send(quick_prompt=None, forced_plan=None):
            plan = forced_plan or desktop_control.command(quick_prompt, [])
            if plan and plan.action != "maybe" or desktop_control.ordered(quick_prompt, spoken=True):
                sent.append((quick_prompt, forced_plan))
                self.main.worker = SimpleNamespace(desktop=True)
                return True
            return real(quick_prompt=quick_prompt)  # The real refusal

        before = len(self.asked)
        with patch.object(self.main, "send", send), patch.object(self.voice, "reply") as reply:
            self.voice.handle_event("final", words)
            if len(self.asked) > before or not sent:
                desktop.QTest.qWait(150)
        self.main.worker = None
        self.replies = [call.args for call in reply.call_args_list]
        return sent

    def test_loose_words_are_carried_out_and_told(self):
        self.assertEqual(self.say("เสียงดังไปหน่อย", "ลดเสียงลง"), [("ลดเสียงลง", None)])
        self.assertEqual(self.replies, [("รับทราบค่ะ", "เข้าใจว่า: ลดเสียงลง")])  # Said aloud, the order could be heard again
        sent = self.say("ไปหมวดกีฬา", "ไปหมวดกีฬา")
        self.assertEqual([(words, plan.action, plan.target) for words, plan in sent], [("ไปหมวดกีฬา", "agent", "ไปหมวดกีฬา")])

    def test_from_the_spoken_words_to_the_key_that_is_pressed(self):
        self.answer = "ลดเสียงลง"
        with patch.object(sysfast, "press_media") as press, patch.object(self.voice, "reply"):
            self.voice.handle_event("final", "เสียงดังไปหน่อย")
            desktop.until(lambda: press.call_count == 5 and self.main.worker is None)
        self.assertEqual({call.args for call in press.call_args_list}, {("down", "")})
        self.assertEqual(self.voice.last_order, "ลดเสียงลง")

    def test_talk_in_the_room_does_nothing(self):
        self.assertEqual(self.say("ไปกินข้าวกันไหม"), [])
        self.assertEqual((self.asked, self.replies), (["ไปกินข้าวกันไหม"], []))

    def test_fairys_own_voice_is_not_an_order(self):
        self.voice.speech("รับทราบค่ะ จะทำต่อจากงานนี้: เสียงดังไปหน่อย")
        self.assertEqual(self.say("งานนี้: เสียงดังไปหน่อย", "ลดเสียงลง"), [])
        self.assertEqual(self.asked, [])

    def test_talk_among_waiting_orders_does_not_hold_up_the_next(self):
        send = MagicMock(side_effect=lambda quick_prompt: quick_prompt == "เลื่อนลง")
        self.voice.queue = ["ไปกินข้าวกันไหม", "เลื่อนลง"]
        with patch.object(self.main, "send", send):
            self.voice.run_next()
            desktop.until(lambda: send.call_count == 2)
        self.assertEqual((send.call_args.kwargs["quick_prompt"], self.voice.queue), ("เลื่อนลง", []))

    def test_a_clear_order_does_not_wait_for_the_model(self):
        self.assertEqual(self.say("เลื่อนลง"), [("เลื่อนลง", None)])
        self.assertEqual(self.asked, [])

    def test_once_more_repeats_the_last_order(self):
        self.say("เลื่อนลง")
        self.assertEqual(self.say("อีกที"), [("เลื่อนลง", None)])
        self.assertEqual(self.asked, [])

    def test_an_answer_that_comes_too_late_is_dropped(self):
        self.ready.clear()
        self.answer = "ลดเสียงลง"
        with patch.object(self.voice, "send_live", return_value=False) as send:
            self.voice.submit_live("เสียงดังไปหน่อย")
            desktop.until(lambda: self.asked)
            self.voice.loosely = ""  # As the next sentence does
            self.ready.set()
            desktop.QTest.qWait(150)
        send.assert_called_once()  # Only the first try

    def test_in_chat_mode_the_model_is_not_asked(self):
        self.main.control_only = False
        with patch.object(self.main, "send", return_value=False):
            self.voice.submit_live("เสียงดังไปหน่อย")
        desktop.QTest.qWait(50)
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
