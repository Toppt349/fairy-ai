import unittest
from types import SimpleNamespace

from fairy.agent import THAI_UI_MAP, Element
from fairy.freefall import drive, steps


def kinds(goal):
    return [(s.kind, s.target or s.value) for s in steps.split(goal)]


def marks(*items):
    return {n: Element(0, 0, role, name, focused=focused) for n, (role, name, focused) in enumerate(items, 1)}


class Splitting(unittest.TestCase):
    def test_a_plain_chain_becomes_one_step_each(self):
        self.assertEqual(kinds("กดค้นหา แล้วพิมพ์ กาแฟ แล้วกด Enter"),
                         [("click", "ค้นหา"), ("type", "กาแฟ"), ("press", "return")])
        self.assertEqual(kinds("เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์")[1], ("type", "สวัสดีมาสเตอร์"))
        self.assertEqual(kinds("click Search, type coffee and press enter"),
                         [("click", "Search"), ("type", "coffee"), ("press", "return")])

    def test_an_open_place_or_a_missing_joining_word_still_splits(self):
        chain = [("click", "ค้นหา"), ("type", "lofi hip hop"), ("press", "return"), ("click", "วิดีโอแรก")]
        said = 'กดค้นหา แล้วพิมพ์ "lofi hip hop" แล้วกด Enter แล้วกดวิดีโอแรก'
        self.assertEqual(kinds("เปิด YouTube ค้างไว้: " + said), chain)
        self.assertEqual(kinds("ใน YouTube " + said), chain)
        self.assertEqual([k for k, _ in kinds("เปิด Settings กด System")], ["open", "click"])

    def test_playing_something_is_never_counted_as_one_click(self):
        self.assertEqual(steps.split("เปิด Spotify กดเล่นเพลย์ลิสที่ถูกใจ"), [])
        self.assertEqual(kinds("กดค้นหา แล้วกดเล่น"), [("click", "ค้นหา"), ("click", "เล่น")])

    def test_quoted_text_is_never_cut(self):
        plan = steps.split('กดช่องค้นหา แล้วพิมพ์ "ทำเสร็จแล้วกดส่ง และพัก"')
        self.assertEqual((len(plan), plan[1].value), (2, "ทำเสร็จแล้วกดส่ง และพัก"))

    def test_anything_else_stays_one_goal(self):
        for goal in ("กดบันทึก", "กดบันทึกและปิด", "หาไฟล์ล่าสุดแล้วกดลบ", "กดตั้งค่าแล้วเปิดโหมดมืด", "เลื่อนลงแล้วกดถัดไป", ""):
            self.assertEqual(steps.split(goal), [], goal)

    def test_one_control_or_key_named_exactly_needs_no_model(self):
        page = marks(("button", "Full screen (f)", False), ("hyperlink", "Cats 2 by Ann 5 minutes", False), ("button", "Full page", False))
        for goal, line in (("กด “Full screen”", "click E1"), ("คลิก \"cats 2\"", "click E2"), ("กดคีย์ f", "press f"), ("กด “Full”", None),
                           ("กด “Cats 2 | Ann”", "click E2"), ("กด “Dogs | Cats 2”", None)):  # The channel said with the title
            self.assertEqual(steps.direct(steps.split(goal)[0], page), line, goal)
        self.assertEqual(kinds("เปิด Spotify แล้วกด “Liked Songs”")[1], ("click", "liked songs"))

    def test_the_word_link_is_no_part_of_the_name(self):
        for goal in ("กดลิงก์ ข่าววันนี้", "กดลิงก์ข่าววันนี้", "คลิกลิงค์ ข่าววันนี้", "กดที่ลิ้งก์ ข่าววันนี้", "กดลิ้งค์ข่าววันนี้หน่อย",
                     "กดเข้าไปที่ลิงก์ ข่าววันนี้", "กดลิงก์ที่ชื่อ ข่าววันนี้", "กดลิงก์ที่เขียนว่า “ข่าววันนี้”", "เปิดลิงก์ ข่าววันนี้",
                     "click the link ข่าววันนี้", "click on the ข่าววันนี้ link", "open the link ข่าววันนี้"):
            step = steps.parse(goal)
            self.assertEqual((step.kind, step.target), ("click", "ข่าววันนี้"), goal)
        # Names that hold such a word, a program, and an address stay what they were
        for goal, kind, target in (("กดลิงกอริลลา", "click", "ลิงกอริลลา"), ("click the Link button", "click", "Link"),
                                   ("กดช่องชื่อผู้ใช้", "click", "ชื่อผู้ใช้"), ("กดปุ่มเข้าสู่ระบบ", "click", "เข้าสู่ระบบ"),
                                   ("open Link to Windows", "open", ""), ("เปิดลิงก์ https://example.com/news", "open", "")):
            step = steps.parse(goal)
            self.assertEqual((step.kind, step.target), (kind, target), goal)
        self.assertEqual(kinds("เปิด Chrome แล้วเปิดลิงก์ ข่าววันนี้")[1], ("click", "ข่าววันนี้"))

    def test_unclear_text_is_left_to_the_model(self):
        for text in ("พิมพ์ชื่อสมชาย", "พิมพ์สวัสดีครับ", "พิมพ์ hello world", "พิมพ์อีเมลของฉัน"):
            self.assertEqual(steps.parse(text).value, "", text)
        self.assertEqual(steps.parse('พิมพ์ "สวัสดีครับ"').value, "สวัสดีครับ")
        self.assertEqual(steps.parse("พิมพ์ชื่อ สมชาย ในช่องชื่อ").value, "สมชาย")
        self.assertEqual(steps.parse("กด ctrl+s").value, "")


