"""The new look of the Code page: what was hidden or wrong before, and what the design added."""

import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from fairy import code_page
from fairy.code_cards import (
    Card,
    CommandCard,
    EditCard,
    PlanCard,
    ReviewDialog,
    StepsFold,
    Thought,
    ToolCard,
)
from tests.test_code_page import CALC, FIX, TEST, PageCase, sample, until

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


class TurnTests(PageCase):
    refused = {"do": "run", "command": "rd /s /q ."}

    def folded(self):
        """What the finished turn shows: its fold, the steps behind it, and the one that was refused."""
        always = [c for c in self.cards(Card) if c.property("state") in {"fail", "answer"}]
        self.assertEqual(len(always), 2)
        until(lambda: not any(c.isHidden() for c in always))  # New widgets are shown by the event loop
        fold = self.cards(StepsFold)[0]
        steps = [*self.cards(ToolCard), *self.cards(PlanCard), *self.cards(Thought)]
        bad = [c for c in self.cards(CommandCard) if c.property("state") == "fail"]
        self.assertEqual(len(bad), 1)
        self.assertEqual({c for c in steps if c.isHidden()}, {*steps} - {*bad})
        self.assertIn("แก้ 1 ไฟล์", fold.text())
        fold.click()
        self.assertFalse(any(c.isHidden() for c in steps))
        fold.click()
        self.assertTrue(all(c.isHidden() for c in steps if c not in bad))

    def test_a_finished_turn_folds_but_not_what_failed_nor_the_answer(self):
        self.model(*FIX[:5], self.refused, FIX[5])
        self.ask("แก้บั๊ก")
        self.approve()
        self.wait_done()
        self.folded()
        saved = self.page.session["id"]
        self.page.start_over()
        self.page.open_session(saved)
        self.folded()

    def test_what_waits_for_a_yes_cannot_be_folded(self):
        self.model(*FIX[:3], FIX[5])
        self.ask("แก้บั๊ก")
        until(lambda: any(c.asking.isVisible() for c in self.page.cards.values()))
        card = self.cards(EditCard)[0]
        self.assertTrue(card.toggle.isHidden())
        QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=card.title.geometry().center())
        self.assertTrue(card.body.isVisible())
        self.assertTrue(self.page.goto_button.isVisible())
        self.page.input.setFocus()
        self.page.goto_button.click()
        self.assertTrue(card.deny.hasFocus())  # The safe answer, as before
        self.approve()
        self.wait_done()
        self.assertFalse(self.page.goto_button.isVisible())

    def test_a_failed_turn_stays_open_and_trying_again_only_fills_the_box(self):
        page = self.page
        self.model(*FIX[:2], "ก", "ข", "ค")
        self.ask("/plan แก้บั๊ก")
        self.wait_done()
        self.assertEqual(self.cards(StepsFold), [])
        page.input.setPlainText("กำลังเขียนอยู่")
        retry = page.findChild(QPushButton, "codeRetry")
        retry.click()
        self.assertEqual(page.input.toPlainText(), "/plan แก้บั๊ก")  # Still only a plan
        self.assertIsNone(page.runner)
        self.assertEqual(len(page.session["turns"]), 1)
        page.input.undo()
        self.assertEqual(page.input.toPlainText(), "กำลังเขียนอยู่")


