import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.core import Provider
from fairy.local_llm import preload, server_args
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


class MyModelsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = setup_ui.LocalSetupTests.setUp
    engine_ready = setup_ui.LocalSetupTests.engine_ready

    def page(self):
        self.engine_ready()
        return setup_ui.Page(self.main, self.library)

    def add(self, name):
        path = self.folder / name
        path.write_bytes(b"GGUF")
        return self.library.add_existing(path)

    def choose(self, page, name, action):
        """Press a line of the menu behind the three dots."""
        menu = page.models.model_menu(self.library.find(name))
        self.addCleanup(menu.deleteLater)
        next(item for item in menu.actions() if item.text() == page.t(action)).trigger()

    def test_using_another_model_moves_it_to_the_top(self):
        self.add("a.gguf")
        self.add("b.gguf")
        page = self.page()
        row = setup_ui.rows(page.models.mine)[1]
        setup_ui.buttons(row)[page.t("models_use")].click()
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "b")
        first = setup_ui.words(setup_ui.rows(page.models.mine)[0])
        self.assertTrue(first.startswith("b "), first)
        self.assertIn(page.t("models_using"), first)

    def test_remove_asks_first_and_unloads(self):
        self.add("a.gguf")
        page = self.page()
        self.main.answer = False
        self.choose(page, "a", "models_forget")
        self.assertEqual(len(self.library.models()), 1)
        self.main.answer = True
        self.choose(page, "a", "models_forget")
        self.assertEqual(self.library.models(), [])
        self.assertTrue(page.engine.closed)
        self.assertTrue((self.folder / "a.gguf").exists())
        self.assertFalse(page.models.empty.isHidden())

    def test_nothing_is_removed_under_an_answer(self):
        self.add("a.gguf")
        page = self.page()
        self.main.worker = object()
        self.choose(page, "a", "models_forget")
        self.assertEqual(len(self.library.models()), 1)
        self.assertEqual((page.engine.closed, page.told), (0, page.t("models_busy")))

    def test_the_vision_file_is_detached_and_added(self):
        eyes = self.folder / "eyes.gguf"
        eyes.write_bytes(b"GGUF")
        path = self.folder / "a.gguf"
        path.write_bytes(b"GGUF")
        self.library.add_existing(path, eyes)
        page = self.page()
        self.assertIn(page.t("models_sees"), setup_ui.words(setup_ui.rows(page.models.mine)[0]))
        self.choose(page, "a", "models_eyes_off")
        self.assertIsNone(self.library.find("a").mmproj)
        with patch(setup_ui.FILE, return_value=(str(eyes), "")):
            self.choose(page, "a", "models_eyes_on")
        self.assertEqual(self.library.find("a").mmproj, eyes.resolve())


if __name__ == "__main__":
    unittest.main()
