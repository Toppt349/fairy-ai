"""The icon beside the clock says what Fairy does, and the panel it opens uses the Island's own commands."""

import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from fairy import tray
from tests import test_desktop as desktop

Reason = QSystemTrayIcon.ActivationReason


class TrayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def away(self):
        """The window as it is most of the day: put away, with the icon beside the clock."""
        window = self.window()
        window.dismiss()
        return window, window.tray.panel

    def job(self, window, **about):
        """A screen job that only looks like one; gone again before the window closes."""
        window.worker = MagicMock(**{"desktop": object(), "desktop_paused": False, **about})
        self.addCleanup(setattr, window, "worker", None)
        window.tray.sync()
        return window.worker

    def click(self, item):
        QTest.mouseClick(item, Qt.MouseButton.LeftButton)

    def test_what_needs_the_user_is_told_before_anything_else(self):
        window, _ = self.away()
        self.assertEqual(tray.moment(window), "ready")
        with patch.object(window, "_live_session_active", True, create=True):
            self.assertEqual(tray.moment(window), "listen")
        worker = self.job(window, desktop=None)
        self.assertEqual(tray.moment(window), "think")
        worker.desktop = object()
        self.assertEqual(tray.moment(window), "control")
        worker.desktop_paused = True
        self.assertEqual(tray.moment(window), "pause")
        window.island.ask_confirmation("ลบไฟล์", callback=lambda ok: None)
        self.assertEqual(tray.moment(window), "ask")
        self.assertEqual(window.tray.kind, "ask")  # The Island told the icon by itself
        self.assertIn(window.t("island_needs_permission"), window.tray.toolTip())

    def test_every_moment_has_its_own_sign_at_the_smallest_size(self):
        size = QSize(16, 16)
        pictures = [tray.tray_icon(kind).pixmap(size).toImage() for kind in tray.TONES]
        for index, picture in enumerate(pictures):
            self.assertFalse(picture.isNull())
            self.assertNotIn(picture, pictures[:index])

    def test_a_press_opens_and_closes_the_panel_and_two_presses_open_the_chat(self):
        window, panel = self.away()
        window.tray.pressed(Reason.Trigger)
        self.assertTrue(panel.isVisible())
        window.tray.pressed(Reason.Trigger)
        self.assertFalse(panel.isVisible())
        window.tray.pressed(Reason.Trigger)  # The same press that closed it by taking the focus
        self.assertFalse(panel.isVisible())
        panel.closed_at -= 1
        window.tray.pressed(Reason.Context)  # The right button opens it too
        self.assertTrue(panel.isVisible())
        window.tray.pressed(Reason.DoubleClick)
        self.assertFalse(panel.isVisible())
        self.assertTrue(window.isVisible())

    def test_the_panel_closes_when_another_window_gets_the_focus(self):
        window, panel = self.away()
        panel.open_at(QRect(600, 780, 24, 24))
        QTest.qWait(20)
        self.assertTrue(panel.isActiveWindow())
        window.island.open_chat()
        QTest.qWait(20)
        self.assertFalse(panel.isVisible())

    def test_the_panel_stays_on_the_screen_on_every_side(self):
        window, panel = self.away()
        whole = self.app.primaryScreen().geometry()
        free = self.app.primaryScreen().availableGeometry()
        for x, y in ((0, 0), (whole.right() - 20, 0), (0, whole.bottom() - 20), (whole.right() - 20, whole.bottom() - 20)):
            panel.open_at(QRect(x, y, 20, 20))
            panel.rise.stop()
            panel.move(panel.place())
            self.assertTrue(free.contains(panel.geometry()), (x, y))

    def test_the_buttons_of_a_screen_job_pause_go_on_and_stop(self):
        window, panel = self.away()
        worker = self.job(window)
        window.island.step = (3, 12)
        panel.open_at(QRect(600, 780, 24, 24))
        self.assertTrue(panel.progress.isVisible())
        self.assertFalse(panel.switches.isVisible())
        self.assertFalse(panel.gear.isEnabled())
        self.click(panel.pause)
        worker.toggle_desktop_pause.assert_called_once()
        worker.desktop_paused = True
        window.tray.sync()
        self.assertEqual(panel.pause.text(), window.t("desktop_resume"))
        self.click(panel.pause)
        self.assertEqual(worker.toggle_desktop_pause.call_count, 2)
        self.assertFalse(panel.isVisible())  # The screen belongs to the job again
        panel.open_at(QRect(600, 780, 24, 24))
        self.click(panel.halt)
        worker.cancel.assert_called_once()

    def test_a_permission_is_answered_here_as_on_the_island(self):
        window, panel = self.away()
        for button, answer in ((panel.allow, True), (panel.deny, False)):
            said = []
            window.island.ask_confirmation("ลบไฟล์ “รายงาน.docx”", risk_level="high", callback=said.append)
            panel.open_at(QRect(600, 780, 24, 24))
            self.assertIn("รายงาน.docx", panel.text.text())
            self.click(button)
            self.assertEqual(said, [answer])
            self.assertFalse(panel.isVisible())
            self.assertEqual(tray.moment(window), "ready")

    def test_a_long_request_is_not_shown_cut_without_saying_so(self):
        window, panel = self.away()
        long = "ลบไฟล์ " + "รายงานประจำเดือน " * 50
        window.island.ask_confirmation(long, callback=lambda ok: None)
        panel.open_at(QRect(600, 780, 24, 24))
        self.assertTrue(panel.text.text().endswith("…"))
        self.assertFalse(panel.allow.isVisible())  # Not allowed without having been read; the chat or Island shows it
        self.assertTrue(panel.deny.isVisible())
        window.island.clear_confirmation()

    def test_the_switches_change_the_real_settings(self):
        window, panel = self.away()
        panel.open_at(QRect(600, 780, 24, 24))
        before = self.store.preference("desktop_control") == "1"
        self.click(panel.screen_control)
        self.assertEqual(self.store.preference("desktop_control") == "1", not before)
        self.assertEqual(panel.screen_control.isChecked(), not before)
        self.click(panel.web)
        self.assertEqual(self.store.preference("web_mode", "auto"), "offline")
        self.assertFalse(panel.web.isChecked())
        self.click(panel.show_island)
        self.assertFalse(window.island.isVisible())
        self.click(panel.show_island)
        self.assertTrue(window.island.isVisible())
        with patch("fairy.tray.toggle_live_session") as live:
            self.click(panel.live)
        live.assert_called_once_with(window)

    def test_new_chat_and_settings_open_the_window(self):
        window, panel = self.away()
        panel.open_at(QRect(600, 780, 24, 24))
        with patch.object(window, "new_chat") as fresh:
            self.click(panel.fresh)
        fresh.assert_called_once_with()
        self.assertTrue(window.isVisible())
        window.dismiss()
        panel.open_at(QRect(600, 780, 24, 24))
        with patch.object(window, "open_settings") as settings:
            self.click(panel.gear)
        settings.assert_called_once_with()

    def test_an_open_question_window_is_shown_instead_of_the_panel(self):
        window, panel = self.away()
        dialog = MagicMock()
        with patch("fairy.tray.QApplication", SimpleNamespace(activeModalWidget=lambda: dialog)):
            window.tray.pressed(Reason.Trigger)
        dialog.raise_.assert_called_once_with()
        self.assertFalse(panel.isVisible())


if __name__ == "__main__":
    unittest.main()
