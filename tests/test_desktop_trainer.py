"""Tests for self-learning screen-control playbooks, task families, scrubbing and SFT export."""

from __future__ import annotations

import ast
import contextlib
import dataclasses
import io
import json
import tempfile
import unittest
from pathlib import Path

from fairy import desktop_learning, desktop_trainer
from fairy.desktop_learning import EXAMPLES, HINTS, TASK_HINTS, TASKS, guidance, task_family
from fairy.desktop_trainer import (
    PlaybookRecord,
    build_playbook,
    contains_secret,
    export_sft_jsonl,
    format_playbook_guidance,
    infer_app_hint,
    retrieve_playbooks,
    sanitize_text,
)
from fairy.storage import Storage


def _seed_playbook_row(store: Storage, playbook: dict, *, uses: int = 1, now: int = 1_700_000_000) -> None:
    """Insert a playbook into `store` whether or not `Storage.save_desktop_playbook` is wired yet."""
    saver = getattr(store, "save_desktop_playbook", None)
    if callable(saver):
        row_id = saver(playbook)
        if uses > 1 and row_id is not None:
            with store.db:
                store.db.execute("UPDATE desktop_playbooks SET uses = ? WHERE id = ?", (uses, row_id))
        return
    with store.db:
        store.db.execute(
            """
            CREATE TABLE IF NOT EXISTS desktop_playbooks (
                id INTEGER PRIMARY KEY,
                family TEXT NOT NULL,
                app_hint TEXT NOT NULL DEFAULT '',
                goal TEXT NOT NULL,
                steps TEXT NOT NULL,
                steps_count INTEGER NOT NULL DEFAULT 1,
                seconds REAL NOT NULL DEFAULT 0,
                uses INTEGER NOT NULL DEFAULT 1,
                verified INTEGER NOT NULL DEFAULT 0,
                created INTEGER NOT NULL,
                last_used INTEGER NOT NULL
            )
            """
        )
        store.db.execute(
            "INSERT INTO desktop_playbooks(family, app_hint, goal, steps, steps_count, seconds, uses, "
            "verified, created, last_used) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                playbook["family"],
                playbook["app_hint"],
                playbook["goal"],
                json.dumps(playbook["steps"], ensure_ascii=False),
                playbook["steps_count"],
                playbook["seconds"],
                uses,
                int(bool(playbook["verified"])),
                now,
                now,
            ),
        )


def _run_cli(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = desktop_trainer.main(argv)
    return code, buf.getvalue()


class QtFreeArchitectureTests(unittest.TestCase):
    def test_modules_do_not_import_qt(self) -> None:
        for mod in (desktop_learning, desktop_trainer):
            source = Path(mod.__file__).read_text(encoding="utf-8")
            tree = ast.parse(source)
            imported = {
                alias.name
                for node in ast.walk(tree)
                if isinstance(node, ast.Import)
                for alias in node.names
            } | {
                node.module or ""
                for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom)
            }
            for name in imported:
                self.assertNotIn("PySide6", name, f"{mod.__name__} imported {name}")
                self.assertNotIn("shiboken6", name, f"{mod.__name__} imported {name}")


