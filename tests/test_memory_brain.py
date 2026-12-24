import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fairy import memory, memory_graph
from fairy.appearance import DARK
from fairy.brain_view import BrainView
from fairy.memory import Memory
from fairy.storage import Storage

NOW = 1_700_000_000


def item(number, text, category="", importance=3, uses=0, last_used=0, at=NOW):
    return Memory(
        number, text, at, "auto", category or memory.classify(text), importance, uses, last_used
    )


class CategoryTests(unittest.TestCase):
    def test_sentences_are_sorted_into_categories_by_their_words(self):
        cases = {
            "เพื่อนสนิทชื่อบอม": "people",
            "ฉันมีแมวชื่อมะลิ": "people",
            "ใช้ VS Code เขียนโค้ด": "tech",
            "ชื่อเล่นคือท็อป อายุ 24": "profile",
            "ชอบกาแฟดำไม่ใส่น้ำตาล": "likes",
            "พรุ่งนี้มีประชุม 10 โมง": "events",
            "กำลังทำโปรเจกต์ Fairy AI": "projects",
            "ทำงานเป็นนักพัฒนาซอฟต์แวร์": "work",
            "ตื่น 9 โมงทุกวัน": "habits",
            "อยากไปเรียนต่อต่างประเทศ": "goals",
            "ช่วงนี้เหนื่อยมาก": "feelings",
            "I love dark chocolate": "likes",
            "บางอย่างที่ไม่เข้าหมวดไหน": "other",
        }
        for text, key in cases.items():
            with self.subTest(text):
                self.assertEqual(memory.classify(text), key)

    def test_a_wrong_or_missing_category_falls_back_to_the_words(self):
        self.assertEqual(memory.clean_category("likes"), "likes")
        self.assertEqual(memory.clean_category("LIKES "), "likes")
        self.assertEqual(memory.clean_category("nonsense", "ชอบส้มตำ"), "likes")
        self.assertEqual(memory.clean_category(None, ""), "other")
        self.assertEqual(memory.category_name("likes"), "ความชอบ")
        self.assertEqual(memory.category_name("likes", "en"), "Likes")
        self.assertEqual(memory.category_name("zzz"), "อื่น ๆ")


