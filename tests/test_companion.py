import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy import companion
from fairy.companion import (
    blocked,
    clamp_seconds,
    clean_remark,
    daypart,
    delay_ms,
    directive,
    join_interval,
    split_interval,
)
from fairy.core import Message, Profile, Provider
from fairy.providers import ChatProvider
from fairy.storage import Storage

QUIET = dict(
    enabled=True,
    busy=False,
    voice_state="armed",
    away=3.0,
    full_screen=False,
    quiet_full_screen=True,
    has_model=True,
    online=False,
    online_allowed=True,
)


class IntervalTests(unittest.TestCase):
    def test_the_interval_is_kept_between_the_shortest_and_the_longest(self):
        self.assertEqual(clamp_seconds(5), companion.MIN_SECONDS)
        self.assertEqual(clamp_seconds("90"), 90)
        self.assertEqual(clamp_seconds(10**6), companion.MAX_SECONDS)
        self.assertEqual(clamp_seconds("not a number"), companion.DEFAULT_SECONDS)
        self.assertEqual(clamp_seconds(None), companion.DEFAULT_SECONDS)

    def test_it_is_shown_in_minutes_when_it_divides_evenly_and_in_seconds_otherwise(self):
        self.assertEqual(split_interval(300), (5, "minutes"))
        self.assertEqual(split_interval(90), (90, "seconds"))
        self.assertEqual(split_interval(1), (companion.MIN_SECONDS, "seconds"))
        self.assertEqual(join_interval(5, "minutes"), 300)
        self.assertEqual(join_interval(45, "seconds"), 45)
        self.assertEqual(join_interval(1, "seconds"), companion.MIN_SECONDS)
        for seconds in (20, 60, 90, 300, 3600, 7200):
            self.assertEqual(join_interval(*split_interval(seconds)), seconds)

    def test_the_next_time_varies_a_little_around_the_interval(self):
        rng = random.Random(1)
        times = [delay_ms(300, rng) for _ in range(200)]
        self.assertGreaterEqual(min(times), 300 * 850)
        self.assertLessEqual(max(times), 300 * 1150)
        self.assertGreater(len(set(times)), 100)


class QuietTests(unittest.TestCase):
    def test_it_may_speak_when_nothing_is_in_the_way(self):
        self.assertEqual(blocked(**QUIET), "")

    def test_each_reason_to_stay_quiet(self):
        cases = {
            "off": dict(enabled=False),
            "no model": dict(has_model=False),
            "busy": dict(busy=True),
            "voice": dict(voice_state="listening"),
            "away": dict(away=companion.AWAY_SECONDS),
            "full screen": dict(full_screen=True),
            "online not allowed": dict(online=True, online_allowed=False),
        }
        for reason, change in cases.items():
            with self.subTest(reason):
                self.assertEqual(blocked(**{**QUIET, **change}), reason)
        for state in ("transcribing", "speaking", "starting"):
            self.assertEqual(blocked(**{**QUIET, "voice_state": state}), "voice")

    def test_full_screen_only_matters_when_the_user_asked_for_quiet(self):
        self.assertEqual(blocked(**{**QUIET, "full_screen": True, "quiet_full_screen": False}), "")
        self.assertEqual(blocked(**{**QUIET, "away": 99999, "quiet_full_screen": False}), "away")

    def test_an_online_model_is_fine_when_it_is_allowed(self):
        self.assertEqual(blocked(**{**QUIET, "online": True}), "")

    def test_the_windows_checks_return_sane_values(self):
        self.assertGreaterEqual(companion.idle_seconds(), 0.0)
        self.assertIn(companion.full_screen_app(), (True, False))


class PresenceTests(unittest.TestCase):
    """A USB microphone's volume knob sent a signal 18 times a second, and Windows never called the PC idle."""

    def setUp(self):
        self.who, self.now, self.keys = companion.Presence(), 1000.0, []

    def after(self, seconds, windows, place=(5, 5), step=1.0):
        """What it says after looking every `step` seconds. windows: Windows' own idle time, as a number or by the clock."""
        for _ in range(round(seconds / step)):
            self.now += step
            said = windows(self.now) if callable(windows) else windows
            idle = self.who.idle(self.now, said, place, lambda: self.keys.append(self.now) or self.key)
        return idle

    key = False

    def test_a_device_that_never_rests_does_not_hide_that_the_user_left(self):
        self.after(5, 0.03)
        self.assertGreaterEqual(self.after(companion.AWAY_SECONDS, 0.03), companion.AWAY_SECONDS)
        self.assertLess(self.after(1, 0.03, place=(6, 5)), 1)  # The pointer moved
        self.assertGreater(self.after(200, 0.03, place=(6, 5)), 190)
        self.key = True
        self.assertLess(self.after(1, 0.03, place=(6, 5)), 1)  # A key went down

    def test_without_such_a_device_windows_is_believed(self):
        left = self.now
        self.assertAlmostEqual(self.after(300, lambda now: now - left), 300)
        self.assertEqual(self.after(1, 0.0), 0.0)  # The wheel or a pen: neither moves the pointer nor is a key
        # Reading with the wheel for ten minutes, with short pauses
        self.assertLess(self.after(600, lambda now: now % 5), 5)

    def test_a_device_that_starts_while_the_user_is_away_is_seen_through_in_a_minute(self):
        left = self.now
        self.after(400, lambda now: now - left)
        self.assertGreater(self.after(70, 0.03), 400)

    def test_looking_only_now_and_then_is_enough(self):
        self.after(300, 0.03, step=300)
        self.assertGreaterEqual(self.after(600, 0.03, step=300), companion.AWAY_SECONDS)

    def test_the_island_goes_by_the_same_answer(self):
        from fairy import island

        with patch.object(island, "idle_seconds", return_value=321.0):
            self.assertEqual(island.FairyIsland.idle_seconds(None), 321.0)

    def test_the_keys_are_not_asked_at_every_frame(self):
        self.after(10, 0.03, step=0.02)
        self.assertLessEqual(len(self.keys), 45)
        self.keys.clear()
        self.after(10, 30.0, step=0.02)  # Windows says that nothing at all was touched
        self.assertFalse(self.keys)


