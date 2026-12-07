import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QGuiApplication, QImage, QPixmap  # noqa: E402

from fairy import minecraft_eye  # noqa: E402


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])

    def test_layers_are_written_square_and_the_same_size(self):
        picture = QImage(400, 400, QImage.Format.Format_ARGB32)
        picture.fill(QColor(20, 120, 200))
        with (
            tempfile.TemporaryDirectory() as folder,
            unittest.mock.patch.object(
                minecraft_eye, "eye_image", return_value=QPixmap.fromImage(picture)
            ),
        ):
            self.assertTrue(minecraft_eye.export(Path(folder), 96))
            sizes = {
                QImage(str(Path(folder) / "eye" / f"{n}.png")).size().width()
                for n in minecraft_eye.NAMES
            }
            self.assertEqual(sizes, {96})
            self.assertEqual(
                json.loads((Path(folder) / "eye" / "eye.json").read_text())["size"], 96
            )

    def test_without_the_artwork_nothing_is_written(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            unittest.mock.patch.object(minecraft_eye, "eye_image", return_value=QPixmap()),
        ):
            self.assertFalse(minecraft_eye.export(Path(folder)))
            self.assertFalse((Path(folder) / "eye").exists())


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
