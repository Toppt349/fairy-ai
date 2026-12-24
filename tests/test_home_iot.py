import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import AsyncMock, patch

from PySide6.QtWidgets import QApplication

from fairy import asking, home_iot
from fairy.agent import Agent
from fairy.core import FairyError
from fairy.desktop_control import DesktopError
from fairy.providers import ChatProvider
from fairy.settings import Settings
from fairy.strings import Strings
from tests import test_desktop as desktop


class HomeQueries(unittest.IsolatedAsyncioTestCase):
    def test_setup_accepts_local_origins_and_only_expected_entity_types(self):
        self.assertEqual(
            home_iot.endpoint("http://homeassistant.local:8123/"), "http://homeassistant.local:8123"
        )
        for value in (
            "http://8.8.8.8",
            "https://example.org/api",
            "https://user@example.org",
            "https://example.org?",
        ):
            with self.subTest(value=value), self.assertRaises(FairyError):
                home_iot.endpoint(value)
        self.assertEqual(home_iot.request("แฟรี่ ไฟโต๊ะยังเปิดอยู่ไหม"), "light")
        self.assertEqual(home_iot.request("ห้องทำงานกี่องศา"), "temperature")
        self.assertIsNone(home_iot.request("เปิดไฟโต๊ะ"))
        with self.assertRaises(ValueError):
            home_iot.entity("light", "switch.relay")

    async def test_unavailable_or_mismatched_state_is_not_guessed(self):
        t = Strings("th")
        query = home_iot.Query("light", "http://127.0.0.1", "light.desk", "fixture-token")
        with patch.object(
            home_iot,
            "get_json",
            new=AsyncMock(return_value={"entity_id": "light.other", "state": "on"}),
        ):
            self.assertEqual(await query.reply(t), t("home_error"))
        with patch.object(
            home_iot,
            "get_json",
            new=AsyncMock(return_value={"entity_id": "light.desk", "state": "unavailable"}),
        ):
            self.assertEqual(await query.reply(t), t("home_unavailable"))
        with patch.object(home_iot, "get_json", new_callable=AsyncMock) as http:
            offline = home_iot.Query(
                "light", "https://example.org", "light.desk", "fixture-token", True
            )
            self.assertEqual(await offline.reply(t), t("home_offline"))
            http.assert_not_called()


class States(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        entity = self.path.removeprefix("/api/states/")
        self.server.requests.append(
            (self.path, self.headers.get("Authorization") == "Bearer fixture-token")
        )
        state = {
            "sensor.room": ("26.5", {"unit_of_measurement": "°C"}),
            "light.desk": ("on", {}),
        }.get(entity)
        if not state:
            self.send_error(404)
            return
        data = json.dumps({"entity_id": entity, "state": state[0], "attributes": state[1]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@unittest.skipUnless(os.name == "nt", "Windows Qt integration")
class HomeAndFollowUps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model

    def test_settings_and_real_http_results_in_chat_and_island_without_a_model(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), States)
        server.requests = []
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"
        key = home_iot.token_slot(origin)
        self.addCleanup(self.vault.delete, key)
        window = self.window()
        settings = Settings(window, self.store, self.vault, window.profile.provider, window.t)
        settings.home_enabled.setChecked(True)
        settings.home_endpoint.setText(origin)
        settings.home_token.setText("fixture-token")
        for kind, value in (("temperature", "sensor.room"), ("light", "light.desk")):
            settings.home_entities[kind].setText(value)
        settings.save_now()
        self.assertEqual(self.vault.read(key), "fixture-token")
        with patch.object(ChatProvider, "stream", side_effect=AssertionError("model used")):
            self.assertTrue(window.send(quick_prompt="ห้องทำงานกี่องศา"))
            desktop.until(lambda: window.worker is None)
            self.assertIn("26.5 °C", self.store.messages(window.conversation)[-1].content)
            window.island.entry.setText("ไฟโต๊ะยังเปิดอยู่ไหม")
            window.island.submit()
            desktop.until(lambda: window.worker is None)
            self.assertIn("ไฟโต๊ะเปิดอยู่", self.store.messages(window.conversation)[-1].content)
            self.assertIn("ไฟโต๊ะเปิดอยู่", window.island.reply.toPlainText().replace("\u200b", ""))
        self.assertEqual(
            server.requests, [("/api/states/sensor.room", True), ("/api/states/light.desk", True)]
        )
        self.assertTrue(
            all(m.status == home_iot.LOCAL_STATUS for m in self.store.messages(window.conversation))
        )

    def test_short_answer_sees_question_and_prior_request_after_reopen(self):
        self.chat_model()
        chat, reply = self.store.begin_turn(None, "ช่วยร่างแผนห้องทำงาน")
        self.store.finish_turn(reply, "ให้ทำแผนสำหรับโต๊ะตัวเดิมใช่ไหม?", "complete")
        window = self.window()
        window.conversations.setCurrentRow(0)
        self.assertEqual(window.conversation, chat)
        contexts = []

        async def answer(provider, messages, *, system=None):
            contexts.append(tuple(message.content for message in messages))
            yield "แผนสำหรับโต๊ะตัวเดิม"

        with patch.object(ChatProvider, "stream", answer):
            self.assertTrue(window.send(quick_prompt="เออ ใช่"))
            desktop.until(lambda: window.worker is None)
        self.assertEqual(contexts[0][:2], ("ช่วยร่างแผนห้องทำงาน", "ให้ทำแผนสำหรับโต๊ะตัวเดิมใช่ไหม?"))
        self.assertIn("positive answer", contexts[0][-1])
        self.assertEqual(self.store.messages(chat)[-2].content, "เออ ใช่")

    def test_thai_affirmative_resumes_only_the_matching_pending_screen_task(self):
        self.chat_model()
        self.store.set_preference("desktop_control", "1")
        window = self.window()
        window.select_input_mode(True)
        goals, contexts = [], []
        question = asking.compose("ให้เปิด Chrome ใช่ไหม?", ["ใช่", "ไม่"])

        async def action(agent):
            goals.append(agent.goal)
            contexts.append(agent.background)
            if "User's answer" not in agent.goal:
                raise DesktopError("desktop_agent_ask", question)
            return "desktop_agent_done", "done"

        with patch.object(Agent, "run", action):
            self.assertTrue(window.send(quick_prompt="คุมจอ: เปิดเบราว์เซอร์"))
            desktop.until(lambda: window.worker is None)
            window.input.setPlainText("ใช่ครับ")
            window.voice.pending = True
            self.assertTrue(window.send())
            desktop.until(lambda: window.worker is None)
            self.assertIn("ให้เปิด Chrome ใช่ไหม?", contexts[-1])  # Context, not the goal
            self.assertTrue(window.send(quick_prompt="คุมจอ: เปิดเบราว์เซอร์"))
            desktop.until(lambda: window.worker is None)
            self.assertTrue(window.send(quick_prompt="ยกเลิก"))  # "ไม่" now looks for another
            desktop.until(lambda: window.worker is None)
            self.assertEqual(
                self.store.messages(window.conversation)[-1].content, window.t("followup_declined")
            )
            self.assertEqual(len(goals), 3)
            self.assertTrue(window.send(quick_prompt="คุมจอ: เปิดเบราว์เซอร์"))
            desktop.until(lambda: window.worker is None)
            window.new_chat()
            self.assertFalse(window.ask_goal)
            self.assertIsNone(window.island.question)
