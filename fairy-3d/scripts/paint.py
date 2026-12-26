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
import ear as ear_shape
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

HAIR_FROM = {"front": "front", "left": "left2", "right": "right2", "back": "back2"}  # the picture the hair takes its colours from
PLATES_FROM = {"front": "front", "left": "left", "right": "right", "back": "back2"}  # and the one its floating plates were traced from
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


# colour of the hair by height: seen from behind (medians of the second sheet), and in the shade behind the arms, seen from the front
TONE = np.array([200, 220, 240, 260, 280, 300, 320, 340, 360, 400, 440, 460, 480, 500, 520, 540, 560, 600]), np.array([rgb(h) for h in (
    "E6E6ED", "E3E3EB", "DEE1EA", "D9DBE7", "D3D5E2", "D6D8E5", "DCDEE9", "DFE1EA", "E1E2EB", "E3E3EC", "DFE1EB", "D7DDEA", "CCDAEA", "B9D5EC", "A7CCEA", "A5D2F1", "A5D5F5", "A6D0F0")])
SHADE = np.array([230, 290, 350, 400, 440, 480, 515, 540, 565, 600]), np.array([rgb(h) for h in ("CBC8E3", "B6B3D5", "AAA8CD", "A6A5C9", "A3A5CC", "A2ACD8", "A2B1E0", "9FB3E4", "9DB8EB", "92B7F2")])


def by_row(table, row):
    return np.stack([np.interp(row, table[0], table[1][:, j]) for j in range(3)], -1)


@lru_cache(None)
def hair_view(view):
    """The view with nothing but hair on it, and without its drawn lines."""
    c, a = (k[:HAIR_END] for k in picture(HAIR_FROM[view]))
    plain, _ = unlined(c)
    ids = cv2.resize(seen(view)[1], (c.shape[1], H_CANVAS * CK), interpolation=cv2.INTER_NEAREST)[:HAIR_END]
    row = ref.TOP + np.arange(c.shape[0])[:, None] / CK
    if view in ("front", "back"):  # the model's hair is a little wider or narrower than in the picture
        X, Y = np.meshgrid(np.arange(c.shape[1], dtype=np.float32), np.arange(c.shape[0], dtype=np.float32))
        k = widen(row)
        X = (X - ref.HALF_W * CK) * (k if view == "back" else 1 / k) + ref.HALF_W * CK
        ids = cv2.remap(ids.astype(np.float32), X.astype(np.float32), Y, cv2.INTER_NEAREST).astype(np.int32)
    others = (ids > 0) & ~np.isin(ids, [i for i, n in NAMES.items() if n.split(".")[0] in ("hair", "tiles")])
    r, b = c[..., 0], c[..., 2]
    g = c[..., 1]
    bad = spread(a < 0.98, 21) | spread(others, 15) | spread(plates(c) & (view != "front"), 15) | spread((lum(c) < 0.4) | (r - b > 0.0) | ((b - r > 0.2) & (row < 262)), 9)
    if view != "front":  # paper seen between the strands, and the glow of the star
        bad |= spread((b - np.maximum(r, g) < 0.02) & (lum(c) < 0.86), 13) | spread((g - r > 0.04) & (row < 262), 13)
    bare = crisp(cv2.GaussianBlur(fill(plain, (~bad).astype(np.float32)), (0, 0), 1.0), 3)
    if view != "front":  # the second sheet is paler than the first: more depth between light and shade; the side views take the blue of the back
        n, L = (~bad).sum(1, keepdims=True).astype(np.float32), lum(bare)
        mean = (L * ~bad).sum(1, keepdims=True) / np.maximum(n, 1)
        known = smooth(0.02, 0.25, cv2.GaussianBlur((~bad).astype(np.float32), (0, 0), 8 * CK)) * smooth(15 * CK, 40 * CK, n)  # far from all hair only the tone of the row is left
        deep = 1.4 * known * (L / np.maximum(mean, 0.1) - 1)
        bare = (by_row(TONE, row) * (1 + deep[..., None] * np.array([1, 0.97, 0.6]))).clip(0.05, 1).astype(np.float32)  # the shade is lavender
    return bare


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
        total += at(hair_view(v), x + ref.HALF_W, y, CK) * w[..., None]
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
    soft = np.where(left[..., None], *(at(cv2.GaussianBlur(hair_view(v), (0, 0), 4 * CK), place(P, v)[0] + ref.HALF_W, place(P, v)[1], CK) for v in ("left", "right")))
    return mix(c, soft, smooth(300, 262, row) * smooth(200, 212, row) * smooth(36, 41, np.abs(P[..., 0])))


