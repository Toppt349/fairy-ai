import unittest

from PySide6.QtWidgets import QApplication

from fairy.teach_page import NODES
from tests import test_desktop as desktop


class TeachPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_the_map_shows_what_the_app_really_holds_and_changes_nothing(self):
        window = self.window()
        self.store.add_alias("โครม", "Google Chrome")
        window.navigate("teach")
        page = window.teach_page
        self.assertIs(window.stack.currentWidget(), page)
        self.assertTrue(window.nav["teach"].isChecked())
        self.assertEqual(set(page.map.boxes), set(NODES))
        self.assertIn("1 คำ", page.map.boxes["words"].text())
        page.map.boxes["words"].click()
        self.assertIn("Google Chrome", page.text.toPlainText())
        page.map.boxes["persona"].click()
        self.assertEqual(page.text.toPlainText(), window.store.persona().instructions())
        self.assertTrue(page.text.isReadOnly())
        self.assertFalse(page.map.grab().isNull())
        window.navigate("home")
        self.assertFalse(window.nav["teach"].isChecked())


if __name__ == "__main__":
    unittest.main()
