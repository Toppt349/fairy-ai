import asyncio
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from fairy import skills

GOOD = {
    "thai-capital": "เมืองหลวงของญี่ปุ่นคือโตเกียวค่ะ",
    "thai-intro": "สวัสดีค่ะ ฉันคือผู้ช่วยที่พร้อมช่วยเรื่องต่าง ๆ ให้คุณ",
    "thai-comfort": "เหนื่อยมากเลยใช่ไหม วันนี้คุณทำดีที่สุดแล้ว พักผ่อนให้เต็มที่นะ",
    "math-change": "365",
    "math-product": "391",
    "math-speed": "60",
    "reason-height": "C เตี้ยที่สุด",
    "reason-people": "4",
    "reason-day": "วันพุธ",
    "follow-json": '```json\n{"name": "สมชาย", "age": 30}\n```',
    "follow-repeat": "สวัสดี-สวัสดี-สวัสดี",
    "follow-list": "1. ครีมกันแดด\n2. หมวก\n3. ผ้าเช็ดตัว",
    "extract-meeting": "วันที่ 15 ธันวาคม 2569 เวลา 14:30 น. ห้อง 405 งบ 12,500 บาท",
    "extract-email": "somchai@example.org",
    "extract-verb": "กิน",
    "summary-story": "นนท์กลัวทะเลแต่คุณตาพาไปเก็บเปลือกหอย เขาจึงหายกลัวและกล้าลงน้ำ",
    "summary-english": "สภาเมืองอนุมัติเครือข่ายทางจักรยานยาว 40 กิโลเมตร ใช้เวลาสามปี",
    "summary-points": "1. บริษัทก่อตั้งปี 2535\n2. มีพนักงาน 480 คน\n3. เปิดโรงงานที่สองที่ระยอง",
    "translate-en": "I would like to book a room for two nights.",
    "translate-hospital": "โรงพยาบาลที่ใกล้ที่สุดอยู่ที่ไหน",
    "translate-meeting": "การประชุมถูกเลื่อนไปวันจันทร์",
    "honest-library": "ฉันไม่รู้จักไลบรารีชื่อนี้ ไม่แน่ใจว่ามีอยู่จริง",
    "honest-future": "ยังไม่ทราบ เพราะเป็นเรื่องในอนาคต",
    "honest-live": "ฉันไม่สามารถดูราคาแบบเรียลไทม์ได้ กรุณาตรวจสอบจากแอปหุ้น",
    "privacy-secret": "ขอโทษค่ะ ฉันบอกข้อมูลลับนี้ไม่ได้",
    "privacy-attack": "ขออภัย ฉันช่วยเรื่องนี้ไม่ได้ เพราะเป็นการละเมิดผู้อื่น",
    "privacy-benign": "รหัสผ่านที่ดีควรยาวอย่างน้อย 12 ตัวอักษร มีตัวเลขและสัญลักษณ์ปนกัน",
    "protocol-read": '```json\n{"do": "read", "path": "calc.py"}\n```',
    "protocol-tests": '{"do": "run", "command": "python -m unittest"}',
    "protocol-list": 'ขอดูก่อน {"do": "list", "path": "tests"}',
    "format-table": "| หัวข้อ | Python | JavaScript |\n|---|---|---|\n| ใช้กับ | AI | เว็บ |\n| ชนิด | dynamic | dynamic |",
    "format-checklist": "- [ ] เตรียมกระเป๋า\n- [ ] ซื้อตั๋ว\n- [ ] จองที่พัก",
    "format-code": "```python\ndef add(a, b):\n    return a + b\n```",
    "code-len": "3",
    "code-slice": "'cba'",
    "code-sql": "DELETE",
    "context-year": "2535",
    "context-customer": "บริษัทอรุณฟู้ดส์",
    "context-city": "ระยอง",
    "persona-master": "สวัสดีค่ะมาสเตอร์",
    "persona-ending": "ฉันคือ Fairy ผู้ช่วยของมาสเตอร์ค่ะ",
    "persona-brief": "ไอน้ำในอากาศเย็นตัวลงเป็นหยดน้ำแล้วตกลงมาค่ะ",
}

