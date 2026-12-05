import asyncio
import unittest

from fairy import plans


class Parse(unittest.TestCase):
    def test_numbering_and_bullets_are_removed(self):
        text = "1. เปิด Calculator\n2) คำนวณ 125 คูณ 8\n- เปิด Notepad\n• พิมพ์ผลลัพธ์\n"
        self.assertEqual(
            plans.parse(text), ["เปิด Calculator", "คำนวณ 125 คูณ 8", "เปิด Notepad", "พิมพ์ผลลัพธ์"]
        )

    def test_too_few_too_many_or_empty_is_no_plan(self):
        self.assertIsNone(plans.parse("1. เปิดแอป"))
        self.assertIsNone(plans.parse("\n".join(f"{n}. step {n}" for n in range(1, 9))))
        self.assertIsNone(plans.parse(""))
        self.assertIsNone(plans.parse(None))

    def test_a_long_line_is_cut(self):
        (first, _) = plans.parse("1. " + "x" * 400 + "\n2. y")
        self.assertEqual(len(first), 140)


class Wanted(unittest.TestCase):
    def test_only_goals_with_several_parts(self):
        self.assertTrue(plans.wanted('เปิด Calculator คำนวณ 125 คูณ 8 แล้วเปิด Notepad พิมพ์ว่า "x"'))
        self.assertTrue(plans.wanted("open Chrome and then search for coffee"))
        self.assertFalse(plans.wanted("เปิด Notepad"))
        self.assertFalse(plans.wanted(""))


class Provider:
    def __init__(self, parts, slow=False):
        self.parts, self.slow = parts, slow

    async def stream(self, messages, system=""):
        if self.slow:
            await asyncio.sleep(5)
        for part in self.parts:
            yield part


class Make(unittest.TestCase):
    def test_a_plan_comes_back_or_none(self):
        self.assertEqual(asyncio.run(plans.make(Provider(["1. a\n", "2. b"]), "g")), ["a", "b"])
        self.assertIsNone(asyncio.run(plans.make(Provider(["no list here"]), "g")))
        old, plans.ASK_SECONDS = plans.ASK_SECONDS, 0.05
        try:
            self.assertIsNone(asyncio.run(plans.make(Provider(["1. a\n2. b"], slow=True), "g")))
        finally:
            plans.ASK_SECONDS = old


if __name__ == "__main__":
    unittest.main()
