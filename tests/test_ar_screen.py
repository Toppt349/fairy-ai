import unittest
from types import SimpleNamespace as NS

from fairy import ar_screen as ar
from fairy.ar_screen import Target


def t(name, x=0, y=0, w=80, h=24, role="button", source="ui"):
    return Target(x, y, w, h, name, role, source)


class CommandTests(unittest.TestCase):
    def test_pointing_words(self):
        self.assertEqual(ar.command("ชี้ปุ่มบันทึก"), ("screen", "ปุ่มบันทึก"))
        self.assertEqual(ar.command("ช่วยชี้ปุ่ม Save ให้หน่อย"), ("screen", "ปุ่ม Save"))
        self.assertEqual(ar.command("หา Settings บนจอ"), ("screen", "Settings"))
        self.assertEqual(ar.command("point to the Save button"), ("screen", "the Save button"))
        self.assertEqual(ar.command("highlight Search"), ("screen", "Search"))

    def test_camera_and_modes(self):
        self.assertEqual(ar.command("ชี้แก้วในกล้อง"), ("camera", "แก้ว"))
        self.assertEqual(ar.command("ชี้ขวดน้ำในห้อง"), ("camera", "ขวดน้ำ"))
        self.assertEqual(ar.command("เปิดมุมมอง AR"), ("view", ""))
        self.assertEqual(ar.command("เลิกชี้"), ("clear", ""))
        self.assertEqual(ar.command("clear highlights"), ("clear", ""))

    def test_ordinary_talk_is_not_a_command(self):
        for text in ("ชี้แจงหน่อย", "ช่วยชี้แนะแนวทาง", "ชี้นำสังคม", "สวัสดี", "ชี้", "", "หาข้อมูลเรื่องแมว"):
            self.assertIsNone(ar.command(text), text)
        self.assertIsNone(ar.command("ชี้ " + "ก" * 200))


class MatchTests(unittest.TestCase):
    def test_exact_beats_contains_and_role_word_helps(self):
        found = ar.match("ปุ่มบันทึก", [t("บันทึกเป็น...", 0), t("บันทึก", 200), t("ยกเลิก", 400)])
        self.assertEqual(found[0].x, 200)

    def test_not_found_is_empty(self):
        self.assertEqual(ar.match("ปุ่มส่งออก", [t("บันทึก"), t("ยกเลิก")]), [])
        self.assertEqual(ar.match("x", []), [])

    def test_near_spelling_and_case(self):
        self.assertEqual(ar.match("SAVE", [t("Save")])[0].name, "Save")
        self.assertTrue(ar.match("setings", [t("Settings")]))

    def test_ui_beats_ocr_and_duplicates_are_dropped(self):
        ui, ocr = t("Save", 10, 10), t("Save", 12, 11, source="ocr")
        found = ar.match("Save", [ocr, ui])
        self.assertEqual(found, [ui])

    def test_limit_and_separate_hits_kept(self):
        many = [t("Open", x * 200) for x in range(5)]
        self.assertEqual(len(ar.match("Open", many, limit=3)), 3)


class ScanTests(unittest.TestCase):
    def control(self, name, box, kids=(), **kw):
        left, top, right, bottom = box
        return NS(
            Name=name,
            BoundingRectangle=NS(left=left, top=top, right=right, bottom=bottom),
            ControlTypeName=kw.get("kind", "ButtonControl"),
            IsOffscreen=kw.get("off", False),
            IsPassword=kw.get("password", False),
            GetChildren=lambda: list(kids),
        )

    def test_scan_skips_password_offscreen_nameless_and_empty(self):
        tree = self.control(
            "win",
            (0, 0, 900, 600),
            [
                self.control("Save", (10, 10, 90, 40)),
                self.control("Password", (10, 50, 200, 80), password=True, kind="EditControl"),
                self.control("Hidden", (10, 90, 90, 120), off=True),
                self.control("", (10, 130, 90, 160)),
                self.control("Flat", (5, 5, 5, 5)),
                self.control(
                    "Panel", (0, 200, 400, 400), [self.control("Inner", (20, 210, 120, 240))]
                ),
            ],
        )
        library = NS(ControlFromHandle=lambda handle: tree)
        names = [x.name for x in ar.scan_ui(7, library)]
        self.assertEqual(names, ["Save", "Panel", "Inner"])

    def test_scan_stops_when_time_is_up(self):
        kids = [self.control(f"b{i}", (0, i * 30, 50, i * 30 + 20)) for i in range(50)]
        library = NS(ControlFromHandle=lambda handle: self.control("w", (0, 0, 9, 9), kids))
        ticks = iter(range(1000))
        found = ar.scan_ui(1, library, clock=lambda: next(ticks) / 10, budget=1.0)
        self.assertLess(len(found), 50)

    def test_to_logical_scales_every_corner(self):
        moved = ar.to_logical([t("a", 100, 50, 200, 100)], lambda x, y: (x / 2, y / 2))
        self.assertEqual((moved[0].x, moved[0].y, moved[0].w, moved[0].h), (50, 25, 100, 50))

    def test_ocr_lines_become_targets(self):
        lines = [
            NS(text="Save", x=10, y=20, width=40, height=10),
            NS(text="  ", x=0, y=0, width=1, height=1),
        ]
        out = ar.ocr_targets(lines, 0.5, (100, 100))
        self.assertEqual([(o.name, o.x, o.y, o.source) for o in out], [("Save", 105, 110, "ocr")])


if __name__ == "__main__":
    unittest.main()
