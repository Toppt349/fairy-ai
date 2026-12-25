import asyncio
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from fairy import ar_screen, control_model, screen_ocr, translate_overlay
from fairy.camera import ar_text
from fairy.core import Failure, FairyError, Profile, Provider
from fairy.screen_ocr import Line
from fairy.screen_translate import TranslateError
from tests import test_desktop as desktop
from tests import test_mind_app
from tests.test_translating import FakeProvider, page

QApplication.instance() or QApplication([])


class Camera:
    """Gives the same picture again and again, or None while it is still opening."""

    def __init__(self, frame=None):
        self.frame = np.zeros((90, 160, 3), np.uint8) if frame is None else frame
        self.opening = 0

    def latest_frame(self, max_age=1.0):
        if self.opening:
            self.opening -= 1
            return None
        return self.frame.copy()


def photo(angle=0.0):
    """The page of the translation tests, held up to a camera at an angle."""
    image = page().convertToFormat(QImage.Format.Format_BGR888)
    flat = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    sheet = flat[:, : image.width() * 3].reshape(image.height(), image.width(), 3)
    matrix = cv2.getRotationMatrix2D((500, 230), angle, 1.0) + [[0, 0, 140], [0, 0, 130]]
    return cv2.warpAffine(sheet, matrix, (1280, 720), borderValue=(80, 90, 90))


def line(text, x=100, y=100, width=300, height=20):
    return Line(text, x, y, width, height)


class CommandTests(unittest.TestCase):
    def test_words_that_ask_to_translate_through_the_camera(self):
        for text, target in {
            "แปลผ่านกล้อง": "th",
            "ช่วยแปลข้อความในกล้องให้หน่อย": "th",
            "แปลสิ่งที่เห็นจากกล้องเป็นอังกฤษ": "en",
            "เปิดกล้องแปลให้หน่อย": "th",
            "ใช้กล้องแปลกล่องนี้ที": "th",
            "แปลจากเว็บแคมเป็นภาษาญี่ปุ่น": "ja",
            "translate through the camera": "th",
            "please translate this with my webcam into English": "en",
        }.items():
            self.assertEqual(ar_screen.command(text), ("translate", target), text)

    def test_other_talk_about_cameras_and_translating_is_left_alone(self):
        for text in (
            "แปลหน้านี้เป็นไทย",
            "เปิดกล้องแปลก ๆ อะ",
            "แปลก มีเงาในกล้อง",
            "กล้องแปลว่าอะไร",
            "แปลผ่านกล้องยังไง",
            "แปลคำว่า “in the camera” เป็นไทย",
            "how do I translate through the camera",
            "เปิดกล้อง",
        ):
            self.assertNotEqual((ar_screen.command(text) or ("",))[0], "translate", text)


class SentenceTests(unittest.TestCase):
    def texts(self, *lines):
        return [block.text for block in ar_text.sentences(lines)]

    def test_a_sentence_over_several_lines_becomes_one(self):
        blocks = ar_text.sentences(
            [
                line("Keep in a cool, dry place away from", y=100),
                line("direct sun-", y=126, width=120),
                line("light.", y=152, width=60),
            ]
        )
        self.assertEqual([b.text for b in blocks], ["Keep in a cool, dry place away from direct sunlight."])
        self.assertEqual((blocks[0].y, blocks[0].height, blocks[0].line), (100, 72, 20))

    def test_a_menu_and_two_columns_stay_apart(self):
        self.assertEqual(
            self.texts(line("Fried Rice", y=100), line("Green Curry", y=126)), ["Fried Rice", "Green Curry"]
        )
        self.assertEqual(
            self.texts(
                line("Shake well before", x=100, y=100),
                line("Best served very", x=600, y=100),
                line("opening.", x=100, y=126, width=90),
                line("cold.", x=600, y=126, width=60),
            ),
            ["Shake well before opening.", "Best served very cold."],
        )

    def test_a_far_or_much_larger_line_is_not_joined(self):
        self.assertEqual(len(self.texts(line("One line,", y=100), line("and another", y=200))), 2)
        self.assertEqual(
            len(self.texts(line("BIG,", y=100, height=60), line("small print", y=170, height=16))), 2
        )


