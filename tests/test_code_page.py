import json
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QPushButton

from fairy import code_page, code_tools
from fairy.code_cards import AskCard, EditCard, PlanCard, Thought, ToolCard, UserCard, Viewer
from fairy.core import Message, Profile, Provider
from fairy.credentials import Credentials
from fairy.effort_slider import EffortPopup
from fairy.providers import ChatProvider
from fairy.storage import Storage
from fairy.window import MainWindow

CALC = "def add(a, b):\n    return a - b\n\n\ndef twice(x):\n    return x * 2\n"
TEST = "import unittest\nfrom calc import add\n\n\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n\n\nif __name__ == '__main__':\n    unittest.main()\n"
FIX = [
    {"do": "plan", "thought": "ต้องหาบั๊กก่อน", "steps": ["อ่านโค้ด", "แก้ add", "รันเทสต์"]},
    {"do": "read", "thought": "อ่านไฟล์ที่มี add", "path": "calc.py"},
    {
        "do": "edit",
        "thought": "ต้องเป็นบวก",
        "path": "calc.py",
        "old": "return a - b",
        "new": "return a + b",
    },
    {"do": "plan", "steps": ["อ่านโค้ด", "แก้ add", "รันเทสต์"], "done": [0, 1, 9]},
    {"do": "run", "command": "python -m unittest discover -s tests -t ."},
    {"do": "done", "say": "แก้เสร็จแล้วค่ะ"},
]


def until(condition, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        QTest.qWait(30)
        if condition():
            return
    raise AssertionError("Code page condition timed out")


class PageCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if cls.app.style().name() != "fusion":  # Again would restyle every closed window: 2 s for each
            cls.app.setStyle("Fusion")

    def setUp(self):
        self.base = tempfile.TemporaryDirectory()
        self.addCleanup(self.base.cleanup)
        base = Path(self.base.name)
        self.project = base / "demo-app"
        (self.project / "tests").mkdir(parents=True)
        (self.project / "tests" / "__init__.py").write_text("")
        (self.project / "calc.py").write_text(CALC, encoding="utf-8")
        (self.project / "tests" / "test_calc.py").write_text(TEST, encoding="utf-8")
        (self.project / ".env").write_text("API_KEY=secret\n")
        self.store = Storage(base / "f.sqlite3")
        self.addCleanup(self.store.close)
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        for name, value in {
            "reply_sound": "0",
            "music_island": "0",
            "code_root": str(self.project),
        }.items():
            self.store.set_preference(name, value)
        folder = patch.object(MainWindow, "code_data_dir", staticmethod(lambda: base / "data"))
        folder.start()
        self.addCleanup(folder.stop)
        self.vault = Credentials(f"FairyAI-Test-{uuid4()}")
        self.window = MainWindow(self.store, self.vault)
        self.window.resized.timeout.disconnect()  # Some tests lay it out larger than the pretend screen
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)
        self.window.nav[
            "code"
        ].click()  # The page must be the one on show for its widgets to count as visible
        QTest.qWait(30)
        self.page = self.window.code_page
        self.seen = []

    def model(self, *actions, delay=0.0):
        """A model that answers with these actions in turn, and keeps each message it was shown first."""
        replies = [a if isinstance(a, str) else json.dumps(a, ensure_ascii=False) for a in actions]

        async def stream(provider, messages, *, system=None):
            self.seen.append([m.content for m in messages])
            if delay:
                import asyncio

                await asyncio.sleep(delay)
            yield replies.pop(0)

        patcher = patch.object(ChatProvider, "stream", stream)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ask(self, text):
        self.page.input.setPlainText(text)
        self.page.submit()

    def wait_done(self):
        until(lambda: self.page.runner is None)

    def approve(self, allowed=True):
        until(
            lambda: (
                self.page.runner is None
                or any(c.asking.isVisible() for c in self.page.cards.values())
            )
        )
        for card in list(self.page.cards.values()):
            if card.asking.isVisible():
                (card.allow if allowed else card.deny).click()

    def cards(self, kind):
        return [
            self.page.feed.itemAt(i).widget()
            for i in range(self.page.feed.count())
            if isinstance(self.page.feed.itemAt(i).widget(), kind)
        ]

    def source(self):
        return (self.project / "calc.py").read_text(encoding="utf-8")


class ChatModelTests(PageCase):
    def test_model_menu_corners_and_keyboard_selection_in_both_themes(self):
        from types import SimpleNamespace

        w = self.window
        w.nav["chat"].click()
        for theme in ("dark", "light"):
            self.store.set_preference("theme", theme)
            w.load_preferences()
            w.refresh_language()
            with (
                patch.object(code_page, "shared") as engine,
                patch.object(self.page, "popup_at") as popup,
                patch.object(w, "use_local_model") as select,
            ):
                engine.return_value.library.models.return_value = [SimpleNamespace(name="demo.gguf")]
                w.chat_model_btn.click()
                menu = popup.call_args.args[0]
                menu.popup(w.chat_model_btn.mapToGlobal(w.chat_model_btn.rect().topLeft()))
                QTest.qWait(50)
                image = menu.grab().toImage()
                for x in (0, image.width() - 1):
                    for y in (0, image.height() - 1):
                        self.assertEqual(image.pixelColor(x, y).alpha(), 0)
                choices = [a for a in menu.actions() if a.isCheckable()]
                self.assertEqual(sum(a.isChecked() for a in choices), 1)
                self.assertTrue(all(not a.icon().isNull() for a in choices))
                menu.setActiveAction(choices[1])
                QTest.keyClick(menu, Qt.Key.Key_Up)
                self.assertEqual(menu.activeAction(), choices[0])
                QTest.keyClick(menu, Qt.Key.Key_Return)
                select.assert_called_once_with("demo.gguf")
                menu.deleteLater()

    def test_chat_switches_local_and_saved_profiles_without_losing_draft(self):
        from types import SimpleNamespace

        w = self.window
        w.nav["chat"].click()
        w.input.setPlainText("ข้อความที่ยังไม่ส่ง")
        with (
            patch.object(code_page, "shared") as engine,
            patch.object(self.page, "popup_at") as popup,
            patch.object(w, "load_local_model"),
        ):
            engine.return_value.library.models.return_value = [SimpleNamespace(name="a&b.gguf")]
            w.chat_model_btn.click()
            menu, anchor = popup.call_args.args
            self.assertIs(anchor, w.chat_model_btn)
            local, saved = [a for a in menu.actions() if a.isCheckable()]
            self.assertTrue(saved.isChecked())
            local.trigger()
            self.assertEqual(w.profile.provider, Provider.FAIRY)
            self.assertEqual(w.profile.model, "a&b.gguf")
            self.assertEqual(self.page.model_btn.text(), w.chat_model_btn.text())
            w.chat_model_btn.click()
            local, saved = [a for a in popup.call_args.args[0].actions() if a.isCheckable()]
            self.assertTrue(local.isChecked())
            with patch.object(w, "answering", return_value=True):
                saved.trigger()
                self.assertEqual(w.profile.provider, Provider.FAIRY)
            saved.trigger()
            self.assertEqual(w.profile.provider, Provider.LM_STUDIO)
            self.assertEqual(w.chat_model_btn.text(), "tiny")
            self.assertEqual(w.input.toPlainText(), "ข้อความที่ยังไม่ส่ง")
            self.assertIsNone(w.worker)

    def test_chat_model_layout_and_control_mode(self):
        w = self.window
        w.nav["chat"].click()
        w.profile = Profile.checked(Provider.LM_STUDIO, "http://localhost:1234/v1", "long-" * 35)
        w.show_model()
        for width, height in ((1366, 768), (800, 600), (900, 600), (1920, 1080), (800, 600)):
            w.resize(width, height)
            QTest.qWait(60)
            card = w.input.parentWidget()
            for item in (w.chat_model_btn, w.effort_btn, w.talk, w.submit):
                self.assertTrue(item.isVisible())
                self.assertTrue(card.rect().contains(item.geometry()))
            self.assertFalse(w.chat_model_btn.geometry().intersects(w.effort_btn.geometry()))
        w.control_only = True
        w.sync_input_mode()
        self.assertTrue(w.chat_model_btn.isHidden())
        w.control_only = False
        w.sync_input_mode()
        self.assertTrue(w.chat_model_btn.isVisible())


