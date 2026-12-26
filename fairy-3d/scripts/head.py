"""Face, eyes, lashes, brows, mouth and ears.

The face is one formula, surface(angle, row): every row has a half width, a front, a widest place and a back.
Eye openings are cut out of it in sheet coordinates.
"""
import ear as relief
import numpy as np
from common import Z, curve, flow, mesh, ribbon, smooth, spow, tube, unit
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

CX = 265.5  # the face's own middle in the front view
WIDE = 38.0  # pixels per radian when the face is unrolled
# row, half width, y of the widest place, front (without the nose), back, row of the back, squareness of the front.
# Round the eyes and cheeks the front is squarer than an ellipse: the eyes look ahead instead of sliding round to the sides when a camera is close.
FACE = np.array([
    [163, 12, 0, -14, 12, 163, 2.0], [168, 23, 1, -28, 23, 168, 2.0], [176, 31, 1, -40.5, 33, 176, 2.1],
    [187, 33.5, -1, -49, 39, 187, 2.2], [200, 36.7, -3, -53.6, 43, 200, 2.35], [212, 39.6, -4, -55, 43, 212, 2.5],
    [222, 39.5, -6, -54, 44, 222, 2.6], [229, 38.8, -8, -52.3, 42, 229, 2.65], [233, 37.6, -10, -51.3, 40, 233, 2.65],
    [236, 36.1, -12, -50.8, 39, 236, 2.62], [240, 34.1, -15, -50.6, 36, 240, 2.58], [245, 32.3, -18.5, -50.9, 31, 245, 2.5],
    [250, 30.6, -21.5, -52.2, 22, 251, 2.4], [255, 28.7, -24, -53.1, 8, 257, 2.3], [259, 26.9, -26, -52.9, -4, 262, 2.2],
    [262, 25.0, -28, -52.3, -12, 265.5, 2.12], [266.5, 21.0, -31, -51.1, -21, 270, 2.06], [271, 16.0, -34.5, -49.5, -27.5, 273.6, 2.02],
    [275, 10.5, -37.5, -48.1, -33, 276.6, 2.0], [278.5, 5.2, -41, -46.4, -38.5, 279.3, 1.96], [280.4, 1.0, -43, -44.3, -42.4, 280.8, 1.96]])
# row, how far the middle stands out, half width of the ridge: bridge and tip of the nose, a step under it, lips, chin
NOSE = np.array([[163, 0, 4], [224, 0, 4], [230, 1.1, 4], [236, 3.3, 3.7], [240, 4.9, 3.4], [243.2, 6.7, 3.1], [246, 8.7, 2.9], [247.5, 10.0, 2.8],
                 [248.9, 10.3, 2.8], [250.4, 9.1, 3.2], [252, 7.0, 3.8], [254, 5.0, 4.5], [256, 3.6, 5.0], [258, 3.0, 5.5], [259.8, 3.1, 6.0],
                 [261.3, 3.3, 6.2], [262.5, 2.9, 6.6], [263.4, 2.3, 7.0], [264.3, 2.7, 6.4], [265.5, 3.1, 6.0], [267, 2.8, 6.2], [268.6, 2.2, 6.8], [270.4, 1.9, 7.4],
                 [272.4, 1.9, 7.8], [274.6, 2.0, 7.8], [276.6, 1.9, 7.2], [278.6, 1.3, 6.2], [280.4, 0, 5], [281, 0, 4]])

# her right eye as it is in the front view (left in the picture); the other one mirrors it
OPEN_TOP = [(253.3, 237.7), (252.2, 236.1), (250.2, 234.6), (247.4, 233.6), (243.6, 233.2), (239.8, 233.4), (237.0, 234.0), (235.0, 234.7)]
OPEN_LOW = [(235.0, 234.7), (237.0, 237.1), (239.1, 239.6), (241.0, 240.9), (243.6, 241.4), (247.2, 241.4), (250.2, 240.9), (252.2, 239.7), (253.3, 237.7)]
LASH_LOW = [(256.0, 237.6), (254, 236.7), (252.2, 236.2), (250.2, 235.0), (247.4, 234.1), (243.6, 233.7), (239.8, 233.9), (237.0, 234.5), (234.8, 234.9),
            (232.4, 234.2), (230.4, 233.5), (228.9, 232.9)]
