"""プレビュー画像を作る。

使い方: blender -b retro/car.blend --python-exit-code 1 --python retro/src/render.py -- retro <front|rear|side|under|exploded>
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT, VIEW = sys.argv[sys.argv.index("--") + 1:][:2]
VIEWS = {  # カメラの向き, 望遠の幅
    "front": ((-0.95, -1.35, 0.62), 128),
    "rear": ((0.95, 1.35, 0.62), 128),
    "side": ((-1, 0, 0.10), 122),
    "under": ((-0.8, -1.1, -0.75), 128),
    "exploded": ((-1.15, -1.15, 0.60), 235),
}
scene = bpy.context.scene
target = Vector((0, 0, 26))

if VIEW == "exploded":
    shift = {"body": 30, "chassis": -12, "windows": 62, "trim": -12}
    for name, dz in shift.items():
        bpy.data.objects[name].location.z = dz
    # グリルは窓と一緒に上げず、車体の前へ出す
    for v in bpy.data.objects["windows"].data.vertices:
        if v.co.z < 28:
            v.co += Vector((0, -16, shift["body"] - shift["windows"]))
    # 飾りは、車台の高さのまま、1つずつ外へ離す
    trim = bpy.data.objects["trim"]
    bm = bmesh.new()
    bm.from_mesh(trim.data)
    left = set(bm.verts)
    while left:
        stack, piece = [left.pop()], []
        while stack:
            v = stack.pop()
            piece.append(v)
            for e in v.link_edges:
                q = e.other_vert(v)
                if q in left:
                    left.remove(q)
                    stack.append(q)
        c = sum((v.co for v in piece), Vector()) / len(piece)
        wheel_cap = abs(c.x) > 20
        d = Vector((math.copysign(16, c.x), 0, 0)) if wheel_cap else Vector((0, math.copysign(22, c.y), 0))
        for v in piece:
            v.co += d
    bm.to_mesh(trim.data)
    bm.free()
    target = Vector((0, 0, 48))

d, scale = VIEWS[VIEW]
d = Vector(d).normalized()
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = scale
cam.data.clip_end = 2000
cam.location = target + d * 400
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam


def area(loc, size, watts):
    light = bpy.data.lights.new("l", "AREA")
    light.size, light.energy = size, watts
    o = bpy.data.objects.new("l", light)
    o.location = loc
    o.rotation_euler = (target - o.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)


s = -1 if VIEW == "rear" else 1
low = -1 if VIEW == "under" else 1
area((-160 * s, -120 * s, 200 * low), 120, 450000)
area((200 * s, -100 * s, 90 * low), 160, 170000)
area((0, 200 * s, 160), 120, 250000)

if VIEW not in ("under", "exploded"):
    bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, 0))
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.75, 0.77, 0.80, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    bpy.context.object.data.materials.append(m)

world = bpy.data.worlds.new("w")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.80, 0.85, 0.92, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
scene.world = world
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.threads_mode = "FIXED"
scene.render.threads = 4
scene.render.resolution_x, scene.render.resolution_y = 1200, 900
scene.render.use_stamp_filename = False   # 手元のパスを画像に残さない
scene.render.filepath = os.path.abspath(os.path.join(ROOT, "preview", VIEW + ".png"))
bpy.ops.render.render(write_still=True)
