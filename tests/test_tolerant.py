import unittest

from fairy import memory, tolerant
from fairy.apps import App
from fairy.desktop_control import command
from tests.noisy_corpus import (
    APPS,
    CASES,
    HELD_OUT,
    HELD_OUT_CHAT,
    HELD_OUT_MEMORY,
    LAYOUT_CASES,
    MEMORY_CASES,
    MUST_STAY_CHAT,
)

APP_LIST = [App(*item) for item in APPS]


def understood(plan, action, target):
    return (
        plan is not None
        and plan.action == action
        and (target is None or plan.target.casefold() == target.casefold())
    )


class HelperTests(unittest.TestCase):
    def test_clean_joins_sara_am_drops_invisible_marks_and_shortens_stretches(self):
        self.assertEqual(tolerant.clean("จําไว้"), "จำไว้")
        self.assertEqual(tolerant.clean("เปิ​ด"), "เปิด")
        self.assertEqual(tolerant.clean("หน่อยยยยย"), "หน่อย")
        self.assertEqual(tolerant.clean("coooool  stuff"), "cool stuff")
        self.assertEqual(tolerant.clean("book"), "book")
        self.assertEqual(tolerant.clean("สรรพ"), "สรรพ")

    def test_skeleton_ignores_tone_marks_and_vowel_signs(self):
        self.assertEqual(tolerant.skeleton("โน้ต"), tolerant.skeleton("โน๊ต"))
        self.assertEqual(tolerant.skeleton("เปิด"), tolerant.skeleton("เปด"))
        self.assertEqual(tolerant.skeleton("เรื่อง"), tolerant.skeleton("เรือ่ง"))
        self.assertNotEqual(tolerant.skeleton("เปิด"), tolerant.skeleton("เปล"))

    def test_one_slip_and_close_words(self):
        for a, b in (("opne", "open"), ("openn", "open"), ("lauch", "launch"), ("oen", "open")):
            self.assertTrue(tolerant.within_one(a, b), (a, b))
        self.assertFalse(tolerant.within_one("opan1x", "open"))
        self.assertTrue(tolerant.close("rember", "remember"))
        self.assertFalse(tolerant.close("forgetting", "forget"))

    def test_the_keyboard_layout_round_trips(self):
        for text in ("เปิดโน้ตแพด", "จำไว้ว่าฉันชอบกาแฟ", "ปิดหน้าต่างนี้"):
            self.assertEqual(tolerant.to_thai(tolerant.to_latin(text)), text)
        self.assertEqual(
            tolerant.to_thai("l;ylfu"), "สวัสดี"
        )  # The well-known "hello" typed on the wrong layout
        self.assertTrue(tolerant.looks_like_layout_slip(tolerant.to_latin("เปิดโครม")))
        self.assertFalse(tolerant.looks_like_layout_slip("เปิดโครม"))
        self.assertFalse(tolerant.looks_like_layout_slip("ok"))

    def test_variants_never_repeat_the_text_and_fix_only_the_first_word(self):
        self.assertEqual(tolerant.variants("เปิดโครม", ("เปิด",)), [])
        self.assertIn("เปิดโครม", tolerant.variants("เปดโครม", ("เปิด",)))
        self.assertIn("open spotify", tolerant.variants("opne spotify", ("open",)))
        self.assertEqual(tolerant.variants("ฉันเปดโครม", ("เปิด",)), [])

    def test_taught_words_replace_in_commands_longest_first_and_ignore_case(self):
        pairs = [("ไลน์", "LINE"), ("เปิดไลน์", "open LINE now")]
        self.assertEqual(tolerant.apply_aliases("เปิดไลน์", pairs), "open LINE now")
        self.assertEqual(tolerant.apply_aliases("เปิด ไลน์", pairs), "เปิด LINE")
        self.assertEqual(
            tolerant.apply_aliases("CHROME please", [("chrome", "Google Chrome")]),
            "Google Chrome please",
        )
        self.assertEqual(tolerant.apply_aliases("hello", []), "hello")

    def test_teaching_phrases(self):
        cases = {
            "เวลาฉันพูดว่า โครม หมายถึง Google Chrome": ("โครม", "Google Chrome"),
            "เวลาผมพิมพ์ว่า “ยูทูป” คือ เปิดยูทูป ครับ": ("ยูทูป", "เปิดยูทูป"),
            "ถ้าฉันบอกว่า เพลง แปลว่า เปิด Spotify": ("เพลง", "เปิด Spotify"),
            "when I say chrome I mean Google Chrome": ("chrome", "Google Chrome"),
            "When I type yt, I mean YouTube.": ("yt", "YouTube"),
        }
        for text, expected in cases.items():
            with self.subTest(text):
                self.assertEqual(tolerant.teach_command(text), expected)
        for text in (
            "เวลาฉันพูดว่า ก หมายถึง ข",
            "when I say a I mean a",
            "วันนี้อากาศดี",
            "เวลาฉันนอนฉันฝัน",
        ):
            with self.subTest(text):
                self.assertIsNone(tolerant.teach_command(text))

    def test_recap_keeps_the_last_turns_short(self):
        self.assertEqual(tolerant.recap([]), "")
        text = tolerant.recap([("user", "ก" * 400), ("assistant", "ตอบ")], limit=2, width=10)
        self.assertIn("User: " + "ก" * 10 + "…", text)
        self.assertIn("Fairy: ตอบ", text)
        self.assertEqual(
            len(tolerant.recap([("user", "x")] * 9).splitlines()), 5
        )  # Title + 4 turns


class CorpusTests(unittest.TestCase):
    """Real-looking slips. The numbers matter: these must not slip back."""

    def check(self, cases):
        return [
            (text, command(text, APP_LIST))
            for text, action, target in cases
            if not understood(command(text, APP_LIST), action, target)
        ]

    def test_slips_in_open_requests_are_understood(self):
        self.assertEqual(self.check(CASES), [])

    def test_a_second_set_of_slips_written_after_the_fixes(self):
        self.assertEqual(self.check(HELD_OUT), [])

    def test_wrong_keyboard_layout_is_understood(self):
        cases = [(tolerant.to_latin(text), action, target) for text, action, target in LAYOUT_CASES]
        self.assertEqual(self.check(cases), [])

    def test_ordinary_sentences_never_become_commands_or_memory_commands(self):
        for text in (*MUST_STAY_CHAT, *HELD_OUT_CHAT):
            with self.subTest(text):
                plan = command(text, APP_LIST)
                self.assertTrue(plan is None or plan.action == "maybe", plan)
                self.assertIsNone(memory.command(text))
                self.assertIsNone(tolerant.teach_command(text))

    def test_memory_commands_with_slips(self):
        for text, kind, body in (*MEMORY_CASES, *HELD_OUT_MEMORY):
            with self.subTest(text):
                self.assertEqual(memory.command(text), (kind, body))


if __name__ == "__main__":
    unittest.main()
