import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fairy.agent import Element, goal_tokens, label_twins
from fairy.freefall import drive, steps
from fairy.media_session import Track


class Twins(unittest.TestCase):
    def test_buttons_with_one_name_are_told_apart_by_what_is_beside_them(self):
        def item(role, name, *bounds):
            return Element((bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2, role, name, bounds=bounds)

        # Places as in the real Spotify window
        liked, chill = item("hyperlink", "Liked Songs", 207, 488, 298, 510), item("hyperlink", "Chill", 540, 488, 600, 510)
        first, second = item("button", "Play", 391, 475, 440, 523), item("button", "Play", 724, 475, 772, 523)
        chip = item("button", "Audiobooks", 380, 440, 460, 470)  # Closer, but above another row
        alone = item("button", "Settings", 10, 10, 60, 40)
        label_twins([chip, liked, first, chill, second, alone])
        self.assertEqual((first.near, second.near, alone.near), ("Liked Songs", "Chill", ""))


class Playing(unittest.TestCase):
    def judge(self, reply, track, before=None, goal="เปิด Spotify กดเล่นเพลย์ลิสที่ถูกใจ", allowed="1", reached=""):
        async def stream(*_, **__):
            yield reply

        agent = SimpleNamespace(goal=goal, log=[], notify=lambda *_: None, drive_options={"music_island": allowed})
        planner = SimpleNamespace(
            agent=agent, worked=False, pressed=False, key_worked=False, to_type="", exact="", track=before, started=lambda: drive.Planner.started(planner), vision=False, observe=AsyncMock(return_value=""), ask_helper=AsyncMock(return_value='done "x"' if reached else None), provider=SimpleNamespace(stream=stream),
            reached=lambda: reached,
        )
        answer = SimpleNamespace(name="step_done", probability=None)
        with (
            patch.object(drive.LocalDecider, "decide", AsyncMock(return_value=[answer])),
            patch.object(drive, "read_track", AsyncMock(return_value=track)) as read,
            patch.object(drive.asyncio, "sleep", AsyncMock()),
        ):
            asyncio.run(drive.Judge(planner).decide([], images=[SimpleNamespace(jpeg=b"")]))
        return answer.probability, agent.log, read.await_count

    def test_windows_says_whether_it_really_plays(self):
        song, silent = Track("Spotify", "A", "B", True), Track("Spotify", "A", "B", False)
        self.assertEqual(self.judge("YES", silent)[0], 0.0)  # The model's word is not enough
        self.assertEqual(self.judge("YES", silent, reached="Liked Songs")[0], 0.0)  # Nor that the playlist is open
        chance, log, _ = self.judge("UNKNOWN", song)
        self.assertEqual(chance, 1.0)
        self.assertIn("A — B", log[0])
        self.assertEqual(self.judge("NO", song)[0], 0.0)
        self.assertIsNone(self.judge("UNKNOWN", song, before=song)[0])  # It played already
        self.assertEqual(self.judge("YES", None)[0], 1.0)  # Windows cannot tell

    def test_a_player_that_never_answers_does_not_hold_the_task(self):
        async def never(picture=True):
            await asyncio.Event().wait()

        with patch("fairy.media_session.read_track", never):
            self.assertIsNone(asyncio.run(asyncio.wait_for(drive.read_track(0.1), 2)))

    def test_it_is_not_read_when_switched_off_or_for_other_goals(self):
        self.assertEqual(self.judge("YES", None, allowed="0")[2], 0)
        for goal in ("กดหยุดเล่น", "กดบันทึก", "เปิดเล่นเกม", 'พิมพ์ "play"'):
            self.assertEqual(self.judge("YES", None, goal=goal)[2], 0, goal)


class Choosing(unittest.TestCase):
    def pick(self, goal, *items):
        marks = {n: Element(0, 0, role, name, near=near) for n, (role, name, near) in enumerate(items, 1)}
        return steps.play_button(goal, marks, goal_tokens)

    def test_the_button_of_the_named_thing_is_chosen(self):
        home = (
            ("combo box", "What do you want to play?", ""), ("button", "Liked Songs Pinned Playlist", ""),
            ("button", "Enable Shuffle for Liked Songs", ""), ("button", "Play", "Previous"), ("hyperlink", "Liked Songs", ""),
            ("button", "Play", "Liked Songs"), ("button", "Play", "Chill"), ("button", "Play Pop Mix", ""),
        )  # fmt: skip
        self.assertEqual(self.pick("เปิด Spotify กดเล่นเพลย์ลิสที่ถูกใจ", *home), ("play", 6))
        self.assertEqual(self.pick("เล่นเพลงที่ถูกใจใน Spotify"[:18], *home), ("play", 6))
        self.assertEqual(self.pick("กดเล่น Chill", *home), ("play", 7))
        self.assertEqual(self.pick("กดเล่น Pop Mix", *home), ("play", 8))
        for unclear in ("กดเล่น", "กดเล่นเพลง", "กดเล่น Jazz"):
            self.assertIsNone(self.pick(unclear, *home), unclear)

    def test_the_site_it_plays_in_is_not_the_name_of_what_to_play(self):
        for goal in ("กดเล่นคลิปวิดีโอที่สองใน YouTube.", "กดเล่นคลิปใน YouTube"):
            self.assertIsNone(self.pick(goal, ("hyperlink", "YouTube Home", ""), ("hyperlink", "Cat video", "")), goal)

    def test_without_a_play_button_the_list_is_opened_and_twins_are_left_to_the_model(self):
        self.assertEqual(self.pick("กดเล่นเพลงที่ถูกใจ", ("button", "Liked Songs Pinned", "")), ("open", 1))
        chill = ("button", "Chill Playlist • me", "")
        self.assertEqual(self.pick("กดเล่น Chill", ("list item", "Chill", ""), chill, ("hyperlink", "Chill", "")), ("open", 2))
        self.assertIsNone(self.pick("กดเล่น Chill", chill, ("button", "Chill Vibes Playlist", "")))
        self.assertIsNone(self.pick("กดเล่น Chill", ("button", "Play", "Chill"), ("button", "Play Chill", "")))


class Replies(unittest.TestCase):
    def test_copied_descriptions_do_not_spoil_a_click(self):
        marks = {4: (216, 463)}
        for reply in (
            '{"action":"click","element":4,"near":"Liked Songs"}',
            '{"action":"click","element":"E4","name":"Play","role":"button"}',
        ):
            self.assertEqual(drive.local_vlm.command_line(reply, marks), "click 216 463 left x1\n")
        for reply in ('{"action":"click","element":9}', '{"action":"click","element":4,"modifier":"ctrl"}'):
            with self.assertRaises(ValueError):
                drive.local_vlm.command_line(reply, marks)

    def test_the_log_holds_no_text(self):
        self.assertEqual(drive.local_vlm.shape('{"action":"type","text":"secret","x":1}'), "type action:str, text:str, x:int")


if __name__ == "__main__":
    unittest.main()
