import asyncio
import json
import unittest

from fairy.minecraft import Session, describe, parse, translate
from tests.test_bench_page import until
from tests.test_minecraft import FakePlugin, Model
from tests.test_minecraft_page import MinecraftCase


class Words(unittest.TestCase):
    def test_inventory_recovery_and_places_by_heart(self):
        for text, wanted in (
            ("มีอะไรในตัว", ("inventory", {})),
            ("ในตัวมีอะไรบ้าง", ("inventory", {})),
            ("ของในตัว", ("inventory", {})),
            ("ถืออะไรอยู่", ("inventory", {})),
            ("เก็บของคืน", ("recover", {})),
            ("กลับไปเก็บของที่ตกหน่อย", ("recover", {})),
            ("มีจุดไหนบ้าง", ("places", {})),
            ("ตรงนี้เหมือง", ("remember", {"place": "เหมือง"})),
            ("จำตรงนี้ว่าฟาร์ม", ("remember", {"place": "ฟาร์ม"})),
            ("ตรงนี้คือจุดตกปลา", ("remember", {"place": "จุดตกปลา"})),
            ("จำตรงนี้ว่าบ้าน", ("set_home", {})),
            ("กลับบ้าน", ("go", {"place": "บ้าน"})),
            ("กลับบ้านได้แล้ว" if False else "กลับบ้านนะ", ("go", {"place": "บ้าน"})),
            ("ไปที่เหมือง", ("go", {"place": "เหมือง"})),
            ("go home", ("go", {"place": "บ้าน"})),
        ):
            self.assertEqual(parse(text), wanted, text)
        self.assertEqual(parse("ตรงนี้บ้าน"), ("set_home", {}))
        self.assertEqual(parse("ในกล่องมีอะไรบ้าง"), ("chest_look", {}))
        self.assertEqual(parse("ไปหาแร่เหล็ก"), ("goal", {"item": "raw_iron"}))
        for text in ("อย่ากลับบ้าน", "ตรงนี้เป็นยังไง", "ไปไหนดี"):
            self.assertIsNone(parse(text), text)

    def test_the_model_may_go_to_a_place_but_never_name_one(self):
        def run(reply):
            return asyncio.run(translate(Model(reply), "พาตัวเองกลับที่พักที"))

        self.assertEqual(run('{"command":"go","place":"บ้าน"}'), ("go", {"place": "บ้าน"}))
        self.assertEqual(run('{"command":"inventory"}'), ("inventory", {}))
        for reply in (
            '{"command":"remember","place":"บ้าน"}',
            '{"command":"go","place":"ดวงจันทร์"}',
            '{"command":"go"}',
        ):
            self.assertIsNone(run(reply), reply)

    def test_reports(self):
        listed = describe("inventory", {"items": {"torch": 4}, "wearing": ["iron_helmet"]})
        self.assertIn("คบไฟ 4", listed)
        self.assertIn("หมวกเกราะเหล็ก", listed)
        self.assertIn("ไม่มี", describe("inventory", {"items": {}, "wearing": []}))
        back = describe("recover", {"got": {"torch": 3}, "missing": {"dirt": 2}, "reason": "short"})
        self.assertIn("คบไฟ 3", back)
        self.assertIn("ดิน 2", back)
        self.assertIn(
            "5 นาที", describe("recover", {"got": {}, "missing": {"dirt": 2}, "reason": "too_late"})
        )
        self.assertIn("ไม่มี", describe("recover", {"got": {}, "missing": {}, "reason": "no_death"}))
        self.assertIn("ถึงแล้ว", describe("goto", {"arrived": True, "distance": 1, "reason": "done"}))
        self.assertIn(
            "40", describe("goto", {"arrived": False, "distance": 40, "reason": "too_far"})
        )


class FromTheGame(unittest.TestCase):
    """What the owner really typed on 2026-11-29 and was not understood."""

    def test_coordinates(self):
        spot = ("goto", {"x": -526, "y": 65, "z": 540})
        for text in (
            "-526 65 540",
            "ไป -526 65 540",
            "ไปเก็บ -526 65 540",
            "ไปที่ -526, 65, 540 หน่อย",
            "go to -526 65 540",
        ):
            self.assertEqual(parse(text), spot, text)
        for text in ("-526 65", "อย่าไป -526 65 540", "1 2 3 4"):
            self.assertIsNone(parse(text), text)

    def test_coordinates_are_walked_to(self):
        plugin = FakePlugin({"goto": {"arrived": True, "distance": 0, "reason": "done"}})
        asyncio.run(Session(plugin, None).heard("ไป -526 65 540", False))
        self.assertIn(("goto", {"x": -526, "y": 65, "z": 540}), plugin.calls)

    def test_going_to_fetch_what_was_dropped(self):
        for text in ("ไปเก็บของ", "ไปเก็บของที่ตก", "เก็บของคืน"):
            self.assertEqual(parse(text), ("recover", {}), text)

    def test_bamboo(self):
        self.assertEqual(parse("ขอไผ่ 10"), ("goal", {"item": "bamboo", "count": 10}))
        self.assertEqual(parse("ขอ Bamboo 10"), ("goal", {"item": "bamboo", "count": 10}))
        for text in ("เอา ไผ่มาให้ฉัน", "เอาBambooมาให้ฉัน"):
            self.assertEqual(parse(text), ("give", {"item": "bamboo"}), text)

    def test_a_long_list_is_shortened_so_the_chat_line_keeps_its_end(self):
        lost = {f"item_{n}": n for n in range(1, 15)}
        said = describe("recover", {"got": {}, "missing": lost, "reason": "too_far"})
        self.assertLess(len(said), 200)
        self.assertIn("อีก 8 อย่าง", said)
        self.assertIn("ไปไม่ถึง", said)

    def test_the_death_message_gives_the_words_to_type(self):
        plugin = FakePlugin()
        asyncio.run(Session(plugin, None).died({"x": -526, "y": 65, "z": 540, "lost": {"dirt": 1}}))
        self.assertIn("ไป -526 65 540", plugin.said()[0])