class DesktopLearningFamilyTests(unittest.TestCase):
    def test_existing_families_remain_backward_compatible(self) -> None:
        self.assertEqual(task_family("ค้นหากาแฟ"), "search")
        self.assertEqual(task_family("open Chrome and search for python"), "search")
        self.assertEqual(task_family("พิมพ์ว่า สวัสดีมาสเตอร์"), "text")
        self.assertEqual(task_family("type Meeting notes"), "text")
        self.assertEqual(task_family("เปิด Notepad"), "navigate")
        self.assertEqual(task_family("สลับไปหน้า History"), "navigate")
        self.assertEqual(task_family("คำนวณ 125 คูณ 8"), "general")

    def test_expanded_complex_families(self) -> None:
        # multi_app wins first whenever multiple apps or explicit cross-app transitions appear
        self.assertEqual(
            task_family('เปิด Calculator คำนวณ 125 คูณ 8 แล้วเปิด Notepad พิมพ์ว่า "ผลลัพธ์"'),
            "multi_app",
        )
        self.assertEqual(task_family("คัดลอกข้อความจาก Chrome ไปวางใน Notepad"), "multi_app")
        self.assertEqual(task_family("copy total from Excel to Notepad"), "multi_app")
        self.assertEqual(task_family("เปิด Explorer จากนั้นไปที่ Notepad"), "multi_app")

        # edit
        self.assertEqual(task_family("แก้ไขข้อความในเอกสาร"), "edit")
        self.assertEqual(task_family("แทนที่คำว่า draft ด้วย final"), "edit")
        self.assertEqual(task_family("ลบคำซ้ำในย่อหน้าแรก"), "edit")
        self.assertEqual(task_family("เปลี่ยนคำว่า รอตรวจสอบ เป็น เสร็จสมบูรณ์"), "edit")
        self.assertEqual(task_family("replace 2026 with 2027"), "edit")

        # media
        self.assertEqual(task_family("เล่นเพลงชิล ๆ บน Spotify"), "media")
        self.assertEqual(task_family("เปิดคลิปแมวใน YouTube"), "media")
        self.assertEqual(task_family("หยุดเพลงชั่วคราว"), "media")
        self.assertEqual(task_family("play video on youtube"), "media")

        # settings
        self.assertEqual(task_family("ตั้งค่าเสียงลำโพง"), "settings")
        self.assertEqual(task_family("เปิดโหมดมืด"), "settings")
        self.assertEqual(task_family("toggle dark mode in settings"), "settings")
        self.assertEqual(task_family("open preferences"), "settings")

    def test_guidance_includes_hint_lessons_and_example_for_all_families(self) -> None:
        all_families = (*TASKS.keys(), "general")
        for family in all_families:
            self.assertIn(family, TASK_HINTS)
            text = guidance(family, [(family, "repeat_blocked", 2), ("general", "unchanged", 1)])
            self.assertIn(TASK_HINTS[family], text)
            self.assertIn(HINTS["repeat_blocked"], text)
            if family in EXAMPLES:
                self.assertIn(EXAMPLES[family], text)
        # Unknown family falls back cleanly without KeyError
        self.assertIn(TASK_HINTS["general"], guidance("unknown_family", []))


class SecretAndPiiTests(unittest.TestCase):
    def test_contains_secret_detects_keys_tokens_and_secret_fields(self) -> None:
        positives = (
            "sk-proj-1234567890abcdefghijKLMNOP",
            "AIzaSyD-1234567890abcdefGHIJKLMN",
            "nvapi-1234567890abcdefghijKLMNOP",
            "ghp_1234567890abcdefghijklmnopQR",
            "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abc123def456",
            "0123456789abcdef0123456789abcdef",
            "กรอกรหัสผ่าน 123456",
            "ใส่รหัส OTP ที่ได้รับ",
            "Enter your password",
            "Enter passcode",
            "Copy API key and secret token",
            "CVV 842",
        )
        for sample in positives:
            with self.subTest(sample=sample):
                self.assertTrue(contains_secret(sample))

        negatives = (
            "เปิด Notepad แล้วพิมพ์ว่า สวัสดีมาสเตอร์ Fairy",
            "เปิด Calculator คำนวณ 125 คูณ 8",
            "เปิด YouTube แล้วค้นหา lo-fi hip hop",
            "เปลี่ยนปี 2026 เป็น 2027",
            "",
        )
        for sample in negatives:
            with self.subTest(sample=sample):
                self.assertFalse(contains_secret(sample))

    def test_sanitize_text_redacts_pii_and_tokens_while_keeping_normal_numbers(self) -> None:
        raw = (
            "ส่งเมลไปที่ alice.dev@example.co.th เบอร์ 081-234-5678 หรือ +66 89 111 2233 "
            "บัตร 4532-0151-1283-0366 key sk-abcdefgh1234567890ijklmnop ปี 2027 จำนวน 1000"
        )
        cleaned = sanitize_text(raw)
        self.assertIn("<EMAIL>", cleaned)
        self.assertNotIn("alice.dev@example.co.th", cleaned)
        self.assertEqual(cleaned.count("<PHONE>"), 2)
        self.assertNotIn("081-234-5678", cleaned)
        self.assertNotIn("111 2233", cleaned)
        self.assertIn("<NUMBER>", cleaned)
        self.assertNotIn("4532-0151-1283-0366", cleaned)
        self.assertIn("<SECRET>", cleaned)
        self.assertNotIn("sk-abcdefgh", cleaned)
        # Ordinary task numbers remain intact
        self.assertIn("2027", cleaned)
        self.assertIn("1000", cleaned)


