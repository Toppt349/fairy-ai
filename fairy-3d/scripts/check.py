"""blender --background --factory-startup --python check.py -- fairy.glb        (or fairy.fbx, fairy.blend)

Opens an exported file in an empty Blender, checks what is in it, bends some bones and takes a picture (work/views/check_<kind>.png).
"""
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np
import preview
from mathutils import Matrix

ROOT = os.path.dirname(HERE)
NAME = sys.argv[sys.argv.index("--") + 1]
PATH = os.path.join(ROOT, "export", NAME)
KIND = NAME.rsplit(".", 1)[1]


def turn(arm, bone, axis, degrees):
    """Turn a bone about an axis of the world, so it does not matter how the importer laid out its own axes."""
    p, M = arm.pose.bones[bone], arm.matrix_world
    head = Matrix.Translation(M @ p.head)
    p.matrix = M.inverted() @ head @ Matrix.Rotation(math.radians(degrees), 4, axis) @ head.inverted() @ M @ p.matrix
    bpy.context.view_layer.update()


def materials_of_glb():
    with open(PATH, "rb") as f:
        f.seek(12)
        size, _ = struct.unpack("<II", f.read(8))
        doc = json.loads(f.read(size))
    for m in doc["materials"]:
        assert "KHR_materials_unlit" in m.get("extensions", {}), f"{m['name']} is not unlit"
        assert m["name"][:5] != "line." or not m.get("doubleSided"), f"{m['name']} shows its back"
    assert {"body", "hair", "face", "flat"} <= {m["name"] for m in doc["materials"]}
    print("glb materials:", ", ".join(m["name"] for m in doc["materials"]), "| pictures:", len(doc["images"]))


def main():
    if KIND == "blend":
        bpy.ops.wm.open_mainfile(filepath=PATH)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if KIND == "glb":
            materials_of_glb()
            bpy.ops.import_scene.gltf(filepath=PATH)
        else:
            bpy.ops.import_scene.fbx(filepath=PATH)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    skins = [o for o in bpy.data.objects if o.type == "MESH" and o.find_armature()]
    assert sorted(o.name for o in skins) == ["Body", "Face", "Hair", "Outfit", "Outline"], [o.name for o in skins]
    assert len(arm.data.bones) == 150, len(arm.data.bones)
    low, high = 9.0, -9.0
    for o in skins:
        names = {g.index: g.name for g in o.vertex_groups}
        W = [[(names[g.group], g.weight) for g in v.groups if g.weight > 0] for v in o.data.vertices]
        assert all(0 < len(w) <= 4 and abs(sum(x for _, x in w) - 1) < 0.01 for w in W), f"weights of {o.name}"
        assert {b for w in W for b, _ in w} <= set(arm.data.bones.keys()), f"{o.name} hangs on a bone that is not there"
        assert o.data.materials and all(o.data.materials), f"{o.name} has no material"
        P = np.empty(len(o.data.vertices) * 3)
        o.data.vertices.foreach_get("co", P)
        z = P.reshape(-1, 3) @ np.array(o.matrix_world)[2, :3] + o.matrix_world.translation.z
        low, high = min(low, z.min()), max(high, z.max())
    assert abs(high - low - 1.72) < 0.02 and abs(low) < 0.02, (low, high)
    pictures = [i for i in bpy.data.images if i.type == "IMAGE" and i.size[0]]
    assert len(pictures) == 4 and all(i.packed_file or KIND == "fbx" for i in pictures), [(i.name, tuple(i.size)) for i in pictures]
    print(f"{NAME}: 5 meshes, 150 bones, {high - low:.2f} m tall, scale {tuple(round(s, 3) for s in arm.scale)}, pictures {[(i.name, i.size[0]) for i in pictures]}")

    if KIND == "fbx":  # it has ordinary materials; show their colour alone, as the others do
        for m in bpy.data.materials:
            b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.use_nodes else None
            if b:
                out = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
                c = b.inputs["Base Color"]
                rgb = m.node_tree.nodes.new("ShaderNodeRGB")
                rgb.outputs[0].default_value = c.default_value
                m.node_tree.links.new(c.links[0].from_socket if c.links else rgb.outputs[0], out.inputs[0])
                m.use_backface_culling = m.name in ("flat", "hair") or m.name[:5] == "line."
    for bone, axis, degrees in (("LeftUpperArm", "Y", -55), ("LeftLowerArm", "Y", -50), ("RightUpperArm", "X", -35), ("RightLowerArm", "X", -50), ("Head", "Z", 18),
                                ("LeftUpperLeg", "X", -8), ("RightLowerLeg", "X", 25), ("Hair_D2_L", "Y", -25), ("Hair_D2_R", "Y", 25)):
        turn(arm, bone, axis, degrees)
    preview.setup(1)
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 1000, 1100
    preview.shot(os.path.join(ROOT, "work", "views", f"check_{KIND}.png"), azimuth=25, elevation=3, centre=(0, 0, 460), height_px=1000)


main()
