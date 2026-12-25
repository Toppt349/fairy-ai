"""Regression tests for auto-unloading Fairy's local llama-server on model or provider switch."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.core import DEFAULT_ENDPOINTS, Profile, Provider
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


class LocalModelAutoUnloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.store = Storage(base / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], "model-a"),
            "th",
            "dark",
        )
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        self.store.set_preference("auto_title", "0")
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Unload-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def test_stays_loaded_when_same_local_model_is_active(self):
        fake_engine = MagicMock()
        fake_engine.status.return_value = object()
        fake_engine.running.side_effect = lambda name: name == "model-a"

        with patch("fairy.window.shared", return_value=fake_engine):
            self.window.load_preferences()
            fake_engine.close.assert_not_called()

    def test_unloads_immediately_when_switching_to_another_local_model(self):
        fake_engine = MagicMock()
        fake_engine.status.return_value = object()
        fake_engine.running.side_effect = lambda name: name == "model-a"

        self.store.save_settings(
            Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], "model-b"),
            "th",
            "dark",
        )
        with patch("fairy.window.shared", return_value=fake_engine):
            self.window.load_preferences()
            fake_engine.close.assert_called_once()

    def test_unloads_immediately_when_switching_from_local_to_another_provider(self):
        fake_engine = MagicMock()
        fake_engine.status.return_value = object()
        fake_engine.running.side_effect = lambda name: name == "model-a"

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "qwen3-4b"),
            "th",
            "dark",
        )
        with patch("fairy.window.shared", return_value=fake_engine):
            self.window.load_preferences()
            fake_engine.close.assert_called_once()

    def test_a_model_is_taken_before_the_settings_were_ever_opened(self):
        """The first start after the installer fetched one."""
        with patch("fairy.window.shared", return_value=MagicMock()):
            self.window.use_local_model("model-b")
        self.assertEqual(self.window.profile.model, "model-b")


if __name__ == "__main__":
    unittest.main()
