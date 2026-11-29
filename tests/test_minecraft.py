import asyncio
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fairy import minecraft
from fairy.minecraft import Plugin, PluginError, Session, describe, parse, translate


class Model:
    """Answers with the given text and counts the questions; `gate` holds the answer back."""

    def __init__(self, reply="", gate=None, error=None):
        self.reply, self.gate, self.error, self.asked = reply, gate, error, 0

    async def stream(self, history, system=""):
        self.asked += 1
        if self.gate:
            await self.gate.wait()
        if self.error:
            raise self.error
        yield self.reply


class FakePlugin:
    def __init__(self, results=None):
        self.results, self.calls = results or {}, []

    async def call(self, name, **arguments):
        self.calls.append((name, arguments))
        result = self.results.get(name, {})
        if isinstance(result, Exception):
            raise result
        return result

    def said(self):
        return [a["text"] for n, a in self.calls if n == "say"]


class Words(unittest.TestCase):
    def test_known_phrases_need_no_model(self):
        for text, name in (
            ("ตามมา", "follow"),
            (" ตามฉันมาหน่อยครับ ", "follow"),
            ("Follow me!", "follow"),
            ("มาหา", "come"),
            ("come here", "come"),
            ("หยุด", "stop"),
            ("stop", "stop"),
            ("สถานะ", "status"),
            ("สถานะหน่อยครับ", "status"),
            ("ตอนนี้เป็นยังไง", "status"),
        ):
            self.assertEqual(parse(text), (name, {}), text)

    def test_wood_with_and_without_a_number(self):
        for text, count in (("เก็บไม้ 10", 10), ("ไปเก็บไม้มา 3 ท่อนหน่อย", 3), ("ตัดไม้", 5)):
            self.assertEqual(parse(text), ("collect_wood", {"count": count}), text)
        self.assertEqual(parse("collect 7 logs"), ("collect_wood", {"count": 7}))

    def test_anything_else_is_not_a_known_phrase(self):
        for text in ("อย่าตามมา", "หยุดก่อนแล้วตามมา", "วันนี้อากาศดี", "", "ครับ"):
            self.assertIsNone(parse(text), text)

    def test_model_answer_is_checked(self):
        def run(reply, text="ช่วยจัดการเรื่องนั้นให้ที"):
            return asyncio.run(translate(Model(reply), text))

        good = '```json\n{"command":"collect_wood","count":10}\n```'
        self.assertEqual(run(good), ("collect_wood", {"count": 10}))
        self.assertEqual(run('{"command":"follow","count":0}'), ("follow", {}))
        for reply in (
            '{"command":"none","count":0}',
            '{"command":"say","count":0}',
            '{"command":"join","count":0}',
            '{"command":"collect_wood","count":0}',
            '{"command":"collect_wood","count":500}',
            '{"command":"collect_wood","count":true}',
            '{"command":["stop"]}',
            "[1]",
            "no idea",
        ):
            self.assertIsNone(run(reply), reply)

    def test_known_phrase_skips_the_model(self):
        model = Model()
        self.assertEqual(asyncio.run(translate(model, "ตามมา")), ("follow", {}))
        self.assertEqual(model.asked, 0)

    def test_reports_say_what_was_measured(self):
        self.assertIn(
            "2/5", describe("collect_wood", {"collected": 2, "wanted": 5, "reason": "no_tree"})
        )
        self.assertNotIn(
            "ครบ", describe("collect_wood", {"collected": 2, "wanted": 5, "reason": "timeout"})
        )
        self.assertIn("12", describe("come", {"arrived": False, "distance": 12}))
        self.assertIsNone(
            describe("follow", {"arrived": False, "distance": 9, "reason": "cancelled"})
        )
        self.assertIsNone(
            describe("collect_wood", {"collected": 1, "wanted": 5, "reason": "cancelled"})
        )


