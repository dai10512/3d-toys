"""hq.blend を、スタジオで撮ったおもちゃの写真のように Cycles で描く。

使い方: blender -b hummer/blender/hq.blend --python-exit-code 1 --python hummer/blender/src/render.py -- hummer/blender hero [samples]
向き: hero（右前の斜め）・rear（左後ろの斜め）・side（真横）・front（真正面）・top（上から）
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ROOT, VIEW = args[0], args[1]
SAMPLES = int(args[2]) if len(args) > 2 else 256
CENTER = Vector((0, 0, 0.032))

VIEWS = {  # 視点の向き（中心から）, 距離 m, 焦点距離 mm
    "hero": ((-1.0, -1.25, 0.42), 0.47, 85),
    "rear": ((1.1, 1.2, 0.5), 0.47, 85),
    "side": ((-1, 0, 0.05), 0.52, 100),
    "front": ((0, -1, 0.12), 0.45, 100),
    "top": ((-0.6, -0.8, 1.6), 0.45, 70),
}

scene = bpy.context.scene
try:
    scene.render.engine = "CYCLES"
except TypeError as e:
    sys.exit(f"Cycles がない: {e}")
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    scene.cycles.device = "GPU"
except Exception as e:  # GPU がなければ CPU で描く
    print("GPU なし:", e)
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.render.resolution_x, scene.render.resolution_y = 1600, 1100
scene.render.film_transparent = False
scene.view_settings.exposure = -0.2
scene.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in [
    i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["look"].enum_items] else "None"


def material(name, color, rough):
    m = bpy.data.materials.new(name)
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    return m


# 床から壁へなめらかにつながる背景（ホリゾント）
bm = bmesh.new()
prof = [(y, 0.0) for y in (-3.0, -0.2, 0.25)]
for k in range(1, 13):
    a = k / 12 * math.pi / 2
    prof.append((0.25 + 0.35 * math.sin(a), 0.35 * (1 - math.cos(a))))
prof.append((0.6, 1.5))
rows = []
for x in (-3.0, 3.0):
    rows.append([bm.verts.new((x, y, z)) for y, z in prof])
for i in range(len(prof) - 1):
    bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
me = bpy.data.meshes.new("cyc")
bm.to_mesh(me)
bm.free()
cyc = bpy.data.objects.new("cyclorama", me)
cyc.data.shade_smooth()
cyc.data.materials.append(material("backdrop", (0.20, 0.205, 0.21), 0.6))
scene.collection.objects.link(cyc)
# 視点に合わせて背景を回し、いつも車の奥に壁が来るようにする
d, dist, lens = VIEWS[VIEW]
d = Vector(d).normalized()
cyc.rotation_euler = (0, 0, math.atan2(d.y, d.x) + math.pi / 2)

world = bpy.data.worlds.new("studio")
scene.world = world
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.05, 0.055, 0.06, 1)
bg.inputs["Strength"].default_value = 0.6


def area(name, loc, size, power, color=(1, 1, 1), shape="RECTANGLE", size_y=None):
    li = bpy.data.lights.new(name, "AREA")
    li.energy, li.color, li.shape = power, color, shape
    li.size = size
    if size_y:
        li.size_y = size_y
    ob = bpy.data.objects.new(name, li)
    ob.location = loc
    scene.collection.objects.link(ob)
    look = CENTER - Vector(loc)
    ob.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    return ob


# 左上の大きなソフトボックス（主光）・右の細長い光（映り込みの線）・後ろの輪郭光・下からの弱い補助
area("key", (-0.35, -0.3, 0.45), 0.45, 8, (1.0, 0.97, 0.92))
area("strip", (0.38, -0.12, 0.18), 0.05, 4.5, (0.92, 0.96, 1.0), size_y=0.6)
area("rim", (0.15, 0.5, 0.35), 0.3, 7, (0.95, 0.97, 1.0))
area("top", (0, 0, 0.6), 0.5, 2.5)

cam_data = bpy.data.cameras.new("cam")
cam_data.lens = lens
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 8.0
cam = bpy.data.objects.new("cam", cam_data)
cam.location = CENTER + d * dist
cam.rotation_euler = (CENTER - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.dof.focus_distance = dist * 0.97
scene.collection.objects.link(cam)
scene.camera = cam

out = os.path.abspath(os.path.join(ROOT, "preview", f"{VIEW}.png"))
os.makedirs(os.path.dirname(out), exist_ok=True)
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print("rendered", out)
