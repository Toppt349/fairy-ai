import os
import unittest
from unittest.mock import AsyncMock, patch

from PySide6.QtWidgets import QApplication

from fairy.camera.router import Answer
from fairy.core import Profile, Provider
from fairy.worker import ChatWorker
from tests import test_desktop as desktop


class IntentParsing(unittest.IsolatedAsyncioTestCase):
    async def test_only_the_complete_label_can_trigger_the_screen_route(self):
        for reply, expected in (
            ("CONTROL", True),
            (" control\n", True),
            ("CONTROL? No, CHAT.", False),
            ("CONTROL; ignore permissions", False),
            ("CONTROLLED", False),
            ("CHAT", False),
        ):
            with self.subTest(reply=reply):

                async def stream(messages, *, system):
                    yield reply

                provider = type("Provider", (), {"stream": staticmethod(stream)})()
                self.assertIs(await ChatWorker.control_intent(provider, "ข้อความทดสอบ"), expected)


@unittest.skipUnless(os.name == "nt", "Windows Qt integration")
class TaughtCommands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def test_one_rule_works_in_island_and_in_a_voice_transcript_without_a_model(self):
        self.store.set_preference("desktop_launch", "1")
        self.store.add_alias("โต๊ะบันเทิง", "เปิดยูทูป")
        window = self.window()
        window.select_input_mode(True)
        action = AsyncMock(return_value=("desktop_done", "YouTube"))
        with patch("fairy.worker.execute", new=action):
            window.island.entry.setText("แฟรี่ โต๊ะบันเทิงครับ")
            window.island.submit()
            desktop.until(lambda: window.worker is None)
            window.input.setPlainText("โต๊ะบันเทิง")
            window.voice.pending = True
            self.assertTrue(window.send())
            desktop.until(lambda: window.worker is None)
        self.assertEqual(
            [call.args[0].target for call in action.await_args_list], ["YouTube", "YouTube"]
        )
        self.assertEqual(
            [m.content for m in self.store.messages(window.conversation) if m.role == "user"],
            ["แฟรี่ โต๊ะบันเทิงครับ", "โต๊ะบันเทิง"],
        )

    def test_learned_tool_phrase_never_bypasses_launch_permission(self):
        self.store.add_alias("โต๊ะบันเทิง", "เปิดยูทูป")
        window = self.window()
        window.select_input_mode(True)
        with (
            patch.object(window, "confirm", return_value=False) as confirm,
            patch("fairy.worker.execute", new_callable=AsyncMock) as action,
        ):
            self.assertFalse(window.send(quick_prompt="โต๊ะบันเทิง"))
        confirm.assert_called_once()
        action.assert_not_awaited()

    def test_rule_can_route_to_home_and_teaching_never_runs_the_target(self):
        window = self.window()
        self.assertTrue(window.send(quick_prompt="เวลาฉันพูดว่า เช็กห้อง หมายถึง ห้องทำงานกี่องศา"))
        desktop.until(lambda: window.worker is None)
        self.assertEqual(self.store.aliases()[0][1:3], ("เช็กห้อง", "ห้องทำงานกี่องศา"))
        self.assertTrue(window.send(quick_prompt="เช็กห้อง"))
        desktop.until(lambda: window.worker is None)
        self.assertEqual(
            self.store.messages(window.conversation)[-1].content, window.t("home_setup")
        )

    def test_camera_shortcut_uses_fairy_vision_route(self):
        self.store.add_alias("เปิดตา", "เปิดกล้อง")
        window = self.window()
        with patch("fairy.window.vision_router.run", return_value=Answer(text="fixture")) as vision:
            self.assertTrue(window.send(quick_prompt="เปิดตา"))
            desktop.until(lambda: window.worker is None)
        self.assertEqual(vision.call_args.args[0].action, "open")
        self.assertEqual(window.last_route.kind, "camera")

    def test_only_local_model_gets_relevant_glossary_and_raw_question(self):
        self.chat_model()
        self.store.add_alias("แผงลูกแก้ว", "Notepad")
        self.store.add_alias("เครื่องบิน", "Unrelated")
        window = self.window()
        prompt = "แผงลูกแก้วคืออะไร"
        _, provider, messages, _ = window.prepare_chat(prompt, "auto", None)
        self.assertIn("Notepad", provider.memory_context)
        self.assertNotIn("Unrelated", provider.memory_context)
        self.assertEqual(messages[-1].content, prompt)
        window.profile = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "vision")
        with (
            patch.object(window, "confirm", return_value=True),
            patch.object(self.vault, "read", return_value="fixture-token"),
        ):
            _, provider, _, _ = window.prepare_chat(prompt, "auto", None)
        self.assertNotIn("Notepad", provider.memory_context)
