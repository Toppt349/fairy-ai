"""Put the rendered views next to the sheets.  compare.py out.png [y0 y1] [view ...] [--overlay]     views: front left back right; front2 ... turned2 behind2 for the second sheet"""
import sys

import numpy as np
import ref
from PIL import Image

args = [a for a in sys.argv[1:] if not a.startswith("--")]
overlay = "--overlay" in sys.argv
out = args[0]
nums = [int(a) for a in args[1:] if a.isdigit()]
views = [a for a in args[1:] if not a.isdigit()] or list(ref.VIEWS)
y0, y1 = nums if nums else (ref.TOP, ref.BOTTOM)
K = 2
tiles = []
for v in views:
    r = ref.view(v, K)
    m = Image.open(ref.ROOT / "work" / "views" / f"{v.rstrip('2')}.png").convert("RGBA")
    if m.size != r.size:
        m = m.resize(r.size, Image.LANCZOS)
    a, b = np.array(r)[..., 3] > 128, np.array(m)[..., 3] > 128
    rows = slice((y0 - ref.TOP) * K, (y1 - ref.TOP) * K)
    iou = (a & b)[rows].sum() / max((a | b)[rows].sum(), 1)
    print(f"{v}: silhouette overlap {iou:.3f}")
    pair = []
    for im in (r, m):
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        pair.append(np.array(bg.convert("RGB"))[rows].astype(float))
    if overlay:  # sheet in red, model in cyan: grey where they agree
        g = [p.mean(-1) for p in pair]
        pair.append(np.stack([g[0], g[1], g[1]], -1))
    used = np.flatnonzero((a | b)[rows].any(0))
    x0, x1 = max(used[0] - 12, 0), used[-1] + 12
    tiles += [p[:, x0:x1] for p in pair]
h = max(t.shape[0] for t in tiles)
Image.fromarray(np.concatenate(tiles, 1).clip(0, 255).astype(np.uint8)).save(out)
print("size", sum(t.shape[1] for t in tiles), h)