class Goals(unittest.TestCase):
    def test_goal_and_home_phrases(self):
        for text, item in (
            ("ทำพลั่วหิน", "stone_pickaxe"),
            ("ช่วยคราฟต์พลั่วไม้ให้หน่อยครับ", "wooden_pickaxe"),
            ("สร้างโต๊ะคราฟ", "crafting_table"),
            ("make a stone pickaxe", "stone_pickaxe"),
        ):
            self.assertEqual(parse(text), ("goal", {"item": item}), text)
        for text in ("ตรงนี้บ้าน", "ตรงนี้คือบ้านนะ", "ตั้งบ้านตรงนี้", "set home"):
            self.assertEqual(parse(text), ("set_home", {}), text)
        for text in ("อย่าทำพลั่วหิน", "พลั่วหินคืออะไร", "ทำยานอวกาศ"):
            self.assertIsNone(parse(text), text)

    def test_many_items_and_counts(self):
        for text, item, count in (
            ("ทำดาบเหล็ก", "iron_sword", None),
            ("ช่วยคราฟต์ขวานหินให้หน่อย", "stone_axe", None),
            ("ทำพลั่วเพชร", "diamond_pickaxe", None),
            ("ทำพั่วเหล็ก", "iron_pickaxe", None),
            ("ทำคบไฟ 8 อัน", "torch", 8),
            ("ทำกล่อง 2", "chest", 2),
            ("หลอมเหล็ก 3 แท่ง", "iron_ingot", 3),
            ("หาแร่เหล็ก 5 ก้อน", "raw_iron", 5),
            ("ทำเตา", "furnace", None),
            ("ทำเกราะอกเหล็ก", "iron_chestplate", None),
            ("make an iron helmet", "iron_helmet", None),
            ("craft 4 torch", "torch", 4),
        ):
            wanted = {"item": item} | ({"count": count} if count else {})
            self.assertEqual(parse(text), ("goal", wanted), text)

    def test_items_the_bot_cannot_get_are_named(self):
        said = describe(
            "goal",
            {"done": False, "item": "diamond_sword", "count": 1, "reason": "missing:diamond"},
        )
        self.assertIn("เพชร", said)
        self.assertIn("ดาบเพชร", said)
        odd = describe(
            "goal", {"done": False, "item": "cake", "count": 1, "reason": "missing:wheat"}
        )
        self.assertIn("wheat", odd)
        self.assertIn(
            "เตา",
            describe(
                "goal", {"done": False, "item": "iron_ingot", "count": 1, "reason": "furnace_busy"}
            ),
        )
        self.assertIn(
            "8", describe("goal", {"done": True, "item": "torch", "count": 8, "reason": "done"})
        )
        for step in (
            {"do": "smelt", "item": "iron_ingot", "count": 3},
            {"do": "place", "item": "furnace"},
            {"do": "gather", "item": "raw_iron", "count": 3},
            {"do": "craft", "item": "iron_pickaxe", "times": 1},
        ):
            self.assertTrue(minecraft.doing(step), step)
        self.assertNotIn("หิน", minecraft.doing({"do": "gather", "item": "raw_iron", "count": 3}))

    def test_model_may_choose_a_known_goal_but_never_move_the_home(self):
        def run(reply):
            return asyncio.run(translate(Model(reply), "อยากได้เครื่องมือขุด"))

        self.assertEqual(
            run('{"command":"goal","item":"stone_pickaxe"}'), ("goal", {"item": "stone_pickaxe"})
        )
        self.assertEqual(
            run('{"command":"goal","item":"iron_sword","count":2}'),
            ("goal", {"item": "iron_sword", "count": 2}),
        )
        for reply in (
            '{"command":"goal","item":"Iron Sword; /op me"}',
            '{"command":"goal","item":"torch","count":999}',
            '{"command":"goal"}',
            '{"command":"goal","item":["stone_pickaxe"]}',
            '{"command":"set_home"}',
        ):
            self.assertIsNone(run(reply), reply)

    def test_goal_reports_and_progress(self):
        done = describe("goal", {"done": True, "item": "stone_pickaxe", "reason": "done"})
        self.assertIn("พลั่วหิน", done)
        need = describe("goal", {"done": False, "item": "stone_pickaxe", "reason": "need_home"})
        self.assertIn("ตรงนี้บ้าน", need)
        self.assertIsNone(
            describe("goal", {"done": False, "item": "stone_pickaxe", "reason": "cancelled"})
        )
        for step in (
            {"do": "gather", "item": "log", "count": 3},
            {"do": "gather", "item": "cobblestone", "count": 3},
            {"do": "craft", "item": "stick", "times": 1},
            {"do": "place", "item": "crafting_table"},
            {"do": "gather", "item": "filler", "count": 8},
        ):
            plugin = FakePlugin()
            asyncio.run(Session(plugin, None).progress(step))
            self.assertEqual(len(plugin.said()), 1, step)
        odd = FakePlugin()
        asyncio.run(Session(odd, None).progress({"do": "dance"}))
        self.assertEqual(odd.said(), [])

    def test_the_home_rule_is_named_when_it_stops_the_work(self):
        for name, data in (
            ("goal", {"done": False, "item": "stone_pickaxe", "reason": "in_home"}),
            ("collect_wood", {"collected": 0, "wanted": 3, "reason": "in_home"}),
        ):
            self.assertIn("เขตบ้าน", describe(name, data))
            self.assertIn("32", describe(name, data))

    def test_fleeing_is_said_and_explained(self):
        self.assertIn("zombie", minecraft.doing({"do": "flee", "item": "zombie"}))
        self.assertIn(
            "มอนสเตอร์",
            describe("goal", {"done": False, "item": "stone_pickaxe", "reason": "danger"}),
        )

    def test_fetching_building_blocks_is_not_called_stone(self):
        words = minecraft.doing({"do": "gather", "item": "filler", "count": 8})
        self.assertIn("ดิน", words)
        self.assertNotIn("หิน", words)

    def test_a_new_home_is_handed_on_to_be_saved(self):
        saved = []
        plugin = FakePlugin({"set_home": {"home": {"x": 1, "y": 64, "z": 2}}})
        asyncio.run(Session(plugin, None, on_home=saved.append).heard("ตรงนี้บ้าน", False))
        self.assertEqual(saved, [{"x": 1, "y": 64, "z": 2}])
        self.assertIn("32", plugin.said()[0])


