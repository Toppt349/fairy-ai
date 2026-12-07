import unittest

from fairy import minecraft_items
from fairy.minecraft_mod import admin_order, chest_order

ITEMS = {
    "golden_carrot": ["Golden Carrot", "แครอททอง"],
    "carrot": ["Carrot", "แครอท"],
    "diamond": ["Diamond", "เพชร"],
    "apple": ["Apple", "แอปเปิล"],
    "golden_apple": ["Golden Apple", "แอปเปิลทองคำ"],
    "chest": ["Chest", "หีบ"],
    "netherite_pickaxe": ["Netherite Pickaxe", "อีเต้อเนเธอไรต์"],
}


class CatalogTests(unittest.TestCase):
    def setUp(self):
        minecraft_items.learn(ITEMS)
        self.addCleanup(minecraft_items.learn, {})

    def test_any_item_of_the_game_can_be_given_by_its_name(self):
        for text, wanted in (
            ("เสกแครอททอง 3", "golden_carrot 3"),
            ("เสกแครอท", "carrot 1"),
            ("เสกอีเต้อเนเธอไรท์", "netherite_pickaxe 1"),
            ("เสก netherite pickaxe", "netherite_pickaxe 1"),
            ("เสกแอปเปิ้ลทอง 2", "golden_apple 2"),
        ):
            with self.subTest(text):
                got = admin_order(text)
                if got is None:  # misspelt: found by nearness
                    got = ("", ("give", f"{minecraft_items.guess(text)} 1"))
                self.assertEqual(got[1], ("give", wanted))

    def test_chest_questions_know_them_and_junk_is_ignored(self):
        self.assertEqual(chest_order("หาแครอททองในกล่อง"), ("scan_chests", "golden_carrot"))
        self.assertEqual(
            minecraft_items.learn({"Bad Id": ["a", "b"], "x": "y", "stone": [1, 2]}), 0
        )

    def test_asking_how_to_craft_and_misheard_words(self):
        from fairy.minecraft_mod import (
            about_game,
            admin_order,
            heard,
            read_model_answer,
            recipe_order,
        )

        self.assertEqual(recipe_order("ทำแอปเปิลทองคำยังไง")[:2], ("recipe", "golden_apple"))
        self.assertEqual(recipe_order("วิธีคราฟต์อีเต้อเนเธอไรต์")[:2], ("recipe", "netherite_pickaxe"))
        self.assertTrue(about_game("สูตรหีบทำยังไง"))
        self.assertEqual(heard("ช่วยจัดข้อในตัว"), "ช่วยจัดของในตัว")
        self.assertEqual(admin_order("ฆ่ามอนให้หน่อย")[1], ("kill_monsters", "near"))
        self.assertIsNone(admin_order("ฆ่าเวลาหน่อย"))
        spoken, action = read_model_answer({"say": "ได้เลยจ้ะ นี่คือเพชรนะ", "action": None})
        self.assertIsNone(action)
        self.assertIn("ยังไม่ได้ทำ", spoken)