class FindTests(unittest.TestCase):
    def find(self, readings, seconds=5.0, camera=None):
        """Run `find` on a camera whose pictures read like `readings`, one after the other."""
        left = list(readings)

        async def recognize(image, language):
            lines = left.pop(0) if len(left) > 1 else left[0]
            return [line(text, y=20 + 30 * n) for n, text in enumerate(lines)], 0.0

        with (
            patch.object(screen_ocr, "recognize", recognize),
            patch.object(ar_text, "source_language", lambda target: "en-US"),
            patch.object(ar_text, "SECONDS", seconds),
        ):
            return [b.text for b in asyncio.run(ar_text.find(camera or Camera(), "th")).blocks]

    def test_the_picture_is_taken_when_two_readings_agree_and_the_fuller_one_is_used(self):
        self.assertEqual(
            self.find([[], ["Lem"], ["Lemon Ginger Tea bags"], ["Lemon Ginger Tea"]]), ["Lemon Ginger Tea bags"]
        )

    def test_specks_that_read_differently_each_time_are_waited_out(self):
        self.assertEqual(self.find([["Xqz"], ["Wvv"], ["Oil"], ["Exit"], ["Exit"]]), ["Exit"])

    def test_text_that_never_holds_still_is_still_read_when_time_is_up(self):
        self.assertEqual(
            self.find([["Red apple juice drink"], ["Zzk"], ["Kkp"], [""]], seconds=1.2), ["Red apple juice drink"]
        )

    def test_nothing_or_only_thai_is_said_as_nothing(self):
        with self.assertRaises(TranslateError) as error:
            self.find([["สวัสดีค่ะ ยินดีต้อนรับ", "12:30"]], seconds=0.7)
        self.assertEqual(error.exception.code, "nothing")

    def test_a_camera_that_is_still_opening_is_waited_for(self):
        camera = Camera()
        camera.opening = 6
        self.assertEqual(self.find([["Open here"]], camera=camera), ["Open here"])


class PictureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.name != "nt" or "en-US" not in screen_ocr.available_languages():
            raise unittest.SkipTest("Windows OCR for English is not available here")

    def test_a_tilted_page_is_turned_straight_and_the_blocks_sit_on_its_text(self):
        for angle in (0, 9, -14):
            seen = asyncio.run(ar_text.find(Camera(photo(angle)), "th"))
            texts = [block.text for block in seen.blocks]
            self.assertIn("Welcome to the new dashboard", texts, angle)
            self.assertIn("Your account is ready. Click Continue to set up your profile.", texts, angle)
            again, turned = asyncio.run(screen_ocr.recognize(seen.image))
            self.assertLess(abs(turned), 1, angle)
            title = next(b for b in seen.blocks if b.text.startswith("Welcome"))
            there = next(b for b in again if b.text.startswith("Welcome"))
            self.assertLess(abs(title.x - there.x) + abs(title.y - there.y), 12, angle)
            pixels = translate_overlay.boxes_for(seen.image, [(title, "ยินดีต้อนรับ")])
            self.assertLess(pixels[0].background.lightness(), 90)  # The dark header

    def test_small_soft_print_is_read(self):
        words = "Your account is ready. Click Continue to set up your profile."
        small = cv2.resize(photo(), None, fx=0.9, fy=0.9, interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), 0.9)
        self.assertNotIn(words, [row.text for row in screen_ocr.read(ar_text.to_image(small))])  # As it is
        seen = asyncio.run(ar_text.find(Camera(small), "th"))
        self.assertIn(words, [block.text for block in seen.blocks])

    def test_the_translation_covers_the_original_words(self):
        seen = asyncio.run(ar_text.find(Camera(photo()), "th"))
        pairs = [(block, "คำแปลภาษาไทยของบรรทัดนี้") for block in seen.blocks]
        boxes = translate_overlay.boxes_for(seen.image, pairs)
        written = [(block, box) for (block, _), box in zip(pairs, boxes, strict=True)]
        shown = QImage(900, 600, QImage.Format.Format_RGB32)
        painter = QPainter(shown)
        ar_text.draw(painter, QRect(0, 0, 900, 600), seen.image, written)
        painter.end()
        left = " ".join(row.text for row in screen_ocr.read(shown))
        for word in ("Welcome", "dashboard", "Continue", "Download"):
            self.assertNotIn(word, left)


