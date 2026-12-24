"""What the chat model is given about turns Fairy handled itself (screen commands and the game bot)."""

import unittest
from unittest.mock import patch

from test_busy_voice import BusyCase

from fairy import home_iot
from fairy.core import HELD_RESULT, LOCAL_RESULT, Profile, Provider
from fairy.minecraft_page import LOCAL_STATUS as GAME_STATUS

SECRET = "ข้อความบนหน้าจอ " + "ก" * 900


class ChatHistoryTests(BusyCase):
    def chat(self, online=False):
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "tiny"), "th", "dark"
        )
        window = self.window()
        if online:
            window.profile = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "tiny")
        return window

    def turn(self, window, words, reply, status="complete"):
        window.conversation, response = self.store.begin_turn(
            window.conversation, words, user_status=status
        )
        self.store.finish_turn(response, reply, status)

    def sent(self, window):
        window.cloud_consents.add((window.conversation, window.profile.endpoint))
        with patch.object(window.credentials, "read", return_value="test-only-token"):
            context = window.prepare_chat(
                "หมายถึงอันเมื่อกี้", "offline" if window.profile.local else "auto", None
            )[2]
        return [(m.role, m.content) for m in context[:-1]]

    def test_a_local_model_sees_the_command_and_a_short_marked_result(self):
        window = self.chat()
        self.turn(window, "เปิด Spotify", SECRET)
        history = self.sent(window)
        self.assertEqual(history[0], ("user", "เปิด Spotify"))
        self.assertEqual(history[1][0], "assistant")
        self.assertTrue(history[1][1].startswith(LOCAL_RESULT))
        self.assertIn("ข้อความบนหน้าจอ", history[1][1])
        self.assertLessEqual(len(history[1][1]), len(LOCAL_RESULT) + 301)

    def test_an_online_model_sees_the_command_but_never_the_result(self):
        window = self.chat(online=True)
        self.turn(window, "เปิด Spotify", SECRET)
        self.assertEqual(self.sent(window), [("user", "เปิด Spotify"), ("assistant", HELD_RESULT)])

    def test_several_bot_lines_become_one_reply(self):
        for online in (False, True):
            with self.subTest(online=online):
                window = self.chat(online)
                self.turn(window, "เกม ตามมา", "[Minecraft] รับทราบ", GAME_STATUS)
                self.store.add_remark(window.conversation, "[Minecraft] มาถึงแล้ว", GAME_STATUS)
                history = self.sent(window)
                self.assertEqual([role for role, _ in history], ["user", "assistant"])
                self.assertEqual(history[0][1], "เกม ตามมา")
                if online:
                    self.assertEqual(history[1][1], HELD_RESULT)
                else:
                    self.assertIn("รับทราบ", history[1][1])
                    self.assertIn("มาถึงแล้ว", history[1][1])

    def test_home_readings_stay_on_this_pc(self):
        asked = ("user", "อุณหภูมิห้องเท่าไร")
        for online, answer in ((False, "[ไฟบ้าน] 31 องศา"), (True, HELD_RESULT)):
            with self.subTest(online=online):
                window = self.chat(online)
                self.turn(window, asked[1], "31 องศา", home_iot.LOCAL_STATUS)
                self.assertEqual(self.sent(window), [asked, ("assistant", answer)])


if __name__ == "__main__":
    unittest.main()
