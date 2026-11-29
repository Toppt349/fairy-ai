"""A request to close something must never be "corrected" into opening it."""

import unittest
from unittest.mock import patch

from fairy import desktop_control, routing, tolerant
from fairy.apps import App, Catalog

APPS = (App("Google Chrome", "chrome"), App("Notepad", "notepad"), App("Calculator", "calc"))
OPENING = {"launch", "website", "switch", "open"}


class CloseIsNotOpen(unittest.TestCase):
    def plan(self, text):
        catalog = Catalog(lambda: APPS)
        catalog.load()
        with patch.object(desktop_control, "installed", catalog):
            return desktop_control.command(text)

    def test_a_close_request_goes_to_screen_control(self):
        for text in (
            "ปิด Chrome",
            "ปิดChrome",
            "ปิดโครม",
            "ปิดโปรแกรม Chrome",
            "ปิดแอป Chrome",
            "ช่วยปิด Notepad ให้หน่อย",
            "แฟรี่ ปิดเครื่องคิดเลข",
            "ปิด YouTube",
        ):
            with self.subTest(text):
                plan = self.plan(text)
                self.assertEqual(plan.action, "agent")
                self.assertIn("ปิด", plan.target)

    def test_a_mistyped_close_is_never_read_as_open(self):
        for text in ("ปิ้ด Chrome", "ปีด Chrome", "ปด Chrome", "ปดโปรแกรม Chrome", "ปิ๊ด YouTube"):
            with self.subTest(text):
                plan = self.plan(text)
                self.assertNotIn(plan and plan.action, OPENING)

    def test_the_camera_is_not_opened_by_a_mistyped_close(self):
        for text in ("ปดกล้อง", "ปีดกล้อง"):
            with self.subTest(text):
                found = routing.camera_intent(text, True)
                self.assertNotEqual(getattr(found, "action", found), "open")

    def test_a_mistyped_open_is_still_understood(self):
        for text in ("เปดโครม", "เปิ ดโครม", "เปิกโครม"):
            with self.subTest(text):
                self.assertIn("เปิด", " ".join(tolerant.variants(text, ("เปิด",))))


if __name__ == "__main__":
    unittest.main()