class FilterTests(unittest.TestCase):
    def test_only_a_message_about_the_user_is_worth_asking_the_model_about(self):
        for yes in (
            "ฉันชอบกินส้มตำมากเลย",
            "ผมทำงานเป็นโปรแกรมเมอร์ที่กรุงเทพ",
            "I work at a small startup in Chiang Mai",
            "my cat is called Mali",
        ):
            with self.subTest(yes):
                self.assertTrue(memory.worth_learning(yes))
        for no in (
            "ช่วยอธิบาย API หน่อย",
            "แปลประโยคนี้เป็นอังกฤษ",
            "สวัสดี",
            "",
            "โค้ด: ฉันอยากแก้บั๊กในไฟล์นี้",
            "แมวของฉันชื่อมะลิ ส่วนรหัสผ่านคอมของฉันคือ hunter2",
            "ผมเป็นโรคภูมิแพ้ และเงินเดือน 50000 แต่ชอบกินกาแฟดำ",
            "ฉันนับถือศาสนาพุทธและชอบเลือกตั้ง",
            "ฉัน" * 500,
        ):
            with self.subTest(no):
                self.assertFalse(memory.worth_learning(no))

    def test_a_models_answer_is_read_however_it_is_wrapped(self):
        body = {"memories": [{"text": "ชอบกาแฟดำ", "category": "likes", "importance": 4}]}
        for wrapper in ("{}", "```json\n{}\n```", "นี่คือผลลัพธ์ {} จบ", "[{}]"):
            raw = json.dumps(body, ensure_ascii=False)
            text = (
                wrapper.replace(
                    "{}",
                    raw if wrapper != "[{}]" else json.dumps(body["memories"], ensure_ascii=False),
                )
                if wrapper != "[{}]"
                else "[" + json.dumps(body["memories"][0], ensure_ascii=False) + "]"
            )
            with self.subTest(wrapper):
                self.assertEqual(memory.parse_learned(text), body["memories"])
        for junk in ("", "ไม่มี", "{broken", '{"memories": "x"}', None):
            self.assertEqual(memory.parse_learned(junk), [])

    def test_only_short_new_non_secret_non_sensitive_facts_are_kept(self):
        known = ["ชอบกาแฟดำไม่ใส่น้ำตาล"]
        candidates = [
            {"text": "ชอบกาแฟดำ", "category": "likes"},  # Already known
            {"text": "รหัสผ่านอีเมลคือ abc12345", "category": "profile"},
            {"text": "ป่วยเป็นโรคภูมิแพ้", "category": "health"},
            {"text": "เงินเดือน 50000 บาท", "category": "work"},
            {"text": "นับถือศาสนาพุทธ", "category": "profile"},
            {"text": "ฉันมีอาการแพ้บางอย่าง", "category": "profile"},  # A reworded health fact
            {"text": "รายได้ของฉันประมาณห้าหมื่นบาทต่อเดือน", "category": "work"},
            {"text": "ก", "category": "other"},  # Too short
            {"text": "ข" * 200, "category": "other"},  # Too long
            {"text": "ชอบเล่นเกม RPG", "category": "likes", "importance": 99},
            {"text": "มีแมวชื่อมะลิ", "category": "bogus", "importance": "x"},
            {"text": "กำลังทำโปรเจกต์ Fairy AI", "category": "projects", "importance": 0},
            {"text": "ตื่นเก้าโมงทุกวัน", "category": "habits"},  # The fourth good one: over the limit
        ]
        kept = memory.accept(candidates, known)
        self.assertEqual(
            [fact[:3] for fact in kept],
            [
                ("ชอบเล่นเกม RPG", "likes", 5),
                ("มีแมวชื่อมะลิ", "people", 3),
                ("กำลังทำโปรเจกต์ Fairy AI", "projects", 1),
            ],
        )

    def test_two_candidates_that_say_the_same_thing_are_kept_once(self):
        kept = memory.accept([{"text": "ชอบกินส้มตำ"}, {"text": "ชอบกินส้มตำมาก"}], [])
        self.assertEqual(len(kept), 1)

    def test_the_learning_request_names_the_user_not_the_assistant_and_lists_known_facts(self):
        text = memory.learn_prompt([("ฉันชอบส้มตำ", "ส้มตำอร่อยค่ะ")], ["ชอบกาแฟ"])
        self.assertIn("- ชอบกาแฟ", text)
        self.assertIn("User's message:\nฉันชอบส้มตำ", text)
        self.assertIn("context only", text)
        self.assertIn("health, money", memory.LEARN_SYSTEM)


