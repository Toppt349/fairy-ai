import unittest

from fairy.research import Source, decide, evidence_prompt, excerpt


class SearchDepthTests(unittest.TestCase):
    def test_questions_whose_answer_moves_with_time_are_searched(self):
        for text in (
            "นายกรัฐมนตรีไทยคนปัจจุบันคือใคร",
            "iPhone รุ่นใหม่ออกหรือยัง",
            "วันนี้อากาศกรุงเทพเป็นยังไง",
            "ดอลลาร์ตอนนี้กี่บาท",
            "GTA 6 วางจำหน่ายวันไหน",
            "หวยงวดนี้ออกอะไร",
            "is Windows 12 out yet",
            "who won the 2026 world cup",
        ):
            self.assertEqual(decide(text, "auto"), "search", text)

    def test_talk_is_still_not_searched(self):
        for text in (
            "วันนี้เหนื่อยจังเลย",
            "วันนี้อากาศดีจัง",
            "ตอนนี้คุณทำอะไรอยู่",
            "ออกกำลังกายหรือยัง",
            "ช่วยคิดชื่อแมวให้หน่อย",
        ):
            self.assertEqual(decide(text, "auto"), "skip", text)

    def test_the_part_of_a_long_page_that_answers_is_kept(self):
        page = "เมนู หน้าแรก " * 400 + "ราคาทองคำแท่งขายออก 58,750 บาท " + "โฆษณา " * 400
        kept = excerpt(page, "ราคาทองคำแท่ง", 2100)
        self.assertLessEqual(len(kept), 2100)
        self.assertTrue(kept.startswith("เมนู"))
        self.assertIn("58,750", kept)
        self.assertEqual(excerpt("สั้น", "อะไร", 2100), "สั้น")

    def test_deep_search_asks_for_a_fuller_answer(self):
        few = [Source("t", f"https://a{n}.example/x", "x") for n in range(3)]
        many = [*few, *(Source("t", f"https://b{n}.example/x", "x") for n in range(2))]
        self.assertIn("about 80 words", evidence_prompt("q", few))
        self.assertIn("about 250 words", evidence_prompt("q", many))


if __name__ == "__main__":
    unittest.main()