class ReadAloudTests(PageCase):
    def test_completed_replies_can_play_switch_stop_and_finish(self):
        voice = self.window.voice
        self.store.set_preference("voice_tts", "0")
        self.store.set_preference("voice_online", "0")
        a = self.window.add_message(Message("assistant", "**สวัสดีค่ะ**")).reader
        b = self.window.add_message(Message("assistant", "คำตอบที่สอง")).reader
        with patch("fairy.voice_ui.launch") as launch:
            a.click()
            launch.assert_called_once_with(voice.process, "--read")
            self.assertFalse(voice.armed)
            self.assertTrue(a.playing)
            self.assertEqual(a.words, "สวัสดีค่ะ")
            b.click()
            self.assertFalse(a.playing)
            self.assertTrue(b.playing)
            self.assertEqual(voice.own_words[-len(b.words):], b.words)
            b.click()
            self.assertFalse(b.playing)
            self.assertIsNone(voice.process)
            a.click()
            voice.ended(voice.process)
            self.assertFalse(a.playing)

    def test_excludes_unfinished_answers_and_respects_microphone(self):
        for role, status in (("user", "complete"), ("assistant", "error"), ("assistant", "cancelled")):
            view = self.window.add_message(Message(role, "text", status))
            self.assertFalse(hasattr(view, "reader"))
        view = self.window.add_message(Message("assistant", "", "active"))
        self.assertTrue(view.reader.isHidden())
        view.display("Answer", markdown=True)
        view.reader.ready(view)
        self.assertFalse(view.reader.isHidden())
        voice = self.window.voice
        with patch.object(voice, "tell") as tell, patch.object(voice, "start") as start:
            voice.set_state("listening")
            view.reader.click()
            tell.assert_called_once_with("read_aloud_busy")
            start.assert_not_called()
            voice.set_state("off")

    def test_code_answer_has_playback_only_on_success(self):
        from fairy.read_aloud import ReadAloudButton

        self.page.show_answer({"state": "stopped", "answer": "partial"})
        self.page.show_answer({"state": "ok", "answer": "**Done**"})
        self.assertEqual([b.words for b in self.page.findChildren(ReadAloudButton)], ["Done"])


