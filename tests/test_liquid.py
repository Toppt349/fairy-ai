import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.appearance import DARK, glass_stops
from fairy.core import Provider
from fairy.settings import Settings
from tests import test_desktop as desktop


class LiquidTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_the_drop_goes_to_the_open_page_and_stretches_on_the_way(self):
        window = self.window()
        window.show()
        window.motion_enabled = True
        window.navigate("home")
        QTest.qWait(50)
        drop = window.nav_drop
        self.assertIs(drop.target, window.nav["home"])
        window.nav["teach"].click()
        QTest.qWait(40)
        self.assertIs(drop.target, window.nav["teach"])
        self.assertGreater(drop.bottom.value - drop.top.value, window.nav["teach"].height())
        desktop.until(lambda: drop.top.settled and drop.bottom.settled)
        self.assertAlmostEqual(drop.bottom.value - drop.top.value, window.nav["teach"].height())
        window.motion_enabled = False
        window.nav["home"].click()
        QTest.qWait(40)
        self.assertTrue(drop.top.settled and drop.bottom.settled)

    def test_a_pressed_card_sinks_ripples_and_comes_to_rest(self):
        window = self.window()
        window.show()
        window.motion_enabled = True
        window.navigate("home")
        card = window.web_card
        window.web_card.clicked.disconnect()
        QTest.mousePress(card, Qt.MouseButton.LeftButton)
        QTest.qWait(60)
        self.assertGreater(card.squash.value, 0.0)
        self.assertGreater(card.ripple.value, 0.0)
        self.assertFalse(card.grab().isNull())
        QTest.mouseRelease(card, Qt.MouseButton.LeftButton)
        desktop.until(lambda: not card.flow.isActive())
        self.assertEqual(card.squash.value, 0.0)

    def test_the_frosted_finish_is_remembered_and_reaches_the_style(self):
        window = self.window()
        self.assertEqual(window.colors.finish, "clear")
        clear = window.styleSheet()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.glass_style.currentData(), "clear")
        dialog.glass_style.setCurrentIndex(dialog.glass_style.findData("frosted"))
        dialog.save.click()
        self.assertEqual(self.store.preference("glass_style"), "frosted")
        window.load_preferences()
        self.assertEqual(window.colors.finish, "frosted")
        self.assertNotEqual(window.styleSheet(), clear)
        self.assertGreater(glass_stops(window.colors)[1][1], glass_stops(DARK)[1][1])  # Cloudier
        self.store.set_preference("glass_style", "off")
        window.load_preferences()
        self.assertEqual({amount for _, amount in glass_stops(window.colors)}, {1.0})  # Solid cards
        window.show()
        self.assertFalse(window.web_card.grab().isNull())

    def test_the_thinking_level_is_chosen_from_the_message_box_and_remembered(self):
        window = self.window()
        self.assertIn("อัตโนมัติ", window.effort_btn.text())
        menu = window.effort_menu()
        items = {item.data(): item for item in menu.actions() if item.isCheckable()}
        self.assertEqual(list(items), ["", "none", "low", "medium", "high", "xhigh"])
        self.assertTrue(items[""].isChecked())
        items["high"].trigger()
        self.assertEqual(self.store.preference("think_effort"), "high")
        self.assertIn("สูง", window.effort_btn.text())


if __name__ == "__main__":
    unittest.main()
