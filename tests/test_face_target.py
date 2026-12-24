import asyncio
import os
import unittest
from unittest.mock import AsyncMock, patch

from fairy.desktop_errors import DesktopError
from fairy.freefall import drive

FAIRY, CHROME, SPOTIFY, PINNED = 1, 2, 3, 4
WINDOWS = {
    FAIRY: ("Fairy AI", r"C:\p\pythonw.exe"), PINNED: ("Task Manager", r"C:\w\Taskmgr.exe"),
    CHROME: ("lofi - YouTube - Google Chrome", r"C:\c\chrome.exe"), SPOTIFY: ("Song", r"C:\s\Spotify.exe"),
}  # fmt: skip


class FaceTarget(unittest.TestCase):
    def face(self, goal, front=FAIRY, windows=WINDOWS):
        show = AsyncMock(return_value=True)
        with (
            patch.object(drive.apps, "app_windows", return_value=windows),
            patch.object(drive.apps, "foreground", return_value=front),
            patch.object(drive.apps, "window_pid", lambda h: os.getpid() if h == FAIRY else 99),
            patch.object(drive.apps, "bring_front", show),
            patch.object(drive, "ctypes") as api,
        ):
            api.windll.user32.IsIconic.return_value = 0
            api.windll.user32.GetWindowLongW.side_effect = lambda h, _: 0x8 if h.value == PINNED else 0
            asyncio.run(drive.face_target(goal))
        return [call.args[0] for call in show.await_args_list]

    def test_a_typed_request_goes_to_the_window_behind_fairy_never_to_fairy(self):
        self.assertEqual(self.face("กดค้นหา"), [CHROME])
        with self.assertRaises(DesktopError):
            self.face("กดค้นหา", windows={FAIRY: WINDOWS[FAIRY]})

    def test_a_named_app_or_site_wins(self):
        self.assertEqual(self.face("กดเล่นใน Spotify"), [SPOTIFY])
        self.assertEqual(self.face("เปิด YouTube ค้างไว้: กดค้นหา", front=SPOTIFY), [CHROME])
        self.assertEqual(self.face('พิมพ์ "in spotify"'), [CHROME])  # Text to type names no window

    def test_a_named_app_that_is_not_open_never_means_another_window(self):
        closed = {k: v for k, v in WINDOWS.items() if k != SPOTIFY}
        for goal in ("ใน Spotify กดค้นหา", "เปิด Gmail ค้างไว้: กดค้นหา"):
            with self.assertRaises(DesktopError):
                self.face(goal, windows=closed)

    def test_the_users_own_front_window_is_kept(self):
        self.assertEqual(self.face("กดค้นหา", front=SPOTIFY), [])


if __name__ == "__main__":
    unittest.main()
