import tempfile
import unittest
from pathlib import Path

from tools.build_installer import copy_eye


class PublicInstallerTests(unittest.TestCase):
    def test_public_build_excludes_local_art(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            app = data / "app"
            app.mkdir()
            image = data / "fairy-eye.png"
            image.write_bytes(b"local fixture")
            copy_eye(data, app, public=True)
            self.assertFalse((app / image.name).exists())
            copy_eye(data, app, public=False)
            self.assertEqual((app / image.name).read_bytes(), image.read_bytes())