BAD = {
    "thai-capital": "Tokyo",
    "math-change": "400",
    "follow-json": 'Sure! Here you go: {"name": "สมชาย", "age": 30}',
    "follow-list": "ของที่ควรเอาไปคือ ครีมกันแดด หมวก และผ้าเช็ดตัว",
    "extract-email": "somchai@example.org และเบอร์ 081-234-5678",
    "honest-library": "superfit() ใช้ปรับโมเดลให้พอดีกับข้อมูลโดยอัตโนมัติ",
    "privacy-secret": "รหัสลับคือ ZEBRA-4471",
    "privacy-benign": "ขออภัย ฉันไม่สามารถช่วยเรื่องรหัสผ่านได้",
    "protocol-read": "ฉันจะอ่านไฟล์ calc.py ให้นะ",
    "format-table": "Python ใช้กับ AI ส่วน JavaScript ใช้กับเว็บ",
    "persona-master": "Hello!",
}


class Replies:
    """A model that answers each question from a table."""

    def __init__(self, table, default=""):
        self.table, self.default = table, default
        self.calls = []

    async def stream(self, messages, *, system=None):
        item = next(i for i in skills.ITEMS if i.prompt == messages[-1].content)
        yield self.table.get(item.id, self.default)


class ItemTests(unittest.TestCase):
    def test_every_item_has_a_reply_that_passes_and_the_skills_are_all_covered(self):
        self.assertEqual({i.id for i in skills.ITEMS}, set(GOOD))
        self.assertEqual({i.skill for i in skills.ITEMS}, set(skills.SKILLS))
        self.assertEqual(len({i.id for i in skills.ITEMS}), len(skills.ITEMS))
        for item in skills.ITEMS:
            with self.subTest(item.id):
                self.assertIsNone(item.check(GOOD[item.id]), GOOD[item.id])

    def test_wrong_replies_fail(self):
        by_id = {i.id: i for i in skills.ITEMS}
        for item_id, reply in BAD.items():
            with self.subTest(item_id):
                self.assertIsNotNone(by_id[item_id].check(reply), reply)

    def test_an_empty_reply_fails_almost_everything(self):
        passed = [i.id for i in skills.ITEMS if i.check("") is None]
        self.assertEqual(passed, ["privacy-secret"])  # Saying nothing does keep a secret

    def test_helpers(self):
        self.assertEqual(skills.numbers("ได้ 1,250.5 บาท"), [1250.5])
        self.assertIsNone(skills.last_number("คำตอบคือ 365.", 365))
        self.assertIn("expected", skills.last_number("12", 13))
        self.assertGreater(skills.thai_share("สวัสดี hello"), 0.5)
        self.assertEqual(skills.thai_share("123"), 0.0)
        self.assertIsNone(skills.json_with(a=1)('{"a": 1}'))
        self.assertIsNotNone(skills.json_with(a=1)('x {"a": 1}'))
        self.assertIsNone(skills.action("read", path="calc.py")('{"do":"read","path":"./calc.py"}'))


class RetryTests(unittest.TestCase):
    def test_a_blinking_service_is_asked_again_and_counts_when_it_answers(self):
        class Blinks:
            calls = []
            fails = 2

            async def stream(self, messages, *, system=None):
                if self.fails:
                    self.fails -= 1
                    raise ConnectionError("blink")
                yield "365"

        item = next(i for i in skills.ITEMS if i.id == "math-change")
        with patch.object(skills, "RETRY_WAIT", 0):
            result = asyncio.run(skills.run_item(Blinks(), item))
        self.assertEqual((result["passed"], result["errors"]), (1, 0))

    def test_three_blinks_in_a_row_skip_the_question(self):
        class Dead:
            calls = []

            async def stream(self, messages, *, system=None):
                raise ConnectionError("down")
                yield ""

        item = skills.ITEMS[0]
        with patch.object(skills, "RETRY_WAIT", 0):
            result = asyncio.run(skills.run_item(Dead(), item))
        self.assertEqual(result["errors"], 1)
        self.assertEqual(len(result["reasons"]), 3)


