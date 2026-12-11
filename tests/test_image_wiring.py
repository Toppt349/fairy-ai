"""Asking Fairy to draw: how the request is routed, and a whole job against a real (fake) image server on 127.0.0.1."""

import asyncio
import base64
import http.server
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from fairy import imagegen
from fairy.core import Message
from fairy.desktop_control import Command
from fairy.strings import Strings
from fairy.worker import ChatWorker
from tests import test_desktop as desktop


def png_bytes():
    QApplication.instance() or QApplication([])
    image = QImage(64, 64, QImage.Format.Format_RGB32)
    image.fill(QColor("#62E6FF"))
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(data)


class FakeImageServer:
    """Answers like Automatic1111; `status` lets a test make it fail."""

    def __init__(self, picture, status=200):
        outer = self
        self.seen, self.status, self.picture = [], status, picture

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.seen.append((self.path, body))
                self.send_response(outer.status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                if outer.status == 200:
                    reply = {"images": [base64.b64encode(outer.picture).decode()], "info": json.dumps({"seed": 5})}
                else:
                    reply = {"error": "secret server text"}
                self.wfile.write(json.dumps(reply).encode())

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class Model:
    kind = ""

    def __init__(self, reply="A cat wearing a small hat, soft studio light"):
        self.reply, self.asked = reply, []

    async def stream(self, messages, *, system=None):
        self.asked.append(messages[-1].content)
        yield self.reply


def draw(image, *, cloud=False, refine=True, model=None):
    shown = []
    worker = ChatWorker(
        model or Model(),
        [Message("user", "วาดรูปแมวใส่หมวก")],
        desktop=(Command("image", "แมวใส่หมวก"), Strings("th")),
        image=image,
        image_cloud=cloud,
        image_size=512,
        image_refine=refine,
    )
    worker.delta.connect(shown.append)
    asyncio.run(worker.operation)
    return worker, "".join(shown)


class JobTests(unittest.TestCase):
    def setUp(self):
        self.gallery = tempfile.TemporaryDirectory()
        self.addCleanup(self.gallery.cleanup)
        patcher = patch.object(imagegen, "gallery", lambda: Path(self.gallery.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def server(self, **options):
        server = FakeImageServer(png_bytes(), **options)
        self.addCleanup(server.close)
        return server

    def test_a_whole_job_refines_the_prompt_draws_saves_and_hands_the_picture_to_the_chat(self):
        server = self.server()
        worker, text = draw(imagegen.A1111(server.url))
        path, body = server.seen[0]
        self.assertEqual(path, "/sdapi/v1/txt2img")
        self.assertEqual((body["width"], body["height"]), (512, 512))
        self.assertIn("A cat wearing a small hat", body["prompt"])
        self.assertIn("A cat wearing a small hat", text)
        self.assertEqual(worker.desktop_image[:4], b"\x89PNG")
        saved = list(Path(self.gallery.name).glob("*.png"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].read_bytes(), worker.desktop_image)

    def test_without_the_refiner_the_users_own_words_are_sent(self):
        server = self.server()
        draw(imagegen.A1111(server.url), refine=False)
        self.assertEqual(server.seen[0][1]["prompt"], "แมวใส่หมวก")

    def test_no_backend_says_so_and_a_failing_server_gives_a_plain_message_and_no_file(self):
        self.assertIn("ยังไม่ได้เลือกตัวสร้างภาพ", draw(None)[1])
        server = self.server(status=500)
        worker, text = draw(imagegen.A1111(server.url))
        self.assertIn("เชื่อมต่อตัวสร้างภาพไม่ได้", text)
        self.assertNotIn("secret", text)
        self.assertEqual(worker.desktop_image, b"")
        self.assertEqual(list(Path(self.gallery.name).iterdir()), [])

    def test_an_online_backend_needs_its_own_consent_before_anything_is_sent(self):
        calls = []
        online = imagegen.OpenAIImages("https://images.example.com/v1", model="m", key="k")
        with patch.object(imagegen.OpenAIImages, "make", lambda *a: calls.append(1)):
            _, text = draw(online)
            self.assertIn("อนุญาตส่งคำสั่งวาด", text)
            self.assertEqual(calls, [])
            model = Model()
            draw(online, cloud=True, model=model)
        self.assertEqual(calls, [1])


class RoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def plans(self, backend, *turns):
        self.chat_model()
        self.store.set_preference("memory_auto", "0")
        self.store.set_preference("imagegen_backend", backend)
        window = self.window()
        seen, self.providers = [], []

        async def run_desktop(worker, provider):
            seen.append((worker.desktop[0], worker.image))
            self.providers.append(provider)
            worker.parts.append("ok")

        with patch("fairy.window.ChatWorker.run_desktop", new=run_desktop):
            for turn in turns:
                window.input.setPlainText(turn)
                window.send()
                desktop.until(lambda: window.worker is None)
        return window, seen

    def test_a_drawing_request_becomes_an_image_job_only_when_a_backend_is_chosen(self):
        _, seen = self.plans("a1111", "วาดรูปแมวใส่หมวก")
        self.assertEqual(seen[0][0], Command("image", "แมวใส่หมวก"))
        self.assertIsInstance(seen[0][1], imagegen.A1111)
        _, seen = self.plans("", "วาดรูปแมวใส่หมวก")
        self.assertFalse(any(plan.action == "image" for plan, _ in seen))

    def test_a_local_chat_model_is_given_to_the_image_job_for_the_prompt_and_a_browser_job_gets_one_too(self):
        self.plans("a1111", "วาดรูปแมวใส่หมวก")
        self.assertIsNotNone(self.providers[0])
        self.store.set_preference("browser_on", "1")
        self.store.set_preference("desktop_control", "0")  # Her own browser needs no screen control
        _, seen = self.plans("", "ใช้เบราว์เซอร์ของ Fairy หาราคาชา")
        self.assertEqual(seen[0][0].action, "browse")
        self.assertIsNotNone(self.providers[0])

    def test_ordinary_chat_is_not_a_drawing_job(self):
        _, seen = self.plans("a1111", "รูปนี้คืออะไร")
        self.assertFalse(any(plan.action == "image" for plan, _ in seen))


if __name__ == "__main__":
    unittest.main()


class SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def test_the_image_section_exists_and_what_is_chosen_is_saved(self):
        from fairy.core import Provider
        from fairy.settings import Settings

        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        dialog.show()
        self.addCleanup(dialog.close)
        self.assertIn("imagegen", dialog.cards)
        self.assertEqual(dialog.image_backend.currentData(), "")  # Off until chosen
        dialog.image_backend.setCurrentIndex(dialog.image_backend.findData("comfyui"))
        dialog.image_model.setText("sd_xl_base_1.0.safetensors")
        dialog.image_size.setCurrentIndex(dialog.image_size.findData(768))
        dialog.save.click()
        self.assertEqual(self.store.preference("imagegen_backend"), "comfyui")
        self.assertEqual(self.store.preference("imagegen_model"), "sd_xl_base_1.0.safetensors")
        self.assertEqual(self.store.preference("imagegen_size"), "768")
        self.assertEqual(self.store.preference("imagegen_cloud", "0"), "0")


class UninstallButtonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def dialog(self, installed):
        from fairy import updates
        from fairy.core import Provider
        from fairy.settings import Settings

        window = self.window()
        with patch.object(updates, "installed", return_value=installed):
            dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        self.addCleanup(dialog.close)
        return dialog

    def test_only_the_installed_program_has_the_button_and_it_starts_the_uninstaller_file(self):
        self.assertFalse(hasattr(self.dialog(False), "uninstall_button"))
        dialog = self.dialog(True)
        with tempfile.TemporaryDirectory() as folder:
            fake = Path(folder) / "runtime" / "python.exe"
            fake.parent.mkdir()
            (Path(folder) / "unins000.exe").write_bytes(b"x")
            with (
                patch("fairy.settings.sys.executable", str(fake)),
                patch("fairy.settings.subprocess.Popen") as start,
            ):
                dialog.uninstall_button.click()
            self.assertEqual(start.call_args.args[0], [str(Path(folder) / "unins000.exe")])
            with patch("fairy.settings.sys.executable", str(Path(folder) / "none" / "deeper" / "python.exe")):
                dialog.uninstall_button.click()
            self.assertEqual(dialog.update_note.text(), dialog.t("uninstall_missing"))
