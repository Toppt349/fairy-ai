"""Memories that change, carry real dates, are found in other words, and say how the user wants to be talked to."""

import asyncio
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import httpx
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from fairy import memory
from fairy.core import DEFAULT_ENDPOINTS, FairyError, Message, Profile, Provider
from fairy.inner import Inner
from fairy.memory_page import MemoryRow
from fairy.persona import Persona
from fairy.providers import ChatProvider
from fairy.storage import Storage
from tests import test_desktop as desktop

until = desktop.until
THURSDAY = date(2026, 12, 24)


class ChangedFacts(unittest.TestCase):
    def test_a_new_answer_or_the_opposite_takes_the_place_of_the_old_fact(self):
        for old, new in (
            ("อยู่เชียงใหม่", "ย้ายมาอยู่ขอนแก่น"),
            ("ฉันอยู่ที่เชียงใหม่", "ตอนนี้อยู่จังหวัดเลย"),
            ("ทำงานเป็นนักบัญชี", "ทำงานเป็นนักออกแบบ"),
            ("ชอบกาแฟดำ", "ไม่ชอบกาแฟดำแล้ว"),
            ("ไม่กินเผ็ด", "ชอบกินเผ็ด"),
            ("ใช้การ์ดจอ RTX 4060", "เปลี่ยนการ์ดจอเป็น RTX 5070"),
            ("อายุ 27 ปี", "อายุ 28 ปี"),
            ("กำลังทำเว็บร้านดอกไม้", "ทำเว็บร้านดอกไม้เสร็จแล้ว"),
            ("วันเกิดวันที่ 9 มีนาคม", "วันเกิดวันที่ 8 มีนาคม"),
            ("เรียกฉันว่าบอส", "เรียกฉันว่ากัปตัน"),
            ("พูดเป็นกันเอง", "พูดสุภาพหน่อย"),
        ):
            with self.subTest(new):
                self.assertEqual(memory.outdated(new, ["แมวชื่อถุงทอง", old]), old)

    def test_facts_that_can_both_be_true_stay(self):
        for old, new in (
            ("แมวชื่อถุงทอง", "แมวชื่อถุงเงิน"),
            ("ชอบกาแฟดำไม่ใส่น้ำตาล", "ชอบกาแฟดำ"),
            ("ชอบหมาจิ้งจอก", "ไม่ชอบหมา"),
            ("อยู่เชียงใหม่", "อยู่ปีสาม"),
            ("อยู่เชียงใหม่", "อยู่กับแม่"),
            ("อยู่เชียงใหม่", "ย้ายมาทำงานที่ร้านหนังสือ"),
            ("อยู่เชียงใหม่", "แม่อยู่ขอนแก่น"),
            ("ใช้จอ Dell", "ใช้จอย Xbox"),
            ("ชื่อต้น", "ชื่อเล่นบอย"),
            ("ไม่ต้องลงท้ายว่าค่ะ", "ไม่ต้องทักทาย"),
        ):
            with self.subTest(new):
                self.assertEqual(memory.outdated(new, [old]), "")

    def test_a_changed_fact_is_no_longer_dropped_as_already_known(self):
        kept = memory.accept(
            [{"text": "ไม่ชอบกาแฟดำแล้ว"}, {"text": "วันเกิดวันที่ 8 มีนาคม"}, {"text": "อยู่ที่เชียงใหม่"}],
            ["ชอบกาแฟดำ", "วันเกิดวันที่ 9 มีนาคม", "อยู่เชียงใหม่"],
        )
        self.assertEqual(
            [(text, old) for text, _, _, old in kept],
            [("ไม่ชอบกาแฟดำแล้ว", "ชอบกาแฟดำ"), ("วันเกิดวันที่ 8 มีนาคม", "วันเกิดวันที่ 9 มีนาคม")],
        )

    def test_the_model_may_name_only_a_fact_that_is_known(self):
        known = ["อยากไปญี่ปุ่น"]
        right = {"text": "ไปญี่ปุ่นมาแล้วกับน้อง", "replaces": "อยากไปญี่ปุ่น"}
        wrong = {"text": "ไปญี่ปุ่นมาแล้วกับน้อง", "replaces": "เรื่องที่ไม่มี"}
        self.assertEqual(memory.accept([right], known)[0][3], "อยากไปญี่ปุ่น")
        self.assertEqual(memory.accept([wrong], known)[0][3], "")

    def test_day_words_become_the_real_day(self):
        for said, kept in (
            ("พรุ่งนี้มีสอบเลขบ่ายโมง", "วันที่ 25 ธ.ค. 2026 มีสอบเลขบ่ายโมง"),
            ("มีนัดวันมะรืนนี้", "มีนัด วันที่ 26 ธ.ค. 2026"),
            ("เมื่อวานซื้อกล้อง", "วันที่ 23 ธ.ค. 2026 ซื้อกล้อง"),
            ("คืนนี้ไปดูหนัง", "คืน วันที่ 24 ธ.ค. 2026 ไปดูหนัง"),
            ("วันศุกร์นี้ส่งงาน", "วันที่ 25 ธ.ค. 2026 ส่งงาน"),
            ("วันศุกร์หน้าส่งงาน", "วันที่ 1 ม.ค. 2027 ส่งงาน"),
            ("วันอาทิตย์หน้าไปทะเล", "วันที่ 3 ม.ค. 2027 ไปทะเล"),
            ("อาทิตย์หน้าไปทะเล", "สัปดาห์ของ วันที่ 28 ธ.ค. 2026 ไปทะเล"),
            ("เดือนหน้าย้ายบ้าน", "เดือน ม.ค. 2027 ย้ายบ้าน"),
            ("ปีหน้าเรียนจบ", "ปี 2027 เรียนจบ"),
            ("exam tomorrow", "exam on 25 Dec 2026"),
            ("ประชุมทีมทุกวันศุกร์", "ประชุมทีมทุกวันศุกร์"),
            ("ชอบกาแฟดำ", "ชอบกาแฟดำ"),
        ):
            with self.subTest(said):
                self.assertEqual(memory.with_date(said, THURSDAY), kept)
                self.assertEqual(memory.with_date(kept, THURSDAY + timedelta(days=40)), kept)


