"""Hands: the CC0 base hand, bone by bone moved onto the joints read off the sheet."""
import os

import bmesh
import numpy as np
from common import S, Z, mesh, smooth, unit

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = os.path.join(os.path.dirname(HERE), "reference", "base_parts.npz")

# face sets of the base mesh, from the knuckle to the tip
FINGERS = {"index": (19, 16, 3), "middle": (18, 15, 4), "ring": (17, 14, 5), "little": (13, 12, 11), "thumb": (23, 22, 21)}
PALM = 24
BONES = {PALM: "Hand", **{s: name.capitalize() + part for name, chain in FINGERS.items() for s, part in zip(chain, ("Proximal", "Intermediate", "Distal"))}}
# knuckle, the two finger joints and the tip on the sheet: distance from the body axis, y, row
TARGET = {"index": [(145.0, -26.4, 624), (146.0, -27, 641), (143.2, -27.4, 654), (138.8, -27.6, 665)],
          "middle": [(144.2, -19.4, 625), (142.2, -20.2, 643), (137.0, -20.4, 655.5), (129.6, -20.2, 665)],
          "ring": [(143.0, -12.6, 624), (139.6, -13.2, 640.5), (134.0, -13.4, 651.5), (126.2, -13.4, 658.6)],
          "little": [(141.3, -5.6, 621), (137.2, -6.8, 633.5), (131.8, -7.8, 641.8), (125.0, -8.4, 648.6)],
          "thumb": [(123.2, -18.6, 602), (125.8, -27.6, 614.5), (127.6, -32.4, 627), (128.6, -35.0, 639.5)]}
THICK = {"index": (320, 295, 245), "middle": (320, 295, 245), "ring": (318, 292, 242), "little": (320, 295, 245),
         "thumb": (375, 335, 265)}  # pixels per metre across the bone, finer towards the tips
WRIST = np.array([126.6, -12.6, float(Z(592.5))])  # where the hand meets the sleeve (her left)
WRIST_BASE = np.array([0.002, 0.002, 0.012])  # the same place in the base mesh


def load():
    d = np.load(PARTS)
    F = [tuple(int(i) for i in f if i >= 0) for f in d["hand_f"]]
    return d["hand_v"].copy(), F, d["hand_set"]


def joints(V, F, sets):
    """Joint positions: the middle of the seam between two neighbouring face sets."""
    of = {}
    for f, s in zip(F, sets):
        of.setdefault(int(s), set()).update(f)
    out = {}
    for name, (a, b, c) in FINGERS.items():
        seam = [np.array(sorted(of[p] & of[q])) for p, q in ((PALM, a), (a, b), (b, c))]
        tip = V[sorted(of[c])]
        j = [V[s].mean(0) for s in seam]
        d = unit(j[2] - j[1])
        j.append(tip[np.argmax(tip @ d)] * 0.5 + (j[2] + d * ((tip @ d).max() - j[2] @ d)) * 0.5)
        out[name] = np.array(j)
    return out


def weights(V, F, sets):
    """Which bone moves which vertex: by face set, then softened over the neighbours."""
    names = [PALM] + [s for f in FINGERS.values() for s in f]
    W = np.zeros((len(V), len(names)))
    centres = {s: V[np.unique([i for f, t in zip(F, sets) if t == s for i in f])].mean(0) for s in names}
    for f, s in zip(F, sets):
        s = int(s)
        if s not in names:  # nails belong to the nearest finger tip
            m = V[list(f)].mean(0)
            s = min((v[2] for v in FINGERS.values()), key=lambda t: np.linalg.norm(centres[t] - m))
        for i in f:
            W[i, names.index(s)] += 1
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    E = np.array(sorted({tuple(sorted((f[i], f[(i + 1) % len(f)]))) for f in F for i in range(len(f))}))
    deg = np.bincount(E.ravel(), minlength=len(V))[:, None]
    for _ in range(3):
        N = np.zeros_like(W)
        np.add.at(N, E[:, 0], W[E[:, 1]])
        np.add.at(N, E[:, 1], W[E[:, 0]])
        W = 0.5 * W + 0.5 * N / np.maximum(deg, 1)
    root = [names.index(PALM), names.index(FINGERS["thumb"][0])]
    for _ in range(14):  # the thumb grows out of the palm without a step
        N = np.zeros((len(V), 2))
        np.add.at(N, E[:, 0], W[E[:, 1]][:, root])
        np.add.at(N, E[:, 1], W[E[:, 0]][:, root])
        both = W[:, root].sum(1, keepdims=True)
        part = 0.5 * W[:, root] + 0.5 * N / np.maximum(deg, 1)
        W[:, root] = part / np.maximum(part.sum(1, keepdims=True), 1e-9) * both
    return W / W.sum(1, keepdims=True), names


