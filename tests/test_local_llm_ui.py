import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import shiboken6
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from fairy.appearance import DARK
from fairy.core import Provider
from fairy.local_llm_ui import LocalSetupDialog
from fairy.model_files import DownloadError, Installed, Library, load_catalog
from fairy.storage import Storage
from fairy.strings import Strings


class Main(QWidget):
    motion_enabled = False

    def __init__(self, store):
        super().__init__()
        self.store, self.t, self.colors = store, Strings("th"), DARK
        self.answer, self.asked = True, []

    def confirm(self, title, body, proceed):
        self.asked.append(body)
        return self.answer


class Installer:
    def __init__(self, fail=None, wait=False):
        self.fail, self.wait = fail, wait
        self.calls = []
        self.release = threading.Event()

    def __call__(self, library, catalog, vision, progress=None, cancelled=None, **options):
        self.calls.append((vision, options))
        if self.wait:
            while not cancelled():
                self.release.wait(0.01)
            raise DownloadError("cancelled")
        if self.fail:
            raise self.fail
        progress(catalog.engine.file.bytes, catalog.engine.file.bytes)
        return Installed("local-one", Path("one.gguf"), None, True)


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
        self.library = Library(self.folder / "Fairy AI")

    def dialog(self, installer=None):
        self.installer = installer or Installer()
        dialog = LocalSetupDialog(self.main, self.library, self.installer)
        self.addCleanup(dialog.close)
        return dialog

    def finish(self, dialog):
        for _ in range(300):
            if dialog.worker is None:
                return
            QTest.qWait(10)
        self.fail("the install did not finish")

    def engine_ready(self):
        engine = load_catalog().engine
        exe = self.library.engine_dir(engine) / "llama-server.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MZ")

    def provider(self):
        return self.store.preference("provider")

    def test_opening_and_closing_downloads_nothing(self):
        dialog = self.dialog()
        dialog.reject()
        self.assertEqual(self.installer.calls, [])
        self.assertEqual(self.provider(), "")

    def test_total_shows_before_download(self):
        dialog = self.dialog()
        self.assertIn("3.39 GB", dialog.total.text())
        self.assertFalse(dialog.vision.isChecked())
        dialog.vision.setChecked(True)
        self.assertIn("4.38 GB", dialog.total.text())
        self.assertIn("Apache-2.0", dialog.files.text())
        self.assertIn(str(self.library.root), dialog.place.text())

    def pick_folder(self, dialog, chosen):
        picker = "fairy.local_llm_ui.QFileDialog.getExistingDirectory"
        with patch(picker, return_value=str(chosen)):
            dialog.change.click()

    def test_choosing_a_folder_changes_where_files_go(self):
        dialog = self.dialog()
        chosen = self.folder / "models drive"
        self.pick_folder(dialog, chosen)
        self.assertEqual(self.library.folder, chosen.resolve())
        self.assertIn(str(chosen.resolve()), dialog.place.text())
        self.assertEqual(self.installer.calls, [])

    def test_a_folder_that_cannot_be_written_is_refused(self):
        dialog = self.dialog()
        blocker = self.folder / "a file"
        blocker.write_bytes(b"x")
        self.pick_folder(dialog, blocker)
        self.assertEqual(dialog.status.text(), dialog.t("local_folder_denied"))
        self.assertEqual(self.library.folder, self.library.root)

    def scan(self, dialog, folder, item=None):
        picker = "fairy.local_llm_ui.QFileDialog.getExistingDirectory"
        chooser = "fairy.local_llm_ui.QInputDialog.getItem"

        def pick(*args):
            return args[3][item], True

        with patch(picker, side_effect=[str(folder), ""]), patch(chooser, side_effect=pick):
            dialog.folder_models.click()

    def test_a_folder_of_models_is_registered_and_the_chosen_one_used(self):
        self.engine_ready()
        models = self.folder / "my ai"
        models.mkdir()
        for name in ("a-Q4_0.gguf", "b-Q4_0.gguf", "b-mmproj.gguf"):
            (models / name).write_bytes(b"GGUF")
        dialog = self.dialog()
        self.scan(dialog, models, item=1)
        self.finish(dialog)
        options = self.installer.calls[0][1]
        self.assertEqual(options["existing"].name, "b-Q4_0.gguf")
        self.assertEqual(options["mmproj"].name, "b-mmproj.gguf")
        self.assertEqual([m.name for m in self.library.models()], ["a-Q4_0"])

    def test_an_empty_folder_says_so(self):
        dialog = self.dialog()
        self.scan(dialog, self.folder)
        self.assertEqual(dialog.status.text(), dialog.t("local_scan_none"))
        self.assertEqual(self.installer.calls, [])

    def test_first_time_offers_two_clear_ways(self):
        dialog = self.dialog()
        self.assertEqual([dialog.tabs.tabText(i) for i in range(3)][0], dialog.t("local_tab_mine"))
        self.assertFalse(dialog.recommend.isHidden())
        self.assertTrue(dialog.models_page.isHidden())
        dialog.recommend.click()
        self.assertEqual(dialog.tabs.currentIndex(), 1)
        self.assertEqual(self.installer.calls, [])

    def test_with_models_the_list_shows_and_using_one_closes(self):
        path = self.folder / "mine.gguf"
        path.write_bytes(b"GGUF")
        self.library.add_existing(path)
        dialog = self.dialog()
        self.assertTrue(dialog.recommend.isHidden())
        dialog.models_page.list.setCurrentRow(0)
        dialog.models_page.use.click()
        self.assertEqual(dialog.result(), 1)
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "mine")

    def test_escape_on_a_page_closes_the_whole_window(self):
        dialog = self.dialog()
        dialog.show()
        dialog.search_page.reject()
        self.assertFalse(dialog.isVisible())

    def test_saying_no_to_the_recommended_download(self):
        self.main.answer = False
        dialog = self.dialog()
        dialog.get.click()
        self.assertIn("3.39 GB", self.main.asked[0])
        self.assertEqual(self.installer.calls, [])

    def test_offline_mode_disables_download(self):
        self.store.set_preference("web_mode", "offline")
        dialog = self.dialog()
        self.assertFalse(dialog.get.isEnabled())
        self.assertIn(dialog.t("local_offline"), dialog.status.text())
        with patch("fairy.local_llm_ui.QFileDialog.getOpenFileName", return_value=("m.gguf", "")):
            dialog.own.click()
        self.assertEqual(self.installer.calls, [])  # The engine is still missing

    def test_offline_with_an_engine_can_use_own_file(self):
        self.store.set_preference("web_mode", "offline")
        self.engine_ready()
        dialog = self.dialog()
        picks = [("m.gguf", ""), ("", "")]
        with patch("fairy.local_llm_ui.QFileDialog.getOpenFileName", side_effect=picks):
            dialog.own.click()
        self.finish(dialog)
        vision, options = self.installer.calls[0]
        self.assertEqual((options["existing"], options["mmproj"]), (Path("m.gguf"), None))
        self.assertEqual(self.provider(), Provider.FAIRY)

    def test_own_file_asks_before_fetching_the_engine(self):
        self.main.answer = False
        dialog = self.dialog()
        picks = [("m.gguf", ""), ("", "")]
        with patch("fairy.local_llm_ui.QFileDialog.getOpenFileName", side_effect=picks):
            dialog.own.click()
        self.assertIn("39", self.main.asked[0])
        self.assertEqual(self.installer.calls, [])

    def test_success_selects_the_fairy_provider(self):
        dialog = self.dialog()
        dialog.get.click()
        self.finish(dialog)
        self.assertEqual(dialog.result(), 1)
        self.assertEqual(self.provider(), Provider.FAIRY)
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "local-one")

    def test_failure_keeps_the_old_provider(self):
        for failure, key in (
            (DownloadError("hash"), "local_error_hash"),
            (ValueError("not gguf"), "local_error_file"),
            (RuntimeError("boom"), "local_error_unknown"),
        ):
            dialog = self.dialog(Installer(fail=failure))
            dialog.get.click()
            self.finish(dialog)
            self.assertEqual(dialog.status.text(), dialog.t(key))
            self.assertEqual(self.provider(), "")
            self.assertTrue(dialog.get.isEnabled())

    def test_cancel_stops_the_download_and_keeps_the_dialog(self):
        dialog = self.dialog(Installer(wait=True))
        dialog.get.click()
        self.assertFalse(dialog.own.isEnabled())
        dialog.stop.click()
        self.finish(dialog)
        self.assertEqual(dialog.status.text(), dialog.t("local_error_cancelled"))
        self.assertEqual(self.provider(), "")

    def test_closing_during_a_download_stops_it(self):
        dialog = self.dialog(Installer(wait=True))
        dialog.get.click()
        dialog.reject()
        self.assertIsNone(dialog.worker)
        QTest.qWait(30)
        self.assertEqual(self.provider(), "")

    def test_every_download_error_has_words(self):
        for code in ("space", "host", "size", "hash", "network", "cancelled", "archive"):
            self.assertNotEqual(Strings("th")("local_error_" + code), "")


if __name__ == "__main__":
    unittest.main()