# lines on the top of the hair: angle from the middle of the back to her left, strength, how far from the crown it starts and ends. Those at the back run on into the edges of the strands
CROWN = ((-14.7, 0.9, 9, 99), (15.7, 0.9, 11, 99), (20.6, 0.6, 26, 99), (-34.6, 0.6, 13, 99), (35.5, 0.6, 17, 99), (-47, 0.4, 24, 99), (48, 0.4, 21, 99), (-66, 0.35, 10, 99), (69, 0.35, 12, 99),
         (-95, 0.5, 8, 40), (101, 0.5, 9, 36), (-128, 0.35, 12, 34), (137, 0.35, 10, 30))


def crown(P, N):
    """The smooth top of the hair."""
    total, W = np.zeros(P.shape, np.float32), np.zeros(P.shape[:2], np.float32)
    for v in AXIS:
        ax, sign = AXIS[v]
        w = smooth(0.25, 0.8, N[..., ax] * sign) ** 2
        if v == "front":  # above the stars it sees nothing behind the headband
            w = w * np.maximum(smooth(-10, -20, P[..., 1]), smooth(198, 206, 1070 - P[..., 2]))
        x, y = place(P, v)
        if v == "back":  # it shows in the gap between the two middle strands; what the picture has beside the gap belongs to them
            y = np.minimum(y, 306 - ref.TOP)
            gap = np.interp(y + ref.TOP, [215, 245, 277, 304], [60, 14, 12, 8])
            x = x.clip(-gap, gap)
        total += at(hair_view(v), x + ref.HALF_W, y, CK) * w[..., None]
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
        turn = np.arctan2(x, P[..., 1] + 12)  # the lining: loose folds, and the seam of the hem
        lining = mix(rgb("8D8BAF"), rgb("BCBAD5"), smooth(480, 630, row))
        lining = mix(lining, rgb("9A98BD"), 0.6 * smooth(0.1, 0.8, np.sin(11 * turn + 1.5 * np.sin(4 * turn))) * smooth(490, 560, row))
        hem = np.interp(np.degrees(np.abs(turn)), [0, 45, 65, 90, 110, 130, 150, 180], [620, 623, 623.6, 621.6, 621.6, 623.6, 626.2, 628])
        lining = mix(lining, rgb("7E7CA1"), 0.7 * smooth(0.6, 0.25, np.abs(hem - 6 - row)))
        rule = np.where(inside[..., None], lining, rule)
        w = np.where(inside, 0, w)
    c = mix(rule, c, smooth(0.01, 0.6, w))
    if o in ("coat", "panel.top"):  # soft shade under the bust, which climbs towards the arm
        y = P[..., 1]
        edge = np.interp(y, [-60, -50, -40, -32, -25, -18], [396, 395, 391, 385, 377, 368]) + 1.2 * np.sin(0.4 * y + 0.13 * x)
        c = mix(c, rgb("BDBBD6"), (0.15 + 0.4 * smooth(-0.92, -0.55, N[..., 1])) * smooth(edge - 2, edge + 7, row) * smooth(430, 408, row) * smooth(0.45, 0.2, N[..., 1]))
    return c


def stocking(o, P, N, uv):
    c, w = project(P, N, "stocking")
    m = w > 0.2
    c = brushed(c, m, uv[..., 0] * 2 - 1, uv[..., 1], float(np.ptp(P[..., 2])), 48)
    row = 1070 - P[..., 2]  # the hem
    return mix(c, rgb("20202B"), 0.55 * smooth(0.9, 0.4, np.abs(row - 651.5))) + 0.03 * (smooth(1.2, 0.7, np.abs(row - 653.4)))[..., None]


