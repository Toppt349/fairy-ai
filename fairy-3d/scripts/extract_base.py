"""Once: take the hand and one ear out of Blender's CC0 "Human Base Meshes" bundle into reference/base_parts.npz.

blender --background --factory-startup --python extract_base.py
"""
import glob
import os

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = glob.glob(os.path.join(ROOT, "downloads", "base-meshes", "*", "human_base_meshes_bundle.blend"))[0]

with bpy.data.libraries.load(BLEND) as (src, dst):
    dst.objects = [n for n in src.objects if n.startswith("Hand") and "Realistic" in n] + ["GEO-head_stylized"]
hand, head = dst.objects


def arrays(o):
    me = o.data
    V = np.array([v.co[:] for v in me.vertices])
    F = [tuple(p.vertices) for p in me.polygons]
    S = np.zeros(len(F), np.int32)
    me.attributes[".sculpt_face_set"].data.foreach_get("value", S)
    return V, F, S


def pack(F):  # quads and triangles in one array, -1 where there is no fourth corner
    return np.array([tuple(f) + (-1,) * (4 - len(f)) for f in F], np.int32)


V, F, S = arrays(hand)
quad = [i for i, f in enumerate(F) if len(f) <= 4]  # the only bigger face closes the wrist, which the sleeve hides
out = {"hand_v": V, "hand_f": pack([F[i] for i in quad]), "hand_set": S[quad]}

V, F, S = arrays(head)
keep = [f for f, s in zip(F, S) if s == 29 and V[list(f), 0].mean() > 0]
used = np.unique([i for f in keep for i in f])
new = -np.ones(len(V), np.int32)
new[used] = np.arange(len(used))
out.update(ear_v=V[used], ear_f=pack([tuple(new[i] for i in f) for f in keep]))
np.savez_compressed(os.path.join(ROOT, "reference", "base_parts.npz"), **out)
print("SAVED", {k: v.shape for k, v in out.items()})
