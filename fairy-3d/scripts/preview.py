"""Orthographic pictures on the same canvas as ref.view(), for comparing with the sheet."""
import math
import os

import bpy
from common import GROUND, S
from mathutils import Vector

HALF_W, TOP, BOTTOM = 270, 135, 1085
COLORS = {"skin": "F2E2DD", "stocking": "3A3743", "boot": "2B2B47", "sole": "191927", "coat": "E9E8F0", "belt": "2C55A8",
          "hair": "DFDFEE", "band": "3F69D8", "black": "23232F", "white": "FFFFFF", "blue": "4A6BC4", "metal": "C9CAD6",
          "iris": "4F86DC", "lash": "211B2E", "lining": "B9B7D2", "hair_in": "BAB8DC", "line": "2A2833",
          "button": "F1F0F6", "strap": "32313E", "emblem": "F3E3E0", "line_soft": "8F93B5", "edge": "4B5597",
          "sclera": "F4F3FA", "lidrim": "E0C2BE", "faintline": "CFB1AD", "browline": "5A5063", "mouthline": "94706F"}


# parts that lie on something else get a finer outline than the silhouette
SOFT = {"hair", "hair_in", "skin", "iris", "sclera", "lidrim"}
FINE = {"panel", "lapel", "collar", "button", "pocket", "pen", "loop", "buckle"}


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c] + [1]


def toon(m, color):
    """Flat colour with one soft step of shade, so the form can be judged."""
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs[0].default_value = (1, 1, 1, 1)
    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    c = srgb(color)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.18, 0.62
    d = 0.86 if m.name in SOFT else 0.42
    ramp.color_ramp.elements[0].color = [c[0] * d, c[1] * d, c[2] * min(d * 1.3, 0.9), 1]
    ramp.color_ramp.elements[1].color = c
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(diff.outputs[0], s2r.inputs[0])
    nt.links.new(s2r.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs[0])


def outline_material(name, color):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = srgb(color)
        nt.links.new(em.outputs[0], out.inputs[0])
        m.use_backface_culling = True
    return m


def setup(k=2):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.eevee.taa_render_samples = 16
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 2 * HALF_W * k, (BOTTOM - TOP) * k
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    if "sun" not in bpy.data.objects:
        for name, d, e in (("sun", (-0.35, 0.75, -1), 2.6), ("fill", (0.5, -0.6, -0.3), 0.9)):
            li = bpy.data.lights.new(name, "SUN")
            li.energy = e
            li.angle = 0.2
            li.use_shadow = False
            ob = bpy.data.objects.new(name, li)
            ob.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()
            sc.collection.objects.link(ob)


def toon_all(outline=1.15):
    for m in bpy.data.materials:
        if m.name in COLORS:
            toon(m, COLORS[m.name])
    if outline:
        for ob in bpy.data.objects:
            if ob.type == "MESH" and "outline" not in ob.modifiers and not ob.get("no_outline"):
                kind = ob.name.split(".")[0]
                ob.data.materials.append(outline_material("outline.hair", "55526F") if kind == "hair" else outline_material("outline", "2A2833"))
                mod = ob.modifiers.new("outline", "SOLIDIFY")
                mod.thickness = -(0.8 if kind in FINE or kind == "hair" else outline) * S
                mod.offset = -1  # the surface itself stays put, only the outline shell moves outwards
                mod.use_flip_normals = True
                mod.use_rim = False
                if "line" in ob.vertex_groups:
                    mod.vertex_group = "line"
                mod.material_offset = len(ob.data.materials)


def camera(azimuth=0, elevation=0, centre=None, height_px=None, near=0):
    """azimuth 0 = front, 90 = her left side, 180 = back, 270 = her right side.  near: metres to a 50 mm lens, which sees her as people do."""
    sc = bpy.context.scene
    cam = bpy.data.objects.get("cam")
    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(cam)
    cam.data.type = "PERSP" if near else "ORTHO"
    cam.data.clip_start, cam.data.clip_end = 0.01, 100
    sc.camera = cam
    h = height_px or (BOTTOM - TOP)
    w = h * sc.render.resolution_x / sc.render.resolution_y
    cam.data.ortho_scale = max(h, w) * S
    c = Vector(centre or (0, 0, GROUND - (TOP + BOTTOM) / 2)) * S
    a, e = math.radians(azimuth), math.radians(elevation)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = c + d * (near or 10)
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()


def shot(path, **kw):
    camera(**kw)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


AZIMUTH = {"front": 0, "left": 90, "back": 180, "right": 270}
TURNED = {"turned": 40, "behind": 220}  # the two further views of the second sheet


def some_views(folder, names):
    for name in names:
        shot(os.path.join(folder, f"{name}.png"), azimuth={**AZIMUTH, **TURNED}[name])
