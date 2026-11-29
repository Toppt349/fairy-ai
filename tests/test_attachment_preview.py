"""Attached pictures can be seen: on the chips before sending and in the message after."""

import asyncio
import unittest
from unittest.mock import patch

from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from fairy.core import Profile, Provider
from fairy.providers import ChatProvider
from tests import test_desktop as desktop


class Previews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def prepared(self):
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:1234", "m"), "th", "dark"
        )
        for name, value in (("web_mode", "offline"), ("memory_auto", "0")):
            self.store.set_preference(name, value)
        picture = self.db.parent / "รูปแมว.png"
        image = QImage(640, 480, QImage.Format.Format_RGB32)
        image.fill(0x3366FF)
        image.save(str(picture))
        note = self.db.parent / "บันทึก.txt"
        note.write_text("ข้อความ", encoding="utf-8")
        window = self.window()
        window.add_attachments([str(picture), str(note)])
        return window

    def pictures(self, widget):
        return [x for x in widget.findChildren(QLabel, "attachedPicture") if not x.isHidden()]

    def chips(self, bar):
        return [x for x in bar.findChildren(QPushButton) if x.isVisibleTo(bar)]

    def send(self, window, text):
        async def reply(provider, messages, **options):
            await asyncio.sleep(0)
            yield "ค่ะ"

        with patch.object(ChatProvider, "stream", reply):
            window.input.setPlainText(text)
            window.send()
            desktop.until(lambda: window.worker is None)

    def test_a_picture_chip_shows_the_picture_and_a_file_chip_does_not(self):
        window = self.prepared()
        image, note = self.chips(window.attached_bar)
        self.assertFalse(image.icon().isNull())
        self.assertGreaterEqual(image.iconSize().height(), 32)
        self.assertTrue(note.icon().isNull())

    def test_the_island_chips_show_it_too(self):
        window = self.prepared()
        window.island.expand(True)
        window.island.sync_files()
        icons = [b for b in window.island.findChildren(QPushButton) if "รูปแมว" in b.toolTip()]
        self.assertTrue(icons and not icons[-1].icon().isNull())

    def test_the_sent_message_shows_the_picture_even_after_redrawing(self):
        window = self.prepared()
        self.send(window, "ในรูปมีอะไร")
        (shown,) = self.pictures(window)
        self.assertLessEqual(max(shown.pixmap().width(), shown.pixmap().height()), 480)
        self.assertIn("รูปแมว", shown.toolTip())
        chat = window.conversation
        window.new_chat()
        QTest.qWait(80)  # The old messages are deleted a moment later
        self.assertEqual(self.pictures(window), [])
        window.conversation = chat
        window.render_chat()
        self.assertEqual(len(self.pictures(window)), 1)

    def test_the_picture_itself_is_not_saved_in_the_database(self):
        window = self.prepared()
        self.send(window, "ดูรูป")
        content = self.store.messages(window.conversation)[0].content
        self.assertIn("รูปแมว", content)
        self.assertLess(len(content), 300)


if __name__ == "__main__":
    unittest.main()
