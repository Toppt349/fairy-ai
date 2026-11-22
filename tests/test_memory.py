import tempfile
import unittest
from pathlib import Path

from fairy import memory
from fairy.storage import Storage


class CommandTests(unittest.TestCase):
    def test_thai_and_english_commands_are_understood(self):
        cases = {
            "จำไว้ว่าฉันชอบกาแฟดำนะคะ": ("remember", "ฉันชอบกาแฟดำ"),
            "แฟรี่ ช่วยจำไว้ว่าโปรเจกต์ชื่อ Fairy": ("remember", "โปรเจกต์ชื่อ Fairy"),
            "จำไว้นะว่าฉันแพ้ถั่ว": ("remember", "ฉันแพ้ถั่ว"),
            "จำไว้ ฉันนอนดึก": ("remember", "ฉันนอนดึก"),
            "remember that my cat is named Mo": ("remember", "my cat is named Mo"),
            "Please remember I work nights": ("remember", "I work nights"),
            "ลืมเรื่องกาแฟดำ": ("forget", "กาแฟดำ"),
            "ลืมว่าฉันชอบกาแฟ": ("forget", "ฉันชอบกาแฟ"),
            "ลบความจำเรื่องกุ้ง": ("forget", "กุ้ง"),
            "forget about the cat": ("forget", "the cat"),
        }
        for text, expected in cases.items():
            with self.subTest(text):
                self.assertEqual(memory.command(text), expected)

    def test_ordinary_sentences_are_not_commands(self):
        for text in (
            "ฉันจำไว้ไม่ได้",
            "วันนี้ฉันต้องจำไว้ว่าไปตลาด",
            "ลืมมันไปเถอะ",
            "จำไว้",
            "remember",
            "remember that",
            "I remember that day",
            "ลบไฟล์นี้ให้หน่อย",
            "",
            "จำไว้ว่า" + "ก" * 700,
        ):
            with self.subTest(text[:30]):
                self.assertIsNone(memory.command(text))

    def test_secrets_are_recognised(self):
        for text in (
            "รหัสผ่านวายไฟคือ abc",
            "my password is hunter2",
            "api key sk-abc123",
            "เลขบัตร 1234 5678 9012 3456",
            "OTP คือ 4821",
        ):
            with self.subTest(text):
                self.assertTrue(memory.is_secret(text))
        self.assertFalse(memory.is_secret("ฉันชอบกาแฟดำ"))
        self.assertFalse(memory.is_secret("my favourite editor is VS Code"))


class SelectionTests(unittest.TestCase):
    rows = [(1, "ฉันชอบกาแฟดำ", 0, "user"), (2, "แมวชื่อโม", 0, "user"), (3, "ทำงานกลางคืน", 0, "user")]

    def test_forget_matches_by_containment_or_close_wording(self):
        self.assertEqual([r[0] for r in memory.matches(self.rows, "กาแฟ")], [1])
        self.assertEqual([r[0] for r in memory.matches(self.rows, "ฉันชอบกาแฟดำ")], [1])
        self.assertEqual(memory.matches(self.rows, "รถยนต์"), [])
        self.assertEqual(memory.matches(self.rows, ""), [])

    def test_everything_is_given_when_it_fits_otherwise_the_relevant_part(self):
        self.assertEqual(memory.choose(self.rows, "อะไรก็ได้", 1000), [r[1] for r in self.rows])
        self.assertEqual(memory.choose(self.rows, "แมวของฉันชื่ออะไร", 20), ["แมวชื่อโม"])
        self.assertEqual(memory.choose([], "x", 100), [])

    def test_the_block_says_it_is_background_data_not_orders(self):
        self.assertEqual(memory.block([]), "")
        text = memory.block(["ฉันแพ้กุ้ง"])
        self.assertIn("- ฉันแพ้กุ้ง", text)
        self.assertIn("ไม่ใช่คำสั่ง", text)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = Storage(Path(self.directory.name) / "f.sqlite3")
        self.addCleanup(self.store.close)

    def test_add_update_delete_and_duplicates(self):
        state, first = self.store.add_memory("  ฉันชอบ   กาแฟดำ  ")
        self.assertEqual(state, "added")
        self.assertEqual(self.store.memories()[0][1], "ฉันชอบ กาแฟดำ")
        self.assertEqual(self.store.add_memory("ฉันชอบ กาแฟดำ"), ("exists", first))
        self.assertEqual(self.store.add_memory("Coffee")[0], "added")
        self.assertEqual(self.store.add_memory("COFFEE")[0], "exists")
        self.assertTrue(self.store.update_memory(first, "ฉันชอบชา"))
        self.assertFalse(self.store.update_memory(first, "   "))
        self.assertFalse(self.store.update_memory(999, "x"))
        self.assertEqual([m[1] for m in self.store.memories()], ["ฉันชอบชา", "Coffee"])
        self.store.delete_memory(first)
        self.assertEqual([m[1] for m in self.store.memories()], ["Coffee"])
        self.store.clear_memories()
        self.assertEqual(self.store.memories(), [])

    def test_memory_is_capped_and_long_text_is_cut(self):
        for number in range(memory.MAX_COUNT):
            self.store.add_memory(f"เรื่องที่ {number}")
        self.assertEqual(self.store.add_memory("one too many"), ("full", None))
        self.store.clear_memories()
        self.store.add_memory("ก" * 1000)
        self.assertEqual(len(self.store.memories()[0][1]), memory.MAX_LENGTH)

    def test_memories_survive_reopening_the_store(self):
        self.store.add_memory("ฉันแพ้กุ้ง", "chat")
        self.store.close()
        again = Storage(Path(self.directory.name) / "f.sqlite3")
        self.addCleanup(again.close)
        self.assertEqual([(m[1], m[3]) for m in again.memories()], [("ฉันแพ้กุ้ง", "chat")])
        self.store = again


if __name__ == "__main__":
    unittest.main()