class AskingTests(unittest.TestCase):
    def test_with_a_picture_the_model_is_told_to_talk_about_what_the_user_is_doing(self):
        text = directive(with_picture=True, recent=[], music="", daypart="")
        self.assertIn("กำลังทำอะไร", text)
        self.assertIn("รหัสผ่าน", text)  # And not to read private things
        self.assertIn("SKIP", text)
        self.assertNotIn("ห้ามพูดถึงหน้าจอ", text)

    def test_without_a_picture_it_is_a_chat_about_something_else(self):
        text = directive(with_picture=False, recent=[], music="", daypart="")
        self.assertIn("ห้ามพูดถึงหน้าจอ", text)
        self.assertIn("แก้เหงา", text)
        self.assertNotIn("รูปหน้าจอของผู้ใช้แนบมา", text)

    def test_earlier_remarks_music_and_the_time_of_day_are_mentioned(self):
        text = directive(
            with_picture=False,
            recent=["พักสายตาหน่อยนะ", "วันนี้เป็นไงบ้าง"],
            music="Song — Band",
            daypart=daypart(22),
        )
        self.assertIn("- พักสายตาหน่อยนะ", text)
        self.assertIn("อย่าพูดซ้ำ", text)
        self.assertIn("Song — Band", text)
        self.assertIn("ค่ำแล้ว", text)
        self.assertEqual(
            [daypart(h) for h in (3, 8, 12, 15, 19)],
            ["ดึกมากแล้ว", "ตอนเช้า", "ช่วงเที่ยง", "ตอนบ่าย", "ตอนเย็น"],
        )

    def test_only_a_usable_short_remark_is_kept(self):
        self.assertEqual(clean_remark("SKIP"), "")
        self.assertEqual(clean_remark("skip."), "")
        self.assertEqual(clean_remark("ASK: อะไรดี\n- ก"), "")
        self.assertEqual(clean_remark("   "), "")
        self.assertEqual(clean_remark(None), "")
        self.assertEqual(clean_remark('"พักหน่อยไหมคะ"'), "พักหน่อยไหมคะ")
        self.assertEqual(clean_remark("**ทำงานหนักเลยนะ**\n\n# ดื่มน้ำด้วย"), "ทำงานหนักเลยนะ ดื่มน้ำด้วย")
        long = clean_remark("คำ " * 300)
        self.assertLessEqual(len(long), companion.MAX_REMARK + 1)
        self.assertTrue(long.endswith("…"))


class ChatShapeTests(unittest.TestCase):
    """A chat that Fairy started, or in which it spoke twice, must still look normal to the model."""

    def turns(self, *messages):
        provider = ChatProvider(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "m")
        )
        return [(t["role"], t["content"]) for t in provider._turns(list(messages))]

    def test_a_chat_that_starts_with_fairy_gets_an_opening_user_line(self):
        turns = self.turns(Message("assistant", "สวัสดีค่ะ"), Message("user", "ว่าไง"))
        self.assertEqual([r for r, _ in turns], ["user", "assistant", "user"])
        self.assertEqual(turns[1][1], "สวัสดีค่ะ")

    def test_two_messages_from_the_same_side_in_a_row_are_joined(self):
        turns = self.turns(
            Message("user", "ก"),
            Message("assistant", "ข"),
            Message("assistant", "ค"),
            Message("user", "ง"),
        )
        self.assertEqual(turns, [("user", "ก"), ("assistant", "ข\n\nค"), ("user", "ง")])

    def test_a_message_with_a_picture_is_not_joined_into_text(self):
        pictured = Message("user", "ดูนี่", images=(b"x",))
        turns = ChatProvider(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234/v1", "m")
        )._turns([Message("user", "ก"), pictured])
        self.assertEqual(len(turns), 2)

    def test_an_ordinary_chat_is_unchanged(self):
        turns = self.turns(Message("user", "ก"), Message("assistant", "ข"), Message("user", "ค"))
        self.assertEqual(turns, [("user", "ก"), ("assistant", "ข"), ("user", "ค")])


class StorageTests(unittest.TestCase):
    def test_a_remark_starts_a_chat_or_joins_the_open_one(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Storage(Path(folder) / "f.sqlite3")
            try:
                conversation = store.add_remark(None, "วันนี้เป็นไงบ้างคะ")
                self.assertTrue(store.conversations()[0].title.startswith("ชวนคุย"))
                self.assertEqual(store.add_remark(conversation, "พักหน่อยไหมคะ"), conversation)
                rows = store.messages(conversation)
                self.assertEqual(
                    [(m.role, m.status) for m in rows], [("assistant", "complete")] * 2
                )
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