class AppHintAndDataclassTests(unittest.TestCase):
    def test_playbook_record_is_frozen_with_exact_fields(self) -> None:
        fields = [(f.name) for f in dataclasses.fields(PlaybookRecord)]
        self.assertEqual(
            fields,
            [
                "id",
                "family",
                "app_hint",
                "goal",
                "steps",
                "steps_count",
                "seconds",
                "uses",
                "verified",
                "created",
                "last_used",
            ],
        )
        rec = PlaybookRecord(
            id=1,
            family="text",
            app_hint="notepad",
            goal="เปิด Notepad",
            steps=({"do": "open_app", "name": "Notepad"},),
            steps_count=1,
            seconds=2.5,
            uses=3,
            verified=True,
            created=100,
            last_used=200,
        )
        with self.assertRaises(dataclasses.FrozenInstanceError):
            rec.uses = 9  # type: ignore[misc]

    def test_infer_app_hint_from_goal_and_steps(self) -> None:
        self.assertEqual(infer_app_hint("เปิด Notepad พิมพ์ข้อความ"), "notepad")
        self.assertEqual(infer_app_hint("เปิดเครื่องคิดเลข 99+1"), "calculator")
        self.assertEqual(infer_app_hint("เปิด File Explorer ไป Downloads"), "explorer")
        self.assertEqual(infer_app_hint("เปิดโครมค้นหากาแฟ"), "chrome")
        self.assertEqual(infer_app_hint("เปิดยูทูปฟังเพลง"), "youtube")
        self.assertEqual(infer_app_hint("เปิดการตั้งค่า Windows"), "settings")
        self.assertEqual(
            infer_app_hint("ค้นหาวิดีโอแมว", [{"do": "open_url", "url": "https://www.youtube.com/"}]),
            "youtube",
        )
        self.assertEqual(
            infer_app_hint("พิมพ์บันทึกสั้น ๆ", [{"do": "open_app", "name": "Notepad"}]),
            "notepad",
        )
        self.assertEqual(infer_app_hint("คำนวณตัวเลขทั่วไป"), "")


