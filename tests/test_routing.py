import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy import routing
from fairy.routing import Context, route, voice_command

QApplication.instance() or QApplication([])


def where(text, **state):
    return route(text, Context(apps=(), **state))


class PrecedenceTests(unittest.TestCase):
    def test_what_each_kind_of_sentence_is_for(self):
        table = (
            ("เปิดกล้อง", {}, "camera", "open"),
            ("ปิดกล้อง", {}, "camera", "close"),
            ("ตอนนี้ชูกี่นิ้ว", {}, "camera", "fingers"),
            ("ตอนนี้ถืออะไรอยู่", {}, "camera", "describe"),
            ("เห็นวัตถุอะไรบ้าง ในกล้อง", {}, "camera", "objects"),
            ("เห็นหน้าฉันไหม", {"camera_live": True}, "camera", "face"),
            ("โค้ด: แก้บั๊กในไฟล์นี้", {"coding": True}, "coding", ""),
            ("จำไว้ว่าฉันชอบกาแฟ", {}, "memory", ""),
            ("สร้างสไลด์เรื่องการออม", {}, "deck", ""),
            ("แปลหน้านี้เป็นไทย", {}, "translate", ""),
            ("ข้อความนี้หมายความว่าอะไร", {}, "screen_look", ""),
            ("ปิดหน้าต่างนี้", {}, "desktop", "agent"),
            ("เปิดยูทูปแล้วค้นหาเพลงเศร้า", {}, "desktop", "website"),
            ("ถ่ายรูปหน้าจอ", {}, "desktop", "screenshot"),
            ("แคปหน้าจอ", {}, "desktop", "screenshot"),
            ("ราคา RTX 5090 ล่าสุด", {}, "research", "search"),
            ("สวัสดี", {}, "chat", ""),
            ("วันนี้เหนื่อยจังเลย", {}, "chat", ""),
            # Sounds a little like "play something": the model decides, and Fairy says so.
            ("เล่าเรื่องตลกให้ฟังหน่อย", {}, "desktop", "maybe"),
        )
        for text, state, kind, detail in table:
            with self.subTest(text):
                result = where(text, **state)
                self.assertEqual((result.kind, result.detail), (kind, detail))
                self.assertTrue(result.reason)

    def test_a_doubtful_one_says_the_model_will_decide(self):
        self.assertIn("ให้โมเดลตัดสิน", where("เล่าเรื่องตลกให้ฟังหน่อย").reason)

    def test_the_camera_wins_over_a_command_for_the_pc_and_the_other_tools_are_listed(self):
        result = where("เปิดกล้องแล้วชูกี่นิ้ว")
        self.assertEqual((result.kind, result.detail), ("camera", "fingers"))
        self.assertIn("desktop", result.also)
        self.assertIn("กล้อง", result.explain())
        self.assertIn("ควบคุมหน้าจอ", result.explain())

    def test_a_doubtful_control_guess_gives_way_to_a_web_search_for_facts(self):
        result = where("ค้นหาราคาทองวันนี้")
        self.assertEqual((result.kind, result.detail), ("research", "search"))
        self.assertIn("desktop", result.also)

    def test_a_clear_command_still_wins_over_the_web(self):
        result = where("ค้นหา lofi ใน youtube")
        self.assertEqual(result.kind, "desktop")

    def test_a_question_about_the_camera_that_needs_it_open_waits_until_it_is(self):
        self.assertNotEqual(where("นี่คืออะไร").kind, "camera")
        self.assertEqual(where("นี่คืออะไร", camera_live=True).kind, "camera")

    def test_a_short_follow_up_goes_to_screen_control_only_after_a_screen_job(self):
        self.assertEqual(where("ทำต่อเลย", after_screen_task=True).kind, "desktop")
        self.assertEqual(where("ทำต่อเลย").kind, "chat")

    def test_a_forced_command_or_attachments_skip_the_word_checks(self):
        self.assertEqual(
            where("เปิดกล้อง", attachments=True).kind, "desktop"
        )  # Words about files, not the camera
        self.assertEqual(where("เปิดกล้อง", forced=True).kind, "chat")

    def test_without_screen_control_a_doubtful_request_is_just_chat(self):
        with patch.object(routing, "desktop_command") as plan:
            plan.return_value = type("P", (), {"action": "maybe"})()
            self.assertEqual(where("อยากดูคลิปแมว", screen_control_on=False).kind, "chat")
            self.assertEqual(where("อยากดูคลิปแมว", screen_control_on=True).kind, "desktop")

    def test_the_web_is_not_used_when_offline_and_everyday_talk_never_is(self):
        self.assertEqual(where("ราคา RTX 5090 ล่าสุด", web_mode="offline").kind, "chat")
        self.assertEqual(where("วันนี้เหนื่อยจังเลย").kind, "chat")

    def test_a_slip_in_the_verb_does_not_hide_a_camera_request(self):
        for text in ("เปดกล้อง", "เปิดกล้อง ", "  ปิดกล้อง"):
            with self.subTest(text):
                self.assertIsNotNone(routing.camera_intent(text))
        self.assertIsNone(routing.camera_intent("เปิดเพลง"))

    def test_every_route_has_a_thai_explanation(self):
        for kind in routing.KINDS:
            self.assertIn("ส่งไปที่", routing.Route(kind, "เหตุผล").explain())


