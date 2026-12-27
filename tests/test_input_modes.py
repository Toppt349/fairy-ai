import unittest
from dataclasses import replace
from unittest.mock import patch

from fairy import control_model, gemini_live, window_tools
from fairy.core import Provider
from fairy.desktop_control import Command
from fairy.providers import ChatProvider
from tests import test_desktop as desktop


class InputModes(unittest.TestCase):
    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = desktop.DesktopTests.window

    def setUp(self):
        desktop.DesktopTests.setUp(self)
        desktop.DesktopTests.chat_model(self)
        self.store.set_preference("desktop_control", "1")
        self.store.set_preference("desktop_launch", "1")
        self.store.set_preference("web_mode", "offline")

    def test_chat_never_launches_and_cannot_escalate(self):
        window = self.window()
        self.assertTrue(window.chat_mode_btn.isChecked())
        self.assertFalse(window.control_marker_allowed(window.profile, "auto"))
        self.assertFalse(window.send(forced_plan=Command("agent", "click OK")))

        async def reply(provider, messages, **kwargs):
            yield "[[CONTROL: click OK]]"

        with (
            patch.object(ChatProvider, "stream", reply),
            patch("fairy.apps.start") as launch,
            patch("fairy.window.desktop_control.direct_launch") as direct,
        ):
            window.input.setPlainText("เปิดเครื่องคิดเลข")
            self.assertTrue(window.send())
            self.assertIsNone(window.worker.desktop)
            desktop.until(lambda: window.worker is None)
            direct.assert_not_called()
            launch.assert_not_called()

    def test_draft_live_and_control_only(self):
        window = self.window()
        window.input.setPlainText("สวัสดี")
        window_tools.toggle_live_session(window, start_mic=False)
        self.assertTrue(window.control_only)
        window_tools.toggle_live_session(window)
        self.assertFalse(window_tools.live_session_active(window))
        self.assertFalse(window.control_only)
        window.freefall_btn.click()
        self.assertEqual(window.prompt(), "สวัสดี")
        self.assertTrue(window.freefall_btn.isChecked())
        self.assertFalse(window.send())
        self.assertIsNone(window.worker)
        window.chat_mode_btn.click()
        self.assertFalse(window.control_only)
        self.assertEqual(self.store.preference("desktop_control"), "1")

    def test_control_mode_sends_plain_orders_and_says_when_it_did_not(self):
        window = self.window()
        window.freefall_btn.click()
        for order in ('กดค้นหา แล้วพิมพ์ "lofi hip hop" แล้วกด Enter', "กดเล่น", "กดส่ง", "ค้นหา lofi hip hop", "ใน YouTube กดค้นหา"):
            with patch.object(window, "own_tools") as reached, patch.object(window, "memory_answer", side_effect=StopIteration) as sent:
                window.input.setPlainText(order)
                self.assertTrue(window.submit.isEnabled())
                with self.assertRaises(StopIteration):
                    window.send()
                plan = sent.call_args.args[2]
                self.assertEqual((plan.action, plan.target), ("agent", order))
                reached.assert_not_called()
        for talk in ("สวัสดี", "ทำไมกดส่งไม่ได้"):
            window.input.setPlainText(talk)
            self.assertFalse(window.send())
            self.assertEqual(window.status.text(), window.t("mode_control_refused"))
            self.assertEqual(window.prompt(), talk)

    def test_control_mode_takes_a_wish_when_the_model_here_can_tell_what_is_meant(self):
        window = self.window()
        window.freefall_btn.click()
        window.profile = replace(window.profile, provider=Provider.FAIRY)
        for guide, words, taken in (
            ("gemma", "กลับไปหน้าหลัก", True), (None, "กลับไปหน้าหลัก", False), ("gemma", "ทำไมกดส่งไม่ได้", False), ("gemma", "วันนี้อากาศเป็นยังไง", False),
        ):
            with (
                self.subTest(words, guide=guide), patch.object(control_model, "guide", return_value=guide),
                patch.object(window, "memory_answer", side_effect=StopIteration) as sent,
            ):
                window.input.setPlainText(words)
                if taken:
                    with self.assertRaises(StopIteration):
                        window.send()
                    self.assertEqual(sent.call_args.args[2], Command("agent", words, "unclear"))
                else:
                    self.assertFalse(window.send())
                    self.assertEqual(window.status.text(), window.t("mode_control_refused"))
        with patch.object(control_model, "guide", return_value="gemma"), patch.object(window_tools, "live_control", return_value=True):
            self.assertFalse(window.may_be_wish("กลับไปหน้าหลัก"))  # The room is heard

    def test_live_chat_has_no_screen_tools(self):
        setup = gemini_live.build_setup_message(
            "fixture", chat_only=True, playbook_context="private"
        )["setup"]
        self.assertNotIn("tools", setup)
        self.assertNotIn("private", str(setup))

    def test_control_voice_ignores_chat_and_keeps_draft(self):
        window = self.window()
        window.freefall_btn.click()
        window_tools.toggle_live_session(window, start_mic=False)
        window.input.setPlainText("draft")
        with patch.object(ChatProvider, "stream") as stream:
            for heard in ("สวัสดี", "ไปกินข้าวกัน", "ดูดีนะวันนี้"):
                window.voice.handle_event("final", heard)
                self.assertIsNone(window.worker)
            stream.assert_not_called()
        self.assertIsNone(window.worker)
        self.assertEqual(window.prompt(), "draft")

    def test_buttons_fit(self):
        window = self.window()
        for width, height in [(800, 455), (880, 600), (1280, 720), (1920, 1080)]:
            window.resize(width, height)
            desktop.QApplication.processEvents()
            for btn in (window.chat_mode_btn, window.freefall_btn):
                self.assertTrue(btn.isVisible())
                self.assertTrue(btn.parentWidget().rect().contains(btn.geometry()))
                self.assertGreaterEqual(
                    btn.width(), btn.fontMetrics().horizontalAdvance(btn.text())
                )
