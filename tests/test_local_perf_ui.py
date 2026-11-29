import unittest

from PySide6.QtWidgets import QApplication

from fairy.local_llm import Stats
from fairy.local_perf_ui import PerformanceDialog
from fairy.local_settings import EngineSettings, load_settings, save_settings
from tests import test_local_llm_ui as setup_ui


class Engine:
    def __init__(self, stats=None):
        self.now, self.closed = stats, 0

    def stats(self):
        return self.now

    def close(self):
        self.closed += 1
        self.now = None


class PerformanceDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = setup_ui.LocalSetupTests.setUp

    def dialog(self, engine=None):
        dialog = PerformanceDialog(self.main, self.library, engine or Engine())
        self.addCleanup(dialog.close)
        return dialog

    def test_shows_what_was_saved(self):
        chosen = EngineSettings("fast", "gpu", 20, 4096, 6)
        save_settings(self.library, chosen)
        self.assertEqual(self.dialog().chosen(), chosen)

    def test_defaults_mean_automatic(self):
        self.assertEqual(self.dialog().chosen(), EngineSettings())

    def test_save_writes_and_cancel_does_not(self):
        dialog = self.dialog()
        dialog.mode.setCurrentIndex(dialog.mode.findData("fast"))
        dialog.layers.setValue(10)
        dialog.reject()
        self.assertEqual(load_settings(self.library), EngineSettings())
        dialog = self.dialog()
        dialog.mode.setCurrentIndex(dialog.mode.findData("saving"))
        dialog.layers.setValue(10)
        dialog.save.click()
        self.assertEqual(load_settings(self.library), EngineSettings("saving", gpu_layers=10))

    def test_says_when_no_model_is_loaded(self):
        dialog = self.dialog()
        self.assertEqual(dialog.report.text(), dialog.t("perf_idle"))
        self.assertFalse(dialog.unload.isEnabled())

    def test_reports_measured_numbers_and_unknown_ones_honestly(self):
        engine = Engine(Stats("NVIDIA RTX", 4.2, (21, 36), 120.4, None))
        dialog = self.dialog(engine)
        text = dialog.report.text()
        for part in ("NVIDIA RTX", "4.2", "21/36", "120", dialog.t("perf_unknown")):
            self.assertIn(part, text)
        dialog.unload.click()
        self.assertEqual(engine.closed, 1)
        self.assertEqual(dialog.report.text(), dialog.t("perf_idle"))

    def test_big_buttons_choose_the_mode_and_advanced_starts_hidden(self):
        dialog = self.dialog()
        self.assertTrue(dialog.advanced.isHidden())
        dialog.mode_buttons["fast"].click()
        self.assertEqual(dialog.chosen().mode, "fast")
        marked = [n for n, b in dialog.mode_buttons.items() if b.isChecked()]
        self.assertEqual(marked, ["fast"])
        dialog.more.click()
        self.assertFalse(dialog.advanced.isHidden())

    def test_saving_inside_the_window_keeps_the_page(self):
        dialog = self.dialog().embed()
        dialog.mode_buttons["saving"].click()
        dialog.save.click()
        self.assertEqual(load_settings(self.library).mode, "saving")
        self.assertEqual(dialog.report.text(), dialog.t("perf_saved"))


if __name__ == "__main__":
    unittest.main()
