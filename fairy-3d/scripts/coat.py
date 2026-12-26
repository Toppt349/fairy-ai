"""Double-breasted coat: body, skirt, front panel, collar, lapels, sleeves, cuffs, belt, buttons, pocket."""
import numpy as np
from common import (
    FX,
    LY,
    Caster,
    Z,
    angles,
    curve,
    disc,
    flow,
    keyed_ring,
    mirror_x,
    normals,
    ribbon,
    ring,
    skin,
    slab,
    smooth,
    tube,
    unit,
)

N = 72


def fx(px):
    return np.asarray(px, float) - FX


def ly(px):
    return np.asarray(px, float) - LY


# --- body -----------------------------------------------------------------------------------------------------------
# points of an outline from back centre over her left side to front centre: x, y, row
NECK = [(0, 14, 290), (12, 12, 291), (21, 4, 295.5), (25.6, -10, 303.5), (25.6, -26, 314), (19.5, -45, 331), (0, -64, 357)]
# the same edge as if the coat were closed further up: the lapels lie on this, a bit over the real edge
SUPPORT = [(0, 14, 290), (12, 12, 291), (21, 4, 295.5), (23, -11, 302), (20, -27, 311), (11, -44, 324), (0, -51.5, 334)]
SHOULDER_1 = [(0, 20, 300), (22, 19, 303), (38, 12, 309.5), (47, -2, 315), (42, -25, 325.5), (24, -46.5, 342), (0, -68, 361)]
SHOULDER_2 = [(0, 25, 316), (34, 25, 318), (58, 18, 322), (74, 5, 327), (62, -20, 338), (36, -48, 352), (0, -75, 366.5)]
CHEST = [(0, 26, 340), (34, 26, 341), (54, 17, 345), (66, -4, 351), (64, -28, 357), (38, -57, 366), (0, -80.5, 374)]

# row, half width, front (left view px), back (left view px), widest at y, squareness of the front
BODY = np.array([
    [386, 68.4, 536.6, 642, -20, 1.72], [398, 66.0, 540.0, 640, -21, 1.74], [410, 57.6, 547.0, 637, -23, 1.8],
    [417, 52.0, 551.4, 635, -25, 1.86], [428, 48.6, 552.6, 633, -27, 1.9], [437, 45.8, 553.0, 631.5, -28, 1.95],
    [444, 44.4, 554.2, 631, -28, 2.0], [453, 43.6, 555.4, 630.5, -28, 2.0], [462, 45.4, 554.2, 632, -27, 1.96]])
SKIRT = np.array([
    [468, 50.0, 553.6, 635.5, -25, 1.92], [480, 57.2, 552.2, 641, -22, 1.86], [495, 66.2, 549.6, 647.5, -19, 1.82],
    [515, 76.0, 546.2, 657.5, -16, 1.8], [535, 84.0, 543.0, 666, -14, 1.8], [555, 90.2, 540.0, 673, -12, 1.8],
    [578, 97.3, 536.8, 680, -11, 1.8], [600, 102.4, 533.6, 686, -10, 1.8], [627, 107.0, 531.0, 692, -10, 1.8]])


def flat_ring(r):
    return ring(0, Z(r[0]), r[1], ly(r[2]), ly(r[3]), cy=r[4], N=N, nf=r[5], nb=2.0)


def body_grid(neck=NECK):
    """Rows from the neck edge to the hem; the hem hangs lower in front than behind."""
    keys = [keyed_ring(k, N) for k in (neck, SHOULDER_1, SHOULDER_2, CHEST)]
    keys += [flat_ring(r) for r in np.concatenate([BODY, SKIRT])]
    G = skin(keys, rows=92)
    a = angles(N)
    half = np.degrees(np.minimum(a, 2 * np.pi - a))  # 0 behind, 90 at the side, 180 in front
    hem = Z(curve([0, 25, 45, 65, 90, 110, 130, 150, 180], [620, 621.4, 623, 623.6, 621.6, 621.6, 623.6, 626.2, 628], half))
    waist = Z(470.0)
    k = np.clip((waist - G[:, :, 2]) / (waist - Z(627)), 0, 1)
    G[:, :, 2] += k * (hem - Z(627))
    return G


# edges of the front panel in the front view: row, x left edge, x right edge
PANEL_TOP = np.array([[372.0, 219.8, 306.4], [382, 219.4, 307.2], [392, 219.6, 306.6], [402, 222.0, 304.4], [411, 226.6, 301.4],
                      [420, 229.6, 298.8], [430, 231.6, 297.0], [443.6, 234.4, 295.7]])
