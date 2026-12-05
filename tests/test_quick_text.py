import unittest

from fairy import quick_text as q


class Command(unittest.TestCase):
    def test_short_commands_about_this_text_are_recognised(self):
        for text in (
            "แปลอันนี้",
            "สรุปอันนี้หน่อย",
            "แปลข้อความนี้ค่ะ",
            "อธิบายที่คัดลอกไว้",
            "translate this",
            "Summarize this.",
        ):
            self.assertIsNotNone(q.command(text), text)
        self.assertEqual(q.command("แปลอันนี้"), "แปล")

    def test_ordinary_sentences_are_not_taken(self):
        for text in (
            "อันนี้ราคาเท่าไร",
            "ช่วยสรุปบทความเรื่องเศรษฐกิจไทยปี 2569 ให้หน่อยว่าอันนี้ดีไหม",
            "แปลประโยคนี้เป็นอังกฤษ: สวัสดี",
            "",
        ):
            self.assertIsNone(q.command(text), text)


class Text(unittest.TestCase):
    def test_a_private_copy_is_never_read(self):
        self.assertEqual(q.readable(["text/plain"], "  hello  "), "hello")
        self.assertEqual(
            q.readable(["text/plain", "ExcludeClipboardContentFromMonitorProcessing"], "secret"), ""
        )
        self.assertEqual(q.readable([], None), "")

    def test_a_long_text_is_cut_and_the_model_is_told(self):
        long = "ก" * (q.LIMIT + 5)
        self.assertEqual(len(q.cut(long)[0]), q.LIMIT)
        self.assertIn("ตัดมา", q.as_prompt_line(long))
        self.assertNotIn("ตัดมา", q.as_prompt_line("สั้น"))
        self.assertIn("only the first part", q.as_prompt_line(long, "en"))


if __name__ == "__main__":
    unittest.main()
