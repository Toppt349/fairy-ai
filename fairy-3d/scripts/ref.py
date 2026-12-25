"""The reference sheet, cut into views that share one coordinate system.

Model units are reference pixels: x = character's left, y = to her back, z = up from the ground.
Front view: x = px - 264.7.  Left view: y = px - 620.  Back view: x = 1000 - px.  Right view: y = 1380 - px.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SHEET = ROOT / "reference" / "reference.webp"
GROUND = 1070.0
HALF_W, TOP, BOTTOM = 270, 135, 1085  # the canvas every view is put on, in reference pixels

# view: (centre px of the model axis, first column, last column of the sheet that belongs to it)
VIEWS = {"front": (264.7, 0, 529), "left": (620.0, 505, 779), "back": (1000.0, 779, 1229), "right": (1380.0, 1229, 1490)}


def sheet():
    return Image.open(SHEET).convert("RGBA")


def view(name, k=2):
    """RGBA picture of one view on the common canvas, k output pixels per reference pixel."""
    cx, x0, x1 = VIEWS[name]
    im = np.array(sheet())
    im[:, :x0] = 0
    im[:, x1:] = 0
    im = Image.fromarray(im)
    w, h = 2 * HALF_W * k, (BOTTOM - TOP) * k
    # affine: output (X, Y) -> sheet (cx - HALF_W + X / k, TOP + Y / k)
    return im.transform((w, h), Image.AFFINE, (1 / k, 0, cx - HALF_W, 0, 1 / k, TOP), Image.BICUBIC)


if __name__ == "__main__":
    a = np.array(sheet())[..., 3] > 128
    for name, x0, x1 in (("front", 150, 370), ("left", 540, 670), ("back", 905, 1100)):
        print(name)
        for y in list(range(632, 960, 12)) + list(range(960, 1074, 6)):
            row = a[y, x0:x1].astype(int)
            d = np.flatnonzero(np.diff(np.r_[0, row, 0]))
            runs = [(int(s + x0), int(e + x0)) for s, e in zip(d[::2], d[1::2]) if e - s > 8]
            print(y, runs)
