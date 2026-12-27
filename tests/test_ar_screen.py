import unittest
from dataclasses import replace
from types import SimpleNamespace as NS
from unittest.mock import patch

from fairy import ar_screen as ar
from fairy.ar_screen import Target
from fairy.freefall import picker
from fairy.screen_ask import WindowTarget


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

    def test_a_thai_word_finds_the_english_button_it_means_and_no_other(self):
        page = [
            t("Close", 1800), t("Send feedback", 0, 900), t("Open navigation menu", 0, 100), t("Mute (m)", 200, 900),
            t("Settings", 1500, 400, role="text"), t("Settings", 1500, 900), t("Full screen (f)", 1700, 900), t("Subscribe", 700, 900),
        ]
        wanted = {
            "ปุ่มปิดเสียง": ["Mute (m)"],  # It was Close, because ปิด is in it
            "ส่งข้อความ": [],  # It was Send feedback
            "ปิด": ["Close"], "ตั้งค่า": ["Settings"], "เต็มจอ": ["Full screen (f)"], "ติดตาม": ["Subscribe"],
            "Subscribe ของช่องนี้": ["Subscribe"], "เมนู": ["Open navigation menu"], "the Mute button": ["Mute (m)"],
        }  # fmt: skip
        self.assertEqual({said: [x.name for x in ar.match(said, page)] for said in wanted}, wanted)
        self.assertEqual(ar.match("ตั้งค่า", page)[0].role, "button")  # Not the heading

    def test_a_name_that_only_looks_alike_is_not_circled(self):
        for said, label in (("Save", "Share"), ("1440p", "144p"), ("ปิด", "เปิด"), ("save", "Autosaved"), ("ปุ่มปิดเสียง", "ปิด")):
            self.assertEqual(ar.match(said, [t(label)]), [], (said, label))

    def test_of_two_with_the_same_name_the_closest_to_the_point_comes_first(self):
        far, close = t("Reply", 0, 100), t("Reply", 0, 700)
        self.assertEqual(ar.match("Reply", [far, close], near=(60, 690)), [close, far])

    def test_only_the_word_in_a_line_of_read_text_is_circled(self):
        line = Target(100, 50, 200, 20, "Press Start now later", "text", "ocr")
        found = ar.match("Start", [line])[0]
        self.assertEqual((found.y, found.h), (50, 20))
        self.assertTrue(150 <= found.x <= 165 and 40 <= found.w <= 55, found)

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

    def test_the_window_is_read_in_one_call_where_windows_can(self):
        tree = self.control("win", (0, 0, 900, 600), [self.control("Save", (10, 10, 90, 40))])
        library = NS(ControlFromHandle=lambda handle: self.fail("read control by control"))
        with patch.object(ar._Cached, "read", return_value=tree):
            self.assertEqual([x.name for x in ar.scan_ui(7, library)], ["Save"])

    def test_scan_stops_when_time_is_up(self):
        kids = [self.control(f"b{i}", (0, i * 30, 50, i * 30 + 20)) for i in range(50)]
        library = NS(ControlFromHandle=lambda handle: self.control("w", (0, 0, 9, 9), kids))
        ticks = iter(range(1000))
        found = ar.scan_ui(1, library, clock=lambda: next(ticks) / 10, budget=1.0)
        self.assertLess(len(found), 50)

    def test_what_nobody_can_see_is_left_out(self):
        window, over = (0, 0, 1000, 800), (500, 0, 1000, 800)
        shown, edge, under, whole, outside = (
            t("shown", 100, 100, 80, 30), t("edge", -40, 300, 80, 30), t("under", 700, 100, 80, 30), t("whole", 0, 0, 1000, 790), t("outside", 100, 900, 80, 30),
        )
        seen = ar.on_show([shown, edge, under, whole, outside], window, [over])
        self.assertEqual([(x.name, x.x, x.w) for x in seen], [("shown", 100, 80), ("edge", 0, 40)])

    def look(self, windows, call):
        """windows: {title: (box, targets)}, from the top."""
        names = list(windows)
        with (
            patch.object(ar, "window_box", lambda handle: windows[names[handle]][0]),
            patch.object(ar, "scan_window", lambda handle: windows[names[handle]][1]),
        ):
            return call([WindowTarget(n, 9, name) for n, name in enumerate(names)])

    def test_the_window_that_has_it_is_found_and_a_secret_one_is_not_read(self):
        left, right = (0, 0, 1900, 1000), (1920, 0, 3820, 1000)
        windows = {
            "Notes": (left, [t("File", 10, 10)]),
            "Bank - password": ((1920, 0, 2500, 1000), [t("Mute", 2000, 10)]),
            "Video": (right, [t("Mute", 2010, 900), t("Mute", 3000, 900)]),  # The first is under the bank
        }
        found, read = self.look(windows, lambda targets: ar.find("ปิดเสียง", targets))
        self.assertEqual(([x.x for x in found], [x.name for x in read]), ([3000], ["File"]))
        self.assertEqual(self.look(windows, lambda targets: ar.find("Export", targets))[0], [])

    def test_a_model_that_points_beside_the_button_gets_the_button(self):
        save, share = t("Save", 100, 100, 80, 30), t("Share", 300, 100, 80, 30)
        text = t("Level 4", 600, 600, 90, 20, role="text", source="ocr")
        windows = {"Notes": ((0, 0, 1900, 1000), [save, share])}

        def aim(name, label, point):
            return self.look(windows, lambda targets: ar.aim(name, label, point, targets, lambda words: [text]))

        self.assertEqual(aim("Save", "ปุ่มแชร์", (330, 110)), save)  # Its words count, not its aim
        self.assertEqual(aim("", "ปุ่มบันทึก", (900, 900)), save)
        self.assertEqual(aim("Disk icon", "ตรงนี้", (310, 105)), share)  # No such name: the control it hit
        self.assertEqual(aim("Level 4", "", (900, 900)), replace(text, source="ui"))  # Drawn on the screen, not a control
        self.assertIsNone(aim("Disk icon", "ตรงนี้", (900, 900)))

    def test_the_small_model_is_asked_last_and_only_a_sure_answer_counts(self):
        read, asked = [t("File", 10), t("Story", 50, role="text"), t("Join now", 90)], []

        def closer(answer, lines=None):
            async def pick(model, goal, done, marks, app=""):
                asked.append([m.name for m in marks.values()])
                return answer

            with patch.object(picker, "installed", return_value="gemma"), patch.object(picker, "pick", pick):
                return ar.look_closer("เข้าร่วม", read, lines)[0]

        self.assertEqual(closer((1, 0.9)), [read[2]])
        self.assertEqual(closer((1, 0.5)) + closer(None), [])
        self.assertEqual(asked, [["File", "Join now"]] * 3)
        word = t("เข้าร่วม", 5, source="ocr")
        self.assertEqual(closer((1, 0.9), lambda: [word])[0].name, "เข้าร่วม")
        self.assertEqual(len(asked), 3)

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
