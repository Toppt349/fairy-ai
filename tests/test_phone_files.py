"""Files and pictures sent from an allowed phone are summarised and looked at like ones dropped on the PC."""

import asyncio
from unittest.mock import patch
from urllib.parse import quote

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from fairy.phone_server import MAX_FILE
from fairy.providers import ChatProvider
from tests import test_phone_app as app


def picture() -> bytes:
    image = QImage(40, 30, QImage.Format.Format_RGB32)
    image.fill(0xFF3366)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


class Files(app.Base):
    def prepared(self, allow="tools"):
        window = self.ready()
        self.seen = []

        async def stream(model, messages, *, system=None):
            await asyncio.sleep(0)
            self.seen.append((messages[-1].content, len(messages[-1].images)))
            yield "สรุปแล้วค่ะ"

        patcher = patch.object(ChatProvider, "stream", stream)
        patcher.start()
        self.addCleanup(patcher.stop)
        web = self.paired(window)
        (device,) = window.phone.pairing.devices()
        if allow == "tools":
            window.phone.pairing.allow(device.id, True)
        return window, web, device

    def upload(self, web, name, data):
        headers = {"Content-Type": "application/octet-stream", "X-Name": quote(name)}
        return self.call(lambda: web.post("/api/file", content=data, headers=headers))

    def test_a_document_is_sent_with_the_next_question_only(self):
        window, web, _ = self.prepared()
        reply = self.upload(web, "บันทึกประชุม.txt", "ประชุมวันศุกร์ เรื่องงบ".encode())
        self.assertEqual((reply.status_code, reply.json()["files"]), (200, ["บันทึกประชุม.txt"]))
        self.assertEqual(
            self.call(lambda: web.get("/api/state")).json()["files"], ["บันทึกประชุม.txt"]
        )
        self.say(web, "สรุปไฟล์นี้")
        self.assertIn("ประชุมวันศุกร์", self.seen[-1][0])
        self.assertEqual(self.call(lambda: web.get("/api/state")).json()["files"], [])
        self.say(web, "ขอบคุณ")
        self.assertEqual(self.seen[-1][0], "ขอบคุณ")
        self.assertIsNone(window.conversation)

    def test_a_picture_reaches_the_model_as_a_picture(self):
        _, web, _ = self.prepared()
        self.assertEqual(self.upload(web, "รูป.png", picture()).status_code, 200)
        self.say(web, "ในรูปมีอะไร")
        self.assertEqual(self.seen[-1][1], 1)

    def test_without_permission_nothing_is_stored(self):
        window, web, _ = self.prepared(allow=None)
        reply = self.upload(web, "a.txt", b"x")
        self.assertEqual(
            (reply.status_code, reply.json()["error"]), (403, window.t("phone_not_allowed"))
        )
        self.assertFalse(list(window.phone.files_folder.rglob("*")))

    def test_a_name_cannot_leave_the_folder(self):
        window, web, _ = self.prepared()
        self.assertEqual(self.upload(web, "..\\..\\../evil.txt", b"x").status_code, 200)
        (stored,) = [p for p in window.phone.files_folder.rglob("*") if p.is_file()]
        self.assertEqual(stored.name, "evil.txt")
        self.assertTrue(stored.resolve().is_relative_to(window.phone.files_folder.resolve()))

    def test_unsupported_too_many_and_too_big_files_are_refused(self):
        window, web, _ = self.prepared()
        self.assertEqual(self.upload(web, "x.exe", b"MZ\0\0").status_code, 403)
        for number in range(5):
            self.assertEqual(self.upload(web, f"{number}.txt", b"x").status_code, 200)
        self.assertEqual(self.upload(web, "6.txt", b"x").status_code, 403)
        self.assertEqual(self.upload(web, "big.txt", b"x" * (MAX_FILE + 1)).status_code, 413)

    def test_files_can_be_dropped_and_are_deleted_when_switched_off(self):
        window, web, _ = self.prepared()
        self.upload(web, "a.txt", b"x")
        self.assertEqual(self.call(lambda: web.post("/api/unfile", json={})).status_code, 200)
        self.say(web, "สวัสดี")
        self.assertEqual(self.seen[-1][0], "สวัสดี")
        self.upload(web, "b.txt", b"x")
        window.phone.stop()
        self.assertFalse(window.phone.files_folder.exists())

    def test_a_controlling_phone_uses_the_pc_attachment_path(self):
        window, web, device = self.prepared(allow=None)
        window.phone.pairing.allow_control(device.id, True)
        with patch.object(type(window.phone), "may_control", lambda bridge, key: True):
            self.assertEqual(self.upload(web, "a.txt", "ตัวเลขลับ 42".encode()).status_code, 200)
            self.say(web, "สรุปไฟล์นี้")
        self.assertIn("ตัวเลขลับ 42", self.seen[-1][0])
        self.assertEqual(window.attachments, [])
