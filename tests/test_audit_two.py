"""The model window's drop-downs, a second launch, and camera signals after closing."""

import sys
import unittest
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import single
from fairy.widgets import Select
from tests import test_desktop as desktop
from tests import test_local_llm_ui as local


def collecting(case):
    """Errors raised inside Qt slots, which would otherwise only be printed."""
    errors, saved = [], sys.excepthook
    sys.excepthook = lambda kind, error, trace: errors.append(error)
    case.addCleanup(setattr, sys, "excepthook", saved)
    return errors


class DropDowns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = local.LocalSetupTests.setUp
    dialog = local.LocalSetupTests.dialog

    def test_every_list_in_the_model_window_opens(self):
        dialog = self.dialog()
        dialog.show()
        lists = dialog.findChildren(Select)
        self.assertTrue(lists)
        for combo in lists:
            combo.showPopup()
            combo.hidePopup()


class SecondLaunch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_a_second_launch_asks_the_running_one_to_show_itself(self):
        name, shown = f"fairy-test-{uuid4()}", []
        server = single.listen(name, lambda: shown.append(1))
        self.addCleanup(server.close)
        self.assertTrue(single.ask_to_show(name))
        for _ in range(200):
            if shown:
                break
            QTest.qWait(10)
        self.assertEqual(shown, [1])

    def test_with_nobody_listening_it_says_so(self):
        self.assertFalse(single.ask_to_show(f"fairy-test-{uuid4()}"))


class CameraAfterClosing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_a_late_camera_signal_does_not_reach_the_closed_database(self):
        window = self.window()
        errors = collecting(self)
        window.close()
        self.store.close()
        window.camera.set_state("live")
        QTest.qWait(30)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