class UndoFileTests(PageCase):
    def changed(self):
        """Two files changed in one turn, calc.py twice."""
        change = {"do": "edit", "path": "calc.py"}
        self.model(
            {**change, "old": "return a - b", "new": "return a + b"},
            {"do": "edit", "path": "tests/test_calc.py", "old": "class T(", "new": "class AddTest("},
            {**change, "old": "return x * 2", "new": "return x + x"},
            FIX[5],
        )
        self.page.command("/mode edits")
        self.ask("แก้สองไฟล์")
        self.wait_done()
        found = [path for path, *_ in self.page.applied_diffs()]
        self.assertEqual(found, ["calc.py", "tests/test_calc.py", "calc.py"])
        dialog = ReviewDialog(self.page, self.window.t, self.page.applied_diffs, self.page.undo_file)
        self.addCleanup(dialog.deleteLater)
        return dialog, self.project / "calc.py", self.project / "tests" / "test_calc.py"

    def test_one_file_goes_back_and_the_other_stays(self):
        dialog, calc, other = self.changed()
        self.assertEqual(dialog.files.count(), 2)
        self.assertIn("+    return a + b", dialog.view.toPlainText())
        self.assertIn("+    return x + x", dialog.view.toPlainText())
        dialog.undo_button.click()
        self.assertEqual(calc.read_text(encoding="utf-8"), CALC)
        self.assertIn("class AddTest(", other.read_text(encoding="utf-8"))
        self.assertEqual(dialog.path, "tests/test_calc.py")
        self.assertIn("1 ไฟล์", self.page.changes_text.text())
        kept = code_page.read_session(self.window, self.page.session["id"])
        self.page.open_session(kept["id"])
        self.assertEqual([path for path, *_ in self.page.applied_diffs()], ["tests/test_calc.py"])
        dialog.undo_button.click()  # Also after the session was opened again
        self.assertEqual(other.read_text(encoding="utf-8"), TEST)
        self.assertFalse(dialog.undo_button.isEnabled())
        self.assertFalse(self.page.undo_button.isEnabled())

    def test_a_file_the_user_edited_since_is_left_alone(self):
        dialog, calc, _ = self.changed()
        mine = calc.read_text(encoding="utf-8") + "# mine\n"
        calc.write_text(mine, encoding="utf-8")
        dialog.undo_button.click()
        self.assertEqual(calc.read_text(encoding="utf-8"), mine)
        self.assertEqual(dialog.said.text(), self.window.t("code_undo_changed", path="calc.py"))
        self.assertIn("2 ไฟล์", self.page.changes_text.text())


class FirstPageTests(PageCase):
    def used(self, name, day, *, there=True):
        folder = self.project.parent / name
        if there:
            folder.mkdir(exist_ok=True)
        session = code_page.new_session(str(folder), "ask")
        session.update(id=f"202611{day:02}-100000-aaaa", created=1_700_000_000 + day, turns=[{"task": "x", "events": []}])
        code_page.save_session(self.window, session)
        return str(folder)

    def test_the_latest_other_projects_are_offered_and_one_click_opens_them(self):
        old, *newer = [self.used(name, day) for day, name in enumerate(("one", "two", "three", "four"), 1)]
        self.used("gone", 9, there=False)
        self.used("demo-app", 8)  # The one that is open
        self.used("four", 7)
        found = [folder for folder, _ in code_page.recent_projects(self.window, str(self.project))]
        self.assertEqual(found, newer[::-1])
        self.assertNotIn(old, found)
        self.page.refresh_header()
        welcome = self.page.empty
        self.assertEqual([c.name.text() for c in welcome.recent], ["four", "three", "two"])
        welcome.recent[1].click()
        self.assertEqual(self.page.folder(), newer[1])
        self.assertIn("three", welcome.subtitle.text())
        self.assertIn("demo-app", [c.name.text() for c in welcome.recent])

    def test_a_new_session_starts_at_the_top_of_the_first_page(self):
        page, bar = self.page, self.page.scroll.verticalScrollBar()
        self.window.resize(800, 600)
        # The compact composer now fits at 800x600. Keep a scrollable welcome for this regression.
        page.scroll.setMaximumHeight(260)
        for day, name in enumerate(("one", "two", "three"), 1):
            self.used(name, day)
        for number in range(40):
            page.note(str(number))
        until(lambda: bar.value() > 300)
        page.start_over()
        until(lambda: 0 < bar.maximum() < 300)
        self.assertEqual(bar.value(), 0)
        for number in range(40):  # And the new conversation is followed again
            page.note(str(number))
        until(lambda: bar.value() > 300 and bar.value() == bar.maximum())

    def test_without_a_project_there_is_one_way_to_choose_it_and_never_none(self):
        page = self.page
        self.store.set_preference("code_root", "")
        page.start_over()
        self.assertFalse(page.empty.pick.isHidden())
        self.assertTrue(page.folder_button.isHidden())
        page.note("x")  # The first page is gone, so the header must offer the folder
        self.assertFalse(page.folder_button.isHidden())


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