class LayTests(unittest.TestCase):
    def block(self, x=0, y=0, width=100, height=20, rows=1):
        return ar_text.Block("x", x, y, width, height, height // rows)

    def test_a_short_heading_may_spread_to_the_right_but_not_over_its_neighbour(self):
        one = self.block()
        self.assertEqual(ar_text.room(one, [one], 1000), 180)
        self.assertEqual(ar_text.room(one, [one, self.block(x=140)], 1000), 134)
        self.assertEqual(ar_text.room(one, [one, self.block(x=140, y=60)], 1000), 180)
        self.assertEqual(ar_text.room(one, [one], 120), 120)
        several = self.block(height=60, rows=3)
        self.assertEqual(ar_text.room(several, [several], 1000), 100)

    def test_a_long_translation_gets_more_room_and_never_unreadable_letters(self):
        from PySide6.QtCore import QRectF

        from fairy.thai_text import word_breaks

        font, taken = ar_text.lay(word_breaks("เก็บในที่แห้งและเย็นห่างจากแสงแดด" * 4), QRectF(0, 0, 160, 20), 20)
        self.assertEqual(font.pixelSize(), ar_text.SMALLEST)
        self.assertGreater(taken.height(), 60)
        short, _ = ar_text.lay("ชา", QRectF(0, 0, 160, 40), 40)
        self.assertGreater(short.pixelSize(), 26)


class InTheApp(unittest.TestCase):
    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window
    chat_model = desktop.DesktopTests.chat_model
    ready = test_mind_app.InTheApp.ready
    say = test_mind_app.InTheApp.say

    def view(self, found=None, provider=None):
        """The AR window with a camera that is on, a reading that is ready and a model that answers."""
        window = self.ready()
        image = QImage(640, 360, QImage.Format.Format_RGB32)
        image.fill(QColor("#f4f0e6"))
        blocks = [ar_text.Block("Lemon tea", 60, 60, 200, 30, 30), ar_text.Block("Storage", 60, 160, 140, 30, 30)]

        async def find(camera, target):
            self.target = target
            if isinstance(found, Exception):
                raise found
            if found == "wait":
                await asyncio.sleep(60)
            return ar_text.Seen(image, blocks)

        async def ready():
            pass

        api = SimpleNamespace(calls=[], ready=ready, stream=(provider or FakeProvider()).stream)
        for patcher in (
            patch.object(ar_text, "find", find),
            patch.object(window, "translator", lambda: api),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        window.camera.state = "live"
        self.addCleanup(setattr, window.camera, "state", "closed")
        return window

    def test_the_words_open_the_window_and_the_translation_is_written_on_the_still(self):
        window = self.view()
        self.say(window, "แปลผ่านกล้อง")
        view = window.ar_view
        desktop.until(lambda: view.written)
        self.assertEqual(self.target, "th")
        self.assertEqual([box.text for _, box in view.written], ["แปล:Lemon tea", "แปล:Storage"])
        self.assertIn("2 จาก 2", view.status.text())
        self.assertTrue(view.original_button.isVisibleTo(view))
        said = view.canvas.grab().toImage()
        view.original_button.setChecked(True)
        plain = view.canvas.grab().toImage()
        self.assertNotEqual(said, plain)  # "Show the original" takes the Thai away
        self.assertEqual(view.text_button.text(), window.t("ar_text_live"))
        view.text_button.click()
        self.assertEqual(view.text_button.text(), window.t("ar_text"))
        self.assertIsNone(view.still)
        self.assertFalse(view.original_button.isVisibleTo(view))
        view.close()

    def test_nothing_read_says_what_to_do_and_goes_back_to_live(self):
        window = self.view(found=TranslateError("nothing"))
        window.open_ar_view()
        view = window.ar_view
        self.assertIn("ถือนิ่ง", view.translate())
        desktop.until(lambda: view.worker is None)
        self.assertIn("อ่านข้อความในภาพไม่ออก", view.status.text())
        self.assertIsNone(view.still)
        view.close()

    def test_a_model_that_fails_leaves_no_frozen_picture_behind(self):
        provider = FakeProvider()

        async def stream(messages, *, system=None):
            raise FairyError(Failure.UNAVAILABLE)
            yield

        provider.stream = stream
        window = self.view(provider=provider)
        window.open_ar_view()
        view = window.ar_view
        view.translate()
        desktop.until(lambda: view.worker is None)
        self.assertEqual(view.status.text(), window.t("translate_model"))
        self.assertIsNone(view.still)
        view.close()

    def test_closing_the_window_or_the_camera_stops_the_search(self):
        window = self.view(found="wait")
        window.open_ar_view()
        view = window.ar_view
        view.translate()
        worker = view.worker
        self.assertEqual(view.text_button.text(), window.t("ar_text_stop"))
        window.camera.state = "closed"
        window.camera.state_changed.emit("closed", "")
        self.assertIsNone(view.worker)
        desktop.until(lambda: worker.state == "cancelled")
        window.camera.state = "live"
        view.translate()
        worker = view.worker
        view.close()  # Waits for it, so no thread outlives its window
        self.assertEqual(worker.state, "cancelled")

    def test_an_online_model_is_asked_for_once_and_a_no_sends_nothing(self):
        window = self.view()
        window.profile = Profile.checked(Provider.GROQ, "https://api.groq.com/openai/v1", "some-model")
        window.screen_consents.add(window.profile.endpoint)  # A yes for the screen is not one for the camera
        window.open_ar_view()
        view = window.ar_view
        with patch.object(window, "confirm", return_value=False) as asked:
            self.assertEqual(view.translate(), window.t("ar_text_refused"))
        self.assertIn("api.groq.com", asked.call_args.args[1])
        self.assertIsNone(view.worker)
        with patch.object(window, "confirm", return_value=True) as asked:
            for _ in range(2):
                view.translate()
                desktop.until(lambda: view.written)
        asked.assert_called_once()
        view.close()

    def test_holo_hands_translating_to_the_small_gemma_beside_it(self):
        window = self.ready()
        small = "gemma-4-E2B-it-Artemis-Q3_K_L"
        self.assertIsNone(control_model.HOLO.search(small))
        window.profile = Profile.checked(Provider.FAIRY, "http://127.0.0.1", "Holo-3.1-4B.Q5_K_S")
        with patch("fairy.freefall.picker.installed", return_value=small):
            api = window.translator()
            self.assertEqual((api.profile.model, api.kind), (small, "translate"))
            self.assertTrue(api.local_engine.words)  # On the processor, so the pointing model keeps the card
            window.profile = Profile.checked(Provider.FAIRY, "http://127.0.0.1", "gemma-4-E4B-it-Q4_K_M")
            self.assertEqual(window.translator().profile.model, "gemma-4-E4B-it-Q4_K_M")
        window.profile = Profile.checked(Provider.FAIRY, "http://127.0.0.1", "Holo-3.1-4B.Q5_K_S")
        with patch("fairy.freefall.picker.installed", return_value=None):
            self.assertEqual(window.translator().profile.model, "Holo-3.1-4B.Q5_K_S")


if __name__ == "__main__":
    unittest.main()
