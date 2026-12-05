import unittest

from fairy.core import Profile, Provider
from fairy.escalate import target, weak


class Weak(unittest.TestCase):
    def test_reasons(self):
        cases = [
            ("", "complete", 3, 0, True, "empty"),
            ("ขอโทษค่ะ ฉันทำไม่ได้", "complete", 3, 9, True, "refused"),
            ("I'm sorry, but I can't help with that.", "complete", 3, 9, True, "refused"),
            ("ไม่แน่ใจค่ะว่าเรื่องนี้เป็นอย่างไร", "complete", 3, 9, True, "unsure"),
            ("partial", "timeout", 120, 5, True, "timeout"),
            ("เนื้อหายาวมาก...", "length", 30, 4000, True, "too_long_for_local"),
            ("เมืองหลวงของไทยคือกรุงเทพมหานครค่ะ", "complete", 3, 12, True, None),
            ("ไม่แน่ใจ " + "ยาว" * 200, "complete", 3, 600, True, None),  # A long real answer
            ("ขอโทษ", "cancelled", 1, 0, True, None),  # The user stopped it
        ]
        for reply, status, seconds, tokens, local, expected in cases:
            self.assertEqual(weak(reply, status, seconds, tokens, local), expected, reply[:20])


class Target(unittest.TestCase):
    def test_only_another_cloud_profile_with_a_stored_key(self):
        local = Profile(Provider.OLLAMA, "http://127.0.0.1:11434", "small")
        claude = Profile(Provider.CLAUDE, "https://api.anthropic.com/v1", "m")
        openai = Profile(Provider.OPENAI, "https://api.openai.com/v1", "m")
        self.assertIsNone(target([local, claude], local, lambda p: False))  # No key stored
        self.assertIsNone(target([local], local, lambda p: True))  # Nothing in the cloud
        self.assertEqual(target([local, claude, openai], local, lambda p: p is openai), openai)
        self.assertIsNone(target([claude], claude, lambda p: True))  # Never the current one


if __name__ == "__main__":
    unittest.main()
