"""A portable folder keeps everything beside itself, and paths saved inside it follow when it is moved."""

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy import desktop_control, paths, updates
from tools import build_portable


class PortableTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def program(self, name="Fairy", portable=True):
        root = self.root / name
        (root / "runtime").mkdir(parents=True)
        (root / "Fairy.exe").write_bytes(b"x")
        if portable:
            (root / "portable.txt").write_text("x")
        return root, patch.object(sys, "executable", str(root / "runtime" / "pythonw.exe"))

    def test_only_a_marked_folder_keeps_its_data_inside_and_does_not_update_itself(self):
        root, running = self.program()
        with running:
            self.assertEqual(paths.data_dir(), root / "data")
            self.assertFalse(updates.installed())
        _, running = self.program("Installed", portable=False)
        with running, patch.dict("os.environ", {"LOCALAPPDATA": str(self.root)}):
            self.assertEqual(paths.data_dir(), self.root / "Fairy AI")
            self.assertTrue(updates.installed())

    def test_the_bundled_windows_mcp_python_is_used_when_there_is_one(self):
        root, running = self.program()
        (root / "mcp").mkdir()
        (root / "mcp" / "python.exe").write_bytes(b"x")
        with running:
            self.assertEqual(desktop_control.launcher(), str(root / "mcp" / "python.exe"))

    def test_saved_paths_follow_the_folder_after_it_is_moved(self):
        data = self.root / "new" / "data"
        (data / "models").mkdir(parents=True)
        old = str(self.root / "old" / "data")
        (data / "location.txt").write_text(old, encoding="utf-8")
        model = {"path": old + "\\models\\m.gguf", "elsewhere": "D:\\LmStudio\\x.gguf"}
        (data / "models" / "installed.json").write_text(json.dumps([model]), encoding="utf-8")
        connection = sqlite3.connect(data / "fairy.sqlite3")
        connection.execute("CREATE TABLE preferences (name TEXT, value TEXT)")
        connection.execute("INSERT INTO preferences VALUES ('deck_folder', ?)", (old + "\\decks",))
        connection.commit()
        connection.close()
        paths.follow_move(data)
        saved = json.loads((data / "models" / "installed.json").read_text(encoding="utf-8"))[0]
        self.assertEqual(saved["path"], str(data) + "\\models\\m.gguf")
        self.assertEqual(saved["elsewhere"], "D:\\LmStudio\\x.gguf")
        connection = sqlite3.connect(data / "fairy.sqlite3")
        self.assertEqual(connection.execute("SELECT value FROM preferences").fetchone()[0], str(data) + "\\decks")
        connection.close()
        self.assertEqual((data / "location.txt").read_text(encoding="utf-8"), str(data))

    def test_building_copies_data_without_touching_the_original_and_refuses_a_folder_of_other_files(self):
        stage, local = self.root / "stage", self.root / "local"
        (stage / "app").mkdir(parents=True)
        (stage / "Fairy.exe").write_bytes(b"x")
        (local / "Fairy AI").mkdir(parents=True)
        (local / "Fairy AI" / "fairy.sqlite3").write_bytes(b"chats")
        (local / "Fairy AI" / "errors.log").write_text("x")
        target = self.root / "stick"
        build_portable.assemble(target, stage, self.root / "noappdata", local, with_data=True)
        self.assertTrue((target / "portable.txt").is_file())
        self.assertEqual((target / "data" / "fairy.sqlite3").read_bytes(), b"chats")
        self.assertFalse((target / "data" / "errors.log").exists())
        self.assertTrue((local / "Fairy AI" / "fairy.sqlite3").is_file())
        (target / "data" / "fairy.sqlite3").write_bytes(b"newer")
        build_portable.assemble(target, stage, self.root / "noappdata", local, with_data=True)  # Rebuild
        self.assertEqual((target / "data" / "fairy.sqlite3").read_bytes(), b"newer")
        other = self.root / "documents"
        other.mkdir()
        (other / "mine.txt").write_text("x")
        with self.assertRaises(SystemExit):
            build_portable.assemble(other, stage, self.root, local, with_data=False)


if __name__ == "__main__":
    unittest.main()
