import os
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy import control_model
from fairy.core import DEFAULT_ENDPOINTS, Profile, Provider
from fairy.local_llm import preload, server_args
from fairy.local_settings import EngineSettings, load_settings, save_settings
from fairy.model_files import Installed, Library, extras, load_catalog
from fairy.thai_text import ZWSP
from tests import test_local_llm_ui as setup_ui

MODEL = Installed("one", Path("one.gguf"), None, False)
HOLD = "import sys; f = open(sys.argv[1], 'rb'); print('held', flush=True); sys.stdin.read()"

# As llama.cpp: the file is mapped into memory and closed again.
MAP = """
import ctypes, sys
from ctypes import wintypes as w
k = ctypes.WinDLL("kernel32")
k.CreateFileW.restype = k.CreateFileMappingW.restype = w.HANDLE
k.MapViewOfFile.restype = ctypes.c_void_p
file = w.HANDLE(k.CreateFileW(sys.argv[1], 0x80000000, 3, None, 3, 0, None))
view = w.HANDLE(k.CreateFileMappingW(file, None, 2, 0, 0, None))
assert k.MapViewOfFile(view, 4, 0, 0, 0)
k.CloseHandle(view), k.CloseHandle(file)
print("held", flush=True)
sys.stdin.read()
"""


@contextmanager
def held(path, how=HOLD):
    """Another program has the file open."""
    child = subprocess.Popen(
        [sys.executable, "-c", how, str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    try:
        child.stdout.readline()
        yield
    finally:
        child.communicate("")


def put(path, size=4):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"GGUF".ljust(size, b"x"))
    return path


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

    def test_the_users_file_goes_only_when_that_was_said(self):
        path = self.own()
        self.library.add_existing(path, path)  # The user's list has one that names itself as its vision file
        done = self.library.remove("own", delete_files=True, theirs=True)
        self.assertEqual((done.freed, done.left, path.exists()), (4, (), False))
        self.assertTrue(self.folder.exists())

    def test_nothing_of_a_download_stays_behind(self):
        added = self.downloaded()
        half = put(added.path.with_name("other.gguf.part"))
        old = self.library.root / "models" / "a" / "b" / ("c" * 40)
        old.mkdir(parents=True)  # As earlier versions left it
        self.library.set_vision(added.name, None)  # Its file is no longer named in the list
        done = self.library.remove(added.name, delete_files=True)
        self.assertFalse(added.mmproj.exists() or half.exists() or old.exists())
        self.assertFalse(added.path.parents[2].exists())  # The owner's folder
        self.assertEqual((done.freed, done.left), (12, ()))
        self.assertTrue(self.library.registry.is_file())

    def test_another_model_in_the_folder_keeps_the_vision_file(self):
        added = self.downloaded()
        other = put(added.path.with_name("other-Q8_0.gguf"))
        self.library.remove(added.name, delete_files=True)
        self.assertEqual((added.path.exists(), added.mmproj.exists(), other.exists()), (False, True, True))

    @unittest.skipUnless(os.name == "nt", "Windows refuses to delete an open file")
    def test_a_file_in_use_keeps_the_model_in_the_list_until_it_is_gone(self):
        added = self.downloaded()
        with held(added.mmproj):
            done = self.library.remove(added.name, delete_files=True)
            self.assertEqual((done.freed, done.left, done.busy), (0, (added.mmproj,), True))
            self.assertEqual(self.library.find(added.name), added)  # Whole, so it still works
        with held(added.path):
            done = self.library.remove(added.name, delete_files=True)
            self.assertEqual((done.freed, done.left), (4, (added.path,)))
        half = self.library.listed()[0]
        self.assertEqual((half.leaving, half.mmproj, self.library.models()), (True, None, []))
        done = self.library.remove(added.name, delete_files=True)
        self.assertEqual((done.freed, done.left, self.library.listed()), (4, (), []))

    @unittest.skipUnless(os.name == "nt", "Windows refuses to delete an open file")
    def test_a_model_in_parts_goes_from_the_back(self):
        names = [f"big-{n:05}-of-00003.gguf" for n in (1, 2, 3)]
        paths = [self.own(name) for name in names]
        added = self.library.add_existing(paths[0])
        with held(paths[2]):
            done = self.library.remove(added.name, delete_files=True, theirs=True)
        self.assertEqual([p.exists() for p in paths], [True, False, True])
        self.assertEqual(done.left, (paths[2].resolve(),))
        self.library.remove(added.name, delete_files=True, theirs=True)
        self.assertFalse(any(p.exists() for p in paths))

    def test_other_ai_is_listed_and_only_fairys_own_may_go(self):
        catalog, own = load_catalog(), self.library.root
        for item in catalog.reading.files:
            put(self.library.target(catalog.reading, item))
        put(own / "engine" / "b100-vulkan" / "llama-server.exe")
        put(own / "engine" / "b100-vulkan" / "ggml.dll")
        shared = self.folder / "LM Studio"
        self.library.set_folder(shared)
        put(self.library.engine_dir(catalog.engine) / "llama-server.exe")  # The one in use
        put(shared / "engine" / "b101-vulkan" / "llama-server.exe")
        put(shared / "models" / "org" / "m" / ("a" * 40) / "m.gguf.part")
        stranger = put(shared / "models" / "org" / "n" / ("b" * 40) / "n.gguf")
        put(shared / "models" / "org" / "n" / "main" / "theirs.gguf")  # Not where Fairy puts anything
        put(shared / "org" / "n" / "theirs.gguf")
        found = {(e.kind, e.name): e for e in extras(self.library, catalog)}
        known = {key: e.known for key, e in found.items()}
        self.assertEqual(
            known,
            {
                ("reading", "wayu-paxa-tts-edge"): True,
                ("engine", "b100"): True,
                ("engine", "b101"): False,
                ("parts", ""): True,
                ("lost", "org/n"): False,
            },
        )
        self.assertEqual(found["lost", "org/n"].files, (stranger,))
        self.assertEqual(len(found["engine", "b100"].files), 2)
        with patch("fairy.uninstall.noted", return_value=[str(stranger)]):  # Fairy fetched it
            self.assertTrue(extras(self.library, catalog)[-1].known)

    def test_the_vision_file_of_a_model_deleted_elsewhere_can_go(self):
        added = self.downloaded()
        added.path.unlink()  # In the Explorer, not in Fairy
        self.assertEqual([e.files for e in extras(self.library, load_catalog())], [(added.mmproj,)])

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
        next(i for i in menu.actions() if i.text().split(" (")[0] == page.t(action)).trigger()

    def fetched(self, repo, size=1_500_000):
        path = put(self.library.folder / "models" / "org" / repo / ("a" * 40) / f"{repo}.gguf", size)
        return self.library._add(path, None, owned=True)

    def talk_with(self, name):
        profile = Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], name)
        self.store.save_settings(profile, "th", "dark")

    def test_uninstalling_ends_both_engines_and_tells_the_room_given_back(self):
        added = self.fetched("small")
        page, helper = self.page(), setup_ui.Engine()
        there = []
        helper.close = lambda: there.append(added.path.exists())
        with patch("fairy.freefall.picker.engine", return_value=helper):
            self.choose(page, "small", "models_uninstall")
        self.assertEqual((there, page.engine.closed), ([True], 1))  # Before the file went
        self.assertFalse(added.path.exists())
        self.assertEqual(page.told, page.t("models_removed", size="1.5 MB"))
        for part in ("small", "1.5 MB", page.t("models_confirm_uninstall")):
            self.assertIn(part, self.main.asked[-1])

    @unittest.skipUnless(os.name == "nt", "Windows refuses to delete an open file")
    def test_a_file_that_stays_is_never_called_deleted(self):
        added = self.fetched("small")
        eyes = put(added.path.with_name("mmproj-small.gguf"), 500_000)
        self.library.set_vision("small", eyes)
        page = self.page()
        with held(added.path):
            self.choose(page, "small", "models_uninstall")
            self.assertTrue(added.path.exists())
        told = page.told.replace("\u200b", "")
        for part in (page.t("models_left_some", size="0.5 MB"), "small.gguf (1.5 MB)", page.t("models_left_busy")):
            self.assertIn(part, told)
        self.assertNotIn(page.t("models_removed", size="0.5 MB"), told)
        row = setup_ui.rows(page.models.mine)[0]
        self.assertIn(page.t("models_half", count=1, size="1.5 MB"), setup_ui.words(row))
        setup_ui.buttons(row)[page.t("models_go_on")].click()
        self.assertEqual((added.path.exists(), self.library.listed()), (False, []))
        self.assertEqual(page.told, page.t("models_removed", size="1.5 MB"))

    def test_deleting_the_users_own_file_names_it_and_warns(self):
        self.add("a.gguf")
        page = self.page()
        self.main.answer = False
        self.choose(page, "a", "models_erase")
        asked = self.main.asked[-1].replace("\u200b", "")
        self.assertIn(str((self.folder / "a.gguf").resolve()), asked)
        self.assertIn(page.t("models_confirm_erase"), asked)
        self.assertTrue((self.folder / "a.gguf").exists())
        self.main.answer = True
        self.choose(page, "a", "models_erase")
        self.assertFalse((self.folder / "a.gguf").exists())

    def test_the_question_names_every_job_and_who_takes_over(self):
        for name in ("gemma-4-E2B-a", "gemma-4-E4B-b", "talker"):
            self.add(name + ".gguf")
        self.talk_with("gemma-4-E2B-a")  # Without a Holo it works the screen as well
        page, t = self.page(), self.main.t
        self.main.answer = False
        self.choose(page, "gemma-4-E2B-a", "models_erase")
        for job, heir in (("chat", "gemma-4-E4B-b"), ("screen", "gemma-4-E4B-b"), ("helper", "gemma-4-E4B-b")):
            self.assertIn(t("models_job_next", job=t("models_job_" + job), name=heir), self.main.asked[-1])
        self.choose(page, "talker", "models_erase")
        self.assertNotIn(t("models_jobs"), self.main.asked[-1])

    def test_no_setting_goes_on_naming_a_model_that_is_gone(self):
        holo = self.add("Holo-3.1-4B.gguf")
        self.add("a.gguf")
        self.add("b.gguf")
        self.talk_with("a")
        self.store.set_preference(control_model.KEY, control_model.value(Provider.FAIRY, holo.name))
        self.store.set_preference(control_model.GUIDE, "b")
        page = self.page()
        for name in (holo.name, "b", "a"):
            self.choose(page, name, "models_erase")
        self.assertEqual(self.store.preference(control_model.KEY), control_model.AUTO)
        self.assertEqual(self.store.preference(control_model.GUIDE), "")
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "")  # Nothing left to talk with
        self.assertEqual(self.store.preference("provider"), Provider.FAIRY)
        self.add("c.gguf")
        self.talk_with("c")
        online = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "x")
        self.store.save_settings(online, "th", "dark")
        page.models.refresh()
        self.choose(page, "c", "models_erase")
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "")
        self.assertEqual(self.store.preference("provider"), Provider.LM_STUDIO)

    def test_a_screen_model_works_the_screen_and_never_the_chat(self):
        self.add("Holo-3.1-4B.gguf")
        self.add("Holo-3.1-9B.gguf")
        self.add("a.gguf")
        self.talk_with("a")
        page = self.page()
        rows = {setup_ui.words(row).split(" ")[0]: row for row in setup_ui.rows(page.models.mine)}
        setup_ui.buttons(rows["Holo-3.1-9B"])[page.t("models_screen_use")].click()
        self.assertEqual(self.store.preference(control_model.KEY), "Fairy|Holo-3.1-9B")
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "a")
        rows = {setup_ui.words(row).split(" ")[0]: row for row in setup_ui.rows(page.models.mine)}
        self.assertIn(page.t("models_screen_using"), setup_ui.words(rows["Holo-3.1-9B"]))
        self.assertIn(page.t("models_using"), setup_ui.words(rows["a"]))

    def test_the_reading_voice_can_go_and_a_stranger_cannot(self):
        reading = load_catalog().reading
        files = [put(self.library.target(reading, item)) for item in reading.files]
        shared = self.folder / "shared"
        self.library.set_folder(shared)
        stranger = put(shared / "models" / "org" / "n" / ("b" * 40) / "n.gguf")
        page, calls = self.page(), []
        self.main.voice = SimpleNamespace(process=None, armed=False, stop=lambda: calls.append(files[0].exists()))
        mine, other = setup_ui.rows(page.models.others)
        self.assertIn(page.t("models_unknown"), setup_ui.words(other))
        self.assertEqual(list(setup_ui.buttons(other)), [page.t("search_folder_open")])
        setup_ui.buttons(mine)[page.t("models_uninstall")].click()
        self.assertEqual(calls, [True])  # It let go of them first
        asked = "".join(self.main.asked[-1]).replace(ZWSP, "").splitlines()
        home = self.library.root / "models" / reading.repo / reading.revision
        self.assertIn(page.t("models_place", folder=home), asked)
        for item in reading.files:  # Each where it really is
            self.assertIn(f"• {Path(item.name)}", asked)
        self.assertFalse(any(path.exists() for path in files))
        self.assertTrue(stranger.exists())
        self.assertEqual(len(setup_ui.rows(page.models.others)), 1)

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
        self.assertEqual(self.main.asked, [])
        self.main.worker, self.main.downloads.worker = None, object()
        self.choose(page, "a", "models_erase")
        self.main.downloads.worker = None
        self.assertEqual((page.told, (self.folder / "a.gguf").exists()), (page.t("local_busy"), True))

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