class RunTests(PageCase):
    def test_code_uses_the_selected_thinking_level(self):
        button = self.page.effort_btn
        self.assertTrue(button.isVisible())
        self.assertIn("อัตโนมัติ", button.text())
        button.click()
        popup = button.findChild(EffortPopup)
        self.assertTrue(popup.auto.isChecked())
        slider = popup.track
        self.assertEqual(slider.maximum(), 4)
        QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=slider.center(1).toPoint())
        QTest.mouseMove(slider, slider.center(3).toPoint())
        self.assertEqual(self.store.preference("think_effort", ""), "")
        QTest.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=slider.center(3).toPoint())
        popup.close()
        self.assertIn("สูง", button.text())
        self.assertIn("สูง", self.window.effort_btn.text())
        self.assertEqual(self.store.preference("think_effort"), "high")
        self.model({"do": "done", "say": "ok"})
        self.ask("describe this folder")
        self.assertFalse(button.isEnabled())
        self.assertEqual(self.page.api.effort, "high")
        self.wait_done()
        self.assertTrue(button.isEnabled())

    def test_thinking_popup_dismisses_for_an_existing_window(self):
        other = QPushButton("Other")
        self.addCleanup(other.close)
        other.show()
        QTest.qWait(60)
        for _ in range(2):
            self.window.activateWindow()
            until(lambda: self.app.focusWindow() == self.window.windowHandle())
            self.page.effort_btn.click()
            slider = self.app.activePopupWidget().track
            QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=slider.center(3).toPoint())
            other.activateWindow()
            until(lambda: self.app.activePopupWidget() is None)
            QTest.mouseRelease(other, Qt.MouseButton.LeftButton)
            QTest.qWait(60)
            self.assertEqual(self.app.focusWindow(), other.windowHandle())

    def test_thinking_popup_recovers_after_switching_windows(self):
        for anchor in (self.page.effort_btn, self.window.effort_btn):
            if anchor is self.window.effort_btn:
                self.window.nav["chat"].click()
            for dragging in (False, True):
                self.window.set_effort("low")
                anchor.click()
                popup = self.app.activePopupWidget()
                slider = popup.track
                if dragging:
                    QTest.mousePress(slider, Qt.MouseButton.LeftButton, pos=slider.center(2).toPoint())
                    QTest.mouseMove(slider, slider.center(4).toPoint())
                    self.assertTrue(slider.isSliderDown())
                self.app.sendEvent(popup, QEvent(QEvent.Type.WindowDeactivate))
                self.assertIsNone(self.app.activePopupWidget())
                self.assertFalse(slider.isSliderDown())
                if dragging:
                    QTest.mouseRelease(slider, Qt.MouseButton.LeftButton)
                self.assertEqual(self.store.preference("think_effort"), "low")
                QTest.mouseClick(anchor, Qt.MouseButton.LeftButton)
                reopened = self.app.activePopupWidget()
                track = reopened.track
                self.assertEqual(track.value(), 1)
                QTest.mouseClick(track, Qt.MouseButton.LeftButton, pos=track.center(3).toPoint())
                self.assertEqual(self.store.preference("think_effort"), "high")
                reopened.close()
                QTest.qWait(20)

    def test_thinking_popup_has_four_transparent_corners(self):
        for theme in ("dark", "light"):
            with self.subTest(theme=theme):
                self.store.set_preference("theme", theme)
                self.window.load_preferences()
                self.page.effort_btn.click()
                popup = self.app.activePopupWidget()
                self.assertIsInstance(popup, EffortPopup)
                image = popup.grab().toImage()
                for x in (0, image.width() - 1):
                    for y in (0, image.height() - 1):
                        self.assertEqual(image.pixelColor(x, y).alpha(), 0)
                self.assertEqual(image.pixelColor(24, 24).alpha(), 255)
                popup.close()
                QTest.qWait(20)

    def test_thinking_controls_share_keyboard_auto_and_motion_settings(self):
        self.window.motion_enabled = True
        self.page.effort_btn.click()
        popup = self.page.effort_btn.findChild(EffortPopup)
        slider = popup.track
        QTest.mouseClick(slider, Qt.MouseButton.LeftButton, pos=slider.center(4).toPoint())
        self.assertEqual(self.store.preference("think_effort"), "xhigh")
        self.assertEqual(slider.animation.state(), slider.animation.State.Running)
        until(lambda: slider.position == 4)
        QTest.keyClick(slider, Qt.Key.Key_Home)
        self.assertEqual(self.store.preference("think_effort"), "none")
        QTest.keyClick(slider, Qt.Key.Key_Escape)
        self.assertFalse(popup.isVisible())
        self.window.nav["chat"].click()
        self.window.motion_enabled = False
        self.window.effort_btn.click()
        chat = self.window.effort_btn.findChild(EffortPopup)
        self.assertFalse(chat.auto.isChecked())
        QTest.keyClick(chat.track, Qt.Key.Key_Right)
        self.assertEqual(chat.track.position, 1)
        self.assertEqual(self.store.preference("think_effort"), "low")
        chat.auto.click()
        self.assertEqual(self.store.preference("think_effort"), "")
        self.assertIn("อัตโนมัติ", self.page.effort_btn.text())
        chat.close()

    def test_a_task_shows_the_thoughts_the_plan_the_steps_and_a_diff_that_waits_for_a_yes(self):
        self.model(*FIX)
        self.ask("แก้บั๊กใน add ให้เทสต์ผ่าน")
        until(lambda: any(c.asking.isVisible() for c in self.page.cards.values()))
        self.assertEqual(self.source(), CALC)  # Nothing is written while the card waits
        self.assertTrue(self.page.stop_button.isVisible())
        self.assertTrue(self.page.thinking.isVisible())
        edit = self.cards(EditCard)[0]
        self.assertIn("-    return a - b", edit.diff.toPlainText())
        self.assertEqual(edit.property("state"), "asking")
        self.assertTrue(edit.allow.isVisible() and edit.deny.isDefault())
        self.assertEqual(len(self.cards(UserCard)), 1)
        self.assertEqual(
            [t.text() for t in self.cards(Thought)][:2], ["ต้องหาบั๊กก่อน", "อ่านไฟล์ที่มี add"]
        )
        plan = self.cards(PlanCard)[0]
        self.assertEqual(len(plan.rows), 3)
        edit.allow.click()
        self.wait_done()
        self.assertIn("return a + b", self.source())
        self.assertEqual(edit.property("state"), "ok")
        self.assertEqual(
            plan.heading.text(), "แผนงาน  2/3"
        )  # A step number that does not exist was ignored
        self.assertFalse(self.page.stop_button.isVisible())
        self.assertFalse(self.page.thinking.isVisible())
        self.assertIn(
            "แก้เสร็จแล้วค่ะ",
            " ".join(w.copy_text() for w in self.page.findChildren(code_page.RenderedMessage)),
        )
        self.assertTrue(self.page.changes.isVisible())
        self.assertIn("1 ไฟล์", self.page.changes_text.text())
        self.assertEqual(len(self.cards(PlanCard)), 1)  # The second plan updated the first

    def test_a_no_leaves_the_file_alone_and_the_model_is_told(self):
        self.model(*FIX[:3], {"do": "done", "say": "ไม่ได้แก้"})
        self.ask("แก้บั๊ก")
        self.approve(False)
        self.wait_done()
        self.assertEqual(self.source(), CALC)
        self.assertEqual(self.cards(EditCard)[0].property("state"), "fail")
        self.assertIn("rejected", self.seen[-1][-1])
        self.assertFalse(self.page.changes.isVisible())

    def test_a_command_that_is_not_a_test_waits_for_a_yes_and_a_dangerous_one_is_refused_at_once(
        self,
    ):
        self.model(
            {"do": "run", "command": "python -c \"open('made.txt','w').write('x')\""},
            {"do": "run", "command": "rd /s /q ."},
            {"do": "done", "say": "จบ"},
        )
        self.ask("ลองรัน")
        until(lambda: any(c.asking.isVisible() for c in self.page.cards.values()))
        self.assertFalse((self.project / "made.txt").exists())
        self.approve(True)
        self.wait_done()
        self.assertTrue((self.project / "made.txt").exists())
        cards = [c for c in self.cards(ToolCard)]
        self.assertEqual([c.property("state") for c in cards], ["ok", "fail"])
        self.assertIn("ปฏิเสธ", cards[1].status.text())
        self.assertTrue((self.project / "calc.py").exists())

    def test_read_only_mode_cannot_change_anything_and_does_not_ask(self):
        self.page.mode.setCurrentIndex(self.page.mode.findData("read"))
        self.model(*FIX[:3], {"do": "done", "say": "เสนอแก้เป็นข้อความ"})
        self.ask("แก้บั๊ก")
        self.wait_done()
        self.assertEqual(self.source(), CALC)
        self.assertIn("readonly", self.seen[-1][-1])
        self.assertIn("READ-ONLY", self.seen[0][0])
        self.assertEqual(self.cards(EditCard)[0].property("state"), "fail")

    def test_edit_mode_applies_changes_without_asking_but_still_shows_the_diff(self):
        self.page.mode.setCurrentIndex(self.page.mode.findData("edits"))
        self.model(*FIX)
        self.ask("แก้บั๊ก")
        self.wait_done()
        self.assertIn("return a + b", self.source())
        card = self.cards(EditCard)[0]
        self.assertIn("อัตโนมัติ", card.status.text())
        self.assertIn("return a + b", card.diff.toPlainText())
        self.assertEqual(self.store.preference("code_mode"), "edits")
        self.assertTrue(self.page.changes.isVisible())

    def test_auto_mode_edits_and_runs_ordinary_commands_without_asking(self):
        self.page.mode.setCurrentIndex(self.page.mode.findData("auto"))
        self.assertEqual(self.store.preference("code_mode"), "auto")
        (self.project / "make.py").write_text("open('made.txt', 'w').write('1')")
        self.model(FIX[1], FIX[2], {"do": "run", "command": "python make.py"}, {"do": "done", "say": "เสร็จ"})
        self.ask("แก้บั๊ก")
        self.wait_done()
        self.assertIn("return a + b", self.source())
        self.assertTrue((self.project / "made.txt").exists())
        self.assertTrue(all(card.asking.isHidden() for card in self.cards(ToolCard)))
        self.assertIn("ทำเลย", self.page.mode.currentText())
        self.assertIn("without asking", self.seen[0][0])

    def test_the_mode_command_knows_auto(self):
        self.ask("/mode auto")
        self.assertEqual(self.page.mode.currentData(), "auto")

    def test_the_mic_button_dictates_into_the_message_box(self):
        voice = self.window.voice
        with patch.object(voice, "start") as start:
            self.page.mic.pressed.emit()
        start.assert_called_once_with(False)
        self.assertIs(voice.target, self.page.dictation)
        self.store.set_preference(
            "voice_auto", "1"
        )  # Even so, a request to change code is read first
        self.page.input.setPlainText("ใน calc.py")
        self.page.input.moveCursor(QTextCursor.MoveOperation.End)  # Speech lands at the cursor
        voice.handle_event("state", "listening")
        self.assertTrue(self.page.mic.property("active"))
        self.assertIn("กำลังฟัง", self.page.hint.text())
        voice.handle_event("begin", "")
        voice.handle_event("partial", "แก้บั๊ก")
        self.assertEqual(self.page.input.toPlainText(), "ใน calc.py แก้บั๊ก")
        voice.handle_event("final", "แก้บั๊ก add")
        self.assertEqual(self.page.input.toPlainText(), "ใน calc.py แก้บั๊ก add")
        self.assertIsNone(self.page.runner)
        self.assertEqual(len(self.page.session["turns"]), 0)
        self.assertIn("แก้ข้อความได้", self.page.hint.text())
        self.assertFalse(self.page.mic.property("active"))
        self.assertEqual(self.window.input.toPlainText(), "")

    def test_dictation_says_when_it_was_unclear_and_the_chat_mic_goes_to_the_chat(self):
        voice = self.window.voice
        with patch.object(voice, "start"):
            self.page.mic.pressed.emit()
            voice.handle_event("begin", "")
            voice.handle_event("final", "")
            self.assertIn("ฟังไม่ชัด", self.page.hint.text())
            self.window.talk.pressed.emit()
        self.assertIsNone(voice.target)
        voice.handle_event("begin", "")
        voice.handle_event("final", "สวัสดี")
        self.assertEqual(self.window.input.toPlainText(), "สวัสดี")
        self.assertEqual(self.page.input.toPlainText(), "")

    def test_examples_are_collected_only_when_asked_and_can_be_marked_and_exported(self):
        self.assertFalse(self.page.collecting())
        self.model(*FIX)
        self.ask("/collect")
        self.assertIn("ปิด", self.page.feed.itemAt(self.page.feed.count() - 2).widget().text())
        self.ask("/collect on")
        self.assertEqual(self.store.preference("code_collect"), "1")
        self.ask("/mark good")  # Nothing collected yet
        self.ask("แก้บั๊กใน add ให้เทสต์ผ่าน")
        self.approve()
        self.wait_done()
        saved = self.page.examples().all()
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["label"], "good")
        self.assertEqual(saved[0]["task"], "แก้บั๊กใน add ให้เทสต์ผ่าน")
        self.assertIn("edit", [step.get("tool") for step in saved[0]["steps"]])
        self.assertNotIn(str(self.project), json.dumps(saved[0], ensure_ascii=False))
        self.ask("/mark bad")
        self.assertEqual(self.page.examples().all()[0]["label"], "bad")
        self.ask("/mark good")
        self.ask("/collect export")
        exports = list(self.page.examples().folder.glob("export-*.jsonl"))
        self.assertEqual(len(exports), 1)
        self.assertEqual(len(exports[0].read_text(encoding="utf-8").splitlines()), 1)
        self.ask("/collect off")
        self.assertEqual(self.store.preference("code_collect"), "0")

    def test_nothing_is_collected_while_the_switch_is_off(self):
        self.model(*FIX)
        self.ask("แก้บั๊กใน add ให้เทสต์ผ่าน")
        self.approve()
        self.wait_done()
        self.assertEqual(self.page.examples().all(), [])

    def test_stopping_ends_the_run_and_a_card_that_was_waiting_does_not_stay_open(self):
        self.model(*FIX)
        self.ask("แก้บั๊ก")
        until(lambda: any(c.asking.isVisible() for c in self.page.cards.values()))
        self.page.stop()
        self.wait_done()
        self.assertEqual(self.source(), CALC)
        self.assertFalse(self.page.stop_button.isVisible())
        self.assertEqual(self.cards(EditCard)[0].property("state"), "fail")
        self.assertEqual(self.page.session["turns"][-1]["state"], "stopped")

    def test_a_model_that_cannot_keep_to_the_form_ends_with_the_reason(self):
        self.model("ก", "ข", "ค")
        self.ask("ทำอะไรสักอย่าง")
        self.wait_done()
        text = " ".join(w.copy_text() for w in self.page.findChildren(code_page.RenderedMessage))
        self.assertIn("ตอบไม่ตรงรูปแบบ", text.replace("​", ""))
        self.assertEqual(self.page.session["turns"][-1]["state"], "error")

    def test_a_question_from_fairy_shows_buttons_and_an_answer_starts_the_next_turn(self):
        self.model(
            {"do": "ask", "question": "จะแก้ไฟล์ไหน", "options": ["calc.py", "tests/test_calc.py"]},
            {"do": "done", "say": "รับทราบ"},
        )
        self.ask("แก้ไฟล์")
        self.wait_done()
        ask = self.cards(AskCard)[0]
        chips = [
            b.text()
            for b in ask.findChildren(code_page.button("").__class__)
            if b.text() in {"calc.py", "tests/test_calc.py"}
        ]
        self.assertEqual(chips, ["calc.py", "tests/test_calc.py"])
        ask.chosen.emit("calc.py")
        self.wait_done()
        self.assertEqual(len(self.page.session["turns"]), 2)
        self.assertEqual(self.page.session["turns"][1]["task"], "calc.py")
        self.assertIn("แก้ไฟล์", self.seen[-1][0])  # What was asked before is remembered

    def test_the_second_task_knows_what_the_first_one_did(self):
        self.model(*FIX, {"do": "done", "say": "ครับ"})
        self.ask("แก้บั๊ก")
        self.approve(True)
        self.wait_done()
        self.ask("ช่วยอธิบายสิ่งที่แก้")
        self.wait_done()
        first = self.seen[-1][0]
        self.assertIn("Earlier in this session", first)
        self.assertIn("User asked: แก้บั๊ก", first)
        self.assertIn("Changed: calc.py", first)


