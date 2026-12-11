import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import nav_order
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.storage import Storage
from fairy.window import MainWindow


class OrderTests(unittest.TestCase):
    def test_the_default_puts_the_important_things_first(self):
        groups = dict(nav_order.arrange())
        self.assertEqual(groups["nav_main"], ["home", "chat", "memory", "teach"])
        self.assertEqual(groups["nav_work"], ["code", "desktop", "web"])
        self.assertEqual(groups["nav_media"], ["vision", "voice", "minecraft"])
        self.assertEqual(groups["nav_system"][0], "models")
        self.assertEqual(set(nav_order.flat(nav_order.arrange())), set(nav_order.ICONS))

    def test_a_saved_order_applies_within_each_group_and_never_across_groups(self):
        saved = nav_order.parse("memory, code ,voice,web,activity,home,memory,unknown")
        groups = dict(nav_order.arrange(nav_order.GROUPS, saved))
        self.assertEqual(
            groups["nav_main"], ["memory", "home", "chat", "teach"]
        )  # chat was not saved: after the known
        self.assertEqual(groups["nav_work"], ["code", "web", "desktop"])
        self.assertEqual(groups["nav_media"], ["voice", "vision", "minecraft"])
        self.assertEqual(groups["nav_system"][0], "activity")
        self.assertNotIn("unknown", nav_order.flat(nav_order.arrange(nav_order.GROUPS, saved)))
        self.assertEqual(nav_order.parse(""), [])

    def test_moving_an_entry_swaps_it_with_its_neighbour_and_stops_at_the_ends(self):
        groups = nav_order.arrange()
        self.assertFalse(nav_order.can_move(groups, "home", -1))
        self.assertFalse(nav_order.can_move(groups, "teach", 1))
        self.assertFalse(nav_order.can_move(groups, "nothing", 1))
        order = nav_order.move(groups, "memory", -1)
        self.assertEqual(
            dict(nav_order.arrange(nav_order.GROUPS, order))["nav_main"],
            ["home", "memory", "chat", "teach"],
        )
        self.assertEqual(
            nav_order.move(groups, "home", -1), nav_order.flat(groups)
        )  # Nothing moved
        self.assertEqual(nav_order.move(groups, "code", -1), nav_order.flat(groups))


class WindowTests(unittest.TestCase):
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
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Test-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)

    def shown(self):
        """The entries of the sidebar, top to bottom, as routes."""
        by_widget = {id(button): route for route, button in self.window.nav.items()}
        box = self.window.nav_box
        return [
            by_widget[id(box.itemAt(i).widget())]
            for i in range(box.count())
            if id(box.itemAt(i).widget()) in by_widget
        ]

    def test_the_sidebar_starts_in_the_default_order_with_each_group_heading_first(self):
        self.assertEqual(self.shown(), nav_order.flat(nav_order.arrange()))
        box = self.window.nav_box
        headings = [
            i
            for i in range(box.count())
            if box.itemAt(i).widget() in self.window.nav_sections.values()
        ]
        self.assertEqual(headings, [0, 5, 9, 13])

    def test_an_entry_can_be_moved_and_the_order_is_remembered(self):
        self.window.move_nav("memory", -1)
        self.assertEqual(self.shown()[:4], ["home", "memory", "chat", "teach"])
        self.assertEqual(
            self.store.preference("nav_order").split(",")[:4], ["home", "memory", "chat", "teach"]
        )
        self.window.move_nav("home", -1)  # Already first: nothing changes
        self.assertEqual(self.shown()[0], "home")
        self.window.move_nav("voice", -1)
        self.window.move_nav("voice", -1)
        self.assertEqual(self.shown()[7:10], ["voice", "vision", "minecraft"])
        again = MainWindow(self.store, Credentials(f"FairyAI-Test-{uuid4()}"))
        self.addCleanup(again.close)
        self.assertEqual([r for r in self.shown()], [r for r in self.shown()])
        by_widget = {id(b): r for r, b in again.nav.items()}
        reopened = [
            by_widget[id(again.nav_box.itemAt(i).widget())]
            for i in range(again.nav_box.count())
            if id(again.nav_box.itemAt(i).widget()) in by_widget
        ]
        self.assertEqual(reopened, self.shown())

    def test_resetting_goes_back_to_the_default_and_clicks_still_open_the_right_page(self):
        self.window.move_nav("memory", -1)
        self.window.reset_nav()
        self.assertEqual(self.shown(), nav_order.flat(nav_order.arrange()))
        self.assertEqual(self.store.preference("nav_order"), "")
        self.window.move_nav("web", -1)
        self.window.nav["code"].click()
        QTest.qWait(30)
        self.assertEqual(self.window.stack.currentIndex(), 4)
        self.window.nav["chat"].click()
        QTest.qWait(30)
        self.assertEqual(self.window.stack.currentIndex(), 1)

    def test_every_entry_has_a_right_click_menu(self):
        from PySide6.QtCore import Qt

        self.assertTrue(
            all(
                b.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu
                for b in self.window.nav.values()
            )
        )


if __name__ == "__main__":
    unittest.main()
