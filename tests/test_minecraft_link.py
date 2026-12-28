import asyncio
import json
import socket
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

from PySide6.QtTest import QTest
from websockets.asyncio.client import connect

from fairy.minecraft_link import ModLink
from fairy.minecraft_mod import Pairing
from tests.test_minecraft_page import MinecraftCase, until

PORT = 38999


class LinkTests(MinecraftCase):
    """The Island talks to a fake mod over a real local websocket (not the game itself)."""

    def fake_mod(self, got):
        async def play():
            link = await connect(f"ws://127.0.0.1:{PORT}/fairy")
            token = self.page.link.bridge.pairing.token()
            hello = {"v": 1, "type": "hello", "mod_version": "t"}
            hello.update(token=token) if token else hello.update(pair=self.page.link.code)
            await link.send(json.dumps(hello))
            async for raw in link:
                message = json.loads(raw)
                if message["type"] in ("set_time", "think", "say"):
                    got.append(message)
                    await link.send(
                        json.dumps({"v": 1, "type": "result", "id": message["id"], "ok": True})
                    )
                    if message["type"] == "say":
                        return

        threading.Thread(target=lambda: asyncio.run(play()), daemon=True).start()

    def test_island_order_reaches_the_mod_and_the_answer_comes_back(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.page.link_port, self.page.link_pairing = PORT, Pairing(Path(folder.name))
        self.page.mod_box.setChecked(True)
        until(lambda: self.page.link is not None and self.page.link.loop is not None)
        until(lambda: self.page.link.bridge._server is not None)
        got = []
        self.fake_mod(got)
        until(lambda: self.page.mod_ready())
        with patch("fairy.apps.window_title", return_value="Minecraft* 26.3 - Singleplayer"):
            self.assertTrue(self.page.playing())  # speaking keeps the Island small
        with patch("fairy.apps.window_title", return_value="YouTube - Google Chrome"):
            self.assertFalse(self.page.playing())
        heard = []
        self.page.link.answered.connect(heard.append)
        self.assertIn("ส่งให้ม็อด", self.page.order("เปลี่ยนเป็นกลางวัน"))
        until(lambda: heard and len(got) == 4)
        self.assertEqual([m["type"] for m in got], ["think", "set_time", "think", "say"])
        self.assertTrue(self.page.takes("เปลี่ยนเป็นกลางวัน"))
        self.assertTrue(self.page.takes("ช่วยทำให้มืดหน่อย"))
        self.assertFalse(self.page.takes("เปิด YouTube ให้หน่อย"))  # not the game: Fairy as usual
        self.page.easy.setChecked(False)
        self.assertFalse(self.page.takes("สวัสดี"))
        before = self.window.island.notice
        asked = []
        self.page.link.ask = asked.append  # the send path alone: no second fake round
        self.page.easy.setChecked(True)
        self.assertTrue(self.window.send(quick_prompt="จัดของในตัวให้หน่อย"))
        self.assertEqual(asked, ["จัดของในตัวให้หน่อย"])
        self.assertIsNone(self.window.worker)  # no chat turn, so nothing pops up
        self.window.minecraft_said("เรียบร้อย", quiet=True)
        self.assertEqual(self.window.island.notice, before)
        QTest.qWait(10)
        link = self.page.link
        del heard[:]
        with patch("fairy.minecraft_link.handle_chat", side_effect=RuntimeError):
            asyncio.run(link.order("x"))
        self.assertIn("ไม่สำเร็จ", heard[-1])  # An unexpected error is said, not swallowed
        self.page.shutdown()  # Closing Fairy while a game hangs on must leave no running thread behind
        self.assertTrue(link.isFinished())

    def test_fairy_still_closes_when_another_program_had_the_port(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        with socket.create_server(("127.0.0.1", 0)) as taken:
            link = ModLink(lambda: None, port=taken.getsockname()[1], pairing=Pairing(Path(folder.name)))
            link.start()
            self.assertTrue(link.wait(10_000))
        link.stop()  # Its loop is closed: this raised, and closing Fairy ended half way
        link.ask("x")
