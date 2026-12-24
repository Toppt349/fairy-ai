"""Regression tests for Flowchart & visual plan-table triggers and Quick Tools shortcut."""

import unittest

from fairy import persona


class FlowchartAndPlanTableTests(unittest.TestCase):
    def test_wants_drawing_and_drawing_hint_for_thai_and_english_plans(self):
        for prompt in (
            "ออกแบบแผนตารางงานโปรเจกต์ 4 สัปดาห์",
            "วางแผนงานเปิดร้านกาแฟ",
            "สร้างโรดแมปพัฒนาแอป",
            "create a roadmap for launch",
            "make a plan table for studying",
        ):
            self.assertTrue(persona.wants_drawing(prompt), prompt)
            hint = persona.drawing_hint(prompt)
            self.assertIn("```flow", hint, prompt)
            self.assertIn("ตารางแผนงาน", hint, prompt)

        for flow_only in ("วาดผังงานระบบล็อกอิน", "draw a flowchart for checkout", "วาดโครงสร้างทีม"):
            self.assertTrue(persona.wants_drawing(flow_only), flow_only)
            self.assertIn("```flow", persona.drawing_hint(flow_only), flow_only)

        # Chart still prioritizes chart block
        self.assertIn("```chart", persona.drawing_hint("วาดกราฟยอดขาย"))
        # Ordinary chat stays clean
        self.assertFalse(persona.wants_drawing("สวัสดีครับวันนี้เป็นไงบ้าง"))
        self.assertEqual(persona.drawing_hint("สวัสดีครับ"), "")


if __name__ == "__main__":
    unittest.main()
