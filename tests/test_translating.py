import asyncio
import os
import unittest

from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QApplication

from fairy import screen_ocr, screen_translate, translate_overlay, translating

QApplication.instance() or QApplication([])


def page():
    """A small web-page-like picture with English text on light, dark and blue backgrounds."""
    from fairy.appearance import load_fonts

    load_fonts()
    image = QImage(1000, 460, QImage.Format.Format_RGB32)
    image.fill(QColor("#eef3f9"))
    painter = QPainter(image)
    painter.fillRect(0, 0, 1000, 80, QColor("#1b2a4a"))
    painter.fillRect(500, 240, 260, 44, QColor("#2f6fed"))

    def text(x, y, size, words, colour):
        font = QFont("IBM Plex Sans Thai", 1)
        font.setPixelSize(size)
        painter.setFont(font)
        painter.setPen(QColor(colour))
        painter.drawText(x, y, words)

    text(40, 52, 28, "Welcome to the new dashboard", "#ffffff")
    text(40, 130, 18, "Your account is ready. Click Continue to set up your profile.", "#202020")
    text(40, 190, 14, "Settings  Privacy  Notifications  Help", "#1a55c9")
    text(520, 270, 20, "Download update (2.4 MB)", "#ffffff")
    text(40, 330, 12, "Version 2026.11", "#555555")
    painter.end()
    return image


class FakeProvider:
    """Translates each numbered line to "แปล:" + the line, the way a good model would."""

    def __init__(self, drop=()):
        self.calls, self.drop = [], set(drop)

    async def stream(self, messages, *, system=None):
        self.calls.append((messages[-1].content, system))
        out = []
        for row in messages[-1].content.splitlines():
            number, _, words = row.partition("\t")
            if number.isdigit() and not (len(self.calls) == 1 and int(number) in self.drop):
                out.append(f"{number}\tแปล:{words}")
        yield "\n".join(out)


class PhraseTests(unittest.TestCase):
    def test_requests_for_a_whole_page_or_screen_and_their_target_language(self):
        cases = {
            "ช่วยแปลภาษาหน้านี้หน่อย": "th",
            "แปลหน้านี้เป็นไทย": "th",
            "แปลหน้าจอนี้เป็นภาษาอังกฤษ": "en",
            "แปลทั้งหน้าเป็นญี่ปุ่นหน่อย": "ja",
            "แปลหนานีหนอย": "th",  # Tone marks missing
            "translate this page": "th",
            "translate this page to Japanese": "ja",
            "please translate the screen into French": "fr",
            "แปลจอนี้เป็นภาษาจีน": "zh",
        }
        for text, code in cases.items():
            with self.subTest(text):
                self.assertEqual(translating.wants_translation(text), code)

    def test_other_sentences_are_not_screen_translations(self):
        for text in (
            "แปลประโยคนี้เป็นอังกฤษ: ฉันหิวข้าว",
            "แปลข้อความนี้หน่อย",  # One piece of text: a question about the screen, answered in the chat
            "อธิบายหน้านี้ให้หน่อย",
            "translate hello to French",
            "how do I translate a page in Word",
            "วันนี้อากาศดี",
            "",
            "แปลหน้านี้เป็นไทย " + "ก" * 120,
        ):
            with self.subTest(text[:30]):
                self.assertIsNone(translating.wants_translation(text))

    def test_only_lines_worth_translating_are_sent(self):
        yes = ("Welcome back", "Click Continue", "Settings")
        no = ("12:30", "$3.99", "(c) 2026", "https://example.com/a", "me@example.com", "A", "••••")
        self.assertTrue(all(translating.worth_translating(text, "th") for text in yes))
        self.assertFalse(any(translating.worth_translating(text, "th") for text in no))
        self.assertFalse(translating.worth_translating("สวัสดีค่ะ ยินดีต้อนรับ", "th"))  # Already Thai
        self.assertTrue(translating.worth_translating("สวัสดีค่ะ", "en"))
        self.assertFalse(translating.worth_translating("Hello there", "en"))

    def test_the_request_numbers_lines_and_the_reply_is_read_back_by_number(self):
        asked = translating.request(["Hello", "World"], "th", start=5)
        self.assertEqual(asked.splitlines()[-2:], ["5\tHello", "6\tWorld"])
        reply = "5\tสวัสดี\n6: โลก\nnoise line\n7. เกิน"
        self.assertEqual(translating.parse(reply, 2, 5), ["สวัสดี", "โลก"])
        self.assertEqual(
            translating.parse("5\tสวัสดี", 2, 5), ["สวัสดี", None]
        )  # A missing line is None
        self.assertEqual(translating.parse("", 1), [None])
        self.assertEqual(translating.parse("1<TAB>ชาขิง\n2<TAB>วิธีชง", 2), ["ชาขิง", "วิธีชง"])
        self.assertIn("exactly the same numbers", translating.SYSTEM)

    def test_batches_stay_small_and_keep_their_numbering(self):
        lines = [f"line {number}" for number in range(1, 46)]
        groups = translating.batches(lines, size=18)
        self.assertEqual([first for first, _ in groups], [1, 19, 37])
        self.assertEqual([x for _, chunk in groups for x in chunk], lines)
        long = ["x" * 900, "y" * 900, "z" * 900]
        self.assertEqual(
            len(translating.batches(long, characters=1800)), 3
        )  # Two lines would pass 1,800
        self.assertEqual(
            len(translating.batches(["x" * 700, "y" * 700, "z" * 700], characters=1800)), 2
        )


class ScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.name != "nt" or "en-US" not in screen_ocr.available_languages():
            raise unittest.SkipTest("Windows OCR for English is not available here")

    def test_windows_reads_the_picture_and_the_boxes_sit_on_the_text(self):
        lines = screen_ocr.read(page())
        self.assertEqual(
            [line.text for line in lines],
            [
                "Welcome to the new dashboard",
                "Your account is ready. Click Continue to set up your profile.",
                "Settings Privacy Notifications Help",
                "Download update (2.4 MB)",
                "Version 2026.11",
            ],
        )
        first, button = lines[0], lines[3]
        self.assertTrue(30 <= first.x <= 50 and 20 <= first.y <= 45 and first.width > 300)
        self.assertTrue(500 <= button.x <= 540 and 240 <= button.y <= 270)

    def test_translating_a_screen_numbers_the_lines_and_asks_again_for_missing_ones(self):
        provider = FakeProvider(drop={2})
        lines, translated = asyncio.run(screen_translate.run(provider, page(), "th"))
        self.assertEqual(len(lines), 5)
        self.assertEqual(translated[0], "แปล:Welcome to the new dashboard")
        self.assertEqual(
            translated[1], "แปล:Your account is ready. Click Continue to set up your profile."
        )  # Asked again
        self.assertEqual(len(provider.calls), 2)
        self.assertEqual(provider.calls[0][1], translating.SYSTEM)
        self.assertTrue(provider.calls[0][0].startswith("Translate these lines into Thai."))

    def test_a_very_full_screen_is_limited_to_the_top_lines(self):
        from unittest.mock import patch

        many = [screen_ocr.Line(f"Line number {n}", 10, 10 + n * 14, 200, 12) for n in range(150)]

        async def read(image, language):
            return many

        with patch.object(screen_ocr, "read_lines", read):
            lines, translated = asyncio.run(screen_translate.run(FakeProvider(), page(), "th"))
        self.assertEqual(len(lines), screen_translate.MAX_LINES)
        self.assertEqual(lines[0].text, "Line number 0")  # From the top
        self.assertEqual(len(translated), screen_translate.MAX_LINES)

    def test_errors_say_why_nothing_was_translated(self):
        blank = QImage(400, 200, QImage.Format.Format_RGB32)
        blank.fill(QColor("white"))
        with self.assertRaises(screen_translate.TranslateError) as error:
            asyncio.run(screen_translate.run(FakeProvider(), blank, "th"))
        self.assertEqual(error.exception.code, "nothing")
        with self.assertRaises(screen_translate.TranslateError) as error:
            asyncio.run(
                screen_translate.run(FakeProvider(), page(), "en")
            )  # No second OCR language here
        self.assertEqual(error.exception.code, "ocr_language")

    def test_the_overlay_hides_the_original_and_keeps_its_colours(self):
        image = page()
        lines = screen_ocr.read(image)
        said = [
            "ยินดีต้อนรับสู่แดชบอร์ดใหม่",
            "บัญชีของคุณพร้อมแล้ว",
            "การตั้งค่า ความเป็นส่วนตัว",
            "ดาวน์โหลดอัปเดต (2.4 MB)",
            "เวอร์ชัน 2026.11",
        ]
        boxes = translate_overlay.boxes_for(image, list(zip(lines, said, strict=True)))
        header, _, links, button, _ = boxes
        self.assertEqual(header.background.name(), "#1b2a4a")
        self.assertEqual(header.ink.name(), "#ffffff")  # Light letters on the dark header
        self.assertEqual(button.background.name(), "#2f6fed")
        self.assertGreater(links.ink.blue(), links.ink.red() + 40)  # The blue of the links is kept
        overlay = translate_overlay.Overlay(QRect(0, 0, 1000, 460), boxes)
        layer = QImage(1000, 460, QImage.Format.Format_ARGB32_Premultiplied)
        layer.fill(QColor(0, 0, 0, 0))
        overlay.render(layer)
        for box in boxes:
            # Every pixel of the old text's box is now covered, so none of the English can show through.
            covered = all(
                layer.pixelColor(x, y).alpha() == 255
                for x in range(box.x, box.x + box.width, 3)
                for y in range(box.y, box.y + box.height, 2)
            )
            self.assertTrue(covered, box.text)
        self.assertEqual(layer.pixelColor(900, 400).alpha(), 0)  # Nothing is drawn elsewhere

    def test_text_is_fitted_into_its_space_and_never_overflows(self):
        font, lines = translate_overlay.fit("ข้อความภาษาไทยที่ยาวมากกว่าต้นฉบับภาษาอังกฤษมาก", 120, 16)
        from PySide6.QtGui import QFontMetrics

        metrics = QFontMetrics(font)
        self.assertTrue(all(metrics.horizontalAdvance(line) <= 120 for line in lines))
        self.assertGreaterEqual(font.pixelSize(), translate_overlay.MIN_FONT)
        short_font, short = translate_overlay.fit("สวัสดี", 300, 20)
        self.assertEqual(short, ["สวัสดี"])
        self.assertGreater(short_font.pixelSize(), font.pixelSize() - 1)

    def test_the_overlay_lets_input_through_and_the_bar_does_not_take_focus(self):
        from PySide6.QtCore import Qt

        shown = translate_overlay.Translation(QRect(0, 0, 800, 600), [], lambda key: key)
        flags = shown.overlay.windowFlags()
        self.assertTrue(flags & Qt.WindowType.WindowTransparentForInput)
        self.assertTrue(flags & Qt.WindowType.WindowStaysOnTopHint)
        self.assertTrue(shown.bar.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        closed = []
        shown.finished = lambda: closed.append(True)
        shown.show()
        shown.bar.original.setChecked(True)  # "Original": the overlay steps aside
        self.assertFalse(shown.overlay.isVisible())
        shown.bar.original.setChecked(False)
        self.assertTrue(shown.overlay.isVisible())
        shown.bar.original.click()
        shown.bar.original.click()  # Twice the same side changes nothing
        self.assertFalse(shown.overlay.isVisible())
        shown.bar.translated.click()
        self.assertTrue(shown.overlay.isVisible())
        shown.bar.close_button.click()
        self.assertEqual(closed, [True])

    def test_the_bar_stays_below_the_island_also_when_that_opens(self):
        from PySide6.QtWidgets import QWidget

        island = QWidget()
        self.addCleanup(island.close)
        island.setGeometry(358, 8, 84, 38)
        island.show()
        shown = translate_overlay.Translation(QRect(0, 0, 800, 600), [], lambda key: key, island)
        self.addCleanup(shown.close)
        shown.show()
        low = shown.bar.geometry().top()
        self.assertGreater(low, 46)
        island.setGeometry(230, 8, 340, 240)
        QApplication.processEvents()
        self.assertGreater(shown.bar.geometry().top(), 247)
        island.hide()
        QApplication.processEvents()
        self.assertEqual(shown.bar.geometry().top(), translate_overlay.Bar.TOP)


if __name__ == "__main__":
    unittest.main()
