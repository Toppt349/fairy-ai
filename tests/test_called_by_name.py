"""Called by name, Fairy sends what was said as soon as it ends. The microphone button only types it."""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.core import Profile, Provider
from fairy.providers import ChatProvider
from tests import test_desktop as desktop


class CalledByNameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp

    def window(self, provider=Provider.LM_STUDIO, address="http://127.0.0.1:1234"):
        self.store.save_settings(Profile.checked(provider, address, "test"), "th", "dark")
        window = desktop.DesktopTests.window(self)
        self.asked = []

        async def stream(provider, messages, system=None):
            self.asked.append(messages[-1].content)
            yield "ได้ค่ะ"

        for patched in (patch.object(ChatProvider, "stream", stream), patch.object(window.voice, "write")):
            patched.start()
            self.addCleanup(patched.stop)
        return window

    def say(self, window, words, called=True):
        if called:
            window.voice.handle_event("wake", "")
        window.voice.handle_event("begin", "")
        window.voice.handle_event("partial", words[:4])
        window.voice.handle_event("final", words)
        desktop.until(lambda: window.worker is None)

    def sent(self, window):
        return [m.content for m in self.store.messages(window.conversation) if m.role == "user"]

    def test_what_is_said_after_the_name_is_sent_and_so_is_what_follows_the_answer(self):
        window = self.window()
        self.assertNotEqual(self.store.preference("voice_auto"), "1")
        self.say(window, "ช่วยอธิบายเรื่องฝน")
        self.say(window, "แล้วหิมะล่ะเกิดยังไง", called=False)
        self.assertEqual(self.sent(window), ["ช่วยอธิบายเรื่องฝน", "แล้วหิมะล่ะเกิดยังไง"])
        self.assertEqual(window.input.toPlainText(), "")

    def test_the_same_from_the_island_when_the_chat_is_hidden(self):
        window = self.window()
        window.hide()
        window.island.show()
        self.say(window, "ช่วยอธิบายเรื่องฝน")
        self.assertEqual(self.sent(window), ["ช่วยอธิบายเรื่องฝน"])
        self.assertEqual(window.island.entry.text(), "")

    def test_words_typed_before_stay_in_the_box_and_only_the_spoken_ones_go(self):
        window = self.window()
        window.input.setPlainText("ร่างที่พิมพ์ค้างไว้")
        self.say(window, "ช่วยอธิบายเรื่องฝน")
        self.assertEqual(self.sent(window), ["ช่วยอธิบายเรื่องฝน"])
        self.assertEqual(window.input.toPlainText(), "ร่างที่พิมพ์ค้างไว้")

    def test_words_that_could_not_be_sent_are_not_lost(self):
        window = self.window(Provider.COMPATIBLE, "https://voice.example.test/v1")
        window.input.setPlainText("ร่าง")
        with patch.object(window, "confirm", return_value=False) as confirm:
            self.say(window, "ช่วยอธิบายเรื่องฝน")
        confirm.assert_called_once()  # An online model still asks first
        self.assertEqual(self.asked, [])
        self.assertIn("ช่วยอธิบายเรื่องฝน", window.input.toPlainText())
        self.assertIn("ร่าง", window.input.toPlainText())

    def test_the_microphone_button_still_waits_for_enter(self):
        window = self.window()
        window.voice.handle_event("wake", "")
        with patch.object(window.voice, "start"):
            window.voice.press()
        self.say(window, "ช่วยอธิบายเรื่องฝน", called=False)
        self.assertEqual(self.sent(window), [])
        self.assertEqual(window.input.toPlainText(), "ช่วยอธิบายเรื่องฝน")

    def test_an_order_after_the_name_begins_the_job_in_control_mode(self):
        window = self.window()
        window.select_input_mode(True)
        window.input.setPlainText("ค้างไว้")
        self.store.set_preference("desktop_control", "1")
        with patch.object(window, "start_worker"):  # Nothing touches the screen
            window.voice.handle_event("wake", "")
            window.voice.handle_event("begin", "")
            window.voice.handle_event("final", "เล่น XO ไปเรื่อยๆ")
        worker, window.worker = window.worker, None
        self.assertEqual(worker.desktop[0].target, "เล่น XO ไปเรื่อยๆ")
        worker.operation.close()

if __name__ == "__main__":
    unittest.main()
