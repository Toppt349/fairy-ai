"""Neck, the black turtleneck under the coat with its blue piping, down to the black shorts."""
import numpy as np
from common import (
    Caster,
    Z,
    keyed_ring,
    mirror_x,
    ribbon,
    ring,
    skin,
    smooth,
    tube,
    unit,
)
from legs import leg_rings

N = 48
# points of an outline from back centre over her left side to front centre: x, y, row
SWEATER = [
    [(0, 5.0, 283), (10, 2.4, 283.6), (13.6, -10.5, 286), (10, -22.4, 288.4), (0, -25.4, 289.4)],  # inside of the rim
    [(0, 6.0, 279.4), (11, 3.0, 280), (15.0, -10.5, 282.6), (11, -23.4, 285.2), (0, -26.6, 286.2)],
    [(0, 7.4, 280.6), (11.8, 3.8, 281.2), (15.7, -10.5, 283.8), (11.6, -24.6, 286.4), (0, -27.8, 287.4)],
    [(0, 7.8, 287), (12, 4.4, 287.6), (16.0, -10.5, 290.4), (12, -25.4, 293), (0, -28.8, 293.8)],
    [(0, 9.0, 295), (12.8, 5.5, 296), (17.4, -10.5, 299.6), (13.2, -26.4, 301.4), (0, -30.4, 302)],
    [(0, 12, 303), (16, 9, 305), (22, -9, 310), (18, -28.6, 312.4), (0, -37, 313)],
    [(0, 16, 312), (24, 13, 314), (38, -5, 320), (29, -33, 323), (0, -44, 323)],
    [(0, 20, 326), (30, 15, 328), (46, -5, 334), (30, -34, 336), (0, -51, 336)],
    [(0, 20, 340), (31, 15, 342), (48, -7, 349), (31, -39, 351), (0, -57, 351)],
    [(0, 19, 356), (31, 14, 358), (48, -9, 365), (31, -48, 367), (0, -66, 367)],
    # under the coat it goes on over the ribs and the tummy, down into the shorts
    [(0, 17, 374), (32, 12.5, 376), (52, -10, 381), (34, -56, 384), (0, -69, 384)],
    [(0, 14.5, 393), (31, 10.5, 394), (52, -12, 397), (35, -56, 400), (0, -67, 400)],
    [(0, 10.5, 414), (27, 7, 415), (44, -16, 417), (29, -48, 419), (0, -59, 419)],
    [(0, 7.5, 434), (24, 4, 434), (37.5, -20, 435), (24, -44.5, 436), (0, -52.5, 436)],
    [(0, 7, 452), (24, 4, 452), (37, -20, 452), (23, -43.5, 453), (0, -50.5, 453)],
    [(0, 10, 470), (28, 6, 470), (41, -19, 470), (25, -44.5, 470), (0, -52.5, 470)],
    [(0, 13, 488), (33, 7.5, 488), (46, -18, 488), (28, -47, 488), (0, -56, 488)],
    [(0, 15, 506), (37, 9, 506), (51, -17, 506), (31, -48.5, 506), (0, -57.5, 506)]]

def build():
    G = skin([keyed_ring(k, N) for k in SWEATER], t=np.r_[0, 4, 5.4, 12, 20, 31, 45, 62, 79, 97, 114, 131, 152, 171, 189, 206, 224, 242], rows=130)
    cast = Caster(G)
    made = [tube("sweater", G, "black")]
    skin_rings = [ring(0, Z(r), w, f, b, N=N) for r, w, f, b in
                  ((248, 14.0, -21, 6), (262, 14.4, -23, 5.6), (272, 14.3, -23.6, 5), (279, 13.9, -23.6, 4.6), (283, 13.3, -23.6, 4.4), (300, 13.2, -24, 4))]
    made.append(tube("neck", skin(skin_rings, rows=14), "skin"))

    rim = keyed_ring([(0, 7.4, 280.8), (11.8, 3.8, 281.4), (15.7, -10.5, 284), (11.6, -24.6, 286.6), (0, -27.8, 287.6)], N)
    made.append(ribbon("piping.rim", rim, unit((rim - rim.mean(0)) * [1, 1, 0]), "blue", width=2.2, lift=0.5, closed=True))
    P = [cast.front(0.3, r) for r in np.linspace(288, 313, 16)]
    made.append(ribbon("piping.front", [p for p, _ in P], [n for _, n in P], "blue", width=2.3, lift=0.5))
    for side, x1, r1 in (("R", -30, 334), ("L", 32, 336)):
        t = np.linspace(0, 1, 16)
        P = [cast.front(0.3 + (x1 - 0.3) * s, 312.3 + (r1 - 312.3) * s ** 0.9) for s in t]
        made.append(ribbon(f"piping.{side}", [p for p, _ in P], [n for _, n in P], "blue", width=2.2, lift=0.5))

    # shorts, only seen from below; slim at the hips, so they stay inside the coat when she sits
    pelvis = [keyed_ring([(0, b, r), (side, 0.6 * b, r), (w, y, r), (0.62 * w, 0.84 * f, r), (0, f, r)], 40) for r, b, side, w, y, f in
              ((497.5, 15.2, 37, 50, -17.5, -58), (498.5, 16, 37.6, 50.8, -17.5, -58.8), (508, 17.2, 39.5, 53.5, -17, -59.2), (522, 18, 43, 57.5, -16, -58), (540, 19.5, 47, 63, -15, -54.6),
               (556, 20, 50, 67, -13.5, -50), (570, 19, 50, 68, -13, -44.5), (579, 15, 40, 54, -11, -36.5), (585, 7, 22, 30, -9, -25))]
    made.append(tube("shorts", skin(pelvis, rows=30), "black", cap=(False, True), no_outline=True))
    leg = np.concatenate([leg_rings([r], grow=1.0 - 17 * (1 - smooth(566, 600, r)) - 12 * smooth(570, 556, r)) for r in np.linspace(556, 613.5, 16)])
    leg = np.concatenate([leg, leg_rings([613], grow=-0.6)])
    made.append(tube("shorts.L", leg, "black"))
    made.append(tube("shorts.R", mirror_x(leg), "black"))
    return made
