"""The phone's remote buttons, sending text to the PC's clipboard, and speaking instead of typing."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from tests import test_phone_app as app
from tests import test_phone_control as control
from tests import test_phone_tls as tls

SOUND = {"Content-Type": "application/octet-stream"}


def fake_hands(window):
    pressed = []
    window.phone.press = pressed.append
    window.phone.lock_pc = lambda: pressed.append("lock")
    return pressed


class Remote(app.Base):
    def test_buttons_need_the_tools_permission_and_never_lock(self):
        window = self.ready()
        web = self.paired(window)
        pressed = fake_hands(window)

        def send(action):
            return self.call(lambda: web.post("/api/remote", json={"action": action}))

        self.assertEqual(send("next").status_code, 403)
        (device,) = window.phone.pairing.devices()
        window.phone.pairing.allow(device.id, True)
        self.assertEqual(send("next").status_code, 200)
        self.assertEqual(send("lock").status_code, 403)
        self.assertEqual(send("format").status_code, 403)
        self.assertEqual(pressed, ["next"])
        self.assertTrue(self.call(lambda: web.get("/api/state")).json()["remote"])
        self.assertEqual(self.call(lambda: web.post("/api/clip", json={"text": "x"})).status_code, 403)

    def test_speech_comes_back_as_words(self):
        window = self.ready()
        web = self.paired(window)
        heard = []
        window.phone.find_ear = lambda: SimpleNamespace(
            transcribe=lambda sound: heard.append(sound) or "สวัสดี", close=lambda: None
        )

        def send(body):
            return self.call(lambda: web.post("/api/voice", content=body, headers=SOUND))

        self.assertEqual(send(b"\x01\x00" * 100).json(), {"text": "สวัสดี"})
        self.assertEqual(heard, [b"\x01\x00" * 100])
        self.assertEqual(send(b"\x01").status_code, 400)  # Not whole samples
        with patch("fairy.phone_server.MAX_VOICE", 100):
            self.assertEqual(send(b"\x01\x00" * 100).status_code, 413)  # Too long
        self.assertEqual(len(heard), 1)

    def test_a_pc_without_a_speech_engine_says_so(self):
        window = self.ready()
        web = self.paired(window)
        window.phone.find_ear = lambda: None
        reply = self.call(lambda: web.post("/api/voice", content=b"\0\0", headers=SOUND))
        self.assertEqual(reply.status_code, 403)
        self.assertEqual(reply.json()["error"], window.t("phone_no_ear"))


@unittest.skipUnless(tls.HAS, "the cryptography package is not installed")
class Controlling(app.Base):
    switch_on = control.Control.switch_on
    prepared = control.Control.prepared

    def test_a_controlling_phone_fills_the_clipboard_and_locks(self):
        window, web, _ = self.prepared()
        pressed = fake_hands(window)
        copied = []  # Not the real clipboard: running the tests must not replace what the user copied
        with patch.object(QApplication, "clipboard", return_value=SimpleNamespace(setText=copied.append)):
            reply = self.call(lambda: web.post("/api/clip", json={"text": "https://example.org"}))
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(copied, ["https://example.org"])
        self.assertEqual(self.call(lambda: web.post("/api/remote", json={"action": "lock"})).status_code, 200)
        self.assertEqual(pressed, ["lock"])


if __name__ == "__main__":
    unittest.main()
