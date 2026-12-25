import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy import uninstall


class UninstallTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for patcher in (
            patch.dict("os.environ", {"LOCALAPPDATA": folder.name}),
            patch("fairy.updates.installed", return_value=True),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def put(self, *names):
        path = self.root.joinpath(*names)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
        return path

    def test_only_what_fairy_downloaded_goes(self):
        before = self.put("D", "models", "me", "old", "r1", "old.gguf")
        uninstall.note(before)  # There already: not Fairy's
        new = self.root / "D" / "models" / "me" / "new" / "r1" / "new.gguf"
        engine = self.root / "D" / "engine" / "b123-cpu"
        half = self.root / "D" / "models" / "me" / "half" / "r1" / "half.gguf"
        for path in (new, engine, half, new):
            uninstall.note(path)
        self.assertEqual(len(uninstall.noted()), 3)
        self.put("D", "models", "me", "new", "r1", "new.gguf")
        self.put("D", "engine", "b123-cpu", "llama-server.exe")
        other = self.put("D", "engine", "b99-cpu", "llama-server.exe")
        part = self.put("D", "models", "me", "half", "r1", "half.gguf.part")
        chats = self.put("Fairy AI", "fairy.sqlite3")
        ears = self.root / "D" / "models" / "me" / "ears" / "r1" / "model.bin"
        uninstall.note(ears)
        self.put("D", "models", "me", "ears", "r1", "model.bin")
        plan = self.put("Fairy AI", "setup.json")  # What the installer left to download
        uninstall.clean()
        self.assertFalse(new.exists() or engine.exists() or part.exists())
        self.assertFalse(ears.exists() or plan.exists())
        self.assertFalse((self.root / "D" / "models" / "me" / "new").exists())
        self.assertTrue(before.exists() and other.exists() and chats.exists())
        self.assertFalse(uninstall.ledger().exists())
        uninstall.clean()  # Nothing noted: nothing to do

    def test_odd_notes_never_delete_anything(self):
        docs = self.put("docs", "letter.docx")
        uninstall.ledger().parent.mkdir(parents=True)
        uninstall.ledger().write_text(
            json.dumps([str(docs), str(docs.parent), str(self.root), "models", "", 3, "x.gguf"])
        )
        uninstall.clean()
        self.assertTrue(docs.exists())
        for bad in ("", "{}", "null", "x"):
            uninstall.ledger().write_text(bad)
            self.assertEqual(uninstall.noted(), [])

    def test_the_source_copy_notes_nothing(self):
        with patch("fairy.updates.installed", return_value=False):
            uninstall.note(self.root / "a.gguf")
        self.assertFalse(uninstall.ledger().exists())


if __name__ == "__main__":
    unittest.main()
