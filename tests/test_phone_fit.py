"""The PC's phone window shows everything at once on a laptop screen, with nothing cut off at the side."""

import importlib.util
import unittest
from datetime import datetime

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QScrollArea

from fairy.phone_ui import PhoneDialog
from tests import test_phone_app as app

HAS_OPENCV = importlib.util.find_spec("cv2") is not None


class Fit(app.Base):
    def opened(self, devices=2, width=880, height=660):
        window = self.ready()
        window.phone.start(host="127.0.0.1", port=0)
        self.addCleanup(window.phone.stop)
        pairing = window.phone.pairing
        for number in range(devices):
            code = pairing.new_code(datetime.now())
            pairing.redeem(code, f"โทรศัพท์เครื่องที่ {number + 1}", datetime.now())
        pairing.new_code(datetime.now())
        dialog = PhoneDialog(window)
        self.addCleanup(dialog.close)
        dialog.show()
        dialog.resize(width, height)
        QTest.qWait(100)
        return dialog, dialog.findChild(QScrollArea)

    def test_with_two_phones_nothing_needs_scrolling(self):
        _, area = self.opened()
        self.assertEqual(area.horizontalScrollBar().maximum(), 0)
        self.assertEqual(area.verticalScrollBar().maximum(), 0)

    def test_a_narrow_window_still_has_nothing_cut_off_at_the_side(self):
        _, area = self.opened(width=640, height=600)
        self.assertEqual(area.horizontalScrollBar().maximum(), 0)

    @unittest.skipUnless(HAS_OPENCV, "OpenCV draws the QR code")
    def test_the_code_sits_beside_the_picture(self):
        dialog, _ = self.opened()
        qr = dialog.qr.mapTo(dialog, dialog.qr.rect().topLeft())
        code = dialog.code.mapTo(dialog, dialog.code.rect().topLeft())
        self.assertGreater(code.x(), qr.x() + dialog.qr.width() - 5)
