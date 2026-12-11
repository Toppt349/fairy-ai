import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

from fairy.minecraft_mod import (
    Bridge,
    BridgeError,
    Pairing,
    chest_order,
    chest_report,
    compass,
    handle_chat,
    read_model_answer,
    reply_for,
    world_order,
)


def run(coroutine):
    return asyncio.run(coroutine)


class Case(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.pairing = Pairing(Path(self.folder.name))
        self.chat, self.events = [], []

        async def on_chat(text):
            self.chat.append(text)

        async def on_event(name, data):
            self.events.append((name, data))

        self.bridge = Bridge(self.pairing, on_chat, on_event, features=["time"])
        self.port = await self.bridge.start(0)
        self.url = f"ws://127.0.0.1:{self.port}/fairy"

    async def asyncTearDown(self):
        await self.bridge.stop()
        self.folder.cleanup()

    async def join(self, **hello):
        link = await connect(self.url)
        await link.send(json.dumps({"v": 1, "type": "hello", **hello}))
        return link

    async def paired(self):
        code = self.pairing.new_code()
        link = await self.join(pair=code, mod_version="1")
        welcome = json.loads(await link.recv())
        return link, welcome

    async def closed_with(self, link):
        with self.assertRaises(ConnectionClosed) as caught:
            await asyncio.wait_for(link.recv(), 3)
        return caught.exception.rcvd.reason


class PairingTests(Case):
    async def test_code_gives_token_then_token_works_and_code_is_used_up(self):
        link, welcome = await self.paired()
        self.assertEqual(welcome["type"], "welcome")
        self.assertEqual(welcome["features"], ["time"])
        token = welcome["token"]
        self.assertEqual(token, self.pairing.token())
        await link.close()
        again = await self.join(token=token)
        self.assertEqual(json.loads(await again.recv())["type"], "welcome")
        await again.close()

    async def test_wrong_token_and_wrong_code_are_refused(self):
        self.pairing.new_code()
        for hello in ({"token": "nope"}, {"pair": "000000"}, {}):
            link = await self.join(**hello)
            self.assertEqual(await self.closed_with(link), "auth")

    async def test_old_code_does_not_work(self):
        now = [0.0]
        self.pairing.clock = lambda: now[0]
        code = self.pairing.new_code()
        now[0] = 121
        link = await self.join(pair=code)
        self.assertEqual(await self.closed_with(link), "auth")

    async def test_code_cannot_be_reused(self):
        code = self.pairing.new_code()
        first = await self.join(pair=code)
        await first.recv()
        second = await self.join(pair=code)
        self.assertEqual(await self.closed_with(second), "auth")

    async def test_wrong_version_and_no_hello_are_refused(self):
        link = await connect(self.url)
        await link.send(json.dumps({"v": 2, "type": "hello", "pair": self.pairing.new_code()}))
        self.assertEqual(await self.closed_with(link), "version")
        link = await connect(self.url)
        await link.send(json.dumps({"v": 1, "type": "state"}))
        self.assertEqual(await self.closed_with(link), "hello")


class GuardTests(Case):
    async def test_browser_origin_is_refused(self):
        with self.assertRaises(InvalidStatus) as caught:
            await connect(self.url, origin="http://evil.example")
        self.assertEqual(caught.exception.response.status_code, 403)

    async def test_foreign_host_header_is_refused(self):
        with self.assertRaises(InvalidStatus):
            await connect(self.url, additional_headers={"Host": "evil.example"})
        with self.assertRaises(InvalidStatus):  # a second Host header is not a loophole
            await connect(self.url, additional_headers={"Host": f"127.0.0.1:{self.port}"})

    async def test_only_loopback_can_be_bound(self):
        for host in ("0.0.0.0", "192.168.1.5", "example.com"):
            with self.assertRaises(BridgeError) as caught:
                await Bridge(self.pairing).start(0, host)
            self.assertEqual(caught.exception.code, "bad_host")


class TrafficTests(Case):
    async def test_state_chat_and_event_arrive(self):
        link, _ = await self.paired()
        await link.send(json.dumps({"type": "state", "data": {"health": 20}}))
        await link.send(json.dumps({"type": "state", "data": {"food": 18}}))
        await link.send(json.dumps({"type": "chat", "text": "ฟ เปิดเพลง"}))
        await link.send(json.dumps({"type": "event", "name": "death", "data": {"x": 1}}))
        await link.send("not json")
        await link.send(json.dumps({"type": "chat", "text": 5}))
        await link.send(json.dumps({"type": "ping"}))
        await asyncio.sleep(0.2)
        self.assertEqual(self.bridge.state, {"health": 20, "food": 18})
        self.assertEqual(self.chat, ["ฟ เปิดเพลง"])
        self.assertEqual(self.events, [("death", {"x": 1})])
        self.assertTrue(self.bridge.connected)

    async def test_a_chat_handler_can_answer_through_the_mod(self):
        replies = []

        async def answer(text):
            replies.append(await self.bridge.say("ได้ยิน: " + text))

        self.bridge.on_chat = answer
        link, _ = await self.paired()
        await link.send(json.dumps({"type": "chat", "text": "สวัสดี"}))
        command = json.loads(await asyncio.wait_for(link.recv(), 3))
        self.assertEqual(command["text"], "ได้ยิน: สวัสดี")
        await link.send(json.dumps({"type": "result", "id": command["id"], "ok": True}))
        await asyncio.sleep(0.2)
        self.assertEqual([r["ok"] for r in replies], [True])

    async def test_a_failing_chat_handler_does_not_drop_the_game(self):
        async def broken(text):
            raise RuntimeError("boom")

        self.bridge.on_chat = broken
        link, _ = await self.paired()
        with self.assertLogs("fairy.minecraft_mod", "ERROR"):
            await link.send(json.dumps({"type": "chat", "text": "x"}))
            await asyncio.sleep(0.2)
        self.assertTrue(self.bridge.connected)

    async def test_call_waits_for_the_mods_own_result(self):
        link, _ = await self.paired()

        async def mod():
            command = json.loads(await link.recv())
            self.assertEqual((command["type"], command["value"]), ("set_time", "day"))
            await link.send(
                json.dumps(
                    {"type": "result", "id": command["id"], "ok": False, "error": "no_permission"}
                )
            )

        task = asyncio.create_task(mod())
        result = await self.bridge.call("set_time", value="day")
        await task
        self.assertEqual((result["ok"], result["error"]), (False, "no_permission"))

    async def test_say_asks_the_mod_to_show_one_line(self):
        link, _ = await self.paired()

        async def mod():
            command = json.loads(await link.recv())
            self.assertEqual(
                (command["type"], command["text"], command["level"]), ("say", "สวัสดี", "info")
            )
            await link.send(json.dumps({"type": "result", "id": command["id"], "ok": True}))

        task = asyncio.create_task(mod())
        self.assertTrue((await self.bridge.say("สวัสดี"))["ok"])
        await task

    async def test_call_without_a_mod_or_an_answer_fails_honestly(self):
        with self.assertRaises(BridgeError) as caught:
            await self.bridge.call("set_time", value="day")
        self.assertEqual(caught.exception.code, "not_connected")
        await self.paired()
        with self.assertRaises(BridgeError) as caught:
            await self.bridge.call("set_time", timeout=0.2, value="day")
        self.assertEqual(caught.exception.code, "timeout")

    async def test_dropping_the_game_fails_waiting_calls_and_clears_state(self):
        link, _ = await self.paired()
        await link.send(json.dumps({"type": "state", "data": {"health": 20}}))
        waiting = asyncio.create_task(self.bridge.call("set_time", value="day"))
        await asyncio.sleep(0.1)
        await link.close()
        with self.assertRaises(BridgeError) as caught:
            await waiting
        self.assertEqual(caught.exception.code, "not_connected")
        await asyncio.sleep(0.1)
        self.assertFalse(self.bridge.connected)
        self.assertEqual(self.bridge.state, {})

    async def test_a_second_game_replaces_the_first(self):
        first, welcome = await self.paired()
        second = await self.join(token=welcome["token"])
        await second.recv()
        self.assertEqual(await self.closed_with(first), "replaced")
        self.assertTrue(self.bridge.connected)


class WordsTests(unittest.TestCase):
    def test_thai_and_english_orders(self):
        cases = {
            "เปลี่ยนเป็นกลางวัน": ("set_time", "day"),
            "ทำให้เป็นกลางคืนหน่อย": ("set_time", "night"),
            "ตั้งเวลาเที่ยงคืน": ("set_time", "midnight"),
            "ตั้งเวลาเป็นเที่ยง": ("set_time", "noon"),
            "make it night": ("set_time", "night"),
            "ทำให้ฝนตก": ("set_weather", "rain"),
            "ขอให้ฝนหยุด": ("set_weather", "clear"),
            "หยุดฝนได้ไหม": ("set_weather", "clear"),
            "เปลี่ยนเป็นพายุ": ("set_weather", "thunder"),
            "set weather clear": ("set_weather", "clear"),
        }
        for text, expected in cases.items():
            self.assertEqual(world_order(text)[:2], expected, text)

    def test_other_talk_is_not_an_order(self):
        for text in ("สวัสดี", "กลางวันนี้กินอะไรดี", "ทำไร", ""):
            self.assertIsNone(world_order(text), text)

    def test_replies_tell_the_truth(self):
        self.assertIn("เรียบร้อย", reply_for("กลางวัน", {"ok": True}))
        self.assertIn("สิทธิ์", reply_for("กลางวัน", {"ok": False, "error": "no_permission"}))
        self.assertIn("weird", reply_for("กลางวัน", {"ok": False, "error": "weird"}))


class ChatOrderTests(Case):
    async def test_order_waits_for_the_mods_result_and_reports_a_refusal(self):
        link, _ = await self.paired()

        async def mod(ok, error):
            command = json.loads(await link.recv())
            self.assertEqual((command["type"], command["value"]), ("set_time", "day"))
            await link.send(
                json.dumps({"type": "result", "id": command["id"], "ok": ok, "error": error})
            )

        task = asyncio.create_task(mod(False, "no_permission"))
        self.assertIn("สิทธิ์", await handle_chat(self.bridge, "เปลี่ยนเป็นกลางวัน"))
        await task
        task = asyncio.create_task(mod(True, None))
        self.assertIn("เรียบร้อย", await handle_chat(self.bridge, "เปลี่ยนเป็นกลางวัน"))
        await task

    async def test_no_game_and_no_model(self):
        self.assertIn("ยังไม่ได้เชื่อม", await handle_chat(self.bridge, "เปลี่ยนเป็นกลางวัน"))
        self.assertIn("ยังไม่ได้ต่อโมเดล", await handle_chat(self.bridge, "สวัสดี"))

    async def test_the_model_answers_and_may_ask_for_an_allowed_change(self):
        asked = []

        class Model:
            def __init__(self, reply):
                self.reply = reply

            async def stream(self, history, system=""):
                asked.append(history[0].content)
                yield self.reply

        self.assertEqual(
            await handle_chat(self.bridge, "เหงาจัง", Model('{"say": "อยู่นี่นะ", "action": null}')),
            "อยู่นี่นะ",
        )
        self.assertIn("State:", asked[0])
        link, _ = await self.paired()

        async def mod():
            command = json.loads(await link.recv())
            self.assertEqual((command["type"], command["value"]), ("set_weather", "rain"))
            await link.send(json.dumps({"type": "result", "id": command["id"], "ok": True}))

        task = asyncio.create_task(mod())
        reply = await handle_chat(
            self.bridge,
            "อยากฟังเสียงฝน",
            Model('{"say": "ได้เลย", "action": {"set_weather": "rain"}}'),
        )
        await task
        self.assertTrue(reply.startswith("ได้เลย") and "เรียบร้อย" in reply, reply)

    async def test_a_broken_or_slow_model_is_reported_not_raised(self):
        class Broken:
            async def stream(self, history, system=""):
                raise RuntimeError("off")
                yield ""

        self.assertIn("ไม่ตอบ", await handle_chat(self.bridge, "สวัสดี", Broken()))


CHESTS = {
    "radius": 24,
    "chests": [
        {
            "x": 10,
            "y": 64,
            "z": 0,
            "distance": 10.0,
            "known": True,
            "contents": [{"item": "diamond", "count": 5}, {"item": "coal", "count": 64}],
        },
        {
            "x": -20,
            "y": 64,
            "z": 0,
            "distance": 20.0,
            "known": True,
            "contents": [{"item": "diamond", "count": 2}],
        },
        {"x": 0, "y": 64, "z": 5, "distance": 5.0, "known": False},
    ],
}


class ChestWordsTests(unittest.TestCase):
    def test_chest_questions(self):
        self.assertEqual(chest_order("หาเพชรในกล่องแถวนี้"), ("scan_chests", "diamond"))
        self.assertEqual(chest_order("ในกล่องมีอะไรบ้าง"), ("scan_chests", None))
        self.assertEqual(chest_order("check the chests nearby"), ("scan_chests", None))
        self.assertEqual(chest_order("มีถ่านหินในหีบไหม"), ("scan_chests", "coal"))

    def test_not_a_chest_question(self):
        for text in ("เปลี่ยนเป็นกลางวัน", "สวัสดี", "ขอกล่อง", "หาเพชร", "กล่อง"):
            self.assertIsNone(chest_order(text), text)

    def test_unknown_item_is_left_to_the_model(self):
        self.assertIsNone(chest_order("หาปะการังในกล่อง"))

    def test_compass(self):
        self.assertEqual(compass(0, -10), "ทิศเหนือ")
        self.assertEqual(compass(10, 0), "ทิศตะวันออก")
        self.assertEqual(compass(0, 10), "ทิศใต้")
        self.assertEqual(compass(-10, 0), "ทิศตะวันตก")
        self.assertEqual(compass(10, -10), "ทิศตะวันออกเฉียงเหนือ")


class ChestReportTests(unittest.TestCase):
    def test_item_found_and_unknown_chests_are_admitted(self):
        text = chest_report(CHESTS, "diamond", {"x": 0, "z": 0})
        self.assertIn("เพชร 7 ชิ้น ใน 2 กล่อง", text)
        self.assertIn("ห่าง 10 บล็อกทิศตะวันออก", text)
        self.assertIn("ยังไม่เคยเปิดดู", text)

    def test_item_not_in_the_known_chests(self):
        text = chest_report(CHESTS, "iron_ingot", {})
        self.assertIn("ไม่มีแท่งเหล็ก", text)
        self.assertIn("ยังไม่เคยเปิดดู", text)

    def test_summary_and_the_empty_cases(self):
        text = chest_report(CHESTS, None, {})
        self.assertIn("กล่อง 3 ใบ", text)
        self.assertIn("ถ่านหิน 64", text)
        self.assertIn("เพชร 7", text)
        self.assertIn("ไม่เจอกล่อง", chest_report({"radius": 24, "chests": []}, None, {}))
        self.assertIn(
            "ไม่รู้ว่ามีอะไร",
            chest_report({"chests": [{"x": 0, "z": 0, "distance": 3, "known": False}]}, None, {}),
        )
        self.assertIn(
            "ว่างเปล่า",
            chest_report(
                {"chests": [{"x": 0, "z": 0, "distance": 3, "known": True, "contents": []}]},
                None,
                {},
            ),
        )


class ChestOrderTests(Case):
    async def test_scan_is_asked_of_the_mod_and_the_answer_is_reported(self):
        link, _ = await self.paired()

        async def mod():
            command = json.loads(await link.recv())
            self.assertEqual((command["type"], command["radius"]), ("scan_chests", 56))
            await link.send(
                json.dumps({"type": "result", "id": command["id"], "ok": True, "data": CHESTS})
            )

        task = asyncio.create_task(mod())
        text = await handle_chat(self.bridge, "หาเพชรในกล่องแถวนี้")
        await task
        self.assertIn("เพชร 7 ชิ้น", text)

    async def test_a_refusal_from_the_mod_is_reported(self):
        link, _ = await self.paired()

        async def mod():
            command = json.loads(await link.recv())
            await link.send(
                json.dumps(
                    {"type": "result", "id": command["id"], "ok": False, "error": "not_in_world"}
                )
            )

        task = asyncio.create_task(mod())
        self.assertIn("ยังไม่ได้อยู่ในโลก", await handle_chat(self.bridge, "ในกล่องมีอะไรบ้าง"))
        await task


class ModelAnswerTests(unittest.TestCase):
    def test_only_allowed_actions_survive(self):
        self.assertEqual(
            read_model_answer({"say": "ok", "action": {"set_time": "night"}}),
            ("ok", ("set_time", "night", "กลางคืน")),
        )
        for action in (
            {"set_time": "9999"},
            {"op": "me"},
            {"set_time": "day", "set_weather": "rain"},
            "day",
            None,
        ):
            self.assertIsNone(read_model_answer({"say": "x", "action": action})[1], action)
        self.assertEqual(
            read_model_answer({"say": "x", "action": {"find_in_chests": "diamond"}}),
            ("x", ("scan_chests", "diamond", "")),
        )
        self.assertEqual(
            read_model_answer({"say": "x", "action": {"find_in_chests": "all"}})[1],
            ("scan_chests", None, ""),
        )
        for bad in ("Diamond; op", "../x", "", 5, "a"):
            self.assertIsNone(
                read_model_answer({"say": "x", "action": {"find_in_chests": bad}})[1], bad
            )
        self.assertEqual(read_model_answer([1]), ("", None))
        self.assertEqual(len(read_model_answer({"say": "ก" * 999})[0]), 200)


if __name__ == "__main__":
    unittest.main()


class WalkAndSortTests(unittest.TestCase):
    def test_walk_and_sort_words(self):
        from fairy.minecraft_mod import chest_targets, sort_order, walk_order

        self.assertEqual(walk_order("เดินไปหากล่อง")[:2], ("walk_chest", None))
        self.assertEqual(walk_order("พาไปกล่องที่มีเพชร")[:2], ("walk_chest", "diamond"))
        self.assertIsNone(walk_order("เดินเล่นกัน"))  # no chest: not a chest walk
        self.assertEqual(sort_order("จัดของให้หน่อย")[0], "sort_inventory")
        self.assertIsNone(sort_order("เรียงของในกล่องไม้"))  # a chest word: that is not the backpack
        data = {
            "chests": [
                {
                    "x": 1,
                    "y": 64,
                    "z": 1,
                    "distance": 9,
                    "contents": [{"item": "diamond", "count": 2}],
                },
                {
                    "x": 5,
                    "y": 64,
                    "z": 5,
                    "distance": 3,
                    "contents": [{"item": "dirt", "count": 2}],
                },
            ]
        }
        self.assertEqual([c["x"] for c in chest_targets(data, "diamond")], [1])
        self.assertEqual([c["x"] for c in chest_targets(data, None)], [5, 1])

    def test_model_may_ask_to_walk_or_sort_only_in_the_allowed_forms(self):
        self.assertEqual(
            read_model_answer({"say": "ไปกัน", "action": {"walk_to_chest": "diamond"}})[1][:2],
            ("walk_chest", "diamond"),
        )
        self.assertEqual(
            read_model_answer({"say": "จัดให้", "action": {"sort_inventory": "yes"}})[1][0],
            "sort_inventory",
        )
        self.assertIsNone(
            read_model_answer({"say": "x", "action": {"sort_inventory": "rm -rf"}})[1]
        )
        self.assertIsNone(
            read_model_answer({"say": "x", "action": {"walk_to_chest": "Bad Value"}})[1]
        )

    def test_report_says_which_slot_inside_the_chest(self):
        data = {
            "radius": 24,
            "chests": [
                {
                    "x": 1,
                    "y": 64,
                    "z": 1,
                    "distance": 5.0,
                    "known": True,
                    "contents": [{"item": "diamond", "count": 3}],
                    "slots": {"diamond": [11]},
                }
            ],
        }
        text = chest_report(data, "diamond", {"x": 0, "z": 0})
        self.assertIn("แถว 2 ช่อง 3", text)


class AdminTests(unittest.TestCase):
    def test_admin_words(self):
        from fairy.minecraft_mod import admin_order

        for text, wanted in (
            ("เปลี่ยนเป็นครีเอทีฟ", ("gamemode", "creative")),
            ("ขอโหมดเอาชีวิตรอด", ("gamemode", "survival")),
            ("ตั้งความยากเป็นง่าย", ("difficulty", "easy")),
            ("ฮีลหน่อย", ("effect", "heal")),
            ("ตายแล้วของไม่หายนะ", ("keep_inventory", "on")),
            ("หยุดเวลา", ("advance_time", "off")),
            ("ไม่เอามอน", ("spawn_monsters", "off")),
            ("เสกเพชร 5", ("give", "diamond 5")),
            ("วาร์ปไป 10 70 -20", ("teleport", "10 70 -20")),
        ):
            with self.subTest(text):
                self.assertEqual(admin_order(text)[1], wanted)
        for text in ("สวัสดี", "ในกล่องมีเพชรไหม", "ทำให้เป็นกลางวัน", "เดินไปหากล่อง"):
            with self.subTest(text):
                self.assertIsNone(admin_order(text))

    def test_model_admin_actions_outside_the_list_are_dropped(self):
        ok = read_model_answer({"say": "x", "action": {"admin": {"gamemode": "creative"}}})[1]
        self.assertEqual(ok[:2], ("admin", ("gamemode", "creative")))
        for action in (
            {"op": "me"},
            {"kill": "@a"},
            {"gamemode": "creative @a"},
            {"give": "x{a} 1"},
        ):
            with self.subTest(action):
                self.assertIsNone(read_model_answer({"say": "x", "action": {"admin": action}})[1])

    def test_open_is_not_close_and_item_families_become_real_items(self):
        from fairy.minecraft_mod import admin_order, is_item

        self.assertEqual(admin_order("เปิดมอน")[1], ("spawn_monsters", "on"))
        self.assertEqual(admin_order("เปิดของไม่หาย")[1], ("keep_inventory", "on"))
        self.assertEqual(admin_order("ปิดของไม่หาย")[1], ("keep_inventory", "off"))
        self.assertEqual(admin_order("เสกท่อนไม้ 1 สแต็ก")[1], ("give", "oak_log 64"))
        self.assertTrue(is_item("birch_log", "log"))
        self.assertFalse(is_item("diamond_ore", "diamond"))

    def test_what_voice_typing_writes_for_give(self):
        from fairy.minecraft_mod import admin_order

        self.assertEqual(admin_order("เศษท่อนไม้หนึ่งสตัก")[1], ("give", "oak_log 64"))
        self.assertEqual(admin_order("เสกเพชรสามเม็ด")[1], ("give", "diamond 3"))
        self.assertEqual(admin_order("เสก golden_apple 4")[1], ("give", "golden_apple 4"))
        self.assertIsNone(admin_order("ช่วยเดินหาเศษกระดูกให้หน่อย"))


class AdminWireTests(unittest.IsolatedAsyncioTestCase):
    """The whole path to the mod over a real local websocket: this is where "kind" once clashed."""

    async def test_admin_command_reaches_the_mod_and_reports_what_it_saw(self):
        with tempfile.TemporaryDirectory() as folder:
            pairing = Pairing(Path(folder))
            bridge = Bridge(pairing)
            port = await bridge.start(0)
            link = await connect(f"ws://127.0.0.1:{port}/fairy")
            await link.send(json.dumps({"v": 1, "type": "hello", "pair": pairing.new_code()}))
            await link.recv()
            got = []

            async def mod():
                message = json.loads(await link.recv())
                got.append(message)
                reply = {"v": 1, "type": "result", "id": message["id"], "ok": True}
                reply["data"] = {"verified": message["kind"] == "gamemode"}
                await link.send(json.dumps(reply))

            for text, expected in (("เปลี่ยนเป็นครีเอทีฟ", "เรียบร้อย"), ("หยุดเวลา", "ส่งคำสั่ง")):
                answering = asyncio.create_task(mod())
                self.assertIn(expected, await handle_chat(bridge, text))
                await answering
            self.assertEqual([m["type"] for m in got], ["admin", "admin"])
            self.assertEqual((got[1]["kind"], got[1]["value"]), ("advance_time", "off"))
            await link.close()
            await bridge.stop()


class RoutingTests(unittest.TestCase):
    def test_only_game_talk_goes_to_the_game(self):
        from fairy.minecraft_mod import about_game

        for text in (
            "จัดของในตัวให้หน่อย",
            "ทำให้ฝนหยุดตก",
            "วิ่งเร็ว",
            "เศษเพชรหนึ่งกองให้ที",
            "ฉันหิวมาก",
            "ทำให้ฉันเป็นโหมดเอาชีวิตรอด",
            "หาเพชรในกล่อง",
            "ช่วยทำให้มืดหน่อย",
        ):
            with self.subTest(text):
                self.assertTrue(about_game(text))
        for text in (
            "เปิด YouTube ให้หน่อย",
            "เปิด Notepad แล้วพิมพ์สวัสดี",
            "เปิดเพลงให้หน่อย",
            "สวัสดี",
            "สรุปข่าววันนี้ให้หน่อย",
            "พรุ่งนี้ฝนจะตกไหม",
            "ค่าไฟฟ้าแพงจัง",
            "ฉันไม่อนุญาตนะ",
            "เดินทางไปเชียงใหม่ยังไง",
            "ช่วยคิดชื่อโปรเจกต์ให้หน่อย",
        ):
            with self.subTest(text):
                self.assertFalse(about_game(text))

    def test_give_knows_more_names(self):
        from fairy.minecraft_mod import admin_order

        for text, wanted in (
            ("เศษเพชรหนึ่งกองให้ที", "diamond 64"),
            ("เศษดิมอนหนึ่งก้อนให้หน่อย", "diamond 1"),
            ("เสกแอปเปิ้ลทอง 5", "golden_apple 5"),
            ("ขอขนมปังหน่อย", "bread 1"),
        ):
            with self.subTest(text):
                self.assertEqual(admin_order(text)[1], ("give", wanted))


class FollowUpTests(unittest.IsolatedAsyncioTestCase):
    async def test_the_model_sees_the_last_exchange_and_a_question_opens_a_follow_up(self):
        from unittest.mock import AsyncMock, patch

        bridge = Bridge()
        seen = []

        async def model(provider, system, user, **kwargs):
            seen.append(user)
            return (
                {"say": "พลั่วหรือขวานคะ?", "action": None}
                if len(seen) == 1
                else {"say": "โอเค", "action": None}
            )

        with patch("fairy.deck_agent.ask_json", new=AsyncMock(side_effect=model)):
            self.assertEqual(await handle_chat(bridge, "อยากได้ของขุดดิน", object()), "พลั่วหรือขวานคะ?")
            self.assertTrue(bridge.state["follow_up_until"] > time.monotonic())
            await handle_chat(bridge, "พลั่ว", object())
        self.assertNotIn("Recent", seen[0])
        self.assertIn("Player: อยากได้ของขุดดิน\nFairy: พลั่วหรือขวานคะ?", seen[1])
        self.assertEqual(
            bridge.state["follow_up_until"], 0
        )  # an answer that is no question closes it

    def test_searching_and_summarising_stay_with_fairy_unless_it_is_about_the_chests(self):
        from fairy.minecraft_mod import about_game

        self.assertFalse(about_game("ค้นหาวิธีทำฟาร์มเหล็กให้หน่อย"))
        self.assertFalse(about_game("สรุปอัปเดตใหม่ของมายคราฟ"))
        self.assertTrue(about_game("ค้นหาเพชรในกล่องให้หน่อย"))
        self.assertTrue(about_game("สรุปของในกล่องให้หน่อย"))
