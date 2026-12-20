"""Print layout preview: lays the STL parts side by side on a bed (z-up) and writes a GLB, then render_color.py draws it.
usage: render_parts.py hummer   -> hummer/preview/parts.png (top-down view)
"""
import os
import subprocess
import sys

import numpy as np
import trimesh

root = sys.argv[1]
cols = {"body": [110, 150, 70, 255], "chassis": [45, 45, 45, 255],
        "spare": [45, 45, 45, 255], "windows": [35, 45, 60, 255]}
x, ms = 0.0, []
for name in ("body", "chassis", "spare", "windows"):
    m = trimesh.load(os.path.join(root, "print", f"{name}.stl"))
    assert abs(m.bounds[0][2]) < 1e-6, name  # sits on the bed
    m.apply_translation([x - m.bounds[0][0], -m.bounds[0][1], 0])
    x += m.extents[0] + 15
    m.visual.face_colors = cols[name]
    ms.append(m)
allm = trimesh.util.concatenate(ms)
tmp = os.path.join(root, "preview", "_parts.glb")
allm.export(tmp)
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "render_color.py"), tmp,
                os.path.join(root, "preview", "parts.png"), "top"], check=True)
os.remove(tmp)
