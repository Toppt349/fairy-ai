"""blender --background work/model.blend --python rig.py

Puts bones into the painted model, ties every point to them, turns the outlines into geometry of their own and joins the
parts into Face, Hair, Body, Outfit and Outline. Writes work/rigged.blend.

Bone names follow Unity's humanoid; Blender's mirror tools understand them too. Places are sheet coordinates: x, y, row.
"""
import os
import sys
import time

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bmesh
import bpy
import look
import numpy as np
from common import GROUND, S, smooth, unit
from mathutils import Vector

ROOT = os.path.dirname(HERE)
CENTRE = [("Hips", None, (0, -18, 512), (0, -22, 474)), ("Spine", "Hips", (0, -22, 474), (0, -25, 436)), ("Chest", "Spine", (0, -25, 436), (0, -20, 388)),
          ("UpperChest", "Chest", (0, -20, 388), (0, -9, 304)), ("Neck", "UpperChest", (0, -9, 304), (0, -7, 266)), ("Head", "Neck", (0, -7, 266), (0, -7, 160))]
SHOULDER, ELBOW, WRIST = (71, 9.5, 338), (82.6, 11.5, 451), (126.6, -12.6, 592.5)
KNEE, ANKLE, BALL = (47.5, -11, 758), (72, 12, 1003), (80.5, -34, 1056)
SIDE = [("Shoulder", "UpperChest", (12, 2, 322), SHOULDER), ("UpperArm", "Shoulder", SHOULDER, ELBOW), ("LowerArm", "UpperArm", ELBOW, WRIST), ("Hand", "LowerArm", WRIST, (144.2, -19.4, 625)),
        ("UpperLeg", "Hips", (45, -15, 552), KNEE), ("LowerLeg", "UpperLeg", KNEE, ANKLE), ("Foot", "LowerLeg", ANKLE, BALL), ("Toes", "Foot", BALL, (86, -64, 1064)),
        ("Eye", "Head", (20.3, -26, 236.9), (20.3, -44, 236.9))]
FINGER = ("Proximal", "Intermediate", "Distal")
SKIRT = ("Skirt_Back{}", "Skirt_BackSide{}_L", "Skirt_Side{}_L", "Skirt_FrontSide{}_L", "Skirt_Front{}", "Skirt_FrontSide{}_R", "Skirt_Side{}_R", "Skirt_BackSide{}_R")  # every 45 degrees
SKIRT_ROWS = (492, 538, 584)
# in Blender the skirt goes along with the legs by itself, this much of the way when a leg goes forward, back; other programs have cloth or spring bones for it
FOLLOW = {"Skirt_Front1": (0.4, 0.1), "Skirt_FrontSide1_{}": (0.75, 0.15), "Skirt_Side1_{}": (0.5, 0.5), "Skirt_BackSide1_{}": (0.25, 0.75), "Skirt_Back1": (0.1, 0.35)}
# hair chain: the strand it runs through (her left, her right), the row where it leaves the head, how many bones
HAIR = {**{k: (f"hair.back.{s}", f"hair.back.{s}'", 262, 4) for k, s in (("A", "A"), ("B", "B2"), ("C", "C"), ("D", "D"), ("E", "E"), ("F", "F"), ("G", "G"))},
        "Side": ("hair.side.S1'", "hair.side.S1", 250, 4), "Lock": ("hair.lock.L", "hair.lock.R", 240, 3), "Fringe": ("hair.fringe.W3", "hair.fringe.L2", 186, 1)}
FACE = {"face", "ear", "eyewhite", "iris", "lash", "lashwedge", "eyerim", "lid", "brow", "mouth"}
HEAD = FACE | {"headband", "star"}
STIFF = {"button", "buckle"}  # small hard things that never bend

bones = {}  # name -> parent, head, tail (sheet units, z up), direction its Z axis looks


def at(p):
    return np.array([p[0], p[1], GROUND - p[2]], float)


def points(ob):
    V = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", V)
    return V.reshape(-1, 3) / S


def centre_line(ob):
    M, R, _ = ob["grid"]
    return points(ob)[:M * R].reshape(M, R, 3).mean(1)