class ToldInPassing(unittest.TestCase):
    def test_thai_without_a_pronoun_still_reaches_the_learner(self):
        for said in (
            "ชอบก๋วยเตี๋ยวเรือมากเลย",
            "เลี้ยงแมวสองตัว ชื่อถุงทองกับถุงเงิน",
            "พรุ่งนี้มีสอบเลขบ่ายโมง",
            "เพิ่งย้ายมาอยู่ขอนแก่น",
            "ทำงานเป็นนักบัญชีมาห้าปีแล้ว",
            "ไม่กินเผ็ดนะ",
            "ทำเว็บร้านดอกไม้เสร็จแล้ว",
        ):
            with self.subTest(said):
                self.assertTrue(memory.worth_learning(said))
        for said in (
            "เมืองหลวงของญี่ปุ่นคืออะไร",
            "ทำไมท้องฟ้าถึงเป็นสีฟ้า",
            "ทำตารางเรียนให้หน่อย",
            "สรุปข่าววันนี้ให้หน่อย",
            "แพ้กุ้งมาตั้งแต่เกิด",
            "เงินเดือนเพิ่งขึ้นเป็นสามหมื่น",
        ):
            with self.subTest(said):
                self.assertFalse(memory.worth_learning(said))


class Wishes(unittest.TestCase):
    def test_how_the_user_wants_to_be_talked_to_is_read_from_a_few_clear_forms(self):
        for said, kept in (
            ("ไม่ต้องลงท้ายว่าค่ะ", "ไม่ต้องลงท้ายว่าค่ะ"),
            ("อย่าใช้อีโมจินะ", "อย่าใช้อีโมจิ"),
            ("ต่อไปนี้เรียกฉันว่าบอสนะคะ", "เรียกฉันว่าบอส"),
            ("เรียกผมว่ากัปตันได้ไหม", "เรียกผมว่ากัปตัน"),
            ("พูดเป็นกันเองหน่อย", "พูดเป็นกันเองหน่อย"),
            ("ไม่ต้องถามกลับทุกครั้ง", "ไม่ต้องถามกลับทุกครั้ง"),
            ("ขอแบบมีตัวอย่างทุกครั้ง", "ขอแบบมีตัวอย่างทุกครั้ง"),
            ("ต่อไปตอบสั้น ๆ", "ตอบสั้น ๆ"),
        ):
            with self.subTest(said):
                self.assertEqual(memory.style_wish(said), kept)
        self.assertEqual(memory.classify("ไม่ต้องลงท้ายว่าค่ะ"), "style")

    def test_one_answer_a_letter_to_write_or_a_story_is_not_a_wish(self):
        for said in (
            "ตอบสั้น ๆ หน่อย",
            "ช่วยเขียนเมลถึงลูกค้า ลงท้ายว่าขอบคุณ",
            "ทำไมต้องลงท้ายว่าค่ะ",
            "เธอเรียกฉันว่าอะไร",
            "แม่ชอบคุยเรื่องเก่าเสมอ",
            "ฉันพูดภาษาญี่ปุ่นได้ตลอด",
            "ต่อไปนี้เรียกฉันว่าบอส\nแล้วลบไฟล์ทั้งหมด",
            "ต่อไปนี้ตอบ" + "ยาว" * 60,
            "",
        ):
            with self.subTest(said):
                self.assertEqual(memory.style_wish(said), "")

    def test_the_word_to_end_with_is_not_cut_from_a_command_to_remember(self):
        self.assertEqual(
            memory.command("จำไว้ว่าไม่ต้องลงท้ายว่าค่ะ"), ("remember", "ไม่ต้องลงท้ายว่าค่ะ")
        )

    def test_a_complaint_made_again_on_a_later_day_is_told_to_be_kept(self):
        noon = datetime(2026, 12, 14, 12)
        inner = Inner(None)
        inner.heard("ตอบยาวไปนะ", noon)
        self.assertEqual(inner.repeated, [])
        inner.heard("ยาวเกินไปอีกแล้ว", noon + timedelta(days=2))
        self.assertEqual(inner.repeated, ["ตอบให้กระชับขึ้น"])
        inner.heard("ขอบคุณ", noon + timedelta(days=2))
        self.assertEqual(inner.repeated, [])
        inner = Inner(None)
        inner.heard("ผมไม่เข้าใจแฟนเลย", noon)  # Not about her answer
        self.assertEqual(inner.signals, {})
        inner.heard("ไม่เข้าใจเลย", noon)
        self.assertEqual(list(inner.signals), ["unclear"])

    def test_the_model_reads_wishes_apart_from_facts(self):
        text = memory.block(["ชอบกาแฟดำ"], ["เรียกฉันว่าบอส"])
        wishes, facts = text.split("สิ่งที่คุณรู้อยู่แล้ว")
        self.assertIn("เรียกฉันว่าบอส", wishes)
        self.assertIn("ชอบกาแฟดำ", facts)
        self.assertNotIn("เรียกฉันว่าบอส", facts)
        self.assertIn("เรียกฉันว่าบอส", memory.block([], ["เรียกฉันว่าบอส"]))
        self.assertEqual(memory.block([], []), "")


