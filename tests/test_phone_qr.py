"""The QR code on the PC's phone window: a camera reads the address and the current code from it."""

import importlib.util
import unittest
from datetime import datetime

import numpy as np
from PySide6.QtGui import QImage

from fairy.phone_ui import PhoneDialog
from tests import test_phone_app as app

HAS_OPENCV = importlib.util.find_spec("cv2") is not None


def read(label) -> str:
    import cv2

    image = label.pixmap().toImage().convertToFormat(QImage.Format.Format_Grayscale8)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return cv2.QRCodeDetectorAruco().detectAndDecode(rows[:, : image.width()].copy())[0]


@unittest.skipUnless(HAS_OPENCV, "OpenCV draws the QR code")
class QrCode(app.Base):
    def opened(self):
        window = self.ready()
        window.phone.start(host="127.0.0.1", port=0)
        self.addCleanup(window.phone.stop)
        dialog = PhoneDialog(window)
        self.addCleanup(dialog.close)
        dialog.show()
        return window, dialog

    def test_scanning_gives_the_address_with_the_current_code(self):
        window, dialog = self.opened()
        code = window.phone.pairing.new_code(datetime.now())
        dialog.refresh()
        self.assertFalse(dialog.qr.isHidden())
        self.assertEqual(read(dialog.qr), f"{window.phone.server.address}/#{code}")
        fresh = window.phone.pairing.new_code(datetime.now())
        dialog.refresh()
        self.assertTrue(read(dialog.qr).endswith("#" + fresh))

    def test_without_a_live_code_it_gives_the_address_alone(self):
        window, dialog = self.opened()
        window.phone.pairing.cancel_code()
        dialog.refresh()
        self.assertEqual(read(dialog.qr), window.phone.server.address + "/")

    def test_without_opencv_the_address_is_still_shown(self):
        from unittest.mock import patch

        with patch("fairy.phone_ui.qr_matrix", return_value=None):
            window, dialog = self.opened()
        self.assertTrue(dialog.qr.isHidden())
        self.assertIn(window.phone.server.address, dialog.address.text())


if __name__ == "__main__":
    unittest.main()
