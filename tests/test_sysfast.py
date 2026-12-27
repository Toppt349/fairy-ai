"""Per-app volume and the selected File Explorer file, with stand-ins for the Windows libraries."""

import unittest

from fairy import desktop_control as desktop
from fairy import sysfast


class Volume:
    def __init__(self):
        self.level = None

    def SetMasterVolume(self, level, context):
        self.level = level


class Session:
    def __init__(self, name):
        self.Process = type("P", (), {"name": lambda _self: name})() if name else None
        self.SimpleAudioVolume = Volume()


class Window:
    def __init__(self, hwnd, paths):
        self.HWND = hwnd
        self.Document = type(
            "D", (), {"SelectedItems": lambda _self: [type("I", (), {"Path": p}) for p in paths]}
        )()


class Shell:
    def __init__(self, *windows):
        self._windows = windows

    def Windows(self):
        return self._windows


class Requests(unittest.TestCase):
    def test_volume_phrases(self):
        for text, wanted in (
            ("ลดเสียง Chrome เหลือ 20%", ("Chrome", 20)),
            ("ตั้งเสียง Spotify 30 เปอร์เซ็นต์", ("Spotify", 30)),
            ("เพิ่มเสียง chrome เป็น 150", ("chrome", 100)),
            ("set Chrome volume to 20%", ("Chrome", 20)),
        ):
            self.assertEqual(sysfast.volume_request(text), wanted, text)
        self.assertIsNone(sysfast.volume_request("เปิดเสียงเพลง"))

    def test_the_router_turns_them_into_commands_without_the_agent(self):
        plan = desktop.command("ลดเสียง Chrome เหลือ 20%", apps=[])
        self.assertEqual((plan.action, plan.target, plan.value), ("volume", "Chrome", (20,)))
        self.assertEqual(desktop.command("ไฟล์ที่เลือกอยู่ที่ไหน", apps=[]).action, "filepath")
        self.assertFalse(desktop.Command("volume").opens_app)  # Needs the screen-control permission

    def test_the_selected_file_question(self):
        self.assertTrue(sysfast.asks_selected_file("พาธไฟล์ที่เลือก"))
        self.assertTrue(sysfast.asks_selected_file("selected file path"))
        self.assertFalse(sysfast.asks_selected_file("เปิดไฟล์ที่เลือก"))


class Media(unittest.TestCase):
    def test_bare_media_commands(self):
        for text, wanted in (
            ("เพลงถัดไป", "next"),
            ("ข้ามเพลง", "next"),
            ("skip", "next"),
            ("เพลงก่อนหน้า", "previous"),
            ("หยุดเพลง", "playpause"),
            ("หยุดเพลงก่อน", "playpause"),
            ("หยุดเพลงนี้ไว้ก่อน", "playpause"),
            ("เล่นต่อ", "playpause"),
            ("pause", "playpause"),
            ("ปิดเสียง", "mute"),
            ("เบาลง", "down"),
            ("volume up", "up"),
        ):
            self.assertEqual(sysfast.media_request(text), (wanted, ""), text)

    def test_a_named_song_or_app_is_left_to_the_agent(self):
        self.assertEqual(sysfast.media_request("เพลงถัดไปใน Spotify"), ("next", "Spotify"))
        self.assertEqual(sysfast.media_request("skip on Spotify"), ("next", "Spotify"))
        for text in (
            "เล่นเพลง Bodyslam",
            "เปิด Spotify",
            "เล่นเพลงถัดไปใน Spotify แล้วค้นหา",
            "ข้ามไปหน้าถัดไป",
        ):
            self.assertIsNone(sysfast.media_request(text), text)

    def test_the_router_makes_a_command_that_needs_no_screen_session(self):
        plan = desktop.command("เพลงถัดไป", apps=[])
        self.assertEqual((plan.action, plan.target, plan.value), ("media", "next", ("",)))
        self.assertFalse(plan.opens_app)


class Windows(unittest.TestCase):
    def test_only_the_named_program_changes(self):
        chrome, music, system = Session("chrome.exe"), Session("Spotify.exe"), Session(None)
        done = sysfast.set_app_volume("Chrome", 20, [chrome, music, system])
        self.assertEqual(done, ["chrome.exe"])
        self.assertEqual(chrome.SimpleAudioVolume.level, 0.2)
        self.assertIsNone(music.SimpleAudioVolume.level)

    def test_an_unknown_program_is_reported_not_guessed(self):
        with self.assertRaises(sysfast.Unavailable):
            sysfast.set_app_volume("Zoom", 20, [Session("chrome.exe")])

    def test_the_front_explorer_window_wins(self):
        shell = Shell(Window(1, [r"C:\a.txt"]), Window(2, [r"C:\b.txt", r"C:\c.txt"]))
        self.assertEqual(sysfast.selected_files(shell, foreground=2), [r"C:\b.txt", r"C:\c.txt"])
        self.assertEqual(sysfast.selected_files(shell, foreground=9), [r"C:\a.txt"])

    def test_nothing_selected_is_reported(self):
        with self.assertRaises(sysfast.Unavailable):
            sysfast.selected_files(Shell(Window(1, [])), foreground=1)


if __name__ == "__main__":
    unittest.main()
