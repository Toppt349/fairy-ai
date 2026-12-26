"""blender --background work/model.blend --python look.py -- [--views front,left] [--k 3] [--near metres] [--shot name azimuth elevation x y row height w h]

Puts the painted textures and the outlines on the model of bake.py, saves work/painted.blend and takes pictures.
The views have no perspective, like the sheet; --near gives the --shot pictures a camera as near as that (their height does not count then).
"""
import os
import sys
import time

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
import preview
from common import GROUND, S
from parts import texture_of

ROOT = os.path.dirname(HERE)
# colour of the outline and its width in sheet pixels, by the first word of the object's name
INK = {"hair": ("615E80", 0.62), "face": ("3B3039", 0.62), "ear": ("4A3B45", 0.55), "hand": ("3B3039", 0.6), "neck": ("4A3B45", 0.55), "thigh": ("3B3039", 0.65), "button": ("4C4957", 0.55),
       "headband": ("283D83", 0.55), "star": ("283D83", 0.55), "belt": ("222A4C", 0.6), "boot": ("222A4C", 0.8), "heel": ("222A4C", 0.8)}
FINE = {"panel", "lapel", "collar", "pocket", "pen", "loop", "buckle"}
BARE = {"iris", "eyewhite", "lash", "lashwedge", "eyerim", "tiles", "wrist"}


def unlit(name, image=None, color=None, cull=False):
    """A colour straight into the surface socket shows as it is, and the glTF exporter writes it as an unlit material."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    c = nt.nodes.new("ShaderNodeTexImage" if image else "ShaderNodeRGB")
    if image:
        c.image = bpy.data.images.load(image)
    else:
        c.outputs[0].default_value = preview.srgb(color)
    nt.links.new(c.outputs[0], out.inputs[0])
    m.use_backface_culling = cull
    return m


def ink_of(ob):
    """(colour, width in sheet pixels) of the outline of an object, or None."""
    word = ob.name.split(".")[0]
    if ob.get("no_outline") or word in BARE:
        return None
    return INK.get(word, ("33313D", 0.65) if word in FINE else ("2A2833", 0.88))


def dress(outline=True):
    paint = {t: unlit(t, image=os.path.join(ROOT, "textures", f"{t}.png"), cull=t in ("flat", "hair")) for t in ("body", "hair", "face", "flat")}
    ink = {}
    for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
        me = ob.data
        me.materials.clear()
        me.materials.append(paint[texture_of(ob.name)])
        me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))
        if not outline or not ink_of(ob):
            continue
        color, width = ink_of(ob)
        if color not in ink:
            ink[color] = unlit("ink." + color, color=color, cull=True)
        me.materials.append(ink[color])
        mod = ob.modifiers.new("outline", "SOLIDIFY")
        mod.thickness, mod.offset = -width * S, -1
        mod.use_flip_normals, mod.use_rim = True, False
        mod.material_offset = 1
        if "line" in ob.vertex_groups:
            mod.vertex_group = "line"


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

    def opt(name, default):
        return args[args.index(name) + 1] if name in args else default

    dress()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "work", "painted.blend"))
    for ob in bpy.data.objects:
        ob.hide_render = ob.name.split(".")[0] in opt("--hide", "").split(",")
    k = int(opt("--k", 3))
    preview.setup(k)
    views = opt("--views", "front,left,back,right")
    os.makedirs(os.path.join(ROOT, "work", "views"), exist_ok=True)
    preview.some_views(os.path.join(ROOT, "work", "views"), [v for v in views.split(",") if v in {**preview.AZIMUTH, **preview.TURNED}])
    i = 0
    while "--shot" in args[i:]:
        i = args.index("--shot", i) + 1
        name, *v = args[i:i + 9]
        az, el, x, y, row, h, w_px, h_px = map(float, v)
        sc = bpy.context.scene
        sc.render.resolution_x, sc.render.resolution_y = int(w_px), int(h_px)
        preview.shot(os.path.join(ROOT, "work", "views", f"{name}.png"), azimuth=az, elevation=el, centre=(x, y, GROUND - row), height_px=h, near=float(opt("--near", 0)))
    print(f"looked at {time.time() - T0:.1f}s")
