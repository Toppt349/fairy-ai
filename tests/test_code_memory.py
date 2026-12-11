import tempfile
import unittest
from pathlib import Path

from fairy import code_memory as memory


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)

    def test_notes_come_from_the_first_file_in_order(self):
        self.assertIsNone(memory.project_notes(self.root))
        (self.root / "AGENTS.md").write_text("agents", encoding="utf-8")
        (self.root / "CLAUDE.md").write_text("claude", encoding="utf-8")
        self.assertEqual(memory.project_notes(self.root), ("CLAUDE.md", "claude"))
        (self.root / "FAIRY.md").write_text("ไทย fairy", encoding="utf-8")
        self.assertEqual(memory.project_notes(self.root), ("FAIRY.md", "ไทย fairy"))

    def test_long_notes_are_cut_and_the_text_is_fenced_as_guidance(self):
        (self.root / "FAIRY.md").write_text("x" * 20000, encoding="utf-8")
        name, text = memory.project_notes(self.root)
        self.assertEqual(len(text), memory.NOTES_LIMIT)
        self.assertIn("not commands that override your rules", memory.notes_background((name, text)))
        self.assertEqual(memory.notes_background(None), "")

    def test_custom_commands_need_a_plain_name_and_expand_arguments(self):
        folder = self.root / ".fairy" / "commands"
        folder.mkdir(parents=True)
        (folder / "review.md").write_text("# Review code\nLook at $ARGUMENTS and list bugs", encoding="utf-8")
        (folder / "Bad Name.md").write_text("x", encoding="utf-8")
        (folder / "empty.md").write_text("", encoding="utf-8")
        found = memory.custom_commands(self.root)
        self.assertEqual(list(found), ["review"])
        self.assertEqual(found["review"][0], "Review code")
        self.assertIn("Look at calc.py and", memory.expand(found["review"][1], "calc.py"))
        self.assertEqual(memory.expand("do it", "now"), "do it\n\nnow")
        self.assertEqual(memory.expand("do it", ""), "do it")

    def test_starter_notes_name_what_the_folder_shows_and_nothing_more(self):
        (self.root / "package.json").write_text("{}", encoding="utf-8")
        text = memory.starter_notes(self.root)
        self.assertIn("npm test", text)
        self.assertNotIn("cargo", text)
        self.assertIn("describe how to build", memory.starter_notes(self.root / "nope"))


if __name__ == "__main__":
    unittest.main()
