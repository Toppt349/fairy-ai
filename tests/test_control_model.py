import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fairy import control_model, window_tools
from fairy import window as fairy_window
from fairy.core import DEFAULT_ENDPOINTS, Profile, Provider
from fairy.model_files import Installed, Library
from fairy.settings import Settings
from fairy.storage import Storage
from tests import test_desktop as desktop

CHAT = Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny")


class FakeLibrary(Library):
    def __init__(self, folder, **sizes):
        super().__init__(folder)
        self.items = []
        for name, size in sizes.items():
            self.add(name, size)

    def add(self, name, size, vision=True):
        path = self.root / f"{name}.gguf"
        path.write_bytes(b"x" * size)
        self.items.append(Installed(name, path, path if vision else None, True))

    def models(self):
        return list(self.items)

    def find(self, name):
        return next((m for m in self.items if m.name == name), None)


class Choosing(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Storage(Path(folder.name) / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.library = FakeLibrary(folder.name, gemma=1)

    def pick(self, chosen=None):
        if chosen is not None:
            self.store.set_preference("control_model", chosen)
        return control_model.resolve(self.store, self.library, CHAT)

    def test_auto_takes_the_smallest_holo_that_reads_pictures_else_the_chat_model(self):
        self.assertEqual(self.pick(), CHAT)
        self.library.add("Holo-3.1-1B-blind", 1, vision=False)
        self.library.add("Holo-3.1-9B", 9)
        self.library.add("Holo-3.1-4B", 4)
        got = self.pick()
        self.assertEqual((got.provider, got.model), (Provider.FAIRY, "Holo-3.1-4B"))
        self.assertTrue(got.local)

    def test_same_chosen_deleted_and_unreadable(self):
        self.library.add("Holo-3.1-4B", 4)
        self.assertEqual(self.pick("same"), CHAT)
        self.assertEqual(self.pick("Fairy|gemma").model, "gemma")
        for broken in ("Fairy|deleted", "nonsense", "", "OpenAI|"):
            self.assertEqual(self.pick(broken).model, "Holo-3.1-4B", broken)

    def test_cloud_uses_the_model_saved_for_that_provider(self):
        cloud = Profile.checked(Provider.GEMINI, DEFAULT_ENDPOINTS[Provider.GEMINI], "gem")
        self.store.save_settings(cloud, "th", "dark")
        self.assertEqual(self.pick("Google Gemini|"), cloud)
        self.assertEqual(self.pick("Google Gemini|other").model, "other")

    def test_choices_keep_a_model_picked_in_the_list(self):
        self.store.set_preference("control_model", "OpenAI|special")
        keys = [key for key, _ in control_model.choices(self.store, self.library)]
        self.assertEqual(keys, ["Fairy|gemma", "OpenAI|special"])


class InTheWindow(unittest.TestCase):
    setUpClass = classmethod(desktop.DesktopTests.setUpClass.__func__)
    window = desktop.DesktopTests.window

    def setUp(self):
        desktop.DesktopTests.setUp(self)
        self.store.save_settings(CHAT, "th", "dark")
        self.store.set_preference("desktop_control", "1")
        self.store.set_preference("control_model", "auto")
        library = FakeLibrary(self.folder.name)
        library.add("Holo-3.1-4B", 4)
        engine = SimpleNamespace(
            library=library,
            status=lambda: None,
            stats=lambda: None,
            card_memory=lambda: None,
            close=MagicMock(),
        )
        for name in ("fairy.window.shared", "fairy.settings.shared"):
            stand_in = patch(name, return_value=engine)
            stand_in.start()
            self.addCleanup(stand_in.stop)
        loader = patch("fairy.window.preload")
        self.preload = loader.start()
        self.addCleanup(loader.stop)

    def chat_untouched(self):
        self.assertEqual(self.store.preference("provider"), CHAT.provider)
        self.assertEqual(self.store.profile(CHAT.provider), CHAT)

    def test_each_mode_has_its_own_model(self):
        window = self.window()
        self.assertEqual(window.profile, CHAT)
        window.freefall_btn.click()
        self.assertEqual(window.profile.model, "Holo-3.1-4B")
        self.assertEqual(self.preload.call_args.args[1], "Holo-3.1-4B")
        self.assertIn("Holo", window.model.text())
        window.load_preferences()  # Any other setting changed meanwhile
        self.assertEqual(window.profile.model, "Holo-3.1-4B")
        window.chat_mode_btn.click()
        self.assertEqual(window.profile, CHAT)
        self.assertIn("tiny", window.model.text())
        self.chat_untouched()

    def test_settings_opened_in_control_mode_still_edit_the_chat_model(self):
        window = self.window()
        window.freefall_btn.click()
        window.open_settings()
        self.assertEqual(window.settings_page.profile(), CHAT)

    def test_a_model_picked_in_control_mode_is_for_control(self):
        window = self.window()
        window.freefall_btn.click()
        with patch.object(Settings, "fetch") as fetch:
            window.model.click()
        fetch.assert_called_once()
        page = window.settings_page
        self.assertFalse(page.cards["control_model"].isHidden())
        page.model_result("complete", ["tiny", "other"])  # What LM Studio answers
        box = page.control_model
        self.assertEqual(
            [box.itemData(i) for i in range(box.count())],
            ["auto", "same", "Fairy|Holo-3.1-4B", "LM Studio|", "LM Studio|other"],
        )
        box.setCurrentIndex(box.findData("LM Studio|other"))
        page.apply_now()
        self.assertEqual(self.store.preference("control_model"), "LM Studio|other")
        self.assertEqual(window.profile.model, "other")
        self.chat_untouched()

    def test_live_turns_control_on_and_gives_the_chat_back(self):
        window = self.window()
        window_tools.toggle_live_session(window, start_mic=False)
        self.assertTrue(window.control_only)
        self.assertEqual(window.profile.model, "Holo-3.1-4B")
        self.assertIn("Holo-3.1-4B", window.status.text())
        window_tools.toggle_live_session(window)
        self.assertFalse(window.control_only)
        self.assertEqual(window.profile, CHAT)

    def test_the_control_model_is_kept_for_a_minute_after_leaving(self):
        """Live turned off and on again loaded it anew: the next order waited 56 s."""
        window = self.window()
        window.freefall_btn.click()
        library = fairy_window.shared().library
        engine = SimpleNamespace(library=library, status=lambda: object(), running=lambda name: name == "Holo-3.1-4B", close=MagicMock())
        with patch("fairy.window.shared", return_value=engine), patch("fairy.window.QTimer.singleShot") as later:
            window.select_input_mode(False)
            engine.close.assert_not_called()
            free = next(call.args[-1] for call in later.call_args_list if call.args[0] == 60_000)
            window.select_input_mode(True)
            free()
            engine.close.assert_not_called()  # In use again
            window.select_input_mode(False)
            free()
            engine.close.assert_called_once()

    def test_live_started_in_control_mode_stays_there(self):
        window = self.window()
        window.freefall_btn.click()
        window_tools.toggle_live_session(window, start_mic=False)
        window_tools.toggle_live_session(window)
        self.assertTrue(window.control_only)

    def test_live_without_permission_stays_a_chat(self):
        self.store.set_preference("desktop_control", "0")
        window = self.window()
        window_tools.toggle_live_session(window, start_mic=False)
        self.assertFalse(window.control_only)
        self.assertEqual(window.profile, CHAT)
        self.assertEqual(self.store.preference("desktop_control"), "0")

    def test_chat_button_during_live_talks_on_and_the_end_restores_everything(self):
        window = self.window()
        with patch.object(window.voice, "start") as start, patch("fairy.window_live.warm_models") as warm:
            window_tools.toggle_live_session(window)
            window.chat_mode_btn.click()
            self.assertEqual(start.call_count, 2)
            warm.assert_called_once_with("Holo-3.1-4B", self.store)  # Not for the chat
        self.assertTrue(window_tools.live_session_active(window))
        self.assertFalse(window.control_only)
        self.assertEqual(window.profile, CHAT)
        with patch("fairy.window_live.warm_models"):
            window.freefall_btn.click()
        self.assertTrue(window.control_only and window_tools.live_session_active(window))
        window_tools.toggle_live_session(window)
        self.assertFalse(window.control_only)
        self.assertEqual(self.store.preference("copilot_mode", "0"), "0")

    def test_the_setting_lists_and_saves_only_the_control_model(self):
        window = self.window()
        dialog = Settings(window, self.store, self.vault, CHAT.provider, window.t)
        self.addCleanup(dialog.close)
        box = dialog.control_model
        self.assertEqual(
            [box.itemData(i) for i in range(box.count())],
            ["auto", "same", "Fairy|Holo-3.1-4B", "LM Studio|"],
        )
        box.setCurrentIndex(1)
        dialog.apply_now()
        self.assertEqual(self.store.preference("control_model"), "same")
        self.chat_untouched()


if __name__ == "__main__":
    unittest.main()
