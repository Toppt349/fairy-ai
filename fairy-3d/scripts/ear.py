"""The shape of the ear, for head.py (the surface) and paint.py (its shading): her left one, seen from the side, in sheet pixels (y, row)."""
import numpy as np

MID = np.array([1.0, 237.5])
# as it is drawn, but one row lower, half way to the front view
OUTLINE = np.array([(1.6, 222.6), (5.4, 225.1), (7.9, 230.1), (8.8, 234.5), (7.3, 240.1), (4.8, 245.1), (2.3, 248.9), (-0.2, 251.7), (-2.7, 252.3), (-4.6, 250.2), (-5.2, 244), (-5.2, 236), (-4.6, 229),
                    (-2.4, 224.6)])
TURNS = np.arange(180) * np.pi / 90
_line = (OUTLINE - MID) @ [1, 1j]
_wave = np.fft.rfft(np.interp(TURNS, *(k[np.argsort(np.angle(_line) % (2 * np.pi))] for k in (np.angle(_line) % (2 * np.pi), np.abs(_line))), period=2 * np.pi))
RADIUS = np.fft.irfft(_wave * np.exp(-(np.arange(len(_wave)) / 9) ** 2), 180)  # rounded
# ridges: points, height, half width. The fold inside the rim, its upper branch, the small flap in front of the hollow
RIDGES = [([(-0.8, 247.0), (1.4, 245.4), (3.2, 242.6), (4.1, 239.2), (3.9, 235.8), (2.6, 233.2), (0.4, 231.6), (-2.0, 231.2)], 2.0, 1.15),
          ([(3.9, 236.4), (4.4, 233.6), (4.0, 230.6), (3.0, 228.4)], 0.9, 0.95), ([(-4.2, 243.2), (-3.9, 240.4), (-4.2, 237.6)], 2.1, 1.35)]


def soft(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def around(y, row):
    """How far out from its middle a point lies (1 = on the outline), and the angle (0 = towards her back, then down)."""
    q = (np.asarray(y, float) - MID[0]) + 1j * (np.asarray(row, float) - MID[1])
    a = np.angle(q)
    return np.abs(q) / np.interp(a, TURNS, RADIUS, period=2 * np.pi), a


def off(y, row, line):
    """Distance to a line through a few points, its corners rounded."""
    p, best = np.array(line), np.inf
    for _ in range(2):
        p = np.concatenate([p[:1], np.stack([0.75 * p[:-1] + 0.25 * p[1:], 0.25 * p[:-1] + 0.75 * p[1:]], 1).reshape(-1, 2), p[-1:]])
    for a, d in zip(p[:-1], np.diff(p, axis=0)):
        s = np.clip(((y - a[0]) * d[0] + (row - a[1]) * d[1]) / (d @ d), 0, 1)
        best = np.minimum(best, np.hypot(y - a[0] - s * d[0], row - a[1] - s * d[1]))
    return best


def height(y, row):
    """How far it stands out from the middle of the head: a rolled rim, the folds, the hollow and the lobe."""
    y, row = np.asarray(y, float), np.asarray(row, float)
    t, a = around(y, row)
    rim = soft(0.66, 0.86, t) * soft(2.75, 2.0, np.abs(a - 0.2))  # all round but for the front edge
    out = 37.0 + 0.42 * (y + 5) - 0.25 * np.maximum(row - 235, 0) - 1.6 * soft(-3.4, -5.4, y) + rim * (2.2 - soft(0.92, 1.03, t))
    out = out - 3.4 * np.exp(-(((y + 0.9) / 3.0) ** 2 + ((row - 240.2) / 4.9) ** 2) ** 1.5)
    for line, high, half in RIDGES:
        out = out + high * np.exp(-(off(y, row, line) / half) ** 2) * soft(1.0, 0.8, t)
    return out + 1.3 * np.exp(-(((y + 1.2) / 2.8) ** 2 + ((row - 248.9) / 2.4) ** 2))
