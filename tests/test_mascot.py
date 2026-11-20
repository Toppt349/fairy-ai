import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from fairy.eye_motion import AnimatedEye, eye_layers


class MascotTests(unittest.TestCase):
    def test_motion_rest_and_timer_lifecycle(self):
        app = QApplication.instance() or QApplication([])
        art = QPixmap(200, 200)
        art.fill(Qt.GlobalColor.transparent)
        painter = QPainter(art)
        painter.setBrush(QColor("blue"))
        painter.drawEllipse(10, 10, 180, 180)
        painter.setBrush(QColor("cyan"))
        painter.drawEllipse(82, 82, 34, 34)
        painter.end()
        main = SimpleNamespace(worker=None, motion_enabled=True, quality="Balanced")
        parent = QWidget()
        eye = AnimatedEye(parent, main)
        eye.resize(200, 200)
        with patch("fairy.eye_motion.eye_image", return_value=art):
            eye_layers.cache_clear()
            try:
                parent.show()
                app.processEvents()
                self.assertTrue(eye.rest.isActive())
                still = eye.grab().toImage()
                eye.start_motion()
                eye.progress = 0.66
                self.assertNotEqual(still, eye.grab().toImage())
                self.assertEqual(len(eye_layers()), 5)
                eye.schedule()
                self.assertEqual(still, eye.grab().toImage())
                main.motion_enabled = False
                eye.start_motion()
                self.assertFalse(eye.frames.isActive())
                self.assertFalse(eye.rest.isActive())
                eye.hide()
                self.assertFalse(eye.rest.isActive())
            finally:
                parent.close()
                eye_layers.cache_clear()
