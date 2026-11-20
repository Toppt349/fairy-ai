import json
import os
import tempfile
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy.core import Profile, Provider
from fairy.credentials import Credentials
from fairy.providers import ChatProvider
from fairy.settings import Settings
from fairy.storage import Storage
from fairy.window import MainWindow


def until(predicate, timeout=10):
    end = monotonic() + timeout
    while not predicate():
        if monotonic() >= end:
            raise AssertionError("Desktop condition timed out")
        QApplication.processEvents()
        sleep(0.01)


class ChatServer(BaseHTTPRequestHandler):
    def log_message(self, format_, *args):
        pass

    def do_GET(self):
        if self.path != "/v1/models":
            self.send_error(404)
            return
        data = b'{"data":[{"id":"first"},{"id":"second"}]}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(data)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.end_headers()
        self.event({"choices": [{"delta": {"content": "ทดสอบ "}}]})
        if data["model"] == "second":
            self.server.release.wait(5)
            return
        self.event({"choices": [{"delta": {"content": "**ผ่าน**"}, "finish_reason": "stop"}]})

    def event(self, payload):
        self.wfile.write(f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode())
        self.wfile.flush()


@unittest.skipUnless(os.name == "nt", "The desktop app targets Windows")
class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db = Path(self.folder.name) / "fairy.sqlite3"
        self.store = Storage(self.db)
        self.addCleanup(self.store.close)
        self.vault = Credentials(f"FairyAI-Test-{uuid4()}")

    def window(self):
        window = MainWindow(self.store, self.vault)
        window.show()
        self.addCleanup(window.close)
        QTest.qWait(30)
        return window

    def test_dashboard_navigation_and_appearance(self):
        window = self.window()
        menu = window.explore.menu()
        self.assertEqual(sum(len(group.menu().actions()) for group in menu.actions()), 22)
        self.assertFalse(window.recent_card.isEnabled())
        self.assertIn("RAM", window.hardware_card.text())
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        dialog.quality.setCurrentText("Eco")
        dialog.glass.setValue(215)
        dialog.align.setCurrentIndex(0)
        dialog.save_profile()
        window.load_preferences()
        window.island.configure()
        self.assertFalse(window.motion_enabled)
        self.assertEqual(window.glass_alpha, 215)
        self.assertEqual(window.island.x(), window.screen().availableGeometry().left() + 8)

    def test_reversing_island_preserves_progress_and_draft(self):
        window = self.window()
        island = window.island
        island.expand(True)
        island.motion.setCurrentTime(110)
        phase = island.phase
        island.entry.setText("draft")
        island.expand(False)
        self.assertAlmostEqual(island.phase, phase)
        self.assertTrue(island.details.isVisible())
        self.assertFalse(island.details.isEnabled())
        island.expand(True)
        self.assertAlmostEqual(island.phase, phase)
        until(lambda: island.phase == 1)
        self.assertEqual(island.entry.text(), "draft")
        window.motion_enabled = False
        island.expand(False)
        self.assertFalse(island.details.isVisible())
        self.assertEqual(island.phase, 0)

    def test_island_hit_region_focus_keyboard_and_persistence(self):
        window = self.window()
        island = window.island
        self.assertTrue(island.isWindow())
        self.assertTrue(island.isVisible())
        window.activateWindow()
        window.input.setFocus()
        QTest.mouseMove(island, island.rect().center())
        until(lambda: island.width() == 384)
        self.assertFalse(island.mask().contains(island.rect().topLeft()))
        self.assertTrue(window.input.hasFocus())
        QTest.mouseMove(window.input, window.input.rect().center())
        until(lambda: island.width() == 208)
        window.focus_island()
        until(lambda: island.entry.hasFocus())
        QTest.keyClick(island.entry, Qt.Key.Key_Escape)
        until(lambda: island.width() == 208)
        window.island_toggle.click()
        self.assertFalse(island.isVisible())
        self.assertEqual(self.store.preference("island"), "0")

    def test_desktop_setup_chat_switch_cancel_and_history(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), ChatServer)
        server.requests = []
        server.release = Event()
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.release.set)
        endpoint = f"http://127.0.0.1:{server.server_port}/v1"
        self.store.save_settings(Profile(Provider.LM_STUDIO, endpoint), "th", "dark")
        window = self.window()
        for width, height in ((1300, 680), (1880, 1000), (840, 550)):
            window.resize(width, height)
            QApplication.processEvents()
            self.assertEqual((window.width(), window.height()), (width, height))
            self.assertLessEqual(
                window.input.mapTo(window, window.input.rect().bottomLeft()).y(), height
            )
        window.resize(1120, 720)
        QTest.qWait(50)
        if capture := os.environ.get("FAIRY_CAPTURE"):
            self.assertTrue(window.grab().save(capture))
        self.assertEqual(window.heading.text(), "หน้าแรก")
        self.assertLessEqual(window.minimumHeight(), 720)

        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        dialog.show()
        self.addCleanup(dialog.close)
        if capture:
            QTest.qWait(30)
            setup_capture = Path(capture).with_name("fairy-setup.png")
            self.assertTrue(dialog.grab().save(str(setup_capture)))
        QTest.mouseClick(dialog.discover, Qt.MouseButton.LeftButton)
        until(lambda: dialog.worker is None)
        self.assertEqual(
            [dialog.model.itemText(i) for i in range(dialog.model.count())], ["first", "second"]
        )
        dialog.model.setCurrentIndex(0)
        QTest.mouseClick(dialog.save, Qt.MouseButton.LeftButton)
        self.assertEqual(dialog.result(), Settings.DialogCode.Accepted)
        window.load_preferences()
        window.refresh_language()
        window.island.expand(False)
        until(lambda: window.island.phase == 0)
        window.input.setFocus()
        window.input.setPlainText("ช่วยตอบภาษาไทย")
        QTest.keyClick(window.input, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertIn("\n", window.input.toPlainText())
        self.assertFalse(server.requests)
        QTest.keyClick(window.input, Qt.Key.Key_Return)
        self.assertFalse(window.island.expanded)
        self.assertTrue(window.island.reply_card.isHidden())
        self.assertEqual(window.island.summary.text(), "กำลังคิด…")
        until(lambda: window.worker is None)
        convo = window.conversation
        messages = self.store.messages(convo)
        self.assertEqual(messages[-1].content, "ทดสอบ **ผ่าน**")
        self.assertEqual(window.island.reply.toPlainText(), "ทดสอบ ผ่าน")
        self.assertTrue(window.island.expanded)
        self.assertEqual(messages[-1].status, "complete")
        self.assertEqual(server.requests[0]["model"], "first")

        self.store.save_settings(Profile(Provider.LM_STUDIO, endpoint, "second"), "en", "light")
        window.load_preferences()
        window.refresh_language()
        window.render_chat()
        self.assertEqual(window.heading.text(), "Chat with Fairy")
        window.input.setPlainText("unsent main draft")
        window.island.expand(True)
        window.island.entry.setText("ทำต่อเลย")
        window.island.submit()
        self.assertEqual(window.island.state, "waiting")
        self.assertFalse(window.island.expanded)
        self.assertTrue(window.island.reply_card.isHidden())
        self.assertEqual(window.island.reply.toPlainText(), "")
        self.assertEqual(window.input.toPlainText(), "unsent main draft")
        until(lambda: window.island.reply.toPlainText() == "ทดสอบ ")
        self.assertEqual(window.island.state, "streaming")
        until(lambda: window.island.phase == 1)
        self.assertLess(window.island.height(), 255)
        QTest.mouseClick(window.island.action, Qt.MouseButton.LeftButton)
        until(lambda: window.worker is None)
        self.assertEqual(window.island.state, "cancelled")
        self.assertEqual(window.island.reply.toPlainText(), "ทดสอบ ")
        self.assertEqual(self.store.messages(convo)[-1].status, "cancelled")
        self.assertEqual(self.store.messages(convo)[-1].content, "ทดสอบ ")
        self.assertEqual(server.requests[1]["model"], "second")
        self.assertEqual(server.requests[1]["messages"][-3]["content"], "ช่วยตอบภาษาไทย")
        window.new_chat()
        window.search.setText("ทำต่อ")
        self.assertEqual(window.conversations.count(), 1)
        window.conversations.setCurrentRow(0)
        self.assertEqual(window.conversation, convo)

    def test_cloud_consent_applies_to_conversation_and_endpoint(self):
        outbound = []

        async def response(provider, messages):
            outbound.append((provider.profile.endpoint, [m.content for m in messages]))
            yield "Answer"

        first = Profile.checked(Provider.COMPATIBLE, "https://first.example.test/v1", "model-a")
        self.store.save_settings(first, "th", "dark")
        window = self.window()
        with (
            patch.object(ChatProvider, "stream", new=response),
            patch.object(window, "confirm", side_effect=[False, True, False]) as confirm,
        ):
            window.input.setPlainText("ข้อมูลในเครื่อง")
            window.send()
            self.assertEqual(outbound, [])
            self.assertEqual(self.store.conversations(), [])

            window.send()
            until(lambda: window.worker is None)
            window.input.setPlainText("ข้อความถัดไป")
            window.send()
            until(lambda: window.worker is None)
            self.assertEqual(len(outbound), 2)
            self.assertEqual(confirm.call_count, 2)
            self.assertIn("ข้อมูลในเครื่อง", outbound[1][1])

            second = Profile.checked(
                Provider.COMPATIBLE, "https://second.example.test/v1", "model-b"
            )
            self.store.save_settings(second, "th", "dark")
            window.load_preferences()
            window.input.setPlainText("ข้อความใหม่")
            window.send()
            self.assertEqual(len(outbound), 2)
            self.assertEqual(confirm.call_count, 3)
            self.assertIn("second.example.test", confirm.call_args.args[1])

    @unittest.skipUnless(os.environ.get("FAIRY_LM_MODEL"), "Set FAIRY_LM_MODEL for live inference")
    def test_live_lm_studio_streams_and_reopens_chat(self):
        endpoint = os.environ.get("FAIRY_LM_ENDPOINT", "http://127.0.0.1:1234/v1")
        model = os.environ["FAIRY_LM_MODEL"]
        self.store.save_settings(Profile.checked(Provider.LM_STUDIO, endpoint, model), "th", "dark")
        window = self.window()
        dialog = Settings(window, self.store, self.vault, Provider.LM_STUDIO, window.t)
        dialog.show()
        self.addCleanup(dialog.close)
        QTest.mouseClick(dialog.discover, Qt.MouseButton.LeftButton)
        until(lambda: dialog.worker is None)
        self.assertGreaterEqual(dialog.model.findText(model), 0)
        dialog.close()
        window.input.setPlainText("กรุณาตอบด้วยคำภาษาไทยว่า สวัสดี เพียงคำเดียว")
        QTest.mouseClick(window.submit, Qt.MouseButton.LeftButton)
        until(lambda: window.worker is None, timeout=120)
        convo = window.conversation
        window.close()
        reopened = Storage(self.db)
        try:
            answer = reopened.messages(convo)[-1]
            self.assertEqual(answer.status, "complete", window.status.text())
            self.assertIn("สวัสดี", answer.content)
        finally:
            reopened.close()
