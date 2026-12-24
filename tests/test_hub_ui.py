"""Finding a new model, and the engine that runs it, on the settings page."""

import threading
import unittest
from time import monotonic
from unittest.mock import patch

import shiboken6
from PySide6.QtWidgets import QApplication

from fairy.core import Provider
from fairy.hub import Choice, Repo, RepoFiles
from fairy.local_task import InstallWorker
from fairy.model_files import DownloadError, Engine, Installed, RemoteFile
from fairy.models_page import SHOWN, short_names
from tests import test_local_llm_ui as setup_ui
from tests.test_local_llm_ui import FOLDER, buttons, rows, words


def remote(name, size):
    return RemoteFile(name, f"https://huggingface.co/{name}", size, "a" * 64)


FILES = RepoFiles(
    "org/m",
    "b" * 40,
    "apache-2.0",
    False,
    [
        Choice("m-Q4.gguf", (remote("m-Q4.gguf", 2_000_000_000),)),
        Choice("m-Q8.gguf", (remote("m-Q8.gguf", 9_000_000_000),)),
    ],
    [
        Choice("mmproj-big.gguf", (remote("mmproj-big.gguf", 900_000_000),)),
        Choice("mmproj-small.gguf", (remote("mmproj-small.gguf", 500_000_000),)),
    ],
)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = setup_ui.LocalSetupTests.setUp
    finish = setup_ui.LocalSetupTests.finish
    engine_ready = setup_ui.LocalSetupTests.engine_ready