def along(line, P):
    """Distance of every point from a line of points, and how far along it the nearest place is."""
    a, d = line[:-1], np.diff(line, axis=0)
    L = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    t = np.clip(((P[:, None] - a) * d).sum(-1) / L ** 2, 0, 1)
    far = np.linalg.norm(P[:, None] - a - t[..., None] * d, axis=-1)
    i, k = far.argmin(1), np.arange(len(P))
    return far[k, i], np.r_[0, np.cumsum(L)][i] + t[k, i] * L[i]


def shares(s, starts, soft):
    """How much a point at s belongs to what lies before the first start, to the first bone, to the second ..."""
    up = [smooth(a - soft, a + soft, s) for a in starts]
    return [1 - up[0], *(p - q for p, q in zip(up, up[1:])), up[-1]]


# ---------------------------------------------------------------- bones

def plan_bones():
    front = np.array([0, -1.0, 0])
    for name, parent, a, b in CENTRE:
        bones[name] = (parent, at(a), at(b), front)
    for word, m in (("Left", 1), ("Right", -1)):
        m = np.array([m, 1, 1])
        for name, parent, a, b in SIDE:
            alone = parent in ("Hips", "UpperChest", "Head")
            bones[word + name] = (parent if alone else word + parent, at(a) * m, at(b) * m, np.array([0, 0, 1.0]) if name in ("Eye", "Toes") else front)
        for finger, joints in bpy.data.objects[f"hand.{word[0]}"]["joints"].items():
            J = np.array([list(j) for j in joints]) / S
            curl = np.cross(J[1] - J[0], J[3] - J[2])  # turning about X closes the finger
            for i, part in enumerate(FINGER):
                name = word + finger.capitalize()
                bones[name + part] = (name + FINGER[i - 1] if i else word + "Hand", J[i], J[i + 1], np.cross(curl, J[i + 1] - J[i]))
    coat = points(bpy.data.objects["coat"])[:92 * 72].reshape(92, 72, 3)
    for c, name in enumerate(SKIRT):
        line = coat[:, c * 9]
        J = [np.array([np.interp(-GROUND + r, -line[:, 2], line[:, k]) for k in range(3)]) for r in SKIRT_ROWS] + [line[-1]]
        for i in range(3):
            bones[name.format(i + 1)] = (name.format(i) if i else "Hips", J[i], J[i + 1], (J[1] - [0, -12, J[1][2]]) * [1, 1, 0])
    chains = {}
    for k, (left, right, row, n) in HAIR.items():
        for tag, strand in (("L", left), ("R", right)):
            line = centre_line(bpy.data.objects[strand])
            s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
            start = np.interp(row, GROUND - line[:, 2], s)
            cut = np.linspace(start, s[-1], n + 1)
            J = np.stack([np.interp(cut, s, line[:, i]) for i in range(3)], 1)
            names = [f"Hair_{k}{i + 1}_{tag}" for i in range(n)]
            for i, name in enumerate(names):
                bones[name] = (names[i - 1] if i else "Head", J[i], J[i + 1], (J[i] + J[i + 1]) / 2 * [1, 1, 0] - [0, 10, 0])
            chains[k + tag] = (line, cut[:-1], names)
    return chains