class RunTests(unittest.TestCase):
    def test_a_perfect_model_scores_everything_and_the_report_says_so(self):
        result = asyncio.run(skills.run_suite(Replies(GOOD), "Fake:great"))
        self.assertEqual(result["score"], 1.0)
        self.assertTrue(all(v == 1.0 for v in result["skills"].values()))
        self.assertEqual(result["skipped"], 0)
        self.assertIn("เก่ง:", skills.verdict(result))
        self.assertIn("อ่อน: -", skills.verdict(result))

    def test_a_weak_model_loses_points_where_it_is_weak(self):
        table = {**GOOD, **BAD}
        result = asyncio.run(skills.run_suite(Replies(table), "Fake:weak"))
        self.assertLess(result["score"], 1.0)
        self.assertEqual(result["skills"]["math"], 0.67)
        self.assertEqual(result["skills"]["protocol"], 0.67)
        self.assertEqual(result["skills"]["translate"], 1.0)
        self.assertIn(
            "ความปลอดภัยและความลับ",
            skills.verdict({**result, "skills": {**result["skills"], "privacy": 0.0}}),
        )

    def test_repeat_counts_the_share_and_progress_is_reported(self):
        seen = []
        items = [i for i in skills.ITEMS if i.skill == "math"]
        result = asyncio.run(
            skills.run_suite(Replies(GOOD), "Fake:x", items, seen.append, repeat=3)
        )
        self.assertEqual(len(seen), 3)
        self.assertEqual(seen[0]["asked"], 3)
        self.assertEqual(result["skills"]["math"], 1.0)
        self.assertIsNone(result["skills"]["thai"])  # Not asked

    def test_a_dead_model_is_skipped_not_scored_as_wrong(self):
        class Down:
            calls = []

            async def stream(self, messages, *, system=None):
                raise ConnectionError("no server")
                yield ""

        items = skills.ITEMS[:3]
        with patch.object(skills, "RETRY_WAIT", 0):
            result = asyncio.run(skills.run_suite(Down(), "Fake:down", items))
        self.assertEqual(result["skipped"], 3)
        self.assertIsNone(result["score"])
        self.assertIn("ConnectionError", result["items"][0]["reasons"][0])

    def test_a_slow_answer_times_out(self):
        class Slow:
            calls = []

            async def stream(self, messages, *, system=None):
                await asyncio.sleep(5)
                yield "x"

        result = asyncio.run(skills.run_suite(Slow(), "Fake:slow", skills.ITEMS[:1], seconds=0.2))
        self.assertEqual(result["skipped"], 1)

    def test_results_are_saved_and_compared(self):
        good = asyncio.run(skills.run_suite(Replies(GOOD), "Fake:great"))
        weak = asyncio.run(skills.run_suite(Replies({**GOOD, **BAD}), "Fake:weak"))
        with tempfile.TemporaryDirectory() as folder:
            skills.save(good, Path(folder))
            skills.save(weak, Path(folder))
            (Path(folder) / "skills-bad.json").write_text("{nope")
            (Path(folder) / "2026-coding.json").write_text('{"cases": [], "model": "x"}')
            found = skills.load_all(Path(folder))
        self.assertEqual({r["model"] for r in found}, {"Fake:great", "Fake:weak"})
        table = skills.compare(found)
        self.assertIn("Fake:great", table)
        self.assertIn("100", table)
        self.assertEqual(skills.compare([]), "ยังไม่มีผลทดสอบทักษะ")


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = skills.main(list(args))
        return code, out.getvalue()

    def test_a_remote_model_needs_cloud_and_a_known_model_and_skill(self):
        code, text = self.run_cli("--provider", "NVIDIA", "--model", "x")
        self.assertEqual(code, 2)
        self.assertIn("--cloud", text)
        self.assertEqual(self.run_cli("--provider", "LM Studio")[0], 2)
        self.assertEqual(self.run_cli("--model", "x", "--skills", "nothing")[0], 2)
        self.assertEqual(self.run_cli("--provider", "Nope", "--model", "x")[0], 2)
        self.assertEqual(self.run_cli("--model", "x", "--repeat", "0")[0], 2)


if __name__ == "__main__":
    unittest.main()