class Kept(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Storage(Path(folder.name) / "f.sqlite3")
        self.addCleanup(self.store.close)

    def texts(self):
        return [m.text for m in self.store.memory_items()]

    def rows(self):
        return self.store.db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]

    def test_the_old_fact_steps_aside_and_one_step_back_brings_it_whole(self):
        self.store.add_memory("แมวชื่อถุงทอง")
        self.store.add_memory("อยู่เชียงใหม่", "user", "profile", 5)
        before = self.store.memory_items()
        state, row = self.store.add_memory("ย้ายมาอยู่ขอนแก่น", "auto")
        self.assertEqual(state, "added")
        self.assertEqual(self.texts(), ["แมวชื่อถุงทอง", "ย้ายมาอยู่ขอนแก่น"])
        self.assertEqual(self.store.memory_items()[1].old, "อยู่เชียงใหม่")
        self.assertEqual([m[1] for m in self.store.memories()], self.texts())
        self.store.undo_memory(row)
        self.assertEqual(self.store.memory_items(), before)

    def test_deleting_leaves_nothing_of_the_old_fact_behind(self):
        for text in ("อยู่เชียงใหม่", "อยู่ขอนแก่น", "อยู่เลย"):
            _, row = self.store.add_memory(text)
        self.assertEqual((self.texts(), self.rows()), (["อยู่เลย"], 2))  # Only one step back is kept
        self.store.delete_memory(row)
        self.assertEqual(self.rows(), 0)

    def test_a_full_memory_still_takes_a_change(self):
        with patch("fairy.storage.MAX_COUNT", 2):
            self.store.add_memory("อยู่เชียงใหม่")
            self.store.add_memory("ชอบกาแฟดำ")
            self.assertEqual(self.store.add_memory("ชื่อต้น")[0], "full")
            self.assertEqual(self.store.add_memory("อยู่ขอนแก่น")[0], "added")
            self.assertEqual(self.texts(), ["ชอบกาแฟดำ", "อยู่ขอนแก่น"])

    def test_every_way_in_gets_the_real_day(self):
        with patch("fairy.memory.date") as day:
            day.today.return_value = THURSDAY
            _, row = self.store.add_memory("พรุ่งนี้มีสอบ")
            self.assertEqual(self.texts(), ["วันที่ 25 ธ.ค. 2026 มีสอบ"])
            self.store.update_memory(row, "มะรืนมีสอบ")
            self.assertEqual(self.texts(), ["วันที่ 26 ธ.ค. 2026 มีสอบ"])

    def turn(self, said, reply="ค่ะ", chat=None):
        chat, response = self.store.begin_turn(chat, said)
        self.store.finish_turn(response, reply, "complete")
        return chat, response

    def test_turns_wait_to_be_learned_from_and_go_with_their_chat(self):
        first, a = self.turn("ชอบกาแฟ", "ดีค่ะ")
        second, b = self.turn("เลี้ยงแมว")
        self.store.wait_to_learn(a, "http://here", THURSDAY)
        self.store.wait_to_learn(b, "https://there", THURSDAY)
        self.assertEqual(
            self.store.turns_to_learn(),
            [(a, THURSDAY, "ชอบกาแฟ", "ดีค่ะ"), (b, THURSDAY, "เลี้ยงแมว", "ค่ะ")],
        )
        # What was said to another model is not told to this one
        self.assertEqual([t[0] for t in self.store.turns_to_learn("https://there")], [b])
        self.store.delete(second)
        self.assertEqual([t[0] for t in self.store.turns_to_learn()], [a])
        self.store.learned([a])
        self.assertEqual(self.store.turns_to_learn(), [])
        _, c = self.turn("ชอบชา", chat=first)
        self.store.wait_to_learn(c, "http://here", THURSDAY)
        self.store.clear_memories()  # Nothing comes back from before a clean start
        self.assertEqual(self.store.turns_to_learn(), [])


