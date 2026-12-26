"""blender --background --factory-startup --python bake.py [-- body hair face views]   (each can run in a process of its own)

Builds every part, lays all surfaces out in three textures and writes what paint.py needs:
work/model.blend, work/maps/<texture>_pos|nor|ids.npy, work/maps/view_<name>.npy and work/maps/objects.json.
"""
import importlib
import json
import math
import os
import sys
import time

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
import preview
from common import S
from parts import FLAT, PARTS, SIZES, kind, texture_of

ROOT = os.path.dirname(HERE)
MAPS = os.path.join(ROOT, "work", "maps")
PAD = 6
VIEW_K = 3  # picture pixels per sheet pixel in the view maps
WHAT = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [*SIZES, "views"]
RANGE = 1200.0  # positions are stored as p / RANGE + 0.5


def meshes():
    return sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name)


def arrays(ob):
    """Loop vertex index, loop uv, vertex positions in sheet units, vertex normals."""
    me = ob.data
    L = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", L)
    U = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", U)
    V = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", V)
    N = np.empty(len(me.vertices) * 3, np.float32)
    me.vertex_normals.foreach_get("vector", N)
    return L, U.reshape(-1, 2), V.reshape(-1, 3) / S, N.reshape(-1, 3)


def uv_size(ob):
    """Mean width and height in sheet pixels of the whole 0..1 square."""
    me = ob.data
    me.calc_loop_triangles()
    L, U, V, _ = arrays(ob)
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", T)
    T = T.reshape(-1, 3)
    a, b, c = (U[T[:, i]].astype(float) for i in range(3))
    A, B, C = (V[L[T[:, i]]].astype(float) for i in range(3))
    d1, d2 = b - a, c - a
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    ok = np.abs(det) > 1e-9
    d1, d2, det, e1, e2 = d1[ok], d2[ok], det[ok, None], (B - A)[ok], (C - A)[ok]
    pu = np.linalg.norm((e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det, axis=1)
    pv = np.linalg.norm((e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det, axis=1)
    w = np.abs(det[:, 0])
    return float((pu * w).sum() / w.sum()), float((pv * w).sum() / w.sum())


def unwrap(ob):
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")


def pack(items, width, height):
    """Rows of rectangles, tallest first. items: name -> (w, h). Returns the scale used and name -> (x, y, w, h)."""
    order = sorted(items, key=lambda n: -items[n][1])
    scale = 12.0
    while True:
        x = y = row = 0
        out = {}
        for n in order:
            w, h = (max(8, int(round(v * scale))) for v in items[n])
            if w + 2 * PAD > width:
                break
            if x + w + 2 * PAD > width:
                x, y, row = 0, y + row, 0
            out[n] = (x + PAD, y + PAD, w, h)
            x += w + 2 * PAD
            row = max(row, h + 2 * PAD)
        if len(out) == len(items) and y + row <= height:
            return scale, out
        scale *= 0.985


def emission(name, fill):
    """Material that shows a value as it is. fill(tree) returns the socket with the colour."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, em = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission")
    nt.links.new(fill(nt), em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs[0])
    return m


def picture(scene, w, h, path):
    """Render to a float array (h, w, 4), first row on top."""
    r = scene.render
    r.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 1
    r.filter_size = 0.01
    r.dither_intensity = 0
    r.film_transparent = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.image_settings.file_format = "OPEN_EXR"
    r.image_settings.color_depth = "32"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.exr_codec = "NONE"
    r.filepath = path
    bpy.ops.render.render(write_still=True, scene=scene.name)
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = "Non-Color"
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    os.remove(path)
    return a.reshape(h, w, 4)[::-1]


def flat_copy(obs, index):
    """All given objects as one mesh laid out in texture space, carrying position, normal and local uv."""
    P, F, pos, nor, ids = [], [], [], [], []
    start = 0
    for ob in obs:
        L, U, V, N = arrays(ob)
        me = ob.data
        loc = ob["uv0"]
        n = len(me.polygons)
        first, total = np.empty(n, np.int32), np.empty(n, np.int32)
        me.polygons.foreach_get("loop_start", first)
        me.polygons.foreach_get("loop_total", total)
        rank = np.empty(len(L), np.float32)
        for k in range(n):
            rank[first[k]:first[k] + total[k]] = k
        # where two sides of a sheet share the same place, the visible one was made first
        P.append(np.stack([U[:, 0], U[:, 1], -rank * 1e-5], 1))
        pos.append(V[L] / RANGE + 0.5)
        nor.append(N[L] * 0.5 + 0.5)
        x, y, w, h = loc
        ids.append(np.stack([np.full(len(L), index[ob.name] / 1024), (U[:, 0] - x) / w, (U[:, 1] - y) / h], 1))
        F += [tuple(range(start + a, start + a + t)) for a, t in zip(first.tolist(), total.tolist())]
        start += len(L)
    me = bpy.data.meshes.new("flat")
    me.from_pydata(np.concatenate(P).tolist(), [], F)
    for name, data in (("pos", pos), ("nor", nor), ("ids", ids)):
        at = me.attributes.new(name, "FLOAT_VECTOR", "POINT")
        at.data.foreach_set("vector", np.concatenate(data).astype(np.float32).ravel())
    return me


def main():
    os.makedirs(MAPS, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for p in PARTS:
        importlib.import_module(p).build()
    print(f"built at {time.time() - T0:.1f}s")
    obs = meshes()
    index = {o.name: i + 1 for i, o in enumerate(obs)}
    for ob in obs:
        if ob.data.uv_layers.active is None:
            unwrap(ob)
    info = {}
    for tex, (tw, th) in SIZES.items():
        mine = [o for o in obs if texture_of(o.name) == tex]
        items = {}
        for o in mine:
            w, h = uv_size(o)
            f = kind(o.name)[1]
            items[o.name] = (w * f, h * f)
        scale, boxes = pack(items, tw, th)
        print(f"{tex}: {len(mine)} objects, {scale:.2f} texels per sheet pixel")
        for o in mine:
            x, y, w, h = boxes[o.name]
            L, U, _, _ = arrays(o)
            u0, v0, uw, vh = x / tw, 1 - (y + h) / th, w / tw, h / th
            o.data.uv_layers.active.data.foreach_set("uv", (U * [uw, vh] + [u0, v0]).astype(np.float32).ravel())
            o["uv0"] = [u0, v0, uw, vh]
            info[o.name] = dict(id=index[o.name], tex=tex, kind=kind(o.name)[0], box=[x, y, w, h], grid=list(o.get("grid", [])),
                                scale=scale * kind(o.name)[1])
            if "palm" in o:  # the painter puts nails and lines where the bones are
                info[o.name]["hand"] = dict(palm=[list(p) for p in o["palm"]], fingers=[[[c / S for c in p] for p in J] for J in o["joints"].values()])
    swatch = sorted(FLAT)
    for o in obs:  # plain parts all point at one patch of colour per material
        if texture_of(o.name) == "flat":
            names = [m.name for m in o.data.materials]
            slot = np.empty(len(o.data.polygons), np.int32)
            o.data.polygons.foreach_get("material_index", slot)
            uv = np.empty((len(o.data.loops), 2), np.float32)
            tile = np.empty(len(o.data.loops) * 2, np.float32)
            o.data.uv_layers.active.data.foreach_get("uv", tile)
            tile = tile.reshape(-1, 2)
            for p, s in zip(o.data.polygons, slot):
                i = swatch.index(names[s])
                for li in p.loop_indices:
                    uv[li] = ((i % 8) + 0.15 + 0.7 * tile[li, 0]) / 8, 1 - ((i // 8) + 0.85 - 0.7 * tile[li, 1]) / 8
            o.data.uv_layers.active.data.foreach_set("uv", uv.ravel())
            info[o.name] = dict(id=index[o.name], tex="flat", kind="flat")
    if "views" in WHAT:
        json.dump(dict(objects=info, swatch=swatch, range=RANGE, view_k=VIEW_K, sizes=SIZES), open(os.path.join(MAPS, "objects.json"), "w"), indent=0)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "work", "model.blend"))
    print(f"laid out at {time.time() - T0:.1f}s")

    # the surfaces seen from the texture
    main_scene = bpy.context.scene
    sc = bpy.data.scenes.new("flat")
    sc.view_settings.view_transform = "Standard"
    cam = bpy.data.objects.new("flatcam", bpy.data.cameras.new("flatcam"))
    cam.data.type = "ORTHO"
    sc.collection.objects.link(cam)
    sc.camera = cam
    at = {}
    for name in ("pos", "fine", "nor", "ids"):
        def fill(nt, name=name):
            n = nt.nodes.new("ShaderNodeAttribute")
            n.attribute_name = "pos" if name == "fine" else name
            if name != "fine":
                return n.outputs["Vector"]
            # pictures only keep 11 bits, so the place within 8 sheet pixels gets a picture of its own
            m, f = nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeVectorMath")
            m.operation, f.operation = "SCALE", "FRACTION"
            m.inputs["Scale"].default_value = RANGE / 8
            nt.links.new(n.outputs["Vector"], m.inputs[0])
            nt.links.new(m.outputs[0], f.inputs[0])
            return f.outputs[0]
        at[name] = emission("flat." + name, fill)
    for tex, (tw, th) in SIZES.items():
        if tex not in WHAT:
            continue
        me = flat_copy([o for o in obs if texture_of(o.name) == tex], index)
        ob = bpy.data.objects.new("flat." + tex, me)
        sc.collection.objects.link(ob)
        ob.scale = (1, th / tw, 1)
        cam.location = (0.5, 0.5 * th / tw, 5)
        cam.data.ortho_scale = max(1, th / tw)
        got = {}
        for name, m in at.items():
            me.materials.clear()
            me.materials.append(m)
            got[name] = picture(sc, tw, th, os.path.join(MAPS, f"tmp_{WHAT[0]}.exr"))
        fine = got.pop("fine")[..., :3] * 8
        rough = got["pos"][..., :3] * RANGE
        got["pos"][..., :3] = (fine + 8 * np.round((rough - fine) / 8)) / RANGE
        for name, a in got.items():
            np.save(os.path.join(MAPS, f"{tex}_{name}.npy"), a)
        bpy.data.objects.remove(ob)
    print(f"surface maps at {time.time() - T0:.1f}s")

    if "views" not in WHAT:
        return
    # the model seen from the four sides of the sheet: which object, and where
    bpy.context.window.scene = main_scene
    for o in obs:
        o.pass_index = index[o.name]

    def fill(nt):
        geo, obj = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeObjectInfo")
        sep, com = nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(geo.outputs["Position"], sep.inputs[0])
        for axis, i in (("X", 0), ("Y", 1)):
            m = nt.nodes.new("ShaderNodeMath")
            m.operation = "MULTIPLY_ADD"
            m.inputs[1].default_value, m.inputs[2].default_value = 1 / (S * RANGE), 0.5
            nt.links.new(sep.outputs[axis], m.inputs[0])
            nt.links.new(m.outputs[0], com.inputs[i])
        d = nt.nodes.new("ShaderNodeMath")
        d.operation = "DIVIDE"
        d.inputs[1].default_value = 1024
        nt.links.new(obj.outputs["Object Index"], d.inputs[0])
        nt.links.new(d.outputs[0], com.inputs[2])
        return com.outputs[0]

    seen = emission("seen", fill)
    for o in obs:
        for i in range(max(1, len(o.data.materials))):
            if o.data.materials:
                o.data.materials[i] = seen
            else:
                o.data.materials.append(seen)
    preview.setup(k=VIEW_K)
    main_scene.view_settings.view_transform = "Standard"
    for name, azimuth in preview.AZIMUTH.items():
        preview.camera(azimuth=azimuth)
        w, h = 2 * preview.HALF_W * VIEW_K, (preview.BOTTOM - preview.TOP) * VIEW_K
        np.save(os.path.join(MAPS, f"view_{name}.npy"), picture(main_scene, w, h, os.path.join(MAPS, f"tmp_{WHAT[0]}.exr")).astype(np.float32))
    print(f"view maps at {time.time() - T0:.1f}s")


main()
