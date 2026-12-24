"""The calm look (design A, 2026-12-23) and the display faults it came with fixes for."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDialogButtonBox,
    QInputDialog,
    QPlainTextEdit,
)

from fairy.appearance import DARK, LIGHT, qt_palette
from fairy.code_ui import Approval
from fairy.core import Profile, Provider
from fairy.widgets import Select, Toggle, translate_boxes
from tests import test_desktop as desktop


def contrast(one, two) -> float:
    def light(color):
        parts = (QColor(color).redF(), QColor(color).greenF(), QColor(color).blueF())
        r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((light(one), light(two)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class PaletteTests(unittest.TestCase):
    def test_words_are_readable_on_every_ground_of_both_themes(self):
        for name, p in (("dark", DARK), ("light", LIGHT)):
            for ground in (p.shell, p.surface, p.hover):
                for words in (p.text, p.muted, p.accent, p.danger):
                    with self.subTest(theme=name, ground=ground, words=words):
                        self.assertGreaterEqual(contrast(words, ground), 4.5)
            self.assertGreaterEqual(contrast(p.ink, p.accent), 4.5)

    def test_controls_without_a_style_follow_fairys_theme_and_not_windows(self):
        role = QPalette.ColorRole
        for p in (DARK, LIGHT):
            palette = qt_palette(p)
            for ground, words in (
                (role.Base, role.Text),
                (role.Window, role.WindowText),
                (role.Button, role.ButtonText),
                (role.ToolTipBase, role.ToolTipText),
                (role.Highlight, role.HighlightedText),
            ):
                self.assertGreaterEqual(contrast(palette.color(ground), palette.color(words)), 4.5)


class LookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_the_command_to_allow_has_the_colours_of_the_theme(self):
        self.store.set_preference("theme", "light")
        window = self.window()
        for kind in ("command", "edit", "project"):
            box = Approval(window, kind, "a.py", "+x = 1", False)
            self.addCleanup(box.deleteLater)
            sheet = box.findChild(QPlainTextEdit).styleSheet()
            self.assertIn(f"background: {LIGHT.surface}; color: {LIGHT.text}", sheet)
        self.assertEqual(QApplication.palette().color(QPalette.ColorRole.Text), QColor(LIGHT.text))

    def test_the_mcp_window_draws_its_switches(self):
        from fairy.mcp_client import McpRegistry
        from fairy.mcp_ui import McpDialog

        registry = McpRegistry(self.db.with_name("mcp.json"))
        window = self.window()
        dialog = McpDialog(window, registry=registry)
        self.addCleanup(dialog.deleteLater)
        switch = Toggle("เปิดใช้")
        dialog.layout().addWidget(switch)
        dialog.show()
        self.assertFalse(switch.grab().isNull())  # It paints itself with the dialog's colours

    def test_menu_titles_keep_their_ampersand(self):
        from fairy import window_tools

        window, seen = self.window(), []

        class Look(window_tools.QMenu):  # Opened for real it would wait for a choice
            def exec(self, *_):
                seen.extend(action.text() for action in self.actions())

        with patch("fairy.window_tools.QMenu", Look):
            window_tools.open_tools_menu(window)
        titles = [text for text in seen if "&" in text]
        self.assertTrue(titles)
        for text in titles:
            self.assertNotIn("&", text.replace("&&", ""))  # A single one would vanish

    def test_question_boxes_have_buttons_in_the_chosen_language(self):
        def words():
            box = QInputDialog()
            box.setLabelText("ชื่อใหม่")
            box.show()
            found = [b.text() for b in box.findChild(QDialogButtonBox).buttons()]
            box.close()
            return set(found)

        self.addCleanup(translate_boxes, "th")
        translate_boxes("th")
        self.assertEqual(words(), {"ตกลง", "ยกเลิก"})
        translate_boxes("en")
        self.assertEqual({w.replace("&", "") for w in words()}, {"OK", "Cancel"})

    def test_the_chosen_row_of_a_drop_down_is_not_black(self):
        self.store.set_preference("theme", "light")
        window = self.window()
        choice = Select(window)
        choice.addItems(["ก", "ข", "ค"])
        choice.show()
        choice.showPopup()
        QTest.qWait(30)
        view = choice.view()
        image = view.viewport().grab().toImage()
        row = view.visualRect(view.currentIndex())
        ratio = image.devicePixelRatio()
        tone = image.pixelColor(round((row.right() - 12) * ratio), round(row.center().y() * ratio))
        choice.hidePopup()
        self.assertGreater(tone.lightness(), 128)

    def test_the_send_arrow_shows_while_it_waits_for_words(self):
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "light"
        )
        window = self.window()
        self.assertEqual((window.submit.isEnabled(), window.submit.text()), (False, ""))
        off = window.submit.icon().pixmap(18, QIcon.Mode.Disabled).toImage()
        pixels = [off.pixelColor(x, y) for x in range(off.width()) for y in range(off.height())]
        drawn = [pixel for pixel in pixels if pixel.alpha() > 200]
        self.assertTrue(drawn)
        self.assertGreater(min(contrast(pixel, LIGHT.surface) for pixel in drawn), 4.5)

    def test_one_message_box_moves_between_the_greeting_and_a_chat(self):
        _, response = self.store.begin_turn(None, "ถามเรื่องหนึ่ง")
        self.store.finish_turn(response, "ตอบ", "complete")
        window = self.window()
        self.assertTrue(window.home_column.isAncestorOf(window.input))
        self.assertFalse(window.heading.isVisible())  # The greeting is the heading
        window.input.setPlainText("พิมพ์ค้างไว้")
        window.input.setFocus()
        window.conversation = self.store.conversations()[0].id
        window.render_chat()
        QApplication.processEvents()
        self.assertFalse(window.home_column.isAncestorOf(window.input))
        self.assertTrue(window.input.isVisible())
        self.assertIs(window.focusWidget(), window.input)
        self.assertEqual(window.input.toPlainText(), "พิมพ์ค้างไว้")
        self.assertEqual(window.heading.text(), window.t("chat"))
        window.new_chat()
        QApplication.processEvents()
        self.assertTrue(window.home_column.isAncestorOf(window.input))
        self.assertTrue(window.input.isVisible())
        self.assertEqual(window.heading.text(), window.t("home"))
        window.nav["memory"].click()
        window.navigate("home")
        self.assertIs(window.focusWidget(), window.input)  # Not the first suggestion

    def test_leaving_the_chat_does_not_light_up_the_microphone(self):
        window = self.window()
        window.input.setFocus()
        window.nav["memory"].click()
        QApplication.processEvents()
        self.assertIsNot(window.focusWidget(), window.mic_status)

    def test_the_strip_at_the_foot_says_what_is_on(self):
        window = self.window()
        self.assertIn("แรม", window.ram.text())
        self.assertEqual(window.camera_status.text(), window.t("camera_idle"))
        window.camera.state = "live"  # No camera is opened
        window.camera.state_changed.emit("live", "")
        self.assertEqual(window.camera_status.text(), window.t("camera_live"))
        window.camera.state = "closed"
        window.camera.state_changed.emit("closed", "")
        self.assertEqual(window.camera_status.text(), window.t("camera_idle"))
        shown = window.island_toggle.isChecked()
        window.island_toggle.click()
        self.assertEqual(
            window.island_toggle.text(), window.t("island_hidden" if shown else "island_shown")
        )
        # In a small window nothing of it is cut and what listens stays.
        window.resize(911, 512)  # 1366x768 at 150%
        QApplication.processEvents()
        self.assertEqual((window.width(), window.height()), (911, 512))
        for item in (window.model, window.mic_status, window.camera_status, window.island_toggle):
            self.assertTrue(item.isVisible())
            self.assertGreaterEqual(item.width(), item.sizeHint().width())
        self.assertEqual(window.nav_scroll.verticalScrollBar().maximum(), 0)  # One list to scroll

    def test_the_island_shows_whole_words_on_pause_and_stop_while_it_controls_the_screen(self):
        window = self.window()
        island = window.island
        window.worker = SimpleNamespace(desktop=SimpleNamespace(), desktop_paused=False)
        self.addCleanup(setattr, window, "worker", None)
        island.set_state("desktop_acting")
        window.refresh_controls()
        island.expand(True)
        desktop.until(lambda: island.phase == 1)
        self.assertFalse(island.entry.isVisibleTo(island))  # It takes no words then
        with patch("fairy.desktop_control.STOP_KEYS", "Ctrl + Alt + X"):
            island.show_model_line()
        self.assertIn(
            "Ctrl + Alt + X", island.stop_hint.text()
        )  # The way to stop is never cut short
        self.assertNotIn("…", island.stop_hint.text())
        for item in (island.pause, island.action):
            self.assertTrue(item.isVisibleTo(island))
            self.assertGreaterEqual(item.width(), item.sizeHint().width())
        window.worker = None
        window.refresh_controls()
        self.assertTrue(island.entry.isVisibleTo(island))


if __name__ == "__main__":
    unittest.main()
