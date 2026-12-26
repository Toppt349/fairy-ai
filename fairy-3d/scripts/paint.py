"""python paint.py [body] [hair] [face] [flat]

Paints the textures from the maps of bake.py.  Clothes and hair take their colours from the sheet: drawn lines,
pixels of other parts and floating plates are taken out of each view first (the model has its own lines), then the
views are laid on the surfaces that face them.  What no view shows, and the eyes and face, is painted by rule.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import cv2
import numpy as np
import ref
from parts import DRAFT, FLAT
from PIL import Image

MAPS = ref.ROOT / "work" / "maps"
INFO = json.loads((MAPS / "objects.json").read_text())
OBJ, RANGE, VK = INFO["objects"], INFO["range"], INFO["view_k"]
CK = 4  # pixels per sheet pixel of the cleaned views
H_CANVAS, W_CANVAS = ref.BOTTOM - ref.TOP, 2 * ref.HALF_W
HAIR_END = (690 - ref.TOP) * CK  # nothing of the hair hangs lower
NAMES = {v["id"]: k for k, v in OBJ.items()}


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * np.asarray(t)[..., None]


def tx(n):
    """An odd brush size in texture pixels."""
    return n // DRAFT // 2 * 2 + 1


def lum(c):
    return c @ np.array([0.3, 0.55, 0.15], np.float32)


def fill(c, w):
    """Colours where w is 1; smoothly carried on from there everywhere else."""
    h, k = w.shape
    if min(h, k) <= 2 or w.min() > 0.999:
        s = max(float(w.sum()), 1e-6)
        return c * w[..., None] + (c * w[..., None]).sum((0, 1)) / s * (1 - w[..., None])
    size = ((k + 1) // 2, (h + 1) // 2)
    cw, ww = cv2.resize(c * w[..., None], size, interpolation=cv2.INTER_AREA), cv2.resize(w, size, interpolation=cv2.INTER_AREA)
    low = fill(cw / np.maximum(ww, 1e-4)[..., None], (ww > 1e-3).astype(np.float32))
    return c * w[..., None] + cv2.resize(low, (k, h), interpolation=cv2.INTER_LINEAR) * (1 - w[..., None])


def crisp(im, rounds=6, sigma=2.2):
    """Shock filter: soft enlarged edges of a shade become clean ones."""
    k = np.ones((3, 3), np.uint8)
    for _ in range(rounds):
        s = np.clip(cv2.Laplacian(cv2.GaussianBlur(lum(im), (0, 0), sigma), cv2.CV_32F) * 400, -1, 1)[..., None]
        im = im + 0.6 * np.where(s < 0, (cv2.dilate(im, k) - im) * -s, (cv2.erode(im, k) - im) * s)
    return im


# ---------------------------------------------------------------- the views of the sheet

AXIS = {"front": (1, -1), "back": (1, 1), "left": (0, 1), "right": (0, -1)}  # depth axis, sign of the side that is seen


@lru_cache(None)
def seen(view):
    """Model seen from there: depth in sheet pixels and object number, on the canvas (VK per sheet pixel)."""
    a = np.load(MAPS / f"view_{view}.npy")
    depth = (a[..., AXIS[view][0]] - 0.5) * RANGE
    ids = np.where(a[..., 3] > 0.5, np.round(a[..., 2] * 1024), 0).astype(np.int32)
    return depth.astype(np.float32), ids


@lru_cache(None)
def picture(view):
    im = np.array(ref.view(view, 1)).astype(np.float32) / 255
    c, a = im[..., :3], im[..., 3]
    c = fill(c.astype(np.float32), (a > 0.98).astype(np.float32))  # no steps along the cut-out edge
    c = cv2.bilateralFilter(c, 5, 0.05, 1.5)
    size = (W_CANVAS * CK, H_CANVAS * CK)
    return cv2.resize(c, size, interpolation=cv2.INTER_CUBIC).clip(0, 1), cv2.resize(a, size, interpolation=cv2.INTER_LINEAR)


GROUPS = {"coat": ("coat", "collar", "lapel", "panel", "loop"), "sleeve": ("sleeve", "cuff"), "hair": ("hair",), "stocking": ("stocking",), "boot": ("boot.L", "boot.R", "heel"),
          "sweater": ("sweater", "wrist"), "belt": ("belt",), "band": ("headband",), "star": ("star.L", "star.R"), "ear": ("ear",), "thigh": ("thigh",), "neck": ("neck",)}


def member(name, group):
    w = name.split(".")
    return (w[0] in GROUPS[group] and not (w[0] == "belt" and len(w) > 1)) or (name in GROUPS[group])


def round_brush(n):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))


def spread(mask, n):
    return cv2.dilate(mask.astype(np.uint8), round_brush(n)) > 0


def plates(c):
    """The bright pixels floating on the hair."""
    r, g = c[..., 0], c[..., 1]
    return (g > 0.79) & (r < 0.76) & (g - r > 0.13)


def unlined(c, k=15):
    """Thin dark lines, and the bright rims beside them, brought to the tone around them. Also: how dark each line was."""
    L = lum(c).clip(0.02)
    gap = cv2.morphologyEx(L, cv2.MORPH_CLOSE, round_brush(k)) - L
    on_line = smooth(0.015, 0.045, gap)
    even = L + gap * on_line
    rim = cv2.GaussianBlur(spread(gap > 0.06, 15).astype(np.float32), (0, 0), 1.5)
    even -= (even - cv2.morphologyEx(even, cv2.MORPH_OPEN, round_brush(11))) * rim
    even = cv2.GaussianBlur(even, (0, 0), 1.0)
    tint = c / L[..., None]  # a line has no true colour of its own
    off = 1 - on_line
    near = cv2.GaussianBlur(tint * off[..., None], (0, 0), 5) / (cv2.GaussianBlur(off, (0, 0), 5) + 1e-3)[..., None]
    return mix(tint, near, on_line) * even[..., None], gap * on_line


@lru_cache(None)
def bare_picture(view):
    return unlined(picture(view)[0])


@lru_cache(None)
def hair_view(view):
    """The view with nothing but hair on it: once with its drawn lines, once without."""
    c, a = (k[:HAIR_END] for k in picture(view))
    plain, gap = unlined(c)
    ids = cv2.resize(seen(view)[1], (c.shape[1], H_CANVAS * CK), interpolation=cv2.INTER_NEAREST)[:HAIR_END]
    others = (ids > 0) & ~np.isin(ids, [i for i, n in NAMES.items() if n.split(".")[0] in ("hair", "tiles")])
    row = ref.TOP + np.arange(c.shape[0])[:, None] / CK
    r, b = c[..., 0], c[..., 2]
    bad = spread(a < 0.98, 21) | spread(others, 15) | spread(plates(c) & (view != "front"), 15) | spread((lum(c) < 0.4) | (r - b > 0.0) | ((b - r > 0.2) & (row < 262)), 9)
    bare = crisp(cv2.GaussianBlur(fill(plain, (~bad).astype(np.float32)), (0, 0), 1.0), 3)
    return bare * (1 - np.where(bad, 0, np.minimum(gap, 0.24)) / lum(bare).clip(0.1))[..., None], bare

@lru_cache(None)
def clean(view, group):
    """The view with only the paint of one group of parts, spread beyond its outline, without the drawn lines."""
    c, a = picture(view)
    if group in ("coat", "sleeve"):
        c, line = bare_picture(view)
    ids = cv2.resize(seen(view)[1], (c.shape[1], c.shape[0]), interpolation=cv2.INTER_NEAREST)
    own = np.isin(ids, [i for i, n in NAMES.items() if member(n, group)]).astype(np.uint8)
    L, blue = lum(c), c[..., 2] - c[..., 0]
    ok = (a > 0.98) & (cv2.erode(own, round_brush(2 * {"ear": 3, "stocking": 10, "boot": 9}.get(group, 7) + 1)) > 0)
    if group in ("coat", "sleeve"):
        ok &= ~spread((blue > 0.12) | (L < 0.55), 11) & ~spread(plates(picture(view)[0]), 45) & ~spread(line > 0.1, 13)
    if group in ("stocking", "boot", "sweater"):
        ok &= ~spread((L > 0.42) | (blue > 0.25), 9)
    box = np.argwhere(own)
    (y0, x0), (y1, x1) = np.maximum(box.min(0) - 60, 0), box.max(0) + 60
    part = fill(c[y0:y1, x0:x1], ok[y0:y1, x0:x1].astype(np.float32))
    if group in ("stocking", "boot", "sweater"):
        part = unlined(part)[0]
    out = np.zeros_like(c)
    out[y0:y1, x0:x1] = cv2.GaussianBlur(crisp(cv2.GaussianBlur(part, (0, 0), 1.2), 4), (0, 0), 0.8)
    return out

def widen(row):
    """The hair is drawn half way between its width in the front view and in the back view (see hair.py)."""
    return np.sqrt(np.interp(row, [262, 300, 330, 470, 550], [1.0, 1.06, 1.09, 1.10, 1.12])).astype(np.float32)


def place(P, v):
    """Where points lie on the canvas of a view, in sheet pixels."""
    across = {"front": P[..., 0], "back": -P[..., 0], "left": P[..., 1], "right": -P[..., 1]}[v]
    return across, 1070 - P[..., 2] - ref.TOP


def at(im, x, y, k, how=cv2.INTER_LINEAR):
    return cv2.remap(im, (x * k - 0.5).astype(np.float32), (y * k - 0.5).astype(np.float32), how, borderMode=cv2.BORDER_REPLICATE)


def open_to(P, v, tol):
    """1 where nothing lies in front of the point in this view."""
    ax, sign = AXIS[v]
    x, y = place(P, v)
    return ((at(seen(v)[0], x + ref.HALF_W, y, VK, cv2.INTER_NEAREST) - P[..., ax]) * sign < tol).astype(np.float32)


def project(P, N, group, views=("front", "back", "left", "right"), sharp=(0.15, 0.7), blind=()):
    """Colour of surface points from the sheet, and how well some view shows them. blind: views used even where something is in front."""
    total, W = np.zeros(P.shape, np.float32), np.zeros(P.shape[:2], np.float32)
    for v in views:
        ax, sign = AXIS[v]
        w = smooth(*sharp, N[..., ax] * sign) ** 2
        if group in ("coat", "sleeve") and ax == 0:  # the folds of two views do not mix: the front one goes first
            w = w * smooth(0.6, 0.3, -N[..., 1])
        if v not in blind:
            w = w * smooth(0.45, 0.95, cv2.blur(cv2.blur(open_to(P, v, 5.0), (tx(17), tx(17))), (tx(9), tx(9))))
        if w.max() < 0.01:
            continue
        x, y = place(P, v)
        total += at(clean(v, group), x + ref.HALF_W, y, CK) * w[..., None]
        W += w
    return total / np.maximum(W, 1e-4)[..., None], W


def over_width(x, m):
    """Mean over the width of a strand, for every texture row."""
    return (x * m).sum(1, keepdims=True) / np.maximum(m.sum(1, keepdims=True), 1)


def comb(P, N, outer, inner, drawn_in, beside=None):
    """Colour of a strand from the sheet: each face from the view it faces, the inner one never from the back.

    drawn_in: the view its outline was traced from; there the painting fits it exactly, so that view is preferred.
    beside: where only the view from the side counts.
    """
    total, W = np.zeros(P.shape, np.float32), np.zeros(P.shape[:2], np.float32)
    for v in AXIS:
        ax, sign = AXIS[v]
        out, back = (cv2.blur(over_width(N[..., ax] * sign, m).astype(np.float32), (1, tx(61))).reshape(-1, 1) for m in (outer, inner))
        w = np.where(inner, smooth(0.05, 0.8, back) ** 6 * (v != "back"), smooth(0.05, 0.8, out) ** 6 * (40 if v == drawn_in else 1))  # the view that shows it best wins
        if beside is not None:
            w = np.where(beside, float(v == ("left" if P[outer][:, 0].mean() > 0 else "right")), w)
        if w.max() < 1e-4:
            continue
        x, y = place(P, v)
        if v in ("front", "back"):
            x = x * widen(y + ref.TOP) if v == "front" else x / widen(y + ref.TOP)
        total += at(hair_view(v)[1], x + ref.HALF_W, y, CK) * w[..., None]
        W += w
    return total / np.maximum(W, 1e-7)[..., None], np.minimum(W * 50, 1)


def brushed(c, ok, s, v, length, K=20):
    """The colours of one face of a strand drawn along the strand: every lock keeps its tone, spots and stray lines go."""
    if not ok.any():
        return c
    T = 96
    i = np.clip((v * T).astype(int), 0, T - 1) * K + np.clip(((s + 1) / 2 * K).astype(int), 0, K - 1)
    n = np.bincount(i[ok], minlength=T * K).astype(np.float32)
    g = np.stack([np.bincount(i[ok], c[..., j][ok], T * K) for j in range(3)], 1) / np.maximum(n, 1)[:, None]
    g = fill(g.reshape(T, K, 3).astype(np.float32), np.minimum(n / 3, 1).reshape(T, K))
    h = max(1, int(np.clip(0.1 * length, 3, 16) / length * T))
    g = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(g, ((h, h), (0, 0), (0, 0)), "edge"), 2 * h + 1, 0), -1).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), sigmaX=0.5, sigmaY=h / 2.5)
    return at(g, (s + 1) / 2 * K, v * T, 1, cv2.INTER_CUBIC)


def beside_star(c, P, row):
    """Behind the star the top of the hair and the strand that comes out of it share one soft colour, so no edge shows between them."""
    left = P[..., 0] > 0
    soft = np.where(left[..., None], *(at(cv2.GaussianBlur(hair_view(v)[1], (0, 0), 4 * CK), place(P, v)[0] + ref.HALF_W, place(P, v)[1], CK) for v in ("left", "right")))
    return mix(c, soft, smooth(300, 262, row) * smooth(200, 212, row) * smooth(36, 41, np.abs(P[..., 0])))


def crown(P, N):
    """The smooth top of the hair; only at the very top the painted lines of the parting stay."""
    total, W = np.zeros(P.shape, np.float32), np.zeros(P.shape[:2], np.float32)
    for v in AXIS:
        ax, sign = AXIS[v]
        w = smooth(0.25, 0.8, N[..., ax] * sign) ** 2
        x, y = place(P, v)
        lines, bare = (at(k, x + ref.HALF_W, y, CK) for k in hair_view(v))
        total += mix(bare, lines, smooth(176, 168, 1070 - P[..., 2]) * (v == "back")) * w[..., None]
        W += w
    return total / np.maximum(W, 1e-4)[..., None], W

# ---------------------------------------------------------------- what the parts look like

def shade(N, light=(-0.35, -0.55, 0.75)):
    a = np.array(light, np.float32)
    return N @ (a / np.linalg.norm(a))


def coat(o, P, N, uv):
    c, w = project(P, N, "sleeve" if o.split(".")[0] in ("sleeve", "cuff") else "coat", ("front", "left", "right"), blind=("left", "right"))
    r, g, b = c[..., 0], c[..., 1], c[..., 2]  # white cloth: no glow of the plates, no skin
    r = np.minimum(np.maximum(r, b - 0.085), b - 0.01)
    c = np.stack([r, np.clip(g, r - 0.02, r + 0.004), b], -1)
    s, x, row = shade(N), P[..., 0], 1070 - P[..., 2]
    rule = mix(rgb("CBC9DD"), rgb("E3E2EC"), smooth(-0.15, 0.1, s))
    if o == "coat":  # the back lies in the shade of the hair; a wedge of light falls through the gap between the strands
        ax = np.abs(x)
        back = mix(mix(rgb("BDBBD5"), rgb("DFDDE9"), smooth(420, 560, row)), rgb("E7E7EF"), smooth(574, 600, row))
        lit = np.where(row < 453, smooth(1, -1, ax - 0.5 * (row - 412).clip(0)) * (row > 412), smooth(1.5, -1.5, ax - 20 - 0.22 * (row - 466)) * smooth(560, 520, row))
        back = mix(back, rgb("9898B8"), 0.92 * smooth(38, 14, ax) * smooth(330, 370, row) * smooth(462, 450, row))
        back = mix(back, rgb("B1B2CC"), 0.9 * smooth(455, 463, row) * smooth(530, 500, row) * smooth(52, 38, ax))
        back = mix(back, mix(mix(rgb("B4B5CD"), rgb("D0D1E0"), smooth(416, 444, row)), rgb("E7E7EE"), smooth(450, 460, row)), lit)
        for mid, rise, half in ((469, 4.5, 2.4), (486.5, 9.5, 5.5)):  # two folds under the belt
            back = mix(back, rgb("C1C2D6"), 0.9 * smooth(half + 0.8, half - 0.8, np.abs(row - mid + rise * (x / 22) ** 2)) * smooth(25, 21, ax))
        rule = mix(rule, back, smooth(-0.05, 0.35, N[..., 1]))
        inside = (N[..., 0] * P[..., 0] + N[..., 1] * (P[..., 1] - 8) < -2)
        rule = np.where(inside[..., None], mix(rgb("9C9ABA"), rgb("B4B2CF"), smooth(500, 640, row)), rule)
        w = np.where(inside, 0, w)
    return mix(rule, c, smooth(0.01, 0.6, w))


def stocking(o, P, N, uv):
    c, w = project(P, N, "stocking")
    m = w > 0.2
    c = brushed(c, m, uv[..., 0] * 2 - 1, uv[..., 1], float(np.ptp(P[..., 2])), 48)
    row = 1070 - P[..., 2]  # the hem
    return mix(c, rgb("20202B"), 0.55 * smooth(0.9, 0.4, np.abs(row - 651.5))) + 0.03 * (smooth(1.2, 0.7, np.abs(row - 653.4)))[..., None]


def sweater(o, P, N, uv):
    return mix(rgb("191923"), rgb("292939"), smooth(-0.2, 0.7, shade(N)))


def boot(o, P, N, uv):
    """Leather: dark blue, the side as painted on the sheet, a sheen along the front ridge and on the toe."""
    side = 1 if o.endswith("L") else -1
    row = 1070 - P[..., 2]
    rule = mix(rgb("1E1E35"), rgb("30304D"), smooth(-0.35, 0.45, shade(N, (0, -0.55, 0.8))))
    if o.startswith("heel"):
        return mix(rule, rgb("3A3B5C"), 0.5 * smooth(0.5, 0.2, np.abs(N[..., 0] * side - 0.75)) * smooth(1072, 1050, row))
    c, w = project(P, N, "boot", ("left", "right"), sharp=(0.45, 0.85), blind=("left", "right"))
    c = mix(rule, c, w)
    ridge = smooth(0.24, 0.06, np.abs(N[..., 0] * side - 0.2)) * smooth(0.25, 0.6, 0.6 * N[..., 2] - 0.8 * N[..., 1])
    sheen = 0.25 + 0.75 * np.maximum(smooth(1001, 1008, row) * smooth(1040, 1026, row), smooth(1049, 1054, row) * smooth(1066, 1058, row))
    c = mix(c, rgb("666A94"), 0.7 * ridge * sheen * smooth(975, 1002, row))
    ankle = 72 + np.tan(np.radians(10.5)) * (12 - P[..., 1])
    cap = P[..., 1] + 37 - 0.055 * (P[..., 0] * side - ankle) ** 2  # the seam of the toe cap
    c = mix(c, rgb("1A1A2E"), 0.8 * smooth(0.9, 0.3, np.abs(cap)) * smooth(-0.1, 0.2, N[..., 2]))
    return mix(c, rgb("5C608A"), 0.6 * smooth(0.9, 0.3, np.abs(cap + 1.3)) * smooth(0.2, 0.6, N[..., 2]))

def sole(o, P, N, uv):
    y = P[..., 1]
    c = mix(rgb("20202F"), rgb("2B2B3D"), smooth(-0.2, 0.4, shade(N)))
    down = smooth(0.6, 0.9, -N[..., 2])
    groove = smooth(0.35, 0.5, np.abs(((y + 100) / 4.2) % 1 - 0.5) * 2)
    return mix(c, mix(rgb("14141F"), rgb("2A2A3A"), groove), down)


def skin(o, P, N, uv):
    row = 1070 - P[..., 2]
    if o == "neck":  # always in the shade of the chin, deepest in front
        c = mix(rgb("C4A1A5"), rgb("CEACB0"), smooth(0.1, 0.6, N[..., 1]))
        return mix(c, rgb("AF8B8E"), smooth(0.2, -0.5, N[..., 1]) * smooth(289, 279, row))
    x, side = np.abs(P[..., 0]), smooth(0.82, 0.98, N[..., 0] * np.sign(P[..., 0]))  # in the shade of the coat, deepest between the legs
    low = np.interp(x, [8, 18, 30, 45, 55, 75, 87], [642, 638.5, 635.5, 632, 630, 627, 626.5])
    low = low + (637.5 - low) * side
    low = low + (np.interp(x, [10, 25, 40, 60, 84], [644, 642, 640, 637, 634]) - low) * smooth(0.2, 0.5, N[..., 1])
    dark = mix(mix(rgb("A48689"), rgb("BC9A9D"), smooth(25, 60, x)), rgb("C3A1A4"), np.maximum(side, smooth(0.2, 0.5, N[..., 1])))
    return mix(dark, np.broadcast_to(rgb("F0E1DD"), P.shape), smooth(-0.3, 0.3, row - low))


def hand(o, P, N, uv):
    side = 1 if o.endswith("L") else -1
    row = 1070 - P[..., 2]
    base, warm, dark = rgb("F4E5E1"), rgb("E8CFCC"), rgb("CFABAC")
    out = N[..., 0] * side  # the back of the hand faces away from the body
    c = mix(warm, base, smooth(-0.3, 0.3, out * 0.8 - N[..., 1] * 0.45 + N[..., 2] * 0.35))
    c = mix(c, dark, 0.85 * smooth(641.2, 642.4, row + 0.25 * (P[..., 1] + 12)) * smooth(-0.1, 0.25, out))
    return mix(c, dark, 0.7 * smooth(0.1, 0.5, -out) * smooth(612, 640, row))


BODY = {"coat": coat, "stocking": stocking, "boot": boot, "sole": sole, "skin": skin, "hand": hand, "sweater": sweater}


def band(o, P, N, uv):
    x, y, row = P[..., 0], P[..., 1], 1070 - P[..., 2]
    if o == "headband":
        c = mix(rgb("6E9BF0"), rgb("4A72DC"), smooth(155, 168, row + 0.25 * (-35 - y).clip(0)))
        c = mix(c, rgb("3F63CC"), smooth(178, 205, row))
        c = mix(c, rgb("7FA8F2"), 0.8 * smooth(5, 4, np.abs(x + 22 - (row - 168) * 0.6)))  # sheen on her right
        return mix(c, rgb("283D83"), smooth(0.88, 0.92, uv[..., 1]))  # its front edge: the fringe hides the outline of the model there
    return mix(rgb("6592EE"), rgb("3F63CB"), smooth(-13, 13, (row - 208.2) * 0.8 + (y + 5) * 0.5))  # the star


def belt(o, P, N, uv):
    c = mix(rgb("28509F"), rgb("2F5CB4"), smooth(-0.1, 0.45, shade(N, (0, -0.55, 0.75))))
    back = mix(rgb("2D4990"), rgb("4065B3"), smooth(1, -1, np.abs(P[..., 0]) - 12 - 0.35 * (624 - P[..., 2])))  # the same wedge of light as on the coat
    c = mix(c, back, 0.95 * smooth(0.2, 0.5, N[..., 1]))
    return mix(c, rgb("3E6FCB"), 0.7 * smooth(441.5, 440.5, 1070 - P[..., 2]))


BODY |= {"band": band, "belt": belt}


# ---------------------------------------------------------------- hair

SHADE = np.array([230, 290, 350, 400, 440, 480, 515, 540, 565, 600]), np.array([rgb(h) for h in ("CBC8E3", "B6B3D5", "AAA8CD", "A6A5C9", "A3A5CC", "A2ACD8", "A2B1E0", "9FB3E4", "9DB8EB", "92B7F2")])


def shaded(row):
    """The hair behind the arms, seen from the front."""
    return np.stack([np.interp(row, SHADE[0], SHADE[1][:, j]) for j in range(3)], -1)


def drawn(o, c, P, outer, s, v, row):
    """What the artist adds by hand: a few fine lines along the strand, and the rings of gloss round the head."""
    rng = np.random.default_rng(sum(map(ord, o)))
    own = outer[..., None]
    wide = np.linalg.norm((np.where(own, P, -9e9).max(1) - np.where(own, P, 9e9).min(1)).clip(0), axis=1)[:, None]  # sheet pixels across, for every texture row
    kind = o.split(".")[1]
    round_head = 199 - 15 * np.minimum((P[..., 0] / 50) ** 2, 1)
    if kind == "back":  # the lower ring is made of short streaks
        across, turn = s * wide / 2, rng.uniform(0, 6)
        above, below = (np.interp(across, np.arange(-40, 41) * 1.8, rng.uniform(0, 1, 81)) for _ in range(2))
        c = mix(c, rgb("F7F8FE"), 0.55 * outer * smooth(-0.7, 0.7, row - 397 + 2 + 10 * above) * smooth(0.7, -0.7, row - 397 - 2 - 10 * below) * smooth(-0.6, 0, np.sin(s * 5 + turn)) * smooth(1.0, 0.75, np.abs(s)) * smooth(104, 92, np.abs(P[..., 0])))
    for ring, half, much in {"fringe": [(194.5, 3.3, 0.7)], "back": [(round_head, 3.0, 0.7)]}.get(kind, []):
        turn = rng.uniform(0, 6)
        if kind == "back":  # broken up, not a closed ring
            much = much * (0.25 + 0.75 * smooth(-0.5, 0.2, np.sin(s * 6 + turn * 3)))
        off = np.abs(row - ring - half * (0.5 * np.sin(s * 5 + turn) + 0.28 * np.sin(s * 13 + turn * 2) + rng.uniform(-0.4, 0.4) * (kind == "back")))
        c = mix(c, rgb("F7F8FE"), much * smooth(half * 1.2, half * 0.8, off) * smooth(1.0, 0.75, np.abs(s)) * smooth(130, 95, np.abs(P[..., 0])))
    if kind == "fringe":  # the brow shows through
        x = np.abs(P[..., 0] - 0.8)
        c = c * (1 - 0.17 * smooth(0.6, 0.2, np.abs(row - np.interp(x, [8.9, 14.5, 22.5, 29.9], [217.6, 216.5, 216.2, 217.0]))) * smooth(8, 10, x) * smooth(32, 27, x))[..., None]
    top = float(wide.max())
    for i in range(min(3 if top > 16 else 2 if top > 9 else 1 if top > 5 else 0, 0 if o[:11] in ("hair.back.J", "hair.back.K") else 2 if kind == "back" else 3)):
        at0, slope, a, b = (i + 0.5) / 3 * 1.5 - 0.75 + rng.uniform(-0.2, 0.2), rng.uniform(-0.25, 0.25), rng.uniform(0.05, 0.4), rng.uniform(0.6, 0.93)
        t = 1 - v  # 0 at the root
        off = np.abs(s - at0 - slope * (t - 0.5)) * wide / 2
        ink = smooth(0.55, 0.15, off) * smooth(a, a + 0.12, t) * smooth(b, b - 0.2, t) * smooth(3, 6, wide) * (0.35 if kind[:2] == "in" else 0.6)
        c = c * (1 - ink[..., None] * np.array([0.2, 0.2, 0.13], np.float32))
    return c


@lru_cache(None)
def raw(view, least=0.2):
    """The view as it is on the sheet, floating plates too. Front: only the blue of the shards, which carry on under the arms and the skirt of the model. least: how blue at least."""
    im = np.array(ref.view(view, 1))[:HAIR_END // CK].astype(np.float32) / 255
    c, ok = im[..., :3], im[..., 3] > 0.5
    if view == "front":
        ok &= ~spread((c[..., 2] - c[..., 0] < least) | (lum(c) < 0.5), 5)
        ok[:470 - ref.TOP] = False
    c = cv2.resize(fill(c, ok.astype(np.float32)), None, fx=CK, fy=CK, interpolation=cv2.INTER_CUBIC).clip(0, 1)
    return unlined(c)[0] if view == "front" else c


def plate(P, N):
    """The little plates are pictures of themselves: each takes the pixels of the view it was traced from."""
    out = np.zeros(P.shape, np.float32)
    for v, (ax, sign) in AXIS.items():
        x, y = place(P, v)
        if ax == 1:
            x = x * widen(y + ref.TOP) if v == "front" else x / widen(y + ref.TOP)
        y = np.where((np.abs(y + ref.TOP - 621.5) < 2.5) & (np.abs(x) > (112 if ax else 60)), 618.8 - ref.TOP, y)  # a guide line of the sheet runs there
        out = np.where((N[..., ax] * sign > 0.9)[..., None], at(raw(v), x + ref.HALF_W, y, CK), out)
    return out


def flat_lock(P, m):
    """The flat locks behind the arms: the soft colours of the shaded hair of the front view; a fine line along their sides, none round the shards they end in."""
    row = 1070 - P[..., 2]
    x = P[..., 0] * widen(row)
    c = at(cv2.GaussianBlur(raw("front", 0.12), (0, 0), 3 * CK), x + ref.HALF_W, row - ref.TOP, CK)
    c = mix(shaded(row), c, np.maximum(smooth(480, 520, row), smooth(118, 134, np.abs(x))))
    step = np.median(np.linalg.norm(np.diff(P, axis=1), axis=-1)[m[:, 1:] & m[:, :-1]])  # sheet pixels per texture pixel
    line = smooth(1.2, 0.5, cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5) * step) * smooth(472, 505, row) * smooth(592, 574, row)
    return c * (1 - line[..., None] * np.array([0.2, 0.2, 0.13], np.float32))


def hair_all(objects, get):
    """All strands together: where no view shows a strand it takes the mean colour of its height."""
    work, stat = {}, {0: [], 1: []}
    for o in objects:
        P, N, uv, m = get(o)
        if o.startswith("tiles"):
            yield o, plate(P, N) if o == "tiles" else flat_lock(P, m), None
            continue
        grid = OBJ[o]["grid"]
        inner, s = np.zeros(m.shape, bool), None
        row = 1070 - P[..., 2]
        if o.startswith("hair.within"):
            c, w = np.stack([np.interp(row, [240, 268, 300, 338], [rgb(h)[j] for h in ("9591BC", "9A97C4", "A8A5CB", "B4B2D4")]) for j in range(3)], -1), np.ones(m.shape, np.float32)
        elif grid:
            K1 = (grid[2] - 1) / grid[1]
            inner = uv[..., 0] > K1
            s = np.where(inner, (uv[..., 0] - K1) / (1 - K1), uv[..., 0] / K1) * 2 - 1
            c, w = comb(P, N, ~inner & m, inner, {"back": "back", "side": "front", "lock": "front", "fringe": "front"}.get(o != "hair.lock.R3" and o.split(".")[1]), (row < 300) if o.startswith("hair.side.S1") else None)
            length = float(np.ptp(row[m]))
            c = np.where(inner[..., None], brushed(c, m & inner & (w > 0.4), s, uv[..., 1], length), brushed(c, m & ~inner & (w > 0.4), s, uv[..., 1], length))
            if o.startswith("hair.side.S1"):
                c = beside_star(c, P, row)
            if o.startswith("hair.back"):  # behind the arms and the side strands its inner side lies in the shade
                far = np.interp(row, [330, 345, 383, 405, 430, 478, 506, 540], [82, 92, 118, 132, 146, 146, 128, 125])
                c = mix(c, shaded(row), np.maximum(inner, smooth(0.05, -0.15, N[..., 1])) * smooth(far + 6, far - 6, np.abs(P[..., 0])))
            if o[:11] in ("hair.back.H", "hair.back.K"):  # they start in the colour of what they lie on
                c = mix(c, rgb("C9C9E1"), smooth(280, 258, row))
            if o.startswith("hair.back.K"):  # the loose strand turns its shaded side out where it swings back
                c = mix(c, rgb("ADAED0"), 0.85 * smooth(356, 380, row))
            if o == "hair.side.S3'":  # too narrow to survive the cleaning of the view
                c = mix(c, rgb("DEDDEF"), 0.7)
            c = drawn(o, c, P, m & ~inner, s, uv[..., 1], row)
            if o == "hair.lock.L":  # its lower part has no outline of its own
                c = mix(c, rgb("615E80"), 0.9 * smooth(0.87, 0.94, np.abs(s)) * smooth(298, 309, row))
        else:
            c, w = crown(P, N)
            c = mix(brushed(c, m & (w > 0.4), uv[..., 0] * 2 - 1, uv[..., 1], 90.0, 72), c, smooth(0.45, 0.8, N[..., 1]))
            c = beside_star(c, P, row)
            a = uv[..., 0] * 2 * np.pi
            c = mix(c, rgb("F7F8FE"), 0.6 * smooth(3.6, 2.4, np.abs(row - 199 + 15 * np.minimum((P[..., 0] / 50) ** 2, 1) - 1.5 * np.sin(9 * a) - 0.9 * np.sin(23 * a))))
        for k in (0, 1):
            use = m & (inner == bool(k)) & (w > 0.4) & (not o.startswith("hair.within"))
            stat[k].append(np.concatenate([row[use][::7, None], c[use][::7]], 1))
        work[o] = (P, uv, m, inner, s, c, w, row)
    bins = np.arange(150, 640, 12.0)
    prof = {}
    for k in (0, 1):
        a = np.concatenate(stat[k])
        i = np.clip(np.digitize(a[:, 0], bins) - 1, 0, len(bins) - 1)
        n = np.bincount(i, minlength=len(bins)).astype(float)
        mean = np.stack([np.bincount(i, a[:, 1 + j], len(bins)) for j in range(3)], 1) / np.maximum(n, 1)[:, None]
        good = n > 200
        mean = np.stack([np.interp(bins, bins[good], mean[good, j]) for j in range(3)], 1)
        prof[k] = cv2.GaussianBlur(mean.astype(np.float32), (1, 5), 1.0)
        print("hair", "inner" if k else "outer", [tuple((v * 255).astype(int)) for v in prof[k][::5]])
    for n, o in enumerate(list(work)):
        P, uv, m, inner, s, c, w, row = work.pop(o)
        rule = np.stack([np.where(inner, np.interp(row, bins, prof[1][:, j]), np.interp(row, bins, prof[0][:, j])) for j in range(3)], -1)
        if s is not None:
            wave = np.interp(s + 0.13 * np.sin(n * 7.7 + uv[..., 1] * 5), np.linspace(-1.2, 1.2, 13), np.random.default_rng(n).uniform(-1, 1, 13))
            tone = 1 - 0.07 * smooth(0.45, 1, np.abs(s)) + 0.018 * wave + 0.02 * np.sin(n * 2.4)
        else:  # the top of the head: streaks run down from the crown
            a = np.degrees(np.arctan2(P[..., 0], P[..., 1] - 2))
            rng = np.random.default_rng(4)
            tone = 1 + 0.03 * np.interp(a, np.linspace(-180, 180, 73), np.r_[(e := rng.uniform(-1, 1, 72)), e[0]])
        rule = (rule * tone[..., None]).clip(0, 1).astype(np.float32)
        c = mix(rule, c, smooth(0.02, 0.35, w))
        if o.startswith("hair.in"):  # the hair behind the arms lies in the shade
            c = shaded(row) * (tone * (1 + 0.05 * s))[..., None]
            c = drawn(o, c, P, m & ~inner, s, uv[..., 1], row)
            c = mix(rgb("DAD9EA"), c, smooth(0, 0.3, 1 - uv[..., 1]))  # it comes out from under the outer strands without an edge
        yield o, c.astype(np.float32), w


# ---------------------------------------------------------------- face

def blob(x, y, cx, cy, rx, ry, soft=0.15, turn=0.0):
    a = np.radians(turn)
    dx, dy = x - cx, y - cy
    u, v = (dx * np.cos(a) + dy * np.sin(a)) / rx, (-dx * np.sin(a) + dy * np.cos(a)) / ry
    return 1 - smooth(1 - soft, 1 + soft, np.hypot(u, v))


def face(o, P, N, uv):
    x, row = P[..., 0], 1070 - P[..., 2]
    c = np.broadcast_to(rgb("F2E3DE"), P.shape).copy()
    under = row - np.interp(x, [-38, -33, -28, -24, -18, -13, -9, 0, 12, 20, 28, 34, 38], [216, 205, 196, 191, 187.5, 186.5, 186, 186.5, 189, 193, 200, 208, 216])  # below the hairline
    c = mix(c, rgb("EACFC9"), 0.75 * smooth(13, 0, under))
    c = mix(c, rgb("A59CC6"), smooth(1.1, -0.9, under + 0.5 * np.sin(1.1 * x)))
    c = mix(c, rgb("EFD3CC"), 0.75 * smooth(200, 214, row) * smooth(233, 225, row) * smooth(1, 13, x))  # skin in the gaps of the fringe
    c = mix(c, rgb("EBCFC9"), 0.6 * smooth(36, 40, np.abs(x)) * smooth(225, 240, row))
    jaw = row - np.interp(P[..., 1], [-44.4, -42.4, -38.5, -33, -27.5, -21, -12, -9, -6], [281.6, 280.8, 279.3, 276.6, 273.6, 270, 265.5, 256, 240])  # its lower line in the side view
    c = mix(c, rgb("DDB8B3"), 0.9 * smooth(-6, 0, jaw) * smooth(-46, -36, P[..., 1]))
    c = mix(c, rgb("CDA5A1"), smooth(-0.5, 1.5, jaw))  # behind it, in the shade like the neck
    c = mix(c, rgb("FFFAF8"), 0.9 * blob(x, row, 0.3, 248.5, 0.85, 2.3, 0.6))
    return mix(c, rgb("E2C6C0"), 0.5 * blob(x, row, 2.0, 248.3, 0.55, 2.0, 0.7))


# the folds of the ear: colour, width (0 = filled) and points (y, row) in the side views, (distance from her middle - 38, row) in the front view
FOLDS = {
    "side": [
        ("DFC0BC", 0, [(-2.2, 229.5), (-0.6, 226.4), (1.6, 225), (4.2, 226.4), (5.4, 230), (5.2, 234.5), (3.9, 238.6), (2.2, 241.6), (0.2, 243.6), (-1.6, 243), (-2.6, 238)]),
        ("CDA5A2", 0, [(-2.2, 234.2), (-0.4, 235), (1, 236.8), (1.2, 239), (0.6, 241.6), (-0.6, 243), (-1.8, 242), (-2.6, 238)]),
        ("F3DFDB", 1.5, [(-1.2, 232.6), (0.8, 232.8), (2.6, 234.4), (3, 236.8), (2.2, 239.4), (1, 241.8)]),
        ("B08B89", 0.6, [(-2.4, 229.8), (-0.6, 226.4), (1.6, 225), (4.2, 226.4), (5.5, 230), (5.3, 234.5), (4, 238.6), (2.3, 241.8), (0, 243.9)]),
        ("BE9996", 0.45, [(-1.4, 230.4), (0.6, 230.1), (2.2, 231.2), (3.2, 232.8)]),
        ("9C7775", 0.6, [(-2.4, 235.4), (-1.4, 238.6), (-0.2, 241.6), (0.2, 243.7)])],
    "front": [
        ("E6C4C0", 0, [(5.6, 232.6), (5.4, 235), (3.8, 238), (2, 241), (1.4, 244), (0, 247), (-2, 249.6), (-4.5, 250), (-5, 245), (-2.5, 239), (1, 233.5), (3.4, 231.8)]),
        ("D0A5A2", 0, [(2.4, 239), (1.6, 241.4), (1, 244.4), (-0.4, 247.4), (-2.4, 249.4), (-3.4, 247.4), (-1.6, 243.4), (0.2, 240)]),
        ("AE8886", 0.55, [(5, 234.2), (3.9, 237), (2.2, 239.6), (1.8, 242.4), (1, 245.2), (-0.4, 247.8), (-2.2, 249.9), (-3.6, 250.4)])]}


@lru_cache(None)
def ear_drawing(view, k=24):
    """The folds of the ear as the sheet shows them, -14..14 across and rows 218..256, k pixels per sheet pixel."""
    im = np.tile(rgb("F5E8E5"), (38 * k, 28 * k, 1))
    for color, width, pts in FOLDS[view]:
        p = np.array(pts, float)
        for _ in range(4):  # round the corners
            q = np.stack([0.75 * p + 0.25 * np.roll(p, -1, 0), 0.25 * p + 0.75 * np.roll(p, -1, 0)], 1).reshape(-1, 2)
            p = q if not width else np.concatenate([p[:1], q[:-2], p[-1:]])
        p = np.round((p - [-14, 218]) * k * 16).astype(np.int32)[None]
        mask = np.zeros(im.shape[:2], np.uint8)
        if width:
            cv2.polylines(mask, p, False, 255, max(1, round(width * k)), cv2.LINE_AA, 4)
        else:
            cv2.fillPoly(mask, p, 255, cv2.LINE_AA, 4)
        im = mix(im, rgb(color), cv2.GaussianBlur(mask.astype(np.float32) / 255, (0, 0), 0.12 * k))
    return im.astype(np.float32)


def ear(o, P, N, uv):
    """The drawn ear; head.py gives the model's ear the same outline, one row lower."""
    side, row = 1 if o.endswith("L") else -1, 1070 - P[..., 2]
    c = at(ear_drawing("side"), np.maximum(P[..., 1], -4.4) + 14, row - 219, 24)
    ahead = at(ear_drawing("front"), np.abs(P[..., 0]) - 24, row - 218, 24)
    c = mix(c, ahead, smooth(0.35, 0.65, -N[..., 1]))
    return mix(rgb("E6CDC8"), c, smooth(-0.1, 0.25, N[..., 0] * side))


