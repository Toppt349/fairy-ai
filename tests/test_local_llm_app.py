import asyncio
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy import tool_check
from fairy.core import DEFAULT_ENDPOINTS, Failure, Profile, Provider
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