class Hands(unittest.TestCase):
    def test_giving_looking_and_taking_phrases(self):
        for text, wanted in (
            ("ส่งพลั่วเหล็กให้ฉัน", ("give", {"item": "iron_pickaxe"})),
            ("ส่งไม้ให้หน่อย", ("give", {"item": "log"})),
            ("เอาคบไฟมาให้ 5 อัน", ("give", {"item": "torch", "count": 5})),
            ("เอาไม้มา", ("give", {"item": "log"})),
            ("โยนดิน 10 ก้อนให้ผม", ("give", {"item": "dirt", "count": 10})),
            ("give me 3 torch", ("give", {"item": "torch", "count": 3})),
            ("ดูกล่อง", ("chest_look", {})),
            ("ในกล่องมีอะไรบ้าง", ("chest_look", {})),
            ("check the chest", ("chest_look", {})),
            ("หยิบถ่านหิน 3 ก้อนจากกล่อง", ("chest_take", {"item": "coal", "count": 3})),
            ("หยิบคบไฟ", ("chest_take", {"item": "torch"})),
            ("เอาแท่งเหล็กจากกล่อง", ("chest_take", {"item": "iron_ingot"})),
            ("take 2 torch from the chest", ("chest_take", {"item": "torch", "count": 2})),
        ):
            self.assertEqual(parse(text), wanted, text)
        self.assertEqual(parse("ทำกล่อง"), ("goal", {"item": "chest"}))
        for text in ("อย่าหยิบของจากกล่อง", "ห้ามส่งไม้ให้", "กล่องสวยดี"):
            self.assertIsNone(parse(text), text)

    def test_the_model_may_give_and_look_but_never_take_from_a_chest(self):
        def run(reply):
            return asyncio.run(translate(Model(reply), "ช่วยแบ่งของให้ที"))

        self.assertEqual(
            run('{"command":"give","item":"torch","count":2}'),
            ("give", {"item": "torch", "count": 2}),
        )
        self.assertEqual(run('{"command":"chest_look"}'), ("chest_look", {}))
        self.assertIsNone(run('{"command":"chest_take","item":"diamond"}'))
        self.assertIsNone(run('{"command":"give","item":"/op me"}'))

    def test_reports_say_what_really_moved(self):
        self.assertIn(
            "2/5", describe("give", {"item": "torch", "given": 2, "wanted": 5, "reason": "short"})
        )
        self.assertIn(
            "ไม่มี",
            describe("give", {"item": "torch", "given": 0, "wanted": 0, "reason": "dont_have"}),
        )
        seen = describe(
            "chest_look", {"found": True, "items": {"coal": 10, "bread": 4}, "reason": "done"}
        )
        self.assertIn("ถ่านหิน 10", seen)
        self.assertIn("bread 4", seen)
        self.assertIn("ว่าง", describe("chest_look", {"found": True, "items": {}, "reason": "done"}))
        self.assertIn(
            "ไม่พบกล่อง", describe("chest_look", {"found": False, "items": {}, "reason": "no_chest"})
        )
        self.assertIn(
            "3", describe("chest_take", {"item": "coal", "taken": 3, "wanted": 3, "reason": "done"})
        )
        self.assertIsNone(
            describe("chest_take", {"item": "coal", "taken": 0, "wanted": 3, "reason": "cancelled"})
        )
        progress = minecraft.doing({"do": "got", "item": "log", "count": 1, "wanted": 3})
        self.assertIn("1/3", progress)


