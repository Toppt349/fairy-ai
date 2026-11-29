import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.core import Provider
from fairy.local_llm import preload, server_args
from fairy.local_models_ui import ModelsDialog
from fairy.local_settings import EngineSettings, load_settings, save_settings
from fairy.model_files import Installed, Library, load_catalog
from tests import test_local_llm_ui as setup_ui

MODEL = Installed("one", Path("one.gguf"), None, False)


class KeepAndPreloadTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.library = Library(Path(folder.name))

    def idle(self, settings):
        args = server_args(Path("s.exe"), MODEL, 1, None, False, settings)
        return args[args.index("--sleep-idle-seconds") + 1]

    def test_keep_time_overrides_the_mode(self):
        self.assertEqual(self.idle(EngineSettings()), "600")
        self.assertEqual(self.idle(EngineSettings(keep=3600)), "3600")
        self.assertEqual(self.idle(EngineSettings(keep=-1)), "-1")

    def test_saved_values_and_bad_ones(self):
        save_settings(self.library, EngineSettings(keep=-1, preload=True))
        self.assertEqual(load_settings(self.library), EngineSettings(keep=-1, preload=True))
        path = self.library.root / "engine_settings.json"
        path.write_text('{"keep": 7, "preload": "yes"}', encoding="utf-8")
        self.assertEqual(load_settings(self.library), EngineSettings())

    def test_preload_only_when_switched_on(self):
        loaded = []
        done = threading.Event()

        def ensure(name, cancel):
            loaded.append(name)
            done.set()

        engine = SimpleNamespace(library=self.library, ensure=ensure)
        self.assertIsNone(preload(engine, "one", threading.Event()))
        save_settings(self.library, EngineSettings(preload=True))
        self.assertIsNone(preload(engine, "", threading.Event()))
        preload(engine, "one", threading.Event()).join(2)
        self.assertEqual(loaded, ["one"])

    def test_preload_failure_stays_quiet(self):
        save_settings(self.library, EngineSettings(preload=True))

        def ensure(name, cancel):
            raise RuntimeError("no engine")

        engine = SimpleNamespace(library=self.library, ensure=ensure)
        preload(engine, "one", threading.Event()).join(2)


class LibraryManageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.library = Library(self.folder / "Fairy AI")

    def own(self, name="own.gguf"):
        path = self.folder / name
        path.write_bytes(b"GGUF")
        return path

    def downloaded(self):
        model = load_catalog().models[0]
        for item in (model.file, model.mmproj):
            target = self.library.target(model, item)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"GGUF")
        return self.library.record(model, vision=True)

    def test_removing_the_users_file_never_deletes_it(self):
        path = self.own()
        self.library.add_existing(path)
        self.library.remove("own", delete_files=True)
        self.assertEqual(self.library.models(), [])
        self.assertTrue(path.exists())

    def test_downloaded_files_can_be_deleted(self):
        added = self.downloaded()
        self.library.remove(added.name, delete_files=True)
        self.assertFalse(added.path.exists() or added.mmproj.exists())

    def test_a_shared_vision_file_survives(self):
        added = self.downloaded()
        self.library.add_existing(self.own(), added.mmproj)
        self.library.remove(added.name, delete_files=True)
        self.assertFalse(added.path.exists())
        self.assertTrue(added.mmproj.exists())

    def test_vision_can_be_removed_and_set(self):
        added = self.library.add_existing(self.own(), self.own("eyes.gguf"))
        self.library.set_vision(added.name, None)
        self.assertIsNone(self.library.find(added.name).mmproj)
        self.library.set_vision(added.name, self.own("other-eyes.gguf"))
        self.assertEqual(self.library.find(added.name).mmproj.name, "other-eyes.gguf")
        bad = self.folder / "bad.gguf"
        bad.write_bytes(b"no")
        with self.assertRaises(ValueError):
            self.library.set_vision(added.name, bad)


class ModelsDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = setup_ui.LocalSetupTests.setUp

    def dialog(self):
        self.closed = []
        engine = SimpleNamespace(close=lambda: self.closed.append(True))
        dialog = ModelsDialog(self.main, self.library, engine)
        self.addCleanup(dialog.close)
        return dialog

    def add(self, name):
        path = self.folder / name
        path.write_bytes(b"GGUF")
        return self.library.add_existing(path)

    def test_empty_list_disables_actions(self):
        dialog = self.dialog()
        for item in (dialog.use, dialog.remove, dialog.eyes):
            self.assertFalse(item.isEnabled())

    def test_use_selects_the_fairy_provider(self):
        self.add("a.gguf")
        self.add("b.gguf")
        dialog = self.dialog()
        dialog.list.setCurrentRow(1)
        dialog.use.click()
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "b")
        self.assertEqual(dialog.result(), 1)

    def test_remove_asks_first_and_unloads(self):
        self.add("a.gguf")
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)
        self.main.answer = False
        dialog.remove.click()
        self.assertEqual(len(self.library.models()), 1)
        self.main.answer = True
        dialog.remove.click()
        self.assertEqual(self.library.models(), [])
        self.assertTrue(self.closed)
        self.assertTrue((self.folder / "a.gguf").exists())

    def test_vision_button_detaches(self):
        eyes = self.folder / "eyes.gguf"
        eyes.write_bytes(b"GGUF")
        path = self.folder / "a.gguf"
        path.write_bytes(b"GGUF")
        self.library.add_existing(path, eyes)
        dialog = self.dialog()
        dialog.list.setCurrentRow(0)
        self.assertEqual(dialog.eyes.text(), dialog.t("models_eyes_off"))
        dialog.eyes.click()
        self.assertIsNone(self.library.find("a").mmproj)
        picker = "fairy.local_models_ui.QFileDialog.getOpenFileName"
        with patch(picker, return_value=(str(eyes), "")):
            dialog.list.setCurrentRow(0)
            dialog.eyes.click()
        self.assertEqual(self.library.find("a").mmproj, eyes.resolve())


if __name__ == "__main__":
    unittest.main()
