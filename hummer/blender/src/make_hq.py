"""ローポリのラジコンカー（hummer/src/make_toy.py）を元に、Blender でどこまで仕上げられるかを試す、見る専用の高品質版。

ローポリ版（印刷用 STL・ゲーム用 GLB）には手を付けない。寸法と配置はローポリ版の値をそのまま使い、
角の丸み・丸いタイヤとホイール・ライト・ミラー・シュノーケルなどを足して、スタジオで撮った写真のように仕上げる。

使い方（リポジトリの一番上から）:
  blender -b --factory-startup --python-exit-code 1 --python hummer/blender/src/make_hq.py -- hummer/blender
  blender -b hummer/blender/hq.blend --python-exit-code 1 --python hummer/blender/src/render.py -- hummer/blender hero
起動中の Blender で作るなら、Python コンソールで ROOT を決めてから exec(open(この ファイル).read())。

座標（mm）: x = 幅、y = 長さ（前が -y）、z = 上。ローポリ版の (x, 上, 前) は (x, -前, 上) に読み替える。
仕上げで全体を 0.001 倍し、実物のおもちゃの大きさ（約 8×12×7cm）にする。
"""
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

if "ROOT" not in globals():
    ROOT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "hummer/blender"

# ローポリ版と同じ寸法（mm）
WY, WR, WW, WX = 36.0, 17.0, 14.0, 31.0      # 車軸の位置・タイヤの半径・幅・タイヤの中心の x
TAU = 2 * math.pi

# ---------- マテリアル ----------
MATS = {}


