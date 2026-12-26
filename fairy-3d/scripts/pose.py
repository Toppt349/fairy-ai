"""blender --background work/rigged.blend --python pose.py -- [pose ...] [--k 1.6] [--from 0,90,180,320]

Bends the model into test poses and takes pictures: work/views/pose_<name>_<angle>.png.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import preview
from mathutils import Matrix, Vector

ROOT = os.path.dirname(HERE)
X, Y, SIDEWAYS = (1, 0, 0), (0, 0, 1), (0, 1, 0)  # nod forward, turn, tilt: axes of the room

# pose -> bone (of both sides if it starts with *), axis of the room, degrees; parents first.
# For the right side the angle about the upright and the front-to-back axis is mirrored.
POSES = {
    "rest": [],
    "t": [("*Shoulder", SIDEWAYS, -8), ("*UpperArm", SIDEWAYS, -69), ("*LowerArm", SIDEWAYS, -6)],
    "walk": [("Spine", Y, 6), ("Chest", Y, 6), ("Head", Y, -10), ("LeftUpperLeg", X, -34), ("LeftLowerLeg", X, 22), ("RightUpperLeg", X, 18), ("RightLowerLeg", X, 34), ("RightFoot", X, 14),
             ("LeftUpperArm", X, 32), ("LeftLowerArm", X, -26), ("RightUpperArm", X, -34), ("RightLowerArm", X, -40)],
    "sit": [("*UpperLeg", X, -84), ("*LowerLeg", X, 84), ("*UpperArm", X, -24), ("*LowerArm", X, -52), ("Head", X, 12)],
    "fist": [("*UpperArm", X, -20), ("*UpperArm", SIDEWAYS, -16), ("*LowerArm", X, -100), *((f"*{f}{p}", "curl", a) for f in ("Index", "Middle", "Ring", "Little") for p, a in (("Proximal", 62), ("Intermediate", 74), ("Distal", 50))),
             ("*ThumbProximal", "out", 30), ("*ThumbProximal", "curl", 18), ("*ThumbIntermediate", "curl", 30), ("*ThumbDistal", "curl", 40), ("Spine", X, -6), ("Head", Y, 28), ("Head", SIDEWAYS, 8)],
    "wave": [("RightShoulder", SIDEWAYS, 16), ("RightUpperArm", SIDEWAYS, 118), ("RightLowerArm", SIDEWAYS, 40), ("RightHand", SIDEWAYS, -14), ("LeftUpperArm", SIDEWAYS, 8), ("LeftLowerArm", X, -70), ("Spine", SIDEWAYS, -5),
             ("Chest", SIDEWAYS, -5), ("Head", SIDEWAYS, 10), ("*Eye", Y, 10)],
}


def strike(arm, name):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()
    for bone, axis, deg in POSES[name]:
        for full, m in ((("Left" + bone[1:], 1), ("Right" + bone[1:], -1)) if bone[0] == "*" else ((bone, 1),)):
            pb = arm.pose.bones[full]
            if axis == "curl":
                pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, "X")
            elif axis == "out":  # the thumb leaves the palm first, then it can lie over the fingers
                pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg * m), 4, "Z")
            else:
                at = Matrix.Translation(pb.head)
                pb.matrix = at @ Matrix.Rotation(math.radians(deg * (m if axis != X else 1)), 4, Vector(axis)) @ at.inverted() @ pb.matrix
            bpy.context.view_layer.update()


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

    def opt(name, default):
        return args.pop(args.index(name) + 1) if name in args else default

    k, angles = float(opt("--k", 1.6)), [int(a) for a in opt("--from", "0,90,180,320").split(",")]
    preview.setup(1)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = int(800 * k), int(1160 * k)
    for name in [a for a in args if a[0] != "-"] or POSES:
        strike(bpy.data.objects["Armature"], name)
        for a in angles:
            preview.shot(os.path.join(ROOT, "work", "views", f"pose_{name}_{a}.png"), azimuth=a, elevation=6, centre=(0, 0, 530), height_px=1160)