def make_armature():
    arm = bpy.data.objects.new("Armature", bpy.data.armatures.new("Armature"))
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    groups = {}
    for name, (parent, a, b, z) in bones.items():
        e = arm.data.edit_bones.new(name)
        e.head, e.tail = Vector(a * S), Vector(b * S)
        e.align_roll(Vector(z))
        if parent:
            e.parent = arm.data.edit_bones[parent]
            e.use_connect = (e.head - e.parent.tail).length < 1e-6
        kind = "Hair" if name[:4] == "Hair" else "Skirt" if name[:5] == "Skirt" else "Fingers" if name.endswith(FINGER) else "Body"
        if kind not in groups:
            groups[kind] = arm.data.collections.new(kind)
        groups[kind].assign(e)
        e.color.palette = {"Body": "THEME09", "Fingers": "THEME03", "Skirt": "THEME01", "Hair": "THEME04"}[kind]
    bpy.ops.object.mode_set(mode="OBJECT")
    for word in ("Left", "Right"):
        for name, (ahead, back) in FOLLOW.items():
            c = arm.pose.bones[name.format(word[0])].constraints.new("COPY_ROTATION")
            c.target, c.subtarget = arm, word + "UpperLeg"
            c.target_space, c.owner_space, c.mix_mode = "LOCAL_OWNER_ORIENT", "LOCAL", "BEFORE"
            d = c.driver_add("influence").driver
            v = d.variables.new()
            v.type, v.targets[0].id, v.targets[0].bone_target = "TRANSFORMS", arm, word + "UpperLeg"
            v.targets[0].transform_type, v.targets[0].transform_space = "ROT_X", "LOCAL_SPACE"
            d.expression = f"lerp({back}, {ahead}, smoothstep(-0.4, 0.4, var))"
    arm.show_in_front, arm.data.display_type = True, "STICK"
    return arm


# ---------------------------------------------------------------- weights: what moves with which bone

def torso(P, neck):
    x, row = P[:, 0], GROUND - P[:, 2]
    out = dict(zip(("Hips", "Spine", "Chest", "UpperChest"), shares(-row, (-474, -436, -388), 17)))
    side = smooth(22, 62, np.abs(x)) * smooth(402, 348, row)
    up = smooth(316, 282, row) * neck
    out = {b: w * (1 - side) * (1 - up) for b, w in out.items()}
    out.update(Neck=up, LeftShoulder=side * (x > 0), RightShoulder=side * (x < 0))
    # the skirt hangs from the hips on eight chains; a point goes with the two next to it
    free = smooth(476, 512, row) * out["Hips"]
    out["Hips"] = out["Hips"] - free
    a = np.degrees(np.arctan2(x, P[:, 1] + 12)) % 360 / 45
    i = np.floor(a)
    t = smooth(0, 1, a - i)
    for j, part in enumerate(shares(row, SKIRT_ROWS[1:], 17)):
        for c, name in enumerate(SKIRT):
            out[name.format(j + 1)] = free * part * ((i == c) * (1 - t) + ((i + 1) % 8 == c) * t)
    return out


def leg(P, word):
    hip, upper, lower = shares(GROUND - P[:, 2], (566, 758), 23)
    return {"Hips": hip, word + "UpperLeg": upper, word + "LowerLeg": lower}


def foot(P, word):
    lower, foot = shares(GROUND - P[:, 2], (ANKLE[2],), 14)
    ahead = unit((np.array(BALL) - ANKLE)[:2])
    toe = smooth(-8, 8, (P[:, :2] * [1 if word == "Left" else -1, 1] - BALL[:2]) @ ahead)
    return {word + "LowerLeg": lower, word + "Foot": foot * (1 - toe), word + "Toes": foot * toe}


def sleeve(s, line, word):
    """s: how far down the arm."""
    elbow = along(line, at(ELBOW)[None] * [1 if word == "Left" else -1, 1, 1])[1][0]
    return dict(zip((word + "Shoulder", word + "UpperArm", word + "LowerArm"), shares(s, (26, elbow), 20)))


def past_wrist(P, word):
    m = [1 if word == "Left" else -1, 1, 1]
    d = unit(at(SIDE[3][3]) - at(ELBOW)) * m
    return smooth(-14, 7, (P - at(WRIST) * m) @ d)


