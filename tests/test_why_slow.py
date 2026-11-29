"""What is slowing the local model down, said from facts about this PC and the engine."""

import subprocess
import unittest
from types import SimpleNamespace

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.local_llm import Stats
from fairy.local_perf_ui import PerformanceDialog
from fairy.strings import Strings
from fairy.why_slow import Facts, diagnose, gather, report
from tests import test_local_llm_ui as setup_ui

GB = 1 << 30
FINE = Facts(
    stats=Stats("NVIDIA RTX", 4.0, (36, 36), 900.0, 70.0),
    model_bytes=3 * GB,
    card_bytes=4 * GB,
    ram_free=8 * GB,
    card_free=1500 << 20,
    other_ai=(),
    preload=True,
    web_checks=False,
    memory_learning=False,
)


def codes(**changes):
    from dataclasses import replace

    return [finding.code for finding in diagnose(replace(FINE, **changes))]


class DiagnoseTests(unittest.TestCase):
    def test_a_healthy_pc_says_so(self):
        self.assertEqual(codes(), ["fine"])

    def test_each_cause_is_named(self):
        for changes, code in (
            ({"stats": None, "preload": False}, "not_loaded"),
            ({"stats": Stats("CPU", 4.0, (0, 36), 100.0, 14.0)}, "on_cpu"),
            ({"stats": Stats("NVIDIA", 4.0, (29, 43), 100.0, 40.0)}, "split"),
            ({"stats": Stats("NVIDIA", 4.0, (36, 36), 100.0, 6.0)}, "slow_writing"),
            ({"stats": Stats("NVIDIA", 40.0, (36, 36), 100.0, 60.0)}, "slow_load"),
            ({"model_bytes": 5 * GB}, "too_big"),
            ({"ram_free": 1 * GB}, "low_ram"),
            ({"stats": None, "card_free": 300 << 20}, "card_busy"),
            ({"other_ai": ("LM Studio",)}, "other_ai"),
            ({"web_checks": True}, "web_checks"),
            ({"memory_learning": True}, "memory_learning"),
        ):
            self.assertIn(code, codes(**changes), code)

    def test_a_loaded_models_own_card_use_is_not_blamed_on_others(self):
        self.assertNotIn("card_busy", codes(card_free=300 << 20))

    def test_unknown_numbers_are_not_guessed(self):
        found = codes(ram_free=None, card_free=None, card_bytes=None, model_bytes=None)
        self.assertEqual(found, ["fine"])

    def test_the_worst_comes_first(self):
        found = codes(web_checks=True, ram_free=GB, stats=Stats("CPU", 4.0, (0, 36), 100.0, 5.0))
        self.assertEqual(found[0], "on_cpu")
        self.assertEqual(found[-1], "web_checks")

    def test_the_report_reads_in_both_languages(self):
        for language in ("th", "en"):
            t = Strings(language)
            text = report(diagnose(FINE), t)
            self.assertTrue(text)
            for changes in ({"stats": None, "preload": False}, {"other_ai": ("Ollama",)}):
                from dataclasses import replace

                text = report(diagnose(replace(FINE, **changes)), t)
                self.assertNotIn("{", text)


class GatherTests(unittest.TestCase):
    def library(self):
        return SimpleNamespace(find=lambda _: None)

    def engine(self):
        return SimpleNamespace(stats=lambda: None, card_memory=lambda: None)

    def store(self):
        values = {"web_mode": "auto", "memory_on": "1", "memory_auto": "1"}
        return SimpleNamespace(
            preference=lambda k, d="": values.get(k, d),
            profile=lambda _: SimpleNamespace(model="m"),
        )

    def test_reads_other_ai_apps_and_card_memory(self):
        def run(args, **_):
            if args[0] == "tasklist":
                return SimpleNamespace(
                    stdout='"LM Studio.exe","1"\n"ollama.exe","2"\n"llama-server.exe","3"\n'
                )
            return SimpleNamespace(stdout="1200\n")

        facts = gather(self.store(), self.library(), self.engine(), run=run, ram=lambda: None)
        self.assertEqual(facts.other_ai, ("LM Studio", "Ollama"))
        self.assertEqual(facts.card_free, 1200 << 20)
        self.assertTrue(facts.web_checks and facts.memory_learning)

    def test_missing_tools_leave_facts_unknown(self):
        def run(args, **_):
            raise subprocess.SubprocessError

        facts = gather(self.store(), self.library(), self.engine(), run=run, ram=lambda: None)
        self.assertEqual((facts.other_ai, facts.card_free, facts.ram_free), ((), None, None))


class ButtonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = setup_ui.LocalSetupTests.setUp

    def test_the_button_shows_the_report(self):
        engine = SimpleNamespace(stats=lambda: None, close=lambda: None)
        dialog = PerformanceDialog(self.main, self.library, engine)
        self.addCleanup(dialog.close)
        dialog.look = lambda _: diagnose(FINE)
        dialog.why.click()
        for _ in range(200):
            if dialog.looking is None:
                break
            QTest.qWait(10)
        self.assertFalse(dialog.findings.isHidden())
        self.assertIn(dialog.t("slow_fine"), dialog.findings.text())
        self.assertTrue(dialog.why.isEnabled())

    def test_the_button_reads_the_real_database_and_this_pc(self):
        engine = SimpleNamespace(stats=lambda: None, card_memory=lambda: None, close=lambda: None)
        dialog = PerformanceDialog(self.main, self.library, engine)
        self.addCleanup(dialog.close)
        dialog.why.click()
        for _ in range(1000):
            if dialog.looking is None:
                break
            QTest.qWait(10)
        self.assertIsNone(dialog.looking)
        self.assertNotEqual(dialog.findings.text(), dialog.t("slow_failed"))
        self.assertIn(dialog.t("slow_web_checks"), dialog.findings.text())


if __name__ == "__main__":
    unittest.main()
