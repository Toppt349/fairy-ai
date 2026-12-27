import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QWidget,
)

from fairy import appearance
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.local_llm import LocalEngine
from fairy.model_files import Library, load_catalog
from fairy.settings import Settings
from fairy.storage import Storage
from fairy.strings import Strings
from fairy.widgets import Select, Toggle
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
        engine = LocalEngine(Library(base / "Fairy AI"), load_catalog())
        models = patch("fairy.local_llm._shared", engine)  # Not the models and settings of this PC
        models.start()
        self.addCleanup(models.stop)
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "code"))
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Test-{uuid4()}"))
        self.window.resized.timeout.disconnect()  # Some tests lay it out larger than the pretend screen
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

    def test_nothing_in_the_strip_is_cut_while_a_model_is_downloaded(self):
        window = self.window
        window.profile = replace(window.profile, model="Llama-3.2-3B-Instruct-uncensored-abliterated")
        window.show_model()
        with patch.object(window.downloads, "worker", object()):
            for width in (*range(800, 1400, 50), 1920):
                window.resize(width, 600)
                window.downloads.advance(100, 100)
                QTest.qWait(1)
                for item in window.model.parentWidget().findChildren(QPushButton):
                    if item.isVisible():
                        need = item.sizeHint().width()
                        self.assertGreaterEqual(item.width(), need, (width, item.text()))
                self.assertIn("100%", window.download_status.text())
        window.downloads.changed.emit()
        self.assertFalse(window.download_status.isVisible())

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
            self.window.history,
            self.window.search,
            self.window.conversations,
        )
        self.assertTrue(all(not p.isHidden() for p in chat_parts))
        for route in ("code", "bench", "usage", "memory"):
            self.window.nav[route].click()
            QTest.qWait(30)
            self.assertTrue(all(p.isHidden() for p in chat_parts), route)
            self.assertFalse(self.window.mic_status.isHidden())  # What listens is shown on every page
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

    def test_shared_mouse_setting_reads_saved_permission(self):
        self.store.set_preference("desktop_shared_mouse", "1")
        dialog = self.settings()
        for width, height in [(1366, 768), (1920, 1080)]:
            dialog.resize(width, height)
            self.assertTrue(dialog.desktop_shared_mouse.isChecked())

    def test_groq_provider_has_endpoint_and_key_field(self):
        dialog = self.settings()
        self.assertGreaterEqual(dialog.provider.findData(Provider.GROQ), 0)
        dialog.provider.setCurrentIndex(dialog.provider.findData(Provider.GROQ))
        for width, height in [(1366,768),(1920,1080)]:
            dialog.resize(width,height)
            self.assertEqual(dialog.endpoint.text(), "https://api.groq.com/openai/v1")
            self.assertTrue(dialog.endpoint.isReadOnly())
            self.assertTrue(dialog.secret.isEnabled())
            dialog.model.setEditText("vision-test")
            self.assertEqual(dialog.profile().provider, Provider.GROQ)

    def test_only_the_chosen_section_is_shown(self):
        dialog = self.settings()
        shown = [key for key, card in dialog.cards.items() if not card.isHidden()]
        roles = ["roles", "control_model", "senses"]
        self.assertCountEqual(shown, roles)
        self.assertEqual({card for *_, held in dialog.PAGES for card in held}, {*dialog.cards})
        for key, _, title, held in dialog.PAGES:
            dialog.index_buttons[key].click()
            QTest.qWait(10)
            shown = {k for k, card in dialog.cards.items() if not card.isHidden()}
            self.assertEqual(shown, {*roles} if key == "models" else {*held})
            self.assertEqual(dialog.tabs.isHidden(), key != "models")
            self.assertEqual(dialog.heading.text(), dialog.t(title))
            self.assertTrue(dialog.index_buttons[key].isChecked())
            self.assertEqual(dialog.scroll.verticalScrollBar().value(), 0)

    def test_the_models_page_has_five_tabs_that_cover_its_cards(self):
        dialog = self.settings()
        self.assertEqual(dialog.place, "roles")  # Which AI does what
        for index, (key, title, held) in enumerate(dialog.TABS):
            dialog.tabs.setCurrentIndex(index)
            shown = {k for k, card in dialog.cards.items() if not card.isHidden()}
            self.assertEqual((shown, dialog.place), ({*held}, key))
            self.assertIn(dialog.t(title), dialog.tabs.tabText(index))
            self.assertIs(dialog.focusWidget(), dialog.tabs)  # The arrow keys go on from here
        self.assertEqual(
            [card for *_, held in dialog.TABS for card in held], [*dialog.PAGES[0][3]]
        )
        # Another section and back: the tab is still open.
        dialog.show_section("general")
        dialog.show_section("models")
        self.assertEqual(dialog.place, "speed")
        # The search leaves only the tabs that hold what was looked for.
        dialog.search_input.setText("Flash Attention")
        visible = [i for i in range(dialog.tabs.count()) if dialog.tabs.isTabVisible(i)]
        self.assertEqual(visible, [4])
        self.assertFalse(dialog.cards["engine"].isHidden())
        dialog.search_input.setText("API key")
        self.assertIn("provider", dialog.found)
        self.assertFalse(dialog.cards["provider"].isHidden())

    def test_a_shortcut_still_reaches_its_control(self):
        dialog = self.settings()
        dialog.show_section("desktop")
        for _ in range(100):
            QTest.qWait(20)
            if dialog.access.hasFocus():
                break
        self.assertTrue(dialog.access.hasFocus())
        self.assertFalse(dialog.cards["desktop"].isHidden())
        self.assertTrue(dialog.cards["provider"].isHidden())

    def test_the_wheel_over_a_setting_never_changes_it(self):
        from PySide6.QtCore import QPoint, QPointF
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QApplication

        dialog = self.settings()
        before = (dialog.provider.currentIndex(), dialog.web_mode.currentIndex())
        for control in (dialog.provider, dialog.web_mode):
            dialog.show_section("provider" if control is dialog.provider else "tools")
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

    def test_every_section_fits_the_smallest_window(self):
        page = self.settings()
        page.resize(self.window.minimumSize())
        for key in (*page.index_buttons, *(tab for tab, *_ in page.TABS)):
            page.scroll_to(key)
            QTest.qWait(20)
            panel, view = page.scroll.widget(), page.scroll.viewport()
            self.assertLessEqual(panel.width(), view.width(), key)
            for card in page.cards.values():
                if card.isVisible():
                    self.assertLessEqual(card.minimumSizeHint().width(), card.width(), key)
            for item in page.findChildren(Toggle):  # No caption is cut or drawn over the next one
                if item.isVisible():
                    need = item.heightForWidth(item.width())
                    self.assertGreaterEqual(item.height(), need, item.accessibleName())


    def test_no_field_is_cut_at_the_edge_of_its_card(self):
        self.store.set_preference("screen_hotkey", "off")
        for language in ("th", "en"):
            self.window.t = Strings(language)
            page = self.settings()
            for fold in page.folds.values():
                fold.show()
            for width, height in ((1300, 700), (800, 700)):  # Labels made for a wide window must not stay so wide
                page.resize(width, height)
                QTest.qWait(60)
                for key in (*page.index_buttons, *(tab for tab, *_ in page.TABS)):
                    page.scroll_to(key)
                    feed, view = page.scroll.widget(), page.scroll.viewport()
                    for _ in range(40):  # The scroll bar takes some room a moment later
                        QTest.qWait(20)
                        if feed.width() <= view.width():
                            break
                    self.assertLessEqual(feed.width(), view.width(), (language, width, key))
                    for card in page.cards.values():
                        for item in card.findChildren(QWidget):
                            if item.isVisible() and isinstance(item, (QComboBox, QLineEdit, QSlider, QSpinBox, QLabel)):
                                right = item.mapTo(card, item.rect().topRight()).x()
                                self.assertLess(right, card.width() - 10, (language, width, key, item.accessibleName()))
                            if item.isVisible() and isinstance(item, QLabel) and "<" not in item.text():
                                # Qt starts a new line at a space only, and Thai has few of them
                                parts = re.split(r"[\s\u200b]", item.text())
                                need = max(map(item.fontMetrics().horizontalAdvance, parts))
                                self.assertLessEqual(need, item.contentsRect().width(), (language, item.text()))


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
