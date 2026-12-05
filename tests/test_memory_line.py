import unittest

from fairy.memory_use import line


class Line(unittest.TestCase):
    def test_nothing_used_gives_no_line(self):
        self.assertEqual(line([]), "")
        self.assertEqual(line([(1, ""), (2, "   ")]), "")

    def test_up_to_three_are_named_and_the_rest_counted(self):
        rows = [(i, f"ชอบกาแฟแบบที่ {i}") for i in range(1, 6)]
        text = line(rows)
        self.assertTrue(text.startswith("ใช้ความจำ:"))
        self.assertEqual(text.count("“"), 3)
        self.assertTrue(text.endswith("(+2)"))

    def test_a_long_memory_is_cut_and_the_language_follows_the_user(self):
        text = line([(1, "x" * 80)], "en")
        self.assertTrue(text.startswith("Used memories:"))
        self.assertIn("x" * 24 + "…", text)
        self.assertNotIn("x" * 25, text)


if __name__ == "__main__":
    unittest.main()
