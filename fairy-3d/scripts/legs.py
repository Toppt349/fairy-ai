"""Thighs, stockings, garter and boots. The left leg is shaped, the right one is its mirror image."""
import numpy as np
from common import (
    FX,
    LY,
    Caster,
    Z,
    angles,
    curve,
    flow,
    mirror_x,
    normals,
    ribbon,
    ring,
    skin,
    slab,
    smooth,
    spow,
    tube,
    unit,
)

N = 40

# row of the sheet, inner x, outer x (front view), front y, back y (left view)
LEG = np.array([
    [560, 2, 88, 556, 652], [585, 3.5, 88, 557, 651], [610, 6, 87, 559, 649.5], [632, 9, 85, 561, 647],
    [644, 10.5, 83.5, 562.5, 646], [656, 11.5, 82.2, 564, 644.5], [680, 15.5, 78.8, 568, 642],
    [704, 19.5, 74.5, 573, 639.2], [728, 22.8, 70.8, 578.6, 637], [752, 25.2, 69.4, 583, 636.2],
    [776, 29.7, 71, 586.5, 639], [800, 35, 77, 594.8, 646], [824, 37.8, 82.8, 600, 653], [848, 39.5, 86.3, 603, 655.8],
    [872, 45, 86.2, 606, 654], [896, 51, 85.2, 609, 650], [920, 55.8, 83.8, 611, 647], [944, 59, 82.8, 612, 644],
    [975, 60, 82, 613, 643]])


def leg_rings(rows, grow=0.0):
    k = curve(LEG[:, 0], LEG[:, 1:], rows)
    out = []
    for y, (i, o, f, b) in zip(rows, k):
        # calf and thigh are fuller behind, the shin is narrow
        shin = smooth(790, 850, y)
        out.append(ring((i + o) / 2, Z(y), (o - i) / 2 + grow, f - LY - grow, b - LY + grow,
                        cy=(f + b) / 2 - LY + 3 * shin, N=N, nf=2 - 0.12 * shin, nb=2.06))
    return np.array(out)


def squeeze(rows, strap=False):
    """How far the flesh gives way: it swells over the top of the stocking, which presses it in, and so does the strap."""
    r = np.asarray(rows, float)
    out = 2.2 * smooth(612, 638, r) * np.sqrt(np.clip(1 - ((r - 638) / 7) ** 2, 0, 1)) ** (r > 638) - 0.9 * smooth(642, 645, r) * smooth(664, 652, r)
    return out + 0.5 * np.exp(-((r - 662) / 8) ** 2) * (not strap) + (0.7 * np.exp(-((r - 652.5) / 2) ** 2) + 0.9 * np.exp(-((r - 671) / 5) ** 2) - 0.6 * smooth(653, 656, r) * smooth(669, 666, r)) * strap


# front/top point (y, row), back/bottom point (y, row), half width, squareness of the bottom
BOOT = np.array([
    [605.0, 963.5, 650.0, 962.5, 13.2, 2.0], [606.0, 978, 649.0, 978, 12.7, 2.0], [606.0, 991, 648.5, 991.5, 12.4, 2.0],
    [605.0, 1001, 651.0, 1003, 12.8, 2.0], [602.0, 1008.5, 653.8, 1012.5, 13.6, 2.0], [598.0, 1016, 655.4, 1023, 14.4, 2.1],
    [593.2, 1024.5, 654.0, 1034, 14.8, 2.4], [588.2, 1032.5, 645.0, 1043.5, 14.6, 2.6], [582.2, 1040.3, 632.0, 1048, 14.6, 2.6],
    [575.2, 1046, 621.0, 1055, 15.4, 2.5], [568.2, 1049.8, 610.5, 1063.2, 16.2, 2.4], [562.0, 1052.4, 597.0, 1068.6, 15.2, 2.3],
    [557.4, 1055.4, 582.0, 1069.6, 11.2, 2.2], [554.4, 1059, 567.0, 1069.8, 6.2, 2.1], [553.4, 1062.6, 557.0, 1068.4, 2.2, 2.0]])
ANKLE_X, ANKLE_Y, TOE_OUT = 72.0, 12.0, 10.5


def turn_out(P):
    """Point the foot outwards, more the further it is in front of the ankle."""
    P = np.asarray(P, float).copy()
    f = np.clip((ANKLE_Y - P[..., 1]) / 80, -0.35, 1)
    P[..., 0] += np.tan(np.radians(TOE_OUT)) * 80 * f
    return P