class ByLabel(unittest.TestCase):
    def test_a_name_may_go_on_after_what_was_said(self):
        """YouTube calls it "1440p60 HD", so "กด “1440p”" found nothing and full screen was pressed."""
        for label, name in (("1440p60 hd", "1440p"), ("mute (m)", "mute"), ("save…", "save"), ("save as", "save")):
            self.assertTrue(steps.begins(label, name), label)
        for label, name in (("page 10", "page 1"), ("saved", "save"), ("บันทึกเป็น", "บันทึก"), ("save", "save"), ("เปิดเสียง", "เปิด")):
            self.assertFalse(steps.begins(label, name), label)
        marks = {n: Element(0, 0, "radio button", name) for n, name in enumerate(("2160p60 4K", "1440p60 HD", "144p", "Auto"), 1)}
        self.assertEqual(steps.direct(steps.split("กด “1440p”")[0], marks), "click E2")
        self.assertEqual(steps.direct(steps.split("กด “144p”")[0], marks), "click E3")

    def test_a_letter_of_the_keyboard_is_pressed(self):
        """"กดตัว K เพื่อเล่นคลิปวิดีโอ" opened a PowerPoint file."""
        for goal, key in (("กดตัว K เพื่อเล่นคลิปวิดีโอ YouTube ที่กำลังเปิดตอนนี้อยู่", "k"), ("กดคีย์ f เพื่อเต็มจอ", "f"), ("กดตัวอักษร m", "m")):
            self.assertEqual([(s.kind, s.value) for s in steps.split(goal)], [("press", key)], goal)
        for goal in ("กดตัว X", "กดตัว O", "กดตัวหนา", "กดตัว Kill"):
            self.assertEqual([s for s in steps.split(goal) if s.kind == "press"], [], goal)


class ByPlace(unittest.TestCase):
    def test_a_video_asked_for_by_its_place_in_the_list(self):
        for goal, number in (
            ("กดเล่นคลิปวิดีโอที่สอง", 2), ("กดเล่นคลิปวิดีโอที่สองใน YouTube.", 2), ("กดเล่นคลิปวิดีโอที่สาม", 3), ("เลือกวิดีโอแรก", 1),
            ("เปิดคลิปที่ 4 ในหน้า YouTube", 4), ("กดวิดีโอที่สองให้หน่อยครับ", 2), ("play the third video", 3), ("open video 3", 3),
            ("click the 2nd clip on the page", 2),
            # No place in the list, or more is said than the place
            ("กดเล่นคลิปวิดีโอหน้าแรกของ YouTube", 0), ("กดคลิปที่ 10 นาที", 0), ("เปิดวิดีโอสองอัน", 0), ("กดปุ่มที่สอง", 0),
            ("กดเล่นคลิปวิดีโอที่สองที่เขียนว่าทนาย", 0), ("กดวิดีโอสุดท้าย", 0), ("กดบันทึก", 0),
        ):
            self.assertEqual(steps.video_number(goal), number, goal)

    def test_words_that_only_say_now_are_no_part_of_a_name(self):
        page = marks(("button", "Pause", False), ("button", "Song", False), ("button", "Page", False), ("button", "Save", False))
        words = {**THAI_UI_MAP, "หน้า": ("page",)}
        for goal, wanted in (("กดหยุดเพลงก่อน", 1), ("กดหยุดเพลงเลย", 1), ("กดหยุดเพลงนี้ก่อน.", 1), ("กดบันทึกก่อน", 4),
                             ("กดเพลงก่อน", None), ("กดหน้าก่อน", None)):  # The song and the page before
            self.assertEqual(steps.translated(goal, page, words), wanted, goal)


