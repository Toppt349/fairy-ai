"""blender --background work/rigged.blend --python export.py

Writes export/fairy.blend, export/fairy.glb and export/fairy.fbx, each with its textures inside.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import preview
from mathutils import Euler

OUT = os.path.join(os.path.dirname(HERE), "export")


def lit(m):
    """FBX knows no unlit materials: the same colour as the base colour of an ordinary one."""
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    color = out.inputs[0].links[0].from_socket
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = 1
    b.inputs["Specular IOR Level"].default_value = 0
    if color.node.type == "TEX_IMAGE":
        nt.links.new(color, b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = color.default_value
    nt.links.new(b.outputs[0], out.inputs[0])


def main():
    os.makedirs(OUT, exist_ok=True)
    preview.setup(1)
    preview.camera(azimuth=0)
    for o in list(bpy.data.objects):
        o.select_set(False)
        if o.type == "LIGHT":  # nothing in the model takes light
            bpy.data.objects.remove(o)
    bpy.context.view_layer.objects.active = bpy.data.objects["Armature"]
    for screen in bpy.data.screens:  # the file opens on the figure in its colours; the overlay button brings the bones
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.shading.type, space.overlay.show_overlays = "MATERIAL", False
                    eye = space.region_3d
                    eye.view_perspective, eye.view_location, eye.view_distance = "PERSP", (0, 0, 0.87), 2.3
                    eye.view_rotation = Euler((math.radians(87), 0, math.radians(20))).to_quaternion()
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    for m in bpy.data.materials:
        m.name = m.name.removesuffix(".001")
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version = 0  # no fairy.blend1 beside it
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "fairy.blend"), compress=True, copy=True)
    for o in bpy.data.objects:
        o.select_set(o.type in ("MESH", "ARMATURE"))
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "fairy.glb"), export_format="GLB", use_selection=True, export_animations=False)
    for m in bpy.data.materials:
        lit(m)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "fairy.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=False,
                             apply_scale_options="FBX_SCALE_ALL", path_mode="COPY", embed_textures=True)
    for f in sorted(os.listdir(OUT)):
        print(f"{f}: {os.path.getsize(os.path.join(OUT, f)) / 1e6:.1f} MB")


main()