class BuildPlaybookTests(unittest.TestCase):
    def test_filters_failed_and_non_action_steps_and_strips_pixels(self) -> None:
        raw_steps = [
            ({"do": "look"}, "Attached screenshot"),
            ({"do": "open_app", "name": "Notepad"}, "Opened Notepad"),
            ({"do": "click", "id": 9, "x": 500, "y": 400}, "Skipped: the current page is loading."),
            ({"do": "zoom", "cell": "C4"}, "Zoomed"),
            ({"do": "type", "text": "orphan"}, "Give the id of the text box to type into"),
            ({"do": "click", "id": 3, "x": 200, "y": 80}, "Clicked Edit (without the mouse: Invoke)"),
            (
                {"do": "type", "id": 4, "name": "Text editor", "text": "ติดต่อ user@test.com", "enter": True},
                "Typed",
            ),
            ({"do": "scroll", "dir": "down", "amount": 3, "x": 400, "y": 500}, "Scrolled down"),
            ({"do": "done", "evidence": "Notepad"}, "Done"),
        ]
        pb = build_playbook("เปิด Notepad แล้วพิมพ์อีเมล user@test.com", raw_steps, verified=True, seconds=4.26)
        self.assertIsNotNone(pb)
        assert pb is not None
        self.assertEqual(pb["family"], "text")
        self.assertEqual(pb["app_hint"], "notepad")
        self.assertEqual(pb["goal"], "เปิด Notepad แล้วพิมพ์อีเมล <EMAIL>")
        self.assertEqual(pb["verified"], True)
        self.assertEqual(pb["seconds"], 4.3)
        self.assertEqual(pb["steps_count"], 4)
        self.assertEqual(
            pb["steps"],
            [
                {"do": "open_app", "name": "Notepad"},
                {"do": "click", "name": "Edit"},
                {"do": "type", "name": "Text editor", "text": "ติดต่อ <EMAIL>", "enter": True},
                {"do": "scroll", "direction": "down", "amount": 3},
            ],
        )
        for step in pb["steps"]:
            for volatile in ("x", "y", "point", "cell", "id"):
                self.assertNotIn(volatile, step)

    def test_accepts_plain_step_dicts_and_flattens_chains(self) -> None:
        steps = [
            {"do": "open_app", "name": "Chrome"},
            {
                "do": "chain",
                "sequence": [
                    {"do": "key", "keys": "Ctrl+L"},
                    {"do": "type", "text": "https://example.com", "submit": True},
                ],
            },
        ]
        pb = build_playbook("เปิด Chrome ไปเว็บตัวอย่าง", steps, verified=False, seconds=1.2)
        self.assertIsNotNone(pb)
        assert pb is not None
        self.assertEqual(
            pb["steps"],
            [
                {"do": "open_app", "name": "Chrome"},
                {"do": "key", "keys": "ctrl+l"},
                {"do": "type", "text": "https://example.com", "enter": True},
            ],
        )

    def test_a_job_with_a_step_that_has_no_name_is_not_kept_with_a_hole_in_it(self) -> None:
        paint = [
            ({"do": "open_app", "name": "Paint"}, "เปิดแอป “Paint”"),
            ({"do": "click", "x": 9, "y": 9}, "คลิก (9,9) “Rectangle”"),
        ]
        self.assertIsNotNone(build_playbook("เปิด Paint เลือกสี่เหลี่ยม", paint))
        for gone in (
            ({"do": "drag", "from": [1, 1], "to": [9, 9]}, "ลากเมาส์จาก [1, 1] ไป [9, 9]"),
            ({"do": "click", "x": 640, "y": 360}, "คลิก (640,360)"),
            ({"do": "click", "point": [640, 360]}, "Clicked (640, 360)"),
            ({"do": "click", "cell": "C4"}, "Clicked cell C4"),
            ({"do": "click", "name": "[248, 376]"}, "ok"),
            ({"do": "click", "id": 2, "x": 100, "y": 50}, "ok"),  # Another button has that number tomorrow
        ):
            with self.subTest(gone=gone):
                self.assertIsNone(build_playbook("เปิด Paint เลือกสี่เหลี่ยม", [*paint, gone]))

        # Failed steps leave 0 real steps -> None
        empty = build_playbook(
            "คลิกกลางจอ",
            [
                ({"do": "click", "x": 500, "y": 500}, "Clicked (500, 500)"),
                ({"do": "look"}, "Looked"),
                ({"do": "key", "keys": "enter"}, "Rejected: no active window"),
            ],
        )
        self.assertIsNone(empty)

    def test_the_button_that_control_mode_pressed_is_kept_by_its_name(self) -> None:
        from fairy.agent import label

        press = {"do": "click", "x": 80, "y": 300, "double": False, "right": False}
        song = [
            ({"do": "open_app", "name": "Spotify"}, "เปิดแอป “Spotify”"),
            (press, label(press, []) + " “Liked Songs”"),  # As DriveExecutor writes it
        ]
        pb = build_playbook("เปิด Spotify ไปที่เพลงที่ถูกใจ", song)
        assert pb is not None
        self.assertEqual(pb["steps"][1], {"do": "click", "name": "Liked Songs"})
        send = ({"do": "click", "x": 5, "y": 5}, "คลิก (5,5) “ส่ง”")
        self.assertIsNone(build_playbook("เปิด Spotify ไปที่เพลงที่ถูกใจ", [*song, send]))

    def test_a_risky_or_wandering_job_teaches_nothing(self) -> None:
        """After the bad examples that Fairy had saved on a real PC until 2026-12-25."""
        for goal, *done in (
            ("เปิดโปรแกรม Paint เลือกวงกลม", {"do": "click", "name": "Don’t save"}, {"do": "click", "name": "Oval"}),
            ("ลบข้อความในหน้า Notepad", {"do": "key", "keys": "ctrl+a"}, {"do": "key", "keys": "backspace"}),
            ("ปิดแท็บที่สอง", {"do": "key", "keys": "ctrl+w"}, {"do": "key", "keys": "ctrl+w"}),
            ("พิมพ์ว่า สวัสดี", {"do": "open_app", "name": "Notepad"}, {"do": "type", "text": "สวัสดี", "clear": True}),
            ("ปิดโปรแกรม", {"do": "switch", "name": "Paint"}, {"do": "key", "keys": "option+f4"}),
            ("เลือกแปรง", {"do": "click", "name": "Brushes"}, {"do": "click", "name": "Undo"}),
            ("เปิด Spotify เล่นเพลง", {"do": "click", "name": "Spotify - 1 running window"}, {"do": "click", "name": "Play"}),
            ("เปิด Spotify เล่นเพลง", {"do": "switch", "name": "Spotify - 1 running window"}, {"do": "click", "name": "Play"}),
            ("ค้นหาเพลง Sunflower", {"do": "key", "keys": "cmd"}, {"do": "type", "text": "Sunflower"}),
            ("เปลี่ยนเป็นสีแดง", {"do": "click", "names": ["Red"]}, {"do": "click", "name": "Red"}),
            (
                "ค้นหา piano relax แล้วเล่นคลิปแรก",
                {"do": "open_url", "url": "https://www.youtube.com/results?search_query=piano+relax"},
                {"do": "click", "name": "Peaceful Piano & Soft Rain - Relaxing Sleep Music"},
            ),
            ("คำนวณ 88 บวก 12 แล้วพิมพ์คำตอบ", {"do": "open_app", "name": "Notepad"}, {"do": "type", "text": "100"}),
            ('พิมพ์ว่า "ตรวจแล้ว"', {"do": "open_app", "name": "Notepad"}, {"do": "click", "name": "ตรวจแล้ว. Modified"}),
            ("เลื่อนลงมา", {"do": "scroll", "direction": "up"}),
        ):
            with self.subTest(goal=goal):
                self.assertIsNone(build_playbook(goal, done))

    def test_a_clean_job_is_still_kept(self) -> None:
        for goal, *done in (
            ("ไปที่โฟลเดอร์ Downloads", {"do": "open_app", "name": "File Explorer"}, {"do": "click", "name": "Downloads (pinned)"}),
            (
                'ค้นหา "Python 3.12" แล้วเลื่อนลง',
                {"do": "open_url", "url": "https://www.google.com/search?q=Python+3.12"},
                {"do": "scroll", "direction": "down"},
                {"do": "scroll", "direction": "down"},
            ),
            ("คำนวณ 144 หาร 12", {"do": "click", "names": ["One", "Four", "Four", "Divide by", "One", "Two", "Equals"]}),
            ('พิมพ์ว่า "ยอด 25 บาท"', {"do": "open_app", "name": "Notepad"}, {"do": "type", "text": "ยอด 25 บาท"}),
        ):
            with self.subTest(goal=goal):
                self.assertIsNotNone(build_playbook(goal, done))

    def test_rejects_entire_playbook_on_secret_or_risky_target(self) -> None:
        safe_open = ({"do": "open_app", "name": "Chrome"}, "Opened Chrome")
        # Secret in goal
        self.assertIsNone(build_playbook("เปิด Chrome กรอกรหัสผ่าน", [safe_open]))
        # Secret typed in step
        self.assertIsNone(
            build_playbook(
                "เปิด Notepad พิมพ์คีย์",
                [safe_open, ({"do": "type", "text": "sk-proj-1234567890abcdefghijklmnop"}, "Typed")],
            )
        )
        # Typing into password field
        self.assertIsNone(
            build_playbook(
                "กรอกฟอร์มเข้าสู่ระบบ",
                [safe_open, ({"do": "type", "name": "Password", "text": "hello"}, "Typed")],
            )
        )
        # Clicking risky targets (by name or resolved via ID click receipt / rejection)
        for bad_step in (
            ({"do": "click", "name": "Delete file"}, "Clicked Delete file"),
            ({"do": "click", "name": "Pay now"}, "Clicked Pay now"),
            ({"do": "click", "name": "โอนเงิน"}, "Clicked โอนเงิน"),
            ({"do": "click", "name": "ส่งข้อความ"}, "Clicked ส่งข้อความ"),
            ({"do": "click", "id": 7}, "Clicked Delete"),
            ({"do": "click", "id": 7}, "Rejected: Fairy will not click Transfer on its own"),
            ({"do": "key", "keys": "win+r"}, "Pressed win+r"),
        ):
            with self.subTest(bad_step=bad_step):
                self.assertIsNone(build_playbook("จัดการรายการในแอป", [safe_open, bad_step]))


class RetrievalAndGuidanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.records = [
            PlaybookRecord(
                id=1,
                family="text",
                app_hint="notepad",
                goal="เปิด Notepad พิมพ์รายการซื้อของ",
                steps=(
                    {"do": "open_app", "name": "Notepad"},
                    {"do": "type", "name": "Text editor", "text": "รายการซื้อของ"},
                ),
                steps_count=2,
                seconds=3.0,
                uses=1,
                verified=False,
                created=100,
                last_used=100,
            ),
            {
                "id": 2,
                "family": "text",
                "app_hint": "notepad",
                "goal": "เปิด Notepad แล้วพิมพ์รายการซื้อของวันนี้",
                "steps": [
                    {"do": "open_app", "name": "Notepad"},
                    {"do": "type", "name": "Text editor", "text": "รายการซื้อของวันนี้"},
                ],
                "steps_count": 2,
                "seconds": 2.4,
                "uses": 4,
                "verified": True,
                "created": 110,
                "last_used": 200,
            },
            {
                "id": 3,
                "family": "general",
                "app_hint": "calculator",
                "goal": "เปิด Calculator คำนวณ 125 คูณ 8",
                "steps": [
                    {"do": "open_app", "name": "Calculator"},
                    {"do": "click", "names": ["Clear", "One", "Two", "Five", "Multiply by", "Eight", "Equals"]},
                ],
                "steps_count": 2,
                "seconds": 3.1,
                "uses": 2,
                "verified": True,
                "created": 120,
                "last_used": 210,
            },
        ]

    def test_verified_matching_playbook_ranks_first(self) -> None:
        hits = retrieve_playbooks("ช่วยเปิด Notepad พิมพ์รายการซื้อของให้หน่อย", self.records, limit=2)
        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0]["id"], 2)  # Verified + higher uses beats unverified #1
        self.assertTrue(hits[0]["verified"])
        self.assertGreater(hits[0]["score"], hits[1]["score"])
        self.assertEqual(hits[1]["id"], 1)

    def test_unrelated_goal_returns_empty_list_and_empty_guidance(self) -> None:
        self.assertEqual(retrieve_playbooks("เปิด Spotify เล่นเพลงแจ๊สเบา ๆ", self.records), [])
        self.assertEqual(format_playbook_guidance("เปิด Spotify เล่นเพลงแจ๊สเบา ๆ", self.records), "")

    def test_format_playbook_guidance_is_compact_and_respects_max_chars(self) -> None:
        hint = format_playbook_guidance(
            "เปิด Notepad พิมพ์รายการซื้อของ", self.records, limit=2, max_chars=240
        )
        self.assertTrue(hint.startswith("Proven playbook(s) for similar tasks:\n- "))
        self.assertIn("[verified]", hint)
        self.assertIn("open_app Notepad", hint)
        self.assertLessEqual(len(hint), 240)


