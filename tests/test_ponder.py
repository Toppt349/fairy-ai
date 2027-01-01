"""Hard questions are worked out before Fairy answers them, apart from her character."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication

from fairy import ponder
from fairy.core import Failure, FairyError, Message
from fairy.worker import ChatWorker

HARD = "แอนสูงกว่าบี บีสูงกว่าซี ใครเตี้ยที่สุด"


class Model:
    """Works a question out when asked to, and answers otherwise."""

    def __init__(self, working, effort=""):
        self.profile = SimpleNamespace(local=True, provider=None, model="m", endpoint="e")
        self.working, self.effort, self.ponders, self.kind, self.asked = working, effort, True, "chat", []

    async def stream(self, messages, *, system=None, action_json=False):
        self.asked.append((self.kind, self.effort, system, messages))
        if system != ponder.SYSTEM:
            yield "ซีค่ะ"
        elif isinstance(self.working, Exception):
            raise self.working
        else:
            yield self.working


class Pondering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def answer(self, model, prompt=HARD, earlier=()):
        worker = ChatWorker(model, [*earlier, Message("user", prompt + "\n(โน้ต)")])
        worker.question = prompt
        steps = []
        worker.research_step.connect(steps.append)
        worker.run()
        return worker.answer(), steps

    def test_which_questions(self):
        for prompt, effort, quick, expected in (
            (HARD, "", False, True),
            (HARD, "", True, False),  # The Island is for quick answers
            (HARD, "none", False, False),
            ("คิดให้ดีก่อนตอบนะ", "none", True, True),
            (HARD, "high", False, True),
            ("สวัสดีค่ะ", "", False, False),
            ("ถืออะไรอยู่\n[กล้องรายงานว่า: a phone. ถ้าไม่มั่นใจว่าเป็นอะไรให้บอกตรง ๆ อย่าเดา]", "", False, False),
            ("สวัสดีค่ะ", "high", False, False),
        ):
            self.assertEqual(ponder.wanted(prompt, effort, quick=quick), expected, (prompt, effort, quick))

    def test_native_manual_effort_reaches_the_answer_without_a_second_pass(self):
        from fairy.core import Provider

        for effort in ("none", "low", "medium", "high", "xhigh"):
            model = Model("ANSWER: test", effort=effort)
            model.profile.provider = Provider.FAIRY
            self.answer(model)
            self.assertEqual([(kind, level) for kind, level, *_ in model.asked], [("chat", effort)])

    def test_the_answer_is_given_the_working(self):
        model = Model("1. ซี < บี < แอน\nANSWER: ซี")
        said, steps = self.answer(model, earlier=[Message("user", "ก่อนหน้า"), Message("assistant", "ค่ะ")])
        self.assertEqual((said, steps), ("ซีค่ะ", ["pondering"]))
        (kind, _, _, given), (after, _, _, final) = model.asked
        self.assertEqual((kind, after), ("other", "chat"))  # "other" is exact and does not think on top
        self.assertEqual(given[0].content, "ก่อนหน้า")
        self.assertIn("ANSWER: ซี", final[-1].content)

    def test_a_chosen_level_is_spent_on_the_question_and_not_on_the_wording(self):
        model = Model("ANSWER: ซี", effort="high")
        self.answer(model)
        self.assertEqual([(kind, effort) for kind, effort, *_ in model.asked], [("chat", "high"), ("chat", "none")])

    def test_without_an_answer_it_goes_on_as_usual(self):
        for working in ("ไม่รู้", "วน " * ponder.LONGEST + "ANSWER: ซี", FairyError(Failure.UNAVAILABLE)):
            model = Model(working)
            self.assertEqual(self.answer(model)[0], "ซีค่ะ")
            self.assertEqual(model.asked[-1][3][-1].content, HARD + "\n(โน้ต)")
            self.assertEqual(model.asked[-1][0], "chat")

    def test_a_slow_pc_is_not_kept_waiting(self):
        clock = iter(range(0, 9000, 6))
        with patch.object(ponder, "monotonic", lambda: next(clock)):
            self.answer(model := Model("ANSWER: ซี"))
        self.assertNotIn("ANSWER", model.asked[-1][3][-1].content)

    def test_a_sum_that_was_worked_out_is_not_thought_over_too(self):
        model = Model("ANSWER: 4")
        self.answer(model, "12 คูณ 3 ได้เท่าไร")
        self.assertEqual(len(model.asked), 1)


if __name__ == "__main__":
    unittest.main()
