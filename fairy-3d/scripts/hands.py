"""Hands: one smooth skin round the bones, after the palm and the back of the hand on the second sheet."""
import numpy as np
from common import S, Z, curve, flow, mesh, smooth, unit

WRIST = np.array([126.6, -12.6, float(Z(592.5))])  # where the hand meets the sleeve
SLEEVE = np.array([-3.5, -2.6, 12.0]) / 12.0  # above it the arm goes on this way
# her left hand: knuckle, the two finger joints and the tip (x, y, row)
JOINTS = {"index": [(141.6, -27.1, 622.5), (143.5, -27.8, 640.5), (140.9, -28.2, 652), (137.0, -28.5, 662.6)],
          "middle": [(142.6, -19.5, 624.5), (141.0, -19.7, 643), (136.6, -20.3, 654.6), (130.0, -20.9, 664.4)],
          "ring": [(141.5, -12.0, 623.5), (138.6, -12.3, 641), (133.2, -13.2, 651.4), (126.0, -14.3, 659.3)],
          "little": [(139.0, -4.4, 620.5), (135.6, -4.4, 634.3), (130.6, -5.7, 642.4), (124.2, -7.4, 649.8)],
          "thumb": [(124.4, -18.0, 601), (124.4, -28.0, 613), (127.2, -32.2, 626), (129.8, -35.0, 639.2)]}
# radius of a finger at its joints and half way between them, the last one is the ball of the tip
THICK = {"index": (3.8, 3.45, 3.25, 3.1, 2.85, 2.7, 2.1), "middle": (3.9, 3.45, 3.3, 3.15, 2.9, 2.75, 2.15), "ring": (3.8, 3.4, 3.2, 3.05, 2.8, 2.65, 2.05),
         "little": (3.6, 3.2, 2.9, 2.75, 2.55, 2.4, 1.85), "thumb": (6.4, 5.9, 4.7, 4.0, 4.0, 3.7, 2.4)}
# the palm: how far from the wrist, half as wide, its middle (towards the index finger), half as thick to the back and to the palm, how square
PALM = np.array([[-9, 7.0, 0, 5.8, 5.8, 2], [-1, 7.0, 0, 5.8, 5.8, 2], [2, 10.9, 0, 9.0, 9.0, 2], [9, 13.0, 0.5, 7.8, 10.4, 2.1], [17, 14.5, 0.8, 6.2, 9.8, 2.3],
                 [25, 14.5, 0.6, 4.6, 7.8, 2.5], [40, 13.4, 0.5, 3.4, 4.8, 2.6]])
CELL = 1.05  # size of the faces
FOUR = ("index", "middle", "ring", "little")

BONE = {k: np.stack([np.array(v, float)[:, 0], np.array(v, float)[:, 1], Z(np.array(v)[:, 2])], 1) for k, v in JOINTS.items()}
KNUCKLES = np.array([BONE[k][0] for k in FOUR])
D = unit(KNUCKLES.mean(0) - WRIST)  # towards the fingers
A = unit((KNUCKLES[0] - KNUCKLES[3]) - D * ((KNUCKLES[0] - KNUCKLES[3]) @ D))  # towards the index finger
OUT = np.cross(D, A)  # out of the palm


def soft(a, b, k):
    """The smaller of two distances, rounded where they meet."""
    return np.minimum(a, b) - np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * np.maximum(k, 1e-6))


def balls(P, C, R):
    """Distance from a row of balls, centres C and radii R, and the nearest place in the row."""
    best, place = np.full(len(P), 1e9), np.zeros(len(P))
    for i, d in enumerate(np.diff(C, axis=0)):
        t = np.clip((P - C[i]) @ d / (d @ d), 0, 1)
        f = np.linalg.norm(P - C[i] - t[:, None] * d, axis=1) - R[i] - t * (R[i + 1] - R[i])
        place = np.where(f < best, i + t, place)
        best = np.minimum(f, best)
    return best, place


def chains():
    """Per finger: centres, radii and the distance along it from its first joint; the four fingers start inside the palm."""
    out = {}
    for k, J in BONE.items():
        r = THICK[k]
        J = J.copy()
        J[3] -= unit(J[3] - J[2]) * r[-1]
        C, R = flow(range(4), J, np.linspace(0, 3, 13)), curve(np.arange(7) / 2, r, np.linspace(0, 3, 13))
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        if k != "thumb":
            C, R, s = np.r_[[C[0] * 0.4 + (WRIST + D * 8 + A * ((C[0] - WRIST) @ A) * 0.6) * 0.6], C], np.r_[3.4, R], np.r_[-15, s]
        out[k] = C, R, s
    return out


CHAINS = chains()