def sweater(o, P, N, uv):
    """The black top. Under the coat, where only a look from below reaches, blue seams run down beside the tummy, which rounds out softly."""
    x, row = np.abs(P[..., 0]), 1070 - P[..., 2]
    c = mix(rgb("1C1C27"), rgb("363647"), smooth(-0.1, 0.8, shade(N, (0, -0.8, -0.3))))
    front = smooth(-0.45, -0.85, N[..., 1])
    c = mix(c, rgb("5E5E7C"), 0.75 * front * np.maximum(blob(x, row, 9, 484, 8, 28, 1.3), 0.8 * blob(x, row, 0, 499, 17, 6.5, 1.2)))  # light on the tummy, softly parted in the middle
    c = mix(c, rgb("1E1E2A"), 0.7 * front * np.maximum(0.8 * blob(x, row, 0, 462, 1.5, 22, 1.3), blob(x, row, 0, 488, 1.6, 2.8, 0.8)))
    c = mix(c, rgb("191923"), 0.6 * smooth(12, 0, np.abs(row - np.interp(x, [0, 20, 45], [418, 424, 436]))))  # under the ribs
    seam = np.interp(row, np.arange(335, 507, 9.5), np.convolve(np.r_[[31] * 3, 31, 32, 33, 33.5, 34, 33.5, 32, 30, 28, 26, 24, 22.5, 21.6, 21.3, 21.6, 22.5, 23.5, 24.5, [25] * 3], np.ones(5) / 5, "valid")[:19])
    c = mix(c, mix(rgb("191923"), rgb("292939"), smooth(-0.2, 0.7, shade(N))), smooth(400, 362, row))
    return mix(c, rgb(FLAT["blue"]), smooth(1.1, 0.7, np.abs(x - seam)) * smooth(333, 336, row) * (N[..., 1] < 0))


def shorts(o, P, N, uv):
    x, row = np.abs(P[..., 0]), 1070 - P[..., 2]
    c = mix(rgb("20202C"), rgb("3B3B4D"), smooth(-0.2, 0.8, shade(N, (0, -0.75, -0.35))))
    c = mix(c, rgb("1A1A24"), 0.6 * smooth(7, 0, np.abs(row - np.interp(x, [14, 40, 66], [581, 566, 543]))))  # where the leg begins
    line = np.maximum(smooth(0.8, 0.4, x) * smooth(566, 556, row) * (o == "shorts"), smooth(0.7, 0.35, np.minimum(np.abs(row - 507.5), np.abs(row - 609))))  # seams: in the middle, waistband, hems
    return mix(c, rgb("14141C"), 0.9 * line)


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
    c = mix(dark, np.broadcast_to(rgb("F0E1DD"), P.shape), smooth(-0.3, 0.3, row - low))
    c = mix(c, rgb("FBF1EE"), 0.8 * smooth(2.2, 0.6, np.abs(row - 638.6)) * smooth(0.5, 0.8, shade(N, (0.1 * np.sign(P[..., 0]).mean(), -0.9, 0.35))))  # light on the flesh above the stocking
    return mix(c, rgb("DDB0A7"), 0.75 * smooth(640.8, 644.4, row))  # and the soft shade where it is pressed in


def stroke(x, y, points, half):
    """A line through points, thin at its ends."""
    p = np.array(points, np.float32)
    d = np.diff(p, axis=0)
    s = np.r_[0, np.cumsum(np.hypot(*d.T))]
    best, place = np.full(x.shape, 9e9, np.float32), np.zeros(x.shape, np.float32)
    for i in range(len(d)):
        k = np.clip(((x - p[i, 0]) * d[i, 0] + (y - p[i, 1]) * d[i, 1]) / (d[i] @ d[i]), 0, 1)
        far = np.hypot(x - p[i, 0] - k * d[i, 0], y - p[i, 1] - k * d[i, 1])
        place = np.where(far < best, (s[i] + k * (s[i + 1] - s[i])) / s[-1], place)
        best = np.minimum(far, best)
    return smooth(half + 0.2, half - 0.2, best + half * (1 - np.sin(np.pi * place)) ** 2)


# lines of the palm on the second sheet: how far from the wrist, how far towards the index finger
PALM_LINES = [[(30.6, 2.7), (28.8, 0.2), (27.1, -2.7), (25.8, -5.6), (24.8, -8.2), (23.4, -13.2)], [(28.7, 11.4), (28.1, 9.0), (27.3, 6.6), (25.2, 2.0), (22.6, -2.7)],
              [(24.0, 13.5), (23.3, 10.5), (21.5, 7.0), (18.4, 4.3), (14.9, 2.5), (10.7, 1.4)]]


