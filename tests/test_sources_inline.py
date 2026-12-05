import unittest

from fairy.research import clean_web_answer
from fairy.sources_inline import attach

SOURCES = [("A", "https://a.example/1"), ("B", "https://b.example/2"), ("C", "https://c.example/3")]


class Attach(unittest.TestCase):
    def test_a_valid_marker_becomes_a_link_and_a_marker_beyond_the_sources_is_dropped(self):
        self.assertEqual(
            attach("ราคาขึ้น [1] และลง [7].", SOURCES), "ราคาขึ้น [1](https://a.example/1) และลง."
        )

    def test_lists_and_ranges_expand_to_separate_links(self):
        self.assertEqual(
            attach("ใช่ [1,2]", SOURCES), "ใช่ [1](https://a.example/1) [2](https://b.example/2)"
        )
        self.assertEqual(
            attach("ใช่ [1–3]", SOURCES),
            "ใช่ [1](https://a.example/1) [2](https://b.example/2) [3](https://c.example/3)",
        )
        self.assertEqual(
            attach("ใช่ [1–99]", SOURCES).count("]("), 3
        )  # Only real sources, and never a flood

    def test_code_blocks_and_made_up_links_are_not_touched_or_kept(self):
        text = "ดู [1]\n```python\nx = [10,20]\ny = [1]\n```\nและ https://evil.example/x [text](https://evil.example)"
        out = attach(text, SOURCES)
        self.assertIn("x = [10,20]\ny = [1]", out)
        self.assertNotIn("evil.example", out)
        self.assertIn("[1](https://a.example/1)", out)

    def test_nothing_changes_when_it_is_not_asked_for(self):
        # The default path is the old one: marks are removed, not linked
        self.assertEqual(clean_web_answer("ราคาขึ้น [1]."), "ราคาขึ้น.")


if __name__ == "__main__":
    unittest.main()
