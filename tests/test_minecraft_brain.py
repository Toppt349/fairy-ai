import asyncio
import unittest

from fairy.minecraft import Session
from fairy.minecraft_brain import HELPS, advise, translate_orders
from tests.test_minecraft import FakePlugin


class Answers:
    """A model that gives the replies in turn, the last one for ever."""

    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    async def stream(self, history, system=""):
        self.asked.append(history[-1].content)
        yield self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


class Queued(FakePlugin):
    """Each command answers with its results in turn, the last one for ever."""

    async def call(self, name, **arguments):
        self.calls.append((name, arguments))
        results = self.results.get(name, [{}])
        return results.pop(0) if len(results) > 1 else results[0]

    def names(self):
        return [name for name, _ in self.calls if name != "say"]


def orders(text, model=None):
    return asyncio.run(translate_orders(model, text))


STUCK = {"done": False, "item": "iron_pickaxe", "count": 1, "reason": "not_found:raw_iron"}
GOT = {"done": True, "item": "iron_pickaxe", "count": 1, "reason": "done"}
WALKED = {"direction": "north", "moved": 30, "reason": "done"}


class Splitting(unittest.TestCase):
    def test_several_known_steps_need_no_model(self):
        self.assertEqual(
            orders("ทำดาบเหล็กแล้วเอามาให้ฉัน"),
            [("goal", {"item": "iron_sword"}), ("give", {"item": "iron_sword"})],
        )
        self.assertEqual(
            orders("เก็บไม้ 10 ท่อน จากนั้นทำกล่อง แล้วตามมา"),
            [("collect_wood", {"count": 10}), ("goal", {"item": "chest"}), ("follow", {})],
        )
        self.assertEqual(
            orders("ทำคบไฟ 8 อัน แล้วก็ส่งให้หน่อยครับ"),
            [("goal", {"item": "torch", "count": 8}), ("give", {"item": "torch", "count": 8})],
        )
        self.assertEqual(
            orders("เก็บไม้ 3 แล้วเอามา"),
            [("collect_wood", {"count": 3}), ("give", {"item": "log", "count": 3})],
        )
        self.assertEqual(orders("ตามมา"), [("follow", {})])

    def test_and_joins_steps_too(self):
        door = ("goal", {"item": "wooden_door"})
        self.assertEqual(orders("ทำประตูและเอาให้ฉัน"), [door, ("give", {"item": "wooden_door"})])
        self.assertEqual(
            orders("ทำดาบหินและตามมา"), [("goal", {"item": "stone_sword"}), ("follow", {})]
        )
        for text, item in (
            ("ทำประตูไม้", "wooden_door"),
            ("ทำรั้ว 3 อัน", "wooden_fence"),
            ("ทำประตูรั้ว", "wooden_fence_gate"),
            ("ทำบันได", "wooden_stairs"),
            ("ทำบันไดลิง", "ladder"),
            ("ทำเรือ", "wooden_boat"),
        ):
            self.assertEqual(orders(text)[0][1]["item"], item, text)

    def test_it_does_not_guess_without_a_model(self):
        for text in ("เอามาให้ฉัน", "อย่าตามมาแล้วเก็บไม้", "ทำยานอวกาศแล้วตามมา", ""):
            self.assertIsNone(orders(text), text)
        long = " แล้ว ".join(["ตามมา"] * 11)
        self.assertIsNone(orders(long))

    def test_the_model_reads_each_unknown_part_on_its_own(self):
        model = Answers('{"command":"collect_wood","count":4}')
        self.assertEqual(
            orders("หาฟืนมาสักหน่อย จากนั้นมาหา", model), [("collect_wood", {"count": 4}), ("come", {})]
        )
        self.assertEqual(len(model.asked), 1)  # The known part needed no model
        self.assertIn("หาฟืนมาสักหน่อย", model.asked[0])
        self.assertNotIn("จากนั้น", model.asked[0])

    def test_bring_it_follows_a_step_the_model_read(self):
        model = Answers('{"command":"goal","item":"torch","count":4}')
        self.assertEqual(
            orders("อยากได้ไฟส่องทางสี่อัน แล้วเอามาให้ฉัน", model),
            [("goal", {"item": "torch", "count": 4}), ("give", {"item": "torch", "count": 4})],
        )

    def test_one_part_not_understood_spoils_the_list(self):
        for bad in (
            '{"command":"chest_take","item":"diamond"}',
            '{"command":"set_home"}',
            '{"command":"explode"}',
            '{"command":"none"}',
            "no",
        ):
            self.assertIsNone(orders("มาหา แล้วทำอะไรอีกอย่าง", Answers(bad)), bad)