def hand(o, P, N, uv):
    """The back light, with nails and knuckles; the palm warmer, with its lines; the fingers lie in the shade of the one before them."""
    side, own = 1 if o.endswith("L") else -1, OBJ[o]["hand"]
    row = 1070 - P[..., 2]
    base, warm, dark, line = rgb("F4E5E1"), rgb("EFD6D0"), rgb("CFABAC"), rgb("B4857F")
    start, along, across, palm = np.array(own["palm"], np.float32)
    t, u, inner = (P - start) @ along, (P - start) @ across, N @ palm
    far = np.full((5, *row.shape), 9e9, np.float32)  # from the bones of each finger
    s, wide, lean, left = (np.zeros((5, *row.shape), np.float32) for _ in range(4))  # way along it, to its side, 1 on its soft side, way to the tip
    for i, J in enumerate(np.array(own["fingers"], np.float32)):
        axis = np.cross(J[1] - J[0], J[3] - J[2])
        axis /= np.linalg.norm(axis)
        done, whole = 0, np.linalg.norm(np.diff(J, axis=0), axis=1).sum()
        for a, b in zip(J, J[1:]):
            long = np.linalg.norm(b - a)
            d = (b - a) / long
            k = (P - a) @ d
            q = P - a - k.clip(0, long)[..., None] * d
            r = np.linalg.norm(q, axis=-1)
            near = r < far[i]
            for keep, new in ((far, r), (s, done + k), (wide, q @ axis), (lean, q @ np.cross(axis, d) / np.maximum(r, 1e-3)), (left, whole - done - k)):
                keep[i] = np.where(near, new, keep[i])
            done += long
    which = far.argmin(0)
    s, wide, lean, left = (np.take_along_axis(a, which[None], 0)[0] for a in (s, wide, lean, left))
    next_to = np.sort(far, 0)[1]
    c = mix(warm, base, smooth(-0.3, 0.3, N[..., 0] * side * 0.8 - N[..., 1] * 0.45 + N[..., 2] * 0.35))
    on, soft = smooth(0, 6, s), smooth(0, 0.5, lean)  # on a finger, its soft side
    behind = on * (which > 0) * (which < 4)
    c = mix(c, dark, 0.75 * behind * smooth(0.1, 0.6, -N[..., 1]))
    c = mix(c, dark, 0.7 * behind * smooth(640.5, 643.5, row + 0.25 * (P[..., 1] + 12)) * smooth(-0.1, 0.3, N[..., 0] * side))
    c = mix(c, dark, 0.55 * smooth(5.2, 3.2, next_to))
    pads = np.maximum(smooth(15, 0, np.hypot(t - 12, u - 9)), smooth(13, 0, np.hypot(t - 15, u + 10)))
    c = mix(c, rgb("E9BDB4"), 0.45 * np.maximum(on * soft * smooth(6, 1, left), pads * smooth(0.2, 0.7, inner)))
    for points in PALM_LINES:
        c = mix(c, line, 0.7 * smooth(0.25, 0.5, inner) * ((s < 4) | (which == 4)) * stroke(t, u, points, 0.34))
    J = np.array([[np.linalg.norm(J[1] - J[0]), np.linalg.norm(J[1] - J[0]) + np.linalg.norm(J[2] - J[1])] for J in np.array(own["fingers"], np.float32)])[which]
    fold = np.minimum(np.abs(s - J[..., 0]), np.abs(s - J[..., 1]))
    c = mix(c, line, 0.45 * soft * smooth(0.42, 0.12, fold + 0.04 * wide ** 2))
    c = mix(c, line, 0.4 * smooth(0.4, 0.8, lean) * (which < 4) * smooth(0.42, 0.12, np.abs(s - 5.6 + 0.05 * wide ** 2)))
    back = smooth(-0.1, -0.5, lean)
    c = mix(c, line, 0.3 * back * (which < 4) * smooth(0.4, 0.12, np.abs(np.abs(s - J[..., 0]) - 0.55)) * smooth(1.6, 0.8, np.abs(wide)))
    c = mix(c, line, 0.35 * back * (which < 3) * smooth(0.4, 0.12, np.abs(np.abs(wide) - 0.9)) * smooth(-3.4, -2.4, s) * smooth(0.6, -0.4, s))
    big = np.array([1, 1.02, 0.97, 0.85, 1.25])[which]
    nail = (np.abs(left - 1.0 - 2.0 * big) / (2.0 * big)) ** 2.6 + (np.abs(wide) / (1.6 * big)) ** 2.6
    c = mix(c, rgb("D3A29B"), 0.8 * back * smooth(1.5, 1.2, nail))
    return mix(c, mix(rgb("F7DFD9"), rgb("FFF6F3"), smooth(0.9, 0.5, np.abs(wide / big + 0.5))), back * smooth(1.1, 0.85, nail))