PANEL_LOW = np.array([[462.6, 234.2, 295.6], [470, 233.0, 296.8], [490, 229.8, 300.2], [510, 226.8, 303.4], [530, 223.8, 306.4],
                      [550, 221.4, 309.2], [575, 218.6, 313.0], [600, 216.6, 317.0], [630, 214.6, 321.2]])


def panel(edges, rows, top=None, bottom=None):
    r = np.linspace(edges[0, 0], edges[-1, 0], rows)
    e = curve(edges[:, 0], edges[:, 1:], r)
    s = np.linspace(0, 1, 17)
    X = fx(e[:, :1] + (e[:, 1:] - e[:, :1]) * s)
    R = np.repeat(r[:, None], len(s), 1)
    k = (r - r[0])[:, None] / (r[-1] - r[0])
    if top is not None:  # rows of the slanted upper edge, which ends under the lapel
        R = R + (1 - smooth(0, 0.45, k)) * (curve(top[0], top[1], s) - r[0])
    if bottom is not None:  # the hem is a slightly curved line
        R = R + k ** 6 * bottom * np.sin(np.pi * s)
    return X, R


def on_front(cast, X, R, lift):
    G = cast.front_many(X, np.minimum(R, 625.5), lift)
    low = np.maximum(np.asarray(R) - 625.5, 0)  # below the hem of the coat the panel simply hangs on
    G[..., 2] -= low
    G[..., 1] -= low * 0.12
    return G