class Orders(unittest.TestCase):
    def test_coming_in_afresh_is_explained(self):
        plugin = FakePlugin()
        asyncio.run(Session(plugin, None).progress({"do": "rejoin"}))
        self.assertIn("เข้าใหม่", plugin.said()[0])

    def test_a_spot_is_remembered_and_walked_to(self):
        saved = []
        plugin = FakePlugin(
            {
                "mark": {"x": 5, "y": 64, "z": 9},
                "goto": {"arrived": True, "distance": 1, "reason": "done"},
            }
        )
        session = Session(plugin, None, on_places=lambda places: saved.append(dict(places)))
        asyncio.run(session.heard("ตรงนี้เหมือง", False))
        self.assertEqual(saved[-1], {"เหมือง": {"x": 5, "y": 64, "z": 9}})
        asyncio.run(session.heard("ไปเหมือง", False))
        self.assertIn(("goto", {"x": 5, "y": 64, "z": 9}), plugin.calls)

    def test_an_unknown_spot_moves_nothing(self):
        plugin = FakePlugin()
        asyncio.run(Session(plugin, None).heard("ไปฟาร์ม", False))
        self.assertEqual([n for n, _ in plugin.calls], ["say"])
        self.assertIn("ตรงนี้ฟาร์ม", plugin.said()[0])

    def test_home_is_a_spot_too(self):
        plugin = FakePlugin(
            {
                "set_home": {"home": {"x": 1, "y": 2, "z": 3}},
                "goto": {"arrived": True, "distance": 0, "reason": "done"},
            }
        )
        session = Session(plugin, None)
        asyncio.run(session.heard("ตรงนี้บ้าน แล้วกลับบ้าน", False))
        self.assertIn(("goto", {"x": 1, "y": 2, "z": 3}), plugin.calls)
        asyncio.run(session.heard("มีจุดไหนบ้าง", False))
        self.assertIn("บ้าน", plugin.said()[-1])

    def test_a_death_is_told_and_ends_the_list_being_done(self):
        async def run():
            gate = asyncio.Event()

            class Slow(FakePlugin):
                async def call(self, name, **arguments):
                    if name == "come":
                        await gate.wait()
                    return await super().call(name, **arguments)

            plugin = Slow({"come": {"arrived": True, "distance": 1}})
            session = Session(plugin, None)
            first = asyncio.create_task(session.heard("มาหา แล้วตามมา", False))
            await asyncio.sleep(0.01)
            await session.died({"x": 1, "y": 2, "z": 3, "lost": {"torch": 2}})
            gate.set()
            await first
            return plugin

        plugin = asyncio.run(run())
        self.assertNotIn("follow", [n for n, _ in plugin.calls])
        told = " ".join(plugin.said())
        self.assertIn("1 2 3", told)
        self.assertIn("คบไฟ 2", told)


class Page(MinecraftCase):
    def test_spots_are_saved_and_a_death_shows(self):
        plugin = self.connect()
        plugin.results = {"mark": {"x": 7, "y": 64, "z": -2}}
        plugin.game("owner_chat", message="ตรงนี้เหมือง", stopped=False)
        until(lambda: self.store.preference("minecraft_places", ""))
        self.assertEqual(
            json.loads(self.store.preference("minecraft_places"))["เหมือง"],
            {"x": 7, "y": 64, "z": -2},
        )
        plugin.game("death", x=1, y=2, z=3, lost={"dirt": 5})
        until(lambda: "1 2 3" in self.shown())
        plugin.game("recovered", got={"dirt": 5}, missing={}, reason="done")
        until(lambda: "ดิน 5" in self.shown())
        self.page.leave_button.click()
        until(lambda: self.page.worker is None)
        again = self.connect()
        again.results = {"goto": {"arrived": True, "distance": 0, "reason": "done"}}
        again.game("owner_chat", message="ไปเหมือง", stopped=False)
        until(lambda: ("goto", {"x": 7, "y": 64, "z": -2}) in again.calls)


if __name__ == "__main__":
    unittest.main()