BODY = {"coat": coat, "stocking": stocking, "boot": boot, "sole": sole, "skin": skin, "hand": hand, "sweater": sweater, "shorts": shorts}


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
def raw(view):
    """The view as it is on the sheet, floating plates too. Front: only the blue of the shards, which carry on under the arms and the skirt of the model."""
    im = np.array(ref.view(PLATES_FROM[view], 1))[:HAIR_END // CK].astype(np.float32) / 255
    c, ok = im[..., :3], im[..., 3] > 0.5
    if view == "front":
        ok &= ~spread((c[..., 2] - c[..., 0] < 0.2) | (lum(c) < 0.5), 5)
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
        out = np.where((N[..., ax] * sign > 0.7)[..., None], at(raw(v), x + ref.HALF_W, y, CK), out)
    return out


def hair_all(objects, get):
    """All strands together: where no view shows a strand it takes the mean colour of its height."""
    work, stat = {}, {0: [], 1: []}
    for o in objects:
        P, N, uv, m = get(o)
        if o.startswith("tiles"):
            yield o, plate(P, N), None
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
                far = np.interp(row, [330, 345, 383, 405, 430, 478, 506, 540, 565], [82, 92, 118, 132, 148, 164, 170, 166, 155])
                c = mix(c, by_row(SHADE, row), np.maximum(inner, smooth(0.05, -0.15, N[..., 1])) * smooth(far + 6, far - 6, np.abs(P[..., 0])))
            if o.startswith("hair.flank"):  # from the front only its edge shows, in the shade as well
                c = mix(c, by_row(SHADE, row), smooth(0, -0.35, N[..., 1]))
            if o[:11] in ("hair.back.H", "hair.back.K"):  # they start in the colour of what they lie on
                c = mix(c, rgb("C9C9E1"), smooth(280, 258, row))
            if o.startswith("hair.back.K"):  # the loose strand turns its shaded side out where it swings back
                c = mix(c, rgb("ADAED0"), 0.85 * smooth(356, 380, row))
            if o.startswith("hair.wisp"):
                c = mix(c, rgb("CBCCE3"), 0.7)
            if o.startswith("hair.side"):  # white from the front down to the tip, but from the side as blue as the hair beside it
                c = mix(c, by_row(TONE, row) * (lum(c) / lum(by_row(TONE, row))).clip(0.86, 1.06)[..., None], smooth(-0.45, -0.1, N[..., 1]) * smooth(425, 480, row))
            if o == "hair.side.S3'":  # too narrow to survive the cleaning of the view
                c = mix(c, rgb("DEDDEF"), 0.7)
            c = drawn(o, c, P, m & ~inner, s, uv[..., 1], row)
        else:
            c, w = crown(P, N)
            c = mix(brushed(c, m & (w > 0.4), uv[..., 0] * 2 - 1, uv[..., 1], 90.0, 72), c, smooth(0.45, 0.8, N[..., 1]))
            c = mix(beside_star(c, P, row), by_row(SHADE, row), 0.6 * smooth(312, 352, row))
            a = uv[..., 0] * 2 * np.pi
            c = mix(c, rgb("F7F8FE"), 0.6 * smooth(3.6, 2.4, np.abs(row - 199 + 15 * np.minimum((P[..., 0] / 50) ** 2, 1) - 1.5 * np.sin(9 * a) - 0.9 * np.sin(23 * a))))
            far = np.hypot(P[..., 0], P[..., 1] + 6.5)
            for deg, much, start, end in CROWN:
                off = far * np.abs((a - np.radians(deg) + np.pi) % (2 * np.pi) - np.pi)
                c = mix(c, rgb("716E94"), much * smooth(0.36, 0.06, off) * smooth(start, start + 25, far) * smooth(end, end - 12, far) * smooth(199, 191, row))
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
            tone = 1 + 0.012 * np.interp(a, np.linspace(-180, 180, 73), np.r_[(e := rng.uniform(-1, 1, 72)), e[0]])
        rule = (rule * tone[..., None]).clip(0, 1).astype(np.float32)
        c = mix(rule, c, smooth(0.02, 0.35, w))
        if o.startswith("hair.in"):  # the hair behind the arms lies in the shade
            near = o[:8] in ("hair.in1", "hair.in2", "hair.in7")
            c = by_row(SHADE, row)
            if not near:  # those that look to the front are as light as the hair beside them from the side and from behind
                c = mix(c, by_row(TONE, row) * 0.97, smooth(-0.35, 0.05, get(o)[1][..., 1]) * smooth(1, 0.7, np.abs(s)))
            c = drawn(o, c * (tone * (1 + 0.05 * s))[..., None], P, m & ~inner, s, uv[..., 1], row)
            if near:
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
    c = mix(c, rgb("E2C6C0"), 0.2 * blob(x, row, 2.0, 248.3, 0.55, 2.0, 0.7))
    c = mix(c, rgb("DDB9B4"), 0.55 * blob(x, row, 0, 251.4, 2.3, 1.1, 0.7))  # under the nose
    return mix(c, rgb("E7C5BF"), 0.5 * blob(x, row, 0, 268.4, 3.4, 1.1, 0.8))  # under the lower lip


@lru_cache(None)
def ear_drawing(k=24):
    """Skin, shaded where the ear turns away from the light and where it lies deep; -8..12 across and rows 219..256, k pixels per sheet pixel."""
    y, row = np.meshgrid(np.arange(-8, 12, 1 / k), np.arange(219, 256, 1 / k))
    h = ear_shape.height(y, row).astype(np.float32)
    dy, dr = cv2.GaussianBlur(np.gradient(h, 1 / k, axis=1), (0, 0), 0.12 * k), cv2.GaussianBlur(np.gradient(h, 1 / k, axis=0), (0, 0), 0.12 * k)
    lit = (0.75 + 0.45 * dy + 0.55 * dr) / np.sqrt(1 + dy ** 2 + dr ** 2)  # from above and a little from the front
    t, _ = ear_shape.around(y, row)
    deep = cv2.GaussianBlur(h, (0, 0), 2.6 * k) - h
    c = np.broadcast_to(rgb("F6E9E5"), (*h.shape, 3))
    c = mix(c, rgb("E9CBC5"), smooth(0.62, 0.5, lit) * smooth(1.0, 0.9, t))
    c = mix(c, rgb("DDB3AD"), smooth(-0.1, 0.35, deep) * smooth(0.93, 0.85, t))
    c = mix(c, rgb("C48F8B"), smooth(0.75, 1.5, deep) * smooth(0.9, 0.8, t))
    return mix(c, rgb("9C6F6D"), 0.7 * smooth(0.34, 0.2, lit) * smooth(0.93, 0.86, t)).astype(np.float32)


def ear(o, P, N, uv):
    """Its front is painted from its shape (ear.py); behind it lies in the shade."""
    side, row = 1 if o.endswith("L") else -1, 1070 - P[..., 2]
    return mix(rgb("DDBBB6"), at(ear_drawing(), P[..., 1] + 8, row - 219, 24), smooth(-0.25, 0.1, N[..., 0] * side))


def eyewhite(o, P, N, uv):
    x, row = np.abs(P[..., 0]), 1070 - P[..., 2]
    c = mix(rgb("BBB7D8"), rgb("F7F6FC"), smooth(232.8, 236.4, row))  # in the shade of the lashes
    return mix(rgb("EBD0CA"), c, smooth(10.4, 12.0, x))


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
        if tex == "body":  # the slow half of it, one view on each thread
            with ThreadPoolExecutor(3) as pool:
                list(pool.map(lambda v: [clean(v, g) for g in ("coat", "sleeve", "stocking", "boot") if v in ("left", "right") or g == "stocking" or v == "front" and g != "boot"], AXIS))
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