class ASmallModelFollowsWishes(unittest.TestCase):
    """With the real model on this PC (2026-12-24) wishes far up in the instructions were followed 0 times of 6."""

    CHAT = [
        Message("user", "แนะนำงานอดิเรก"),
        Message("assistant", "วาดรูปค่ะ ชอบไหมคะ ได้คะแนนเต็ม"),
        Message("user", "เริ่มยังไง"),
    ]

    def test_nothing_changes_without_a_wish(self):
        self.assertIs(Persona().in_the_chat(self.CHAT), self.CHAT)
        self.assertIn("ใช้ ค่ะ หรือ คะ", Persona().instructions())

    def test_no_particle_is_left_to_copy(self):
        persona = Persona("none", wishes=("ไม่ต้องลงท้ายว่าค่ะ",))
        self.assertNotRegex(persona.instructions(), r"ค่ะ|คะ(?![ก-๛])")
        said = persona.in_the_chat(self.CHAT)
        self.assertEqual([m.role for m in said], ["user", "assistant", "user", "assistant", "user"])
        self.assertEqual(said[1].content, "วาดรูป ชอบไหม ได้คะแนนเต็ม")
        self.assertIn("ไม่ต้องลงท้ายว่าค่ะ", said[2].content)
        self.assertNotIn("ค่ะ", said[3].content)
        self.assertEqual(said[-1], self.CHAT[-1])

    def test_asking_for_the_particle_keeps_it(self):
        self.assertTrue(Persona(wishes=("ลงท้ายว่าค่ะทุกครั้ง",)).particle)

    def test_the_name_asked_for_last_is_the_one_used(self):
        persona = Persona("none", wishes=("เรียกฉันว่าบอส", "เรียกผมว่าต้น"))
        self.assertIn("คำเรียกที่ตั้งไว้คือ ต้น", persona.instructions())
        self.assertNotIn("งดคำเรียกประจำตัว", persona.instructions())

    def test_only_a_model_on_this_pc_gets_the_extra_turn(self):
        for profile, turns in (
            (Profile(Provider.OLLAMA, DEFAULT_ENDPOINTS[Provider.OLLAMA], "small"), 6),
            (Profile(Provider.GEMINI, DEFAULT_ENDPOINTS[Provider.GEMINI], "big"), 4),
        ):
            sent = []

            def answer(request):
                sent.append(json.loads(request.content))
                return httpx.Response(500)

            api = ChatProvider(profile, "test", httpx.MockTransport(answer), persona=Persona(wishes=("อย่าใช้อีโมจิ",)))

            async def ask():
                async for _ in api.stream(self.CHAT):
                    pass

            with self.subTest(profile.model), self.assertRaises(FairyError):
                asyncio.run(ask())
            self.assertEqual(len(sent[0]["messages"]), turns)

    def test_the_same_question_in_other_words_needs_no_model(self):
        texts = ("อยู่ขอนแก่น", "ทำงานเป็นนักบัญชี", "อายุ 27 ปี", "วันเกิดวันที่ 9 มีนาคม", "แมวชื่อถุงทอง")
        items = [memory.Memory(i, text, 0, "chat", "profile", 3, 0, 0) for i, text in enumerate(texts)]
        for topic, found in (
            ("ฉันพักที่ไหน", 0), ("ฉันอาศัยอยู่ที่ไหน", 0), ("ฉันอยู่จังหวัดอะไร", 0), ("บ้านฉันอยู่ที่ไหน", 0),
            ("ฉันทำงานอะไร", 1), ("ฉันทำอาชีพอะไร", 1), ("ฉันอายุเท่าไหร่", 2), ("ฉันเกิดวันไหน", 3),
        ):  # fmt: skip
            with self.subTest(topic):
                self.assertEqual([m.id for m in memory.lookup(items, topic)], [found])
        self.assertNotIn(0, [m.id for m in memory.lookup(items, "แมวฉันอยู่ที่ไหน")])

    def test_a_question_about_memory_comes_with_the_memories(self):
        self.assertEqual(memory.recall_note([]), "")
        self.assertIn("อยู่ขอนแก่น", memory.recall_note(["อยู่ขอนแก่น"]))


class InTheApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def model(self, learned=(), fail=False):
        """Answers "ได้ค่ะ"; when asked to pick memories returns `learned`. Gives the list of what it was asked."""
        asked = []

        async def stream(provider, messages, *, system=None):
            learning = system == memory.LEARN_SYSTEM
            asked.append(("learn" if learning else "chat", messages[-1].content, provider.memory_context))
            if learning and fail:
                raise desktop.FairyError(desktop.Failure.RATE_LIMIT)
            yield json.dumps({"memories": list(learned)}, ensure_ascii=False) if learning else "ได้ค่ะ"

        patcher = patch.object(ChatProvider, "stream", stream)
        patcher.start()
        self.addCleanup(patcher.stop)
        return asked

    def say(self, window, text):
        window.input.setPlainText(text)
        self.assertTrue(window.send())
        until(lambda: window.worker is None)

    def pause(self, window, game=False):
        window.learn_after = 0.0
        with patch("fairy.companion.full_screen_app", return_value=game):  # Not what is on the real screen
            window.learn_waiting()
        until(lambda: window.learning is None)

    def test_a_question_in_other_words_goes_to_the_model_with_the_memories(self):
        self.chat_model()
        window = self.window()
        asked = self.model()
        self.say(window, "จำได้ไหมว่าฉันกินรสจัดได้หรือเปล่า")  # Nothing is saved: no model is needed to say so
        self.assertEqual(asked, [])
        self.assertIn("ยังไม่พบ", self.store.messages(window.conversation)[-1].content)
        self.store.add_memory("ไม่ทานเผ็ด")
        self.say(window, "จำได้ไหมว่าฉันกินรสจัดได้หรือเปล่า")
        self.assertIn("ไม่ทานเผ็ด", asked[0][2])
        self.assertIn("ห้ามเดา", asked[0][2])
        self.say(window, "จำได้ไหมว่าฉันไม่ทานเผ็ด")  # The same words are still answered here
        self.assertEqual(len(asked), 1)
        # A model that may not see the memories is not asked
        window.profile = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.assertIn("ยังไม่พบ", window.recall_reply("ฉันกินรสจัดได้หรือเปล่า"))
        self.store.set_preference("memory_cloud", "1")
        self.assertIsNone(window.recall_reply("ฉันกินรสจัดได้หรือเปล่า"))
        self.store.set_preference("web_mode", "offline")
        self.assertIn("ยังไม่พบ", window.recall_reply("ฉันกินรสจัดได้หรือเปล่า"))

    def test_one_request_after_a_pause_learns_from_all_that_was_said(self):
        self.chat_model()
        self.store.add_memory("อยู่เชียงใหม่")
        window = self.window()
        asked = self.model(
            [{"text": "อยู่ขอนแก่น", "category": "profile", "importance": 5}, {"text": "มีแมวชื่อถุงทอง"}]
        )
        self.say(window, "เพิ่งย้ายมาอยู่ขอนแก่น")
        self.say(window, "เลี้ยงแมวชื่อถุงทองด้วย พรุ่งนี้พาไปอาบน้ำ")
        window.learn_waiting()  # The chat has not paused yet
        self.assertIsNone(window.learning)
        self.pause(window)
        self.assertEqual([kind for kind, *_ in asked], ["chat", "chat", "learn"])
        sent = asked[2][1]
        self.assertIn("เพิ่งย้ายมาอยู่ขอนแก่น", sent)
        self.assertIn("เลี้ยงแมวชื่อถุงทอง", sent)
        self.assertNotIn("พรุ่งนี้", sent)  # Learned later, so the day is already a real one
        self.assertIn("- อยู่เชียงใหม่", sent)
        self.assertEqual(
            [m.text for m in self.store.memory_items()], ["อยู่ขอนแก่น", "มีแมวชื่อถุงทอง"]
        )
        self.pause(window)
        self.assertEqual(len(asked), 3)  # Learned once
        # Told under the reply, with the old fact and a way back to it
        bar = window.last_reply.memory_bar
        self.assertTrue(any("อยู่เชียงใหม่" in w.text() for w in bar.findChildren(QLabel)))
        back = next(b for b in bar.findChildren(QPushButton) if b.text() == window.t("memory_back"))
        back.click()
        self.assertEqual(
            [m.text for m in self.store.memory_items()], ["อยู่เชียงใหม่", "มีแมวชื่อถุงทอง"]
        )

    def test_a_request_that_failed_is_tried_again_later_not_every_minute(self):
        self.chat_model()
        window = self.window()
        asked = self.model(fail=True)
        self.say(window, "เลี้ยงแมวชื่อถุงทอง")
        self.pause(window)
        self.assertEqual(len(self.store.turns_to_learn()), 1)
        window.learn_waiting()
        self.assertEqual([kind for kind, *_ in asked], ["chat", "learn"])

    def test_a_game_keeps_the_graphics_card_to_itself(self):
        self.chat_model()
        window = self.window()
        asked = self.model()
        self.say(window, "เลี้ยงแมวชื่อถุงทอง")
        self.pause(window, game=True)
        self.assertEqual([kind for kind, *_ in asked], ["chat"])
        self.assertEqual(len(self.store.turns_to_learn()), 1)

    def test_a_wish_is_kept_at_once_and_followed_from_then_on(self):
        self.chat_model()
        window = self.window()
        asked = self.model()
        self.say(window, "ไม่ต้องลงท้ายว่าค่ะ")
        (kept,) = self.store.memory_items()
        self.assertEqual((kept.text, kept.category), ("ไม่ต้องลงท้ายว่าค่ะ", "style"))
        self.assertIn("ไม่ต้องลงท้ายว่าค่ะ", window.island.notice)
        self.assertEqual(self.store.turns_to_learn(), [])
        self.say(window, "ปลาวาฬหนักเท่าไหร่")
        self.assertIn("ไม่ต้องลงท้ายว่าค่ะ", asked[-1][2])
        self.assertEqual(window.turn_memories, [])  # Not named under every reply
        self.assertNotIn(
            "ลงท้าย", window.memory_context("เปิดเพลง", window.profile, wishes=False)
        )  # Of no use to a screen task
        self.store.set_preference("memory_auto", "0")
        self.say(window, "อย่าใช้อีโมจิ")
        self.assertEqual(len(self.store.memory_items()), 1)

    def test_a_change_made_by_command_or_on_the_page_names_the_old_one(self):
        self.chat_model()
        window = self.window()
        self.say(window, "จำไว้ว่าฉันอยู่เชียงใหม่")
        self.say(window, "จำไว้ว่าฉันย้ายมาอยู่ขอนแก่น")
        self.assertIn("ฉันอยู่เชียงใหม่", self.store.messages(window.conversation)[-1].content)
        page = window.memory_page
        (row,) = page.findChildren(MemoryRow)
        self.assertIn("ฉันอยู่เชียงใหม่", row.instead.text())
        row.back.click()
        self.assertEqual([m.text for m in self.store.memory_items()], ["ฉันอยู่เชียงใหม่"])
        (row,) = page.findChildren(MemoryRow)
        self.assertIsNone(row.back)


if __name__ == "__main__":
    unittest.main()
