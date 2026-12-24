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
        self.assertEqual(groups["nav_main"], ["chat", "memory", "desktop", "code"])
        self.assertEqual(groups["nav_more"][:3], ["web", "voice", "vision"])
        self.assertEqual(set(nav_order.flat(nav_order.arrange())), set(nav_order.ICONS))

    def test_a_saved_order_applies_within_each_group_and_never_across_groups(self):
        saved = nav_order.parse("memory, code ,voice,web,activity,home,memory,unknown")
        groups = dict(nav_order.arrange(nav_order.GROUPS, saved))
        self.assertEqual(
            groups["nav_main"], ["memory", "code", "chat", "desktop"]
        )  # chat was not saved: after the known
        self.assertEqual(groups["nav_more"][:4], ["voice", "web", "activity", "vision"])
        self.assertNotIn("unknown", nav_order.flat(nav_order.arrange(nav_order.GROUPS, saved)))
        self.assertEqual(nav_order.parse(""), [])

    def test_moving_an_entry_swaps_it_with_its_neighbour_and_stops_at_the_ends(self):
        groups = nav_order.arrange()
        self.assertFalse(nav_order.can_move(groups, "chat", -1))
        self.assertFalse(nav_order.can_move(groups, "code", 1))
        self.assertFalse(nav_order.can_move(groups, "nothing", 1))
        order = nav_order.move(groups, "memory", -1)
        self.assertEqual(
            dict(nav_order.arrange(nav_order.GROUPS, order))["nav_main"],
            ["memory", "chat", "desktop", "code"],
        )
        self.assertEqual(
            nav_order.move(groups, "chat", -1), nav_order.flat(groups)
        )  # Nothing moved
        self.assertEqual(nav_order.move(groups, "web", -1), nav_order.flat(groups))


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

    def test_the_sidebar_shows_the_daily_entries_and_keeps_the_rest_under_more_tools(self):
        self.assertEqual(self.shown(), nav_order.flat(nav_order.arrange()))
        main, more = (dict(self.window.nav_groups())[key] for key in ("nav_main", "nav_more"))
        self.assertEqual(self.window.nav_box.indexOf(self.window.nav_more), len(main))
        nav = self.window.nav
        self.assertFalse(any(nav[route].isHidden() for route in main))
        self.assertTrue(all(nav[route].isHidden() for route in more))
        self.window.navigate("bench")  # The page that is open is always in the list
        self.assertEqual([r for r in more if not nav[r].isHidden()], ["bench"])
        self.window.nav_more.click()
        self.assertFalse(any(nav[route].isHidden() for route in more))
        self.assertEqual(self.store.preference("nav_more"), "1")
        self.window.nav_more.click()
        self.assertEqual([r for r in more if not nav[r].isHidden()], ["bench"])

    def test_an_entry_can_be_moved_and_the_order_is_remembered(self):
        self.window.move_nav("memory", -1)
        order = ["memory", "chat", "desktop", "code"]
        self.assertEqual(self.shown()[:4], order)
        self.assertEqual(self.store.preference("nav_order").split(",")[:4], order)
        self.window.move_nav("memory", -1)  # Already first: nothing changes
        self.assertEqual(self.shown()[0], "memory")
        self.window.move_nav("vision", -1)
        self.window.move_nav("vision", -1)
        self.assertEqual(self.shown()[4:7], ["vision", "web", "voice"])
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
        self.assertEqual(self.window.stack.currentIndex(), 0)  # No chat is open: the greeting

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