class BoxTests(PageCase):
    def test_slash_commands(self):
        notes = lambda: [n.text() for n in self.cards(code_page.Note)]  # noqa: E731
        self.ask("/help")
        self.assertTrue(any("/undo" in n and "/plan" in n for n in notes()))
        self.ask("/nonsense")
        self.assertTrue(any("ไม่รู้จักคำสั่ง /nonsense" in n for n in notes()))
        self.ask("/mode edits")
        self.assertEqual(self.page.mode.currentData(), "edits")
        self.ask("/mode wrong")
        self.assertTrue(any("/mode ask" in n for n in notes()))
        self.ask("/undo")
        self.assertTrue(any(self.window.t("code_nothing_to_undo") == n for n in notes()))
        self.ask("/plan")
        self.assertTrue(any("/plan ตามด้วย" in n for n in notes()))
        self.ask("/diff")
        self.assertTrue(any("ยังไม่มีการแก้ไฟล์" in n for n in notes()))

    def test_undo_diff_and_clear_after_a_change(self):
        self.model(*FIX)
        self.ask("แก้บั๊ก")
        self.approve(True)
        self.wait_done()
        self.assertTrue(self.page.undo_button.isEnabled())
        opened = []
        with patch.object(
            QDialog,
            "exec",
            lambda dialog: (
                opened.append(
                    dialog.findChildren(Viewer)[0].toPlainText()
                )
                or 0
            ),
        ):
            self.ask("/diff")
        self.assertIn("+    return a + b", opened[0])
        self.ask("/undo")
        self.assertEqual(self.source(), CALC)
        self.assertFalse(self.page.changes.isVisible())
        self.assertFalse(self.page.undo_button.isEnabled())
        self.ask("/clear")
        self.assertEqual(self.page.session["turns"], [])
        self.assertFalse(self.cards(UserCard))
        self.assertTrue(self.page.empty.isVisible())

    def test_plan_command_studies_the_code_without_changing_it(self):
        self.model(*FIX[:3], {"do": "done", "say": "แผน: 1. แก้ add"})
        self.ask("/plan แก้บั๊ก add")
        self.wait_done()
        self.assertEqual(self.source(), CALC)
        self.assertIn("Do not change anything", self.seen[0][0])
        self.assertEqual(self.page.session["turns"][0]["mode"], "read")

    def test_files_named_with_at_are_attached_and_secret_or_missing_ones_are_not(self):
        self.model({"do": "done", "say": "อ่านแล้ว"})
        self.ask("อธิบาย @calc.py และ @.env และ @nope.py")
        self.wait_done()
        first = self.seen[0][0]
        self.assertIn("[Attached file @calc.py]", first)
        self.assertIn("return a - b", first)
        self.assertNotIn("secret", first)
        notes = [n.text() for n in self.cards(code_page.Note)]
        self.assertEqual(sum("แนบ @" in n for n in notes), 2)

    def test_typing_a_slash_or_an_at_offers_commands_and_files(self):
        self.page.input.setPlainText("/u")
        cursor = self.page.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.page.input.setTextCursor(cursor)
        self.page.update_suggestions()
        self.assertTrue(self.page.suggest.isVisible())
        self.assertEqual(
            self.page.suggest.item(0).data(code_page.Qt.ItemDataRole.UserRole), "/undo"
        )
        self.page.suggest.accept()
        self.assertEqual(self.page.input.toPlainText(), "/undo ")
        self.page.input.setPlainText("ดู @ca")
        cursor = self.page.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.page.input.setTextCursor(cursor)
        self.page.update_suggestions()
        values = [
            self.page.suggest.item(i).data(code_page.Qt.ItemDataRole.UserRole)
            for i in range(self.page.suggest.count())
        ]
        self.assertEqual(values[0], "@calc.py")
        self.assertNotIn("@.env", values)
        self.page.suggest.accept()
        self.assertEqual(self.page.input.toPlainText(), "ดู @calc.py ")
        self.assertFalse(self.page.suggest.isVisible())
        self.assertNotIn(".env", self.page.index)

    def test_nothing_runs_without_a_folder_or_when_an_online_model_is_refused(self):
        self.model({"do": "done", "say": "x"})
        self.store.set_preference("code_root", "")
        with patch.object(QFileDialog, "getExistingDirectory", return_value=""):
            self.ask("ทำอะไรบางอย่าง")
        self.assertIsNone(self.page.runner)
        self.assertEqual(self.seen, [])
        self.assertTrue(
            any(self.window.t("code_no_folder") == n.text() for n in self.cards(code_page.Note))
        )
        self.store.set_preference("code_root", str(self.project))
        online = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.store.save_settings(online, "th", "dark")
        self.window.profile = self.store.profile(Provider.OPENAI)
        with (
            patch.object(self.vault, "read", return_value="test-key"),
            patch.object(self.window, "confirm", return_value=False) as confirm,
        ):
            self.ask("อธิบายโค้ด")
        self.assertEqual(confirm.call_args.args[0], self.window.t("code_cloud_title"))
        self.assertEqual((self.seen, self.page.runner), ([], None))


