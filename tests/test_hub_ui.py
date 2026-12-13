import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.core import Provider
from fairy.hub import Choice, Repo, RepoFiles
from fairy.local_engine_ui import EngineDialog
from fairy.local_search_ui import SearchDialog
from fairy.model_files import DownloadError, Engine, Installed, RemoteFile
from tests import test_local_llm_ui as setup_ui


def remote(name, size):
    return RemoteFile(name, f"https://huggingface.co/{name}", size, "a" * 64)


FILES = RepoFiles(
    "org/m",
    "b" * 40,
    "apache-2.0",
    False,
    [Choice("m-Q4.gguf", (remote("m-Q4.gguf", 2_000_000_000),))],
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

    def finish(self, dialog):
        for _ in range(300):
            if dialog.worker is None:
                return
            QTest.qWait(10)
        self.fail("the job did not finish")


class SearchDialogTests(Base):
    def dialog(self, repos=None, installer=None, search=None):
        self.searched, self.installs, self.sorts = [], [], []

        def find(words, sort="downloads"):
            self.searched.append(words)
            self.sorts.append(sort)
            return repos if repos is not None else [Repo("org/m", 10, 1, False, "apache-2.0")]

        def install(*args, **options):
            self.installs.append(args)
            return Installed("m-Q4", self.folder / "m.gguf", None, True)

        dialog = SearchDialog(
            self.main,
            self.library,
            search=search or find,
            files=lambda repo: FILES,
            installer=installer or install,
            card_memory=lambda: 4 << 30,
        )
        self.addCleanup(dialog.close)
        return dialog

    def run_search(self, dialog, words="m"):
        dialog.words.setText(words)
        dialog.go.click()
        self.finish(dialog)

    def test_opening_sends_nothing(self):
        dialog = self.dialog()
        self.assertEqual(self.searched, [])
        self.assertFalse(dialog.get.isEnabled())

    def test_search_choose_confirm_install(self):
        dialog = self.dialog()
        self.run_search(dialog)
        dialog.repo_list.setCurrentRow(0)
        self.finish(dialog)
        self.assertIn("2.00 GB", dialog.file_list.item(0).text())
        self.assertIn("500.0 MB", dialog.vision.text())
        dialog.file_list.setCurrentRow(0)
        dialog.vision.setChecked(True)
        dialog.get.click()
        self.finish(dialog)
        body = self.main.asked[0]
        for part in ("org/m", "m-Q4.gguf", "mmproj-small.gguf", "apache-2.0", "huggingface.co"):
            self.assertIn(part, body)
        self.assertEqual(self.installs[0][5].name, "mmproj-small.gguf")
        self.assertEqual(self.store.profile(Provider.FAIRY).model, "m-Q4")
        self.assertEqual(dialog.result(), 1)

    def test_the_order_is_chosen_and_the_newest_can_be_browsed_without_words(self):
        dialog = self.dialog()
        self.assertEqual(dialog.order.count(), 4)
        self.run_search(dialog)
        self.assertEqual(self.sorts, ["downloads"])
        dialog.order.setCurrentIndex(dialog.order.findData("lastModified"))
        dialog.words.setText("")
        dialog.go.click()
        self.finish(dialog)
        self.assertEqual(self.sorts, ["downloads", "lastModified"])
        self.assertEqual(self.searched[-1], "")

    def test_without_words_the_popular_order_searches_nothing(self):
        dialog = self.dialog()
        dialog.words.setText("")
        dialog.go.click()
        self.assertEqual(self.searched, [])

    def test_the_update_date_is_shown(self):
        dialog = self.dialog([Repo("org/m", 10, 1, False, "mit", "2026-12-10")])
        self.run_search(dialog)
        self.assertIn("2026-12-10", dialog.repo_list.item(0).text())

    def test_the_download_folder_is_shown_and_can_be_changed(self):
        dialog = self.dialog()
        self.assertIn(str(self.library.folder), dialog.where.text())
        target = self.folder / "big-disk"
        with patch("fairy.local_search_ui.QFileDialog.getExistingDirectory", return_value=str(target)):
            dialog.change_folder.click()
        self.assertEqual(self.library.folder, target.resolve())
        self.assertIn(str(target.resolve()), dialog.where.text())
        with patch("fairy.local_search_ui.QFileDialog.getExistingDirectory", return_value=""):
            dialog.change_folder.click()
        self.assertEqual(self.library.folder, target.resolve())

    def test_a_folder_that_cannot_be_written_keeps_the_old_one(self):
        dialog = self.dialog()
        before = self.library.folder
        with (
            patch("fairy.local_search_ui.QFileDialog.getExistingDirectory", return_value=str(self.folder / "x")),
            patch.object(self.library, "set_folder", side_effect=OSError),
        ):
            dialog.change_folder.click()
        self.assertEqual(self.library.folder, before)
        self.assertTrue(dialog.status.text())

    def test_saying_no_downloads_nothing(self):
        self.main.answer = False
        dialog = self.dialog()
        self.run_search(dialog)
        dialog.repo_list.setCurrentRow(0)
        self.finish(dialog)
        dialog.file_list.setCurrentRow(0)
        dialog.get.click()
        self.assertEqual(self.installs, [])

    def test_a_quick_button_searches_and_the_suggested_file_is_chosen(self):
        dialog = self.dialog([Repo("bartowski/Qwen2.5-Coder-7B-Instruct-GGUF", 10, 1, False, "apache-2.0")])
        dialog.quick["qwen"].click()
        self.finish(dialog)
        self.assertEqual(self.searched, ["qwen"])
        line = dialog.repo_list.item(0).text()
        for part in ("Qwen2.5 Coder 7B Instruct", "Qwen (Alibaba)", "7B", "bartowski"):
            self.assertIn(part, line)
        dialog.repo_list.setCurrentRow(0)
        self.finish(dialog)
        self.assertEqual(dialog.file_list.currentRow(), 0)
        self.assertIn(dialog.t("search_best"), dialog.file_list.item(0).text())
        self.assertTrue(dialog.get.isEnabled())

    def test_a_drive_can_be_picked_from_the_list(self):
        dialog = self.dialog()
        with patch.object(self.library, "set_folder") as chosen:
            dialog.drive.addItem("x", str(self.folder))
            dialog.drive.activated.emit(dialog.drive.count() - 1)
        chosen.assert_called_once_with(self.folder / "Fairy Models")

    def test_gated_models_cannot_be_installed(self):
        dialog = self.dialog([Repo("org/locked", 1, 1, True, "")])
        self.run_search(dialog)
        dialog.repo_list.setCurrentRow(0)
        self.assertIsNone(dialog.worker)
        self.assertFalse(dialog.get.isEnabled())

    def test_offline_searches_nothing(self):
        self.store.set_preference("web_mode", "offline")
        dialog = self.dialog()
        dialog.words.setText("m")
        dialog.search_now()
        self.assertEqual(self.searched, [])
        self.assertFalse(dialog.go.isEnabled())

    def test_errors_are_said(self):
        def fail(words, sort="downloads"):
            raise DownloadError("rate")

        dialog = self.dialog(search=fail)
        self.run_search(dialog)
        self.assertEqual(dialog.status.text(), dialog.t("local_error_rate"))
        self.assertTrue(dialog.go.isEnabled())


class EngineDialogTests(Base):
    def exe(self, build):
        folder = self.library.folder / "engine" / f"{build}-vulkan"
        folder.mkdir(parents=True)
        (folder / "llama-server.exe").write_bytes(b"MZ")

    def dialog(self, newest="b99999"):
        self.closed, self.installed = [], []
        engine = Engine(newest, "vulkan", "MIT", remote("e.zip", 40_000_000))

        def install(library, found, **options):
            self.installed.append(found.build)
            self.exe(found.build)
            library.use_build(found.build)

        dialog = EngineDialog(
            self.main,
            self.library,
            latest=lambda catalog: engine,
            installer=install,
            engine=SimpleNamespace(close=lambda: self.closed.append(True)),
        )
        self.addCleanup(dialog.close)
        return dialog

    def test_update_asks_then_switches(self):
        self.exe("b12774")
        dialog = self.dialog()
        dialog.check.click()
        self.finish(dialog)
        self.finish(dialog)
        self.assertIn("b99999", self.main.asked[0])
        self.assertEqual(self.installed, ["b99999"])
        self.assertEqual(dialog.current(), "b99999")
        self.assertTrue(self.closed)

    def test_roll_back(self):
        self.exe("b12774")
        self.exe("b99999")
        self.library.use_build("b99999")
        dialog = self.dialog()
        dialog.builds.setCurrentIndex(dialog.builds.findData("b12774"))
        dialog.use.click()
        self.assertEqual(dialog.current(), "b12774")
        self.assertEqual(self.installed, [])

    def test_saying_no_keeps_the_old_one(self):
        self.exe("b12774")
        self.main.answer = False
        dialog = self.dialog()
        dialog.check.click()
        self.finish(dialog)
        self.assertEqual(self.installed, [])
        self.assertEqual(dialog.current(), "b12774")

    def test_already_newest(self):
        self.exe("b12774")
        dialog = self.dialog("b12774")
        dialog.check.click()
        self.finish(dialog)
        self.assertEqual(self.main.asked, [])
        self.assertIn("b12774", dialog.status.text())

    def test_offline_cannot_check(self):
        self.store.set_preference("web_mode", "offline")
        self.assertFalse(self.dialog().check.isEnabled())


if __name__ == "__main__":
    unittest.main()