def mat(name, color, rough=0.5, metal=0.0, coat=0.0, emit=None, emit_power=0.0, alpha=1.0,
        transmission=0.0, ior=1.45, noise=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["IOR"].default_value = ior
    for key, val in (("Coat Weight", coat), ("Transmission Weight", transmission), ("Alpha", alpha)):
        if key in p.inputs:
            p.inputs[key].default_value = val
    if emit is not None:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = emit_power
    if noise:  # 粗さに細かいむらを足して、プラスチックやゴムの質感を出す
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 900.0
        tex.inputs["Detail"].default_value = 6.0
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["To Min"].default_value = rough - noise
        ramp.inputs["To Max"].default_value = rough + noise
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Value"])
        nt.links.new(ramp.outputs["Result"], p.inputs["Roughness"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.05
        bump.inputs["Distance"].default_value = 0.02
        nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    MATS[name] = m
    return m


def grime(m, mud_h, dust):
    """汚れ：下ほど泥がはね（mud_h mm より下）、全体にうっすら砂ぼこり、くぼみに汚れがたまる。
    座標は親の空オブジェクト（mm）で取る。build() の最後に Texture Coordinate の object を親に向ける。"""
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    N = nt.nodes.new
    L = nt.links.new
    tc = N("ShaderNodeTexCoord")
    sep = N("ShaderNodeSeparateXYZ")
    L(tc.outputs["Object"], sep.inputs[0])
    height = N("ShaderNodeMapRange")            # mud_h で 0、そこから 16mm 下で 1
    height.inputs["From Min"].default_value = mud_h
    height.inputs["From Max"].default_value = mud_h - 16
    L(sep.outputs["Z"], height.inputs["Value"])
    splat = N("ShaderNodeTexNoise")             # 泥はねのまだら
    splat.inputs["Scale"].default_value = 0.09
    splat.inputs["Detail"].default_value = 10
    splat.inputs["Roughness"].default_value = 0.65
    L(tc.outputs["Object"], splat.inputs["Vector"])
    splat_m = N("ShaderNodeMapRange")
    splat_m.inputs["From Min"].default_value = 0.42
    splat_m.inputs["From Max"].default_value = 0.62
    L(splat.outputs["Fac"], splat_m.inputs["Value"])
    mud = N("ShaderNodeMath")
    mud.operation = "MULTIPLY"
    L(height.outputs["Result"], mud.inputs[0])
    L(splat_m.outputs["Result"], mud.inputs[1])
    ao = N("ShaderNodeAmbientOcclusion")        # くぼみ・すき間の汚れ
    ao.inputs["Distance"].default_value = 0.003
    ao.only_local = True
    cav = N("ShaderNodeMath")
    cav.operation = "MULTIPLY_ADD"
    L(ao.outputs["AO"], cav.inputs[0])
    cav.inputs[1].default_value = -0.6
    cav.inputs[2].default_value = 0.6 + dust
    fac = N("ShaderNodeMath")
    fac.operation = "ADD"
    fac.use_clamp = True
    L(mud.outputs[0], fac.inputs[0])
    L(cav.outputs[0], fac.inputs[1])
    # 乾いた砂ぼこりと、濡れた泥を混ぜた色
    tone = N("ShaderNodeTexNoise")
    tone.inputs["Scale"].default_value = 0.25
    L(tc.outputs["Object"], tone.inputs["Vector"])
    dirt = N("ShaderNodeMix")
    dirt.data_type = "RGBA"
    L(tone.outputs["Fac"], dirt.inputs["Factor"])
    dirt.inputs["A"].default_value = (0.26, 0.21, 0.15, 1)
    dirt.inputs["B"].default_value = (0.08, 0.06, 0.04, 1)
    col = N("ShaderNodeMix")
    col.data_type = "RGBA"
    L(fac.outputs[0], col.inputs["Factor"])
    col.inputs["A"].default_value = p.inputs["Base Color"].default_value
    L(dirt.outputs["Result"], col.inputs["B"])
    L(col.outputs["Result"], p.inputs["Base Color"])
    rough_src = p.inputs["Roughness"].links[0].from_socket if p.inputs["Roughness"].links else None
    rmix = N("ShaderNodeMix")
    L(fac.outputs[0], rmix.inputs["Factor"])
    if rough_src:
        L(rough_src, rmix.inputs["A"])
    else:
        rmix.inputs["A"].default_value = p.inputs["Roughness"].default_value
    rmix.inputs["B"].default_value = 0.92
    L(rmix.outputs["Result"], p.inputs["Roughness"])
    if p.inputs["Coat Weight"].default_value > 0:   # 汚れた所はつやを消す
        cw = N("ShaderNodeMath")
        cw.operation = "SUBTRACT"
        cw.use_clamp = True
        cw.inputs[0].default_value = p.inputs["Coat Weight"].default_value
        L(fac.outputs[0], cw.inputs[1])
        L(cw.outputs[0], p.inputs["Coat Weight"])


def make_materials():
    mat("paint", (0.15, 0.29, 0.06), rough=0.32, coat=1.0, noise=0.04)          # 緑の塗装（クリアコート）
    mat("plastic_black", (0.018, 0.018, 0.02), rough=0.55, noise=0.1)           # 車台・バンパーの黒い樹脂
    mat("rubber", (0.022, 0.022, 0.024), rough=0.82, noise=0.08)                # タイヤ
    mat("rim", (0.06, 0.06, 0.065), rough=0.35, metal=0.6)                     # ガンメタのホイール
    mat("chrome", (0.85, 0.86, 0.88), rough=0.07, metal=1.0)                   # ライトの縁・ボルト
    mat("alu", (0.62, 0.63, 0.65), rough=0.3, metal=1.0)                       # ルーフラック・ウインチ
    mat("glass", (0.82, 0.9, 0.88), rough=0.0, transmission=1.0, ior=1.5)      # 薄く緑がかった透明の窓
    mat("clear", (1.0, 1.0, 1.0), rough=0.0, transmission=1.0, ior=1.5)        # ライトのレンズ
    mat("lens", (0.9, 0.92, 0.95), rough=0.05, emit=(1.0, 0.95, 0.85), emit_power=1.5)  # ライトバー
    mat("bulb", (1, 1, 1), rough=0.2, emit=(1.0, 0.92, 0.8), emit_power=3.0)
    mat("red_lens", (0.5, 0.01, 0.01), rough=0.08, coat=1.0, emit=(1, 0.05, 0.03), emit_power=0.3)
    mat("amber_lens", (0.8, 0.3, 0.02), rough=0.08, coat=1.0)
    mat("mirror", (0.9, 0.9, 0.92), rough=0.02, metal=1.0)
    mat("interior", (0.03, 0.03, 0.032), rough=0.6, noise=0.1)                 # 内装の樹脂
    mat("fabric", (0.045, 0.043, 0.04), rough=0.95, noise=0.05)                # シート・床の布
    mat("caliper", (0.55, 0.04, 0.03), rough=0.35, coat=0.6)                   # ブレーキのキャリパー
    mat("plate", (0.85, 0.85, 0.8), rough=0.4)                                 # ナンバープレートの地
    for name, mud_h, dust in (("paint", 36, 0.03), ("plastic_black", 32, 0.1), ("rubber", 18, 0.06),
                              ("rim", 20, 0.08), ("alu", 30, 0.05), ("caliper", 20, 0.1)):
        grime(MATS[name], mud_h, dust)


# ---------- メッシュを作る道具 ----------
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def new_obj(name, bm, material=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    if material:
        ob.data.materials.append(MATS[material])
    return ob


def box(name, x0, x1, y0, y1, z0, z1, material=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=bm.verts)
    return new_obj(name, bm, material)


def hull(name, pts, material=None):
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=res["geom_interior"] + res["geom_unused"], context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=bm.verts, edges=bm.edges)
    return new_obj(name, bm, material)


def cyl(name, r, depth, loc, axis="X", seg=48, material=None, r2=None):
    """axis 方向の円柱（r2 で先細り）。"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=depth)
    rotm = {"X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X"), "Z": Matrix()}[axis]
    bmesh.ops.transform(bm, matrix=rotm, verts=bm.verts)
    bmesh.ops.translate(bm, vec=loc, verts=bm.verts)
    return new_obj(name, bm, material)


def lathe(name, profile, seg=96, material=None, loc=(0, 0, 0), side=1):
    """(半径, x) の折れ線を x 軸まわりに回した回転体。side=-1 で左右を反転。"""
    bm = bmesh.new()
    closed = len(profile) > 2 and profile[0] == profile[-1]   # 閉じた断面は、最後の点を重ねずに輪にする
    if closed:
        profile = profile[:-1]
    verts = [bm.verts.new((side * x, 0.0, r)) for r, x in profile]
    edges = [bm.edges.new((verts[i], verts[(i + 1) % len(verts)])) for i in range(len(verts) - (0 if closed else 1))]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(1, 0, 0), angle=TAU, steps=seg, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.translate(bm, vec=loc, verts=bm.verts)
    return new_obj(name, bm, material)


def apply_mods(ob):
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
        for m in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)


def boolean(ob, cutters, op="DIFFERENCE", keep=False):
    for c in cutters:
        m = ob.modifiers.new("bool", "BOOLEAN")
        m.operation, m.solver, m.object = op, "EXACT", c
        apply_mods(ob)
        if not keep:
            bpy.data.objects.remove(c)
    return ob


def union(name, parts):
    base = parts[0]
    base.name = name
    boolean(base, parts[1:], "UNION")
    return base


def finish(ob, width=0.8, seg=3, angle=35, smooth=True):
    """角を丸め（ベベル）、面の向きを整える。モディファイアは残し、あとから調整できるようにする。"""
    if smooth:
        ob.data.shade_smooth()
    if width > 0:
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width, b.segments, b.limit_method = width, seg, "ANGLE"
        b.angle_limit = math.radians(angle)
        b.harden_normals = True
        b.miter_outer = "MITER_ARC"
        b.use_clamp_overlap = True
        t = ob.modifiers.new("tri", "TRIANGULATE")   # 大きな多角形の面で陰がにじむのを防ぐ
        t.keep_custom_normals = True
        t.min_vertices = 5
    w = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
    w.keep_sharp = True
    return ob


# ---------- タイヤとホイール ----------
def tire(name, cx, cy, side, r=WR, w=WW):
    """断面を回したタイヤに、互い違いのブロックの溝を並べる。"""
    hw = w / 2
    body_r = r - 1.6
    ri = r * 0.62                       # ホイールにかかる内側の半径
    sh = min(1.6, hw * 0.4)
    prof = [(ri, -hw + sh * 0.75), (ri + 0.8, -hw), (body_r - 3.0, -hw - 0.3), (body_r - 0.9, -hw + sh * 0.25),
            (body_r, -hw + sh), (body_r, hw - sh), (body_r - 0.9, hw - sh * 0.25), (body_r - 3.0, hw + 0.3),
            (ri + 0.8, hw), (ri, hw - sh * 0.75)]
    t = lathe(name, prof, seg=96, material="rubber")
    lugs = []
    n = 18
    for k in range(n):
        a = TAU * k / n
        for s, off in ((-1, 0.0), (1, TAU / n / 2)):  # 左右の列を半分ずらす
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(hw * 0.95, 1.0, 1.0), verts=bm.verts)
            # 外へ向かって細くなる台形のブロック
            for v in bm.verts:
                v.co.y *= 4.6 if v.co.z < 0 else 3.6
                v.co.z = v.co.z * 2.2
                v.co.x += s * hw * 0.5
                if s * v.co.x > hw * 0.8:   # 肩はタイヤの側面へ少し回り込む
                    v.co.z -= 0.6
            bmesh.ops.translate(bm, vec=(0, 0, body_r + 0.5), verts=bm.verts)
            bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(a + off + s * 0.12, 4, "X"), verts=bm.verts)
            lugs.append(new_obj(f"{name}_lug", bm))
    lug = lugs[0]
    with bpy.context.temp_override(active_object=lug, selected_editable_objects=lugs, object=lug):
        bpy.ops.object.join()
    finish(lug, width=0.35, seg=2, angle=30)
    apply_mods(lug)
    lug.modifiers.clear()
    union(name, [t, lug])
    t.data.materials.clear()
    t.data.materials.append(MATS["rubber"])
    # 外側の側面に、浮き出た文字の帯の代わりの小さな凸を並べる
    bm = bmesh.new()
    band_r = (ri + body_r - 2.2) / 2
    for k in range(48):
        if k % 12 in (10, 11):      # 文字の切れ目
            continue
        a = TAU * k / 48
        g = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.scale(bm, vec=(0.35, 0.8 + 0.5 * (k % 3 == 0), 1.4), verts=g)
        bmesh.ops.translate(bm, vec=(side * (hw + 0.1), 0, band_r), verts=g)
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(a, 4, "X"), verts=g)
    band = new_obj(f"{name}_letters", bm, "rubber")
    with bpy.context.temp_override(active_object=t, selected_editable_objects=[t, band], object=t):
        bpy.ops.object.join()
    finish(t, width=0, angle=40)
    t.location = (cx, cy, r)
    return t


def wheel(name, cx, cy, side):
    """深いリムに6本スポーク、ビードロックの輪とボルト、中央のキャップ。"""
    parts = []
    hw = WW / 2
    # 筒の形のリム（中は空洞）。スポークの間から奥のブレーキが見える
    rim = lathe(f"{name}_rim", [(10.0, -hw + 1.0), (10.9, -hw + 1.0), (10.9, hw - 0.6), (10.0, hw - 0.2),
                                (9.2, hw - 1.4), (8.6, hw - 1.6), (3.2, hw - 2.6), (3.2, hw - 3.8), (9.6, hw - 3.0),
                                (10.0, -hw + 1.0)],
                seg=96, material="rim", side=side)
    # スポークの間を抜く
    holes = []
    for k in range(6):
        a = TAU * k / 6 + TAU / 12
        c = cyl("hole", 1.9, 4.0, (side * (hw - 2.4), 0, 0), "X", seg=32, r2=2.3)
        c.data.transform(Matrix.Translation((0, 0, 6.0)))
        c.data.transform(Matrix.Rotation(a, 4, "X"))
        holes.append(c)
    boolean(rim, holes)
    finish(rim, width=0.25, seg=2, angle=30)
    parts.append(rim)
    ring = lathe(f"{name}_beadlock", [(10.2, hw - 0.4), (11.6, hw - 0.4), (11.6, hw + 0.5), (10.2, hw + 0.5)],
                 seg=96, material="rim", side=side)
    finish(ring, width=0.2, seg=2)
    parts.append(ring)
    for k in range(12):
        a = TAU * k / 12
        b = cyl(f"{name}_bolt", 0.45, 0.6, (side * (hw + 0.7), 0, 0), "X", seg=12, material="chrome")
        b.data.transform(Matrix.Translation((0, 0, 10.9)))
        b.data.transform(Matrix.Rotation(a, 4, "X"))
        b.data.shade_smooth()
        parts.append(b)
    rotor = lathe(f"{name}_rotor", [(3.0, hw - 5.4), (8.2, hw - 5.4), (8.2, hw - 4.6), (3.0, hw - 4.6), (3.0, hw - 5.4)],
                  seg=64, material="alu", side=side)
    rotor.data.shade_smooth()
    xs = sorted((side * (hw - 6.6), side * (hw - 4.0)))
    cal = box(f"{name}_caliper", xs[0], xs[1], -2.8, 2.8, 6.4, 9.5, "caliper")
    cal.data.transform(Matrix.Rotation(0.5, 4, "X"))
    finish(cal, width=0.5, seg=3)
    parts += [rotor, cal]
    cap = lathe(f"{name}_cap", [(0.01, hw - 0.6), (2.6, hw - 0.9), (3.0, hw - 1.6), (3.0, hw - 2.6)],
                seg=48, material="chrome", side=side)
    cap.data.shade_smooth()
    parts.append(cap)
    for p in parts:
        p.location = (cx, cy, WR)
    return parts


# ---------- 車体 ----------
def build_body():
    lower = box("body", -27, 27, -50, 52, 22, 44)
    cabin = hull("cabin", [(sx * 25, 52, 43.5) for sx in (-1, 1)] + [(sx * 23.6, 50, 64) for sx in (-1, 1)] +
                 [(sx * 22.6, -12, 64) for sx in (-1, 1)] + [(sx * 25, -27, 43.5) for sx in (-1, 1)])
    hood = hull("hood", [(sx * 25.5, y, 44) for sx in (-1, 1) for y in (-50, -27)] +
                [(sx * 24.5, y, 45.5) for sx in (-1, 1) for y in (-49, -28)])
    bulge = box("bulge", -8, 8, -45, -31, 44, 47)
    body = union("body", [lower, cabin, hood, bulge])

    # 室内をくり抜く（壁の厚さ約 1.3mm）。窓は透明にして、中のシートやハンドルを見せる
    cut = [hull("interior_cut", [(sx * 23.6, -25, 30) for sx in (-1, 1)] + [(sx * 23.8, -25, 44) for sx in (-1, 1)] +
                [(sx * 21.4, -11.5, 62.6) for sx in (-1, 1)] + [(sx * 22.4, 48.7, 62.6) for sx in (-1, 1)] +
                [(sx * 23.8, 50.6, 44) for sx in (-1, 1)] + [(sx * 23.6, 50.6, 30) for sx in (-1, 1)])]
    for sy in (-1, 1):  # 丸いタイヤハウス
        for sx in (-1, 1):
            cut.append(cyl("arch", 20.5, 14, (sx * 27, sy * WY, WR + 1.5), "X", seg=64))
    # 窓の凹み（深さ 1.2mm）。ガラスは別の部品で、凹みの底に置く
    n = Vector((0, -21.0, 15.0)).normalized()        # フロントガラスの外向きの法線
    def ws(t, xx, d):
        c = Vector((0, -12 - 15 * t, 64 - 21 * t))
        return c + Vector((xx, 0, 0)) + n * d
    # 窓の穴（壁を突き抜ける）。ガラスは外から 0.25〜1.2mm 奥に収める
    cut.append(hull("ws_cut", [ws(t, xx, d) for t in (0.12, 0.88) for xx in (-19.5, 19.5) for d in (-6, 3)]))
    for sx in (-1, 1):
        for y0, y1 in ((-8, 20), (24, 46)):
            cut.append(hull("side_cut", [(sx * (25 - (z - 43) / 21 - 4), y, z) for y in (y0, y1) for z in (48, 60)] +
                            [(sx * 30, y, z) for y in (y0, y1) for z in (48, 60)]))
    cut.append(hull("rear_cut", [(x, y, z) for x in (-19, 19) for z in (48, 61)
                                 for y in (52 - (z - 43) * 2 / 21 - 4, 60)]))
    # グリルの溝
    for x in range(-15, 16, 5):
        cut.append(box("grille", x - 1.1, x + 1.1, -52, -48.8, 27.5, 39.5))
    # ドアの線（幅 0.5mm、深さ 0.6mm）と、ボンネットの分かれ目
    for sx in (-1, 1):
        for y in (-11, 17, 45):
            cut.append(box("door_line", sx * 26.4, sx * 30, y - 0.25, y + 0.25, 23.5, 63))
        cut.append(box("sill_line", sx * 26.4, sx * 30, -11, 45, 23.2, 23.7))
    for sx in (-1, 1):
        cut.append(box("hood_line", sx * 24.8 - 0.25, sx * 24.8 + 0.25, -50.5, -27.5, 44, 47))
    cut.append(box("hood_line", -25, 25, -27.6, -27.1, 44, 47))
    # ヘッドライト・テールランプの凹み
    for sx in (-1, 1):
        cut.append(cyl("hl_cut", 4.6, 8, (sx * 20.5, -50, 37.5), "Y", seg=48))   # 奥に反射鏡を入れる深さ
        cut.append(box("tl_cut", sx * 18 - 3.3, sx * 18 + 3.3, 51, 53, 34, 42))
    boolean(body, cut)
    body.data.materials.clear()
    body.data.materials.append(MATS["paint"])
    finish(body, width=0.9, seg=4, angle=30)
    return body, n, ws


def build_glass(n, ws):
    g = [hull("glass_ws", [ws(t, xx, d) for t in (0.13, 0.87) for xx in (-19.3, 19.3) for d in (-1.2, -0.25)], "glass")]
    for sx in (-1, 1):
        for y0, y1 in ((-7.8, 19.8), (24.2, 45.8)):
            g.append(hull("glass_side", [(sx * (25 - (z - 43) / 21 - d), y, z) for y in (y0, y1) for z in (48.2, 59.8)
                                         for d in (1.2, 0.25)], "glass"))
    g.append(hull("glass_rear", [(x, 52 - (z - 43) * 2 / 21 - d, z) for x in (-18.8, 18.8) for z in (48.2, 60.8)
                                 for d in (1.2, 0.25)], "glass"))
    for ob in g:
        finish(ob, width=0.5, seg=3, angle=30)
    return g


def build_details():
    out = []
    # ヘッドライト：クロームの縁とレンズ、ウインカー
    for sx in (-1, 1):
        bez = lathe("hl_bezel", [(3.3, 0), (3.5, 1.5), (4.3, 2.1), (4.7, 1.6), (4.7, 0), (3.3, 0)], seg=64,
                    material="chrome")
        bez.data.transform(Matrix.Rotation(-math.pi / 2, 4, "Z"))
        bez.location = (sx * 20.5, -48.0, 37.5)
        bez.data.shade_smooth()
        lens = lathe("hl_lens", [(0.01, 1.8), (2.0, 1.65), (3.0, 1.2), (3.4, 0.3), (3.4, 0), (0.01, 0)], seg=64,
                     material="clear")
        lens.data.transform(Matrix.Rotation(-math.pi / 2, 4, "Z"))
        lens.location = (sx * 20.5, -48.0, 37.5)
        lens.data.shade_smooth()
        # 透明なレンズの奥に、クロームの反射鏡と電球
        refl = lathe("hl_reflector", [(4.4, 0.1), (3.6, -0.6), (2.4, -1.4), (1.0, -1.9), (0.6, -1.95)], seg=64,
                     material="chrome")
        refl.data.transform(Matrix.Rotation(-math.pi / 2, 4, "Z"))
        refl.location = (sx * 20.5, -48.0, 37.5)
        refl.data.shade_smooth()
        bulb = cyl("hl_bulb", 0.55, 1.4, (sx * 20.5, -47.0, 37.5), "Y", seg=24, material="bulb", r2=0.35)
        bulb.data.shade_smooth()
        out += [refl, bulb]
        ind = box("indicator", sx * 24.6 - 1.6, sx * 24.6 + 1.6, -51.0, -49.6, 30, 33, "amber_lens")
        finish(ind, width=0.5, seg=3)
        tl = box("tail_light", sx * 18 - 3.0, sx * 18 + 3.0, 51.2, 52.6, 34.3, 41.7, "red_lens")
        finish(tl, width=0.6, seg=3)
        out += [bez, lens, ind, tl]
    # ドアミラー：支柱と丸みのある鏡
    for sx in (-1, 1):
        arm = box("mirror_arm", sx * 24, sx * 28.5, -25, -23, 44.5, 46, "plastic_black")
        finish(arm, width=0.5)
        head = box("mirror_head", sx * 27.2, sx * 31.2, -26.2, -22.6, 44.5, 50.5, "plastic_black")
        finish(head, width=1.2, seg=4)
        glass = box("mirror_glass", sx * 27.6, sx * 30.8, -22.7, -22.3, 45.0, 50.0, "mirror")
        finish(glass, width=0.3)
        out += [arm, head, glass]
        for y in (-5, 25):  # ドアの取っ手
            h = box("handle", sx * 26.6, sx * 27.8, y, y + 6, 39.2, 40.8, "plastic_black")
            finish(h, width=0.5)
            out.append(h)
    # 張り出したフェンダー（樹脂のオーバーフェンダー）
    for sy in (-1, 1):
        for sx in (-1, 1):
            ring = lathe("flare", [(20.2, -2.0), (23.6, -2.0), (24.2, -1.2), (24.2, 1.6), (23.4, 2.4), (20.2, 2.4), (20.2, -2.0)],
                         seg=96, material="plastic_black")
            if sx < 0:  # 丸みのある側を外へ向ける
                ring.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
                ring.data.flip_normals()
            ring.location = (sx * 27.6, sy * WY, WR + 1.5)
            keep = box("flare_keep", -60, 60, -51.5 - sy * WY, 51.5 - sy * WY, 22.2 - (WR + 1.5), 60)
            keep.location = ring.location
            boolean(ring, [keep], "INTERSECT")
            finish(ring, width=0.6, seg=3)
            out.append(ring)
    # ルーフラック（丸い管）とライトバー
    for sx in (-1, 1):
        out.append(tube("rack_rail", [(sx * 21, -7, 64.2), (sx * 21, -6, 67.2), (sx * 21, 40, 67.2), (sx * 21, 43, 63.8)],
                        0.9, "alu"))
    for y in (-2, 12, 26, 38):
        out.append(tube("rack_bar", [(-21, y, 67.2), (21, y, 67.2)], 0.7, "alu"))
    lb = box("lightbar", -17, 17, -11.5, -8, 64.3, 67.8, "plastic_black")
    finish(lb, width=0.6)
    out.append(lb)
    for k in range(6):
        x = -14 + k * 5.6
        pod = cyl("lb_pod", 1.4, 0.8, (x, -11.6, 66.05), "Y", seg=32, material="lens")
        pod.data.shade_smooth()
        out.append(pod)
    # シュノーケル（右前の柱に沿う管と、上の吸気口）
    out.append(tube("snorkel", [(26.6, -30, 31), (27.2, -29, 40), (26.6, -20, 52), (25.8, -14, 62), (25.8, -14, 66),
                                (25.8, -17, 68.5)], 2.6, "plastic_black", res=24))
    head = box("snorkel_head", 23.4, 28.2, -22.5, -15.5, 66, 71, "plastic_black")
    finish(head, width=1.4, seg=4)
    out.append(head)
    # ボンネットのふくらみの吸気口
    for x in (-5, 0, 5):
        v = box("vent", x - 1.6, x + 1.6, -44.6, -43.6, 46.0, 47.3, "plastic_black")
        finish(v, width=0.3)
        out.append(v)
    return out


def build_extras(ws):
    """実車らしさを足す小物：ワイパー・ナンバー・ヒンジ・給油口・アンテナ・泥よけ・フェンダーのボルト。"""
    out = []
    for xx in (-17.0, 2.0):  # ワイパー（腕と、ガラスに沿うブレード）
        out.append(tube("wiper_arm", [ws(0.9, xx + 3, 0.5), ws(0.84, xx + 2, 0.6), ws(0.5, xx + 8, 0.6)], 0.3,
                        "plastic_black"))
        out.append(tube("wiper_blade", [ws(0.8, xx, 0.45), ws(0.42, xx + 9, 0.45)], 0.35, "plastic_black"))
    for name, x0, y0, y1 in (("plate_f", -19, -57.4, -57.0), ("plate_r", 8, 55.0, 55.4)):  # ナンバープレート
        frame = box(f"{name}_frame", x0 - 0.5, x0 + 10.5, y0 - 0.1, y1 + 0.1, 16.0, 22.0, "plastic_black")
        finish(frame, width=0.3)
        face_y = (y0 - 0.25, y0) if y0 < 0 else (y1, y1 + 0.25)
        face = box(name, x0, x0 + 10, *face_y, 16.5, 21.5, "plate")
        finish(face, width=0.25)
        out += [frame, face]
        for k in range(5):  # 浮き出た文字の代わりの小さな凸
            c = box(f"{name}_char", x0 + 1.2 + k * 1.7, x0 + 2.4 + k * 1.7, face_y[0] - 0.15 if y0 < 0 else face_y[1],
                    face_y[0] if y0 < 0 else face_y[1] + 0.15, 17.6, 20.4, "interior")
            out.append(c)
    for sx in (-1, 1):
        for y, zs in ((-11, (28.5, 39)), (17, (35.5, 40.5))):  # ドアのヒンジ（フェンダーを避ける）
            for z in zs:
                h = box("hinge", sx * 26.9, sx * 27.7, y - 2.2, y + 0.6, z, z + 2.6, "plastic_black")
                finish(h, width=0.3)
                pin = cyl("hinge_pin", 0.35, 3.2, (sx * 27.8, y - 0.8, z + 1.3), "Z", seg=12, material="chrome")
                out += [h, pin]
        for sy in (-1, 1):  # 泥よけ（タイヤの後ろ）
            yb = -17.8 if sy < 0 else 55.6
            f = box("mudflap", sx * 24.5, sx * 31.5, yb, yb + 0.7, 6, 22, "rubber")
            finish(f, width=0.25)
            out.append(f)
            for k in range(-4, 5):  # オーバーフェンダーのボルト
                a = k * math.radians(17)
                y, z = sy * WY + 22.2 * math.sin(a), WR + 1.5 + 22.2 * math.cos(a)
                if abs(y) > 50.5 or z < 23.5:
                    continue
                b = cyl("flare_bolt", 0.45, 0.5, (sx * 30.1, y, z), "X", seg=12, material="chrome")
                b.data.shade_smooth()
                out.append(b)
    cap = cyl("fuel_cap", 1.6, 0.6, (-25.0, 48.3, 46.2), "X", seg=32, material="alu")
    cap.data.shade_smooth()
    out.append(cap)
    out.append(tube("antenna", [(-26, -29, 45.0), (-26, -29.3, 62), (-26, -29.6, 80)], 0.15, "plastic_black"))
    base = cyl("antenna_base", 0.9, 1.2, (-26, -29, 44.6), "Z", seg=16, material="plastic_black")
    out.append(base)
    return out


def build_interior():
    """窓から見える室内：ダッシュボード・ハンドル・シート・床・ルームミラー。左ハンドル。"""
    out = []
    dash = hull("dashboard", [(sx * 23.2, y, z) for sx in (-1, 1)
                              for y, z in ((-23, 36), (-22.5, 46), (-19, 46.5), (-17.5, 43.5), (-18.5, 36))], "interior")
    finish(dash, width=0.8, seg=3)
    hood = box("gauge_hood", -15, -7, -21.5, -18, 45.5, 47.8, "interior")
    finish(hood, width=0.6, seg=3)
    out += [dash, hood]
    for k, x in enumerate((-13, -9)):  # メーター
        g = cyl("gauge", 1.5, 0.3, (x, -17.9, 44.8), "Y", seg=32, material="mirror")
        out.append(g)
    # ハンドル：柱とリムとスポーク
    c0, c1 = Vector((-11, -19.5, 43.5)), Vector((-11, -14.5, 48))
    out.append(tube("steering_column", [c0, c1], 0.8, "interior"))
    ax = (c1 - c0).normalized()
    rot = Vector((1, 0, 0)).rotation_difference(ax).to_matrix().to_4x4()
    prof = [(4.2 + 0.55 * math.cos(a), 0.55 * math.sin(a)) for a in [TAU * i / 16 for i in range(17)]]
    wheel_rim = lathe("steering_wheel", prof, seg=64, material="interior")
    wheel_rim.data.transform(rot)
    wheel_rim.location = c1
    wheel_rim.data.shade_smooth()
    out.append(wheel_rim)
    for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6):
        tip = Vector((0, 4.0 * math.cos(a), 4.0 * math.sin(a)))
        out.append(tube("steering_spoke", [c1, c1 + (rot @ tip)], 0.4, "interior"))
    floor = box("carpet", -23.4, 23.4, -24.8, 50.4, 30, 30.5, "fabric")
    console = box("console", -2.8, 2.8, -18.5, 8, 30, 37, "interior")
    finish(console, width=0.8, seg=3)
    out += [floor, console]
    for cx in (-11, 11):  # 前のシート
        out += seat(cx, -4, 7, 14)
    out += seat(0, 26, 40, 42)  # 後ろのベンチシート
    rv = box("rearview", -2.5, 2.5, -12.4, -11.6, 59.5, 61, "plastic_black")
    finish(rv, width=0.3)
    out.append(rv)
    return out


def seat(cx, y0, y1, w):
    """座面と、少し倒した背もたれ、ヘッドレスト。"""
    hw = w / 2
    cushion = box("seat_cushion", cx - hw, cx + hw, y0, y1, 30.5, 35.5, "fabric")
    finish(cushion, width=1.5, seg=4)
    back = hull("seat_back", [(cx + sx * hw, y, z) for sx in (-1, 1)
                              for y, z in ((y1 - 3.5, 34), (y1, 34), (y1 + 2.5, 53), (y1 + 0.2, 53))], "fabric")
    finish(back, width=1.5, seg=4)
    out = [cushion, back]
    for hx in ([cx] if w < 20 else [cx - 11, cx + 11]):
        hr = box("headrest", hx - 3.5, hx + 3.5, y1 + 0.8, y1 + 3.3, 54, 58, "fabric")
        finish(hr, width=1.0, seg=4)
        out.append(hr)
        for px in (-2, 2):
            out.append(tube("headrest_post", [(hx + px, y1 + 2.0, 52.5), (hx + px, y1 + 2.1, 54.5)], 0.25, "chrome"))
    return out


def tube(name, pts, radius, material, res=12):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1)
    sp.use_endpoint_u = True
    sp.order_u = min(3, len(pts))
    cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = radius, 4, True
    cu.resolution_u = res
    ob = link(bpy.data.objects.new(name, cu))
    ob.data.materials.append(MATS[material])
    return ob


# ---------- 車台 ----------
def build_chassis():
    out = []
    floor = box("chassis", -24, 24, -50, 50, 14, 22.2, "plastic_black")
    finish(floor, width=0.8)
    out.append(floor)
    for sy in (-1, 1):  # 車軸の管とデフ
        out.append(tube("axle", [(-26, sy * WY, WR), (26, sy * WY, WR)], 2.2, "plastic_black"))
        diff = lathe("diff", [(0.01, -5.5), (4.5, -5), (6.2, -2), (6.2, 2), (4.5, 5), (0.01, 5.5)], seg=48,
                     material="plastic_black")
        diff.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
        diff.location = (0, sy * WY, WR - 0.5)
        diff.data.shade_smooth()
        out.append(diff)
        for sx in (-1, 1):  # ショックアブソーバー（金色のバネ）
            out.append(tube("shock", [(sx * 20, sy * (WY - 4), WR), (sx * 17, sy * (WY - 9), 30)], 1.6, "alu"))
    bf = box("bumper_f", -28, 28, -57, -50, 15, 23, "plastic_black")
    finish(bf, width=1.0, seg=3)
    winch = cyl("winch", 2.6, 12, (0, -54.2, 25.5), "X", seg=32, material="alu")
    winch.data.shade_smooth()
    hook = box("winch_hook", -1.2, 1.2, -58.5, -56, 21.5, 24, "chrome")
    finish(hook, width=0.4)
    br = box("bumper_r", -26, 26, 50, 55, 16, 22, "plastic_black")
    finish(br, width=1.0, seg=3)
    hitch = box("hitch", -3, 3, 55, 60, 16.5, 19.5, "plastic_black")
    finish(hitch, width=0.6)
    ball = cyl("hitch_ball", 1.6, 2.6, (0, 58.5, 20.8), "Z", seg=24, material="chrome")
    ball.data.shade_smooth()
    out += [bf, winch, hook, br, hitch, ball]
    for sx in (-1, 1):
        step = box("step", sx * 24, sx * 31, -15, 15, 18.5, 21.5, "alu")
        finish(step, width=0.6)
        out.append(step)
        for y in range(-12, 13, 4):  # 滑り止めの溝
            g = box("step_rib", sx * 24.5, sx * 30.5, y - 0.4, y + 0.4, 21.5, 21.9, "plastic_black")
            finish(g, width=0.15, seg=1)
            out.append(g)
    return out


def build_spare():
    t = tire("spare_tire", 0, 0, 1, r=11.5, w=5.5)
    t.rotation_euler = (0, 0, math.pi / 2)
    t.location = (0, 56.2, 33)
    cover = lathe("spare_hub", [(0.01, 3.4), (5.5, 3.2), (6.2, 2.6), (6.2, -2)], seg=64, material="rim")
    cover.rotation_euler = (0, 0, math.pi / 2)
    cover.location = (0, 56.2, 33)
    cover.data.shade_smooth()
    mount = box("spare_mount", -3, 3, 52, 54, 30, 36, "plastic_black")
    finish(mount, width=0.5)
    return [t, cover, mount]


# ---------- 組み立て ----------
def build():
    bpy.ops.wm.read_homefile(use_empty=True)
    make_materials()
    body, n, ws = build_body()
    objs = [body] + build_glass(n, ws) + build_details() + build_extras(ws) + build_interior() + build_chassis() + \
        build_spare()
    for sx in (-1, 1):
        for sy in (-1, 1):
            objs.append(tire("tire", sx * WX, sy * WY, sx))
            objs += wheel("wheel", sx * WX, sy * WY, sx)
    root = link(bpy.data.objects.new("hummer_hq", None))
    for ob in objs:
        ob.parent = root
    root.scale = (0.001,) * 3      # 実物のおもちゃの大きさ（m）
    for m in MATS.values():        # 汚れの座標を親（mm）で取る
        for nd in m.node_tree.nodes:
            if nd.type == "TEX_COORD":
                nd.object = root
    print("objects:", len(objs))
    return root


if __name__ == "__main__":
    import os
    build()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(ROOT, "hq.blend")))
    print("saved", ROOT)