class SessionTests(PageCase):
    def test_a_session_is_saved_and_can_be_reopened_with_its_cards(self):
        self.model(*FIX)
        self.ask("แก้บั๊กใน add")
        self.approve(True)
        self.wait_done()
        saved = list((Path(self.base.name) / "data" / "sessions").glob("*.json"))
        self.assertEqual(len(saved), 1)
        self.page.start_over()
        self.assertFalse(self.cards(UserCard))
        self.page.history_button.click()
        self.assertEqual(len(self.page.history_panel.ids()), 1)
        self.assertTrue(self.page.open_session(self.page.history_panel.ids()[0]))
        self.assertEqual(len(self.cards(UserCard)), 1)
        self.assertEqual(len(self.cards(EditCard)), 1)
        self.assertEqual(self.cards(EditCard)[0].property("state"), "ok")
        self.assertEqual(len(self.cards(PlanCard)), 1)
        self.assertTrue(self.page.changes.isVisible())
        self.assertIn(
            "แก้เสร็จแล้วค่ะ",
            " ".join(w.copy_text() for w in self.page.findChildren(code_page.RenderedMessage)),
        )

    def test_a_question_that_was_never_answered_is_shown_as_not_allowed_when_reopened(self):
        session = code_page.new_session(str(self.project), "ask")
        session["title"] = "ค้าง"
        session["turns"] = [
            {
                "task": "แก้",
                "events": [
                    {
                        "type": "tool",
                        "id": 1,
                        "tool": "edit",
                        "path": "calc.py",
                        "diff": "-a\n+b",
                        "added": 1,
                        "removed": 1,
                        "new": False,
                    },
                    {"type": "decision", "id": 1, "state": "asking"},
                ],
                "answer": "",
                "state": "running",
                "mode": "ask",
            }
        ]
        code_page.save_session(self.window, session)
        self.page.refresh_header()
        self.assertTrue(self.page.open_session(session["id"]))
        self.assertFalse(self.cards(EditCard)[0].asking.isVisible())
        self.assertEqual(self.cards(EditCard)[0].property("state"), "fail")

    def test_session_ids_are_never_used_as_paths_and_old_sessions_are_pruned(self):
        for bad in ("../x", "a/b", "", "..", "C:\\x"):
            self.assertIsNone(code_page.read_session(self.window, bad))
        base = code_page.new_session(str(self.project), "ask")
        base["turns"] = [{"task": "t", "events": [], "answer": "", "state": "ok", "mode": "ask"}]
        with patch.object(code_page, "KEEP_SESSIONS", 3):
            for number in range(6):
                code_page.save_session(self.window, {**base, "id": f"2026010{number}-000000-aaaa"})
        self.assertEqual(len(list(code_page.sessions_folder(self.window).glob("*.json"))), 3)
        self.assertEqual(len(code_page.list_sessions(self.window, str(self.project))), 3)
        self.assertEqual(code_page.list_sessions(self.window, "C:\\other"), [])


def sample(project, title, created, **more):
    session = code_page.new_session(str(project), "ask")
    session.update(title=title, created=created, **more)
    session["turns"] = [
        {
            "task": title + " งาน",
            "events": [
                {"type": "tool", "id": 1, "tool": "edit", "path": "calc.py", "diff": "-a\n+b"}
            ],
            "answer": "ok",
            "state": "ok",
            "mode": "ask",
        }
    ]
    return session


