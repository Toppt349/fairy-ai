import os
import tempfile
import unittest
from pathlib import Path

from fairy.folder_index import FolderIndex


class Index(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name) / "notes"
        self.root.mkdir()
        self.index = FolderIndex(Path(self.folder.name) / "index" / "i.sqlite3")
        self.addCleanup(self.index.close)

    def write(self, name, text, root=None):
        path = (root or self.root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_thai_and_english_words_are_found_by_any_part(self):
        self.write("a.txt", "สูตรต้มยำกุ้งน้ำใส ใส่ข่าและตะไคร้")
        self.write("b.md", "Meeting notes about the budget review")
        self.write("c.py", "def total_price(): return 1")
        report = self.index.build(self.root)
        self.assertEqual((report.indexed, report.reason), (3, ""))
        self.assertEqual([Path(h.path).name for h in self.index.search("ต้มยำ")], ["a.txt"])
        self.assertEqual([Path(h.path).name for h in self.index.search("budget")], ["b.md"])
        self.assertEqual([Path(h.path).name for h in self.index.search("total_price")], ["c.py"])
        self.assertIn(
            "[", self.index.search("budget")[0].snippet
        )  # The match is marked in the snippet

    def test_every_word_must_match_and_short_or_odd_queries_are_safe(self):
        self.write("a.txt", "red apple pie")
        self.write("b.txt", "red car")
        self.index.build(self.root)
        self.assertEqual(len(self.index.search("red")), 2)
        self.assertEqual(len(self.index.search("red apple")), 1)
        self.assertEqual(self.index.search("ab"), [])  # Under three characters
        self.assertEqual(self.index.search(""), [])
        for odd in ('red"', "NEAR(red car)", "red OR car", "*", "red* AND", '"unbalanced'):
            self.assertIsInstance(self.index.search(odd), list)  # Never a syntax error

    def test_hidden_folders_big_files_and_other_kinds_are_skipped(self):
        self.write(".git/config.txt", "secret needle")
        self.write("node_modules/x.txt", "secret needle")
        self.write("pic.png", "secret needle")
        big = self.write("big.txt", "secret needle " * 100)
        self.write("ok.txt", "visible needle")
        report = self.index.build(self.root, max_bytes=500)
        self.assertEqual([Path(h.path).name for h in self.index.search("needle")], ["ok.txt"])
        self.assertEqual(report.skipped, 1)
        self.assertTrue(big.exists())

    def test_changed_files_are_read_again_and_deleted_ones_are_forgotten(self):
        path = self.write("a.txt", "first version")
        self.index.build(self.root)
        self.assertEqual(self.index.build(self.root).indexed, 0)  # Nothing changed
        path.write_text("second edition", encoding="utf-8")
        os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
        self.assertEqual(self.index.build(self.root).indexed, 1)
        self.assertEqual(self.index.search("first"), [])
        self.assertEqual(len(self.index.search("second")), 1)
        path.unlink()
        self.index.build(self.root)
        self.assertEqual(self.index.search("second"), [])

    def test_a_file_limit_a_time_limit_and_stop_end_the_pass_early(self):
        for n in range(10):
            self.write(f"f{n}.txt", f"word{n} common")
        self.assertEqual(self.index.build(self.root, limit_files=4).reason, "limit")
        self.assertEqual(self.index.build(self.root, stop=lambda: True).reason, "stopped")
        self.assertEqual(self.index.build(self.root, seconds=-1).reason, "time")

    def test_a_link_back_to_the_folder_does_not_loop(self):
        self.write("a.txt", "hello loop")
        try:
            os.symlink(self.root, self.root / "again", target_is_directory=True)
        except OSError:
            self.skipTest("this account may not create links")
        self.assertEqual(self.index.build(self.root).indexed, 1)

    def test_an_unreadable_root_or_forgetting(self):
        self.assertEqual(self.index.build(self.root / "missing").indexed, 0)
        self.write("a.txt", "hello there")
        self.index.build(self.root)
        self.index.forget()
        self.assertEqual(self.index.search("hello"), [])


if __name__ == "__main__":
    unittest.main()