LASH_TOP = [(256.0, 237.4), (254.2, 235.4), (252.4, 234.0), (250.2, 232.9), (247.4, 232.0), (243.6, 231.5), (239.8, 231.4), (236.6, 231.5), (233.6, 231.8),
            (231.6, 232.0), (230.1, 232.3), (228.7, 232.7)]
WEDGE_OUT = [(231.8, 233.4), (234.3, 235.6), (236.3, 237.6), (238.6, 239.8), (240.9, 241.3)]
WEDGE_IN = [(235.6, 234.0), (236.6, 235.9), (237.8, 237.8), (239.6, 239.6), (241.9, 240.9)]
IRIS = (19.8, 236.9, 5.7, 7.0)  # distance from the middle, row, half width, half height; paint.py knows it too
IRIS_Y, IRIS_TURN = -45.3, 27  # how deep the middle of the iris lies, and how far it is turned outwards


def rows_at(r):
    k = curve(FACE[:, 0], FACE[:, 1:], np.clip(r, FACE[0, 0], FACE[-1, 0]))
    n = curve(NOSE[:, 0], NOSE[:, 1:], np.clip(r, NOSE[0, 0], NOSE[-1, 0]))
    return k, n


def surface(angle, row, lift=0.0):
    """angle 0 = middle of the face, +-90 degrees = the side, 180 = back (radians); returns points in body pixels."""
    a, r = np.broadcast_arrays(np.asarray(angle, float), np.asarray(row, float))
    shape = a.shape
    a, r = a.ravel(), r.ravel()
    k, n = rows_at(r)
    w, yw, front, back, rb, sq = k.T
    s, c = np.sin(a), np.cos(a)
    ahead = c > 0
    e = 2 / np.where(ahead, sq, 2.2)
    x = w * spow(s, e)
    y = yw + np.where(ahead, front - yw, back - yw) * np.abs(spow(c, e))
    y = y - np.where(ahead, n[:, 0] * np.exp(-np.abs(x / n[:, 1]) ** 1.7), 0)
    y = y + np.where(ahead, 3 * smooth(18, 30, np.abs(x)) * np.abs(c) ** 0.5 * np.exp(-((r - 236.5) / 7) ** 2), 0)  # the outer corners of the eyes lie further back, so there is an eye to see from the side
    z = Z(np.where(ahead, r, r + (rb - r) * np.abs(c) ** 0.8))
    P = np.stack([x, y, z], 1)
    if np.any(lift):
        d = 0.02
        du = surface(a + d, r) - surface(a - d, r)
        dv = surface(a, np.minimum(r + 0.4, 280)) - surface(a, r - 0.4)
        nrm = unit(np.cross(dv, du))
        nrm = np.where((nrm @ [0, -1, 0.0])[:, None] < 0, -nrm, nrm)
        P = P + nrm * np.broadcast_to(np.asarray(lift, float), shape).ravel()[:, None]
    return P.reshape(shape + (3,))


def angle_at(x, row):
    """The angle where the face passes through x (distance from its middle) in the front view."""
    x, row = np.asarray(x, float), np.asarray(row, float)
    k, _ = rows_at(row.ravel())
    w, sq = k[:, 0].reshape(row.shape), k[:, 5].reshape(row.shape)
    q = np.clip(np.abs(x) / w, 0, 0.9999)
    return np.sign(x) * np.arcsin(q ** (sq / 2))


