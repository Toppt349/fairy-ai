"""Over an encrypted connection, a device the user allowed runs the same things as typing on the PC."""

import ssl
import unittest
from datetime import datetime
from unittest.mock import AsyncMock, patch

import httpx
from PySide6.QtGui import QImage

from fairy import asking
from fairy.agent import Agent
from fairy.attachments import load
from fairy.desktop_control import DesktopError
from fairy.phone_ui import PhoneDialog
from tests import test_phone_app as app
from tests import test_phone_tls as tls


@unittest.skipUnless(tls.HAS, "the cryptography package is not installed")
class Control(app.Base):
    def switch_on(self, window):
        self.assertIsNotNone(window.phone.start(host="127.0.0.1", port=0, secure=True))
        self.addCleanup(window.phone.stop)
        origin = window.phone.server.address
        self.assertTrue(origin.startswith("https://"))
        trusted = ssl.create_default_context(
            cafile=str(window.phone.certificate_folder / "cert.pem")
        )
        web = httpx.Client(base_url=origin, trust_env=False, timeout=20, verify=trusted)
        self.addCleanup(web.close)
        web.headers["Origin"] = origin
        return web

    def prepared(self, control=True):
        window = self.ready()
        web = self.switch_on(window)
        code = window.phone.pairing.new_code(datetime.now())
        reply = self.call(lambda: web.post("/api/pair", json={"code": code, "name": "t"}))
        self.assertIn("Secure", reply.headers["set-cookie"])
        (device,) = window.phone.pairing.devices()
        if control:
            window.phone.pairing.allow_control(device.id, True)
        return window, web, device

    def final(self, web, words):
        _, events = self.say(web, words)
        said = "".join(e.get("delta", "") for e in events)
        return next((e["text"] for e in reversed(events) if "text" in e), said)

    def screen_agent(self, *outcomes):
        goals = []

        async def run(task):
            goals.append(task.goal)
            outcome = outcomes[min(len(goals), len(outcomes)) - 1]
            if isinstance(outcome, Exception):
                raise outcome
            return "desktop_agent_done", outcome

        for patcher in (
            patch.object(Agent, "run", run),
            patch("fairy.worker.ChatWorker.control_intent", new=AsyncMock(return_value=True)),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        return goals

    def test_a_screen_task_with_its_question_is_answered_from_the_phone(self):
        goals = self.screen_agent(
            DesktopError("desktop_agent_ask", asking.compose("เอาเพลงนี้ใช่ไหม", ["ใช่", "ไม่"])),
            "เปิดเพลงแล้ว",
        )
        window, web, _ = self.prepared()
        first = self.final(web, "คุมจอ: เปิดเพลง")
        self.assertEqual(asking.parse(first).options, ("ใช่", "ไม่"))
        second = self.final(web, "ใช่")
        self.assertIn("เปิดเพลงแล้ว", second)
        self.assertEqual(len(goals), 2)
        self.assertIn("User's answer to your question: ใช่", goals[1])
        (chat,) = self.store.conversations()
        self.assertEqual(chat.title, "มือถือ")

    def test_the_phone_has_no_mode_buttons_and_leaves_the_mode_of_the_pc_alone(self):
        goals = self.screen_agent("ทำแล้ว")
        window, web, _ = self.prepared()
        asked = []

        async def reply(provider, messages, **options):
            asked.append((messages[-1].content, window.control_only))
            yield "สวัสดีค่ะ"

        with patch("fairy.providers.ChatProvider.stream", reply):
            for control in (False, True):
                with self.subTest(pc_controls=control):
                    window.select_input_mode(control)
                    goals.clear()
                    asked.clear()
                    self.assertIn("ทำแล้ว", self.final(web, "คุมจอ: เปิดเพลง"))
                    self.assertEqual(len(goals), 1)
                    self.assertEqual(window.control_only, control)
                    self.assertIn("สวัสดีค่ะ", self.final(web, "สวัสดี"))
                    self.assertEqual([seen for _, seen in asked], [False])
                    self.assertEqual(len(goals), 1)
                    self.assertEqual(window.control_only, control)

    def test_the_pc_keeps_its_own_chat_draft_files_and_questions(self):
        self.screen_agent("ทำแล้ว")
        window, web, _ = self.prepared()
        old, turn = self.store.begin_turn(None, "งานบนคอม")
        self.store.finish_turn(turn, "ค่ะ", "complete")
        window.conversation = old
        window.input.setPlainText("ข้อความที่ยังไม่ส่ง")
        window.ask_goal = "งานที่คอมถามค้างไว้"
        note = self.db.parent / "note.txt"
        note.write_text("บันทึก", encoding="utf-8")
        attached = load(note)
        window.attachments.append(attached)
        self.final(web, "คุมจอ: เปิดเพลง")
        self.assertEqual(window.conversation, old)
        self.assertEqual(window.input.toPlainText(), "ข้อความที่ยังไม่ส่ง")
        self.assertEqual(window.ask_goal, "งานที่คอมถามค้างไว้")
        self.assertEqual(window.attachments, [attached])
        window.attachments.clear()
        self.assertEqual(len(self.store.messages(old)), 2)

    def test_without_the_control_permission_the_screen_stays_untouched(self):
        goals = self.screen_agent("x")
        window, web, device = self.prepared(control=False)
        window.phone.pairing.allow(device.id, True)
        self.assertEqual(self.final(web, "คุมจอ: เปิดเพลง"), window.t("phone_only_open"))
        self.assertEqual(goals, [])
        self.assertEqual(self.call(lambda: web.get("/api/screen")).status_code, 403)

    def test_an_unencrypted_connection_never_controls(self):
        window = self.ready()
        window.phone.start(host="127.0.0.1", port=0, secure=False)
        self.addCleanup(window.phone.stop)
        window.phone.pairing.kept = []
        token = window.phone.pairing.redeem(
            window.phone.pairing.new_code(datetime.now()), "t", datetime.now()
        )
        device = window.phone.pairing.check(token)
        window.phone.pairing.allow_control(device, True)
        self.assertFalse(window.phone.may_control(device))

    def test_the_screen_picture_goes_only_to_a_controlling_device(self):
        window, web, _ = self.prepared()
        picture = QImage(1920, 1080, QImage.Format.Format_RGB32)
        picture.fill(0)
        with patch("fairy.phone_bridge.screen_ask.grab", return_value=picture):
            reply = self.call(lambda: web.get("/api/screen"))
        self.assertEqual(reply.headers["content-type"], "image/jpeg")
        self.assertEqual(reply.content[:2], b"\xff\xd8")
        shown = QImage.fromData(reply.content)
        self.assertLessEqual(max(shown.width(), shown.height()), 1280)

    def test_it_switches_itself_off_after_half_an_hour_unused(self):
        window, _, _ = self.prepared()
        window.phone.last_used -= 29 * 60
        window.phone.close_if_idle()
        self.assertIsNotNone(window.phone.server)
        window.phone.last_used -= 2 * 60
        window.phone.close_if_idle()
        self.assertIsNone(window.phone.server)

    def test_plain_requests_cannot_reach_the_encrypted_server(self):
        window, _, _ = self.prepared()
        plain = window.phone.server.address.replace("https://", "http://")

        def attempt():
            try:
                return httpx.get(plain + "/", timeout=5, trust_env=False).status_code
            except httpx.HTTPError:
                return None

        self.assertIsNone(self.call(attempt))

    def test_the_pc_warns_before_giving_control_and_shows_the_fingerprint(self):
        window, _, device = self.prepared(control=False)
        dialog = PhoneDialog(window)
        self.addCleanup(dialog.close)
        dialog.show()
        self.assertIn(window.phone.fingerprint[:20], dialog.print.text().replace("\n", ""))
        with patch.object(window, "confirm", return_value=False):
            dialog.controls[0].click()
        self.assertFalse(window.phone.may_control(device.id))
        with patch.object(window, "confirm", return_value=True):
            dialog.controls[0].click()
        self.assertTrue(window.phone.may_control(device.id))


if __name__ == "__main__":
    unittest.main()
