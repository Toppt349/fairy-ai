"""The new look of the Code page: what was hidden or wrong before, and what the design added."""

import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from fairy import code_page
from fairy.code_cards import Card, EditCard
from tests.test_code_page import FIX, PageCase, sample, until

ROLE = Qt.ItemDataRole.UserRole


def tones(widget) -> int:
    """How many different colours a widget shows: 1 is an empty box."""
    image = widget.grab().toImage()
    return len({image.pixel(x, y) for x in range(image.width()) for y in range(image.height())})


class FaultTests(PageCase):
    def waiting(self):
        return any(c.asking.isVisible() for c in self.page.cards.values())

    def test_the_mark_that_opens_a_step_can_be_seen(self):
        card = EditCard(1, "calc.py", "-a\n+b", 1, 1, False)
        self.page.add(card)
        QTest.qWait(30)
        self.assertGreater(tones(card.toggle), 1)

    def test_code_is_shown_in_a_code_font(self):
        card = EditCard(1, "calc.py", "-a\n+b", 1, 1, False)
        self.page.add(card)
        QTest.qWait(30)
        self.assertEqual(card.diff.font().families()[0], "Cascadia Mono")

    def test_the_side_panel_does_not_touch_the_conversation(self):
        self.window.resize(1366, 768)
        QTest.qWait(60)
        gap = self.page.split.widget(1).geometry().left() - self.page.side.geometry().right()
        self.assertGreaterEqual(gap, 8)

    def test_a_slash_offers_every_command(self):
        self.page.input.setPlainText("/")
        self.page.input.moveCursor(code_page.QTextCursor.MoveOperation.End)
        self.page.update_suggestions()
        menu = self.page.suggest
        offered = [menu.item(row).data(ROLE) for row in range(menu.count())]
        self.assertEqual(offered, [command for command, _ in code_page.COMMANDS])

    def test_the_status_says_that_it_waits_for_the_user(self):
        self.model(*FIX)
        self.ask("แก้บั๊ก")
        until(self.waiting)
        self.assertIn("รอคุณ", self.page.thinking.text)
        self.assertIn("calc.py", self.page.thinking.text)
        self.approve()
        until(lambda: "รอคุณ" not in self.page.thinking.text)
        self.wait_done()

    def test_a_failure_does_not_look_like_an_answer_also_when_opened_again(self):
        self.model("ก", "ข", "ค")
        self.ask("ทำอะไรสักอย่าง")
        self.wait_done()
        self.assertEqual(self.cards(Card)[-1].property("state"), "fail")
        saved = self.page.session["id"]
        self.page.start_over()
        self.page.open_session(saved)
        self.assertEqual(self.cards(Card)[-1].property("state"), "fail")

    def test_the_lists_work_from_the_keyboard(self):
        tree = self.page.tree
        self.window.resize(1366, 768)
        until(tree.isVisible)
        self.window.activateWindow()
        tree.setCurrentItem(tree.topLevelItem(1))
        tree.setFocus()
        QTest.keyClick(tree, Qt.Key.Key_Return)
        self.assertEqual(self.page.input.toPlainText(), "@calc.py ")
        code_page.save_session(self.window, sample(self.project, "งานเก่า", time.time()))
        self.page.history_button.click()
        panel = self.page.history_panel
        until(lambda: panel.ids())
        panel.list.setCurrentRow(1)
        panel.list.setFocus()
        for key, asked in ((Qt.Key.Key_F2, "ask_rename"), (Qt.Key.Key_Delete, "ask_delete")):
            with patch.object(panel, asked) as question:
                QTest.keyClick(panel.list, key)
            self.assertEqual(question.call_args.args[0]["id"], panel.ids()[0])
        with patch.object(panel, "menu") as menu:
            self.assertTrue(panel.more.isVisible())
            panel.more.click()
        menu.assert_called_once()
        panel.list.setFocus()
        QTest.keyClick(panel.list, Qt.Key.Key_Return)
        self.assertEqual(self.page.session["title"], "งานเก่า")


class BoxTests(PageCase):
    def test_the_sentence_under_the_box_follows_the_mode_and_warns_about_the_freest_one(self):
        said = set()
        for key, item in self.page.mode_seg.buttons.items():
            item.click()
            said.add(self.page.hint.text())
            self.assertEqual(self.page.hint.text(), self.window.t(f"code_mode_{key}_what"))
            self.assertEqual(bool(self.page.hint.property("free")), key == "auto")
        self.assertEqual(len(said), 4)
        self.assertFalse(self.page.empty.isHidden())  # Choosing a mode does not take the first page away

    def test_an_opened_session_shows_the_mode_it_will_really_work_in(self):
        code_page.save_session(
            self.window, sample(self.project, "เก่า", time.time(), id="20260101-000001-aaaa", mode="auto")
        )
        self.assertEqual(self.page.mode_seg.current(), "ask")
        self.assertTrue(self.page.open_session("20260101-000001-aaaa"))
        self.assertEqual(self.page.mode_seg.current(), "auto")
        self.assertTrue(self.page.hint.property("free"))

    def test_the_buttons_for_commands_and_files_open_their_lists(self):
        page = self.page
        self.assertFalse(page.send_button.isEnabled())
        page.slash_button.click()
        self.assertEqual(page.suggest.count(), len(code_page.COMMANDS))
        self.assertFalse(page.slash_button.isEnabled())  # A command stands alone in the box
        page.input.setPlainText("ดู")
        page.input.moveCursor(code_page.QTextCursor.MoveOperation.End)
        page.at_button.click()
        self.assertEqual(page.input.toPlainText(), "ดู @")
        self.assertEqual(page.suggest.item(0).data(ROLE), "@calc.py")
        self.assertTrue(page.send_button.isEnabled())


class SideTests(PageCase):
    def wide(self):
        self.window.resize(1366, 768)
        until(self.page.side.isVisible)

    def test_the_panel_closes_and_stays_as_the_user_left_it(self):
        self.wide()
        self.page.side_close.click()
        self.assertTrue(self.page.side.isHidden())
        again = code_page.CodePage(self.window)
        self.addCleanup(again.deleteLater)
        self.assertFalse(again.files_button.isChecked() or again.history_button.isChecked())
        self.page.history_button.click()
        self.assertEqual(self.store.preference("code_side"), "history")

    def test_on_a_narrow_page_the_panel_takes_turns_with_the_conversation(self):
        page = self.page
        self.assertTrue(page.narrow)
        self.assertTrue(page.side.isHidden() and page.right.isVisible())
        page.files_button.click()
        self.assertTrue(page.side.isVisible() and page.right.isHidden())
        page.tree_clicked(page.tree.topLevelItem(1))
        self.assertTrue(page.side.isHidden() and page.right.isVisible())
        self.assertEqual(page.input.toPlainText(), "@calc.py ")
        page.input.clear()
        page.files_button.click()
        self.model(*FIX[2:3], {"do": "done", "say": "ok"})
        self.page.run_task("แก้")
        until(lambda: any(c.asking.isVisible() for c in page.cards.values()))  # Not behind the panel
        self.approve()
        self.wait_done()
        self.wide()  # And with room again it is open as before
        self.assertTrue(page.files_button.isChecked() and page.right.isVisible())


if __name__ == "__main__":
    unittest.main()