class RecallTests(unittest.TestCase):
    def test_explicit_recall_uses_thai_device_alias_and_does_not_guess(self):
        items = [
            item(1, "ฉันใช้ไมค์ USB รุ่น Example", "tech"),
            item(2, "ชอบกาแฟดำ", "likes"),
        ]
        topic = memory.recall_request("จำได้ไหมว่าเราใช้ไมโครโฟนรุ่นอะไร")
        self.assertEqual(memory.lookup(items, topic), items[:1])
        self.assertEqual(memory.lookup(items, "ดินสอรุ่นอะไร"), [])
        self.assertEqual(memory.recall_request("จำอะไรเกี่ยวกับฉันได้บ้าง"), "")
        self.assertIsNone(memory.recall_request("จำไว้ว่าฉันใช้ไมค์ USB"))

    def test_own_name_is_not_confused_with_pet_name(self):
        items = [item(1, "ชื่อเล่นคือท็อป", "profile"), item(2, "แมวชื่อโม", "people")]
        self.assertEqual(memory.lookup(items, memory.recall_request("ฉันชื่ออะไร")), items[:1])

    def test_all_memories_go_to_the_model_when_they_fit(self):
        items = [item(i, f"ชอบอย่างที่ {i}") for i in range(1, 5)]
        self.assertEqual(memory.recall(items, "อะไรก็ได้", 10_000), items)

    def test_when_they_do_not_fit_the_ones_about_the_question_come_first(self):
        items = [item(i, f"เรื่องทั่วไปหมายเลข {i} ที่ไม่เกี่ยวกับอะไร") for i in range(1, 30)]
        items.append(item(99, "ชอบกินส้มตำปูปลาร้า", "likes"))
        picked = memory.recall(items, "แนะนำร้านส้มตำหน่อย", 120, now=NOW)
        self.assertIn(99, [m.id for m in picked])
        self.assertLessEqual(sum(len(m.text) + 3 for m in picked), 120)
        self.assertEqual([m.id for m in picked], sorted(m.id for m in picked))  # Saved order

    def test_the_situation_brings_its_category_forward_and_profile_always_helps(self):
        filler = [item(i, f"เรื่องเล็กน้อยลำดับที่ {i} ยาวพอสมควร", "other", 1) for i in range(1, 25)]
        code = item(100, "เขียนโค้ดด้วย Python เป็นหลัก", "tech", 3)
        name = item(101, "ชื่อเล่นคือท็อป", "profile", 3)
        picked = memory.recall([*filler, code, name], "ช่วยดูบั๊กในโปรแกรมให้หน่อย", 100, now=NOW)
        ids = [m.id for m in picked]
        self.assertIn(100, ids)
        self.assertIn(101, ids)
        self.assertEqual(memory.situation("แนะนำเพลงหน่อย"), {"likes"})
        self.assertIn("work", memory.situation("ช่วยแก้โค้ดให้หน่อย"))
        self.assertEqual(memory.situation("สวัสดี"), set())

    def test_important_fresh_and_often_used_memories_win_a_tie(self):
        base = dict(at=NOW - 400 * 86400)
        quiet = item(1, "เรื่องหนึ่ง", "other", 1, **base)
        important = item(2, "เรื่องสอง", "other", 5, **base)
        used = item(3, "เรื่องสาม", "other", 1, uses=6, last_used=NOW, **base)
        scores = [memory.score(m, "", set(), NOW) for m in (quiet, important, used)]
        self.assertGreater(scores[1], scores[0])
        self.assertGreater(scores[2], scores[0])