def on_face(pts, lift=0.0, side=1):
    """Sheet points (x, row) of the front view -> body pixels on the face. side = -1 mirrors to her left."""
    p = np.asarray(pts, float)
    x = (p[..., 0] - CX) * side
    return surface(angle_at(x, p[..., 1]), p[..., 1], lift)


def inside(P, poly):
    """Which points lie inside a closed polygon (even-odd rule)."""
    a, b = poly, np.roll(poly, -1, 0)
    x, y = P[:, :1], P[:, 1:2]
    cross = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        at = (b[:, 0] - a[:, 0]) * (y - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0]
    return (cross & (x < at)).sum(1) % 2 == 1


def dense(pts, n):
    p = np.asarray(pts, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return flow(t, p, np.linspace(0, t[-1], n))


def opening():
    return np.concatenate([dense(OPEN_TOP, 22)[:-1], dense(OPEN_LOW, 26)[:-1]])


def face_mesh():
    """Triangles over the unrolled face, with the two eye openings left out."""
    holes = []
    for side in (1, -1):
        p = opening()
        a = angle_at((p[:, 0] - CX) * side, p[:, 1])
        holes.append(np.stack([a * WIDE, p[:, 1]], 1))
    pts = []
    edge = np.pi * WIDE
    for r in np.linspace(163, 280.4, 42):
        pts += [(a, r) for a in np.linspace(-edge, edge, 60)]
    for r in np.linspace(226, 280.4, 48):
        pts += [(a, r) for a in np.linspace(-58, 58, 105)]
    small = len(pts)
    for r in np.linspace(243.5, 280.4, 54):  # nose and lips
        pts += [(a, r) for a in np.linspace(-13, 13, 29)]
    pts = np.array(pts)
    keep = np.ones(len(pts), bool)
    for h in holes:
        d = np.min(np.linalg.norm(pts[:, None] - h[None], axis=2), axis=1)
        keep &= (d > 0.55) & ~inside(pts, h)
    fine = (np.abs(pts[:, 0]) <= 58.01) & (pts[:, 1] >= 226)
    coarse, middling = np.arange(len(pts)) < 42 * 60, np.arange(len(pts)) < small
    keep &= ~(coarse & fine & (np.abs(pts[:, 0]) < 57) & (pts[:, 1] > 227))
    keep &= ~(middling & (np.abs(pts[:, 0]) < 13.5) & (pts[:, 1] > 243.1))
    pts = pts[keep]
    V = [Vector(p) for p in pts]
    loops = []
    for h in holes:
        loops.append(list(range(len(V), len(V) + len(h))))
        V += [Vector(p) for p in h]
    vs, _, fs, _, _, _ = delaunay_2d_cdt(V, [], loops, 0, 1e-4)
    P = np.array([tuple(v) for v in vs])
    F = np.array([f for f in fs])
    mid = P[F].mean(1)
    keep = ~np.any([inside(mid, h) for h in holes], axis=0)
    F = F[keep]
    # every triangle turns the same way in the plane; make it face outwards
    d1, d2 = P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]
    ccw = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0] > 0
    F = np.where(ccw[:, None], F[:, ::-1], F)
    return P, F


def patch(name, low, top, mat, lift, cols=7, n=34, side=1):
    """A strip between two lines of the front view. Its outer end leaves the face instead of bending round the temple."""
    a, b = dense(low, n), dense(top, n)
    s = np.linspace(0, 1, cols)[None, :, None]
    G2 = a[:, None] * (1 - s) + b[:, None] * s
    out = np.maximum(CX - G2[..., 0] - 31.5, 0)
    near = G2.copy()
    near[..., 0] += out
    G = on_face(near, np.broadcast_to(np.asarray(lift(np.linspace(0, 1, n)))[:, None], G2.shape[:2]), 1)
    G += out[..., None] * np.array([-1, 0.9, 0])
    if side < 0:
        G = G * [-1, 1, 1]
    return tube(name, G, mat, closed=False, flip=side < 0, no_outline=True)


