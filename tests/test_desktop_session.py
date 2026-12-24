"""Regression tests for app-agnostic DesktopSession & natural follow-up command routing."""

import unittest

from fairy import desktop_session


class DesktopSessionTests(unittest.TestCase):
    def test_app_agnostic_followups_thai_and_english(self):
        yes_cases = (
            # 1. Browser / YouTube
            "กดคลิปที่ 3",
            "ช่วยกดคลิปที่ 3 ให้หน่อยสิ",
            "ลองเปิดอันที่ 2 ดูหน่อย",
            "คลิปที่ 1",
            "เปิดอันที่ 4",
            "เอาอันแรก",
            "เปิดแท็บที่ 2",
            "ปิดแท็บนี้",
            "รีเฟรชหน้านี้",
            "กดลิงก์ที่ 2",
            # 2. Editors / Office / Word / Notepad
            "ลบอันนี้แล้วเติมว่าสวัสดี",
            "ลบทั้งหมดแล้วพิมพ์ว่าทดสอบ",
            "เลือกทั้งหมดแล้วลบ",
            "ก๊อปปี้ตรงนี้หน่อย",
            "วางลงตรงนี้เลย",
            "ย้อนกลับการแก้",
            "แก้เป็นรายงานประจำเดือน",
            "เติมต่อท้ายว่า เรียบร้อย",
            "ขึ้นบรรทัดใหม่แล้วพิมพ์ข้อ 2",
            "บันทึกไฟล์นี้",
            # 3. Excel / Sheets
            "กรอก 500 ลงช่องนี้",
            "ลบแถวนี้แล้วพิมพ์ใหม่",
            "เลื่อนไปทางขวา",
            # 4. Media (Spotify / VLC / YouTube)
            "เพลงถัดไปหน่อย",
            "เพลงก่อนหน้า",
            "หยุดคลิป",
            "หยุดเพลง",
            "ปิดเสียง",
            "ขยายเต็มจอ",
            # 5. File Explorer
            "เปิดโฟลเดอร์แรก",
            "เปิดไฟล์ที่ 2",
            "สร้างโฟลเดอร์ใหม่",
            # 6. Dialogs / Settings / Forms
            "กดปุ่มถัดไปเลย",
            "กดตกลง",
            "กดยกเลิก",
            "ปิดป๊อปอัป",
            "ติ๊กถูกช่องนี้ให้หน่อย",
            "เปิดสวิตช์อันนี้",
            "เลือกตัวเลือกที่ 2",
            # 7. Chat apps (navigation only)
            "เปิดแชตแรก",
            "เปิดห้องที่ 2",
            "เลื่อนขึ้นไปอ่านข้างบน",
            # 8. English cross-app
            "click the 3rd one",
            "open #2",
            "first video",
            "delete this and type hello",
            "replace this with updated text",
            "copy this",
            "paste here",
            "undo that",
            "scroll down more",
            "pause video",
            "next song",
            "check this box",
            "close this tab",
            "go back",
        )
        for text in yes_cases:
            self.assertTrue(desktop_session.is_desktop_followup(text), text)
            cmd = desktop_session.followup_command(text, session_active=True)
            self.assertIsNotNone(cmd, text)
            self.assertEqual(cmd.action, "agent")

        no_cases = (
            "สวัสดีครับ",
            "ช่วยอธิบายคลิปนี้ให้หน่อย",
            "ช่วยอธิบายเรื่องควอนตัมให้ฟังหน่อย",
            "วันนี้วันอะไร",
            "ลบไฟล์ถาวรให้หน่อย",
            "ส่งข้อความนี้เลย",
            "โอนเงิน 500 บาท",
            "กดยืนยันการชำระเงิน",
            "",
        )
        for text in no_cases:
            self.assertFalse(desktop_session.is_desktop_followup(text), text)

    def test_followup_requires_active_session_or_copilot_mode(self):
        self.assertIsNone(
            desktop_session.followup_command("กดคลิปที่ 3", session_active=False, copilot_on=False)
        )
        self.assertIsNotNone(
            desktop_session.followup_command("กดคลิปที่ 3", session_active=False, copilot_on=True)
        )
        self.assertIsNotNone(
            desktop_session.followup_command("กดคลิปที่ 3", session_active=True, copilot_on=False)
        )

    def test_session_records_context_note_and_expires_after_ttl(self):
        sess = desktop_session.DesktopSession(ttl_seconds=300.0)
        self.assertFalse(sess.active(now=100.0))
        self.assertEqual(sess.context_note(now=100.0), "")

        sess.record("เปิด YouTube ค้นหาเพลง lofi", "เปิดผลการค้นหาแล้ว", app="YouTube - Chrome", now=100.0)
        self.assertTrue(sess.active(now=250.0))
        note = sess.context_note(now=250.0)
        self.assertIn("YouTube - Chrome", note)
        self.assertIn("lofi", note)
        self.assertIn("do NOT re-open apps", note)

        # After TTL (300s) -> expired
        self.assertFalse(sess.active(now=450.0))
        self.assertEqual(sess.context_note(now=450.0), "")


if __name__ == "__main__":
    unittest.main()
