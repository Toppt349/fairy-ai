import asyncio
import unittest
from types import SimpleNamespace as Row
from unittest.mock import AsyncMock, patch

from fairy.desktop_errors import DesktopError
from fairy.freefall import song


def button(name, x=0):
    return Row(role="button", name=name, near="", x=x, y=0)


FOUND = [button("Play"), button("Play Earrings"), button("Play Sunflower 1 hour"), button("Play Sunflower", 254)]


class Song(unittest.TestCase):
    def play(self, screens, track=None):
        """(result, clicks)"""
        session = Row(call=AsyncMock(), check=lambda: None)
        states = iter(screens)
        with (
            patch.object(song.os, "startfile", create=True) as start,
            patch.object(song, "snapshot_text"),
            patch.object(song, "screen_state", side_effect=lambda *_: ("", "", next(states, screens[-1]))),
            patch.object(song.asyncio, "sleep", AsyncMock()),
        ):
            try:
                result = asyncio.run(
                    song.play(Row(notify=lambda _: None), session, "sunflower", AsyncMock(return_value=track))
                )
            except DesktopError as error:
                result = error.reason
        start.assert_called_once_with("spotify:search:sunflower")
        return result, [c.kwargs["loc"] for c in session.call.await_args_list if c.args[0] == "Click"]

    def test_the_title_is_taken_from_the_request(self):
        for goal in (
            "เปิด Spotify แล้วกดเล่นเพลง sunflower", "เล่นเพลง sunflower ใน Spotify ให้หน่อย",
            "เปิด Spotify แล้วค้นหา sunflower แล้วกดเล่น", "open Spotify and play the song sunflower",
        ):  # fmt: skip
            self.assertEqual(song.wanted(goal), "sunflower", goal)
        for goal in (
            "เปิด Spotify แล้วกดเล่นเพลย์ลิสต์ที่ถูกใจ", "เปิด Spotify แล้วเล่นเพลงที่ถูกใจ", "เล่นเพลง sunflower",
            "เปิด Spotify แล้วเล่นเพลงถัดไป", "เปิด Spotify แล้วกดเล่น Chill",
        ):  # fmt: skip
            self.assertEqual(song.wanted(goal), "", goal)

    def test_the_exact_title_is_pressed_once_the_results_are_there(self):
        track = Row(title="Sunflower", playing=True)
        self.assertEqual(self.play([[], [], FOUND], track), (("spotify_play_result", "Sunflower"), [[254, 0]]))

    def test_the_top_result_comes_before_another_song_with_the_same_title(self):
        top = [Row(role="hyperlink", name="Sunflower - Spider-Man", near="", x=568, y=168), Row(role="button", name="Play", near="", x=1322, y=179)]
        lower = [Row(role="button", name="Play Sunflower", near="", x=254, y=287)]
        player = [Row(role="button", name="Play", near="", x=960, y=976)]
        self.assertEqual(song.pick([Row(role="hyperlink", name="Sunflower", near="", x=335, y=277)] + player + top + lower, "sunflower"), (top[1], "Sunflower - Spider-Man"))
        self.assertEqual(song.pick(player + top[:1] + lower, "sunflower"), (lower[0], "Sunflower"))

    def test_another_song_or_silence_is_never_reported_as_success(self):
        for track in (None, Row(title="Advertisement", playing=True), Row(title="Sunflower", playing=False)):
            self.assertEqual(self.play([FOUND], track), ("desktop_unverified", [[254, 0]]))

    def test_the_pause_button_counts_when_windows_does_not_tell(self):
        paused = [button("Pause Sunflower")]
        self.assertEqual(self.play([FOUND, paused])[0], ("spotify_play_result", "Sunflower"))
        self.assertEqual(self.play([paused]), (("spotify_play_result", "Sunflower"), []))  # Plays already


if __name__ == "__main__":
    unittest.main()