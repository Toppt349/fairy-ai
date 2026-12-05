import unittest

from fairy import context


class Range:
    def __init__(self, text):
        self.text = text

    def GetText(self, limit):
        return self.text[:limit]


class Control:
    def __init__(self, name="", selection=None, password=False, pid=5):
        self.Name, self.IsPassword, self.ProcessId = name, password, pid
        if selection is not None:
            self.GetTextPattern = lambda: type(
                "T", (), {"GetSelection": lambda s: [Range(x) for x in selection]}
            )()


class Library:
    def __init__(self, front, focused):
        self.front, self.focused = front, focused

    class UIAutomationInitializerInThread:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def GetForegroundControl(self):
        return self.front

    def GetFocusedControl(self):
        return self.focused


class Process:
    def __init__(self, pid):
        self.pid = pid

    def name(self):
        return "chrome.exe"


class Wanted(unittest.TestCase):
    def test_words_that_point_at_the_screen(self):
        for text in (
            "อันนี้แปลว่าอะไร",
            "หน้านี้เกี่ยวกับอะไร",
            "what is this",
            "explain this page",
            "สรุปข้อความที่เลือก",
        ):
            self.assertTrue(context.wanted(text), text)
        for text in ("สวัสดี", "ทำต้มยำกุ้งยังไง", "what is Python", ""):
            self.assertFalse(context.wanted(text), text)


class Active(unittest.TestCase):
    def read(self, front, focused):
        return context.active_window(Library(front, focused), Process)

    def test_title_program_and_selection_are_read_and_cut(self):
        facts = self.read(
            Control("A" * 300 + " - Chrome"), Control(selection=["hello ", "world" * 200])
        )
        self.assertEqual(len(facts.title), context.TITLE_CHARS)
        self.assertEqual(facts.app, "chrome.exe")
        self.assertTrue(facts.selected.startswith("hello world"))
        self.assertLessEqual(len(facts.selected), context.SELECTION_CHARS)

    def test_a_password_a_secret_title_and_fairy_itself_are_never_read(self):
        self.assertIsNone(self.read(Control("Fairy AI"), Control()))
        self.assertIsNone(self.read(Control("Enter your password - Bank"), Control()))
        self.assertIsNone(self.read(Control(""), Control()))
        self.assertIsNone(self.read(None, Control()))
        facts = self.read(Control("Login - Chrome"), Control(selection=["hunter2"], password=True))
        self.assertEqual(facts.selected, "")

    def test_a_failing_library_says_nothing(self):
        class Broken(Library):
            def GetForegroundControl(self):
                raise OSError("com")

        self.assertIsNone(context.active_window(Broken(None, None), Process))

    def test_the_prompt_line_is_empty_without_facts_and_in_the_users_language(self):
        self.assertEqual(context.as_prompt_line(None), "")
        facts = context.Facts("Doc", "word.exe", "abc")
        self.assertIn("ข้อความที่เลือกไว้", context.as_prompt_line(facts, "th"))
        self.assertIn("Selected text", context.as_prompt_line(facts, "en"))


if __name__ == "__main__":
    unittest.main()
