"""A phone the user allowed on the PC may open apps and known websites there, and nothing more."""

from unittest.mock import patch

from fairy.apps import App, Catalog
from fairy.desktop_control import DesktopError
from fairy.phone_ui import PhoneDialog
from tests import test_phone_app as app


class Opening(app.Base):
    def prepared(self, allow=True, fail=False):
        window = self.ready()
        found = Catalog(lambda: (App("Google Chrome", "chrome"), App("Notepad", "notepad")))
        found.load()
        self.opened = []

        async def execute(plan, *args, **kwargs):
            if fail:
                raise DesktopError("desktop_launch_failed", plan.target)
            self.opened.append(plan)
            return "desktop_opened_result", plan.target

        for target, value in (
            ("fairy.desktop_control.installed", found),
            ("fairy.phone_bridge.execute", execute),
        ):
            patcher = patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        web = self.paired(window)
        (device,) = window.phone.pairing.devices()
        if allow:
            window.phone.pairing.allow(device.id, True)
        return window, web, device

    def text(self, web, words):
        _, events = self.say(web, words)
        return "".join(e.get("delta", "") for e in events)

    def test_an_allowed_phone_opens_an_app_and_a_known_website(self):
        window, web, _ = self.prepared()
        self.assertIn("Google Chrome", self.text(web, "เปิด Chrome"))
        self.text(web, "เปิดยูทูป")
        self.assertEqual(
            [(p.action, p.target) for p in self.opened],
            [("launch", "Google Chrome"), ("website", "YouTube")],
        )
        self.assertEqual(self.asked, [])  # No model was needed
        (chat,) = self.store.conversations()
        self.assertEqual(self.store.messages(chat.id)[0].content, "เปิด Chrome")

    def test_without_the_permission_nothing_opens(self):
        window, web, _ = self.prepared(allow=False)
        self.assertEqual(self.text(web, "เปิด Chrome"), window.t("phone_not_allowed"))
        self.assertEqual(self.opened, [])

    def test_everything_else_stays_on_the_pc(self):
        window, web, _ = self.prepared()
        for words in (
            "คุมจอ: เปิด Chrome แล้วพิมพ์รหัส",
            "ปิด Chrome",
            "เปิด Notepad แล้วพิมพ์สวัสดี",
            "เปิด https://example.com/login",
            "แคปหน้าจอ",
        ):
            with self.subTest(words):
                self.assertEqual(self.text(web, words), window.t("phone_only_open"))
        self.assertEqual(self.opened, [])
        self.assertEqual(self.asked, [])

    def test_ordinary_talk_still_goes_to_the_model(self):
        _, web, _ = self.prepared()
        self.assertEqual(self.text(web, "สวัสดี"), "ค่ะ")

    def test_the_pc_rules_still_apply(self):
        window, web, _ = self.prepared()
        self.store.set_preference("desktop_control", "0")
        self.store.set_preference("desktop_launch", "0")
        self.assertEqual(self.text(web, "เปิด Chrome"), window.t("desktop_disabled"))
        self.store.set_preference("desktop_launch", "1")
        self.store.set_preference("web_mode", "offline")
        self.assertEqual(self.text(web, "เปิดยูทูป"), window.t("desktop_offline_browser"))
        self.assertEqual(self.opened, [])

    def test_a_failure_is_reported_truthfully(self):
        window, web, _ = self.prepared(fail=True)
        self.assertEqual(
            self.text(web, "เปิด Chrome"),
            window.t("desktop_launch_failed", value="Google Chrome"),
        )

    def test_the_permission_ends_with_removal_and_is_not_saved(self):
        window, _, device = self.prepared()
        pairing = window.phone.pairing
        self.assertTrue(pairing.may_open(device.id))
        self.assertFalse(type(pairing)(pairing.file).may_open(device.id))
        pairing.revoke(device.id)
        self.assertFalse(pairing.may_open(device.id))

    def test_the_pc_asks_before_allowing_a_device(self):
        window, _, device = self.prepared(allow=False)
        dialog = PhoneDialog(window)
        self.addCleanup(dialog.close)
        with patch.object(window, "confirm", return_value=False):
            dialog.allows[0].click()
        self.assertFalse(window.phone.pairing.may_open(device.id))
        self.assertFalse(dialog.allows[0].isChecked())
        with patch.object(window, "confirm", return_value=True):
            dialog.allows[0].click()
        self.assertTrue(window.phone.pairing.may_open(device.id))
        dialog.allows[0].click()
        self.assertFalse(window.phone.pairing.may_open(device.id))