class SearchTests(Base):
    def models(self, repos=None, search=None):
        self.searched, self.installs, self.sorts = [], [], []

        def find(asked, sort="downloads"):
            self.searched.append(asked)
            self.sorts.append(sort)
            return repos if repos is not None else [Repo("org/m", 10, 1, False, "apache-2.0")]

        def install(*args, **options):
            self.installs.append(args)
            return Installed("m-Q4", self.folder / "m.gguf", None, True)

        self.engine_ready()  # Only the model itself is still to come
        self.page = setup_ui.Page(self.main, self.library)
        models = self.page.models
        models.search, models.files, models.installer = search or find, lambda repo: FILES, install
        return models

    def run_search(self, models, asked="m"):
        models.words.setText(asked)
        models.go.click()
        self.finish(models.job)

    def open(self, models, row=0):
        buttons(rows(models.results)[row])[models.t("search_install")].click()
        self.finish(models.job)

    def test_opening_sends_nothing(self):
        models = self.models()
        self.assertEqual(self.searched, [])
        self.assertIsNone(models.job.worker)
        self.assertIsNone(models.panel)

    def test_search_choose_confirm_install(self):
        models = self.models()
        self.run_search(models)
        self.open(models)
        self.assertIn("2.00 GB", models.file.itemText(0))
        self.assertIn("500.0 MB", models.eyes.text().replace("\u200b", ""))
        models.eyes.setChecked(True)
        self.assertIn("2.50 GB", models.get.text())
        models.get.click()
        self.finish(self.main.downloads)
        body = self.main.asked[0]
        for part in ("org/m", "m-Q4.gguf", "mmproj-small.gguf", "apache-2.0", "huggingface.co"):
            self.assertIn(part, body)
        self.assertEqual(self.installs[0][5].name, "mmproj-small.gguf")
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "m-Q4")

    def test_a_file_too_big_for_this_pc_is_said_before_downloading(self):
        models = self.models()
        with patch("fairy.models_page.hub.fit", side_effect=lambda size, *_: "big" if size > 5e9 else "gpu"):
            self.run_search(models)
            self.open(models)
        self.assertEqual(models.file.currentIndex(), 0)  # The one that fits is suggested
        self.assertIn(models.t("search_best"), models.file.itemText(0))
        models.file.setCurrentIndex(1)
        self.assertIn("9.00 GB", models.get.text())
        self.main.answer = False
        models.get.click()
        self.assertIn(models.t("search_too_big").strip(), self.main.asked[0])
        self.assertEqual(self.installs, [])

    def test_the_order_is_chosen_and_the_newest_can_be_browsed_without_words(self):
        models = self.models()
        self.assertEqual(models.order.count(), 5)
        self.run_search(models)
        self.assertEqual(self.sorts, ["downloads"])
        models.order.setCurrentIndex(models.order.findData("lastModified"))
        self.run_search(models, "")
        self.assertEqual(self.sorts, ["downloads", "lastModified"])
        self.assertEqual(self.searched[-1], "")

    def test_what_runs_well_here_comes_first_unless_another_order_is_chosen(self):
        found = [Repo(f"org/Model-{size}-GGUF", 9, 1, False, "mit") for size in ("70B", "4B", "Large")]
        models = self.models(found)
        with patch("fairy.models_page.hub.fit", side_effect=lambda size, *_: "big" if size > 5e9 else "gpu"):
            self.run_search(models)
            names = [words(row).split(" ", 2)[1] for row in rows(models.results)]
            self.assertEqual(names, ["4B", "Large", "70B"])
            models.order.setCurrentIndex(models.order.findData("downloads"))
            self.run_search(models)
            names = [words(row).split(" ", 2)[1] for row in rows(models.results)]
            self.assertEqual(names, ["70B", "4B", "Large"])
            self.assertIn(models.t("search_fit_big"), words(rows(models.results)[0]))

    def test_a_long_list_starts_short(self):
        models = self.models([Repo(f"org/m{n}", 1, 1, False, "mit") for n in range(SHOWN + 3)])
        self.run_search(models)
        self.assertEqual(len(rows(models.results)), SHOWN)
        self.assertIn("3", models.more.text())
        models.more.click()
        self.assertEqual(len(rows(models.results)), SHOWN + 3)
        self.assertTrue(models.more.isHidden())

    def test_without_words_the_suggestion_stands_there_and_nothing_is_searched(self):
        models = self.models()
        self.run_search(models, "")
        self.assertEqual(self.searched, [])
        self.assertEqual(len(rows(models.results)), 1)
        self.assertIn(models.t("search_best"), words(rows(models.results)[0]))

    def test_the_update_date_is_shown(self):
        models = self.models([Repo("org/m", 10, 1, False, "mit", "2026-12-10")])
        self.run_search(models)
        self.assertIn("2026-12-10", words(rows(models.results)[0]))

    def test_the_download_folder_is_shown_and_can_be_changed(self):
        models = self.models()
        self.assertIn(str(self.library.folder), models.where.text().replace("\u200b", ""))
        target = self.folder / "big-disk"
        with patch(FOLDER, return_value=str(target)):
            models.choose_folder()
        self.assertEqual(self.library.folder, target.resolve())
        self.assertIn(str(target.resolve()), models.where.text().replace("\u200b", ""))
        with patch(FOLDER, return_value=""):
            models.choose_folder()
        self.assertEqual(self.library.folder, target.resolve())

    def test_a_drive_can_be_picked_from_the_menu(self):
        models = self.models()
        with patch("fairy.models_page.drives", return_value=[("X:\\", 5_000_000_000)]):
            menu = models.folder_menu()
        self.addCleanup(menu.deleteLater)
        self.assertIn("5.00 GB", menu.actions()[0].text())
        with patch.object(self.library, "set_folder") as chosen:
            menu.actions()[0].trigger()
        self.assertEqual(str(chosen.call_args.args[0]), "X:\\Fairy Models")
        self.assertEqual(menu.actions()[-1].isEnabled(), self.library.folder.is_dir())

    def test_a_file_being_chosen_stays_when_another_download_ends(self):
        models = self.models()
        self.run_search(models)
        downloads, release = self.main.downloads, threading.Event()
        downloads.engine(lambda progress, cancelled: release.wait(5) and "b1")
        self.open(models)
        self.assertFalse(models.get.isEnabled())  # One download at a time
        panel = models.panel
        release.set()
        self.finish(downloads)
        self.assertIs(models.panel, panel)
        self.assertTrue(models.get.isEnabled())

    def test_its_files_open_under_the_row_even_if_a_download_ends_meanwhile(self):
        models = self.models([Repo("org/m", 10, 1, False, "mit"), Repo("org/n", 9, 1, False, "mit")])
        self.run_search(models)
        downloads, release, read = self.main.downloads, threading.Event(), threading.Event()
        models.files = lambda repo: read.wait(5) and FILES
        downloads.engine(lambda progress, cancelled: release.wait(5) and "b1")
        buttons(rows(models.results)[1])[models.t("search_install")].click()
        release.set()
        self.finish(downloads)
        read.set()
        self.finish(models.job)
        self.assertIs(rows(models.results)[2], models.panel)

    def test_saying_no_downloads_nothing(self):
        self.main.answer = False
        models = self.models()
        self.run_search(models)
        self.open(models)
        models.get.click()
        self.assertEqual(self.installs, [])
        self.assertIsNotNone(models.panel)  # Another file can be chosen

    def test_a_quick_button_searches_and_says_what_was_found(self):
        models = self.models([Repo("bartowski/Qwen2.5-Coder-7B-Instruct-GGUF", 10, 1, False, "apache-2.0")])
        models.quick["qwen"].click()
        self.finish(models.job)
        self.assertEqual(self.searched, ["qwen"])
        line = words(rows(models.results)[0])
        for part in ("Qwen2.5 Coder 7B Instruct", "Qwen (Alibaba)", "7B", "bartowski"):
            self.assertIn(part, line)

    def test_gated_models_cannot_be_installed(self):
        models = self.models([Repo("org/locked", 1, 1, True, "")])
        self.run_search(models)
        row = rows(models.results)[0]
        self.assertEqual(buttons(row), {})
        self.assertIn("Hugging Face", words(row))

    def test_a_model_that_is_here_says_so(self):
        path = self.library.root / "models" / "org" / "m" / ("b" * 40) / "m-Q4.gguf"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"GGUF")
        self.library.add_existing(path)
        models = self.models()
        self.run_search(models)
        self.assertIn(models.t("search_fit_here"), words(rows(models.results)[0]))

    def test_offline_searches_nothing(self):
        self.store.set_preference("web_mode", "offline")
        models = self.models()
        models.words.setText("m")
        models.search_now()
        self.assertEqual(self.searched, [])
        self.assertFalse(models.go.isEnabled())

    def test_errors_are_said(self):
        def fail(asked, sort="downloads"):
            raise DownloadError("rate")

        models = self.models(search=fail)
        self.run_search(models)
        self.assertEqual(self.page.told, models.t("local_error_rate"))
        self.assertTrue(models.go.isEnabled())

    def test_leaving_during_a_search_neither_waits_nor_breaks(self):
        going = threading.Event()

        def slow(asked, sort="downloads"):
            going.wait(5)
            return []

        models = self.models(search=slow)
        models.words.setText("m")
        models.go.click()
        self.assertIsNotNone(models.job.worker)
        started = monotonic()
        self.main.settings_page = None
        shiboken6.delete(self.page)
        self.assertLess(monotonic() - started, 1)
        going.set()
        for worker in self.main.findChildren(InstallWorker):
            worker.wait()
        QApplication.processEvents()  # The answer comes to a page that is gone

    def test_file_names_are_cut_to_what_tells_them_apart(self):
        self.assertEqual(
            short_names(["a-4b-Q4_K_M.gguf", "a-4b-Q4_K_S.gguf", "a-4b-Q8_0.gguf"]),
            ["Q4_K_M", "Q4_K_S", "Q8_0"],
        )
        self.assertEqual(short_names(["a-4b-Q4_K_M.gguf"]), ["a-4b-Q4_K_M"])
        self.assertEqual(short_names(["one.gguf", "two.gguf"]), ["one", "two"])