def eye(side):
    """side 1 = her right eye, on the left in the picture."""
    tag = "R" if side > 0 else "L"
    m = np.array([side, 1, 1])  # everything is made for her right eye and mirrored
    made = []
    x0, r0, rx, ry = IRIS
    middle = np.array([-x0, IRIS_Y, float(Z(r0))])

    def plate(name, G, X, H, mat, uv):
        """Disc-like grid of points; X, H = offsets across and up, rows from the rim to the middle."""
        G = G * m
        M, N = X.shape
        F = [(i * N + j, i * N + (j + 1) % N, (i + 1) * N + (j + 1) % N, (i + 1) * N + j) for i in range(M - 1) for j in range(N)]
        F.append(tuple((M - 1) * N + j for j in range(N)))
        P = G.reshape(-1, 3)
        a, b, c = P[list(F[0][:3])]
        if np.cross(b - a, c - a)[1] > 0:
            F = [f[::-1] for f in F]
        U = np.stack([X / uv[0] / 2 + 0.5, H / uv[1] / 2 + 0.5], -1).reshape(-1, 2)
        ob = mesh(name, P, F, [[tuple(U[i]) for i in f] for f in F], mat)
        ob["no_outline"] = True
        made.append(ob)

    a = np.arange(44) * 2 * np.pi / 44
    s = np.linspace(1, 0.12, 7)[:, None]
    X, H = 1.5 + np.cos(a) * 11.5 * s, np.sin(a) * 8.5 * s  # a little larger than the opening; the white follows the skin close behind it, so none of the lid shows from the side
    plate(f"eyewhite.{tag}", on_face(np.stack([CX - x0 - X, r0 - H], -1), -0.4 - 2.9 * np.exp(-(X / 6.5) ** 2)), X, H, "sclera", (13, 8.5))
    turn = np.radians(IRIS_TURN)
    along, ahead = np.array([-np.cos(turn), np.sin(turn), 0]), np.array([-np.sin(turn), -np.cos(turn), 0])  # across the eye outwards, and where it looks
    X, H = np.cos(a) * rx / np.cos(turn) * s, np.sin(a) * ry * s
    low = np.clip((-H / ry - 0.55) / 0.2, 0, 1)  # what lies below the lid stays behind the skin, also where that bends back
    deep = 0.5 * (1 - s ** 2) + low * (2.4 + 2.5 * np.clip(X / rx, 0, 1))
    plate(f"iris.{tag}", middle + along * X[..., None] + np.array([0, 0, 1.0]) * H[..., None] - ahead * deep[..., None], X, H, "iris", (rx / np.cos(turn), ry))

    # the edge of the lid, so there is no gap between skin and eye
    p = opening()
    edge = on_face(p, 0.0, 1)
    rim = np.array([edge, edge + [0, 5.0, 0]]) * m
    made.append(tube(f"eyerim.{tag}", rim, "lidrim", flip=side < 0, no_outline=True))
    # lashes stand off the face towards the outer end
    made.append(patch(f"lash.{tag}", LASH_LOW, LASH_TOP, "lash", lambda t: 0.5 + 0.9 * t, side=side))
    made.append(patch(f"lashwedge.{tag}", WEDGE_OUT, WEDGE_IN, "lash", lambda t: 1.0 - 0.5 * t, side=side))
    lines = [("lid", [(251.6, 240.6), (247.4, 241.6), (243.4, 241.6), (240.2, 241.1)], "faintline", 0.5),
             ("crease", [(253.6, 231.6), (250, 229.7), (246, 229.0), (241, 229.2)], "faintline", 0.5),
             ("brow", [(256.6, 217.6), (251, 216.5), (243, 216.2), (235.6, 217.0)], "browline", 0.6)]
    for name, pts, mat, w in lines:
        q = dense(pts, 22)
        P = on_face(q, 0.0, side)
        N = unit(on_face(q, 1.0, side) - P)
        made.append(ribbon(f"{name}.{tag}", P, N, mat, width=w, lift=0.22))
    return made