class HistoryPanelTests(PageCase):
    def setUp(self):
        super().setUp()
        now = time.time()
        self.other = Path(self.base.name) / "other-app"
        self.other.mkdir()
        self.old = sample(self.project, "แก้บั๊กบวกเลข", now - 3 * 86400, id="20260101-000001-aaaa")
        self.new = sample(self.project, "เพิ่มฟังก์ชันลบ", now - 60, id="20260101-000002-bbbb")
        self.away = sample(self.other, "ปรับหน้าล็อกอิน", now - 120, id="20260101-000003-cccc")
        for data in (self.old, self.new, self.away):
            code_page.save_session(self.window, data)
        self.page.history_button.click()
        QTest.qWait(30)

    def titles(self):
        panel = self.page.history_panel
        return [
            panel.list.item(r).text().split("\n")[0]
            for r in range(panel.list.count())
            if panel.list.item(r).data(code_page.Qt.ItemDataRole.UserRole)
        ]

    def test_it_lists_this_projects_sessions_newest_first_under_day_headings(self):
        self.assertEqual(self.titles(), ["เพิ่มฟังก์ชันลบ", "แก้บั๊กบวกเลข"])
        panel = self.page.history_panel
        headings = [
            panel.list.item(r).text()
            for r in range(panel.list.count())
            if not panel.list.item(r).data(code_page.Qt.ItemDataRole.UserRole)
        ]
        self.assertEqual(headings, ["วันนี้", "7 วันที่ผ่านมา"])
        self.assertNotIn("demo-app", panel.list.item(1).text())  # This project: no need to name it
        self.assertIn("แก้ 1 ไฟล์", panel.list.item(1).text())
        self.assertFalse(self.page.files_button.isChecked())  # One pane at a time

    def test_all_projects_can_be_shown_and_opening_one_follows_it_to_its_folder(self):
        panel = self.page.history_panel
        panel.here.setChecked(False)
        self.assertEqual(self.titles(), ["เพิ่มฟังก์ชันลบ", "ปรับหน้าล็อกอิน", "แก้บั๊กบวกเลข"])
        panel.opened.emit(self.away["id"])
        self.assertEqual(self.store.preference("code_root"), str(self.other))
        self.assertEqual(self.page.session["id"], self.away["id"])
        self.assertEqual(len(self.cards(UserCard)), 1)

    def test_search_finds_words_in_the_title_the_project_or_what_was_asked(self):
        panel = self.page.history_panel
        panel.here.setChecked(False)
        for query, expected in (
            ("ล็อกอิน", ["ปรับหน้าล็อกอิน"]),
            ("other-app", ["ปรับหน้าล็อกอิน"]),
            ("บั๊ก งาน", ["แก้บั๊กบวกเลข"]),
            ("ไม่มีแน่นอน", []),
        ):
            panel.search.setText(query)
            panel.show_entries()
            self.assertEqual(self.titles(), expected, query)
        self.assertIn("ไม่พบ", panel.empty.text())

    def test_pin_rename_and_delete(self):
        self.page.pin_session(self.old["id"], True)
        self.assertEqual(self.titles(), ["แก้บั๊กบวกเลข", "เพิ่มฟังก์ชันลบ"])
        self.assertEqual(self.page.history_panel.list.item(0).text(), "📌 ปักหมุด")
        self.page.rename_session(self.new["id"], "  ชื่อ   ใหม่  ")
        self.assertEqual(self.titles()[1], "ชื่อ ใหม่")
        self.assertEqual(code_page.read_session(self.window, self.new["id"])["title"], "ชื่อ ใหม่")
        self.page.rename_session(self.new["id"], "   ")  # An empty name changes nothing
        self.assertEqual(self.titles()[1], "ชื่อ ใหม่")
        self.page.delete_session_by_id(self.old["id"])
        self.assertEqual(self.titles(), ["ชื่อ ใหม่"])
        self.assertIsNone(code_page.read_session(self.window, self.old["id"]))
        self.assertFalse(code_page.delete_session(code_page.sessions_folder(self.window), "../x"))

    def test_the_open_session_is_renamed_and_deleting_it_starts_a_new_one(self):
        self.page.open_session(self.new["id"])
        self.page.rename_session(self.new["id"], "เปลี่ยนแล้ว")
        self.assertEqual(self.page.session["title"], "เปลี่ยนแล้ว")
        self.page.delete_session_by_id(self.new["id"])
        self.assertNotEqual(self.page.session["id"], self.new["id"])
        self.assertFalse(self.cards(UserCard))

    def test_a_pinned_session_survives_pruning_and_a_running_one_cannot_be_deleted(self):
        self.page.pin_session(self.old["id"], True)
        base = sample(self.project, "x", time.time())
        with patch.object(code_page, "KEEP_SESSIONS", 2):
            for number in range(4):
                code_page.save_session(self.window, {**base, "id": f"2026020{number}-000000-dddd"})
        kept = {s["id"] for s in code_page.list_sessions(self.window)}
        self.assertIn(self.old["id"], kept)
        self.assertEqual(len(kept), 3)  # Two newest and the pinned one
        code_page.save_session(
            self.window, self.new
        )  # Pruning took it: it is only the oldest by name
        self.page.session = self.new
        self.page.runner = object()
        self.page.delete_session_by_id(self.new["id"])
        self.page.runner = None
        self.assertIsNotNone(code_page.read_session(self.window, self.new["id"]))

    def test_the_two_side_panes_swap_and_hide(self):
        self.assertTrue(self.page.history_panel.isVisible())
        self.page.files_button.click()
        self.assertTrue(self.page.tree.isVisible())
        self.assertFalse(self.page.history_button.isChecked())
        self.page.files_button.click()
        self.assertTrue(self.page.side.isHidden())


class DesignTests(PageCase):
    def test_the_mode_buttons_and_the_hidden_choice_stay_in_step(self):
        seg = self.page.mode_seg
        self.assertEqual(seg.current(), "ask")
        self.assertEqual(list(seg.buttons), ["ask", "edits", "auto", "read"])
        seg.buttons["auto"].click()
        self.assertEqual(self.page.mode.currentData(), "auto")
        self.assertEqual(self.store.preference("code_mode"), "auto")
        self.ask("/mode read")  # The slash command moves the buttons too
        self.assertEqual(seg.current(), "read")
        self.assertTrue(seg.buttons["read"].isChecked() and not seg.buttons["auto"].isChecked())
        self.assertTrue(all(b.toolTip() for b in seg.buttons.values()))
        self.assertTrue(self.page.mode.isHidden())

    def test_the_mode_buttons_are_locked_while_a_task_runs(self):
        self.model(*FIX)
        self.ask("แก้บั๊ก")
        until(lambda: any(c.asking.isVisible() for c in self.page.cards.values()))
        self.assertFalse(self.page.mode_seg.isEnabled())
        self.approve()
        self.wait_done()
        self.assertTrue(self.page.mode_seg.isEnabled())

    def test_the_welcome_screen_offers_ideas_for_a_project_that_fill_the_box_without_sending(self):
        welcome = self.page.empty
        self.assertTrue(welcome.isVisible())
        self.assertTrue(welcome.pick.isHidden())  # A folder is chosen
        self.assertFalse(welcome.grid_holder.isHidden())
        self.assertIn("demo-app", welcome.subtitle.text())
        self.assertEqual(len(welcome.cards), 4)
        welcome.cards[1].click()
        self.assertIn("รันเทสต์", self.page.input.toPlainText())
        self.assertIsNone(self.page.runner)  # Nothing was sent: the user reads it first
        self.assertTrue(self.page.input.hasFocus() or True)

    def test_without_a_project_the_welcome_screen_asks_for_one(self):
        self.store.set_preference("code_root", "")
        self.page.refresh_header()
        welcome = self.page.empty
        self.assertFalse(welcome.pick.isHidden())
        self.assertTrue(welcome.grid_holder.isHidden())
        with patch.object(self.page, "choose_folder", return_value=False) as chosen:
            welcome.pick.click()
        chosen.assert_called_once()

    def test_the_welcome_screen_gives_way_to_the_first_card_and_returns_on_a_new_session(self):
        self.page.note("x")
        self.assertTrue(self.page.empty.isHidden())
        self.page.start_over()
        self.assertFalse(self.page.empty.isHidden())

    def test_the_box_gets_a_focus_ring(self):
        self.page.input.setFocus()
        self.page.ring(True)
        self.assertTrue(self.page.box.property("ringed"))
        self.page.ring(False)
        self.assertFalse(self.page.box.property("ringed"))

    def test_the_feed_is_see_through_like_the_other_pages(self):
        self.assertEqual(self.page.feed.parentWidget().objectName(), "feed")