def boot_ring(k, a):
    ay, ar, by, br, w, sq = k
    A = np.array([ANKLE_X, ay - LY, Z(ar)])
    B = np.array([ANKLE_X, by - LY, Z(br)])
    s, c = np.sin(a), np.cos(a)
    n = np.where(c > 0, sq, 2.0)
    return (A + B) / 2 + spow(c, 2 / n)[:, None] * (B - A) / 2 + spow(s, 2 / n)[:, None] * np.array([w, 0, 0])


def boot_keys(rows=44):
    t = np.arange(len(BOOT), dtype=float)
    return flow(t, BOOT, np.linspace(0, t[-1], rows))


def boot_grid():
    return np.array([boot_ring(k, angles(N)) for k in boot_keys()])

def heel_grid():
    rows = [(1031, 11.5, 628, 652.0), (1036, 12.6, 629, 654.6), (1040, 12.4, 630, 654.4), (1048, 9.0, 633.6, 652.2), (1057, 6.9, 634.8, 650.8), (1069.3, 6.3, 635, 649.6)]
    R = [ring(ANKLE_X, Z(r), w, f - LY, b - LY, N=N, nf=4.5, nb=2.8) for r, w, f, b in rows]
    G = skin(R, rows=12)
    top = np.linspace(1, 0, 12) ** 2
    G[:, :, 2] += top[:, None] * 0.35 * (G[:, :, 1] - (640 - LY))  # the join rises towards the back of the heel
    return G


def sole_grid():
    """The outsole hugs the underside of the foot: the lowest few pixels of every ring, closed round the toe."""
    G = []
    for k in boot_keys()[19:]:
        half = np.hypot(k[2] - k[0], k[3] - k[1]) / 2
        c = max(1 - 3.6 / half, 0.02) ** (k[5] / 2)  # the angle where the ring is that far above its lowest point
        P = boot_ring(k, np.linspace(-1, 1, 17) * np.arccos(c))
        out = unit(P - boot_ring(k, angles(N)).mean(0))
        G.append(np.concatenate([P + out * 1.0, (P - out * 1.2)[::-1]]))
    tip = G[-1].mean(0)
    for step, size in ((0.2, 0.85), (0.4, 0.5)):
        G.append(tip + (G[-1] - tip) * size + np.array([0, -step, 0]))
    return np.array(G)

