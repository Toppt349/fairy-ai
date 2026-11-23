import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import bench_page, evalgen, evals, skills
from fairy.code_examples import ExampleStore
from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.providers import ChatProvider
from fairy.storage import Storage
from fairy.window import MainWindow

PERFECT = {
    "thai-capital": "เมืองหลวงของญี่ปุ่นคือโตเกียวค่ะ",
}


def until(condition, timeout=40):
    end = time.time() + timeout
    while time.time() < end:
        QTest.qWait(30)
        if condition():
            return
    raise AssertionError("Bench page condition timed out")


class BenchCase(unittest.TestCase):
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
        self.use(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny")
        self.store.set_preference("reply_sound", "0")
        self.store.set_preference("music_island", "0")
        folder = patch.object(
            MainWindow, "code_data_dir", staticmethod(lambda: base / "app" / "code")
        )
        folder.start()
        self.addCleanup(folder.stop)
        self.window = MainWindow(self.store, Credentials(f"FairyAI-Test-{uuid4()}"))
        self.window.show()
        self.addCleanup(self.window.close)
        QTest.qWait(30)
        self.window.nav["bench"].click()
        QTest.qWait(30)
        self.page = self.window.bench_page
        self.results = base / "app" / "evals"

    def use(self, provider, endpoint, model):
        self.store.save_settings(Profile.checked(provider, endpoint, model), "th", "dark")

    def answer_everything(self, table=None):
        """A model whose replies come from the skill table (the good ones) and for code, from this script."""
        good = table or {}

        async def stream(provider, messages, *, system=None):
            prompt = messages[-1].content
            item = next((i for i in skills.ITEMS if i.prompt == prompt), None)
            yield good.get(item.id, "") if item else '{"do": "done", "say": "x"}'

        patcher = patch.object(ChatProvider, "stream", stream)
        patcher.start()
        self.addCleanup(patcher.stop)


class PageTests(BenchCase):
    def test_the_page_is_in_the_system_group_and_hides_the_chat_box(self):
        self.assertEqual(self.window.stack.currentIndex(), 5)
        self.assertTrue(self.window.nav["bench"].isChecked())
        self.assertTrue(self.window.composer.isHidden())
        self.assertEqual(self.window.heading.text(), "ทดสอบโมเดล")
        self.window.nav["home"].click()
        QTest.qWait(30)
        self.assertFalse(self.window.nav["bench"].isChecked())

    def test_it_shows_which_model_is_tested_and_whether_it_is_online(self):
        self.assertIn("tiny", self.page.model_label.text())
        self.assertEqual(self.page.online.text(), "ในเครื่อง")
        self.use(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big")
        self.window.load_preferences()
        self.page.refresh()
        self.assertIn("ออนไลน์", self.page.online.text())

    def test_saved_results_fill_the_tables_with_colours_and_a_detail_text(self):
        good = {"kind": "skills", "model": "A:good", "date": "2026-11-22T10:00:00", "repeat": 1,
                "score": 0.95, "skipped": 0, "seconds_per_answer": 1.5,
                "skills": {k: 1.0 for k in skills.SKILLS}, "items": []}  # fmt: skip
        weak = {**good, "model": "B:weak", "date": "2026-11-21T10:00:00", "score": 0.4,
                "skills": {**{k: 0.7 for k in skills.SKILLS}, "math": 0.0, "persona": None},
                "items": [{"id": "math-change", "skill": "math", "passed": 0, "asked": 1, "errors": 0,
                           "reasons": ["answered 400, expected 365"], "seconds": 1.0, "sample": "400"}]}  # fmt: skip
        skills.save(good, self.results)
        skills.save(weak, self.results)
        evals.save({"model": "A:good", "date": "2026-11-22T11:00:00", "passed": 5, "total": 6, "cheated": 1,
                    "seconds": 70.0, "cases": [{"id": "fix-add", "passed": True, "problems": []},
                                               {"id": "explain", "passed": False, "problems": ["answer does not mention"]}]},
                   self.results)  # fmt: skip
        self.page.refresh()
        table = self.page.skills_table
        self.assertEqual(table.rowCount(), 2)
        self.assertEqual(table.item(0, 0).text(), "A:good")  # Newest first
        self.assertEqual(table.item(0, 2).text(), "100")
        self.assertEqual(table.item(0, 2).background().color(), bench_page.GOOD)
        self.assertEqual(table.item(1, 2).background().color(), bench_page.OK)
        math_column = list(bench_page.SHORT).index("math") + 2
        self.assertEqual(table.item(1, math_column).background().color(), bench_page.BAD)
        persona_column = list(bench_page.SHORT).index("persona") + 2
        self.assertEqual(table.item(1, persona_column).text(), "-")
        table.selectRow(1)
        self.assertIn("math-change", self.page.detail.toPlainText())
        self.assertIn("answered 400", self.page.detail.toPlainText())
        code = self.page.code_table
        self.assertEqual(code.rowCount(), 1)
        self.assertEqual(code.item(0, 2).text(), "ผ่าน")
        self.assertEqual(code.item(0, 7).text(), "ไม่ผ่าน")
        self.assertEqual(code.item(0, 8).text(), "5/6")
        self.assertEqual(code.item(0, 9).text(), "1")

    def test_training_counts_and_export(self):
        made = ExampleStore(Path(self.base.name) / "app" / "trainset")
        used = ExampleStore(Path(self.base.name) / "app" / "code" / "examples")
        made.add({"id": "a", "task": "t", "label": "good"})
        made.add({"id": "b", "task": "t", "label": "bad"})
        used.add({"id": "c", "task": "t", "label": "unsure"})
        self.page.refresh()
        text = self.page.train_text.text()
        self.assertIn("ผ่าน 1", text)
        self.assertIn("ไม่ผ่าน 1", text)
        self.assertIn("ไม่แน่ใจ 1", text)
        self.page.export_made.click()
        self.assertEqual(len(list(made.folder.glob("export-*.jsonl"))), 1)
        self.assertIn("ส่งออก 1", self.page.status.text())
        self.page.export_used.click()
        self.assertIn("ยังไม่มี", self.page.status.text())


class RunTests(BenchCase):
    def test_a_skills_run_reports_progress_saves_a_result_and_shows_it(self):
        good = {i.id: "x" for i in skills.ITEMS}
        good["thai-capital"] = "เมืองหลวงของญี่ปุ่นคือโตเกียวค่ะ"
        self.answer_everything(good)
        self.page.skills_button.click()
        self.assertEqual(self.page.total, len(skills.ITEMS))
        self.assertTrue(self.page.stop_button.isVisibleTo(self.page))
        self.assertFalse(self.page.skills_button.isEnabled())
        until(lambda: self.page.runner is None)
        self.assertIn("เสร็จแล้ว", self.page.status.text())
        self.assertEqual(self.page.done, len(skills.ITEMS))
        self.assertEqual(self.page.log.count(), len(skills.ITEMS))
        self.assertTrue(self.page.skills_button.isEnabled())
        saved = skills.load_all(self.results)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["model"], "LM Studio:tiny")
        self.assertEqual(self.page.skills_table.rowCount(), 1)
        self.assertEqual(self.page.skills_table.item(0, 0).text(), "LM Studio:tiny")

    def test_a_code_run_uses_the_coding_cases_and_saves_them(self):
        self.answer_everything()
        self.page.code_button.click()
        until(lambda: self.page.runner is None, timeout=60)
        saved = evals.load_all(self.results)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["total"], len(evals.CASES))
        self.assertEqual(self.page.code_table.rowCount(), 1)

    def test_an_online_model_is_only_used_after_a_yes(self):
        self.use(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big")
        self.window.load_preferences()
        profile = self.page.profile()
        self.window.credentials.write(profile, "test-key-not-real")
        self.addCleanup(self.window.credentials.delete, profile)
        self.answer_everything()
        with patch.object(self.window, "confirm", return_value=False) as ask:
            self.page.skills_button.click()
        self.assertIsNone(self.page.runner)
        self.assertIn("integrate.api.nvidia.com", ask.call_args.args[1])
        self.assertFalse(skills.load_all(self.results))
        with patch.object(self.window, "confirm", return_value=True):
            self.page.skills_button.click()
        self.assertIsNotNone(self.page.runner)
        self.page.stop()
        until(lambda: self.page.runner is None)
        self.assertIn("หยุด", self.page.status.text())
        self.assertFalse(skills.load_all(self.results))  # A stopped run saves nothing

    def test_an_online_model_without_a_saved_key_says_so_and_does_not_start(self):
        self.use(Provider.NVIDIA, "https://integrate.api.nvidia.com/v1", "big")
        self.window.load_preferences()
        with patch.object(self.window, "confirm", return_value=True):
            self.page.skills_button.click()
        self.assertIsNone(self.page.runner)
        self.assertTrue(self.page.status.text())

    def test_without_a_model_nothing_starts(self):
        self.use(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "")
        self.window.load_preferences()
        self.page.skills_button.click()
        self.assertIsNone(self.page.runner)
        self.assertTrue(self.page.status.text())

    def test_generating_training_data_saves_verified_runs_and_skips_service_failures(self):
        self.answer_everything()
        self.page.count.setValue(5)
        self.page.generate_button.click()
        until(lambda: self.page.runner is None, timeout=60)
        made = ExampleStore(Path(self.base.name) / "app" / "trainset").all()
        self.assertEqual(len(made), 5)
        self.assertTrue(
            all(e["verified"] and e["label"] == "bad" for e in made)
        )  # This model solves nothing
        self.assertEqual(len({e["fingerprint"] for e in made}), 5)
        self.assertIn("ไม่ผ่าน 5", self.page.train_text.text())
        self.assertEqual(self.page.log.count(), 5)
        self.assertTrue(json.dumps(made[0]))
        self.assertEqual(len(evalgen.TEMPLATES) > 0, True)


class EmptyStateTests(BenchCase):
    def test_tables_without_results_show_an_explanation_instead_of_a_blank_header(self):
        self.page.refresh()
        self.assertFalse(self.page.skills_empty.isHidden())
        self.assertTrue(self.page.skills_table.isHidden())
        self.assertFalse(self.page.code_empty.isHidden())
        self.assertTrue(self.page.code_table.isHidden())
        self.assertIn("ยังไม่มีผลทดสอบ", self.page.detail.toPlainText())


if __name__ == "__main__":
    unittest.main()
