"""The phone inside the app: it can only talk, never at the same time as the PC, and only while switched on."""

import asyncio
import json
import threading
import unittest
from datetime import datetime
from unittest.mock import patch

import httpx
from PySide6.QtWidgets import QApplication

from fairy.core import Profile, Provider
from fairy.phone_ui import PhoneDialog
from fairy.providers import ChatProvider
from tests import test_desktop as desktop


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def ready(self, provider=Provider.LM_STUDIO, endpoint="http://127.0.0.1:1234", pieces=("ค่ะ",)):
        self.store.save_settings(Profile.checked(provider, endpoint, "m"), "th", "dark")
        self.store.set_preference("desktop_control", "1")
        self.store.set_preference("memory_auto", "0")
        self.store.add_memory("ผู้ใช้ชอบกาแฟดำ", "user")
        window = self.window()
        self.asked = []
        asked = self.asked

        async def stream(model, messages, *, system=None):
            asked.append(
                (
                    [m.content for m in messages],
                    model.desktop_context + model.memory_context,
                )
            )
            for piece in pieces:
                await asyncio.sleep(0)
                yield piece

        patcher = patch.object(ChatProvider, "stream", stream)
        patcher.start()
        self.addCleanup(patcher.stop)
        return window

    def switch_on(self, window):
        self.assertIsNotNone(window.phone.start(host="127.0.0.1", port=0, secure=False))
        self.addCleanup(window.phone.stop)
        origin = window.phone.server.address
        web = httpx.Client(base_url=origin, trust_env=False, timeout=10)
        self.addCleanup(web.close)
        web.headers["Origin"] = origin
        return web

    def call(self, function):
        """Run a phone request in another thread while the app's events keep turning."""
        box = []
        thread = threading.Thread(target=lambda: box.append(function()), daemon=True)
        thread.start()
        desktop.until(lambda: not thread.is_alive())
        return box[0]

    def paired(self, window):
        web = self.switch_on(window)
        code = window.phone.pairing.new_code(datetime.now())
        reply = self.call(lambda: web.post("/api/pair", json={"code": code, "name": "ทดสอบ"}))
        self.assertEqual(reply.status_code, 200)
        return web

    def say(self, web, text):
        reply = self.call(lambda: web.post("/api/ask", json={"text": text}))
        events = [json.loads(x[6:]) for x in reply.text.splitlines() if x.startswith("data: ")]
        return reply, events


