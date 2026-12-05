import unittest

from fairy import routines
from fairy.agent import RISKY, SECRET


def risky(text):
    return bool(RISKY.search(text) or SECRET.search(text))


class Keep(unittest.TestCase):
    def test_steps_that_name_their_target_are_kept(self):
        pairs = [
            ({"do": "open_app", "name": "Calculator"}, "Opened Calculator."),
            ({"do": "click", "names": ["หนึ่ง", "สอง"]}, "Clicked 2"),
            ({"do": "key", "keys": "ctrl+l"}, "Pressed"),
            ({"do": "type", "text": "สวัสดี"}, "Typed"),
        ]
        steps = routines.from_log(pairs, risky)
        self.assertEqual([s["do"] for s in steps], ["open_app", "click", "key", "type"])
        self.assertEqual(routines.loads(routines.dumps(steps)), steps)

    def test_a_step_aimed_by_number_or_position_means_nothing_is_saved(self):
        for bad in (
            {"do": "click", "id": 5},
            {"do": "click", "x": 1, "y": 2},
            {"do": "click", "cell": "A1"},
        ):
            self.assertIsNone(
                routines.from_log(
                    [({"do": "open_app", "name": "X"}, "Opened"), (bad, "Clicked")], risky
                )
            )

    def test_failed_steps_secrets_and_risky_words_are_never_stored(self):
        self.assertIsNone(routines.from_log([({"do": "key", "keys": "a"}, "Failed: nope")], risky))
        self.assertIsNone(
            routines.from_log([({"do": "type", "text": "รหัสผ่าน 1234"}, "Typed")], risky)
        )
        self.assertIsNone(
            routines.from_log([({"do": "click", "names": ["Delete all"]}, "Clicked")], risky)
        )
        self.assertIsNone(routines.from_log([], risky))

    def test_a_saved_routine_that_was_tampered_with_is_not_loaded(self):
        self.assertIsNone(routines.loads("not json"))
        self.assertIsNone(routines.loads("[]"))
        self.assertIsNone(routines.loads('[{"do": "click", "id": 3}]'))
        self.assertIsNone(routines.loads('[{"do": "shell", "cmd": "calc"}]'))


class Commands(unittest.TestCase):
    def test_commands(self):
        self.assertEqual(routines.command("บันทึกขั้นตอนเป็น คิดเลข"), ("save", "คิดเลข"))
        self.assertEqual(routines.command("ทำขั้นตอน คิดเลข"), ("run", "คิดเลข"))
        self.assertEqual(routines.command("ลบขั้นตอน คิดเลข"), ("delete", "คิดเลข"))
        self.assertEqual(routines.command("ดูขั้นตอนที่บันทึก"), ("list", ""))
        self.assertIsNone(routines.command("ทำขั้นตอน ../../x; rm"))
        self.assertIsNone(routines.command("เปิดเครื่องคิดเลข"))


if __name__ == "__main__":
    unittest.main()
