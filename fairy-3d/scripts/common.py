"""Shared modelling helpers (run inside Blender).

Shapes are described in reference pixels, see ref.py: x = her left, y = to her back, z = up.
S turns them into metres when the mesh is made.
"""
import math

import bmesh
import bpy
import numpy as np

S = 0.00188  # metres per reference pixel: 915 px tall -> 1.72 m
GROUND = 1070.0
FX, LY = 264.7, 620.0  # the model axis in the front view and in the left view


def Z(py):
    """Row of the reference sheet -> height."""
    return GROUND - np.asarray(py, float)


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def curve(t, P, tq):
    """Shape-preserving cubic through P (K, ...) at parameters t; never overshoots between two keys."""
    t = np.asarray(t, float)
    P = np.asarray(P, float)
    tq = np.asarray(tq, float)
    flat = P.reshape(len(t), -1)
    h = np.diff(t)[:, None]
    d = np.diff(flat, axis=0) / h
    m = np.empty_like(flat)
    m[0], m[-1] = d[0], d[-1]
    if len(t) > 2:
        w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        same = d[:-1] * d[1:] > 0
        with np.errstate(divide="ignore", invalid="ignore"):
            hm = (w1 + w2) / (w1 / d[:-1] + w2 / d[1:])
        m[1:-1] = np.where(same, hm, 0)
    i = np.clip(np.searchsorted(t, tq, side="right") - 1, 0, len(t) - 2)
    hh = (t[i + 1] - t[i])[:, None]
    s = ((tq - t[i])[:, None]) / hh
    out = ((1 + 2 * s) * (1 - s) ** 2 * flat[i] + s * (1 - s) ** 2 * hh * m[i]
           + s * s * (3 - 2 * s) * flat[i + 1] + s * s * (s - 1) * hh * m[i + 1])
    return out.reshape((len(tq),) + P.shape[1:])


def flow(t, P, tq):
    """Catmull-Rom style cubic: rounder than curve(), for centre lines."""
    t = np.asarray(t, float)
    P = np.asarray(P, float)
    tq = np.asarray(tq, float)
    flat = P.reshape(len(t), -1)
    d = np.diff(flat, axis=0) / np.diff(t)[:, None]
    m = np.empty_like(flat)
    m[0], m[-1] = d[0], d[-1]
    if len(t) > 2:
        h = np.diff(t)
        w = (h[1:] / (h[1:] + h[:-1]))[:, None]
        m[1:-1] = w * d[:-1] + (1 - w) * d[1:]
    i = np.clip(np.searchsorted(t, tq, side="right") - 1, 0, len(t) - 2)
    hh = (t[i + 1] - t[i])[:, None]
    s = ((tq - t[i])[:, None]) / hh
    out = ((1 + 2 * s) * (1 - s) ** 2 * flat[i] + s * (1 - s) ** 2 * hh * m[i]
           + s * s * (3 - 2 * s) * flat[i + 1] + s * s * (s - 1) * hh * m[i + 1])
    return out.reshape((len(tq),) + P.shape[1:])


def angles(N):
    """Angles round the body: 0 = back, quarter = her left, half = front."""
    return np.arange(N) * 2 * np.pi / N


def spow(v, e):
    return np.sign(v) * np.abs(v) ** e


def ring(cx, z, rx, front, back, cy=None, N=48, nf=2.0, nb=2.0):
    """Closed horizontal outline: half width rx, reaching from y = front to y = back."""
    a = angles(N)
    cy = (front + back) / 2 if cy is None else cy
    s, c = np.sin(a), np.cos(a)
    n = np.where(c < 0, nf, nb)
    x = cx + rx * spow(s, 2 / n)
    y = cy + np.where(c < 0, cy - front, back - cy) * spow(c, 2 / n)
    return np.stack([x, y, np.full(N, float(z))], -1)


def skin(rings, t=None, rows=None, tq=None, how=curve):
    """Surface through a list of rings (K, N, 3) -> (rows, N, 3)."""
    R = np.asarray(rings, float)
    if t is None:
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R, axis=0), axis=2).mean(1))]
    t = np.asarray(t, float)
    if tq is None:
        tq = np.linspace(t[0], t[-1], rows)
    return how(t, R, tq)


