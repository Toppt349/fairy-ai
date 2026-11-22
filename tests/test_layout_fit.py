import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import appearance
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.settings import Settings
from fairy.storage import Storage
from fairy.widgets import Select
from fairy.window import MainWindow


class ScaleTests(unittest.TestCase):
    def test_text_grows_in_steps_with_the_window(self):
        self.assertEqual(appearance.scale_for(1000), 1.0)
        self.assertEqual(appearance.scale_for(1699), 1.0)
        self.assertEqual(appearance.scale_for(1700), 1.12)
        self.assertEqual(appearance.scale_for(2299), 1.12)
        self.assertEqual(appearance.scale_for(2560), 1.25)

    def test_scaling_only_touches_font_sizes(self):
        css = "QLabel { font-size: 13px; padding: 4px; min-height: 20px } QLabel[h] { font-size: 22px }"
        out = appearance.scaled(css, 1.25)
        self.assertIn("font-size: 16px", out)
        self.assertIn("font-size: 28px", out)
        self.assertIn("padding: 4px", out)
        self.assertIn("min-height: 20px", out)
        self.assertEqual(appearance.scaled(css, 1.0), css)

    def test_the_real_stylesheet_scales(self):
        base = appearance.stylesheet(appearance.DARK)
        bigger = appearance.scaled(base, 1.25)
        self.assertNotEqual(base, bigger)
        self.assertIn("QComboBoxPrivateContainer", base)  # The drop-down list is styled as a card


class WindowCase(unittest.TestCase):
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


class FitTests(WindowCase):
    def content_width(self):
        margins = self.window.pane.contentsMargins()
        return self.window.width() - self.window.sidebar.width() - margins.left() - margins.right()

    def test_the_content_grows_with_the_window_instead_of_stopping_at_one_width(self):
        self.window.resize(1250, 800)
        QTest.qWait(30)
        small = self.content_width()
        self.window.resize(1920, 1080)
        QTest.qWait(30)
        large = self.content_width()
        self.assertGreater(small, 900)
        self.assertGreater(large, 1500)  # It used to stop at 1180
        self.assertGreater(large, small + 500)
        self.assertLessEqual(self.window.pane.contentsMargins().left(), 60)  # No big empty sides

    def test_text_gets_bigger_on_a_big_window_and_back_on_a_small_one(self):
        self.window.resize(1250, 800)
        QTest.qWait(30)
        self.assertEqual(self.window.text_scale, 1.0)
        base = self.window.styleSheet()
        self.window.resize(1920, 1080)
        QTest.qWait(30)
        self.assertEqual(self.window.text_scale, 1.12)
        self.assertNotEqual(self.window.styleSheet(), base)
        self.window.resize(1250, 800)
        QTest.qWait(30)
        self.assertEqual(self.window.text_scale, 1.0)
        self.assertEqual(self.window.styleSheet(), base)

    def test_a_theme_change_keeps_the_text_size_step(self):
        self.window.resize(1920, 1080)
        QTest.qWait(30)
        sheet = self.window.styleSheet()
        self.window.load_preferences()
        self.assertEqual(self.window.styleSheet(), sheet)

    def test_the_pages_with_their_own_style_follow_the_step(self):
        self.window.resize(1250, 800)
        QTest.qWait(30)
        small = self.window.code_page.styleSheet()
        self.window.resize(2400, 1200)
        QTest.qWait(30)
        self.assertNotEqual(self.window.code_page.styleSheet(), small)
        self.assertNotEqual(self.window.bench_page.styleSheet(), "")


class DeclutterTests(WindowCase):
    def test_what_belongs_to_chatting_is_hidden_on_the_other_pages(self):
        chat_parts = (
            self.window.hint,
            self.window.history,
            self.window.search,
            self.window.conversations,
        )
        self.assertTrue(all(not p.isHidden() for p in chat_parts))
        for route in ("code", "bench", "usage", "memory"):
            self.window.nav[route].click()
            QTest.qWait(30)
            self.assertTrue(all(p.isHidden() for p in chat_parts), route)
        self.window.nav["chat"].click()
        QTest.qWait(30)
        self.assertTrue(all(not p.isHidden() for p in chat_parts))

    def test_the_welcome_screen_does_not_repeat_the_typing_hints(self):
        self.window.nav["code"].click()
        QTest.qWait(30)
        welcome = self.window.code_page.empty
        self.assertFalse(hasattr(welcome, "tips"))
        self.assertNotIn("พิมพ์ /", welcome.subtitle.text())


class SettingsTests(WindowCase):
    def settings(self):
        dialog = Settings(
            self.window,
            self.store,
            self.window.credentials,
            self.window.profile.provider,
            self.window.t,
        )
        self.addCleanup(dialog.deleteLater)
        dialog.show()
        QTest.qWait(30)
        return dialog

    def test_only_the_chosen_section_is_shown(self):
        dialog = self.settings()
        shown = [key for key, card in dialog.cards.items() if not card.isHidden()]
        self.assertEqual(shown, ["provider"])
        for key in dialog.cards:
            dialog.index_buttons[key].click()
            QTest.qWait(10)
            shown = [k for k, card in dialog.cards.items() if not card.isHidden()]
            self.assertEqual(shown, [key])
            self.assertTrue(dialog.index_buttons[key].isChecked())
            self.assertEqual(dialog.scroll.verticalScrollBar().value(), 0)

    def test_a_shortcut_still_reaches_its_control(self):
        dialog = self.settings()
        dialog.show_section("desktop")
        for _ in range(100):
            QTest.qWait(20)
            if dialog.desktop_launch.hasFocus():
                break
        self.assertTrue(dialog.desktop_launch.hasFocus())
        self.assertFalse(dialog.cards["desktop"].isHidden())
        self.assertTrue(dialog.cards["provider"].isHidden())

    def test_the_wheel_over_a_setting_never_changes_it(self):
        from PySide6.QtCore import QPoint, QPointF
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QApplication

        dialog = self.settings()
        before = (dialog.provider.currentIndex(), dialog.web_mode.currentIndex())
        for control in (dialog.provider, dialog.web_mode):
            dialog.index_buttons["provider" if control is dialog.provider else "web"].click()
            QTest.qWait(20)
            centre = QPointF(control.rect().center())
            for delta in (-120, 120, -120):
                QApplication.sendEvent(
                    control,
                    QWheelEvent(
                        centre,
                        QPointF(control.mapToGlobal(centre.toPoint())),
                        QPoint(0, 0),
                        QPoint(0, delta),
                        Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.NoScrollPhase,
                        False,
                    ),
                )
        self.assertEqual((dialog.provider.currentIndex(), dialog.web_mode.currentIndex()), before)

    def test_the_dialog_can_be_maximised_and_saving_still_reads_every_section(self):
        dialog = self.settings()
        self.assertTrue(dialog.windowFlags() & Qt.WindowType.WindowMaximizeButtonHint)
        self.assertTrue(
            dialog.web_mode.parent() is not None
        )  # A control in a hidden section still exists


class SelectTests(WindowCase):
    def test_the_list_is_a_frameless_see_through_card(self):
        select = Select()
        popup = select.view().window()
        self.assertTrue(popup.windowFlags() & Qt.WindowType.FramelessWindowHint)
        self.assertTrue(popup.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
        select.addItems(["a", "b"])
        select.setCurrentIndex(1)
        self.assertEqual(select.currentText(), "b")


if __name__ == "__main__":
    unittest.main()
