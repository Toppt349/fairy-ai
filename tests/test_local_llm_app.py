import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import control_model, tool_check
from fairy.core import DEFAULT_ENDPOINTS, Failure, Profile, Provider
from fairy.local_llm import shared
from fairy.model_files import load_catalog
from fairy.providers import ChatProvider
from fairy.settings import Settings
from tests import test_desktop as desktop


def fairy_profile(model="local-one"):
    return Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], model)


class LocalAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_local_button_shows_only_when_needed(self):
        window = self.window()
        window.profile = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "")
        window.refresh_controls()
        self.assertFalse(window.local_button.isHidden())
        window.profile = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "tiny")
        window.refresh_controls()
        self.assertTrue(window.local_button.isHidden())
        window.note_local_result("error", Failure.UNAVAILABLE)
        window.refresh_controls()
        self.assertFalse(window.local_button.isHidden())
        window.note_local_result("complete", None)
        window.refresh_controls()
        self.assertTrue(window.local_button.isHidden())

    def test_an_online_failure_does_not_offer_the_local_model(self):
        window = self.window()
        window.profile = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        window.note_local_result("error", Failure.UNAVAILABLE)
        window.refresh_controls()
        self.assertTrue(window.local_button.isHidden())

    def test_the_button_opens_the_models_on_this_pc(self):
        window = self.window()
        window.local_button.click()
        self.assertEqual(window.settings_page.place, "mine")

    def test_the_model_in_the_strip_opens_the_place_where_it_was_chosen(self):
        chat = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny")
        for profile, place, asked in ((chat, "provider", 1), (fairy_profile(), "mine", 0)):
            self.store.save_settings(profile, "th", "dark")
            with patch("fairy.window.preload"), patch.object(Settings, "fetch") as fetch:
                window = self.window()
                window.model.click()
                self.assertEqual(window.settings_page.place, place)
                self.assertEqual(fetch.call_count, asked)  # The models it offers now
                window.close_settings()

    def test_closing_the_window_closes_the_engine(self):
        window = self.window()
        with patch("fairy.window.shared") as engine:
            window.close()
        engine.return_value.close.assert_called()


class RemovedModelTests(unittest.TestCase):
    """The real window after a model was deleted from its settings."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    window = desktop.DesktopTests.window

    def setUp(self):
        desktop.DesktopTests.setUp(self)
        self.library, self.files = shared().library, Path(self.folder.name)
        exe = self.library.engine_dir(load_catalog().engine) / "llama-server.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MZ")
        for name in ("a", "b", "Holo-3.1-4B"):
            path = self.files / f"{name}.gguf"
            path.write_bytes(b"GGUF")
            self.library.add_existing(path)
        self.store.save_settings(fairy_profile("a"), "th", "dark")

    def drop(self, window, name):
        with patch.object(window, "confirm", return_value=True):
            window.settings_page.models.drop(self.library.find(name))
        self.assertFalse((self.files / f"{name}.gguf").exists())
        return window.settings_page.status.text()

    def test_the_chat_goes_on_with_another_model_or_asks_for_one(self):
        window = self.window()
        window.open_settings(section="mine")
        told = window.t("models_removed", size="0.0 MB")
        self.assertEqual(self.drop(window, "a"), told)
        self.assertEqual((window.profile.provider, window.profile.model), (Provider.FAIRY, "b"))
        self.assertEqual(self.drop(window, "b"), told)
        self.assertEqual(window.profile.model, "")  # Never the one made for the screen
        self.assertFalse(window.local_button.isHidden())
        self.assertEqual(window.submit.toolTip(), window.t("connect"))
        window.close_settings()
        window.input.setPlainText("ทักทายหน่อย")
        window.send()
        page = window.settings_page  # Instead of an answer: where a model is chosen, and how
        self.assertEqual((page.place, page.help.text()), ("provider", window.t("fairy_setup")))
        window.close_settings()

    def test_a_job_changed_on_the_page_is_not_saved_back(self):
        window = self.window()
        window.open_settings(section="mine")
        page, holo = window.settings_page, "Fairy|Holo-3.1-4B"
        page.models.use(self.library.find("Holo-3.1-4B"))
        self.assertEqual(page.control_model.currentData(), holo)
        page.save_now()
        self.assertEqual(self.store.preference(control_model.KEY), holo)
        self.assertEqual(window.profile.model, "a")
        self.drop(window, "Holo-3.1-4B")
        self.assertEqual(page.control_model.findData(holo), -1)
        page.save_now()
        self.assertEqual(self.store.preference(control_model.KEY), control_model.AUTO)
        window.close_settings()

    def test_enter_and_esc_keep_the_files(self):
        window = self.window()
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Escape):
            pressed = []

            def press():
                pressed.append(QTest.keyClick(QApplication.activeModalWidget(), key))

            QTimer.singleShot(50, press)
            self.assertFalse(window.confirm("x", "y", window.t("models_uninstall")))
            self.assertTrue(pressed)

class LocalToolCheckTests(unittest.TestCase):
    def check(self, exe=True, found=True, device=None):
        status = SimpleNamespace(device=device) if device else None
        engine = SimpleNamespace(
            catalog=SimpleNamespace(engine=None),
            library=SimpleNamespace(
                engine_exe=lambda _: Path("llama-server.exe") if exe else None,
                find=lambda _: object() if found else None,
                models=lambda: [],
            ),
            running=lambda _: status is not None,
            status=lambda: status,
        )
        api = ChatProvider(fairy_profile(), engine=engine)
        return asyncio.run(tool_check.model_check(api))

    def test_fairy_without_engine_or_model_warns(self):
        for check in (self.check(exe=False), self.check(found=False)):
            self.assertEqual(check.state, tool_check.WARN)
            self.assertIn("ตั้งค่า > โมเดล AI", check.fix)

    def test_fairy_ready_says_where_it_runs(self):
        self.assertEqual(self.check().state, tool_check.OK)
        self.assertIn("CPU", self.check(device="CPU").detail)


if __name__ == "__main__":
    unittest.main()
