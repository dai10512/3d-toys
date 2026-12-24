"""丸みのあるレトロな小型車を Blender で作る（印刷用 STL とゲーム用 GLB）。

使い方: blender -b --factory-startup --python-exit-code 1 --python retro/src/make_car.py -- retro
座標（mm）: x = 幅、y = 長さ（前が -y）、z = 上。GLB では前が +z になる（hummer と同じ）。
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = sys.argv[sys.argv.index("--") + 1]

FIT = 0.2      # ペグと穴のすき間（片側）
GAP = 0.15     # はめ込む板と凹みのすき間（片側）
RIB = 0.12     # 圧入リブが穴の壁に食い込む量
FLOOR = 8.0    # 車体の底の高さ
WHEEL_Y = (-30.5, 30.5)
WHEEL_R, WHEEL_W, WHEEL_IN = 11.5, 10.0, 15.6
ARCH_R = 13.6
PEG_Y = (-14, 14)

COLORS = {
    "body": (0.62, 0.035, 0.025, 1), "black": (0.018, 0.018, 0.02, 1),
    "glass": (0.012, 0.02, 0.035, 1), "cream": (0.86, 0.78, 0.60, 1),
}


# ---------- 基本の道具 ----------
def obj(name, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def apply(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me
    return o


def copy(o):
    c = o.copy()
    c.data = o.data.copy()
    bpy.context.scene.collection.objects.link(c)
    return c


def boolean(a, op, *others):
    for b in others:
        m = a.modifiers.new("b", "BOOLEAN")
        m.operation, m.solver, m.object = op, "MANIFOLD", b
        apply(a)
    return a


def union(a, *o): return boolean(a, "UNION", *o)
def cut(a, *o): return boolean(a, "DIFFERENCE", *o)
def common(a, *o): return boolean(a, "INTERSECT", *o)


def rounded(pts, r, n=6):
    """多角形の角を丸める（2次ベジェ）。"""
    out = []
    for i, p in enumerate(pts):
        p = Vector(p)
        a, b = Vector(pts[i - 1]), Vector(pts[(i + 1) % len(pts)])
        ra = min(r, (a - p).length * 0.48)
        rb = min(r, (b - p).length * 0.48)
        s, e = p + (a - p).normalized() * ra, p + (b - p).normalized() * rb
        for k in range(n + 1):
            t = k / n
            out.append(s * (1 - t) ** 2 + p * 2 * t * (1 - t) + e * t * t)
    return out


def offset(pts, d):
    """凸の多角形を d だけ外へ広げる（負なら内へ）。"""
    area = sum(pts[i - 1].x * pts[i].y - pts[i].x * pts[i - 1].y for i in range(len(pts)))
    sg = 1 if area > 0 else -1
    out = []
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % len(pts)] - pts[i - 1]).normalized()
        out.append(p + Vector((t.y, -t.x)) * d * sg)
    return out


def prism(pts, lo, hi, frame=Matrix.Identity(4)):
    """frame の xy 平面の多角形を、z = lo..hi に押し出す。"""
    bm = bmesh.new()
    a = [bm.verts.new(frame @ Vector((p[0], p[1], lo))) for p in pts]
    b = [bm.verts.new(frame @ Vector((p[0], p[1], hi))) for p in pts]
    bm.faces.new(a)
    bm.faces.new(b)
    for i in range(len(pts)):
        bm.faces.new((a[i - 1], a[i], b[i], b[i - 1]))
    return obj("prism", bm)


def bx(x0, x1, y0, y1, z0, z1):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)


def circle(r, n=48, c=(0, 0)):
    return [Vector((c[0] + r * math.cos(2 * math.pi * i / n),
                    c[1] + r * math.sin(2 * math.pi * i / n))) for i in range(n)]


def lathe(profile, n):
    """(半径, 高さ) の列を z 軸まわりに回す。両端は半径 0。"""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r == 0:
            rings.append([bm.verts.new((0, 0, z))] * n)
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / n),
                                        r * math.sin(2 * math.pi * i / n), z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            f = list(dict.fromkeys((a[i - 1], a[i], b[i], b[i - 1])))
            bm.faces.new(f)
    return obj("lathe", bm)


def rib(p, out, along, length, half=1.6):
    """ペグの面の点 p から along へ伸びる三角のリブ。先の 2.5mm は斜めに細くして入れやすくする。"""
    p, out, along = Vector(p), Vector(out), Vector(along)
    side = out.cross(along) * half
    bm = bmesh.new()
    rings = [[bm.verts.new(p + along * t + q) for q in (side - out * 0.7, out * reach, -side - out * 0.7)]
             for t, reach in ((0, FIT + RIB), (length - 2.5, FIT + RIB), (length, -0.05))]
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    for a, b in zip(rings, rings[1:]):
        for k in range(3):
            bm.faces.new((a[k - 1], a[k], b[k], b[k - 1]))
    return obj("rib", bm)


def place(o, m):
    o.data.transform(m)
    if m.determinant() < 0:
        o.data.flip_normals()
    return o


SIDE = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # 多角形 (y, z) を x 方向へ押し出す


# ---------- 車体の丸い面 ----------
# y, 底幅, 腰の幅, 腰の高さ, 上の幅, 上の高さ
STATIONS = [
    (-50.5, 13.0, 15.5, 22.5, 11.0, 25.5),
    (-49.0, 20.5, 22.0, 25.5, 16.0, 29.5),
    (-42.0, 24.5, 25.8, 28.5, 18.5, 33.0),
    (-31.0, 25.5, 27.2, 30.5, 19.0, 35.2),
    (-22.5, 25.5, 27.2, 31.5, 19.5, 36.2),
    (-18.5, 25.5, 27.2, 32.0, 19.8, 38.0),
    (-6.0, 25.5, 27.2, 32.5, 18.8, 54.0),
    (0.0, 25.5, 27.2, 32.8, 18.6, 56.6),
    (14.0, 25.5, 27.2, 33.0, 18.6, 57.2),
    (27.0, 25.5, 27.2, 33.0, 18.2, 55.8),
    (33.5, 25.5, 27.0, 32.5, 17.6, 52.0),
    (43.0, 24.5, 25.8, 31.5, 17.0, 36.0),
    (49.0, 20.5, 22.0, 28.0, 15.0, 31.0),
    (50.5, 13.0, 15.5, 24.0, 10.0, 27.0),
]


def shell(level):
    bm = bmesh.new()
    rings = []
    for y, ws, wb, zb, wt, zt in STATIONS:
        half = [(ws * 0.75, 3.0), (ws, 6.0), (wb, 17.0), (wb, zb - 2.0), (wb - 2.6, zb + 1.6),
                (wt + 0.6, zt - 3.0), (wt - 4.0, zt), (wt * 0.35, zt + 0.8)]
        ring = [(x, z) for x, z in half] + [(-x, z) for x, z in reversed(half)]
        rings.append([bm.verts.new((x, y, z)) for x, z in ring])
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i - 1], a[i], b[i], b[i - 1]))
    for r in (rings[0], rings[-1]):          # 端は四角形の列でふさぐ
        for i in range(n // 2 - 1):
            bm.faces.new((r[i], r[i + 1], r[n - 2 - i], r[n - 1 - i]))
    o = obj("shell", bm)
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = level
    return apply(o)


def inflated(o, d):
    c = copy(o)
    m = c.modifiers.new("d", "DISPLACE")
    m.strength, m.mid_level = d, 0
    return apply(c)


class Surface:
    def __init__(self, o):
        self.t = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())

    def frame(self, origin, direction, up):
        """面の上の点に、外向きを z とする座標を置く。"""
        d = Vector(direction).normalized()
        p, n, _, _ = self.t.ray_cast(Vector(origin) - d * 100, d)
        n = n if n.dot(d) < 0 else -n
        u = Vector(up).cross(n).normalized()
        v = n.cross(u)
        m = Matrix((u, v, n)).transposed().to_4x4()
        m.translation = p
        return m

    def lowest(self, frame, pts):
        """多角形の縁で、面がいちばん低い所の高さ。"""
        n = (frame.to_3x3() @ Vector((0, 0, 1)))
        hs = []
        for p in pts:
            q = frame @ Vector((p[0], p[1], 30))
            hit = self.t.ray_cast(q, -n)[0]
            assert hit is not None, "窓の縁が車体の外に出ている"
            hs.append((frame.inverted() @ hit).z)
        return min(hs)


# ---------- 組み立て ----------
def build(level):
    seg = 96 if level >= 3 else 40
    base = shell(level)
    surf = Surface(base)
    outer, groove_floor = inflated(base, 1.0), inflated(base, -0.7)
    strip = inflated(base, 0.6)
    body = copy(base)
    parts = {"trim": [], "glass": [], "wheel": []}   # (部品, 印刷の向きにする行列)

    # 面に沿った出っ張り：フェンダーの縁・横のモール・ドアの取っ手
    for y in WHEEL_Y:
        ring = prism(circle(ARCH_R + 2.2, seg, (y, WHEEL_R)), -40, 40, SIDE)
        union(body, common(ring, outer))
    union(body, common(bx(-40, 40, -11.5, 10.5, 18.2, 20.0), strip))
    for sx in (-1, 1):
        h = rounded([(5.0, 27.2), (11, 27.2), (11, 29.2), (5.0, 29.2)], 0.9)
        union(body, common(prism(h, *sorted((sx * 15, sx * 40)), SIDE), outer))
    # 溝：ドア・ボンネット
    def groove(pts, lo, hi, frame):
        ring = cut(prism(offset(pts, 0.35), lo, hi, frame), prism(offset(pts, -0.35), lo - 1, hi + 1, frame))
        cut(body, cut(ring, groove_floor))
    door = rounded([(-13.5, 14), (12.5, 14), (12.5, 51.5), (-3.2, 51.5), (-13.5, 36.5)], 3.5, 8)
    for sx in (-1, 1):
        groove(door, *sorted((sx * 12, sx * 40)), SIDE)
    hood = rounded([(-17.5, -46), (17.5, -46), (18.5, -22.5), (-18.5, -22.5)], 5, 8)
    groove(hood, 25, 45, Matrix.Identity(4))

    # ドアミラー（溝で切れないよう、溝のあとに付ける）
    for sx in (-1, 1):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1)
        m = obj("mirror", bm)
        place(m, Matrix.Translation((sx * 26.3, -13.0, 36.2)) @ Matrix.Diagonal((3.6, 2.4, 2.6, 1)))
        union(body, m)

    # はめ込む板：窓・グリル・ライト
    def inlay(kind, frame, pts, thick, proud=0.0):
        floor = surf.lowest(frame, pts) - thick
        cut(body, prism(pts, floor, 30, frame))
        skin = base if proud == 0 else inflated(base, proud)
        plate = common(prism(offset(pts, -GAP), floor + GAP, 30, frame), skin)
        parts[kind].append((plate, Matrix.Translation((0, 0, -floor - GAP)) @ frame.inverted()))
        return plate

    f = surf.frame((0, -13.5, 46), (0, 1, 0), (0, 0, 1))
    inlay("glass", f, rounded([(-17.5, -7.6), (17.5, -7.6), (14.8, 7.8), (-14.8, 7.8)], 3), 1.6)
    f = surf.frame((0, 38, 45), (0, -1, 0), (0, 0, 1))
    inlay("glass", f, rounded([(-15.5, -5.6), (15.5, -5.6), (13.5, 5.8), (-13.5, 5.8)], 3), 1.6)
    for sx in (-1, 1):
        for pts in ([(-10.8, 37.2), (10, 37.2), (10, 49.5), (-2.4, 49.5)],
                    [(15, 37.2), (33, 37.2), (27.8, 49.5), (15, 49.5)]):
            cy, cz = sum(p[0] for p in pts) / 4, 43.3
            f = surf.frame((0, cy, cz), (-sx, 0, 0), (0, 0, 1))
            u, v, c = f.col[0].xyz, f.col[1].xyz, f.translation
            local = [((p[0] - c.y) / u.y, (p[1] - c.z) / v.z) for p in pts]
            inlay("glass", f, rounded(local, 2.6), 1.5)
    f = surf.frame((0, 0, 21.3), (0, 1, 0), (0, 0, 1))
    grille = inlay("glass", f, rounded([(-9.5, -2.6), (9.5, -2.6), (9.5, 2.6), (-9.5, 2.6)], 2.4), 1.8)
    for k in (-1.3, 0, 1.3):                      # グリルの横の溝
        slot = prism([(-8, k - 0.3), (8, k - 0.3), (8, k + 0.3), (-8, k + 0.3)], -0.9, 10, f)
        cut(grille, slot)
    for sx in (-1, 1):
        for y, z, r, d in ((0, 23.6, 4.3, 1), (0, 24.6, 2.6, -1)):
            f = surf.frame((sx * (16.0 if d > 0 else 17.0), y, z), (0, d, 0), (0, 0, 1))
            inlay("trim", f, circle(r, seg // 2), 1.8, proud=0.9)

    # バンパー：車体の面に沿って巻き、裏の四角いペグ2本で留める
    big = inflated(base, 2.6)
    clear = inflated(base, GAP)
    bumper_ribs = []
    for sy in (-1, 1):
        y0, y1 = sorted((sy * 43.5, sy * 60))
        b = common(bx(-40, 40, y0, y1, 11.2, 15.6), big)
        cut(b, clear)
        cut(b, prism(circle(ARCH_R + 2.2 + GAP, seg, (sy * 30.5, WHEEL_R)), -40, 40, SIDE))  # フェンダーの縁をよける
        for sx in (-1, 1):
            hx = sx * 11
            p0, p1 = sorted((sy * 43.0, sy * 50.6))
            union(b, bx(hx - 2, hx + 2, p0, p1, 11.2, 14.4))
            h0, h1 = sorted((sy * 42.6, sy * 60))
            cut(body, bx(hx - 2 - FIT, hx + 2 + FIT, h0, h1, 11.2 - FIT, 14.4 + FIT))
        bumper_ribs.append((b, [rib((sx * 11 + e * 2, sy * 48.5, 12.8), (e, 0, 0), (0, -sy, 0), 5.3, 1.2)
                                for sx in (-1, 1) for e in (-1, 1)]))
        parts["trim"].append((b, Matrix.Translation((0, 0, -11.2))))

    # 底・タイヤハウス・車軸の溝・ペグの穴
    cut(body, bx(-60, 60, -80, 80, -20, FLOOR))
    arches = []
    for y in WHEEL_Y:
        for sx in (-1, 1):
            arches.append(prism(circle(ARCH_R, seg, (y, WHEEL_R)), *sorted((sx * 14.6, sx * 45)), SIDE))
        cut(body, bx(-15, 15, y - 5.4 - FIT, y + 5.4 + FIT, 0, 17.2 + FIT))
    cut(body, *arches)
    for y in PEG_Y:
        cut(body, prism(circle(3.5 + FIT, 48, (0, y)), 0, 17.5))

    # 車台：床板と車軸の受けとペグ
    chassis = prism(rounded([(-22, -42.4), (22, -42.4), (22, 42.4), (-22, 42.4)], 7), 5.4, FLOOR)
    cut(chassis, *arches)
    for y in WHEEL_Y:
        union(chassis, bx(-14.4, 14.4, y - 5.4, y + 5.4, 5.4, 17.2))
    for y in PEG_Y:
        union(chassis, prism(circle(3.5, 48, (0, y)), 7, 16.4))
    ribs = {}                                     # 部品の名前 → 圧入リブ
    ribs.update((b.name, r) for b, r in bumper_ribs)
    ribs[chassis.name] = [
        rib((3.5 * math.cos(a), y + 3.5 * math.sin(a), 8), (math.cos(a), math.sin(a), 0), (0, 0, 1), 8.2)
        for y in PEG_Y for a in (math.radians(d) for d in (90, 210, 330))]

    def dshape(r, flat):                          # 回り止めの D 形
        return [Vector((p.x, max(p.y, -flat))) for p in circle(r, 48)]
    for y in WHEEL_Y:
        for sx in (-1, 1):
            hole = [(p.x + y, p.y + WHEEL_R) for p in dshape(3.4 + FIT, 2.4 + FIT)]
            cut(chassis, prism(hole, *sorted((sx * 6, sx * 20)), SIDE))

    # タイヤ：外側の面を下にして印刷する形（z = 0 が外側）
    w, r = WHEEL_W, WHEEL_R
    tire = lathe([(0, 2.6), (5.9, 2.6), (5.9, 2.2), (6.9, 2.2), (6.9, 0), (9.2, 0), (10.6, 0.5), (11.3, 1.5), (r, 2.6),
                  (r, 3.6), (r - 0.7, 3.9), (r - 0.7, 4.4), (r, 4.7), (r, 5.9), (r - 0.7, 6.2),
                  (r - 0.7, 6.7), (r, 7.0), (r, 8.0), (11.0, 9.3), (9.8, w), (0, w)], seg)
    for i in range(24):                           # 横の溝
        s = bx(r - 0.8, r + 2, -0.35, 0.35, -1, 4.15 if i % 2 else 2.8)
        cut(tire, place(s, Matrix.Rotation(2 * math.pi * i / 24, 4, "Z")))
        s = bx(r - 0.8, r + 2, -0.35, 0.35, 6.45, w + 1)
        cut(tire, place(s, Matrix.Rotation(2 * math.pi * (i + 0.5) / 24, 4, "Z")))
    union(tire, prism(dshape(3.4, 2.4), w - 1, w + 7.6))
    tire_ribs = [rib((3.4 * u, 3.4 * v, w + 0.5), (u, v, 0), (0, 0, 1), 6.8) for u, v in ((1, 0), (0, 1), (-1, 0))]
    cap = lathe([(0, 0), (6.9 - GAP, 0), (6.9 - GAP, 2.2), (6.2, 2.9), (4.4, 3.1), (4.0, 2.6),
                 (3.3, 2.6), (2.9, 3.2), (1.6, 3.8), (0, 4.0)], seg)
    for i in range(10):
        hole = place(prism(rounded([(4.4, -0.55), (6.0, -0.75), (6.0, 0.75), (4.4, 0.55)], 0.4), 2.1, 9),
                     Matrix.Rotation(2 * math.pi * i / 10, 4, "Z"))
        cut(cap, hole)
    for y in WHEEL_Y:
        for sx in (-1, 1):
            # 外側（部品の z = 0）を車の外へ。D の平らな面は下（world -z）
            m = Matrix.Translation((sx * (WHEEL_IN + w), y, WHEEL_R)) @ Matrix(
                ((0, 0, -sx, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
            t = place(copy(tire), m)
            ribs[t.name] = [place(copy(q), m) for q in tire_ribs]
            parts["wheel"].append((t, m.inverted()))
            # キャップは凹みの段（z = 2.2）に平らな面を当てる。中央は 0.4 深くし、印刷で垂れても浮かないようにする
            mc = Matrix.Translation((sx * (WHEEL_IN + w - 2.2), y, WHEEL_R)) @ Matrix(
                ((0, 0, sx, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
            parts["trim"].append((place(copy(cap), mc), mc.inverted()))
    return body, chassis, ribs, parts


# ---------- 検査 ----------
def stats(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bad = sum(not e.is_manifold for e in bm.edges)
    vol = bm.calc_volume(signed=True)
    seen, islands = set(), 0
    for v in bm.verts:
        if v in seen:
            continue
        islands += 1
        stack = [v]
        seen.add(v)
        while stack:
            for e in stack.pop().link_edges:
                for q in e.verts:
                    if q not in seen:
                        seen.add(q)
                        stack.append(q)
    bm.free()
    return bad, vol, islands


def check(named):
    ok = True
    for name, o in named:
        bad, vol, islands = stats(o)
        good = bad == 0 and vol > 0 and islands == 1
        ok &= good
        print(f"CHECK {'ok' if good else 'NG'} {name}: open_edges={bad} volume={vol:.0f} islands={islands} "
              f"tris={sum(len(p.vertices) - 2 for p in o.data.polygons)}")
    boxes = {n: [[f([v.co[i] for v in o.data.vertices]) for i in range(3)] for f in (min, max)] for n, o in named}
    for i, (na, a) in enumerate(named):
        for nb, b in named[i + 1:]:
            (al, ah), (bl, bh) = boxes[na], boxes[nb]
            if any(ah[k] < bl[k] or bh[k] < al[k] for k in range(3)):
                continue
            hit = stats(common(copy(a), b))[1]
            if hit > 0.01:
                ok = False
                print(f"CHECK NG overlap {na} x {nb}: {hit:.3f} mm3")
    print("CHECK RESULT", "ok" if ok else "NG")
    return ok


# ---------- 書き出し ----------
def bounds(o):
    return [[f(v.co[i] for v in o.data.vertices) for i in range(3)] for f in (min, max)]


def join(objs):
    bm = bmesh.new()
    for o in objs:
        bm.from_mesh(o.data)
    me = bpy.data.meshes.new("join")
    bm.to_mesh(me)
    bm.free()
    j = bpy.data.objects.new("join", me)
    bpy.context.scene.collection.objects.link(j)
    return j


def save_stl(name, items, ribs):
    """部品を印刷の向きにして、幅 150mm に並べて保存し、書き出したファイルを読み直して検査する。"""
    placed, x, y, row = [], 0.0, 0.0, 0.0
    for o, m in items:
        c = place(union(copy(o), *ribs.get(o.name, [])), m)
        lo, hi = bounds(c)
        if x and x + hi[0] - lo[0] > 150:
            x, y, row = 0.0, y + row + 5, 0.0
        c.data.transform(Matrix.Translation((x - lo[0], y - lo[1], -lo[2])))
        x += hi[0] - lo[0] + 5
        row = max(row, hi[1] - lo[1])
        placed.append(c)
    j = join(placed)
    bm = bmesh.new()                              # 潰れた三角形を除く
    bm.from_mesh(j.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-3, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(j.data)
    bm.free()
    path = os.path.join(ROOT, "print", name + ".stl")
    bpy.ops.object.select_all(action="DESELECT")
    j.select_set(True)
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, apply_modifiers=False)
    bpy.ops.wm.stl_import(filepath=path)
    r = bpy.context.object
    bad, vol, islands = stats(r)
    thin = sum(p.area < 1e-9 for p in r.data.polygons)
    good = bad == 0 and vol > 0 and islands == len(placed) and thin == 0
    lo, hi = bounds(r)
    print(f"STL {'ok' if good else 'NG'} {name}: size_mm={[round(b - a, 1) for a, b in zip(lo, hi)]} "
          f"pieces={islands}/{len(placed)} open_edges={bad} zero_area={thin}")
    for c in placed + [j, r]:
        bpy.data.objects.remove(c)
    return good


def material(name, rough, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = COLORS[name]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    m.diffuse_color = COLORS[name]
    return m


def finish(groups):
    """色を付け、角は立てて面はなめらかに見せる。"""
    out = []
    for name, mat, objs in groups:
        j = join(objs)
        j.name = name
        j.data.materials.append(mat)
        j.data.polygons.foreach_set("material_index", [0] * len(j.data.polygons))
        bm = bmesh.new()
        bm.from_mesh(j.data)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(28)
        bm.to_mesh(j.data)
        bm.free()
        w = j.modifiers.new("w", "WEIGHTED_NORMAL")
        w.keep_sharp = True
        out.append(j)
    return out


def main():
    for d in ("print", "game", "preview"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    ok = True
    for mode, level in (("print", 4), ("game", 2)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        body, chassis, ribs, parts = build(level)
        named = [("body", body), ("chassis", chassis)] + [
            (f"{k}{i}", o) for k in parts for i, (o, _) in enumerate(parts[k])]
        print("MODE", mode)
        ok &= check(named)
        if mode == "print":
            flat = Matrix.Identity(4)
            for name, items in (("body", [(body, flat)]), ("chassis", [(chassis, flat)]),
                                ("wheels", parts["wheel"]), ("trim", parts["trim"]), ("windows", parts["glass"])):
                ok &= save_stl(name, items, ribs)
        mats = {"body": material("body", 0.32, 0.6), "black": material("black", 0.75),
                "glass": material("glass", 0.12), "cream": material("cream", 0.4)}
        objs = finish([("body", mats["body"], [body]),
                       ("chassis", mats["black"], [chassis] + [o for o, _ in parts["wheel"]]),
                       ("windows", mats["glass"], [o for o, _ in parts["glass"]]),
                       ("trim", mats["cream"], [o for o, _ in parts["trim"]])])
        for o in list(bpy.context.scene.objects):
            if o not in objs:
                bpy.data.objects.remove(o)
        if mode == "print":
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "car.blend"), compress=True)
        else:
            bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "game", "car.glb"),
                                      export_apply=True, export_yup=True)
    if not ok:
        raise SystemExit("検査で問題が見つかりました")


main()