def ear(side):
    a = np.arange(60) * 2 * np.pi / 60
    out = np.stack([np.cos(a), np.sin(a)], -1) * np.interp(a, relief.TURNS, relief.RADIUS, period=2 * np.pi)[:, None]
    G = []
    for t in (0.5, 0.8, 0.95, 1.0, 0.96, 0.9, 0.83, 0.75, 0.67, 0.58, 0.49, 0.4, 0.3, 0.2, 0.1):
        y, row = (relief.MID + out * t).T
        G.append(np.stack([relief.height(y, row), y, Z(row)], -1))
    front = G[3][:, 0]
    G[0][:, 0], G[1][:, 0], G[2][:, 0] = np.minimum(front - 4, 33), front - 2.6, front - 1.1  # behind the rim it goes back to the head
    G = np.array(G)[:, ::-1] if side > 0 else np.array(G) * [-1, 1, 1]
    ob = tube(f"ear.{'L' if side > 0 else 'R'}", G, "skin", cap=(False, True))
    line = ob.vertex_groups.new(name="line")  # only the rim has an outline, and none in front, where it grows out of the cheek
    w = np.outer([0, 0.5, 1, 1, 0.9, 0.5] + [0] * 9, smooth(-0.9, -0.55, np.cos(a - 0.35)))
    for i, k in enumerate((w[:, ::-1] if side > 0 else w).ravel()):
        line.add([i], float(k), "REPLACE")
    return ob


def build():
    P, F = face_mesh()
    V = surface(P[:, 0] / WIDE, P[:, 1])
    low = np.flatnonzero(P[:, 1] > 280.39)  # close the tip of the chin, or its outline has a hole
    low = low[np.argsort(P[low, 0])]
    F = np.concatenate([F, np.stack([low[:-1], low[1:], np.full(len(low) - 1, len(V))], 1)[:, ::-1]])
    V, P = np.concatenate([V, [[0, -43.2, Z(281)]]]), np.concatenate([P, [[0, 280.4]]])
    u = (P[:, 0] / (np.pi * WIDE) + 1) / 2
    v = 1 - (P[:, 1] - 163) / 117.4
    ob = mesh("face", V, F, [[(u[i], v[i]) for i in f] for f in F], "skin")
    line = ob.vertex_groups.new(name="line")  # finer at the nose, or it turns into a black hook when the head is turned
    under = np.abs(P[:, 0]) - 59
    fold = 1 - 0.95 * np.exp(-(under / np.where(under > 0, 4 + 31 * smooth(270, 275, P[:, 1]), 4)) ** 2) * smooth(269, 273, P[:, 1])  # and none in the fold beside the chin, where it would come through
    fold = fold * (1 - smooth(4, 7, np.abs(V[:, 0])) * smooth(20, 15, np.abs(V[:, 0])) * smooth(228, 233, P[:, 1]) * smooth(262, 256, P[:, 1]))  # nor beside the nose, where it would cross the cheek in the side view
    for i, w in enumerate(fold * (1 - 0.55 * np.exp(-(V[:, 0] / 5) ** 2) * smooth(234, 241, P[:, 1]) * smooth(260, 254, P[:, 1]))):
        line.add([i], float(w), "REPLACE")
    made = [ob]
    for side in (1, -1):
        made += eye(side)
        made.append(ear(side))
    q = dense([(261.6, 264.3), (263.4, 263.5), (265.6, 263.2), (267.8, 263.5), (269.6, 264.3)], 18)  # one short line that turns down at both ends
    A = on_face(q)
    made.append(ribbon("mouth", A, unit(on_face(q, 1.0) - A), "mouthline", width=0.5, lift=0.2))
    return made