class Orders(unittest.TestCase):
    def test_order_is_carried_out_and_reported(self):
        plugin = FakePlugin({"follow": {"arrived": True, "distance": 2}})
        asyncio.run(Session(plugin, Model()).heard("ตามมา", False))
        self.assertEqual(plugin.calls[0], ("follow", {}))
        self.assertEqual(len(plugin.said()), 1)

    def test_a_long_job_is_acknowledged_before_it_starts(self):
        plugin = FakePlugin({"collect_wood": {"collected": 3, "wanted": 3, "reason": "done"}})
        asyncio.run(Session(plugin, Model()).heard("เก็บไม้ 3", False))
        self.assertEqual([n for n, _ in plugin.calls], ["say", "collect_wood", "say"])
        self.assertIn("3", plugin.said()[0])

    def test_translating_asks_the_local_model_not_to_think(self):
        with mock.patch("fairy.credentials.Credentials.read", return_value=""):
            self.assertEqual(minecraft.local_model("any")._effort(), "none")

    def test_stop_already_done_by_the_bot_only_confirms(self):
        plugin, model = FakePlugin(), Model()
        asyncio.run(Session(plugin, model).heard("หยุด", True))
        self.assertEqual([n for n, _ in plugin.calls], ["say"])
        self.assertEqual(model.asked, 0)

    def test_stop_drops_an_order_still_being_translated(self):
        async def run():
            gate = asyncio.Event()
            plugin = FakePlugin()
            session = Session(plugin, Model('{"command":"follow"}', gate))
            slow = asyncio.create_task(session.heard("ช่วยเดินมาด้วยกัน", False))
            await asyncio.sleep(0.01)
            await session.heard("หยุด", True)
            gate.set()
            await slow
            return plugin

        self.assertNotIn("follow", [n for n, _ in asyncio.run(run()).calls])

    def test_unknown_words_and_model_failure_move_nothing(self):
        for model in (Model('{"command":"none"}'), Model(error=RuntimeError("down"))):
            plugin = FakePlugin()
            asyncio.run(Session(plugin, model).heard("เล่านิทานให้ฟัง", False))
            self.assertEqual([n for n, _ in plugin.calls], ["say"])

    def test_plugin_error_is_told_and_a_dead_bot_is_survived(self):
        plugin = FakePlugin({"come": PluginError("owner_unseen")})
        asyncio.run(Session(plugin, Model()).heard("มาหา", False))
        self.assertIn("มองไม่เห็น", plugin.said()[0])
        dead = FakePlugin({"come": PluginError("not_joined"), "say": PluginError("not_joined")})
        asyncio.run(Session(dead, Model()).heard("มาหา", False))


FAKE = r"""
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    name = m.get("params", {}).get("name")
    print("a library said something", flush=True)
    if name == "come":
        sys.exit(0)
    if name == "follow":
        print(json.dumps({"method": "notifications/owner_chat", "params": {"message": "hi", "stopped": False}}), flush=True)
    result = {"serverInfo": {"name": "fairy-minecraft"}} if m["method"] == "initialize" else {
        "structuredContent": {"error": "bad_port"} if name == "join" else {"ok": name}, "isError": name == "join"}
    print(json.dumps({"id": m["id"], "result": result}), flush=True)
"""


class Process(unittest.TestCase):
    def test_calls_errors_events_and_a_dying_process(self):
        async def run(script):
            plugin = Plugin([sys.executable, str(script)])
            await plugin.start()
            try:
                self.assertEqual(await plugin.call("follow"), {"ok": "follow"})
                self.assertEqual(
                    await plugin.events.get(), ("owner_chat", {"message": "hi", "stopped": False})
                )
                with self.assertRaisesRegex(PluginError, "bad_port"):
                    await plugin.call("join", port=0, owner="x")
                with self.assertRaisesRegex(PluginError, "plugin_closed"):
                    await plugin.call("come")
                self.assertEqual((await plugin.events.get())[0], "bot_end")
                with self.assertRaisesRegex(PluginError, "plugin_closed"):
                    await plugin.call("follow")
            finally:
                await plugin.close()

        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "fake.py"
            script.write_text(FAKE, encoding="utf-8")
            asyncio.run(run(script))

    @unittest.skipUnless(
        shutil.which("node") and (minecraft.FOLDER / "node_modules").is_dir(),
        "the Node plugin is not installed",
    )
    def test_the_real_plugin_starts_and_refuses_before_joining(self):
        async def run():
            plugin = Plugin()
            await plugin.start()
            try:
                with self.assertRaisesRegex(PluginError, "not_joined"):
                    await plugin.call("status")
            finally:
                await plugin.close()
            self.assertEqual(plugin.process.returncode, 0)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