def eyewhite(o, P, N, uv):
    x, row = np.abs(P[..., 0]), 1070 - P[..., 2]
    c = mix(rgb("BBB7D8"), rgb("F7F6FC"), smooth(232.8, 236.4, row))  # in the shade of the lashes
    return mix(rgb("EBD0CA"), c, smooth(11.4, 13.0, x))


def iris(o, P, N, uv):
    """Dark violet under the lashes, light at the bottom, as on the sheet; the pupil stays soft."""
    side = 1 if o.endswith("L") else -1
    x, y = (P[..., 0] - side * 19.8) / 5.7, (1070 - P[..., 2] - 236.9) / 7.0
    stops, cols = [-1.0, -0.5, -0.32, -0.16, 0.0, 0.14, 0.28, 0.42, 0.56, 0.7], ["241A50", "2B2262", "342E84", "3C49A6", "4B6BCB", "6496E8", "85BCF7", "AADBFC", "CAEFFE", "DDF7FF"]
    c = np.stack([np.interp(y, stops, [rgb(h)[j] for h in cols]) for j in range(3)], -1).astype(np.float32)
    c = mix(c, rgb("D4F4FF"), 0.5 * blob(x, y, 0, 0.5, 0.62, 0.26, 0.7))
    c = mix(c, rgb("20235C"), 0.65 * blob(x, y, 0, 0.08, 0.23, 0.29, 0.4))
    c = mix(c, mix(rgb("241F5A"), rgb("4F86D0"), smooth(-0.2, 0.7, y)), 0.85 * smooth(0.8, 0.95, np.hypot(x, y)))
    c = mix(c, rgb("EAF9FF"), 0.85 * blob(x, y, 0.36, 0.36, 0.1, 0.1, 0.3))
    return mix(c, rgb("FEFEFF"), blob(x, y, -0.33, -0.19, 0.17, 0.17, 0.2))