class Direct(unittest.TestCase):
    def test_a_control_with_the_very_name_is_clicked_without_a_model(self):
        screen = marks(("button", "เมนู 3", False), ("edit", "ค้นหา", False), ("button", "บันทึก", False))
        self.assertEqual(steps.direct(steps.parse("กดบันทึก"), screen), "click E3")
        self.assertEqual(steps.direct(steps.parse("กดเมนู 3"), screen), "click E1")
        self.assertEqual(steps.direct(steps.parse("กดที่ช่องค้นหาหน่อย"), screen), "click E2")

    def test_two_with_the_same_name_or_none_ask_the_model(self):
        self.assertIsNone(steps.direct(steps.parse("กดแก้ไข"), marks(("button", "แก้ไข", False), ("button", "แก้ไข", False))))
        self.assertIsNone(steps.direct(steps.parse("กดแก้ไข"), marks(("button", "แก้ไขทั้งหมด", False))))

    def test_the_box_is_meant_when_text_comes_next(self):
        screen = marks(("combo box", "ค้นหา", False), ("button", "ค้นหา", False))
        self.assertIsNone(steps.direct(steps.parse("กดค้นหา"), screen))
        self.assertEqual(steps.direct(steps.parse("กดค้นหา"), screen, True), "click E1")

    def test_text_needs_a_focused_box(self):
        step = steps.parse("พิมพ์ กาแฟ")
        self.assertIsNone(steps.direct(step, marks(("edit", "ค้นหา", False))))
        self.assertIsNone(steps.direct(step, marks(("button", "ค้นหา", True))))
        self.assertEqual(steps.direct(step, marks(("edit", "ค้นหา", True))), 'type "กาแฟ"')
        named = steps.parse("พิมพ์ กาแฟ ในช่องค้นหา")
        self.assertEqual(steps.direct(named, marks(("edit", "ค้นหา", False))), "click E1")
        self.assertEqual(steps.direct(named, marks(("edit", "ค้นหา", True))), 'type "กาแฟ"')


class WrittenBySmallModel(unittest.TestCase):
    """The small text model reads the request; Fairy follows only what the user said."""

    def test_only_a_request_with_unread_steps_is_given_to_it(self):
        for goal in ("ไปหน้าประวัติแล้วเปิดคลิปแรก", "กด Settings แล้วกด Appearance แล้วเลือก Dark", "กดค้นหา พิมพ์คำว่า แมว แล้วกด enter"):
            self.assertTrue(steps.unread(goal, steps.split(goal)), goal)
        for goal in ("กดปุ่ม OK", "กด “A” แล้วกด “B”", "เปิด Notepad แล้วพิมพ์สวัสดี", "เลื่อนลงแล้วกดแสดงเพิ่มเติม", "ปิดเสียงแล้วเปิดเต็มจอ",
                     "ลบไฟล์แล้วกดยืนยัน", "ถ้ามีโฆษณาแล้วกดข้าม", "เปิด Chrome แล้วเข้าเว็บพันทิป", "เข้า example.com แล้วกดล็อกอิน"):
            self.assertFalse(steps.unread(goal, steps.split(goal)), goal)

    def test_its_lines_become_steps(self):
        found, whole = steps.written("ช่วยเข้า YouTube แล้วค้นหาเพลงลูกทุ่งให้หน่อย",
                                     ["เปิด YouTube", "กด “ค้นหา”", "พิมพ์ “เพลงลูกทุ่ง”", "กด enter"])
        self.assertEqual([(s.kind, s.target or s.value) for s in found],
                         [("open", "YouTube"), ("click", "ค้นหา"), ("type", "เพลงลูกทุ่ง"), ("press", "return")])
        self.assertTrue(whole)

    def test_a_part_it_left_out_is_noticed(self):
        found, whole = steps.written("เข้าเมนู ไปที่ระบบ แล้วเปิดโหมดกลางคืน", ["กด “เมนู”", "กด “ระบบ”"])
        self.assertEqual((len(found), whole), (2, False))  # The model checks the result then

    def test_words_the_user_did_not_say_are_never_followed(self):
        for goal, lines in (
            ("กดแชทแล้วพิมพ์ว่าไปก่อนนะ", ["กด “แชท”", "พิมพ์ “ไปก่อนนะ”", "กด enter"]),  # Nobody asked to send it
            ("กดแชทแล้วพิมพ์ว่ากำลังค้นหาอยู่", ["กด “แชท”", "พิมพ์ “กำลังค้นหาอยู่”", "กด enter"]),
            ("กดแชทแล้วพิมพ์ว่าไปก่อนนะ", ["กด “แชท”", "พิมพ์ “ไปก่อนนะ”", "กด “ส่งข้อความ”"]),
            ("ไปหน้าหลัก แล้วเข้าโปรไฟล์", ["กด “หน้าหลัก”", "กด “ลบบัญชี”"]),
            ("คัดลอกทั้งหมดแล้ววางใน Notepad", ["กด “คัดลอกทั้งหมด”", "เปิด Notepad", "กด “วาง”"]),
            ("ไปหน้าหลัก แล้วเข้าโปรไฟล์", ["กด “โปรไฟล์”", "กด “หน้าหลัก”"]),  # Another order
            ("ไปหน้าหลัก แล้วเข้าโปรไฟล์", ["no"]), ("ไปหน้าหลัก แล้วเข้าโปรไฟล์", []),
        ):
            self.assertEqual(steps.written(goal, lines), ([], False), lines)



class Unreachable(unittest.TestCase):
    def test_a_control_that_cannot_be_pressed_is_not_chosen_for_ever(self):
        planner = SimpleNamespace(covered=set(), missed=set())
        clip = SimpleNamespace(role="hyperlink", name="Clip", bounds=(0, 0, 9, 9))
        drive.Planner.not_pressed(planner, clip)
        self.assertFalse(planner.covered)  # The page may just have moved
        drive.Planner.not_pressed(planner, clip)
        self.assertEqual(planner.covered, {("hyperlink", "Clip", (0, 0, 9, 9))})


if __name__ == "__main__":
    unittest.main()
