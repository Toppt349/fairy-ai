"""blender --background --factory-startup --python build.py -- [part ...] [--views front,left] [--k 2]

No part = everything.  Writes work/preview.blend and work/views/*.png.
"""
import importlib
import os
import sys
import time

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import preview
from parts import PARTS

ROOT = os.path.dirname(HERE)
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def option(name, default):
    return args.pop(args.index(name) + 1) if name in args else default


views = option("--views", "front,left,back,right").split(",")
k = int(option("--k", "2"))
want = [a for a in args if not a.startswith("--")]

bpy.ops.wm.read_factory_settings(use_empty=True)
for part in want or PARTS:
    importlib.import_module(part).build()
    print(f"built {part} at {time.time() - T0:.1f}s")

out = os.path.join(ROOT, "work", "views")
os.makedirs(out, exist_ok=True)
preview.setup(k=k)
preview.toon_all()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "work", "preview.blend"))
preview.some_views(out, views)
print(f"rendered at {time.time() - T0:.1f}s, faces", sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"))
