import shutil
import tempfile
import unittest
from pathlib import Path

from fairy import code_git


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class GitTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)

    def init(self):
        for args in (("init", "-q"), ("config", "user.email", "t@example.invalid"), ("config", "user.name", "T")):
            code_git.git(self.root, *args)

    def test_a_folder_that_is_not_a_repository_says_none(self):
        self.assertIsNone(code_git.changes(self.root))

    def test_changes_then_commit_then_clean(self):
        self.init()
        (self.root / "a.txt").write_text("hi", encoding="utf-8")
        self.assertEqual(code_git.changes(self.root), ["?? a.txt"])
        code, _ = code_git.commit(self.root, "Add a")
        self.assertEqual(code, 0)
        self.assertEqual(code_git.changes(self.root), [])
        self.assertIn("Add a", code_git.git(self.root, "log", "-1", "--format=%s")[1])

    def test_nothing_to_commit_is_reported_not_hidden(self):
        self.init()
        code, text = code_git.commit(self.root, "x")
        self.assertNotEqual(code, 0)
        self.assertTrue(text)


if __name__ == "__main__":
    unittest.main()
