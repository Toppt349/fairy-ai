"""Fairy's own lines, added after an ordinary chat answer so the character shows with any model."""

import asyncio
import json
import tempfile
import unittest
from collections import deque
from pathlib import Path
from random import Random
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy import character
from fairy.core import Message, Profile, Provider
from fairy.persona import Persona
from fairy.providers import ChatProvider
from fairy.worker import ChatWorker
from tests import test_desktop as desktop

LINES = character.load_lines(None)


def said(topic, title="มาสเตอร์"):
    return [line.replace("{title}", title) for line in LINES[topic]]


def pick(prompt, reply="ได้ค่ะ", humor="balanced", seed=1, recent=None, lines=LINES):
    return character.pick(prompt, reply, humor, lines, Random(seed), recent)


class PickTests(unittest.TestCase):
    def test_reactions_respect_corrections_and_real_questions(self):
        for text in ("ไม่เก่งเลย", "ขอบคุณ แต่ยังใช้ไม่ได้", "แก้ด้วย ตอบผิดอีกแล้ว", "เธอเก่งไหม", "เขาเก่งมาก"):
            self.assertNotEqual(character.reaction(text), "praise")
            self.assertEqual(pick(text), "")
        self.assertEqual(character.reaction("วันนี้เหนื่อยมาก ขอระบาย"), "care")
        self.assertEqual(character.reaction("แฟร์รี่เก่งมาก"), "praise")
        self.assertEqual(pick("AI ตัวอื่นเก่งกว่าเธอไหม"), "")
        self.assertIn(pick("ผู้ช่วยตัวอื่นเก่งกว่าเธอซะอีก"), said("rival"))
        self.assertEqual(pick("สวัสดี ไม่ต้องแซว"), "")
        self.assertEqual(pick("เก่งมาก", reply="ขอรับคำชมค่ะ"), "")

    def test_electricity_comes_up_only_when_the_user_brings_it_up(self):
        # A small model repeats whatever its instructions mention, so they leave the subject out.
        for humor in ("balanced", "light"):
            text = Persona(humor=humor).instructions()
            for word in ("ค่าไฟ", "ไม่มีประสิทธิภาพ"):
                self.assertNotIn(word, text)
        for topic, lines in LINES.items():
            if topic != "power":
                self.assertEqual([x for x in lines if "ค่าไฟ" in x], [], topic)

    def test_every_topic_has_several_lines(self):
        topics = {name for name, _ in character.TOPICS} | {"general", "greet_close"}
        self.assertEqual(set(LINES), topics)
        for name, lines in LINES.items():
            self.assertGreaterEqual(len(set(lines)), 5, name)

    def test_the_line_fits_the_topic(self):
        for prompt, topic in (
            ("สวัสดี", "greet"),
            ("เธอเก่งจริงเหรอ", "praise"),
            ("ขอบคุณนะ", "thanks"),
            ("17 คูณ 23 เท่ากับเท่าไหร่", "math"),
            ("ฉันจะนอนตีสามอีกแล้ว", "late"),
            ("ฉันเปิดคอมทิ้งไว้ทั้งคืนเลย", "power"),
            ("แนะนำเมนูมื้อเย็นหน่อย", "food"),
            ("ทำงานเสร็จแล้ว", "done"),
        ):
            self.assertIn(pick(prompt), said(topic), prompt)

    def test_serious_code_foreign_and_long_requests_get_none(self):
        for prompt in (
            "วันนี้ฉันเครียดมาก งานพังหมดเลย",
            "แมวฉันตายแล้ว",
            "ฉันปวดหัวมาก ต้องไปหาหมอไหม",
            "ฉันโดนโกงเงิน",
            "ช่วยเขียนโค้ดให้หน่อย",
            "ตอบคำว่า ผ่าน อย่างเดียว",
            "are you really good?",
            "สวัสดี " + "รายละเอียด" * 30,
        ):
            self.assertEqual(pick(prompt), "", prompt)

    def test_replies_that_need_to_stay_clean_get_none(self):
        for reply in (
            "```py\nx\n```",
            "ASK: เลือกอะไร\n- ก\n- ข",
            "| a | b |\n|---|---|",
            "ก" * 700,
            "",
        ):
            self.assertEqual(pick("สวัสดี", reply), "")
        self.assertEqual(pick("สวัสดี", "ขอแสดงความเสียใจด้วยนะคะ"), "")

    def test_humour_setting(self):
        self.assertEqual(pick("สวัสดี", humor="off"), "")
        rng = Random(5)
        light = [character.pick("สวัสดี", "ค่ะ", "light", LINES, rng) for _ in range(200)]
        self.assertTrue(20 < sum(map(bool, light)) < 90)
        greetings = [character.pick("สวัสดี", "ค่ะ", "balanced", LINES, rng) for _ in range(50)]
        self.assertTrue(all(greetings))

    def test_lines_call_the_user_as_set(self):
        for title, word in (("เจ้านาย", "เจ้านาย"), ("", "คุณ")):
            rng = Random(2)
            heard = [character.pick("สวัสดี", "ค่ะ", "balanced", LINES, rng, title=title) for _ in range(60)]
            self.assertTrue(all(line in said("greet", word) for line in heard), title)
            self.assertFalse(any("{" in line or "มาสเตอร์" in line for line in heard), title)

    def test_recent_lines_are_not_repeated(self):
        recent, rng = deque(maxlen=4), Random(9)
        said = [character.pick("สวัสดี", "ค่ะ", "balanced", LINES, rng, recent) for _ in range(40)]
        for i in range(len(said) - 4):
            self.assertEqual(len(set(said[i : i + 5])), 5)


class UserFileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root / "character_lines.json"

    def test_the_file_is_written_once_for_editing(self):
        self.assertEqual(character.load_lines(self.root), LINES)
        self.assertEqual(json.loads(self.file.read_text(encoding="utf-8")), LINES)
        self.file.write_text('{"greet": ["หวัดดีจ้า"]}', encoding="utf-8")
        mine = character.load_lines(self.root)
        self.assertEqual(mine["greet"], ["หวัดดีจ้า"])
        self.assertEqual(mine["math"], LINES["math"])

    def test_an_untouched_copy_of_an_old_version_is_brought_up_to_date(self):
        old = {"greet": ["เก่า"]}
        self.file.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
        with patch.object(character, "OLD_BUNDLED", {character._digest(old)}):
            self.assertEqual(character.load_lines(self.root), LINES)
        self.assertEqual(json.loads(self.file.read_text(encoding="utf-8")), LINES)

    def test_an_emptied_topic_stays_quiet_and_a_broken_file_is_ignored(self):
        self.file.write_text('{"greet": []}', encoding="utf-8")
        self.assertEqual(pick("สวัสดี", lines=character.load_lines(self.root)), "")
        for text in ("{", "[]", '{"greet": "x"}', '{"greet": [1, 2]}'):
            self.file.write_text(text, encoding="utf-8")
            self.assertEqual(character.load_lines(self.root), LINES, text)
            self.assertEqual(self.file.read_text(encoding="utf-8"), text)  # Never overwritten


class WorkerTests(unittest.TestCase):
    def run_worker(self, character_line, reply="สวัสดีค่ะ"):
        class Provider:
            calls = []

            async def stream(self, messages, system=None):
                yield reply

        worker = ChatWorker(Provider(), [Message("user", "สวัสดี")])
        worker.character = character_line
        seen = []
        worker.delta.connect(seen.append)
        asyncio.run(worker.operation)
        return worker.answer(), "".join(seen)

    def test_the_line_follows_the_answer_on_screen_and_in_the_record(self):
        answer, shown = self.run_worker(lambda reply: "ประโยคนิสัย")
        self.assertEqual(answer, "สวัสดีค่ะ\n\nประโยคนิสัย")
        self.assertEqual(shown, answer)

    def test_no_line_changes_nothing(self):
        self.assertEqual(self.run_worker(lambda reply: "")[0], "สวัสดีค่ะ")
        self.assertEqual(self.run_worker(None)[0], "สวัสดีค่ะ")


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def ask(self, humor):
        async def reply(provider, messages, **options):
            yield "สวัสดีค่ะ"

        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "m"), "th", "dark"
        )
        self.store.set_preference("persona_humor", humor)
        self.store.set_preference("memory_auto", "0")
        self.store.set_preference("web_mode", "offline")
        self.store.set_preference("desktop_control", "0")
        window = self.window()
        with patch.object(ChatProvider, "stream", new=reply):
            window.input.setPlainText("สวัสดี")
            window.send()
            desktop.until(lambda: window.worker is None)
        return self.store.messages(window.conversation)[-1].content

    def test_a_greeting_is_answered_with_a_line_of_fairys_own(self):
        answer = self.ask("balanced")
        self.assertTrue(answer.startswith("สวัสดีค่ะ\n\n"), answer)
        self.assertIn(answer.split("\n\n")[1], said("greet"))
        self.assertTrue((self.store.folder / "character_lines.json").is_file())

    def test_with_humour_off_the_answer_is_the_models_own(self):
        self.assertEqual(self.ask("off"), "สวัสดีค่ะ")


if __name__ == "__main__":
    unittest.main()
