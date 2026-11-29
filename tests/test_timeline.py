"""What Fairy did, kept for 30 days, and undone only where that is truly possible."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy.code_tools import Workspace, WorkspaceError
from fairy.storage import Storage
from fairy.timeline import KEEP_SECONDS, Timeline
from fairy.timeline_ui import TimelineDialog
from tests import test_local_llm_ui as setup_ui

NOW = 2_000_000_000


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = Storage(self.folder / "data" / "fairy.sqlite3")
        self.addCleanup(self.store.close)
        self.project = self.folder / "project"
        self.project.mkdir()
        self.code_data = self.folder / "data" / "code"
        self.time = NOW
        self.timeline = Timeline(self.store, self.code_data, now=lambda: self.time)

    def change(self, name, content, workspace=None):
        workspace = workspace or Workspace(self.project, self.code_data)
        workspace.apply(workspace.propose_write(name, content))
        return workspace

    def only(self, kind):
        found = [e for e in self.timeline.entries() if e.kind == kind]
        self.assertEqual(len(found), 1, found)
        return found[0]


class LogTests(Base):
    def test_screen_steps_are_kept_newest_first_and_cannot_be_undone(self):
        self.timeline.goal("เปิดโน้ตแพด")
        self.time += 1
        self.timeline.step("คลิก “บันทึก”")
        found = self.timeline.entries()
        self.assertEqual([e.title for e in found], ["คลิก “บันทึก”", "เปิดโน้ตแพด"])
        self.assertEqual([e.kind for e in found], ["step", "goal"])
        self.assertFalse(any(e.undoable for e in found))

    def test_secrets_are_not_written(self):
        for text in (
            "พิมพ์ “hunter2” ใน รหัสผ่าน",
            "พิมพ์ “123456” ใน OTP",
            "พิมพ์ “abc” ใน Password",
            "พิมพ์ “sk-abcdefghijklmnopqrstuvwx”",
        ):
            self.timeline.step(text)
        self.timeline.step("เปิดเว็บ https://example.com/a?token=SECRETVALUE#frag")
        written = self.timeline.file.read_text(encoding="utf-8")
        for secret in ("hunter2", "123456", "“abc”", "sk-abcdef", "SECRETVALUE"):
            self.assertNotIn(secret, written)
        self.assertIn("https://example.com/a", written)

    def test_switched_off_records_nothing(self):
        self.store.set_preference("timeline_on", "0")
        self.timeline.step("คลิก ก")
        self.assertEqual(self.timeline.entries(), [])

    def test_old_entries_leave_and_clearing_empties_the_log(self):
        self.timeline.step("เก่า")
        self.time += KEEP_SECONDS + 10
        self.timeline.step("ใหม่")
        self.assertEqual([e.title for e in self.timeline.entries()], ["ใหม่"])
        self.assertNotIn("เก่า", self.timeline.file.read_text(encoding="utf-8"))
        self.timeline.clear()
        self.assertEqual(self.timeline.entries(), [])

    def test_a_damaged_line_is_skipped(self):
        self.timeline.step("ดี")
        with self.timeline.file.open("a", encoding="utf-8") as out:
            out.write("{broken\n[1]\n")
        self.assertEqual([e.title for e in self.timeline.entries()], ["ดี"])


class MemoryUndoTests(Base):
    def setUp(self):
        super().setUp()
        self.time = None

    def test_a_memory_fairy_added_can_be_taken_back(self):
        self.timeline = Timeline(self.store, self.code_data)
        _, row = self.store.add_memory("ชอบกาแฟ", "auto")
        self.store.add_memory("ผู้ใช้เพิ่มเอง", "user")
        entry = self.only("memory")
        self.assertTrue(entry.undoable)
        self.assertEqual(self.timeline.undo(entry), "done")
        self.assertEqual([m.text for m in self.store.memory_items()], ["ผู้ใช้เพิ่มเอง"])
        self.assertEqual(self.timeline.undo(entry), "gone")

    def test_an_edited_memory_is_left_alone(self):
        self.timeline = Timeline(self.store, self.code_data)
        _, row = self.store.add_memory("ชอบกาแฟ", "auto")
        entry = self.only("memory")
        self.store.update_memory(row, "ชอบชา")
        self.assertEqual(self.timeline.undo(entry), "changed")
        self.assertEqual([m.text for m in self.store.memory_items()], ["ชอบชา"])


class CodeUndoTests(Base):
    def setUp(self):
        super().setUp()
        self.timeline = Timeline(self.store, self.code_data)

    def test_an_edit_is_put_back_even_after_a_restart(self):
        file = self.project / "a.py"
        file.write_bytes(b"old\r\nline\r\n")
        self.change("a.py", "new\n")
        entry = self.only("code")
        self.assertIn("a.py", entry.title)
        self.assertEqual(Timeline(self.store, self.code_data).undo(entry), "done")
        self.assertEqual(file.read_bytes(), b"old\r\nline\r\n")
        self.assertFalse(self.only("code").undoable)

    def test_a_new_file_is_removed_again(self):
        self.change("sub/new.txt", "hello")
        self.assertEqual(self.timeline.undo(self.only("code")), "done")
        self.assertFalse((self.project / "sub" / "new.txt").exists())

    def test_a_file_changed_since_is_never_overwritten(self):
        file = self.project / "a.py"
        file.write_text("old", encoding="utf-8")
        self.change("a.py", "new")
        file.write_text("my own work", encoding="utf-8")
        self.assertEqual(self.timeline.undo(self.only("code")), "changed")
        self.assertEqual(file.read_text(encoding="utf-8"), "my own work")

    def test_a_removed_project_is_gone(self):
        self.change("a.py", "x")
        entry = self.only("code")
        (self.project / "a.py").unlink()
        self.project.rmdir()
        self.assertEqual(self.timeline.undo(entry), "gone")

    def test_the_code_pages_undo_skips_what_the_timeline_already_undid(self):
        file = self.project / "a.py"
        file.write_text("one", encoding="utf-8")
        workspace = self.change("a.py", "two")
        self.change("b.py", "bee", workspace)
        newest = next(e for e in self.timeline.entries() if "b.py" in e.title)
        self.timeline.undo(newest)
        self.assertEqual(workspace.undo(), "a.py")
        self.assertEqual(file.read_text(encoding="utf-8"), "one")
        with self.assertRaises(WorkspaceError):
            workspace.undo()

    def test_two_changes_in_one_second_keep_their_own_copies(self):
        file = self.project / "a.py"
        file.write_text("one", encoding="utf-8")
        with patch("fairy.code_tools.time.strftime", return_value="20300101-000000"):
            self.change("a.py", "two")
            self.change("a.py", "three")  # A new workspace counts from one again
        self.assertEqual(len([e for e in self.timeline.entries() if e.kind == "code"]), 2)


class DialogTests(Base):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dialog(self):
        self.timeline = Timeline(self.store, self.code_data)
        self.main = setup_ui.Main(self.store)
        self.addCleanup(setup_ui.shiboken6.delete, self.main)
        dialog = TimelineDialog(self.main, self.timeline)
        self.addCleanup(dialog.close)
        return dialog

    def test_only_what_can_be_undone_offers_it_and_it_asks_first(self):
        timeline = Timeline(self.store, self.code_data)
        timeline.step("คลิก ก")
        self.store.add_memory("ชอบกาแฟ", "auto")
        dialog = self.dialog()
        rows = {e.kind: i for i, e in enumerate(dialog.shown)}
        dialog.list.setCurrentRow(rows["step"])
        self.assertFalse(dialog.undo.isEnabled())
        dialog.list.setCurrentRow(rows["memory"])
        self.assertTrue(dialog.undo.isEnabled())
        self.main.answer = False
        dialog.undo.click()
        self.assertEqual(len(self.store.memory_items()), 1)
        self.main.answer = True
        dialog.undo.click()
        self.assertEqual(self.store.memory_items(), [])
        self.assertEqual(dialog.status.text(), dialog.t("timeline_done"))

    def test_the_switch_and_clearing(self):
        Timeline(self.store, self.code_data).step("คลิก ก")
        dialog = self.dialog()
        dialog.keep.setChecked(False)
        self.assertEqual(self.store.preference("timeline_on"), "0")
        dialog.wipe.click()
        self.assertEqual(dialog.shown, [])
        self.assertEqual(dialog.status.text(), dialog.t("timeline_empty"))


if __name__ == "__main__":
    unittest.main()
