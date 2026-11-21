import os
import unittest

from fairy.thai_text import ZWSP, plain, word_breaks


@unittest.skipUnless(os.name == "nt", "Uses the ICU library that ships with Windows")
class ThaiTextTests(unittest.TestCase):
    def test_breaks_between_words_and_round_trips(self):
        text = "เป็นการศึกษาเกี่ยวกับพฤติกรรมของสปริงเมื่อได้รับแรง"
        broken = word_breaks(text)
        self.assertEqual(plain(broken), text)
        self.assertIn(f"พฤติกรรม{ZWSP}ของ", broken)
        self.assertIn(f"ได้{ZWSP}รับ{ZWSP}แรง", broken)

    def test_never_splits_a_cluster_and_leaves_other_text(self):
        for text in ("เป็นเพื่อนกันนะ", "น้ำใจ", "Python `print('สวัสดี')` 3.12", ""):
            broken = word_breaks(text)
            self.assertEqual(plain(broken), text)
            for index, char in enumerate(broken):
                if char == ZWSP:
                    self.assertNotIn(broken[index + 1], "ะาำัิีึืุู่้๊๋็์")
                    self.assertNotIn(broken[index - 1], "เแโใไ")
        self.assertEqual(word_breaks("Hello, world"), "Hello, world")
