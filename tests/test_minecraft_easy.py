"""Orders said the way people say them, also by voice, and without the word "เกม" while the bot is in the game."""

import asyncio
import unittest

from fairy.minecraft import describe, parse
from fairy.minecraft_brain import by_heart, translate_orders
from tests.test_minecraft_route import Routing


def WOOD(count=5):
    return ("collect_wood", {"count": count})


class Said(unittest.TestCase):
    def check(self, wanted, *texts):
        for text in texts:
            self.assertEqual(parse(text), wanted, text)

    def test_cutting_trees(self):
        # "ไปตัดต้นไม้" was refused in the game on 2026-11-29
        self.check(
            WOOD(),
            "ไปตัดต้นไม้",
            "ตัดต้นไม้",
            "ช่วยไปตัดต้นไม้ให้หน่อย",
            "โค่นต้นไม้",
            "หาไม้",
            "ช่วยหาไม้ให้ที",
            "ไปเก็บฟืนมา",
            "ตัดไม้ให้หน่อยได้ไหม",
            "แฟรี่ ไปตัดต้นไม้ที",
        )
        self.check(WOOD(10), "ไปตัดต้นไม้ 10 ต้น", "ตัดต้นไม้สิบต้น", "หาไม้มา 10 ท่อน", "เก็บไม้ 10 อันนะครับ")

    def test_walking_and_stopping(self):
        self.check(
            ("follow", {}),
            "ตามมา",
            "ตามฉันมา",
            "เดินตาม",
            "ตามมาด้วย",
            "ตามมาเลย",
            "ช่วยตามฉันมาหน่อยได้ไหม",
        )
        self.check(("come", {}), "มา", "มาหา", "มานี่", "มาตรงนี้", "มาที่นี่หน่อย", "กลับมาหาฉัน")
        self.check(("stop", {}), "หยุด", "หยุดก่อน", "หยุดเลย", "พอแล้ว", "เลิกทำ", "ยกเลิก", "ไม่ต้องแล้ว")
        self.check(("status", {}), "สถานะ", "เลือดเหลือเท่าไหร่", "เลือด", "หิวไหม")

    def test_words_spaced_apart_as_speech_comes_out(self):
        self.check(WOOD(), "ไป ตัด ต้นไม้")
        self.check(("goal", {"item": "stone_sword"}), "ทำ ดาบ หิน", "ช่วย ทำ ดาบ หิน ให้ หน่อย")
        self.check(("follow", {}), "ตาม ฉัน มา")
        self.check(("goto", {"x": -526, "y": 65, "z": 540}), "ไป -526 65 540")

    def test_bamboo_has_two_names(self):
        self.check(("goal", {"item": "bamboo"}), "หาไม้ไผ่", "ขอไผ่")

    def test_what_is_not_an_order_stays_that_way(self):
        for text in (
            "อย่าตามมา",
            "อย่าตัดต้นไม้",
            "ห้ามหยุด",
            "ต้นไม้สวยจัง",
            "วันนี้มาทำงานสาย",
            "ตามข่าวอยู่",
            "มาแล้วเหรอ",
            "เก็บของแล้วไปนอน",
            "หยุดยาวไปไหนดี",
            "สวัสดี",
        ):
            self.assertIsNone(parse(text), text)

    def test_several_steps_by_heart(self):
        self.assertEqual(
            by_heart("ไปตัดต้นไม้ แล้วเอามาให้ฉัน"), [WOOD(), ("give", {"item": "log", "count": 5})]
        )
        self.assertIsNone(by_heart("ไปตัดต้นไม้ แล้วเล่าเรื่องตลก"))
        self.assertEqual(asyncio.run(translate_orders(None, "ตามมา")), [("follow", {})])

    def test_wood_to_be_brought(self):
        self.assertEqual(by_heart("ตัดต้นไม้ให้ฉันหน่อย"), [WOOD()])
        self.assertEqual(by_heart("ไปเอาไม้มาหน่อย"), [WOOD()])
        brought = [WOOD(), ("give", {"item": "log", "count": 5})]
        self.assertEqual(by_heart("ตัดต้นไม้มาให้ฉันหน่อย"), brought)
        self.assertEqual(by_heart("ไปเอาไม้มาให้ฉัน"), brought)
        self.assertEqual(
            by_heart("เอาไม้มาให้ฉัน"), [("give", {"item": "log"})]
        )  # What it already holds

    def test_a_missing_item_is_named(self):
        said = describe("give", {"item": "dirt", "given": 0, "wanted": 0, "reason": "dont_have"})
        self.assertIn("ดิน", said)


class NoPrefix(Routing):
    def test_a_known_order_goes_to_the_bot_while_it_is_in_the_game(self):
        plugin = self.connect()
        self.assertTrue(self.page.easy.isChecked())
        self.type_in_chat("ไปตัดต้นไม้")
        until(lambda: "collect_wood" in plugin.names())
        self.assertEqual(self.asked, [])

    def test_by_voice_or_the_island(self):
        plugin = self.connect()
        self.window.send(quick_prompt="ตาม ฉัน มา")
        until(lambda: self.window.worker is None)
        until(lambda: "follow" in plugin.names())

    def test_ordinary_talk_still_goes_to_the_chat_model(self):
        plugin = self.connect()
        self.type_in_chat("สวัสดี วันนี้เป็นยังไง")
        until(lambda: self.asked)
        self.assertEqual([n for n in plugin.names() if n != "join"], [])

    def test_switched_off_or_not_in_the_game_nothing_is_taken(self):
        self.type_in_chat("ตามมา")
        until(lambda: self.asked)
        plugin = self.connect()
        self.page.easy.setChecked(False)
        self.assertEqual(self.store.preference("minecraft_easy"), "0")
        before = len(self.asked)
        self.type_in_chat("ตามมา")
        until(lambda: len(self.asked) > before)
        self.assertNotIn("follow", plugin.names())


from tests.test_bench_page import until  # noqa: E402

if __name__ == "__main__":
    unittest.main()
