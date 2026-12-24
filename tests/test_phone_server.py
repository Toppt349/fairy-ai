"""Pairing a phone and the little web server: who may get in, and what they may send. Loopback only."""

import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import httpx

from fairy.phone_auth import ATTEMPTS, Pairing
from fairy.phone_server import MAX_TEXT, Busy, PhoneServer, Refused

NOW = datetime(2026, 11, 29, 12, 0)


class PairingRules(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "phone.json"
        self.pairing = Pairing(self.file)

    def test_the_right_code_gives_a_token_once(self):
        code = self.pairing.new_code(NOW)
        self.assertRegex(code, r"^\d{6}$")
        token = self.pairing.redeem(code, "มือถือ", NOW)
        self.assertTrue(self.pairing.check(token))
        self.assertIsNone(self.pairing.redeem(code, "อีกเครื่อง", NOW))

    def test_a_code_expires_and_dies_after_too_many_wrong_tries(self):
        code = self.pairing.new_code(NOW)
        self.assertIsNone(self.pairing.redeem(code, "x", NOW + timedelta(seconds=121)))
        code = self.pairing.new_code(NOW)
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(ATTEMPTS):
            self.assertIsNone(self.pairing.redeem(wrong, "x", NOW))
        self.assertIsNone(self.pairing.redeem(code, "x", NOW))

    def test_no_code_means_no_entry(self):
        self.assertIsNone(self.pairing.redeem("", "x", NOW))
        self.assertIsNone(self.pairing.redeem("123456", "x", NOW))
        self.assertFalse(self.pairing.check(""))
        self.assertFalse(self.pairing.check(None))

    def test_only_a_hash_is_saved_and_a_device_can_be_removed(self):
        token = self.pairing.redeem(self.pairing.new_code(NOW), "iPhone " * 40, NOW)
        saved = self.file.read_text(encoding="utf-8")
        self.assertNotIn(token, saved)
        again = Pairing(self.file)
        self.assertTrue(again.check(token))
        (device,) = again.devices()
        self.assertLessEqual(len(device.name), 40)
        again.revoke(device.id)
        self.assertFalse(again.check(token))
        self.assertEqual(Pairing(self.file).devices(), [])

    def test_a_broken_file_lets_nobody_in(self):
        self.file.write_text("{broken", encoding="utf-8")
        self.assertEqual(Pairing(self.file).devices(), [])


class FakeApp:
    def __init__(self):
        self.asked, self.stopped, self.new, self.fail = [], 0, 0, None

    def status(self, device):
        return {"busy": False, "model": "m", "messages": [{"role": "assistant", "text": "สวัสดี"}]}

    def ask(self, text, device):
        if self.fail:
            raise self.fail
        self.asked.append(text)
        yield "คำ"
        yield "ตอบ"

    def stop_answer(self):
        self.stopped += 1

    def attach(self, device, name, data):
        return [name]

    def drop_files(self, device):
        pass

    def new_chat(self):
        self.new += 1


class Server(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.pairing = Pairing(Path(folder.name) / "phone.json")
        self.app = FakeApp()
        self.server = PhoneServer(self.pairing, self.app, host="127.0.0.1", port=0)
        self.server.start()
        self.addCleanup(self.server.stop)
        self.origin = f"http://127.0.0.1:{self.server.port}"
        self.web = httpx.Client(base_url=self.origin, trust_env=False, timeout=5)
        self.addCleanup(self.web.close)

    def post(self, path, body=None, **headers):
        headers = {"Origin": self.origin, **headers}
        return self.web.post(path, json=body or {}, headers=headers)

    def pair(self):
        code = self.pairing.new_code(datetime.now())
        reply = self.post("/api/pair", {"code": code, "name": "ทดสอบ"})
        self.assertEqual(reply.status_code, 200)
        return reply

    def test_the_page_loads_and_may_not_fetch_anything_from_elsewhere(self):
        page = self.web.get("/")
        self.assertEqual(page.status_code, 200)
        policy = page.headers["content-security-policy"]
        self.assertIn("default-src 'none'", policy)
        self.assertIn("connect-src 'self'", policy)
        nonce = policy.split("'nonce-")[1].split("'")[0]
        self.assertIn(f'nonce="{nonce}"', page.text)
        self.assertNotIn("http://", page.text.replace(self.origin, ""))
        self.assertNotIn("https://", page.text)
        self.assertNotIn("innerHTML", page.text)

    def test_nothing_works_before_pairing(self):
        self.assertEqual(self.web.get("/api/state").status_code, 401)
        for path in ("/api/ask", "/api/stop", "/api/new"):
            self.assertEqual(self.post(path, {"text": "hi"}).status_code, 401)
        self.assertEqual(self.app.asked, [])

    def test_a_wrong_code_is_refused(self):
        self.pairing.new_code(datetime.now())
        self.assertEqual(self.post("/api/pair", {"code": "x", "name": "n"}).status_code, 403)

    def test_a_paired_phone_gets_a_protected_cookie_and_can_talk(self):
        cookie = self.pair().headers["set-cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertEqual(self.web.get("/api/state").json()["messages"][0]["text"], "สวัสดี")
        reply = self.post("/api/ask", {"text": "ว่าไง"})
        events = [json.loads(x[6:]) for x in reply.text.splitlines() if x.startswith("data: ")]
        self.assertEqual(events, [{"delta": "คำ"}, {"delta": "ตอบ"}, {"done": True}])
        self.assertEqual(self.app.asked, ["ว่าไง"])
        self.assertEqual(self.post("/api/stop").status_code, 200)
        self.assertEqual(self.post("/api/new").status_code, 200)
        self.assertEqual((self.app.stopped, self.app.new), (1, 1))

    def test_other_sites_and_strange_names_are_turned_away(self):
        self.pair()
        for headers in ({"Origin": "http://evil.example"}, {"Origin": "null"}):
            reply = self.web.post("/api/ask", json={"text": "x"}, headers=headers)
            self.assertEqual(reply.status_code, 403)
        self.assertEqual(self.web.post("/api/ask", json={"text": "x"}).status_code, 403)
        wrong = self.web.get("/api/state", headers={"Host": "evil.example"})
        self.assertEqual(wrong.status_code, 403)
        self.assertEqual(self.app.asked, [])

    def test_bad_or_oversized_requests_are_refused(self):
        self.pair()
        self.assertEqual(self.post("/api/ask", {"text": " "}).status_code, 400)
        self.assertEqual(self.post("/api/ask", {"text": "ก" * (MAX_TEXT + 1)}).status_code, 400)
        self.assertEqual(self.post("/api/ask", {"text": 5}).status_code, 400)
        huge = self.web.post(
            "/api/ask",
            content=b"x" * 200_000,
            headers={"Origin": self.origin, "Content-Type": "application/json"},
        )
        self.assertEqual(huge.status_code, 413)
        plain = self.web.post(
            "/api/ask",
            content=b'{"text":"x"}',
            headers={"Origin": self.origin, "Content-Type": "text/plain"},
        )
        self.assertEqual(plain.status_code, 415)
        self.assertEqual(self.web.get("/etc/passwd").status_code, 404)
        non_dict = self.web.post(
            "/api/ask",
            content=b"[1, 2]",
            headers={"Origin": self.origin, "Content-Type": "application/json"},
        )
        self.assertEqual(non_dict.status_code, 400)
        empty_file = self.web.post(
            "/api/file",
            content=b"",
            headers={"Origin": self.origin, "Content-Type": "application/octet-stream", "X-Name": "a.txt"},
        )
        self.assertEqual(empty_file.status_code, 400)
        odd_voice = self.web.post(
            "/api/voice",
            content=b"\x00\x01\x02",
            headers={"Origin": self.origin, "Content-Type": "application/octet-stream"},
        )
        self.assertEqual(odd_voice.status_code, 400)

    def test_busy_and_refused_are_said_plainly(self):
        self.pair()
        self.app.fail = Busy()
        self.assertEqual(self.post("/api/ask", {"text": "x"}).status_code, 409)
        self.app.fail = Refused("ต้องยืนยันบนคอมก่อน")
        reply = self.post("/api/ask", {"text": "x"})
        self.assertEqual((reply.status_code, reply.json()["error"]), (403, "ต้องยืนยันบนคอมก่อน"))

    def test_after_removal_the_phone_is_out(self):
        self.pair()
        self.pairing.revoke_all()
        self.assertEqual(self.web.get("/api/state").status_code, 401)


if __name__ == "__main__":
    unittest.main()