class Weak(unittest.TestCase):
    """What a small model got wrong before, now read without it or checked."""

    def test_two_items_joined_by_with(self):
        self.assertEqual(
            orders("ทำขวานเหล็กกับพลั่วหิน แล้วมาหา"),
            [("goal", {"item": "iron_axe"}), ("goal", {"item": "stone_pickaxe"}), ("come", {})],
        )
        self.assertEqual(
            orders("ส่งคบไฟ 4 อันกับดาบหินให้ฉัน") or orders("ส่งคบไฟ 4 อัน กับ ดาบหิน"),
            [("give", {"item": "torch", "count": 4}), ("give", {"item": "stone_sword"})],
        )
        # "with" between anything else is not a list
        self.assertIsNone(orders("เดินเล่นกับฉันหน่อย"))
        self.assertIsNone(orders("ดาบหินกับพลั่วหิน"))

    def test_wanting_a_thing_means_making_it(self):
        self.assertEqual(
            orders("อยากได้คบไฟ 4 อัน แล้วเอามาให้"),
            [("goal", {"item": "torch", "count": 4}), ("give", {"item": "torch", "count": 4})],
        )
        self.assertEqual(orders("ขอดาบหินหน่อย"), [("goal", {"item": "stone_sword"})])
        self.assertEqual(orders("ไปหาถ่านหินมา 5 ก้อน"), [("goal", {"item": "coal", "count": 5})])
        # Numbers said as words, with the counting words Thai uses
        self.assertEqual(orders("อยากได้คบไฟสี่อัน"), [("goal", {"item": "torch", "count": 4})])
        self.assertEqual(orders("ทำประตูสองบาน"), [("goal", {"item": "wooden_door", "count": 2})])
        self.assertEqual(orders("เก็บไม้สิบท่อน"), [("collect_wood", {"count": 10})])

    def test_smelting_what_was_just_fetched(self):
        self.assertEqual(
            orders("หาแร่เหล็ก 3 ก้อน แล้วหลอมเป็นแท่งให้ที"),
            [
                ("goal", {"item": "raw_iron", "count": 3}),
                ("goal", {"item": "iron_ingot", "count": 3}),
            ],
        )
        self.assertIsNone(orders("หาดิน 3 ก้อน แล้วหลอมเป็นแท่ง"))

    def test_names_the_model_gets_wrong_are_put_right(self):
        for said, meant in (
            ("iron_ore", "raw_iron"),
            ("bed", "white_bed"),
            ("door", "wooden_door"),
        ):
            reply = f'{{"command":"goal","item":"{said}"}}'
            self.assertEqual(
                orders("ขอของอย่างว่าที", Answers(reply)), [("goal", {"item": meant})], said
            )

    def test_the_question_to_the_owner_says_what_is_wrong(self):
        for reason, word in (("not_found:raw_iron", "แร่เหล็ก"), ("craft_failed", "คราฟต์ไม่สำเร็จ")):
            plugin = Queued({"goal": [{**STUCK, "reason": reason}]})
            asyncio.run(Session(plugin, Answers('{"action":"ask"}')).heard("ทำพลั่วเหล็ก", False))
            self.assertIn(word, plugin.said()[-1], reason)
            if reason == "craft_failed":
                self.assertNotIn("พาไปแถวที่มี", plugin.said()[-1])


class Telling(unittest.TestCase):
    def test_the_same_step_twice_in_a_row_is_done_once(self):
        self.assertEqual(orders("ยืนรอก่อน แล้วอยู่นิ่ง ๆ", Answers('{"command":"stop"}')), [("stop", {})])
        self.assertEqual(len(orders("มาหา แล้วตามมา แล้วมาหา")), 3)

    def test_what_was_understood_is_said_before_it_is_done(self):
        plugin = Queued(
            {
                "come": [{"arrived": True, "distance": 1}],
                "chest_look": [{"found": True, "items": {}, "reason": "done"}],
            }
        )
        asyncio.run(Session(plugin, None).heard("มาหา แล้วดูกล่อง", False))
        first = plugin.said()[0]
        self.assertIn("มาหา", first)
        self.assertIn("ดูกล่อง", first)
        self.assertLess(first.index("มาหา"), first.index("ดูกล่อง"))