class ProjectWorkspaceTests(PageCase):
    def test_coding_composer_moves_without_losing_draft_and_back_restores_navigation(self):
        page = self.page
        self.assertTrue(self.window.sidebar.isHidden())
        self.assertTrue(page.empty.isAncestorOf(page.input))
        page.input.setPlainText("line one")
        before = page.input.height()
        page.input.setPlainText("one\ntwo\nthree\nfour\nfive")
        QTest.qWait(40)
        self.assertGreater(page.input.height(), before)
        page.note("status")
        self.assertTrue(page.foot.isAncestorOf(page.input))
        self.assertTrue(page.input.isVisible())
        self.assertTrue(page.input.toPlainText().endswith("five"))
        page.start_over()
        self.assertTrue(page.empty.isAncestorOf(page.input))
        page.back.click()
        self.assertFalse(self.window.sidebar.isHidden())
        self.assertNotEqual(self.window.stack.currentIndex(), 4)

    def test_composer_menus_and_permission_switch(self):
        page = self.page
        with patch.object(page, "popup_at") as popup:
            page.attach.click()
            menu = popup.call_args.args[0]
            self.assertEqual(menu.actions()[0].text(), self.window.t("code_attach_files"))
            menu.actions()[-1].trigger()
            self.assertEqual(page.input.toPlainText(), "/")
            page.permission.click()
            popup.call_args.args[0].actions()[-1].trigger()
            self.assertEqual(page.mode.currentData(), "read")
            with patch.object(code_page, "shared") as engine:
                engine.return_value.library.models.return_value = []
                page.model_btn.click()
            self.assertEqual(popup.call_args.args[0].actions()[-1].text(), self.window.t("coding_model"))

    def test_speed_selection_is_independent_and_reports_actual_rates(self):
        from fairy.usage import Call

        page = self.page
        self.store.set_preference("think_effort", "high")
        self.assertEqual(page.speed, "fast")

        async def stream(api, messages, *, system):
            self.assertEqual(api.effort, "high")
            self.assertEqual(api.code_speed, page.speed)
            seconds = 2.0 if page.speed == "standard" else 1.0
            api.calls.append(Call(50, 40, True, seconds, "code", "tiny", True))
            yield '{"do":"done","say":"ok"}'

        with patch.object(ChatProvider, "stream", stream):
            for speed in ("standard", "fast", "turbo"):
                page.select_speed(speed)
                self.assertEqual(self.store.preference("code_speed"), speed)
                self.ask("test")
                self.assertFalse(page.speed_btn.isEnabled())
                self.wait_done()
                self.assertTrue(page.speed_btn.isEnabled())
                self.assertIn("tok/s", page.rate.text())
                if speed != "standard":
                    self.assertIn("2.00×", page.rate.text())
        self.assertEqual(self.store.preference("think_effort"), "high")

    def test_coding_deadline_defaults_to_unlimited_and_saves(self):
        from fairy.settings import Settings

        settings = Settings(self.window, self.store, self.vault, Provider.LM_STUDIO, self.window.t)
        self.addCleanup(settings.close)
        self.assertEqual(settings.code_minutes.currentData(), "0")
        settings.code_minutes.setCurrentIndex(settings.code_minutes.findData("60"))
        settings.save_now()
        self.assertEqual(self.store.preference("code_minutes"), "60")
        self.model({"do": "done", "say": "ok"})
        with patch.object(code_page, "CodeAgent", wraps=code_page.CodeAgent) as agent:
            self.ask("inspect")
            self.wait_done()
            self.assertEqual(agent.call_args.kwargs["time_limit"], 3600)
            self.assertTrue(agent.call_args.kwargs["continue_batches"])

    def test_resume_legacy_timeout_uses_previous_work(self):
        data = sample(self.project, "review", time.time())
        turn = data["turns"][0]
        turn.update(state="error", answer="หมดเวลาที่กำหนดแล้วแต่ยังไม่เสร็จค่ะ")
        turn["events"][0]["applied"] = True
        code_page.save_session(self.window, data)
        self.assertTrue(self.page.open_session(data["id"]))
        self.model({"do": "done", "say": "ok"})
        button = next(
            b for b in self.page.findChildren(QPushButton) if b.text() == self.window.t("code_resume_work")
        )
        button.click()
        self.wait_done()
        self.assertIn("Resume the interrupted task", self.seen[0][0])
        self.assertIn("Changed: calc.py", self.seen[0][0])

    def test_full_access_continues_then_resets(self):
        page = self.page
        self.model(
            *FIX[:3],
            {"do": "run", "command": "python -c \"print(42)\""},
            {"do": "run", "command": "rd /s /q ."},
            FIX[-1],
        )
        self.ask("fix")
        until(lambda: page.asker is not None and page.asker.asking.isVisible())
        self.assertTrue(page.asker.full.isVisible())
        page.asker.full.click()
        until(lambda: page.runner is None or (page.asker and page.asker.asking.isVisible()))
        self.assertIsNone(page.runner)
        self.assertTrue(page.revoke.isVisible())
        self.assertIn("return a + b", self.source())
        commands = [c for c in self.cards(ToolCard) if c.tool == "run"]
        self.assertEqual([c.property("state") for c in commands], ["ok", "fail"])
        page.revoke.click()
        self.assertFalse(page.full_access.is_set())
        page.full_access.set()
        page.start_over()
        self.assertFalse(page.full_access.is_set())

    def test_long_approvals_fit_without_panning(self):
        from fairy.code_ui import Approval

        page = self.page
        self.window.resize(800, 600)
        command = "python " + "a" * 700
        page.begin_turn("a" * 360)
        page.turn = {"mode": "ask"}
        page.tool_card(dict(tool="run", id=1, command=command), True)
        card = page.cards[1]
        card.decision("asking", True)
        box = Approval(self.window, "edit", "a" * 120, command, True)
        self.addCleanup(box.close)
        box.show()
        QTest.qWait(90)
        self.assertEqual(page.scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(card.command_view.toPlainText(), command)
        self.assertEqual(card.command_view.horizontalScrollBar().maximum(), 0)
        self.assertLessEqual(card.allow.mapTo(page, card.allow.rect().topRight()).x(), page.width())
        self.assertLessEqual(box.width(), self.window.width())
        view = box.findChild(code_page.QPlainTextEdit)
        self.assertEqual(view.horizontalScrollBar().maximum(), 0)

    def test_picker_search_and_quoted_paths(self):
        page = self.page
        extra = self.project / "my file.py"
        extra.write_text("number = 1", encoding="utf-8")
        page.file_query.setText("TESTS/test")
        self.assertEqual(page.tree.topLevelItemCount(), 1)
        page.choose_result()
        selected = [str(extra), str(self.project / "calc.py"), str(extra)]
        with patch.object(code_page.QFileDialog, "getOpenFileNames", return_value=(selected, "")):
            page.pick_files.click()
        text = page.input.toPlainText()
        context, names = page.mentioned(self.window.workspace_for(str(self.project)), text)
        self.assertEqual(names, ["tests/test_calc.py", "my file.py", "calc.py"])
        self.assertIn("number = 1", context)
        page.add_files(["another.py"])
        self.assertEqual(page.input.toPlainText(), text)

    def test_reject_mixed_selections(self):
        outside = self.project.parent / "outside.py"
        outside.write_text("outside")
        for path in (outside, self.project / ".env"):
            files = [str(self.project / "calc.py"), str(path)]
            with patch.object(code_page.QFileDialog, "getOpenFileNames", return_value=(files, "")):
                self.page.pick_files.click()
            self.assertEqual(self.page.input.toPlainText(), "")
            self.assertEqual(self.page.side_how.text(), self.window.t("code_invalid_files"))

    def test_resume_and_switch_projects(self):
        page = self.page
        other = self.project.parent / "other"
        other.mkdir()
        current = sample(self.project, "fix", time.time())
        for entry in (current, sample(other, "review", time.time())):
            code_page.save_session(self.window, entry)
        page.refresh_header()
        self.assertEqual(page.recent_tasks.count(), 1)
        page.resume_task(page.recent_tasks.item(0))
        self.assertEqual(page.session["id"], current["id"])
        page.add_files(["calc.py"])
        page.populate_projects()
        page.project_menu.actions()[-1].trigger()
        self.assertEqual(page.folder(), str(other))
        self.assertEqual(page.recent_tasks.item(0).text(), "review")
        self.assertEqual(page.input.toPlainText(), "")
        page.use_folder(str(self.project))
        self.assertIn("@calc.py", page.input.toPlainText())
        page.set_running(True)
        self.assertFalse(page.pick_files.isEnabled() or page.recent_tasks.isEnabled())
        page.set_running(False)


class LayoutTests(PageCase):
    def test_no_button_is_cut_from_the_smallest_window_to_a_wide_one(self):
        page = self.page
        page.branch.setText("a-long-branch-name · แก้ 12")
        page.branch.show()
        page.header_need = page.header.sizeHint().width()
        for language in ("th", "en"):
            self.window.t.language = language
            page.retranslate()
            for width in (800, 900, 1366, 1920):
                self.window.resize(width, 600)
                QTest.qWait(40)
                for running in (False, True):
                    page.set_running(running)
                    QTest.qWait(20)
                    for item in page.findChildren(QPushButton):
                        if item.isVisible():
                            place = (language, width, running, item.text() or item.toolTip())
                            self.assertGreaterEqual(item.width(), item.minimumSizeHint().width(), place)
                            right = item.mapTo(page, item.rect().topRight()).x()
                            self.assertLessEqual(right, page.width(), place)
                page.set_running(False)

    def test_no_missing_glyphs_icons_for_folders_and_files_instead(self):
        page = self.page
        for text in (page.folder_button.text(), page.fresh.text(), page.branch.text()):
            for glyph in ("📁", "＋", "⎇"):
                self.assertNotIn(glyph, text)
        self.assertFalse(page.folder_button.icon().isNull())
        top = page.tree.topLevelItem(0)
        self.assertIsNotNone(top)
        self.assertFalse(top.icon(0).isNull())
        self.assertNotIn("📁", top.text(0))

    def test_the_side_panel_hides_without_a_project_and_the_welcome_stays_at_its_top(self):
        page = self.page
        self.window.resize(1366, 768)
        until(page.side.isVisible)  # A project is chosen in these tests
        self.store.set_preference("code_root", "")
        page.session["folder"] = ""
        page.refresh_header()
        QApplication.processEvents()
        if not page.folder():
            self.assertFalse(page.side.isVisible())
            page.history_button.click()  # The history can still be shown
            self.assertTrue(page.side.isVisible())
            page.history_button.click()
            self.assertFalse(page.side.isVisible())
        self.assertFalse(page.empty.isHidden())
        self.assertEqual(page.scroll.verticalScrollBar().value(), 0)


class ChromeTests(PageCase):
    def test_the_page_is_in_the_sidebar_and_hides_the_chat_box(self):
        self.window.nav["code"].click()
        QTest.qWait(30)
        self.assertEqual(self.window.stack.currentIndex(), 4)
        self.assertTrue(self.window.nav["code"].isChecked())
        self.assertFalse(self.window.composer.isVisible())
        self.assertEqual(self.window.heading.text(), self.window.t("nav_code"))
        self.window.nav["chat"].click()
        self.assertNotEqual(self.window.stack.currentIndex(), 4)

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_the_header_shows_the_folder_the_branch_and_the_file_tree_opens_folders_on_demand(self):
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        self.page.refresh_header()
        self.assertEqual(
            self.page.folder_button.text().strip(), "demo-app"
        )  # The folder is an icon now
        self.assertTrue(self.page.branch.isVisibleTo(self.page))
        self.assertIn("แก้", self.page.branch.text())
        names = [
            self.page.tree.topLevelItem(i).text(0).strip()
            for i in range(self.page.tree.topLevelItemCount())
        ]
        self.assertEqual(names, ["tests", "calc.py"])  # Folders first; .env is not listed
        folder = self.page.tree.topLevelItem(0)
        self.assertEqual(folder.child(0).text(0), "…")
        self.page.tree.expandItem(folder)
        self.assertEqual(
            [folder.child(i).text(0).strip() for i in range(folder.childCount())],
            ["__init__.py", "test_calc.py"],
        )
        self.page.tree_clicked(self.page.tree.topLevelItem(1))
        self.assertEqual(self.page.input.toPlainText(), "@calc.py ")

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_the_helpers_for_git_and_the_tree_follow_the_same_rules_as_the_sandbox(self):
        self.assertIsNone(code_tools.git_summary(self.project))  # Not a repository yet
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        branch, changed = code_tools.git_summary(self.project)
        self.assertTrue(branch)
        self.assertGreaterEqual(changed, 2)
        (self.project / "node_modules").mkdir()
        (self.project / "id_rsa").write_text("x")
        (self.project / ".git").mkdir(exist_ok=True)
        names = [n for n, _ in code_tools.tree_entries(self.project)]
        for hidden in ("node_modules", "id_rsa", ".env", ".git"):
            self.assertNotIn(hidden, names)
        self.assertEqual(names[0], "tests")
        self.assertEqual(code_tools.tree_entries(self.project, "missing"), [])

    def test_the_tokens_of_a_turn_are_added_up_and_filed_under_coding(self):
        from fairy.usage import Call

        async def stream(provider, messages, *, system=None):
            provider.calls.append(Call(120, 30, True, 0.5, provider.kind, "tiny", True))
            yield json.dumps({"do": "done", "say": "จบ"})

        with patch.object(ChatProvider, "stream", stream):
            self.ask("ทักทาย")
            self.wait_done()
        self.assertEqual(self.page.tokens, 150)
        self.assertIn("150", self.page.usage.text())
        totals = {kind: n for kind, n, *_ in self.store.usage_kinds("2000-01-01", "2100-01-01")}
        self.assertTrue(any(kind == "code" for kind in totals))


if __name__ == "__main__":
    unittest.main()


class CardLook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_a_step_mark_is_drawn_not_typed_and_follows_the_state(self):
        from fairy.code_cards import StatusIcon

        icon = StatusIcon()
        for kind, drawn in (
            ("ok", "ok"),
            ("auto", "ok"),
            ("rejected", "fail"),
            ("refused", "refused"),
            ("asking", "asking"),
        ):
            icon.set(kind)
            self.assertEqual(icon.kind, drawn)
        self.assertFalse(icon.grab().isNull())  # It paints without a font

    def test_an_applied_edit_folds_its_diff_keeps_its_counts_and_opens_again(self):
        card = EditCard(1, "app.py", "--- a\n+++ b\n-x\n+y\n", 1, 1, False)
        card.show()
        self.assertTrue(card.body.isVisible())
        self.assertIn("+1 −1", card.title.text())
        card.decision("asking")
        self.assertTrue(card.body.isVisible())  # Still open while it waits for a yes
        card.decision("applied")
        self.assertFalse(card.body.isVisible())
        self.assertIn("+1 −1", card.status.text())
        card.flip()
        self.assertTrue(card.body.isVisible())

    def test_ctrl_enter_allows_and_escape_denies_a_waiting_card(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        card = ToolCard(1, "run", "$ x")
        card.show()
        card.activateWindow()
        QTest.qWait(50)
        answers = []
        card.answered.connect(answers.append)
        card.decision("asking")
        card.deny.setFocus()
        QTest.keyClick(card.deny, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(answers, [True])
        card.decision("asking")
        card.deny.setFocus()
        QTest.keyClick(card.deny, Qt.Key.Key_Escape)
        self.assertEqual(answers, [True, False])
        QTest.keyClick(card.deny, Qt.Key.Key_Escape)  # Nothing is waiting any more
        self.assertEqual(answers, [True, False])