def lash(o, P, N, uv):
    x = np.abs(P[..., 0])
    return mix(rgb("5C3D55"), mix(rgb("2D2138"), rgb("221829"), smooth(24, 32, x)), smooth(10, 17, x))


FACE = {"face": face, "ear": ear, "eyewhite": eyewhite, "iris": iris, "lash": lash}


# ---------------------------------------------------------------- textures

def paint(tex):
    w, h = INFO["sizes"][tex]
    pos, nor, ids = (np.load(MAPS / f"{tex}_{n}.npy", mmap_mode="r") for n in ("pos", "nor", "ids"))
    out, cover = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32)
    mine = [o for o in OBJ if OBJ[o]["tex"] == tex]

    def region(o):
        x, y, bw, bh = OBJ[o]["box"]
        return slice(max(y - 1, 0), y + bh + 1), slice(max(x - 1, 0), x + bw + 1)

    def get(o):
        s = region(o)
        i = np.array(ids[s])
        m = (i[..., 3] > 0.5) & (np.abs(i[..., 0] * 1024 - OBJ[o]["id"]) < 0.5)
        P = (np.array(pos[s])[..., :3] - 0.5) * RANGE
        N = np.array(nor[s])[..., :3] * 2 - 1
        N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-6)
        f = m.astype(np.float32)  # carry on past the edge, so filters do not see a border
        return fill(P, f), N, i[..., 1:3], m

    if tex == "hair":
        with ThreadPoolExecutor(2) as pool:  # half of the time goes into the four views; four at once would take too much memory
            list(pool.map(hair_view, AXIS))
        painted = ((o, c) for o, c, _ in hair_all(mine, get))
    else:
        painted = ((o, {**BODY, **FACE}[OBJ[o]["kind"]](o, *get(o)[:3])) for o in mine)
    for o, c in painted:
        s = region(o)
        m = get(o)[3] if tex != "hair" else np.abs(np.array(ids[s])[..., 0] * 1024 - OBJ[o]["id"]) < 0.5
        out[s] = np.where(m[..., None], c, out[s])
        cover[s] = np.where(m, 1, cover[s])
    save(tex, fill(out, cover))


def save(tex, im):
    (ref.ROOT / "textures").mkdir(exist_ok=True)
    Image.fromarray((im.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(ref.ROOT / "textures" / f"{tex}.png")
    print("saved", tex, im.shape)


def flat():
    """One patch of 64 pixels per plain colour."""
    im = np.zeros((512, 512, 3), np.float32)
    v = np.mgrid[0:64, 0:64][0] / 64
    for i, name in enumerate(INFO["swatch"]):
        c = np.broadcast_to(rgb(FLAT[name]), (64, 64, 3))
        if name == "button":
            c = mix(rgb("E4E3ED"), rgb("F8F8FC"), smooth(0.35, 0.75, 1 - v))
        im[(i // 8) * 64:(i // 8) * 64 + 64, (i % 8) * 64:(i % 8) * 64 + 64] = c
    save("flat", im)


for t in sys.argv[1:] or ["body", "hair", "face", "flat"]:
    flat() if t == "flat" else paint(t)
