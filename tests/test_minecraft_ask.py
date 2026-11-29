"""Many things in one order, and asking what was meant instead of guessing."""

import asyncio
import unittest

from fairy.minecraft import Session
from fairy.minecraft_brain import answer, by_heart, suggest
from tests.test_minecraft import FakePlugin, Model
from tests.test_minecraft_route import Routing

WOOD = ("collect_wood", {"count": 5})
SWORD = ("goal", {"item": "wooden_sword"})
FOLLOW = ("follow", {})


class ManyThings(unittest.TestCase):
    def test_without_joining_words_as_speech_comes_out(self):
        for text in ("ไปตัดต้นไม้ ทำดาบไม้ ตามมา", "ตัดต้นไม้ทำดาบไม้ตามฉันมา"):
            self.assertEqual(by_heart(text), [WOOD, SWORD, FOLLOW], text)

    def test_more_joining_words(self):
        self.assertEqual(by_heart("ตัดต้นไม้ เสร็จแล้วทำดาบไม้ ต่อไปตามมา"), [WOOD, SWORD, FOLLOW])
        self.assertEqual(by_heart("ตัดต้นไม้ พอเสร็จแล้วก็ตามมา"), [WOOD, FOLLOW])

    def test_eight_steps_in_one_order(self):
        text = "แล้ว".join(
            ["ตัดต้นไม้", "ทำดาบไม้", "ทำพลั่วหิน", "ทำเตา", "ทำคบไฟ", "ดูกล่อง", "มาหา", "สถานะ"]
        )
        self.assertEqual(len(by_heart(text)), 8)

    def test_the_trees_over_there(self):
        self.assertEqual(by_heart("ช่วยโค่นต้นไม้ตรงนั้นให้ที"), [WOOD])

    def test_talk_is_not_cut_into_orders(self):
        for text in ("วันนี้มาทำงานสาย", "อย่าตัดต้นไม้ทำดาบไม้", "ตามข่าวแล้วไปนอน"):
            self.assertIsNone(by_heart(text), text)


class Misspoken(unittest.TestCase):
    def test_a_near_miss_is_offered(self):
        self.assertEqual(suggest("เอาดิลมาให้ฉัน")[0], [("give", {"item": "dirt"})])
        self.assertEqual(suggest("ตัดตั้นไม้")[0], [WOOD])
        self.assertEqual(suggest("ตัดต้นไม้แล้วทำดาปไม้")[0], [WOOD, SWORD])

    def test_talk_and_negations_get_no_offer(self):
        for text in ("สวัสดี", "อย่าตามมา", "ห้ามหยุด", "มาก", "ต้นไม้สวยจัง", "วันนี้อากาศดีนะ", "ตามข่าวอยู่"):
            self.assertEqual(suggest(text), [], text)

    def test_answers(self):
        for text in ("ใช่", "ใช่แล้ว", "ใช่ครับ", "ตกลง", "yes"):
            self.assertEqual(answer(text, 1), 0, text)
        self.assertEqual(answer("2", 3), 1)
        self.assertEqual(answer("ข้อ สอง", 3), 1)
        for text in ("ไม่", "ไม่ใช่", "ยกเลิก", "no"):
            self.assertEqual(answer(text, 2), -1, text)
        for text in ("ตามมา", "4", "ใช่ไหมเนี่ยวันนี้ฝนตก"):
            self.assertIsNone(answer(text, 3), text)


class Asking(unittest.TestCase):
    def talk(self, *texts, model=None):
        given = {"item": "dirt", "given": 1, "wanted": 1, "reason": ""}
        plugin, asked = (
            FakePlugin({"come": {"arrived": True}, "follow": {"arrived": True}, "give": given}),
            [],
        )

        async def run():
            session = Session(plugin, model, on_ask=asked.append)
            for text in texts:
                await session.heard(text, False)

        asyncio.run(run())
        said = " | ".join(a["text"] for n, a in plugin.calls if n == "say")
        done = [(n, a) for n, a in plugin.calls if n != "say"]
        return done, said, asked

    def test_asks_before_acting_on_a_near_miss_and_does_it_on_yes(self):
        done, said, asked = self.talk("เอาดิลมาให้ฉัน")
        self.assertEqual(done, [])
        self.assertIn("ส่งดิน", said)
        self.assertEqual(asked, [True])
        done, _, asked = self.talk("เอาดิลมาให้ฉัน", "ใช่")
        self.assertEqual(done, [("give", {"item": "dirt"})])
        self.assertEqual(asked, [True, False])

    def test_no_drops_it(self):
        done, said, _ = self.talk("เอาดิลมาให้ฉัน", "ไม่ใช่", "ใช่")
        self.assertEqual(done, [])
        self.assertIn("พูดใหม่", said)

    def test_another_order_replaces_the_question(self):
        done, _, asked = self.talk("เอาดิลมาให้ฉัน", "ตามมา", "ใช่")
        self.assertEqual(done, [FOLLOW])
        self.assertEqual(asked, [True, False])

    def test_what_the_model_guesses_is_confirmed_first(self):
        model = Model('{"command":"collect_wood","count":10}')
        done, said, _ = self.talk("จัดการเรื่องท่อนซุงทีสิบอันเลยนะ", model=model)
        self.assertEqual(done, [])
        self.assertIn("เก็บไม้ 10", said)

    def test_harmless_guesses_are_done_at_once(self):
        done, _, asked = self.talk("รีบ ๆ ขยับมาทางนี้", model=Model('{"command":"come"}'))
        self.assertEqual(done, [("come", {})])
        self.assertEqual(asked, [])

    def test_nothing_understood_asks_what_was_meant(self):
        done, said, _ = self.talk("จบมังกรเลย")
        self.assertEqual(done, [])
        self.assertIn("หมายถึง", said)
        self.assertIn("จบมังกร", said)


class AnsweringFromFairy(Routing):
    def test_yes_with_no_prefix_reaches_the_waiting_bot(self):
        plugin = self.connect()
        self.type_in_chat("เอาดิลมาให้ฉัน")
        until(lambda: self.page.asking)
        self.assertEqual(self.asked, [])
        self.type_in_chat("ใช่")
        until(lambda: "give" in plugin.names())
        until(lambda: not self.page.asking)
        self.assertEqual(self.asked, [])

    def test_yes_with_no_question_is_ordinary_chat(self):
        self.connect()
        self.type_in_chat("ใช่")
        until(lambda: self.asked)


from tests.test_bench_page import until  # noqa: E402

if __name__ == "__main__":
    unittest.main()
