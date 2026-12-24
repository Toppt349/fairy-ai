import asyncio
import unittest
from unittest import mock

from fairy import desktop_control, play_media


class WantedTests(unittest.TestCase):
    def test_a_named_song_or_clip_is_picked_up(self):
        for text, name in (
            ("เปิดเพลง Love Story", "Love Story"),
            ("เปิดเพลงรักแรกพบในยูทูบ", "รักแรกพบ"),
            ("เล่นคลิป ตลกแมว", "ตลกแมว"),
            ("เปิดยูทูบแล้วเปิดเพลง Yellow", "Yellow"),
            ("play the song Yellow on YouTube", "Yellow"),
        ):
            self.assertEqual(play_media.wanted(text), name, text)

    def test_other_requests_are_left_alone(self):
        for text in (
            "เปิดเพลง", "เปิดเพลงต่อ", "เล่นเพลงถัดไป", "เปิดคลิปนี้", "เปิดเพลงใน YouTube",
            "เปิดเพลง Yellow ใน Spotify", "เปิดโฟลเดอร์เพลง", "play next song", "open notepad",
            "เปิดคลิปวิดีโอหน้าแรกของ YouTube", "เปิดคลิปหน้าแรกของ YouTube",
            "กดเล่นคลิปวิดีโอหน้าแรกของ YouTube", "เปิดคลิปแรกของ YouTube",
            "open the first video on YouTube", "play home page video",
        ):
            self.assertEqual(play_media.wanted(text), "", text)

    def test_onscreen_youtube_home_video_routes_to_agent(self):
        for text in (
            "เปิดคลิปวิดีโอหน้าแรกของ YouTube",
            "เปิดคลิปแรกของ YouTube",
            "กดเล่นคลิปวิดีโอหน้าแรกของ YouTube",
        ):
            plan = desktop_control.command(text, [])
            self.assertIsNotNone(plan, text)
            self.assertEqual(plan.action, "agent", text)

    def test_the_command_needs_no_screen_control(self):
        plan = desktop_control.command("ช่วยเปิดเพลง Love Story ให้หน่อย", [])
        self.assertEqual((plan.action, plan.target), ("play", "Love Story"))
        self.assertTrue(plan.opens_app and plan.uses_browser)


class PageTests(unittest.TestCase):
    PAGE = '{"videoRenderer":{"videoId":"abc123DEF45","thumbnail":{},"title":{"runs":[{"text":"Love \u0026 Story"}]}}}'

    def test_the_first_result_is_read(self):
        self.assertEqual(play_media.first_video(self.PAGE), ("abc123DEF45", "Love & Story"))
        self.assertIsNone(play_media.first_video("<html>consent</html>"))

    def test_running_it_opens_the_video_or_else_the_search(self):
        for found, key, start in (
            (("https://www.youtube.com/watch?v=abc123DEF45", "T"), "desktop_play_result", "watch"),
            (("https://www.youtube.com/results?search_query=x", ""), "desktop_play_search_result", "results"),
        ):
            opened = []
            with mock.patch.object(play_media, "find", return_value=found):
                result = asyncio.run(
                    desktop_control.execute(
                        desktop_control.Command("play", "x"), lambda *_: None, open_website=opened.append
                    )
                )
            self.assertEqual(result[0], key)
            self.assertIn(start, opened[0])


if __name__ == "__main__":
    unittest.main()
