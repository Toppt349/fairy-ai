import unittest

from fairy.agent import Element
from fairy.freefall import steps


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
        for goal, line in (("กด “Full screen”", "click E1"), ("คลิก \"cats 2\"", "click E2"), ("กดคีย์ f", "press f"), ("กด “Full”", None)):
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


if __name__ == "__main__":
    unittest.main()
