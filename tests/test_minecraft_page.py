import asyncio
import unittest

from PySide6.QtTest import QTest

from fairy.core import Provider
from fairy.minecraft import PluginError
from tests.test_bench_page import BenchCase, until


class FakePlugin:
    """Stands in for the plugin process. Everything happens on the worker's own event loop."""

    made: list = []

    def __init__(self, fail=None):
        self.fail, self.calls, self.closed = fail, [], False
        self.results = {}
        self.events = self.loop = None
        FakePlugin.made.append(self)

    async def start(self):
        self.loop, self.events = asyncio.get_running_loop(), asyncio.Queue()

    async def call(self, name, **arguments):
        self.calls.append((name, arguments))
        if name == "join" and self.fail:
            raise PluginError(self.fail)
        if name in self.results:
            return self.results[name]
        return {"arrived": True, "distance": 2} if name in ("follow", "come") else {}

    async def close(self):
        self.closed = True

    def game(self, name, **params):
        self.loop.call_soon_threadsafe(self.events.put_nowait, (name, params))

    def names(self):
        return [name for name, _ in self.calls]


class MinecraftCase(BenchCase):
    def setUp(self):
        super().setUp()
        FakePlugin.made = []
        self.window.nav["minecraft"].click()
        QTest.qWait(30)
        self.page = self.window.minecraft_page
        self.page.make_plugin = FakePlugin
        self.addCleanup(self.page.shutdown)

    def connect(self, owner="Steve"):
        self.page.enabled.setChecked(True)
        self.page.owner.setText(owner)
        self.page.join_button.click()
        until(lambda: self.page.state == "joined")
        return FakePlugin.made[-1]

    def shown(self):
        return self.page.log.toPlainText()


class PageTests(MinecraftCase):
    def test_off_by_default_and_nothing_starts(self):
        self.assertEqual(self.window.stack.currentIndex(), 8)
        self.assertTrue(self.window.composer.isHidden())
        self.assertEqual(self.window.heading.text(), "Minecraft")
        self.assertFalse(self.page.enabled.isChecked())
        self.assertFalse(self.page.join_button.isEnabled())
        self.assertFalse(self.page.send_button.isEnabled())
        self.assertEqual(FakePlugin.made, [])

    def test_switch_name_and_port_are_remembered(self):
        self.connect()
        self.assertEqual(self.store.preference("minecraft_enabled"), "1")
        self.assertEqual(self.store.preference("minecraft_owner"), "Steve")
        self.assertEqual(self.store.preference("minecraft_port"), "25565")

    def test_a_bad_player_name_starts_nothing(self):
        self.page.enabled.setChecked(True)
        for name in ("", "two words", "x" * 17, "Fairy"):
            self.page.owner.setText(name)
            self.page.join_button.click()
        self.assertEqual(FakePlugin.made, [])
        self.assertIn("ชื่อ", self.page.status.text())

    def test_home_is_saved_and_sent_when_joining_again(self):
        plugin = self.connect()
        plugin.results = {"set_home": {"home": {"x": 5, "y": 64, "z": -7}}}
        plugin.game("owner_chat", message="ตรงนี้บ้าน", stopped=False)
        until(lambda: self.store.preference("minecraft_home") == "5,64,-7")
        self.page.leave_button.click()
        until(lambda: self.page.worker is None)
        again = self.connect()
        self.assertEqual(again.calls[0][1]["home"], {"x": 5, "y": 64, "z": -7})

    def test_progress_from_the_bot_is_shown(self):
        plugin = self.connect()
        plugin.game("progress", do="place", item="crafting_table")
        until(lambda: "โต๊ะคราฟต์" in self.shown())

    def test_chat_in_the_page_orders_the_bot_and_shows_the_reply(self):
        plugin = self.connect()
        self.assertEqual(plugin.calls[0], ("join", {"port": 25565, "owner": "Steve"}))
        self.page.input.setText("ตามมา")
        self.page.send_button.click()
        until(lambda: "ตามมาแล้ว" in self.shown())
        self.assertIn("คุณ: ตามมา", self.shown())
        self.assertIn("follow", plugin.names())
        self.assertEqual(self.page.input.text(), "")

    def test_game_chat_is_shown_as_plain_text(self):
        plugin = self.connect()
        plugin.game("owner_chat", message="<b>มาหา</b>", stopped=False)
        until(lambda: "ในเกม: <b>มาหา</b>" in self.shown())

    def test_stop_button_stops_at_once(self):
        plugin = self.connect()
        self.page.stop_button.click()
        until(lambda: "stop" in plugin.names())

    def test_leave_switch_off_and_closing_fairy_remove_the_bot(self):
        for way in (
            lambda: self.page.leave_button.click(),
            lambda: self.page.enabled.setChecked(False),
            lambda: self.window.close(),
        ):
            plugin = self.connect()
            way()
            until(lambda: plugin.closed and self.page.worker is None)

    def test_server_closing_ends_the_session(self):
        plugin = self.connect()
        plugin.game("bot_end", reason="socketClosed")
        until(lambda: plugin.closed and self.page.worker is None)
        self.assertIn("เซิร์ฟเวอร์", self.page.status.text())
        self.assertTrue(self.page.join_button.isEnabled())
        self.assertFalse(self.page.send_button.isEnabled())

    def test_a_server_that_cannot_be_joined_is_explained(self):
        self.page.make_plugin = lambda: FakePlugin("join_failed: ECONNREFUSED")
        self.page.enabled.setChecked(True)
        self.page.owner.setText("Steve")
        self.page.join_button.click()
        until(lambda: self.page.worker is None)
        self.assertIn("เซิร์ฟเวอร์", self.page.status.text())
        self.assertTrue(FakePlugin.made[-1].closed)

    def test_an_online_model_never_gets_game_chat(self):
        self.use(Provider.GEMINI, "https://generativelanguage.googleapis.com/v1beta", "m")
        self.window.load_preferences()
        self.page.refresh()
        self.assertIsNone(self.page.model())
        self.assertIn("ออนไลน์", self.page.model_note.text())
        self.connect()
        self.page.input.setText("ช่วยเดินมาตรงนี้ที")
        self.page.send_button.click()
        until(lambda: "ยังทำเรื่องนี้ไม่ได้" in self.shown())


if __name__ == "__main__":
    unittest.main()