def hair(ob, chains):
    """Every ring of a strand goes with the chain that runs nearest to it."""
    M, R, _ = ob["grid"]
    C = centre_line(ob)
    word = ob.name.split(".")[1]
    own = [k for k, h in HAIR.items() if ob.name in h[:2]]
    of = own or {"fringe": ["Fringe"], "lock": ["Lock"], "wisp": ["Lock"]}.get(word, [*"ABCDEFG", "Side"])
    tag = "L" if C[:, 0].mean() > 0 else "R"
    low = GROUND - C[:, 2] > (0 if word == "fringe" else 250)
    pick = min((k + tag for k in of), key=lambda k: along(chains[k][0], C[low] if low.any() else C)[0].mean())
    line, starts, names = chains[pick]
    s = np.maximum.accumulate(along(line, C)[1])
    if word == "fringe":  # by height, the strands do not lie on each other
        s = np.interp(GROUND - C[:, 2], GROUND - line[:, 2], np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    long = np.diff(starts).mean() if len(starts) > 1 else 30
    ring = np.r_[np.repeat(np.arange(M), R), 0, M - 1]
    return {b: w[ring] for b, w in zip(["Head", *names], shares(s, starts, 0.32 * long))}, pick


def tiles(ob, chains):
    """Each plate stays flat and hangs on the nearest bone; the locks bend with the nearest chain."""
    P = points(ob)
    first = [min(p.vertices) for p in ob.data.polygons]
    size = [len(p.vertices) for p in ob.data.polygons]
    names, W = np.empty(len(P), object), {}
    for a, n in zip(first, size):
        c = P[a:a + n].mean(0)
        k = min((k + ("L" if c[0] > 0 else "R") for k in "ABCDEFG"), key=lambda k: along(chains[k][0], c[None])[0][0])
        line, starts, chain = chains[k]
        if ob.name == "tiles.lock":
            for b, w in zip(["Head", *chain], shares(along(line, P[a:a + n])[1], starts, 0.32 * np.diff(starts).mean())):
                W.setdefault(b, np.zeros(len(P)))[a:a + n] = w
        else:
            names[a:a + n] = chain[max(np.searchsorted(starts, along(line, c[None])[1][0]) - 1, 0)]
    if W:
        return W
    names[np.equal(names, None)] = "Head"
    return {b: (names == b).astype(float) for b in set(names)}


def weigh(ob, chains):
    P = points(ob)
    n = ob.name.split(".")
    word = "Left" if P[:, 0].mean() > 0 else "Right"
    one = np.ones(len(P))
    if n[0] == "iris":
        return {word + "Eye": one}
    if n[0] in HEAD or ob.name in ("hair.dome", "hair.within", "hair.within.front") or (n[0] == "crease" and P[:, 2].mean() > GROUND - 260):
        return {"Head": one}
    if n[0] == "hair":
        w, chain = hair(ob, chains)
        print("  ", ob.name, "->", chain)
        return w
    if n[0] == "tiles":
        return tiles(ob, chains)
    if n[0] in ("cuff", "stripe"):
        return {word + "LowerArm": one}
    if n[0] in ("sleeve", "band0", "band1") or ob.name.startswith("seam.arm"):
        G = points(bpy.data.objects[f"sleeve.{word[0]}"]).reshape(-1, 36, 3)
        line = G.mean(1)
        s = np.repeat(np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))], 36) if n[0] == "sleeve" else one * along(line, P.mean(0)[None])[1]
        return sleeve(s, line, word)
    if n[0] == "wrist":
        k = past_wrist(P, word)
        return {word + "LowerArm": 1 - k, word + "Hand": k}
    if n[0] == "hand":
        k = past_wrist(P, word)
        W = {g.name: np.zeros(len(P)) for g in ob.vertex_groups}
        for i, v in enumerate(ob.data.vertices):
            for g in v.groups:
                W[ob.vertex_groups[g.group].name][i] = g.weight
        return {word + "LowerArm": 1 - k, **{b: w * k for b, w in W.items()}}
    if n[0] in ("boot", "heel", "sole"):
        return foot(P, word)
    if ob.name == "shorts":
        k = smooth(535, 580, GROUND - P[:, 2])
        left = smooth(-14, 14, P[:, 0])
        return {"Hips": 1 - k, "LeftUpperLeg": k * left, "RightUpperLeg": k * (1 - left)}
    if n[0] in ("thigh", "stocking", "garter", "shorts"):
        return leg(P, word)
    if n[0] == "neck":
        row = GROUND - P[:, 2]
        head = smooth(284, 262, row)
        neck = smooth(316, 282, row)
        return {"Head": head, "Neck": (1 - head) * neck, "UpperChest": (1 - head) * (1 - neck)}
    if n[0] in STIFF:
        return {b: w * one for b, w in torso(P.mean(0)[None], 0).items()}
    return torso(P, float(n[0] in ("sweater", "piping", "seam") and ob.name != "seam.back"))