class VoiceCommandTests(unittest.TestCase):
    def test_words_that_end_the_conversation_or_stop_the_talking(self):
        for text in (
            "พอแล้ว",
            "แค่นี้แหละค่ะ",
            "ไม่มีอะไรแล้วครับ",
            "เสร็จแล้ว",
            "โอเค พอแล้วนะ",
            "that's all",
            "never mind",
            "หยุดฟัง",
        ):
            with self.subTest(text):
                self.assertEqual(voice_command(text), "end")
        for text in ("หยุดพูด", "เงียบ", "หยุดอ่านค่ะ", "stop talking"):
            with self.subTest(text):
                self.assertEqual(voice_command(text), "stop")

    def test_the_same_words_inside_a_real_request_are_not_commands(self):
        for text in (
            "เสร็จแล้วช่วยเปิดไฟล์ให้หน่อย",
            "ขอบคุณ",
            "พอแล้วหรือยังที่ต้องจ่าย",
            "แค่นี้ไม่พอ ต้องเพิ่มอีก",
            "เปิดเพลง",
            "ช่วยอธิบายว่าทำไมเสร็จแล้วถึงไม่ได้",
            "",
        ):
            with self.subTest(text):
                self.assertEqual(voice_command(text), "")
        self.assertEqual(voice_command("พอแล้ว " + "ก" * 60), "")


class BusyCommandTests(unittest.TestCase):
    def test_commands_while_working(self):
        cases = {
            "stop": ("หยุด", "หยุดก่อน", "หยุดทำงาน", "หยุดได้แล้วครับ", "ยกเลิก", "stop", "cancel"),
            "status": (
                "ถึงไหนแล้ว",
                "ถึง ไหน แล้ว",
                "ทำถึงไหนแล้วคะ",
                "เสร็จหรือยัง",
                "เสร็จยัง",
                "ทำอะไรอยู่",
                "สถานะ",
                "status",
            ),
            "pause": ("พักก่อน", "หยุดชั่วคราว", "รอก่อน", "pause"),
            "resume": ("ทำต่อ", "ทำต่อเลย", "ต่อได้เลย", "resume", "continue"),
            "quiet": ("หยุดพูด", "เงียบ"),
            "end": ("พอแล้ว", "หยุดฟัง"),
            "": ("อย่าเพิ่งหยุด", "หยุดเพลงให้หน่อย", "เปิดเพลง", "", "หยุด" + "ก" * 60),
        }
        cases["stop"] += (
            "หยุด หยุด",
            "หยุดๆ",
            "หยุด ๆ ๆ",
            "หยุดเดี๋ยวนี้",
            "stop stop",
            "stop now",
            "stop it",
        )
        for expected, texts in cases.items():
            for text in texts:
                with self.subTest(text):
                    self.assertEqual(routing.busy_command(text), expected)


class WindowTests(unittest.TestCase):
    def test_the_window_records_where_the_message_went(self):
        from tests.test_camera_questions import WindowCase

        class Case(WindowCase):
            def runTest(self):
                self.ask("ตอนนี้ชูกี่นิ้ว")
                assert self.window.last_route.kind == "camera", self.window.last_route

        case = Case()
        Case.setUpClass()
        case.setUp()
        try:
            case.runTest()
        finally:
            case.doCleanups()


if __name__ == "__main__":
    unittest.main()
