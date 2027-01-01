"""Check the public presentation without making any network requests."""

import re
import unittest
from pathlib import Path

from fairy import __version__

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class PresentationTests(unittest.TestCase):
    def test_links_and_assets(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        css = (SITE / "fairy.css").read_text(encoding="utf-8")
        ids = re.findall(r'id="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))
        for target in re.findall(r'(?:src|href)="([^"]+)"', html) + re.findall(
            r"url\(([^)]+)\)", css
        ):
            if target.startswith("#"):
                self.assertIn(target[1:], ids)
            elif not target.startswith("https://"):
                self.assertTrue((SITE / target.split("?", 1)[0]).is_file(), target)
        self.assertIn("eye.webp", css)
        self.assertTrue((SITE / "OFL.txt").is_file())
        self.assertTrue((SITE / "preview.jpg").is_file())

    def test_eye_motion_and_chapter_controls(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIn('aria-label="ทักทาย Fairy"', html)
        self.assertIn('id="motion"', html)
        rail = html.split("<aside", 1)[1].split("</aside>", 1)[0]
        self.assertEqual(
            re.findall(r'href="#([^"]+)"', rail),
            re.findall(r'<section id="([^"]+)"', html),
        )

    def test_tour_has_controls_examples_and_local_assets(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        for control in ("present", "back", "toggle", "forward", "exit"):
            self.assertRegex(html, f'<button [^>]*id="{control}"')
        self.assertEqual(html.count('class="focus"'), 5)
        self.assertIn("ตัวอย่างจำลอง", html)
        self.assertIn('id="quantity">3</output>', html)
        self.assertIn('id="total">360 บาท', html)
        self.assertNotRegex(html, r'<(?:script|img)[^>]*src="https?://')

    def test_downloads_and_readme(self):
        html = (SITE / "index.html").read_text(encoding="utf-8")
        name = f"FairyAI-Setup-{__version__}.exe"
        url = f"https://github.com/Toppt349/fairy-ai/releases/download/v{__version__}/{name}"
        self.assertEqual(html.count(url), 2)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("(site/preview.jpg)](https://toppt349.github.io/fairy-ai/)", readme)