class ExportAndCliTests(unittest.TestCase):
    def test_export_sft_jsonl_writes_valid_chatml_filters_verified_and_blocks_secrets(self) -> None:
        records = [
            {
                "id": 1,
                "family": "navigate",
                "app_hint": "explorer",
                "goal": "เปิด File Explorer แล้วไปที่โฟลเดอร์ Downloads",
                "steps": [
                    {"do": "open_app", "name": "File Explorer"},
                    {"do": "click", "name": "Downloads"},
                    {"do": "scroll", "direction": "down", "amount": 2},
                ],
                "steps_count": 3,
                "seconds": 3.2,
                "uses": 2,
                "verified": True,
                "created": 1,
                "last_used": 2,
            },
            {
                "id": 2,
                "family": "text",
                "app_hint": "notepad",
                "goal": "เปิด Notepad พิมพ์บันทึกสด",
                "steps": [{"do": "open_app", "name": "Notepad"}, {"do": "type", "text": "บันทึกสด"}],
                "steps_count": 2,
                "seconds": 2.0,
                "uses": 1,
                "verified": False,
                "created": 1,
                "last_used": 2,
            },
            {
                # Poisoned row in storage: must NEVER be exported even if marked verified
                "id": 3,
                "family": "text",
                "app_hint": "notepad",
                "goal": "พิมพ์รหัสผ่านลง Notepad",
                "steps": [{"do": "type", "text": "sk-proj-secret1234567890abcdef"}],
                "steps_count": 1,
                "seconds": 1.0,
                "uses": 1,
                "verified": True,
                "created": 1,
                "last_used": 2,
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "sft" / "train.jsonl"
            count_verified = export_sft_jsonl(records, out, verified_only=True)
            self.assertEqual(count_verified, 1)
            self.assertEqual(list(out.parent.glob("*.partial")), [])

            lines = out.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            row = json.loads(lines[0])
            self.assertEqual([m["role"] for m in row["messages"]], ["system", "user", "assistant"])
            self.assertIn("Downloads", row["messages"][1]["content"])
            actions = [json.loads(line) for line in row["messages"][2]["content"].splitlines()]
            self.assertEqual(
                actions,
                [
                    {"do": "open_app", "name": "File Explorer"},
                    {"do": "click", "name": "Downloads"},
                    {"do": "scroll", "dir": "down"},
                ],
            )

            count_all = export_sft_jsonl(records, out, verified_only=False)
            self.assertEqual(count_all, 2)  # Verified + live safe row; poisoned row #3 still blocked
            full_text = out.read_text(encoding="utf-8")
            self.assertNotIn("sk-proj", full_text)
            self.assertNotIn("รหัสผ่าน", full_text)

    def test_cli_stats_and_export_against_temp_storage_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            store = Storage(folder / "fairy.sqlite3")
            try:
                pb_verified = build_playbook(
                    "เปิด Notepad แล้วพิมพ์ว่า สวัสดี",
                    [
                        ({"do": "open_app", "name": "Notepad"}, "Opened Notepad"),
                        ({"do": "type", "name": "Text editor", "text": "สวัสดี"}, "Typed"),
                    ],
                    verified=True,
                    seconds=2.8,
                )
                pb_live = build_playbook(
                    "เปิด Calculator คำนวณ 99 บวก 1",
                    [
                        ({"do": "open_app", "name": "Calculator"}, "Opened Calculator"),
                        ({"do": "click", "names": ["Nine", "Nine", "Plus", "One", "Equals"]}, "Clicked"),
                    ],
                    verified=False,
                    seconds=3.4,
                )
                assert pb_verified is not None and pb_live is not None
                _seed_playbook_row(store, pb_verified, uses=3)
                _seed_playbook_row(store, pb_live, uses=1)
            finally:
                store.close()

            code, stats_out = _run_cli(["--data", str(folder), "--stats"])
            self.assertEqual(code, 0)
            report = json.loads(stats_out)
            self.assertEqual(report["playbooks"], 2)
            self.assertEqual(report["verified"], 1)
            self.assertEqual(report["live"], 1)
            self.assertEqual(report["uses"], 4)
            self.assertEqual(report["exportable"], 1)

            export_file = folder / "verified.jsonl"
            code, exp_out = _run_cli(["--data", str(folder), "--export", str(export_file)])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(exp_out)["exported"], 1)
            self.assertEqual(len(export_file.read_text(encoding="utf-8").splitlines()), 1)

            live_file = folder / "all.jsonl"
            code, exp_live = _run_cli(
                ["--data", str(folder), "--export", str(live_file), "--include-live"]
            )
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(exp_live)["exported"], 2)
            self.assertEqual(len(live_file.read_text(encoding="utf-8").splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