class Talking(Base):
    def test_a_question_is_answered_in_a_chat_of_its_own_without_memories(self):
        window = self.ready(pieces=("สวัส", "ดี"))
        web = self.paired(window)
        reply, events = self.say(web, "ฉันชอบอะไร")
        self.assertEqual(reply.status_code, 200)
        self.assertEqual("".join(e.get("delta", "") for e in events), "สวัสดี")
        self.assertEqual(events[-1], {"done": True})
        (messages, extra) = self.asked[-1]
        self.assertEqual(messages, ["ฉันชอบอะไร"])
        self.assertNotIn("กาแฟ", extra)
        self.assertNotIn("CONTROL", extra)
        (chat,) = self.store.conversations()
        self.assertEqual(chat.title, "มือถือ")
        saved = self.store.messages(chat.id)
        self.assertEqual([m.content for m in saved], ["ฉันชอบอะไร", "สวัสดี"])
        self.assertIsNone(window.conversation)
        state = self.call(lambda: web.get("/api/state")).json()
        self.assertEqual([m["text"] for m in state["messages"]], ["ฉันชอบอะไร", "สวัสดี"])

    def test_the_talk_goes_on_until_a_new_chat_is_asked_for(self):
        window = self.ready()
        web = self.paired(window)
        self.say(web, "หนึ่ง")
        self.say(web, "สอง")
        self.assertEqual(self.asked[-1][0], ["หนึ่ง", "ค่ะ", "สอง"])
        self.assertEqual(self.call(lambda: web.post("/api/new", json={})).status_code, 200)
        self.say(web, "สาม")
        self.assertEqual(self.asked[-1][0], ["สาม"])
        self.assertEqual(len(self.store.conversations()), 2)

    def test_a_screen_command_from_the_phone_is_only_words(self):
        window = self.ready()
        web = self.paired(window)
        with patch("fairy.worker.ChatWorker.run_desktop") as controlled:
            self.say(web, "คุมจอ: เปิด Chrome")
        controlled.assert_not_called()
        self.assertIsNone(window.worker)
        self.assertEqual(self.asked[-1][0], ["คุมจอ: เปิด Chrome"])

    def test_while_the_pc_is_answering_the_phone_is_told_to_wait(self):
        window = self.ready()
        web = self.paired(window)
        window.worker = object()
        try:
            reply, _ = self.say(web, "x")
        finally:
            window.worker = None
        self.assertEqual(reply.status_code, 409)
        self.assertEqual(self.asked, [])

    def test_the_pc_waits_while_the_phone_is_answered(self):
        window = self.ready()
        window.phone.worker = object()
        try:
            window.input.setPlainText("สวัสดี")
            self.assertFalse(window.send())
        finally:
            window.phone.worker = None
        self.assertEqual(window.input.toPlainText(), "สวัสดี")
        self.assertEqual(window.status.text(), window.t("phone_busy_pc"))

    def test_an_online_model_needs_a_yes_on_the_pc(self):
        window = self.ready(Provider.OPENAI, "https://api.openai.com/v1")
        with patch.object(window, "confirm", return_value=False):
            self.assertIsNone(window.phone.start(host="127.0.0.1", port=0))
        self.assertIsNone(window.phone.server)

    def test_switching_to_an_online_model_later_is_refused(self):
        window = self.ready()
        web = self.paired(window)
        window.profile = Profile.checked(Provider.OPENAI, "https://api.openai.com/v1", "m")
        reply, _ = self.say(web, "x")
        self.assertEqual(reply.status_code, 403)
        self.assertEqual(reply.json()["error"], window.t("phone_confirm_on_pc"))
        self.assertEqual(self.asked, [])

    def test_closing_fairy_switches_it_off(self):
        window = self.ready()
        self.switch_on(window)
        window.close()
        self.assertIsNone(window.phone.server)


class Page(Base):
    def test_it_is_off_until_switched_on_and_shows_code_and_devices(self):
        window = self.ready()
        self.assertIsNone(window.phone.server)
        self.assertTrue(window.phone_badge.isHidden())
        dialog = PhoneDialog(window)
        self.addCleanup(dialog.close)
        dialog.show()
        with patch("fairy.phone_bridge.home_address", return_value="127.0.0.1"):
            dialog.power.click()
        self.addCleanup(window.phone.stop)
        self.assertIn(window.phone.server.address, dialog.address.text())
        self.assertRegex(dialog.code.text().replace(" ", ""), r"^\d{6}$")
        self.assertFalse(window.phone_badge.isHidden())
        window.phone.pairing.redeem(window.phone.pairing.code, "iPhone", datetime.now())
        dialog.refresh()
        self.assertEqual(len(dialog.removes), 1)
        dialog.removes[0].click()
        self.assertEqual(window.phone.pairing.devices(), [])
        dialog.power.click()
        self.assertIsNone(window.phone.server)
        self.assertTrue(window.phone_badge.isHidden())

    def test_without_a_home_network_it_says_so(self):
        window = self.ready()
        dialog = PhoneDialog(window)
        self.addCleanup(dialog.close)
        with patch("fairy.phone_bridge.home_address", return_value=None):
            dialog.power.click()
        self.assertIsNone(window.phone.server)
        self.assertEqual(dialog.problem.text(), window.t("phone_no_network"))

    def test_settings_has_the_way_in(self):
        from fairy.settings import Settings

        self.assertIn("phone", next(held for key, *_, held in Settings.PAGES if key == "devices"))


if __name__ == "__main__":
    unittest.main()
