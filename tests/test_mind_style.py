"""How the simulated mind shows in the words: tone notes, pace, her own short messages, memory care."""

import unittest
from types import SimpleNamespace

from fairy import memory_care, mind_style
from fairy.mind import Feeling


def feeling(**values):
    base = dict(energy=0.8, cheer=0.6, closeness=0.0, focus=0.0)
    return Feeling(**{**base, **values})


def memory(id, text, *, at=0, importance=3, uses=0, last_used=0):
    return SimpleNamespace(
        id=id, text=text, at=at, importance=importance, uses=uses, last_used=last_used
    )


class Style(unittest.TestCase):
    def test_learned_traits_and_context_do_not_compete_with_repairs(self):
        traits = dict(warmth=0.7, curiosity=0.7, playfulness=0.7)
        note = mind_style.style_note(feeling(), traits)
        for word in ("กำลังใจ", "น่าสงสัย", "หน้าตาย"):
            self.assertIn(word, note)
        self.assertNotIn("หน้าตาย", mind_style.style_note(feeling(), traits, humor="off"))
        repair = mind_style.style_note(feeling(cheer=0.9), traits, cue="repair")
        self.assertIn("หลักฐาน", repair)
        self.assertNotIn("หน้าตาย", repair)
        self.assertNotIn("สดใส", repair)

    def test_a_stranger_in_a_calm_mood_gets_no_extra_note(self):
        self.assertEqual(mind_style.style_note(feeling()), "")

    def test_closeness_relaxes_the_tone_in_steps(self):
        near = mind_style.style_note(feeling(closeness=0.3))
        close = mind_style.style_note(feeling(closeness=0.8))
        self.assertIn("คุ้นเคย", near)
        self.assertIn("สนิท", close)
        self.assertNotEqual(near, close)

    def test_a_sleepy_mood_shortens_but_keeps_the_facts_complete(self):
        note = mind_style.style_note(feeling(energy=0.2))
        self.assertIn("สั้น", note)
        self.assertIn("ครบและถูกต้อง", note)

    def test_a_direct_nature_asks_for_the_answer_first(self):
        self.assertIn("ตรงประเด็น", mind_style.style_note(feeling(), {"directness": 0.7}))
        self.assertEqual(mind_style.style_note(feeling(), {"directness": 0.5}), "")

    def test_the_pace_is_a_little_slower_when_sleepy_and_stays_in_range(self):
        self.assertLess(mind_style.pace(feeling(energy=0.2), 1.0), 1.0)
        self.assertGreater(mind_style.pace(feeling(cheer=0.9), 1.0), 1.0)
        self.assertEqual(mind_style.pace(feeling(), 1.2), 1.2)
        self.assertEqual(mind_style.pace(feeling(energy=0.2), 0.5), 0.5)

    def test_every_wish_has_a_short_line_in_both_languages(self):
        for kind in ("social", "curious", "helpful"):
            for language in ("th", "en"):
                text = mind_style.nudge(kind, language)
                self.assertTrue(0 < len(text) <= 60, text)


class MemoryCare(unittest.TestCase):
    NOW = 100 * 86400

    def test_an_old_unused_minor_memory_is_weaker_than_a_fresh_important_one(self):
        old = memory(1, "a", at=0, importance=1)
        fresh = memory(2, "b", at=self.NOW, importance=5)
        self.assertLess(memory_care.strength(old, self.NOW), memory_care.strength(fresh, self.NOW))
        self.assertTrue(0 <= memory_care.strength(old, self.NOW) <= 1)

    def test_use_keeps_a_memory_stronger(self):
        unused = memory(1, "a", at=0)
        used = memory(2, "a", at=0, uses=5, last_used=self.NOW)
        self.assertGreater(
            memory_care.strength(used, self.NOW), memory_care.strength(unused, self.NOW)
        )

    def test_the_weaker_of_two_repeated_memories_is_the_one_to_drop(self):
        a = memory(1, "ชอบกาแฟดำไม่ใส่น้ำตาล", importance=2)
        b = memory(2, "ชอบกาแฟดำไม่ใส่น้ำตาลเลย", importance=4)
        c = memory(3, "แมวชื่อมะลิ")
        pairs = memory_care.duplicates([a, b, c])
        self.assertEqual([(k.id, d.id) for k, d in pairs], [(2, 1)])

    def test_nothing_is_a_duplicate_when_all_differ(self):
        self.assertEqual(memory_care.duplicates([memory(1, "ชอบกาแฟ"), memory(2, "แมวชื่อมะลิ")]), [])

    def test_a_chain_of_copies_keeps_one(self):
        rows = [memory(i, "ฉันชอบเดินเล่นริมแม่น้ำตอนเย็น", importance=i) for i in (1, 2, 3)]
        pairs = memory_care.duplicates(rows)
        self.assertEqual({d.id for _, d in pairs}, {1, 2})

    def test_the_tidy_command_is_recognised_and_ordinary_talk_is_not(self):
        for yes in ("จัดระเบียบความจำ", "ช่วยจัดระเบียบความจำหน่อย", "tidy my memories"):
            self.assertTrue(memory_care.command(yes), yes)
        for no in ("ความจำของฉันดีไหม", "จำไว้ว่าจัดระเบียบโต๊ะ", "จัดระเบียบห้อง"):
            self.assertFalse(memory_care.command(no), no)


if __name__ == "__main__":
    unittest.main()