class Running(unittest.TestCase):
    def test_steps_run_in_order(self):
        plugin = Queued(
            {
                "goal": [{"done": True, "item": "iron_sword", "count": 1, "reason": "done"}],
                "give": [{"item": "iron_sword", "given": 1, "wanted": 1, "reason": "done"}],
            }
        )
        asyncio.run(Session(plugin, None).heard("ทำดาบเหล็กแล้วเอามาให้ฉัน", False))
        self.assertEqual(plugin.names(), ["goal", "give"])

    def test_a_failed_step_ends_the_list(self):
        plugin = Queued({"goal": [{**STUCK, "reason": "need_home"}]})
        asyncio.run(Session(plugin, None).heard("ทำพลั่วเหล็กแล้วเอามาให้ฉัน", False))
        self.assertEqual(plugin.names(), ["goal"])
        self.assertIn("1/2", plugin.said()[-1])

    def test_stop_between_steps_ends_the_list(self):
        async def run():
            gate = asyncio.Event()

            class Slow(Queued):
                async def call(self, name, **arguments):
                    if name == "come":
                        await gate.wait()
                    return await super().call(name, **arguments)

            plugin = Slow({"come": [{"arrived": True, "distance": 1}]})
            session = Session(plugin, None)
            first = asyncio.create_task(session.heard("มาหา แล้วตามมา", False))
            await asyncio.sleep(0.01)
            await session.heard("หยุด", True)
            gate.set()
            await first
            return plugin

        self.assertNotIn("follow", asyncio.run(run()).names())


class Helping(unittest.TestCase):
    def test_stuck_then_explores_and_tries_again(self):
        plugin = Queued({"goal": [STUCK, GOT], "explore": [WALKED]})
        model = Answers('{"action":"explore_north"}')
        asyncio.run(Session(plugin, model).heard("ทำพลั่วเหล็ก", False))
        self.assertEqual(plugin.names(), ["goal", "explore", "goal"])
        self.assertEqual(
            plugin.calls[[n for n, _ in plugin.calls].index("explore")][1], {"direction": "north"}
        )
        self.assertIn("พลั่วเหล็ก", plugin.said()[-1])

    def test_it_asks_the_owner_when_the_model_says_so_or_makes_no_sense(self):
        for reply in ('{"action":"ask"}', '{"action":"dig_everything"}', "??"):
            plugin = Queued({"goal": [STUCK]})
            asyncio.run(Session(plugin, Answers(reply)).heard("ทำพลั่วเหล็ก", False))
            self.assertEqual(plugin.names(), ["goal"], reply)
            self.assertIn("ช่วย", plugin.said()[-1])

    def test_help_is_limited_and_never_the_same_thing_twice(self):
        plugin = Queued({"goal": [STUCK], "explore": [WALKED]})
        replies = [
            f'{{"action":"{a}"}}'
            for a in (
                "explore_north",
                "explore_south",
                "explore_east",
                "explore_west",
                "retry",
                "explore_north",
            )
        ]
        model = Answers(*replies)
        asyncio.run(Session(plugin, model).heard("ทำพลั่วเหล็ก", False))
        self.assertEqual(len(model.asked), HELPS)
        self.assertEqual(plugin.names().count("explore"), 4)
        self.assertNotIn("explore_north", model.asked[1].split("Options:")[1])

    def test_dangers_and_missing_things_are_never_for_the_model(self):
        for reason in ("danger", "low_health", "need_home", "missing:diamond", "furnace_busy"):
            plugin = Queued({"goal": [{**STUCK, "reason": reason}]})
            model = Answers('{"action":"explore_north"}')
            asyncio.run(Session(plugin, model).heard("ทำพลั่วเหล็ก", False))
            self.assertEqual((plugin.names(), model.asked), (["goal"], []), reason)

    def test_wood_already_collected_is_not_collected_again(self):
        first = {"collected": 2, "wanted": 5, "reason": "no_tree"}
        plugin = Queued(
            {
                "collect_wood": [first, {"collected": 3, "wanted": 3, "reason": "done"}],
                "explore": [WALKED],
            }
        )
        asyncio.run(Session(plugin, Answers('{"action":"explore_east"}')).heard("เก็บไม้ 5", False))
        counts = [a["count"] for n, a in plugin.calls if n == "collect_wood"]
        self.assertEqual(counts, [5, 3])

    def test_stop_while_it_is_being_advised(self):
        async def run():
            gate = asyncio.Event()

            class Waiting(Answers):
                async def stream(self, history, system=""):
                    await gate.wait()
                    yield '{"action":"explore_north"}'

            plugin = Queued({"goal": [STUCK]})
            session = Session(plugin, Waiting("x"))
            first = asyncio.create_task(session.heard("ทำพลั่วเหล็ก", False))
            await asyncio.sleep(0.01)
            await session.heard("หยุด", True)
            gate.set()
            await first
            return plugin

        self.assertNotIn("explore", asyncio.run(run()).names())

    def test_a_model_that_is_down_means_ask(self):
        class Down:
            async def stream(self, history, system=""):
                raise RuntimeError("down")
                yield

        self.assertEqual(asyncio.run(advise(Down(), "x", "stuck", [], ["retry", "ask"])), "ask")


if __name__ == "__main__":
    unittest.main()
