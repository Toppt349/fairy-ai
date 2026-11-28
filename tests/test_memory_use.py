import unittest

from PySide6.QtWidgets import QApplication

from fairy import memory
from tests import test_desktop as desktop

until = desktop.until


class MemoryPhraseTests(unittest.TestCase):
    def test_the_ways_people_say_remember_are_all_kept_whole(self):
        for said, kept in (
            ("จำว่าฉันชอบกาแฟดำ", "ฉันชอบกาแฟดำ"),
            ("จำหน่อยนะว่าผมแพ้กุ้ง", "ผมแพ้กุ้ง"),
            ("ช่วยจำด้วยว่าผมใช้การ์ดจอ RTX 3050", "ผมใช้การ์ดจอ RTX 3050"),
            ("ฝากจำว่าประชุมวันศุกร์", "ประชุมวันศุกร์"),
            ("อย่าลืมว่าฉันเรียนคอม", "ฉันเรียนคอม"),
            ("จดไว้หน่อยว่าผมนอนดึก", "ผมนอนดึก"),
            ("จำไว้นะ ฉันชื่อต้น", "ฉันชื่อต้น"),
            ("ช่วยจำชื่อฉันด้วย ฉันชื่อต้น", "ฉันชื่อต้น"),
            ("จำชื่อผมหน่อยนะ ผมชื่อบอย", "ผมชื่อบอย"),
            ("แฟรี่ จดชื่อของหนูไว้ ชื่อมะลิ", "ชื่อมะลิ"),
        ):
            self.assertEqual(memory.command(said), ("remember", kept), said)

    def test_talk_about_remembering_is_not_saved(self):
        for said in (
            "จำได้ไหมว่าเราคุยอะไร",
            "จำไม่ได้แล้ว",
            "จำว่าไว้ยังไง",
            "ฉันจำรหัสไม่ได้",
            "ช่วยจำแนกไฟล์ให้หน่อย",
            "จำชื่อฉันได้ไหม",
            "ช่วยจำชื่อฉันด้วย ฉันชื่ออะไร",
            "จำชื่อผมไม่ได้เหรอ ชื่อบอยไง",
        ):
            self.assertIsNone(memory.command(said), said)

    def test_a_short_thai_sentence_about_oneself_is_worth_learning(self):
        self.assertTrue(memory.worth_learning("ฉันชื่อต้น"))

    def test_only_the_matching_memories_go_beside_the_question(self):
        known = ["ชอบกาแฟดำ", "ประชุมทีมทุกวันศุกร์", "เลี้ยงแมวชื่อโมจิ"]
        note = memory.near_question(known, "ฉันมีประชุมวันไหน")
        self.assertIn("ประชุมทีมทุกวันศุกร์", note)
        self.assertNotIn("กาแฟ", note)
        self.assertEqual(memory.near_question(known, "2+2"), "")


class MemoryInChatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_what_is_saved_in_chat_reaches_the_local_model(self):
        window = self.window()
        window.input.setPlainText("ฝากจำว่าประชุมทีมทุกวันศุกร์")
        window.send()
        until(lambda: window.worker is None)
        self.assertEqual([m.text for m in self.store.memory_items()], ["ประชุมทีมทุกวันศุกร์"])
        _, api, context, _ = window.prepare_chat("ฉันมีประชุมวันไหน", "offline", None)
        self.assertIn("ประชุมทีมทุกวันศุกร์", api.memory_context)  # In the instructions
        self.assertIn("ประชุมทีมทุกวันศุกร์", context[-1].content)  # And beside the question
        # The name question is answered straight from memory, with no model (a small one often misses it).
        self.store.add_memory("ชื่อต้น", "auto")
        window.input.setPlainText("ฉันชื่ออะไร")
        window.send()
        until(lambda: window.worker is None)
        self.assertIn("ชื่อต้น", self.store.messages(window.conversation)[-1].content)
        self.store.set_preference("memory_on", "0")
        _, api, context, _ = window.prepare_chat("ฉันมีประชุมวันไหน", "offline", None)
        self.assertNotIn("ประชุมทีม", api.memory_context + context[-1].content)


if __name__ == "__main__":
    unittest.main()
