import asyncio
import tempfile
import unittest
from pathlib import Path

from fairy import titles
from fairy.storage import Storage


class Clean(unittest.TestCase):
    def test_a_title_is_taken_from_the_models_words(self):
        for said, want in (
            ("สูตรทำต้มยำกุ้ง", "สูตรทำต้มยำกุ้ง"),
            ('"Python list sorting."', "Python list sorting"),
            ("Title: วางแผนเที่ยวเชียงใหม่", "วางแผนเที่ยวเชียงใหม่"),
            ("**ชื่อแชท: ราคาทอง**\nเพราะว่า…", "ราคาทอง"),
            ("x" * 90, "x" * titles.MAX_CHARS),
        ):
            self.assertEqual(titles.clean(said), want)

    def test_nothing_usable_gives_none(self):
        for said in ("", "   ", "\n\n", '""', "a"):
            self.assertIsNone(titles.clean(said))


class Provider:
    def __init__(self, parts, slow=False):
        self.parts, self.slow, self.seen = parts, slow, None

    async def stream(self, messages, system=""):
        self.seen = (messages[0].content, system)
        if self.slow:
            await asyncio.sleep(5)
        for part in self.parts:
            yield part


class Make(unittest.TestCase):
    def test_the_question_and_start_of_the_answer_are_sent_and_the_title_comes_back(self):
        provider = Provider(["ต้มยำ", "กุ้ง\n"])
        self.assertEqual(
            asyncio.run(titles.make(provider, "ทำต้มยำกุ้งยังไง", "ใส่ข่า " * 500)), "ต้มยำกุ้ง"
        )
        shown, system = provider.seen
        self.assertIn("ทำต้มยำกุ้งยังไง", shown)
        self.assertLess(len(shown), 1000)  # A long answer is cut
        self.assertIn("ONLY", system)

    def test_a_slow_model_means_no_title(self):
        old = titles.ASK_SECONDS
        titles.ASK_SECONDS = 0.05
        try:
            self.assertIsNone(asyncio.run(titles.make(Provider(["x"], slow=True), "a", "b")))
        finally:
            titles.ASK_SECONDS = old


class Naming(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = Storage(Path(self.folder.name) / "f.sqlite3")
        self.addCleanup(self.store.close)

    def turn(self, prompt, answer, conversation=None, status="complete"):
        conversation, response = self.store.begin_turn(conversation, prompt)
        self.store.finish_turn(response, answer, status)
        return conversation

    def test_only_a_first_turn_still_named_after_its_question_is_named(self):
        chat = self.turn("ทำต้มยำกุ้งยังไง", "ใส่ข่า")
        self.assertEqual(self.store.untitled(chat), ("ทำต้มยำกุ้งยังไง", "ใส่ข่า"))
        self.assertTrue(self.store.retitle(chat, "ทำต้มยำกุ้งยังไง", "สูตรต้มยำกุ้ง"))
        self.assertEqual([c.title for c in self.store.conversations()], ["สูตรต้มยำกุ้ง"])
        self.assertIsNone(self.store.untitled(chat))  # Named already

    def test_a_second_turn_a_failed_reply_or_a_changed_name_is_left_alone(self):
        chat = self.turn("a", "b")
        self.turn("c", "d", chat)
        self.assertIsNone(self.store.untitled(chat))
        self.assertIsNone(self.store.untitled(self.turn("q", "", status="error")))
        self.assertIsNone(self.store.untitled(None))
        chat = self.turn("first", "reply")
        self.assertFalse(
            self.store.retitle(chat, "something else", "new")
        )  # The name changed meanwhile
        self.assertEqual(self.store.conversations()[0].title, "first")


if __name__ == "__main__":
    unittest.main()