# --- collar and lapels ----------------------------------------------------------------------------------------------
def path(points, n):
    P = np.asarray(points, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    return curve(t, P, np.linspace(0, t[-1], n)), t / t[-1]


def between(inner, outer, corner, rows=(9, 13), cols=7):
    """Grid between two edges given in sheet pixels; both edges have a key point `corner` that keeps its place."""
    out = []
    for edge in (inner, outer):
        a, _ = path(edge[: corner + 1], rows[0]) if corner else (None, None)
        b, _ = path(edge[corner:], rows[1])
        out.append(np.concatenate([a[:-1], b]) if corner else b)
    s = np.linspace(0, 1, cols)[None, :, None]
    return out[0][:, None] * (1 - s) + out[1][:, None] * s


def lapels(cast):
    # her left lapel (right in the picture): lies under the other one
    inner = [(287.6, 313.6), (286.4, 318), (284.4, 322.6), (279, 331.4), (272, 341.4), (264.6, 350.2), (273.0, 357.2)]
    outer = [(290.4, 313.8), (306, 322.4), (320.2, 330.4), (309, 336.8), (296, 344.4), (284, 351), (273.8, 357.6)]
    left = between(inner, outer, 2)
    # her right lapel: crosses over the middle and runs out in a point
    inner = [(239.4, 314.6), (242.0, 320), (244.6, 325), (252, 335.2), (258, 343), (264.6, 350.2), (275, 358.2), (290, 366.2), (305.4, 371.9)]
    outer = [(232, 316.6), (219, 323.6), (205.4, 331.6), (212.8, 339), (220, 345), (230, 352.2), (245, 360), (264, 366.6), (305.8, 372.5)]
    right = between(inner, outer, 2, rows=(9, 21))
    made = []
    for name, P, lift in (("lapel.L", left, 3.0), ("lapel.R", right, 4.6)):
        X, R = fx(P[..., 0]), P[..., 1]
        s = np.linspace(0, 1, P.shape[1])[None]
        top = 1.6 * np.exp(-(np.arange(len(P))[:, None] / 2.5) ** 2)  # clear of the collar, or its upper edge has no line
        G = cast.front_many(X, R, lift + top - 0.7 * np.abs(2 * s - 0.95) ** 3)
        made.append(slab(name, G, "coat", 1.0, away=(0, -1, 0.2)))
    return made


def collar():
    """Fold line round the neck and the leaf lying on the shoulders; built for her left side and mirrored."""
    fold = [(24.2, -29, 313.4), (27.2, -15, 305.5), (25.4, -2, 297), (17.4, 9.5, 289), (0, 14.5, 286)]
    edge = [(55.4, -13.0, 319.6), (51.5, 1.5, 311.2), (42, 14.5, 305.6), (24, 25.5, 304.2), (0, 29.0, 304.4)]
    stand = [(22.8, -27, 314.4), (23.2, -14, 309), (20.8, -3, 304), (14, 6, 299), (0, 9.5, 297)]
    n = 15

    def full(k):
        k = np.array(k, float)
        k[:, 2] = Z(k[:, 2])
        c, _ = path(k, n)
        return np.concatenate([c, c[:-1][::-1] * [-1, 1, 1]])

    F, E, G = full(fold), full(edge), full(stand)
    s = np.linspace(0, 1, 7)[:, None, None]
    leaf = F * (1 - s) + E * s
    leaf[..., 2] += (1.6 * np.sin(np.pi * s ** 0.62))[..., 0]  # it rolls over the fold instead of a hard crease
    s2 = np.linspace(0, 1, 5)[:, None, None]
    inner = G * (1 - s2) + F * s2
    top = np.concatenate([inner[:-1], leaf])
    n = normals(top, closed=False)
    if n[-3, len(F) // 2] @ np.array([0, 0.5, 1]) < 0:
        n = -n
    return slab("collar", top, "coat", 1.6, normal=n)


# --- sleeves --------------------------------------------------------------------------------------------------------
# outer point (x, row), inner point (x, row), y of the middle, half depth
CAP = np.array([
    [70.0, 321.6, 58.0, 364.0, 7.0, 21.0], [80.4, 324.6, 64.6, 367.0, 8.6, 23.4], [84.6, 330.4, 60.6, 371.0, 9.4, 24.4],
    [86.8, 342.0, 57.2, 375.6, 9.8, 24.8], [87.6, 356.0, 56.4, 380.4, 9.8, 24.4], [87.8, 371.0, 56.2, 385.0, 10.0, 23.0]])
# centre x, row, y, half width, half depth
ARM = np.array([
    [72.0, 387.0, 10.4, 16.2, 21.0], [73.4, 410.0, 11.0, 17.0, 19.7], [76.2, 430.0, 11.7, 16.4, 18.8],
    [80.8, 444.0, 11.8, 17.2, 18.6], [84.6, 459.0, 10.8, 16.4, 19.2], [93.6, 482.0, 9.0, 17.3, 19.5],
    [100.2, 500.0, 6.4, 17.0, 19.6], [106.6, 520.0, 3.0, 16.0, 19.6], [112.6, 540.0, -0.8, 15.8, 19.4],
    [115.4, 551.0, -3.2, 15.8, 19.2]])
CUFF = np.array([[115.0, 549.6, -3.4, 17.9, 20.6], [118.8, 564.0, -6.2, 18.6, 20.9], [123.0, 580.4, -9.6, 19.5, 21.0]])
WRIST = np.array([[118.8, 566.0, -6.6, 10.6, 12.8], [123.0, 581.0, -9.8, 10.2, 12.4], [127.0, 594.8, -12.8, 10.6, 12.5], [127.3, 595.7, -13.0, 9.3, 11.2]])
NS = 36


def arm_rings(K, rows, how=curve):
    """Rings square to the centre line; column 0 looks to the back, a quarter turn is the outer side."""
    t = np.r_[0, np.cumsum(np.hypot(np.diff(K[:, 0]), np.diff(K[:, 1])))]
    q = how(t, K, np.linspace(0, t[-1], rows))
    C = np.stack([q[:, 0], q[:, 2], Z(q[:, 1])], -1)
    T = unit(np.gradient(C, axis=0))
    a = np.arange(NS) * 2 * np.pi / NS
    G = []
    for c, d, w, h in zip(C, T, q[:, 3], q[:, 4]):
        e2 = unit(np.cross(d, [1, 0, 0]))  # towards the back
        e2 = e2 if e2[1] > 0 else -e2
        e1 = unit(np.cross(e2, d))
        e1 = e1 if e1[0] > 0 else -e1
        G.append(c + np.sin(a)[:, None] * e1 * w + np.cos(a)[:, None] * e2 * h)
    return np.array(G)


def sleeve_grid():
    a = np.arange(NS) * 2 * np.pi / NS
    cap = []
    for ox, orow, ix, irow, y, h in CAP:
        o, i = np.array([ox, y, Z(orow)]), np.array([ix, y, Z(irow)])
        cap.append((o + i) / 2 + np.sin(a)[:, None] * (o - i) / 2 + np.cos(a)[:, None] * np.array([0, h, 0]))
    arm = arm_rings(ARM, 46, flow)
    # folds at the elbow: the sleeve is a little fuller above and below the bend
    row = 1070 - arm[..., 2].mean(1)
    mid = arm.mean(1, keepdims=True)
    fold = 1 + 0.045 * np.exp(-((row - 441) / 5) ** 2) - 0.03 * np.exp(-((row - 450) / 4) ** 2) + 0.03 * np.exp(-((row - 458) / 5) ** 2)
    arm = mid + (arm - mid) * fold[:, None, None]
    # the band above the elbow
    band = smooth(386.2, 387.2, row) * (1 - smooth(390.6, 391.6, row))
    arm = arm + unit(arm - arm.mean(1, keepdims=True)) * 0.9 * band[:, None, None]
    return np.concatenate([skin(cap, rows=16), arm])


def cuff_grid():
    out = arm_rings(CUFF, 9)
    inner = arm_rings(CUFF, 9)
    mid = inner.mean(1, keepdims=True)
    inner = mid + (inner - mid) * 0.90
    top = out[:1].mean(1, keepdims=True) + (out[:1] - out[:1].mean(1, keepdims=True)) * 0.86
    return np.concatenate([top, out, inner[::-1]])


# --- everything -----------------------------------------------------------------------------------------------------
def build():
    G = body_grid()
    cast = Caster(G)
    # the cloth turns round the hem and carries on inside as the lining of the skirt
    low = G[G[:, 0, 2] < Z(468)]
    inner = (low - normals(G)[-len(low):] * 1.5)[::-1]
    whole = np.concatenate([G, inner])
    made = [tube("coat", whole, mats=["coat", "lining"], face_mat=np.repeat(np.arange(len(whole) - 1) >= len(G), N))]

    X, R = panel(PANEL_TOP, 22, top=([0, 0.34, 0.55, 1], [372.8, 363.2, 366.0, 371.4]))
    made.append(slab("panel.top", on_front(cast, X, R, 2.1), "coat", 1.0, away=(0, -1, 0)))
    X, R = panel(PANEL_LOW, 34, bottom=2.2)
    made.append(slab("panel.low", on_front(cast, X, R, 2.1), "coat", 1.0, away=(0, -1, 0)))
    # the crease under the bust, where the coat turns towards the waist
    for side, pts in (("R", [(206.5, 412.4), (212, 416), (218, 418.4)]), ("L", [(318.3, 412.2), (313.6, 415.4), (309, 417.6)])):
        p = np.array([cast.front(float(fx(x)), r) for x, r in path(pts, 9)[0]])
        made.append(ribbon(f"crease.{side}", p[:, 0], p[:, 1], "line", width=0.55, lift=0.2))
    made += lapels(Caster(body_grid(SUPPORT)))
    made.append(collar())

    sleeve, cuff, wrist = sleeve_grid(), cuff_grid(), arm_rings(WRIST, 14)
    on_sleeve = Caster(sleeve)
    a = np.arange(48) * 2 * np.pi / 48
    stripe_k = curve([0, 0.5, 1], CUFF, [0.36, 0.42, 0.48, 0.53])
    stripe_k[:, 3:] += [[-0.1], [0.35], [0.35], [-0.1]]
    stripe = arm_rings(stripe_k, 4)
    cap_n = normals(sleeve)[3]
    for side, f in (("L", lambda g: g), ("R", mirror_x)):
        made.append(tube(f"sleeve.{side}", f(sleeve), "coat"))
        made.append(tube(f"cuff.{side}", f(cuff), "coat"))
        made.append(tube(f"stripe.{side}", f(stripe), "blue", no_outline=True))
        made.append(tube(f"wrist.{side}", f(wrist), "black"))
        m = [-1, 1, 1] if side == "R" else [1, 1, 1]
        # where the sleeve is sewn in
        made.append(ribbon(f"seam.arm.{side}", sleeve[3] * m, cap_n * m, "line", width=0.8, lift=0.35, closed=True))
        # two fine lines round the band above the elbow
        for i, row in enumerate((387.2, 390.8)):
            c = np.array([72.2, 10.6, float(Z(row))])
            P = [on_sleeve._cast(c + 60 * d, -d, 0) for d in np.stack([np.sin(a), np.cos(a), np.zeros(48)], -1)]
            P, n = np.array([p for p, _ in P]), np.array([n for _, n in P])
            made.append(ribbon(f"band{i}.{side}", P * m, n * m, "line_soft", width=0.9, lift=0.2, closed=True))

    # belt with buckle and loops
    rows = np.linspace(444.2, 461.8, 5)
    k = curve(BODY[:, 0], BODY[:, 1:], rows)
    belt = np.array([ring(0, Z(r), w + 1.0, ly(f) - 1.8, ly(b) + 1.8, cy=c, N=N) for r, (w, f, b, c, _) in zip(rows, k)])
    mid = belt.mean(1, keepdims=True)
    lip = [mid[0] + (belt[0] - mid[0]) * 0.95, mid[-1] + (belt[-1] - mid[-1]) * 0.95]
    belt = np.concatenate([lip[0][None], belt, lip[1][None]])
    made.append(tube("belt", belt, "belt"))
    for i, e in enumerate((belt[1], belt[-2])):
        made.append(ribbon(f"belt.edge{i}", e, unit((e - e.mean(0)) * [1, 1, 0]), "line", width=1.0, lift=0.25, closed=True))
    on_belt = Caster(belt)
    c, n = on_belt.front(0.0, 452.6)
    n = np.array([0, -1, 0.0])
    made.append(disc("buckle", c, n, 8.8, 1.9, "white", profile=[(1.0, 0.3), (1.0, 0.7), (0.96, 1.0), (0.84, 1.0), (0.80, 0.75)]))
    for name, r, out, mat in (("line", 7.3, 1.35, "line"), ("face", 6.6, 1.55, "belt")):
        made.append(disc(f"buckle.{name}", c + n * out, n, r, 0.3, mat, profile=[(1.0, -0.8), (1.0, 0.6), (0.5, 0.7)]))
        made[-1]["no_outline"] = True
    k = np.arange(8) * np.pi / 4
    star = np.stack([np.sin(k), 0 * k, np.cos(k)], -1) * np.where(np.arange(8) % 2, 2.2, 4.3)[:, None]
    made.append(tube("buckle.star", c + n * 1.8 + np.stack([star, star + n * 0.6, star * 0.4 + n * 1.1]), "emblem",
                     cap=(True, True), solid=True))

    def loop(name, look, x, half, top, bottom, out):
        """A cloth loop over the belt: a small plate with round corners, on a slightly larger dark one that draws its outline."""
        d = np.array([0, 0.15, 0.5, 1.1])
        for tag, grow, lift, mat in (("", 0, 2.1, "coat"), (".line", 0.8, 1.4, "line")):
            r = np.r_[top - grow + d, (top + bottom) / 2, bottom + grow - d[::-1]]
            w = half + grow - 1.1 * (1 - np.sqrt(1 - (1 - d / 1.1) ** 2))
            g = np.array([[look(x + k * h, min(max(q, 445.2), 461.0))[0] + np.array(out) * lift for k in (-1, 0, 1)] for q, h in zip(r, np.r_[w, half + grow, w[::-1]])])
            g[..., 2] = Z(r)[:, None]
            made.append(slab(name + tag, g, mat, 0.9, normal=np.array(out, float), away=out))
            made[-1]["no_outline"] = True

    loop("loop.L", on_belt.front, 31.8, 2.3, 442.7, 464.2, (0, -1, 0))
    loop("loop.R", on_belt.front, -31.8, 2.3, 442.7, 464.2, (0, -1, 0))
    loop("loop.back", on_belt.back, 0.0, 3.2, 443.8, 465.4, (0, 1, 0))

    # buttons sit on the panel, so look for them there
    for i, (bx, br, rad) in enumerate(((230, 380, 5.3), (296.5, 379.5, 5.3), (240.2, 424, 4.7), (289, 424, 4.7),
                                       (241, 481.5, 4.8), (290.7, 481.5, 4.8), (233.7, 543.5, 5.3), (298.5, 543.5, 5.3))):
        c, n = cast.front(float(fx(bx)), br, 2.1)
        made.append(disc(f"button.{i}", c, n, rad, 2.0, "button", profile=[(1.0, 0.45), (1.0, 0.75), (0.94, 0.95), (0.8, 1.05), (0.4, 1.05)]))

    # pocket with a pen
    q = np.array([[(292, 351.2), (321, 351)], [(292.6, 360.4), (321.6, 360)]], float)
    s, t = np.linspace(0, 1, 5)[:, None, None], np.linspace(0, 1, 9)[None, :, None]
    P = (q[0, 0] * (1 - t) + q[0, 1] * t) * (1 - s) + (q[1, 0] * (1 - t) + q[1, 1] * t) * s
    made.append(slab("pocket", cast.front_many(fx(P[..., 0]), P[..., 1], 2.0), "black", 1.0, away=(0, -1, 0)))
    P = np.array([[(304, 347.2), (308.6, 347.2)], [(304, 351.6), (308.6, 351.6)]], float)
    made.append(slab("pen", cast.front_many(fx(P[..., 0]), P[..., 1], 1.9), "blue", 1.0, away=(0, -1, 0)))

    # centre seam at the back
    P = [cast.back(0.0, r) for r in np.linspace(300, 619, 40)]
    made.append(ribbon("seam.back", [p for p, _ in P], [m for _, m in P], "line_soft", width=0.7, lift=0.25))
    return made
