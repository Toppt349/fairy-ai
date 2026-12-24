import unittest
from dataclasses import replace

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
        self.assertIs(drop.target, window.nav["chat"])
        window.nav["teach"].click()
        QTest.qWait(40)
        self.assertIs(drop.target, window.nav["teach"])
        self.assertGreater(drop.bottom.value - drop.top.value, window.nav["teach"].height())
        desktop.until(lambda: drop.top.settled and drop.bottom.settled)
        self.assertAlmostEqual(drop.bottom.value - drop.top.value, window.nav["teach"].height())
        window.motion_enabled = False
        window.nav["chat"].click()
        QTest.qWait(40)
        self.assertTrue(drop.top.settled and drop.bottom.settled)

    def test_the_look_is_flat_and_a_chosen_glass_is_remembered_and_reaches_the_style(self):
        self.store.set_preference(
            "glass_style", "clear"
        )  # Saved by an older version with every choice
        window = self.window()
        self.assertEqual(window.colors.finish, "off")
        self.assertEqual({amount for _, amount in glass_stops(window.colors)}, {1.0})  # Solid cards
        middle = window.rect().center()
        window.grab()
        self.assertEqual(window.backdrop.toImage().pixelColor(middle).alpha(), 255)  # Solid too
        flat = window.styleSheet()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.glass_style.currentData(), "off")
        self.assertTrue(dialog.glass.isHidden())  # A solid window has no opacity to choose
        dialog.glass_style.setCurrentIndex(dialog.glass_style.findData("frosted"))
        self.assertFalse(dialog.glass.isHidden())
        dialog.save_now()
        self.assertEqual(self.store.preference("card_style"), "frosted")
        window.load_preferences()
        self.assertEqual(window.colors.finish, "frosted")
        self.assertNotEqual(window.styleSheet(), flat)
        clear = replace(DARK, finish="clear")
        self.assertGreater(glass_stops(window.colors)[1][1], glass_stops(clear)[1][1])  # Cloudier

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