class EngineTests(Base):
    def exe(self, build):
        folder = self.library.folder / "engine" / f"{build}-vulkan"
        folder.mkdir(parents=True)
        (folder / "llama-server.exe").write_bytes(b"MZ")

    def speed(self, newest="b99999"):
        self.installed = []
        engine = Engine(newest, "vulkan", "MIT", remote("e.zip", 40_000_000))

        def install(library, found, **options):
            self.installed.append(found.build)
            self.exe(found.build)
            library.use_build(found.build)

        self.page = setup_ui.Page(self.main, self.library)
        speed = self.page.speed
        speed.latest, speed.installer = lambda catalog: engine, install
        return speed

    def look(self, speed):
        speed.check.click()
        self.finish(speed.checking)
        self.finish(self.main.downloads)

    def test_update_asks_then_switches(self):
        self.exe("b12774")
        speed = self.speed()
        self.look(speed)
        self.assertIn("b99999", self.main.asked[0])
        self.assertEqual(self.installed, ["b99999"])
        self.assertEqual(speed.current(), "b99999")
        self.assertEqual(speed.builds.currentData(), "b99999")
        self.assertEqual(self.page.told, self.page.t("engine_switched", build="b99999"))

    def test_roll_back(self):
        self.exe("b12774")
        self.exe("b99999")
        self.library.use_build("b99999")
        speed = self.speed()
        speed.builds.setCurrentIndex(speed.builds.findData("b12774"))
        speed.builds.activated.emit(speed.builds.currentIndex())
        self.assertEqual(speed.current(), "b12774")
        self.assertEqual(self.installed, [])
        with patch.object(self.library, "use_build", side_effect=OSError):
            speed.builds.setCurrentIndex(speed.builds.findData("b99999"))
            speed.builds.activated.emit(speed.builds.currentIndex())
        self.assertEqual(self.page.told, self.page.t("local_error_space"))
        self.assertEqual(speed.builds.currentData(), "b12774")  # What is really used

    def test_saying_no_keeps_the_old_one(self):
        self.exe("b12774")
        self.main.answer = False
        speed = self.speed()
        self.look(speed)
        self.assertEqual(self.installed, [])
        self.assertEqual(speed.current(), "b12774")
        self.assertEqual(speed.builds.currentData(), "b12774")

    def test_already_newest(self):
        self.exe("b12774")
        speed = self.speed("b12774")
        self.look(speed)
        self.assertEqual(self.main.asked, [])
        self.assertIn("b12774", self.page.told)

    def test_a_newer_engine_waits_for_another_download(self):
        self.exe("b12774")
        speed = self.speed()
        engine, release, asked = speed.latest(None), threading.Event(), threading.Event()
        speed.latest = lambda catalog: asked.wait(5) and engine
        speed.check.click()
        self.main.downloads.engine(lambda progress, cancelled: release.wait(5) and "b1")
        asked.set()
        self.finish(speed.checking)
        self.assertEqual(self.main.asked, [])
        self.assertEqual(self.page.told, self.page.t("local_busy"))
        release.set()
        self.finish(self.main.downloads)

    def test_offline_cannot_check(self):
        self.store.set_preference("web_mode", "offline")
        self.assertFalse(self.speed().check.isEnabled())


if __name__ == "__main__":
    unittest.main()