def field(P):
    """Distance of points from the skin (negative inside), from each finger, and how far along the finger they are."""
    q = P - WRIST
    t = q @ D
    up = np.maximum(-t, 0)
    u, v = q @ A - up * (SLEEVE @ A), q @ OUT - up * (SLEEVE @ OUT)
    w, mid, back, front, n = curve(PALM[:, 0], PALM[:, 1:], np.clip(t, -9, 40)).T
    r = np.hypot(u - mid, v)
    e = ((np.abs(u - mid) / w) ** n + (np.abs(v) / np.where(v < 0, back, front)) ** n) ** (1 / n)
    palm = arm = r - r / np.maximum(e, 1e-6)
    k = (KNUCKLES - WRIST) @ np.stack([A, D], 1)
    palm = -soft(-palm, -(t - 3 - np.interp(u, k[::-1, 0], k[::-1, 1])), 4.0)
    palm = np.maximum(palm, -8 - t)
    # the heel of the hand on the side of the little finger, and the soft row under the fingers
    palm = soft(palm, balls(P, np.array([WRIST + D * 8 - A * 7.4 + OUT * 4.6, WRIST + D * 20 - A * 8.6 + OUT * 3.0]), (5.4, 4.6))[0], 5.0)
    palm = soft(palm, balls(P, KNUCKLES + OUT * 1.6, (3.8, 3.9, 3.8, 3.5))[0], 3.0)
    F, along = [], []
    for C, R, s in CHAINS.values():
        f, i = balls(P, C, R)
        F.append(f)
        along.append(np.interp(i, np.arange(len(s)), s))
    f = F[0]
    for g, s in zip(F[1:4], along[1:4]):
        f = soft(f, g, 3 * smooth(8, 5, s))
    f = soft(f, palm, 3.0)
    f = soft(f, F[4], 6.0)
    f = np.where(t < 12, -soft(-f, 1.1 * np.maximum(t - 2, 0) - arm, 2.5 * smooth(2, 5, t)), f)  # no bulge where it comes out of the sleeve
    return f, np.array(F), np.array(along)


def skin():
    """Faces round the zero of the field: one corner in every cell which the surface crosses, then drawn even and pulled onto the surface."""
    lo = np.minimum(KNUCKLES.min(0), [115, -40, Z(667)]) - 2
    n = np.ceil((np.array([152, 5, Z(576)]) - lo) / CELL).astype(int) + 1
    F = field(lo + np.stack(np.meshgrid(*map(np.arange, n), indexing="ij"), -1).reshape(-1, 3) * CELL)[0].reshape(n)
    total, count, quads = np.zeros((*(n - 1), 3)), np.zeros(n - 1), []
    for a in range(3):
        E = np.argwhere(np.diff(F < 0, axis=a))  # edges of the lattice which cross it
        f0, f1 = F[tuple(E.T)], F[tuple((E + np.eye(3, dtype=int)[a]).T)]
        p = E + np.eye(3)[a] * (f0 / (f0 - f1))[:, None]
        cells = np.stack([E - np.roll([0, db, dc], a) for db, dc in ((0, 0), (1, 0), (1, 1), (0, 1))], 1)
        for c in cells.transpose(1, 0, 2):
            np.add.at(total, tuple(c.T), p)
            np.add.at(count, tuple(c.T), 1)
        quads.append(np.where((f0 < 0)[:, None, None], cells, cells[:, ::-1]))
    new = np.full(count.shape, -1)
    new[count > 0] = np.arange((count > 0).sum())
    V = lo + total[count > 0] / count[count > 0][:, None] * CELL
    Q = new[tuple(np.concatenate(quads).transpose(2, 0, 1))]
    E = np.concatenate([Q[:, [i, (i + 1) % 4]] for i in range(4)])
    of = np.bincount(E[:, 0], minlength=len(V))[:, None]
    for i in range(9):
        N = np.zeros_like(V)
        np.add.at(N, E[:, 0], V[E[:, 1]])
        V = (V + N / of) / 2
        if i > 6:
            continue
        g = np.stack([field(V + h)[0] - field(V - h)[0] for h in np.eye(3) * 0.05], 1) / 0.1
        V -= g * (field(V)[0] / np.maximum((g ** 2).sum(1), 0.2))[:, None]
    return V, Q


def weights(V):
    """Which bone moves which point."""
    _, F, along = field(V)
    W = {}
    k = smooth(6, 0, F[4]) * smooth(-1, 9, along[4])  # the thumb grows out of the palm without a step
    near = np.exp(-(F[:4] - F[:4].min(0)) / 0.5)
    share = [*(near / near.sum(0) * (1 - k)), k]
    for name, s, w in zip(CHAINS, along, share):
        starts = np.r_[0, np.cumsum(np.linalg.norm(np.diff(BONE[name], axis=0), axis=1))[:2]]
        up = [np.ones(len(V)) if name == "thumb" else smooth(-3.5, 3.5, s), *(smooth(a - 2.6, a + 2.6, s) for a in starts[1:]), 0]
        for part, a, b in zip(("Proximal", "Intermediate", "Distal"), up, up[1:]):
            W[name.capitalize() + part] = w * (a - b)
    return {"Hand": 1 - sum(W.values()), **W}


def build():
    V, Q = skin()
    W = weights(V)
    made = []
    for side, word, m in (("L", "Left", np.array([1, 1, 1])), ("R", "Right", np.array([-1, 1, 1]))):
        ob = mesh(f"hand.{side}", V * m, Q if side == "L" else Q[:, ::-1], mat="skin")
        for bone, w in W.items():
            group = ob.vertex_groups.new(name=word + bone)
            for i in np.flatnonzero(w > 1e-3):
                group.add([int(i)], float(w[i]), "REPLACE")
        ob["joints"] = {k: (J * m * S).tolist() for k, J in BONE.items()}
        ob["palm"] = (np.stack([WRIST, D, A, OUT]) * m).tolist()
        made.append(ob)
    return made
