import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from fairy import tool_check
from fairy.core import DEFAULT_ENDPOINTS, Failure, Profile, Provider
from fairy.model_browser import ModelBrowser
from fairy.providers import ChatProvider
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

    def test_the_button_opens_the_setup_dialog(self):
        window = self.window()
        with patch("fairy.window.LocalSetupDialog") as dialog:
            dialog.return_value.exec.return_value = 0
            window.local_button.click()
        dialog.assert_called_once_with(window)

    def test_model_browser_offers_the_local_model(self):
        window = self.window()
        window.profile = fairy_profile()
        engine = SimpleNamespace(library=SimpleNamespace(models=lambda: []))
        with patch("fairy.providers.shared", return_value=engine):
            browser = ModelBrowser(window)
            self.addCleanup(browser.close)
            with patch("fairy.model_browser.LocalSetupDialog") as dialog:
                dialog.return_value.exec.return_value = 1
                QTimer.singleShot(0, browser.local.click)
                self.assertEqual(browser.exec(), 1)

    def test_closing_the_window_closes_the_engine(self):
        window = self.window()
        with patch("fairy.window.shared") as engine:
            window.close()
        engine.return_value.close.assert_called()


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
            self.assertIn("ใช้โมเดลในเครื่อง", check.fix)

    def test_fairy_ready_says_where_it_runs(self):
        self.assertEqual(self.check().state, tool_check.OK)
        self.assertIn("CPU", self.check(device="CPU").detail)


if __name__ == "__main__":
    unittest.main()
