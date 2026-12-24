"""How much of this PC a local model uses: the speed cards of the settings page."""

import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.local_llm import Stats
from fairy.local_settings import EngineSettings, load_settings, save_settings
from tests import test_local_llm_ui as setup_ui


class SpeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = setup_ui.LocalSetupTests.setUp

    def speed(self, stats=None):
        self.page = setup_ui.Page(self.main, self.library, setup_ui.Engine(stats))
        return self.page.speed

    def test_shows_what_was_saved(self):
        chosen = EngineSettings("fast", "gpu", 20, 4096, 6)
        save_settings(self.library, chosen)
        self.assertEqual(self.speed().chosen(), chosen)

    def test_defaults_mean_automatic(self):
        self.assertEqual(self.speed().chosen(), EngineSettings())

    def test_only_a_change_is_saved(self):
        speed = self.speed()
        speed.keep()
        self.assertFalse((self.library.root / "engine_settings.json").exists())
        speed.mode.setCurrentIndex(speed.mode.findData("saving"))
        speed.layers.setValue(10)
        speed.keep()
        self.assertEqual(load_settings(self.library), EngineSettings("saving", gpu_layers=10))
        self.assertEqual(self.page.told, self.page.t("perf_saved"))

    def test_settings_that_cannot_be_saved_are_told_and_tried_again(self):
        speed = self.speed()
        speed.preload.setChecked(True)
        with patch("fairy.speed_page.save_settings", side_effect=OSError):
            speed.keep()
        self.assertEqual(self.page.told, self.page.t("local_error_space"))
        speed.keep()
        self.assertTrue(load_settings(self.library).preload)

    def test_says_when_no_model_is_loaded(self):
        speed = self.speed()
        self.assertEqual(speed.report.text(), speed.t("perf_idle"))
        self.assertFalse(speed.unload.isEnabled())

    def test_reports_measured_numbers_and_unknown_ones_honestly(self):
        speed = self.speed(Stats("NVIDIA RTX", 4.2, (21, 36), 120.4, None))
        text = speed.report.text()
        for part in ("NVIDIA RTX", "4.2", "21/36", "120", speed.t("perf_unknown")):
            self.assertIn(part, text)
        speed.unload.click()
        self.assertEqual(self.page.engine.closed, 1)
        self.assertEqual(speed.report.text(), speed.t("perf_idle"))

    def test_the_model_is_not_unloaded_under_an_answer(self):
        speed = self.speed(Stats("CPU", 1.0, None, None, None))
        self.main.worker = object()
        speed.unload.click()
        self.assertEqual(self.page.engine.closed, 0)
        self.assertEqual(self.page.told, speed.t("models_busy"))


if __name__ == "__main__":
    unittest.main()