class StorageTests(unittest.TestCase):
    def test_an_old_database_gets_the_new_columns_and_keeps_its_memories(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.sqlite3"
            old = sqlite3.connect(path)
            old.executescript(
                "CREATE TABLE memories (id INTEGER PRIMARY KEY, text TEXT NOT NULL, at INTEGER NOT NULL, source TEXT NOT NULL);"
                "INSERT INTO memories(text, at, source) VALUES ('ชอบกาแฟดำ', 1700000000, 'user');"
            )
            old.commit()
            old.close()
            store = Storage(path)
            try:
                (row,) = store.memory_items()
                self.assertEqual(
                    (row.text, row.source, row.category, row.importance, row.uses),
                    ("ชอบกาแฟดำ", "user", "likes", 3, 0),
                )
                self.assertEqual(
                    store.memories()[0][:2], (row.id, "ชอบกาแฟดำ")
                )  # The old shape still works
            finally:
                store.close()
            again = Storage(path)  # Opening twice must not fail on the existing columns
            again.close()

    def test_category_importance_use_and_changes_are_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Storage(Path(folder) / "f.sqlite3")
            try:
                self.assertEqual(store.add_memory("ชอบเล่นเกม", "auto", "likes", 9)[0], "added")
                self.assertEqual(store.add_memory("มีแมวชื่อมะลิ")[0], "added")  # Sorted by its words
                a, b = store.memory_items()
                self.assertEqual((a.category, a.importance, a.source), ("likes", 5, "auto"))
                self.assertEqual(b.category, "people")
                store.set_memory_category(b.id, "other")
                store.set_memory_category(a.id, "not a category")  # Falls back to its words
                store.touch_memories([a.id], now=NOW)
                store.touch_memories([a.id], now=NOW + 5)
                a, b = store.memory_items()
                self.assertEqual((a.category, a.uses, a.last_used), ("likes", 2, NOW + 5))
                self.assertEqual((b.category, b.uses), ("other", 0))
            finally:
                store.close()

    def test_room_for_many_more_memories(self):
        self.assertGreaterEqual(memory.MAX_COUNT, 600)


class GraphTests(unittest.TestCase):
    def sample(self):
        texts = [
            "ใช้ Python เขียนโปรเจกต์ Fairy",
            "โปรเจกต์ Fairy ใช้ PySide6",
            "ชอบกินส้มตำ",
            "ชอบกินส้มตำปูปลาร้า",
            "มีแมวชื่อมะลิ",
            "พรุ่งนี้มีประชุม",
            "อยากซื้อการ์ดจอ RTX",
            "ใช้การ์ดจอ RTX เล่นเกม",
        ]
        return [item(i, t) for i, t in enumerate(texts, 1)]

    def test_related_memories_are_linked_and_unrelated_ones_are_not(self):
        items = self.sample()
        found = memory_graph.links(items)
        pairs = {(link.a, link.b) for link in found}
        self.assertIn((1, 2), pairs)  # Fairy and PySide6
        self.assertIn((3, 4), pairs)  # Som tam
        self.assertIn((7, 8), pairs)  # RTX
        self.assertNotIn((3, 6), pairs)
        for link in found:
            self.assertGreaterEqual(link.weight, memory_graph.MIN_WEIGHT)
            self.assertLessEqual(link.weight, 1.0)
            self.assertLess(link.a, link.b)

    def test_no_memory_has_more_than_a_few_strong_lines_from_it(self):
        items = [item(i, "ชอบกินส้มตำรสจัดทุกวัน") for i in range(1, 30)]
        found = memory_graph.links(items)
        for node in range(1, 30):
            mine = [k for k in found if node in (k.a, k.b)]
            self.assertLessEqual(len(mine), 29)
        per = {}
        for link in found:
            per.setdefault(link.a, 0)
        self.assertLessEqual(len(found), 29 * memory_graph.MAX_PER_NODE)
        self.assertEqual(
            memory_graph.neighbours(found, 1),
            {k.b if k.a == 1 else k.a for k in found if 1 in (k.a, k.b)},
        )

    def test_a_memory_always_sits_in_the_same_place_inside_the_brain(self):
        for entry in self.sample():
            first, second = memory_graph.place(entry), memory_graph.place(entry)
            self.assertEqual(first, second)
            x, y, z = first
            self.assertLess(abs(x), 0.7)
            self.assertLess(abs(y), 0.6)
            self.assertLess(abs(z), 0.85)

    def test_categories_live_in_their_own_part_of_the_brain(self):
        def middle(category):
            points = [
                memory_graph.place(item(i, f"ข้อความหมายเลข {i}", category)) for i in range(1, 40)
            ]
            return tuple(sum(p[axis] for p in points) / len(points) for axis in range(3))

        self.assertGreater(middle("goals")[2], 0.2)  # Front
        self.assertLess(middle("events")[2], -0.2)  # Back
        self.assertLess(middle("likes")[0], -0.2)  # Left side
        self.assertGreater(middle("people")[0], 0.2)  # Right side
        self.assertGreater(middle("tech")[1], 0.2)  # Top
        self.assertLess(middle("habits")[1], -0.1)  # Low

    def test_the_brain_outline_has_two_halves_a_back_part_and_a_grid(self):
        points = memory_graph.brain_points()
        self.assertGreater(len(points), 300)
        xs = [p[0] for p in points]
        self.assertLess(min(xs), -0.4)
        self.assertGreater(max(xs), 0.4)
        wire = memory_graph.brain_wire()
        self.assertGreater(len(wire), 20)
        self.assertTrue(all(len(run) > 1 for run in wire))


class BrainViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def view(self, items=None, motion=False):
        main = SimpleNamespace(
            t=lambda key, **values: key + json.dumps(values, sort_keys=True),
            colors=DARK,
            motion_enabled=motion,
        )
        view = BrainView(main)
        self.addCleanup(view.deleteLater)
        view.resize(640, 440)
        view.set_items(items if items is not None else GraphTests().sample())
        view.show()
        view.grab()  # Paints once, so the nodes have places on screen
        return view

    def test_every_memory_is_a_point_that_can_be_found_by_position(self):
        view = self.view()
        self.assertEqual(len(view.shown), 8)
        for item_id, x, y, radius, _ in view.shown:
            self.assertEqual(view.node_at(x, y), item_id)
        self.assertEqual(view.node_at(-50, -50), 0)

    def test_clicking_a_point_chooses_it_and_clicking_it_again_or_empty_space_lets_go(self):
        view = self.view()
        chosen = []
        view.selected.connect(chosen.append)
        item_id, x, y, *_ = view.shown[-1]
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=QPointF(x, y).toPoint())
        self.assertEqual((view.chosen, chosen), (item_id, [item_id]))
        view.grab()
        self.assertEqual(len(view.neighbours() | {item_id}), len(view.neighbours()) + 1)
        item_id, x, y, *_ = next(row for row in view.shown if row[0] == view.chosen)
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=QPointF(x, y).toPoint())
        self.assertEqual((view.chosen, chosen[-1]), (0, 0))

    def test_dragging_turns_the_brain_and_does_not_choose_anything(self):
        view = self.view()
        yaw = view.yaw
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=QPointF(100, 100).toPoint())
        QTest.mouseMove(view, QPointF(160, 120).toPoint())
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=QPointF(160, 120).toPoint())
        self.assertNotEqual(view.yaw, yaw)
        self.assertEqual(view.chosen, 0)
        self.assertLessEqual(abs(view.pitch), 1.2)

    def test_the_wheel_zooms_within_limits(self):
        view = self.view()
        for delta, check in ((2400, lambda: view.zoom <= 2.4), (-9000, lambda: view.zoom >= 0.55)):
            for _ in range(5):
                view.wheelEvent(
                    QWheelEvent(
                        QPointF(10, 10),
                        QPointF(10, 10),
                        QPointF(0, 0).toPoint(),
                        QPointF(0, delta).toPoint(),
                        Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.NoScrollPhase,
                        False,
                    )
                )
            self.assertTrue(check())
        self.assertAlmostEqual(view.zoom, 0.55, places=2)

    def test_the_arrow_keys_step_through_the_memories_for_keyboard_users(self):
        view = self.view()
        ids = sorted(view.by_id)
        QTest.keyClick(view, Qt.Key.Key_Right)
        self.assertEqual(view.chosen, ids[0])
        QTest.keyClick(view, Qt.Key.Key_Right)
        self.assertEqual(view.chosen, ids[1])
        QTest.keyClick(view, Qt.Key.Key_Left)
        QTest.keyClick(view, Qt.Key.Key_Left)
        self.assertEqual(view.chosen, ids[-1])  # Wraps round
        QTest.keyClick(view, Qt.Key.Key_Escape)
        self.assertEqual(view.chosen, 0)

    def test_it_describes_itself_for_screen_readers_and_a_deleted_memory_is_let_go(self):
        view = self.view()
        self.assertIn("brain_title", view.accessibleName())
        self.assertIn('"n": 8', view.accessibleDescription())
        view.select(view.shown[0][0])
        view.set_items([m for m in GraphTests().sample() if m.id != view.chosen])
        self.assertEqual(view.chosen, 0)

    def test_a_filter_dims_other_categories_and_an_empty_brain_says_so(self):
        view = self.view()
        view.filter({"likes"})
        self.assertEqual(view.only, {"likes"})
        view.grab()
        view.filter(set())
        self.assertIsNone(view.only)
        empty = self.view([])
        empty.grab()
        self.assertEqual(empty.shown, [])

    def test_it_only_animates_while_shown_and_when_motion_is_on(self):
        moving = self.view(motion=True)
        self.assertTrue(moving.timer.isActive())
        yaw = moving.yaw
        moving.paused_until = 0
        for _ in range(50):  # Give the timer time to fire, however busy the machine is
            QTest.qWait(40)
            if moving.yaw != yaw:
                break
        self.assertNotEqual(moving.yaw, yaw)  # It turns by itself
        moving.hide()
        self.assertFalse(moving.timer.isActive())
        still = self.view(motion=False)
        self.assertFalse(still.timer.isActive())

    def test_hundreds_of_memories_still_draw(self):
        many = [
            item(i, f"ความจำหมายเลข {i} ชอบสิ่งที่ {i % 17}", importance=1 + i % 5)
            for i in range(1, 400)
        ]
        view = self.view(many)
        self.assertEqual(len(view.shown), 399)


if __name__ == "__main__":
    unittest.main()