def grid_faces(M, N, closed=True, offset=0, flip=False):
    F = []
    for i in range(M - 1):
        for j in range(N if closed else N - 1):
            k = (j + 1) % N
            f = (offset + i * N + j, offset + i * N + k, offset + (i + 1) * N + k, offset + (i + 1) * N + j)
            F.append(f[::-1] if flip else f)
    return F


def material(name):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    return m


def mesh(name, V, F, uv=None, mat=None, mats=None, face_mat=None, smooth_shade=True, solid=False):
    """Make an object. V in pixels; uv is a list with one (u, v) tuple per face corner.

    solid: the faces close a volume, so let Blender turn them all outwards.
    """
    me = bpy.data.meshes.new(name)
    me.from_pydata((np.asarray(V, float) * S).tolist(), [], [tuple(int(i) for i in f) for f in F])
    if uv is not None:
        layer = me.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.asarray([c for f in uv for c in f], float).ravel())
    if solid:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bm.calc_volume(signed=True) < 0:  # thin bent sheets sometimes come out inside-out
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    for m in (mats or ([mat] if mat else [])):
        me.materials.append(material(m))
    if face_mat is not None:
        me.polygons.foreach_set("material_index", np.asarray(face_mat, np.int32))
    if smooth_shade:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def tube(name, G, mat=None, closed=True, cap=(False, False), flip=False, uv_box=(0, 0, 1, 1), no_outline=False, **kw):
    """Object from a grid of points G (M, N, 3): rows along the part, columns round it."""
    M, N = G.shape[:2]
    V = G.reshape(-1, 3)
    F = grid_faces(M, N, closed, flip=flip)
    u0, v0, u1, v1 = uv_box
    us = np.linspace(u0, u1, N + 1 if closed else N)
    row = np.r_[0, np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1))]
    vs = v1 - (v1 - v0) * row / max(row[-1], 1e-9)
    UV = []
    for i in range(M - 1):
        for j in range(N if closed else N - 1):
            q = [(us[j], vs[i]), (us[j + 1], vs[i]), (us[j + 1], vs[i + 1]), (us[j], vs[i + 1])]
            UV.append(q[::-1] if flip else q)
    V = V.tolist()
    for end, want in ((0, cap[0]), (M - 1, cap[1])):
        if want:
            V.append(G[end].mean(0).tolist())
            c = len(V) - 1
            for j in range(N if closed else N - 1):
                k = (j + 1) % N
                f = (end * N + k, end * N + j, c) if end == 0 else (end * N + j, end * N + k, c)
                q = [(us[j + 1], vs[end]), (us[j], vs[end]), ((us[j] + us[j + 1]) / 2, vs[end])]
                q = q if end == 0 else [q[1], q[0], q[2]]
                F.append(f[::-1] if flip else f)
                UV.append(q[::-1] if flip else q)
    ob = mesh(name, V, F, UV, mat, **kw)
    if no_outline:
        ob["no_outline"] = True
    return ob


def mirror_x(G):
    """The same grid for the other side of the body (columns reversed so it still faces outwards)."""
    H = np.asarray(G, float).copy()
    H[..., 0] *= -1
    return H[:, ::-1]


