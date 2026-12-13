import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from fairy import celebrate, holidays
from fairy.storage import Storage


def effects(when, **kwargs):
    return [day.effect for day in holidays.days_on(when, **kwargs)]


class DateTests(unittest.TestCase):
    def test_fixed_moving_and_ordinary_days(self):
        self.assertEqual(effects(date(2026, 12, 25)), ["snow"])
        self.assertEqual(effects(date(2027, 1, 9)), ["balloons"])  # The second Saturday
        self.assertEqual(effects(date(2027, 1, 2)), [])
        self.assertEqual(effects(date(2027, 2, 6)), ["lanterns"])
        self.assertEqual(effects(date(2027, 11, 14)), ["krathong"])
        self.assertEqual(effects(date(2026, 10, 13)), [""])  # Solemn: words only
        self.assertEqual(effects(date(2026, 12, 12)), [])

    def test_the_users_own_days_come_first(self):
        own = json.dumps([{"date": "25/12", "name": "ครบรอบ", "effect": "hearts"}, {"date": "99/99", "name": "x"}])
        found = holidays.days_on(date(2026, 12, 25), birthday="25/12", own=own)
        self.assertEqual([day.effect for day in found], ["confetti", "hearts", "snow"])
        self.assertEqual(found[1].th, "ครบรอบ")
        self.assertEqual(effects(date(2027, 2, 28), birthday="29/2"), ["confetti"])
        self.assertEqual(effects(date(2028, 2, 28), birthday="29/2"), [])
        self.assertEqual(effects(date(2027, 12, 12), first_use="2026-12-12"), ["confetti"])
        self.assertEqual(effects(date(2026, 12, 12), first_use="2026-12-12"), [])
        self.assertEqual(holidays.days_on(date(2026, 3, 3), birthday="hello", own="{broken"), [])


class CelebrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_every_effect_draws_and_moves_and_ends_clear(self):
        def frame(kind, t):
            image = QImage(celebrate.WIDTH, celebrate.HEIGHT, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(0)
            painter = QPainter(image)
            celebrate.paint(painter, image.width(), image.height(), t, kind)
            painter.end()
            return image

        blank = frame("snow", 0.0)
        for kind in holidays.CHOOSABLE:
            with self.subTest(kind):
                self.assertIn(kind, celebrate.THINGS)
                self.assertNotEqual(frame(kind, 1.6), blank)
                self.assertNotEqual(frame(kind, 1.6), frame(kind, 2.0))
                self.assertEqual(frame(kind, celebrate.SECONDS), blank)

    def test_greets_once_a_day_and_keeps_the_badge(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = Storage(Path(folder.name) / "fairy.sqlite3")
        self.addCleanup(store.close)
        island = QWidget()
        said = []
        island.say_notice = lambda text, ms=0: said.append(text)
        island.show()
        self.addCleanup(island.close)
        window = QWidget()
        window.island, window.store, window.motion_enabled = island, store, False
        window.t = SimpleNamespace(language="th")
        party = celebrate.Celebrations(window)
        party.check(date(2026, 12, 25))
        party.check(date(2026, 12, 25))
        self.assertEqual(said, ["Merry Christmas"])
        self.assertEqual(party.badge.kind, "snow")
        store.set_preference("holidays_on", "0")
        party.check(date(2027, 1, 1))
        self.assertEqual((party.badge.kind, len(said)), ("", 1))


if __name__ == "__main__":
    unittest.main()
