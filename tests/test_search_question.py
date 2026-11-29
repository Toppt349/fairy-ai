"""Notes added beside a question for the model must never become part of a web search."""

import asyncio
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.core import Message, Profile, Provider
from fairy.providers import ChatProvider
from fairy.research import Research, Source
from fairy.worker import ChatWorker
from tests import test_desktop as desktop

QUESTION = "ข่าวเทคโนโลยีล่าสุดวันนี้มีอะไรบ้าง"
SOURCE = Source("ข่าว", "https://example.com/a", "ข่าวเทคโนโลยีล่าสุด", "", "")


class Recorder:
    def __init__(self):
        self.asked = []

    async def run(self, prompt, mode, notify, budget=16, detail=None):
        self.asked.append(prompt)
        return (SOURCE,)


class WorkerTests(unittest.TestCase):
    def test_the_search_and_the_evidence_use_the_users_own_words(self):
        engine, sent = Recorder(), []

        class Model:
            calls = []

            async def stream(self, messages, system=None):
                sent.append(messages[-1].content)
                yield "ตอบ"

        noted = QUESTION + "\n\n[ข้อมูลของผู้ใช้ที่จำไว้: ชอบกาแฟ]"
        worker = ChatWorker(
            Model(), [Message("user", noted)], research=(engine, "auto", "search", 30, "ไม่พบ")
        )
        worker.question = QUESTION
        asyncio.run(worker.operation)
        self.assertEqual(engine.asked, [QUESTION])
        self.assertIn(QUESTION, sent[-1])
        self.assertNotIn("ชอบกาแฟ", sent[-1])


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_a_remembered_note_does_not_reach_the_search(self):
        asked = []

        async def run(research, prompt, *args, **kwargs):
            asked.append(prompt)
            return (SOURCE,)

        async def reply(provider, messages, **options):
            yield "ตอบ"

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "m"), "th", "dark"
        )
        self.store.set_preference("web_consent", "1")
        self.store.set_preference("web_mode", "auto")
        self.store.set_preference("memory_auto", "0")
        self.store.set_preference("desktop_control", "0")
        self.store.add_memory("ชอบข่าวเทคโนโลยีเรื่องการ์ดจอ", "user")
        window = self.window()
        with (
            patch.object(Research, "run", new=run),
            patch.object(ChatProvider, "stream", new=reply),
        ):
            window.input.setPlainText(QUESTION)
            window.send()
            desktop.until(lambda: window.worker is None)
        self.assertEqual(asked, [QUESTION])


if __name__ == "__main__":
    unittest.main()
