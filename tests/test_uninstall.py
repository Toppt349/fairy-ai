import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy import uninstall
from fairy.model_files import Library, load_catalog
from tests.test_local_manage import MAP, held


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

    def clean(self, answer=True):
        """What was asked about and what was told to be left."""
        asked, left = [], []
        uninstall.clean(lambda files: asked.append(files) or answer, left.append)
        return asked, left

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
        asked, left = self.clean()
        self.assertEqual(({*asked[0]}, left), ({new, engine / "llama-server.exe", part, ears}, []))
        self.assertFalse(new.exists() or engine.exists() or part.exists())
        self.assertFalse(ears.exists() or plan.exists())
        self.assertFalse((self.root / "D" / "models" / "me" / "new").exists())
        self.assertTrue(before.exists() and other.exists() and chats.exists())
        self.assertFalse(uninstall.ledger().exists())
        self.assertEqual(self.clean(), ([], []))  # Nothing noted: nothing to ask

    def test_the_models_stay_unless_the_user_says_so(self):
        new = self.root / "D" / "models" / "me" / "new" / "r1" / "new.gguf"
        uninstall.note(new)
        self.put("D", "models", "me", "new", "r1", "new.gguf")
        self.clean(answer=False)
        self.assertTrue(new.exists())
        self.assertEqual(uninstall.noted(), [str(new)])

    def test_every_kind_of_file_in_the_catalogue_goes(self):
        library, catalog = Library(), load_catalog()
        files = [library.target(part, i) for part in (catalog.speech, catalog.reading) for i in part.files]
        for path in files:
            uninstall.note(path)
            self.put(path)
        self.clean()
        self.assertEqual([p.name for p in files if p.exists()], [])

    def test_the_library_knows_downloads_that_were_never_noted(self):
        library, commit = Library(), "a" * 40
        fetched = self.put("D", "models", "me", "m", commit, "m.gguf")
        eyes = self.put("D", "models", "me", "m", commit, "mmproj-m.gguf")
        stranger = self.put("D", "models", "me", "m", commit, "notes.txt")
        theirs = self.put("D", "me", "own.gguf")
        uninstall.write([str(theirs)])  # Noted once, but the user's own file lies there now
        library._add(fetched, eyes, owned=True)
        library._add(theirs, None, owned=False)
        asked, _ = self.clean()
        self.assertEqual({*asked[0]}, {fetched, eyes})
        self.assertFalse(fetched.exists() or eyes.exists())
        self.assertTrue(theirs.exists() and stranger.exists())

    @unittest.skipUnless(os.name == "nt", "Windows refuses to delete an open file")
    def test_what_could_not_be_deleted_is_told_and_kept_in_the_notes(self):
        big = self.root / "D" / "models" / "me" / "big" / "r1" / "big.gguf"
        uninstall.note(big)
        self.put("D", "models", "me", "big", "r1", "big.gguf")
        with held(big):
            _, left = self.clean()
        self.assertEqual((left[0].left, left[0].busy), ((big,), True))
        self.assertEqual(uninstall.noted(), [str(big)])
        self.assertEqual(self.clean()[1], [])
        self.assertFalse(big.exists() or uninstall.ledger().exists())

    @unittest.skipUnless(os.name == "nt", "Windows keeps the room of a file a program works from")
    def test_a_file_a_program_works_from_is_not_called_deleted(self):
        model = self.put("models", "a.gguf")
        with held(model, MAP):
            done = uninstall.erase([model])
            self.assertEqual((done.freed, done.left, done.busy), (0, (model,), True))
            self.assertEqual(model.read_text(), "x")
        self.assertEqual(uninstall.erase([model]).freed, 1)
        self.assertFalse(model.exists())

    def test_the_same_file_under_another_name_keeps_its_content(self):
        model, other = self.put("models", "a.gguf"), self.root / "other.gguf"
        os.link(model, other)
        self.assertEqual(uninstall.erase([model]).left, ())
        self.assertFalse(model.exists())
        self.assertEqual(other.read_text(), "x")

    def test_odd_notes_never_delete_anything(self):
        docs = self.put("docs", "letter.docx")
        uninstall.ledger().parent.mkdir(parents=True)
        uninstall.ledger().write_text(
            json.dumps([str(docs), str(docs.parent), str(self.root), "models", "", 3, "x.gguf"])
        )
        self.assertEqual(self.clean(), ([], []))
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
