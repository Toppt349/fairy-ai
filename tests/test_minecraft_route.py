"""Ordering the bot from Fairy's own chat and the Island: the message starts with "เกม" or "mc"."""

import unittest
from unittest.mock import patch

from PySide6.QtTest import QTest

from fairy.core import LOCAL_RESULT
from fairy.minecraft_page import game_order
from fairy.providers import ChatProvider
from tests.test_bench_page import until
from tests.test_minecraft_page import MinecraftCase


class Prefix(unittest.TestCase):
    def test_only_a_word_of_its_own_sends_to_the_game(self):
        for text, order in (
            ("เกม ตามมา", "ตามมา"),
            ("  ในเกม: ทำดาบหิน", "ทำดาบหิน"),
            ("mc stop", "stop"),
            ("MC: follow me", "follow me"),
            ("minecraft ไป -526 65 540", "ไป -526 65 540"),
            ("มายคราฟ เก็บไม้ 3", "เก็บไม้ 3"),
        ):
            self.assertEqual(game_order(text), order, text)
        for text in ("เกมนี้สนุกไหม", "เกม", "mc", "mcdonald อร่อย", "ตามมา", "เล่นเกม ด้วยกัน", ""):
            self.assertIsNone(game_order(text), text)


class Routing(MinecraftCase):
    def setUp(self):
        super().setUp()
        self.asked = []

        async def stream(provider, messages, *, system=None):
            self.asked.append([m.content for m in messages])
            yield "คำตอบธรรมดา"

        patcher = patch.object(ChatProvider, "stream", stream)
        patcher.start()
        self.addCleanup(patcher.stop)

    def type_in_chat(self, text):
        self.window.nav["chat"].click()
        self.window.input.setPlainText(text)
        self.window.send()
        until(lambda: self.window.worker is None)
        QTest.qWait(50)

    def chat(self):
        return [m.content for m in self.store.messages(self.window.conversation)]

    def test_an_order_from_the_main_chat_reaches_the_bot_and_the_replies_come_back(self):
        plugin = self.connect()
        self.type_in_chat("เกม ตามมา")
        until(lambda: "follow" in plugin.names())
        until(lambda: any("ตามมาแล้ว" in line for line in self.chat()))
        self.assertEqual(self.chat()[0], "เกม ตามมา")
        self.assertTrue(all(line.startswith("[Minecraft]") for line in self.chat()[1:]))
        self.assertEqual(self.asked, [])  # No chat model was asked
        self.assertEqual(self.window.input.toPlainText(), "")

    def test_an_order_from_the_island(self):
        plugin = self.connect()
        self.window.send(quick_prompt="mc มาหา")
        until(lambda: self.window.worker is None)
        until(lambda: "come" in plugin.names())
        until(lambda: any("มาถึงแล้ว" in line for line in self.chat()))

    def test_without_a_bot_in_the_game_it_says_so_and_sends_nothing(self):
        self.type_in_chat("เกม ตามมา")
        self.assertIn("เข้าเกม", self.chat()[-1])
        self.assertEqual(self.asked, [])

    def test_a_local_model_is_given_the_order_and_a_marked_result(self):
        self.connect()
        self.type_in_chat("เกม ตามมา")
        until(lambda: any("ตามมาแล้ว" in line for line in self.chat()))
        self.type_in_chat("สวัสดี")
        until(lambda: self.asked)
        sent = " ".join(self.asked[-1])
        self.assertIn("เกม ตามมา", sent)
        self.assertIn(LOCAL_RESULT, sent)

    def test_what_was_ordered_inside_the_game_stays_out_of_the_chat(self):
        plugin = self.connect()
        self.type_in_chat("เกม ตามมา")
        until(lambda: any("ตามมาแล้ว" in line for line in self.chat()))
        before = len(self.chat())
        plugin.game("owner_chat", message="มาหา", stopped=False)
        until(lambda: "มาถึงแล้ว" in self.shown())
        QTest.qWait(100)
        self.assertEqual(len(self.chat()), before)


if __name__ == "__main__":
    unittest.main()
