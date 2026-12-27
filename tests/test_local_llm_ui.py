"""The models on this PC and their downloads, as cards of the settings page."""

import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import shiboken6
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QScrollArea, QWidget

from fairy.appearance import DARK
from fairy.core import Failure, FairyError, Profile, Provider
from fairy.local_llm import Stats
from fairy.local_task import Downloads
from fairy.model_files import DownloadError, Installed, Library, load_catalog
from fairy.models_page import Models
from fairy.speed_page import Speed
from fairy.storage import Storage
from fairy.strings import Strings
from fairy.widgets import section_card
from fairy.window import MainWindow

FOLDER = "fairy.models_page.QFileDialog.getExistingDirectory"
FILE = "fairy.models_page.QFileDialog.getOpenFileName"


class Main(QWidget):
    """The parts of the main window that the model page works with."""

    motion_enabled = False
    answering = MainWindow.answering
    use_local_model = MainWindow.use_local_model

    def __init__(self, store):
        super().__init__()
        self.store, self.t, self.colors = store, Strings("th"), DARK
        self.answer, self.asked, self.notices = True, [], []
        self.worker = self.deck_worker = self.settings_page = None
        self.phone = SimpleNamespace(busy=False)
        self.island = SimpleNamespace(say_notice=self.notices.append)
        self.status = QLabel(self)
        self.downloads = Downloads(self)

    @property
    def profile(self):
        return self.store.profile(self.store.preference("provider") or Provider.LM_STUDIO)

    def confirm(self, title, body, proceed):
        self.asked.append(body)
        return self.answer

    def apply_settings(self):
        pass


class Engine:
    """Nothing is started: what a loaded model did is made up."""

    def __init__(self, stats=None):
        self.now, self.closed, self.loaded = stats, 0, ""

    def stats(self):
        return self.now

    def running(self, name):
        return self.now is not None and name == self.loaded

    def card_memory(self):
        return 4 << 30

    def close(self):
        self.closed += 1
        self.now = None


class Page(QWidget):
    """Stands in for the settings page: it holds the cards of the local models."""

    def __init__(self, main, library, engine=None):
        super().__init__(main)
        self.host, self.t, self.store, self.colors = main, main.t, main.store, main.colors
        self.cards, self.told, self.place, self.count = {}, "", "", None
        self.scroll = QScrollArea(self)
        self.engine = engine or Engine()
        self.engine.library = library
        main.settings_page = self
        self.models = Models(self, self.section, self.engine)
        self.speed = Speed(self, self.section, self.engine)

    def section(self, key):
        card, _, rows = section_card("")
        card.setParent(self)
        self.cards[key] = card
        return rows.form

    def tell(self, text="", tone="muted"):
        self.told = text

    def say(self, error):
        self.tell(self.t.error(error.code))

    def show_section(self, name):
        self.place = name

    def name_tab(self, tab, count):
        self.count = count

    def model_in_use(self, provider):
        self.models.refresh()


class Installer:
    def __init__(self, fail=None, wait=False):
        self.fail, self.wait = fail, wait
        self.calls = []
        self.release = threading.Event()

    def __call__(self, library, catalog, vision, progress=None, cancelled=None, **options):
        self.calls.append((vision, options))
        while self.wait and not self.release.wait(0.01):
            if cancelled():
                raise DownloadError("cancelled")
        if self.fail:
            raise self.fail
        progress(catalog.engine.file.bytes, catalog.engine.file.bytes)
        return Installed("local-one", Path("one.gguf"), None, True)


def rows(listed):
    """The rows of a list on the page, from the top."""
    role = listed.form.ItemRole.SpanningRole
    return [listed.form.itemAt(n, role).widget() for n in range(listed.form.rowCount())]


def words(row):
    return " ".join(item.text() for item in row.findChildren(QLabel)).replace("\u200b", "")


def buttons_of(row):
    return row.findChildren(QPushButton)


def buttons(row):
    return {item.text(): item for item in buttons_of(row)}


def tabbed(first, last):
    """The buttons the Tab key comes by after one control, up to another."""
    item, passed = first, []
    while item is not last:
        item = item.nextInFocusChain()
        if isinstance(item, QPushButton):
            passed.append(item)
    return passed


class LocalSetupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = Storage(self.folder / "fairy.sqlite3")
        self.addCleanup(self.store.close)
        self.main = Main(self.store)
        # Destroy widgets here: garbage collection on another thread would hang Qt.
        self.addCleanup(shiboken6.delete, self.main)
        self.addCleanup(self.main.downloads.close)
        self.library = Library(self.folder / "Fairy AI")

    def page(self, installer=None):
        self.installer = installer or Installer()
        page = Page(self.main, self.library)
        page.models.starter = self.installer
        return page

    def finish(self, job, tries=300):
        for _ in range(tries):
            if job.worker is None:
                return
            time.sleep(0.005)  # qWait keeps Python's lock, so the job's thread hardly ran
            QTest.qWait(10)
        self.fail("the job did not finish")

    def engine_ready(self):
        engine = load_catalog().engine
        exe = self.library.engine_dir(engine) / "llama-server.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MZ")

    def own(self, name="mine.gguf"):
        path = self.folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"GGUF")
        return path

    def provider(self):
        return self.store.preference("provider")

    def recommended(self, page):
        """Open what stands under the model Fairy is made for."""
        buttons(rows(page.models.results)[0])[page.t("search_install")].click()

    def test_opening_and_leaving_downloads_nothing(self):
        page = self.page()
        self.assertEqual(self.installer.calls, [])
        self.assertIsNone(page.models.job.worker)
        self.assertEqual(self.provider(), "")

    def test_total_shows_before_download(self):
        page = self.page()
        self.assertIn("3.39 GB", words(rows(page.models.results)[0]))
        self.recommended(page)
        self.assertIn("3.39 GB", page.models.get.text())
        self.assertFalse(page.models.eyes.isChecked())
        page.models.eyes.setChecked(True)
        self.assertIn("4.38 GB", page.models.get.text())
        self.assertIn(str(self.library.folder), page.models.where.text().replace("\u200b", ""))
        self.main.answer = False
        page.models.get.click()
        for part in ("4.38 GB", "Apache-2.0", "huggingface.co", str(self.library.folder)):
            self.assertIn(part, self.main.asked[0])
        self.assertEqual(self.installer.calls, [])  # The answer was no

    def test_choosing_a_folder_changes_where_files_go(self):
        page = self.page()
        chosen = self.folder / "models drive"
        with patch(FOLDER, return_value=str(chosen)):
            page.models.choose_folder()
        self.assertEqual(self.library.folder, chosen.resolve())
        self.assertIn(str(chosen.resolve()), page.models.where.text().replace("\u200b", ""))
        self.assertEqual(self.installer.calls, [])

    def test_a_folder_that_cannot_be_written_is_refused(self):
        page = self.page()
        blocker = self.folder / "a file"
        blocker.write_bytes(b"x")
        with patch(FOLDER, return_value=str(blocker)):
            page.models.choose_folder()
        self.assertEqual(page.told, page.t("local_folder_denied"))
        self.assertEqual(self.library.folder, self.library.root)

    def scan(self, page, folder):
        with patch(FOLDER, side_effect=[str(folder), ""]):
            page.models.folder_models.click()

    def test_a_folder_of_models_is_listed_and_the_user_picks_one(self):
        self.engine_ready()
        for name in ("a-Q4_0.gguf", "b-Q4_0.gguf", "b-mmproj.gguf"):
            self.own(f"my ai/{name}")
        page = self.page()
        self.scan(page, self.folder / "my ai")
        self.assertEqual([m.name for m in self.library.models()], ["a-Q4_0", "b-Q4_0"])
        self.assertEqual(self.library.find("b-Q4_0").mmproj.name, "b-mmproj.gguf")
        self.assertEqual(page.count, 2)
        self.assertEqual(page.told, page.t("models_added", count=2))
        self.assertEqual(self.provider(), "")  # Which one is the user's to say
        buttons(rows(page.models.mine)[1])[page.t("models_use")].click()
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "b-Q4_0")
        self.assertEqual(self.installer.calls, [])  # Everything it needs is here

    def test_an_empty_folder_says_so(self):
        page = self.page()
        self.scan(page, self.folder)
        self.assertEqual(page.told, page.t("local_scan_none"))
        self.assertEqual(self.installer.calls, [])

    def test_first_time_offers_clear_ways(self):
        page = self.page()
        self.assertFalse(page.models.empty.isHidden())
        self.assertTrue(page.models.mine.isHidden())
        page.models.recommend.click()
        self.assertEqual(page.place, "find")
        self.assertEqual(self.installer.calls, [])

    def test_with_models_the_list_shows_and_one_press_uses_one(self):
        self.engine_ready()
        self.library.add_existing(self.own())
        page = self.page()
        self.assertTrue(page.models.recommend.isHidden())
        self.assertFalse(page.models.mine.isHidden())
        buttons(rows(page.models.mine)[0])[page.t("models_use")].click()
        self.assertEqual(self.provider(), Provider.FAIRY)
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "mine")
        row = rows(page.models.mine)[0]
        self.assertIn(page.t("models_using"), words(row))
        self.assertIn(page.t("models_waiting"), words(row))
        self.assertNotIn(page.t("models_use"), buttons(row))

    def test_a_row_says_ready_only_when_its_own_model_is_loaded(self):
        self.engine_ready()
        self.library.add_existing(self.own())
        self.main.use_local_model("mine")
        engine = Engine(Stats("Vulkan0", 1.0, None, None, 20.0))
        models = Page(self.main, self.library, engine).models
        ready = models.t("models_loaded", device="Vulkan0")
        engine.loaded = "another"  # The one that works the screen
        models.tick()
        self.assertNotIn(ready, words(rows(models.mine)[0]))
        engine.loaded = "mine"
        models.tick()
        self.assertIn(ready, words(rows(models.mine)[0]))

    def test_the_keyboard_goes_down_the_page(self):
        for name in ("one.gguf", "two.gguf"):
            self.library.add_existing(self.own(name))
        models = self.page().models
        listed = [item for row in rows(models.mine) for item in buttons_of(row)]
        self.assertEqual(len(listed), 4)
        self.assertEqual(
            tabbed(models.recommend, models.own), [*listed, models.folder_models, models.own]
        )
        self.recommended(self.main.settings_page)  # Opens under its own row
        found = [item for row in rows(models.results) for item in buttons_of(row)]
        self.assertEqual(found[-1], models.get)
        self.assertEqual(
            tabbed(models.quick["new"], models.change), [*found, models.more, models.change]
        )

    def test_using_a_model_without_an_engine_asks_for_the_engine_only(self):
        path = self.library.add_existing(self.own()).path
        page = self.page()
        buttons(rows(page.models.mine)[0])[page.t("models_use")].click()
        self.finish(self.main.downloads)
        self.assertIn("39", self.main.asked[0])
        self.assertEqual(self.installer.calls, [(False, {"existing": path, "mmproj": None})])

    def test_offline_mode_disables_download(self):
        self.store.set_preference("web_mode", "offline")
        page = self.page()
        self.recommended(page)
        self.assertFalse(page.models.get.isEnabled())
        self.assertEqual(page.models.sent.text(), page.t("local_offline"))
        with patch(FILE, side_effect=[(str(self.own()), ""), ("", "")]):
            page.models.own.click()
        self.assertEqual(self.installer.calls, [])  # The engine is still missing
        self.assertEqual(page.told, page.t("local_offline"))

    def test_offline_with_an_engine_can_use_own_file(self):
        self.store.set_preference("web_mode", "offline")
        self.engine_ready()
        page = self.page()
        with patch(FILE, side_effect=[(str(self.own()), ""), ("", "")]):
            page.models.own.click()
        self.assertEqual(self.installer.calls, [])
        self.assertEqual(self.provider(), Provider.FAIRY)
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "mine")

    def test_own_file_asks_before_fetching_the_engine(self):
        self.main.answer = False
        page = self.page()
        with patch(FILE, side_effect=[(str(self.own()), ""), ("", "")]):
            page.models.own.click()
        self.assertIn("39", self.main.asked[0])
        self.assertEqual(self.installer.calls, [])

    def test_a_file_that_is_no_model_is_refused(self):
        page, path = self.page(), self.folder / "notes.gguf"
        path.write_bytes(b"text")
        with patch(FILE, side_effect=[(str(path), ""), ("", "")]):
            page.models.own.click()
        self.assertEqual(page.told, page.t("local_error_file"))
        self.assertEqual(self.library.models(), [])

    def test_success_selects_the_fairy_provider(self):
        page = self.page()
        self.recommended(page)
        page.models.get.click()
        self.assertFalse(page.models.loading.isHidden())
        self.finish(self.main.downloads)
        self.assertTrue(page.models.loading.isHidden())
        self.assertEqual(self.provider(), Provider.FAIRY)
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "local-one")

    def test_failure_keeps_the_old_provider(self):
        for failure, key in (
            (DownloadError("hash"), "local_error_hash"),
            (ValueError("not gguf"), "local_error_file"),
            (RuntimeError("boom"), "local_error_unknown"),
        ):
            page = self.page(Installer(fail=failure))
            with patch("fairy.local_task.errorlog.note"):
                self.recommended(page)
                page.models.get.click()
                self.finish(self.main.downloads)
            self.assertEqual(page.told, page.t(key))
            self.assertEqual(self.provider(), "")
            self.recommended(page)  # It can be tried again
            self.assertTrue(page.models.get.isEnabled())

    def test_cancel_stops_the_download_and_keeps_the_page(self):
        page = self.page(Installer(wait=True))
        self.recommended(page)
        page.models.get.click()
        self.assertFalse(page.models.own.isEnabled())
        page.models.stop.click()
        self.finish(self.main.downloads)
        self.assertTrue(page.models.own.isEnabled())
        self.assertEqual(page.told, page.t("local_error_cancelled"))
        self.assertEqual(self.provider(), "")

    def test_leaving_the_page_lets_the_download_go_on(self):
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:9/v1", "tiny"), "th", "dark"
        )
        page = self.page(Installer(wait=True))
        self.recommended(page)
        page.models.get.click()
        self.main.settings_page = None
        shiboken6.delete(page)
        self.installer.release.set()
        self.finish(self.main.downloads)
        told = self.main.t("local_installed", name="local-one")
        self.assertEqual((self.main.notices, self.main.status.text()), ([told], told))
        self.assertEqual(self.provider(), Provider.LM_STUDIO)  # Not changed behind the user's back

    def test_the_first_model_is_used_even_when_the_page_was_left(self):
        page = self.page(Installer(wait=True))
        self.recommended(page)
        page.models.get.click()
        self.main.settings_page = None
        self.installer.release.set()
        self.finish(self.main.downloads)
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "local-one")

    def test_a_model_that_arrives_during_an_answer_waits_to_be_chosen(self):
        page = self.page(Installer(wait=True))
        self.recommended(page)
        page.models.get.click()
        self.main.worker = object()
        self.installer.release.set()
        self.finish(self.main.downloads)
        self.assertEqual(self.provider(), "")
        self.assertEqual(page.told, page.t("local_installed", name="local-one"))

    def test_a_download_does_not_take_over_the_chat(self):
        """Only a model that was here already, or the first one, is meant for the chat when it is asked for."""
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:9/v1", "tiny"), "th", "dark"
        )
        page = self.page()
        self.recommended(page)
        page.models.get.click()
        self.finish(self.main.downloads)
        self.assertEqual(self.provider(), Provider.LM_STUDIO)
        self.assertEqual(page.told, page.t("local_installed", name="local-one"))
        own = self.library.add_existing(self.own())  # "Use this one": only the engine was missing
        with patch("fairy.local_task.shared", return_value=SimpleNamespace(library=self.library)):
            self.main.downloads.model(lambda progress, cancelled: own)
        self.finish(self.main.downloads)
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "mine")
        self.assertEqual(self.provider(), Provider.FAIRY)

    def test_a_download_is_used_when_the_file_of_the_chat_model_is_gone(self):
        self.main.use_local_model("deleted")
        page = self.page()
        self.recommended(page)
        page.models.get.click()
        self.finish(self.main.downloads)
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "local-one")

    def test_a_model_made_for_the_screen_never_becomes_the_chat_model(self):
        page = self.page()
        holo = Installed("Holo-3.1-4B.Q5_K_S", Path("holo.gguf"), Path("eyes.gguf"), True)
        self.main.downloads.model(lambda progress, cancelled: holo)
        self.finish(self.main.downloads)
        self.assertEqual(self.provider(), "")
        self.assertEqual(page.told, page.t("local_installed_control", name=holo.name))

    def test_a_model_that_cannot_be_taken_into_use_is_told(self):
        page = self.page()
        self.recommended(page)
        with patch.object(self.store, "save_settings", side_effect=FairyError(Failure.STORAGE)):
            page.models.get.click()
            self.finish(self.main.downloads)
        self.assertEqual(page.told, page.t.error(Failure.STORAGE))

    def test_the_window_hears_of_the_bytes_a_few_times_a_second(self):
        heard, downloads = [], self.main.downloads

        def arrive(progress, cancelled):
            for got in range(1, 3001):
                progress(got, 3000)

        downloads.changed.connect(lambda: heard.append(downloads.got))
        downloads.start(arrive, lambda _: None, self.fail)
        self.finish(downloads)
        self.assertLess(len(heard), 100)
        self.assertEqual(max(heard), 3000)  # The last one always arrives

    def test_closing_fairy_during_a_download_stops_it(self):
        page = self.page(Installer(wait=True))
        self.recommended(page)
        page.models.get.click()
        self.main.downloads.close()
        QTest.qWait(30)
        self.assertEqual(self.provider(), "")
        self.assertEqual((page.told, self.main.notices), (page.t("settings_live"), []))

    def test_every_download_error_has_words(self):
        for code in ("space", "host", "size", "hash", "network", "cancelled", "archive"):
            self.assertNotEqual(Strings("th")("local_error_" + code), "")


if __name__ == "__main__":
    unittest.main()
