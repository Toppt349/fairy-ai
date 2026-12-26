"""The two reference sheets, cut into views that share one coordinate system.

Model units are pixels of the first sheet: x = character's left, y = to her back, z = up from the ground.
Front view: x = px - 264.7.  Left view: y = px - 620.  Back view: x = 1000 - px.  Right view: y = 1380 - px.
The second sheet shows her smaller, on grey paper, and also at an angle; its views end in 2.
"""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SHEET = ROOT / "reference" / "reference.webp"
GROUND = 1070.0
HALF_W, TOP, BOTTOM = 270, 135, 1085  # the canvas every view is put on, in reference pixels

# view: (centre px of the model axis, first column, last column of the sheet that belongs to it)
SHEET2, K2, GROUND2 = ROOT / "reference" / "sheet2.jpg", 1.3764, 756.5  # units of the first sheet per pixel of the second
VIEWS = {"front": (264.7, 0, 529), "left": (620.0, 505, 779), "back": (1000.0, 779, 1229), "right": (1380.0, 1229, 1490)}
VIEWS2 = {"front2": (197.0, 30, 365), "left2": (710.0, 640, 812), "back2": (1434.5, 1268, 1600), "right2": (924.5, 822, 995), "turned2": (482.0, 375, 615), "behind2": (1145.0, 1020, 1255)}


def sheet():
    return Image.open(SHEET).convert("RGBA")


@lru_cache(None)
def sheet2():
    """The second sheet without its paper: the neutral grey that forms large areas, and the thin guide lines on it."""
    im = np.array(Image.open(SHEET2).convert("RGB"))
    mean = im.mean(-1)
    grey = (np.abs(im - mean[..., None]).max(-1) < 9) & (mean > 140) & (mean < 206)
    _, part, stat, _ = cv2.connectedComponentsWithStats(grey.astype(np.uint8), connectivity=4)
    paper = grey & (stat[part, cv2.CC_STAT_AREA] > 1200)
    her = cv2.morphologyEx((~paper).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    her[765:] = 0  # the details below the figures
    return Image.fromarray(np.dstack([im, her * 255]))


def view(name, k=2):
    """RGBA picture of one view on the common canvas, k output pixels per reference pixel."""
    second = name in VIEWS2
    cx, x0, x1 = (VIEWS2 if second else VIEWS)[name]
    im = np.array(sheet2() if second else sheet())
    im[:, :x0] = 0
    im[:, x1:] = 0
    im = Image.fromarray(im)
    w, h = 2 * HALF_W * k, (BOTTOM - TOP) * k
    s = K2 if second else 1
    # affine: output (X, Y) -> sheet
    return im.transform((w, h), Image.AFFINE, (1 / k / s, 0, cx - HALF_W / s, 0, 1 / k / s, (GROUND2 if second else GROUND) - (GROUND - TOP) / s), Image.BICUBIC)


if __name__ == "__main__":
    a = np.array(sheet())[..., 3] > 128
    for name, x0, x1 in (("front", 150, 370), ("left", 540, 670), ("back", 905, 1100)):
        print(name)
        for y in list(range(632, 960, 12)) + list(range(960, 1074, 6)):
            row = a[y, x0:x1].astype(int)
            d = np.flatnonzero(np.diff(np.r_[0, row, 0]))
            runs = [(int(s + x0), int(e + x0)) for s, e in zip(d[::2], d[1::2]) if e - s > 8]
            print(y, runs)