def turn(a, b):
    """Smallest rotation from direction a to direction b."""
    v, c = np.cross(a, b), a @ b
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def frame(wrist, knuckles):
    """Hand axes: towards the fingers, towards the index side, out of the palm."""
    d = unit(knuckles.mean(0) - wrist)
    side = knuckles[0] - knuckles[3]
    side = unit(side - d * (side @ d))
    return np.stack([d, side, np.cross(d, side)], 1)


def right_hand():
    """Vertices, faces, joints and bone weights of her right hand in body pixels."""
    V, F, sets = load()
    J = joints(V, F, sets)
    W, names = weights(V, F, sets)
    T = {k: np.stack([-np.array(v, float)[:, 0], np.array(v, float)[:, 1], Z(np.array(v)[:, 2])], 1) for k, v in TARGET.items()}
    wrist = WRIST * [-1, 1, 1]
    four = ("index", "middle", "ring", "little")
    kb, kt = np.array([J[n][0] for n in four]), np.array([T[n][0] for n in four])
    A, B = frame(WRIST_BASE, kb), frame(wrist, kt)
    R = B @ A.T
    long = np.linalg.norm(kt.mean(0) - wrist) / np.linalg.norm(kb.mean(0) - WRIST_BASE)
    wide = np.linalg.norm(kt[0] - kt[3]) / np.linalg.norm(kb[0] - kb[3])
    M = {PALM: (B @ np.diag([long, wide * 1.1, 390]) @ A.T, WRIST_BASE, wrist)}
    for name, chain in FINGERS.items():
        for k, s in enumerate(chain):
            b, t = J[name][k + 1] - J[name][k], T[name][k + 1] - T[name][k]
            u, w = unit(b), THICK[name][k]
            stretch = w * np.eye(3) + (np.linalg.norm(t) / np.linalg.norm(b) - w) * np.outer(u, u)
            M[s] = (turn(R @ u, unit(t)) @ R @ stretch, J[name][k], T[name][k])
    out = sum(W[:, i:i + 1] * ((V - M[s][1]) @ M[s][0].T + M[s][2]) for i, s in enumerate(names))
    # the wrist fills the opening of the sleeve; further inside it is thinner, so it never pokes through
    h = (wrist - out) @ B[:, 0]
    k = smooth(-15, -2, h)
    for e, half in ((B[:, 1], 11.2), (B[:, 2], 9.3)):
        p = (out - wrist) @ e
        lo, hi = p[np.abs(h) < 2.5].min(), p[np.abs(h) < 2.5].max()
        out = out + np.outer(((p - (lo + hi) / 2) * 2 * half / (hi - lo) * (1 - 0.36 * smooth(-0.8, 2.4, h)) - p) * k, e)
    q = out - wrist  # rounded corners: the sleeve is an ellipse
    r = np.hypot(q @ B[:, 1] / 10.9, q @ B[:, 2] / 9.0)
    out = out - (q - np.outer(q @ B[:, 0], B[:, 0])) * ((1 - 1 / np.maximum(r, 1)) * smooth(-10, -3, h))[:, None]
    sleeve = np.array([3.5, -2.6, 12.0]) / 12.0  # above the wrist the stub follows the sleeve
    out += np.maximum(h, 0)[:, None] * (sleeve + B[:, 0])
    return out, F, T, h, {BONES[s]: W[:, i] for i, s in enumerate(names)}


def build():
    V, F, T, h, W = right_hand()
    keep = [f for f in F if h[list(f)].max() < 8]
    used = np.unique([i for f in keep for i in f])
    new = {int(o): n for n, o in enumerate(used)}
    keep = [tuple(new[i] for i in f) for f in keep]
    made = []
    for side, m in (("R", np.array([1, 1, 1])), ("L", np.array([-1, 1, 1]))):
        ob = mesh(f"hand.{side}", V[used] * m, keep if side == "R" else [f[::-1] for f in keep], mat="skin")
        for bone, w in W.items():  # cutting the edges below also halves the weights
            group = ob.vertex_groups.new(name={"L": "Left", "R": "Right"}[side] + bone)
            for i, v in enumerate(w[used]):
                if v > 1e-4:
                    group.add([i], float(v), "REPLACE")
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True, smooth=1.0)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.polygons.foreach_set("use_smooth", np.ones(len(ob.data.polygons), bool))
        ob["joints"] = {k: (v * m * S).tolist() for k, v in T.items()}
        made.append(ob)
    return made
