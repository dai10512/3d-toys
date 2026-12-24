"""hq.blend を実車の大きさにして、晴れた日の荒れ地に置き、ゲームの紹介画面のように Cycles で描く。

使い方: blender -b hummer/blender/hq.blend --python-exit-code 1 --python hummer/blender/src/render_field.py -- hummer/blender hero [samples] [幅]
向き: hero（左前の低い斜め）・rear（右後ろ）・side（真横）・front（真正面）
出力: hummer/blender/preview/field_<向き>.png
スタジオのおもちゃの写真は render.py（こちらは触らない）。
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ROOT, VIEW = args[0], args[1]
SAMPLES = int(args[2]) if len(args) > 2 else 256
WIDTH = int(args[3]) if len(args) > 3 else 1920
SCALE = 0.04                     # mm → m。全長 約 4.5m の実車の大きさ
CENTER = Vector((0, 0, 30 * SCALE))

VIEWS = {  # 視点の向き（中心から）, 距離 m, 焦点距離 mm
    "hero": ((-1.0, -1.35, 0.16), 9.0, 35),
    "rear": ((1.1, 1.25, 0.22), 9.0, 35),
    "side": ((-1, 0.0, 0.06), 11.5, 45),
    "front": ((0.0, -1, 0.1), 9.0, 40),
}

scene = bpy.context.scene
root = bpy.data.objects["hummer_hq"]
root.scale = (SCALE,) * 3
for m in bpy.data.materials:     # くぼみの汚れ（AO）の届く距離も大きさに合わせる
    if m.node_tree:
        for nd in m.node_tree.nodes:
            if nd.type == "AMBIENT_OCCLUSION":
                nd.inputs["Distance"].default_value = 3 * SCALE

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
except Exception as e:
    print("GPU なし:", e)
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 10
scene.cycles.transmission_bounces = 12
scene.render.resolution_x, scene.render.resolution_y = WIDTH, int(WIDTH * 9 / 16)
scene.view_settings.exposure = -0.7
looks = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["look"].enum_items]
scene.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in looks else "None"

SUN_ELEV, SUN_AZ = math.radians(24), math.radians(-35)   # 低めの日差しで、形の陰影を強く出す

# ---------- 空と太陽 ----------
world = bpy.data.worlds.new("sky")
scene.world = world
nt = world.node_tree
bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
sky = nt.nodes.new("ShaderNodeTexSky")
sky.sky_type = "MULTIPLE_SCATTERING"
sky.sun_disc = False             # 太陽そのものはサンライトで出す（ノイズが少ない）
sky.sun_elevation = SUN_ELEV
sky.sun_rotation = SUN_AZ
sky.altitude = 200
sky.air_density = 1.0
sky.aerosol_density = 1.2         # 少しかすんだ空
nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 0.22

sun_data = bpy.data.lights.new("sun", "SUN")
sun_data.energy = 4.2
sun_data.angle = math.radians(0.8)
sun_data.color = (1.0, 0.93, 0.82)
sun = bpy.data.objects.new("sun", sun_data)
# 空のテクスチャと同じ向きから照らす
sun_dir = Vector((math.cos(SUN_ELEV) * math.sin(SUN_AZ), math.cos(SUN_ELEV) * math.cos(SUN_AZ), math.sin(SUN_ELEV)))
sun.rotation_euler = (-sun_dir).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(sun)


# ---------- 地面（乾いた土と小石） ----------
def ground_material():
    m = bpy.data.materials.new("dirt")
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    N, L = nt.nodes.new, nt.links.new
    tc = N("ShaderNodeTexCoord")
    big = N("ShaderNodeTexNoise")          # 大きな色むら
    big.inputs["Scale"].default_value = 0.08
    big.inputs["Detail"].default_value = 6
    L(tc.outputs["Object"], big.inputs["Vector"])
    mid = N("ShaderNodeTexNoise")          # 中くらいのむら
    mid.inputs["Scale"].default_value = 1.2
    mid.inputs["Detail"].default_value = 8
    L(tc.outputs["Object"], mid.inputs["Vector"])
    peb = N("ShaderNodeTexVoronoi")        # 小石
    peb.inputs["Scale"].default_value = 28
    L(tc.outputs["Object"], peb.inputs["Vector"])
    fine = N("ShaderNodeTexNoise")         # 砂の粒
    fine.inputs["Scale"].default_value = 60
    fine.inputs["Detail"].default_value = 4
    L(tc.outputs["Object"], fine.inputs["Vector"])
    ramp = N("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.35, (0.13, 0.085, 0.05, 1)
    cr.elements[1].position, cr.elements[1].color = 0.65, (0.34, 0.24, 0.14, 1)
    e = cr.elements.new(0.5)
    e.color = (0.24, 0.16, 0.09, 1)
    mixf = N("ShaderNodeMath")
    mixf.operation = "MULTIPLY_ADD"
    L(big.outputs["Fac"], mixf.inputs[0])
    mixf.inputs[1].default_value = 0.6
    L(mid.outputs["Fac"], mixf.inputs[2])
    half = N("ShaderNodeMath")
    half.operation = "MULTIPLY"
    L(mixf.outputs[0], half.inputs[0])
    half.inputs[1].default_value = 0.62
    L(half.outputs[0], ramp.inputs["Fac"])
    stone = N("ShaderNodeMix")             # 小石は少し明るい灰色
    stone.data_type = "RGBA"
    pm = N("ShaderNodeMapRange")
    pm.inputs["From Min"].default_value = 0.12
    pm.inputs["From Max"].default_value = 0.06
    L(peb.outputs["Distance"], pm.inputs["Value"])
    L(pm.outputs["Result"], stone.inputs["Factor"])
    L(ramp.outputs["Color"], stone.inputs["A"])
    stone.inputs["B"].default_value = (0.3, 0.26, 0.21, 1)
    L(stone.outputs["Result"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.95
    height = N("ShaderNodeMath")
    height.operation = "ADD"
    L(pm.outputs["Result"], height.inputs[0])
    L(fine.outputs["Fac"], height.inputs[1])
    bump = N("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.02
    L(height.outputs[0], bump.inputs["Height"])
    L(bump.outputs["Normal"], p.inputs["Normal"])
    return m


bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=400)
me = bpy.data.meshes.new("ground")
bm.to_mesh(me)
bm.free()
ground = bpy.data.objects.new("ground", me)
ground.location.z = 0.03          # タイヤが少し土に沈む
ground.data.materials.append(ground_material())
scene.collection.objects.link(ground)

# 岩と小石（車の下と、カメラの手前は避ける）
rock_m = bpy.data.materials.new("rock")
rp = next(n for n in rock_m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
rp.inputs["Base Color"].default_value = (0.17, 0.14, 0.11, 1)
rp.inputs["Roughness"].default_value = 0.9
rnt = rock_m.node_tree
rn = rnt.nodes.new("ShaderNodeTexNoise")
rn.inputs["Scale"].default_value = 6
rn.inputs["Detail"].default_value = 10
rb = rnt.nodes.new("ShaderNodeBump")
rb.inputs["Strength"].default_value = 0.8
rnt.links.new(rn.outputs["Fac"], rb.inputs["Height"])
rnt.links.new(rb.outputs["Normal"], rp.inputs["Normal"])

d, dist, lens = VIEWS[VIEW]
d = Vector(d).normalized()
cam_xy = Vector((d.x, d.y)).normalized() * dist
rng = random.Random(7)


def rock(loc, size):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    k = [rng.uniform(-1, 1) for _ in range(6)]
    for v in bm.verts:
        c = v.co
        n = (1 + 0.22 * math.sin(3 * c.x + k[0]) * math.cos(2.5 * c.y + k[1]) + 0.14 * math.sin(5 * c.z + k[2])
             + 0.05 * math.sin(13 * c.x + 11 * c.y + k[5]) + rng.uniform(-0.04, 0.04))
        v.co = Vector((c.x * (1 + 0.3 * k[3]), c.y * (1 + 0.3 * k[4]), c.z * 0.6)) * n
    bmesh.ops.scale(bm, vec=(size,) * 3, verts=bm.verts)
    me = bpy.data.meshes.new("rock")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("rock", me)
    ob.data.shade_smooth()
    ob.location = (loc.x, loc.y, 0.03 - size * 0.15)
    ob.rotation_euler = (0, 0, rng.uniform(0, math.tau))
    ob.data.materials.append(rock_m)
    scene.collection.objects.link(ob)


placed = 0
while placed < 140:
    r = rng.uniform(3.6, 45) if placed < 110 else rng.uniform(3.4, 6)
    a = rng.uniform(0, math.tau)
    p = Vector((r * math.cos(a), r * math.sin(a)))
    if abs(p.x) < 2.0 and abs(p.y) < 3.2:
        continue
    to_cam = (p - cam_xy).length
    if to_cam < 3.5 or (p - cam_xy).dot(-cam_xy) < 0 and to_cam < 6:   # カメラの近くには置かない
        continue
    size = rng.uniform(0.04, 0.16) if placed >= 110 or r < 8 else rng.uniform(0.15, 1.1) * (r / 25 + 0.4)
    rock(p, size)
    placed += 1

# 遠くの丘（地平線が平らすぎないように）
for k in range(14):
    a = k / 14 * math.tau + rng.uniform(-0.15, 0.15)
    r = rng.uniform(110, 190)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    ph = [rng.uniform(0, 6) for _ in range(3)]
    for v in bm.verts:
        c = v.co
        n = 1 + 0.15 * math.sin(4 * c.x + ph[0]) + 0.1 * math.sin(7 * c.y + ph[1]) + 0.05 * math.sin(15 * c.x + 9 * c.y + ph[2])
        v.co = Vector((c.x * rng.uniform(38, 70) if False else c.x * 55, c.y * 30, c.z * rng.uniform(10, 16) * n))
    me = bpy.data.meshes.new("hill")
    bm.to_mesh(me)
    bm.free()
    hill = bpy.data.objects.new("hill", me)
    hill.data.shade_smooth()
    hill.location = (r * math.cos(a), r * math.sin(a), -4)
    hill.rotation_euler = (0, 0, a + math.pi / 2)
    hill.data.materials.append(ground.data.materials[0])
    scene.collection.objects.link(hill)

# ---------- カメラ ----------
cam_data = bpy.data.cameras.new("cam")
cam_data.lens = lens
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 5.6
cam = bpy.data.objects.new("cam", cam_data)
cam.location = CENTER + d * dist
cam.rotation_euler = (CENTER - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.dof.focus_distance = dist * 0.94
scene.collection.objects.link(cam)
scene.camera = cam

out = os.path.abspath(os.path.join(ROOT, "preview", f"field_{VIEW}.png"))
os.makedirs(os.path.dirname(out), exist_ok=True)
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print("rendered", out)
