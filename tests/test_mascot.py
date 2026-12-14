import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from fairy.eye_motion import AnimatedEye, eye_layers, island_layers, sized_layers, split_layers
from fairy.mascot import eye_image, own_eye
from fairy.spring import Spring


class MascotTests(unittest.TestCase):
    def test_a_pc_without_the_users_picture_still_gets_an_eye_that_moves(self):
        QApplication.instance() or QApplication([])
        art = own_eye()
        self.assertEqual(art.toImage().pixelColor(0, 0).alpha(), 0)
        self.assertEqual(len(split_layers(art)), 5)
        with patch("fairy.mascot.paths.data_dir", return_value=Path("no-such-folder")):
            eye_image.cache_clear()
            self.addCleanup(eye_image.cache_clear)
            self.assertFalse(eye_image().isNull())

    def test_the_picture_packed_beside_the_program_is_used_before_the_drawn_eye(self):
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            shipped = Path(folder) / "fairy-eye.png"
            art = QPixmap(8, 8)
            art.fill(QColor("red"))
            art.save(str(shipped))
            eye_image.cache_clear()
            self.addCleanup(eye_image.cache_clear)
            with patch("fairy.mascot.paths.data_dir", return_value=Path("no-such-folder")):
                with patch("fairy.mascot.SHIPPED", shipped):
                    self.assertEqual(eye_image().toImage().pixelColor(200, 200), QColor("red"))

    def test_spring_retarget_preserves_momentum_and_settles(self):
        spring = Spring(490, 33)
        spring.target = 1
        spring.advance(0.064)
        velocity = spring.velocity
        spring.target = 0
        self.assertGreater(velocity, 0)
        self.assertEqual(spring.velocity, velocity)
        for _ in range(90):
            spring.advance(1 / 60)
        self.assertTrue(spring.settled)
        self.assertEqual(spring.value, 0)

    def test_pointer_gaze_returns_to_source_and_stops(self):
        app = QApplication.instance() or QApplication([])
        main = SimpleNamespace(worker=None, motion_enabled=True, quality="Balanced")
        parent = QWidget()
        eye = AnimatedEye(parent, main, interactive=True)
        eye.living = False  # Its own wandering is covered by test_eye_life
        eye.resize(36, 36)
        art = QPixmap(200, 200)
        art.fill(Qt.GlobalColor.blue)
        with patch("fairy.eye_motion.eye_image", return_value=art):
            island_layers.cache_clear()
            try:
                parent.show()
                app.processEvents()
                still = eye.grab().toImage()
                eye.look_at(eye.mapToGlobal(QPoint(155, -40)))
                QTest.qWait(750)
                self.assertGreater(eye.gaze_x.value, 0.5)
                self.assertLess(eye.gaze_y.value, 0)
                self.assertFalse(eye.gaze_timer.isActive())
                eye.look_at(None)
                QTest.qWait(750)
                self.assertEqual(eye.grab().toImage(), still)
                self.assertFalse(eye.gaze_timer.isActive())
                eye.hide()
                self.assertFalse(eye.rest.isActive())
            finally:
                parent.close()
                island_layers.cache_clear()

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
        eye.living = False
        eye.resize(200, 200)
        with patch("fairy.eye_motion.eye_image", return_value=art):
            eye_layers.cache_clear()
            sized_layers.cache_clear()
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
                sized_layers.cache_clear()