def boot_trim(boot, f, side):
    """Blue piping down the front, the outer side and the back, round the rim, and the pull tab inside."""
    n = normals(boot)
    row = 1070 - boot[..., 2]
    made = []
    for name, col, first, last in (("front", N // 2, 964, 1003), ("back", 0, 963, 1032)):
        k = np.linspace(first, last, 22)
        use = np.arange(2, len(boot))
        P = np.stack([np.interp(k, row[use, col], boot[use, col, i]) for i in range(3)], 1)
        m = unit(np.stack([np.interp(k, row[use, col], n[use, col, i]) for i in range(3)], 1))
        made.append((f"boot.piping.{name}", P, m, 1.9, False))
    cast = Caster(boot[2:])
    P = [cast.side(9.0, r) for r in np.linspace(965, 1040, 30)]
    made.append(("boot.piping.side", np.array([p for p, _ in P]), np.array([m for _, m in P]), 1.9, False))
    a = angles(N)
    heel = Caster(turn_out(heel_grid()))
    for name, look in (("out", 1), ("in", -1)):  # where the heel block meets the boot
        P = [max(heel.side(y, r, look), cast.side(y, r, look), key=lambda q: q[0][0] * look) for y, r in zip(np.linspace(10.5, 33.5, 12), np.linspace(1041.4, 1034, 12))]
        made.append((f"boot.seam.{name}", np.array([p for p, _ in P]), np.array([m for _, m in P]), 0.9, False))
    made.append(("boot.piping.rim", boot[2] - [0, 0, 0.5], np.stack([np.sin(a), np.cos(a), np.zeros(N)], -1), 1.3, True))
    out = []
    flip = np.array([1, 1, 1]) if side == "L" else np.array([-1, 1, 1])
    for name, P, m, w, closed in made:
        out.append(ribbon(f"{name}.{side}", P * flip, m * flip, "line" if "seam" in name else "edge" if "rim" in name else "blue", width=w, lift=0.45, closed=closed))
    tab = np.array([[cast.side(6.0 + dy, r, -1, lift)[0] for dy in (-3.6, 0, 3.6)] for r, lift in
                    ((964, 0.6), (965, 1.6), (968, 1.9), (972, 1.7), (973.4, 0.5))])
    tab[0, :, 2] += 7
    tab[1, :, 2] += 8.5
    tab[2, :, 2] += 7
    out.append(slab(f"boot.tab.{side}", tab * flip, "boot", 1.0, away=-flip))
    return out


def garter():
    """The strap with a buckle round her right thigh."""
    a = angles(N)
    dip = 2.0 * np.maximum(-np.cos(a), 0) ** 2  # hangs a little lower in front
    rows, G = np.linspace(655.2, 666.8, 5), []
    for r, grow in zip(np.r_[rows[0], rows, rows[-1]], (0.6, 1.9, 2.1, 2.1, 2.1, 1.9, 0.6)):
        g = leg_rings([r], grow=grow - 0.6)[0]
        g[:, 2] -= dip
        G.append(g)
    G = mirror_x(np.array(G))
    made = [tube("garter", G, "strap")]
    made += [ribbon(f"garter.{name}", g, unit((g - g.mean(0)) * [1, 1, 0]), "black", width=1.1, lift=0.2, closed=True) for name, g in (("top", G[1]), ("low", G[-2]))]
    cast = Caster(G)
    # buckle: a square frame standing a little off the strap
    c, n = cast.front(210.4 - FX, 662.6)
    e1 = unit(np.cross([0, 0, 1.0], n))
    e1 = e1 * np.sign(e1[0])
    s = np.arange(56) * 2 * np.pi / 56
    x, z = spow(np.cos(s), 2 / 9), spow(np.sin(s), 2 / 9)
    G = [c + n * lift + e1 * (x * half)[:, None] + np.array([0, 0, 1.0]) * ((z * half) - 0.03 * x * half)[:, None]
         for half, lift in ((7.2, 0.6), (7.2, 1.9), (5.5, 1.9), (5.5, 0.6), (7.2, 0.6))]
    made.append(tube("garter.buckle", np.array(G), "metal", solid=True))
    return made

def build():
    made = []
    thigh = np.concatenate([leg_rings([r], grow=squeeze(r) - 17 * (1 - smooth(566, 600, r))) for r in np.r_[np.linspace(572, 612, 8), np.linspace(616, 650, 24)]])  # slim where the skirt is tight
    sock = {}
    for side in "LR":
        rows = [(646.5, -0.6), (644.6, -0.3), (644.3, 0.4), *((r, 0.7) for r in np.r_[np.linspace(645, 680, 25), np.linspace(684, 972, 46)])]
        sock[side] = np.concatenate([leg_rings([r], grow=g + squeeze(r, side == "R")) for r, g in rows])
    boot = boot_grid()
    a = angles(N)
    inward = -np.stack([np.sin(a), np.cos(a), np.zeros(N)], -1)
    lip = np.stack([boot[0] + inward * 5.0 + [0, 0, -12], boot[0] + inward * 2.2 + [0, 0, 0.2]])
    boot = np.concatenate([lip, boot])
    rim = 1 - smooth(962, 975, 1070 - boot[..., 2])  # the rim stands higher at the sides
    boot[..., 2] += 2.4 * np.sin(a) ** 2 * rim
    boot_t, heel_t, sole_t = turn_out(boot), turn_out(heel_grid()), turn_out(sole_grid())
    for side, f in (("L", lambda g: g), ("R", mirror_x)):
        made.append(tube(f"thigh.{side}", f(thigh), "skin"))
        made.append(tube(f"stocking.{side}", f(sock[side]), "stocking"))
        line = made[-1].vertex_groups.new(name="line")  # no outline over the skin at the hem
        line.add(list(range(3 * N, len(sock[side]) * N)), 1.0, "REPLACE")
        made.append(tube(f"boot.{side}", f(boot_t), "boot", cap=(False, True)))
        made.append(tube(f"heel.{side}", f(heel_t), "boot", cap=(False, True)))
        made.append(tube(f"sole.{side}", f(sole_t), "sole", cap=(True, True)))
        made += boot_trim(boot_t, f, side)
    return made + garter()