def rot(axis, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def keyed_ring(keys, N):
    """Closed, left-right symmetric outline through points given from back centre to front centre (x, y, row)."""
    k = np.asarray(keys, float).copy()
    k[:, 2] = Z(k[:, 2])
    left = k[1:-1][::-1] * [-1, 1, 1]
    P = np.concatenate([k, left, k[:1]])
    P = np.concatenate([P[-4:-1], P, P[1:4]])  # wrap, so the seam is smooth too
    n = len(k) * 2 - 2
    return flow(np.arange(-3, n + 4), P, np.arange(N) * n / N)


class Caster:
    """Finds points on a finished surface from sheet coordinates."""

    def __init__(self, G, closed=True):
        from mathutils.bvhtree import BVHTree
        M, N = G.shape[:2]
        self.G = G
        self.tree = BVHTree.FromPolygons(G.reshape(-1, 3).tolist(), grid_faces(M, N, closed))

    def _cast(self, o, d, lift):
        hit, n, _, _ = self.tree.ray_cast(o, d)
        if hit is None:
            hit, n, _, _ = self.tree.find_nearest(o)
        n = np.array(n)
        if n @ np.array(d) > 0:
            n = -n
        return np.array(hit) + n * lift, n

    def front(self, x, row, lift=0.0):
        """x is relative to the body axis (her left positive), row is the sheet's row."""
        return self._cast((x, -400, float(Z(row))), (0, 1, 0), lift)

    def back(self, x, row, lift=0.0):
        return self._cast((x, 400, float(Z(row))), (0, -1, 0), lift)

    def side(self, y, row, sign=1, lift=0.0):
        return self._cast((sign * 400, y, float(Z(row))), (-sign, 0, 0), lift)

    def front_many(self, X, R, lift=0.0):
        X, R = np.broadcast_arrays(np.asarray(X, float), np.asarray(R, float))
        L = np.broadcast_to(np.asarray(lift, float), X.shape)
        return np.array([self.front(x, r, h)[0] for x, r, h in zip(X.ravel(), R.ravel(), L.ravel())]).reshape(X.shape + (3,))


def slab(name, top, mat, depth, normal=None, away=None, uv_box=(0, 0, 1, 1), **kw):
    """A sheet with thickness: the open grid `top` (M, N, 3) plus walls going `depth` back along the normal.

    away: a direction the visible side roughly faces, to pick the right sign of the normal.
    """
    M, N = top.shape[:2]
    n = normals(top, closed=False) if normal is None else np.broadcast_to(np.asarray(normal, float), top.shape)
    if away is not None:
        n = np.where((n @ np.asarray(away, float))[..., None] < 0, -n, n)
    back = top - n * depth
    V = np.concatenate([top.reshape(-1, 3), back.reshape(-1, 3)])
    F = grid_faces(M, N, False)
    F += [tuple(i + M * N for i in f)[::-1] for f in F]
    edge = [(i, 0) for i in range(M)] + [(M - 1, j) for j in range(1, N)]
    edge += [(i, N - 1) for i in range(M - 2, -1, -1)] + [(0, j) for j in range(N - 2, 0, -1)]
    e = [i * N + j for i, j in edge]
    F += [(a, b, b + M * N, a + M * N) for a, b in zip(e, e[1:] + e[:1])]
    u0, v0, u1, v1 = uv_box
    uvv = [(u0 + (u1 - u0) * j / (N - 1), v1 - (v1 - v0) * i / (M - 1)) for i in range(M) for j in range(N)] * 2
    UV = [[uvv[i] for i in f] for f in F]
    return mesh(name, V, F, UV, mat, solid=True, **kw)


def ribbon(name, P, nrm, mat, width=1.0, lift=0.5, closed=False):
    """A thin flat strip along points P (K, 3), lying on a surface with normals nrm."""
    P, nrm = np.asarray(P, float), np.asarray(nrm, float)
    t = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
    side = unit(np.cross(unit(t), nrm))
    c = P + nrm * lift
    G = np.stack([P + side * width / 2 - nrm * 0.3, c + side * width * 0.36, c - side * width * 0.36,
                  P - side * width / 2 - nrm * 0.3], 1)
    if closed:
        G = np.concatenate([G, G[:1]])
    return tube(name, G, mat, closed=True, cap=(not closed, not closed), solid=True, no_outline=True)


def disc(name, centre, normal, r, height, mat, up=(0, 0, 1), N=28, profile=None, rx=None):
    """Round button: rings from the rim to the middle."""
    n = unit(normal)
    e1 = unit(np.cross(up, n))
    e2 = np.cross(n, e1)
    a = np.arange(N) * 2 * np.pi / N
    profile = profile or [(1.0, -0.6), (1.0, 0.45), (0.94, 0.8), (0.8, 1.0), (0.4, 1.0)]
    G = np.array([centre + (np.cos(a)[:, None] * e1 * (rx or r) + np.sin(a)[:, None] * e2 * r) * s + n * height * h
                  for s, h in profile])
    return tube(name, G, mat, cap=(True, True), solid=True)


def normals(G, closed=True):
    """Outward normals of a point grid (M, N, 3) whose rows go down and columns go round as in angles()."""
    if closed:
        du = np.roll(G, -1, 1) - np.roll(G, 1, 1)
    else:
        du = np.gradient(G, axis=1)
    dv = np.gradient(G, axis=0)
    return unit(np.cross(du, dv))