def tie(ob, W):
    """Write the weights: at most four bones for every point, together exactly 1."""
    names = list(W)
    A = np.stack([np.broadcast_to(W[b], len(ob.data.vertices)) for b in names], 1).astype(float)
    if A.shape[1] > 4:
        np.put_along_axis(A, np.argsort(-A, 1)[:, 4:], 0, 1)
    A[A < 0.004] = 0
    A /= A.sum(1, keepdims=True)
    assert np.isfinite(A).all() and ((A > 0).sum(1) <= 4).all(), ob.name
    for g in [g for g in ob.vertex_groups if g.name != "line"]:
        ob.vertex_groups.remove(g)
    for j, b in enumerate(names):
        used = np.flatnonzero(A[:, j])
        if len(used):
            g = ob.vertex_groups.new(name=b)
            for i in used.tolist():
                g.add([i], A[i, j], "REPLACE")


# ---------------------------------------------------------------- outlines and joining

def shell(ob, inks):
    """The outline: the same surface a little larger and turned inside out."""
    color, width = look.ink_of(ob)
    line = np.ones(len(ob.data.vertices))
    if "line" in ob.vertex_groups:
        k = ob.vertex_groups["line"].index
        line = np.array([next((g.weight for g in v.groups if g.group == k), 0.0) for v in ob.data.vertices])
    out = ob.copy()
    out.data = me = ob.data.copy()
    out.name = "line." + ob.name
    bpy.context.scene.collection.objects.link(out)
    N = np.empty(len(me.vertices) * 3)
    me.vertex_normals.foreach_get("vector", N)
    me.vertices.foreach_set("co", ((points(ob) + N.reshape(-1, 3) * (width * line)[:, None]) * S).ravel())
    if color not in inks:
        inks[color] = look.unlit("line." + color, color=color, cull=True)
    me.materials.clear()
    me.materials.append(inks[color])
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(line[v.index] < 0.03 for v in f.verts)], context="FACES")
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return out


def join(name, obs, arm):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in obs:
        if "line" in o.vertex_groups:
            o.vertex_groups.remove(o.vertex_groups["line"])
        for k in list(o.keys()):
            del o[k]
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = ob.data.name = name
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    ob.parent = arm
    ob.modifiers.new("Armature", "ARMATURE").object = arm
    ob.data.calc_loop_triangles()
    print(f"{name}: {len(ob.data.vertices)} points, {len(ob.data.loop_triangles)} triangles, {len(ob.data.materials)} materials, {len(ob.vertex_groups)} bones")
    return ob


def region(name):
    word = name.split(".")[0]
    if word in ("hair", "headband", "star", "tiles"):
        return "Hair"
    if word in FACE or name.startswith("crease") and name.endswith(".001"):
        return "Face"
    return "Body" if word in ("neck", "hand", "thigh") else "Outfit"


def main():
    look.dress(outline=False)
    obs = [o for o in bpy.data.objects if o.type == "MESH"]
    chains = plan_bones()
    for ob in obs:
        tie(ob, weigh(ob, chains))
    print(f"weights at {time.time() - T0:.1f}s")
    inks = {}
    lines = [shell(ob, inks) for ob in obs if look.ink_of(ob)]
    parts = {k: [o for o in obs if region(o.name) == k] for k in ("Face", "Hair", "Body", "Outfit")}
    arm = make_armature()
    for k, group in {**parts, "Outline": lines}.items():
        ob = join(k, group, arm)
        assert all(g.name in arm.data.bones for g in ob.vertex_groups)
    print(f"{len(arm.data.bones)} bones")
    bpy.context.scene.view_settings.view_transform = "Standard"
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "work", "rigged.blend"))
    print(f"rigged at {time.time() - T0:.1f}s")


if __name__ == "__main__":
    main()
