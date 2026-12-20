"""Low-poly toy Hummer: green body + black chassis (fixed wheels) + black spare tire + black window plates.

Coordinates while building (mm): x = width, y = up, z = length (front = +z).
STL files are rotated to z-up for slicers.
usage: make_toy.py toy_dir   (writes print/*.stl and game/toy.glb)
"""
import os
import sys

import numpy as np
import trimesh
from trimesh.creation import box, cylinder

root = sys.argv[1]
print_dir, game_dir = os.path.join(root, "print"), os.path.join(root, "game")
os.makedirs(print_dir, exist_ok=True)
os.makedirs(game_dir, exist_ok=True)
FIT = 0.25  # clearance between peg and hole (mm)


def bx(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1))
    m = box(extents=[x1 - x0, y1 - y0, z1 - z0])
    m.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    return m


def rot(axis, ang):
    return trimesh.transformations.rotation_matrix(ang, axis)


def cyl_x(r, length, cx, cy, cz, sections=12):
    m = cylinder(radius=r, height=length, sections=sections)
    m.apply_transform(rot([0, 1, 0], np.pi / 2))
    m.apply_transform(rot([1, 0, 0], np.pi / sections))  # flat face at the bottom
    m.apply_translation([cx, cy, cz])
    return m


def cyl_y(r, y0, y1, cx, cz, sections=16):
    m = cylinder(radius=r, height=y1 - y0, sections=sections)
    m.apply_transform(rot([1, 0, 0], -np.pi / 2))
    m.apply_translation([cx, (y0 + y1) / 2, cz])
    return m


def cyl_z(r, z0, z1, cx, cy, sections=12):
    m = cylinder(radius=r, height=z1 - z0, sections=sections)
    m.apply_translation([cx, cy, (z0 + z1) / 2])
    return m


def tire(sx, sz):
    cx, cz = sx * WX, sz * WZ
    ps = [cyl_x(WR - 1.5, WW, cx, WR, cz)]
    for k in range(12):  # tread blocks, alternating sides
        b = box(extents=[WW * 0.45, 3, 6])
        b.apply_translation([(WW * 0.27) * (1 if k % 2 else -1), WR - 1.6, 0])
        b.apply_transform(rot([1, 0, 0], 2 * np.pi * k / 12))
        b.apply_translation([cx, WR, cz])
        ps.append(b)
    ps.append(cyl_x(9, 2, cx + sx * (WW / 2), WR, cz, sections=10))     # wheel rim
    ps.append(cyl_x(4, 3.5, cx + sx * (WW / 2), WR, cz, sections=8))    # hub cap
    return U(ps)


U = trimesh.boolean.union
D = trimesh.boolean.difference

# ---------- chassis (black) ----------
WZ, WR, WW, WX = 36, 17, 14, 31  # wheel z, radius, width, x
parts = [bx(-24, 24, 14, 22, -50, 50),                 # floor plate
         bx(-38, 38, 13, 19, WZ - 4, WZ + 4),          # front axle
         bx(-38, 38, 13, 19, -WZ - 4, -WZ + 4),        # rear axle
         bx(-28, 28, 15, 23, 50, 57),                  # front bumper
         bx(-7, 7, 23, 27, 51, 56),                    # winch
         bx(-26, 26, 16, 22, -55, -50),                # rear bumper
         bx(-3, 3, 16, 20, -60, -55)]                  # tow hitch
for sx in (-1, 1):
    parts.append(bx(sx * 24, sx * 31, 18.5, 21.5, -15, 15))  # side steps
    for sz in (-1, 1):
        parts.append(tire(sx, sz))
for pz in (-25, 25):
    parts.append(cyl_y(3, 22, 27, 0, pz))                     # pegs
chassis = U(parts)

# ---------- body (green) ----------
lower = bx(-27, 27, 22, 44, -52, 50)
for sz in (-1, 1):  # wheel arches
    for sx in (-1, 1):
        lower = D([lower, bx(sx * 19, sx * 30, 20, 37, sz * WZ - 20, sz * WZ + 20)])
cabin = trimesh.convex.convex_hull(np.array(
    [[sx * 25, 43, -52] for sx in (-1, 1)] + [[sx * 24, 64, -50] for sx in (-1, 1)] +
    [[sx * 23, 64, 12] for sx in (-1, 1)] + [[sx * 25, 43, 27] for sx in (-1, 1)]))
add = []
for sx in (-1, 1):
    for sz in (-1, 1):  # fender flares
        zc = sz * WZ
        # flat flare only, kept inside the body length (no thin vertical lips)
        add += [bx(sx * 26, sx * 30, 36.5, 41, max(zc - 21, -52), min(zc + 21, 50))]
    add += [bx(sx * 22, sx * 29.5, 43, 49, 22, 27),         # mirrors (short, thick, sunk in)
            bx(sx * 27, sx * 28.2, 39, 41, -12, -6),        # door handles
            bx(sx * 27, sx * 28.2, 39, 41, 13, 19),
            bx(sx * 18 - 4, sx * 18 + 4, 36, 41, -53.5, -52)]  # tail lights
add += [bx(sx * 21 - 1.5, sx * 21 + 1.5, 64, 68, -42, 6) for sx in (-1, 1)]  # roof rack
add += [bx(-21, 21, 63.5, 68, z - 2, z + 2) for z in (-40, -24, -8, 4)]  # crossbars sit on the roof
add += [bx(-18, 18, 64, 67.5, 7, 11)]                                         # light bar
add += [trimesh.convex.convex_hull(np.array(                                  # snorkel: follows the A-pillar slope
    [[x, 30, z] for x in (22.5, 29) for z in (19, 25)] + [[x, 63, z] for x in (22, 28.5) for z in (10, 16)])),
        bx(22, 28.5, 59, 63.5, 10, 20)]
add += [bx(sx * 22 - 4, sx * 22 + 4, 36, 41, 50, 51.5) for sx in (-1, 1)]     # headlights
add += [bx(-8, 8, 44, 46.5, 31, 45)]                                          # hood bulge
# spare tire: separate black part (tire + hub + peg that plugs into the tailgate)
spare_tire = cyl_z(11, -57, -52, 0, 33)
spare_tire.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 12, [0, 0, 1], [0, 33, 0]))  # 12 sides: flat (not an edge) at the bottom, so it prints standing on its rim
spare = U([spare_tire, cyl_z(5, -58.5, -57, 0, 33, sections=8),
           cyl_z(2.5, -52.5, -48, 0, 33, sections=16)])
body = U([lower, cabin] + add)

# windshield recess: thin slab lying on the sloped front face of the cabin
n = np.array([0, 15.0, 21.0]); n /= np.linalg.norm(n)
pts = []
for t in (0.15, 0.85):
    c = np.array([0, 64 - 21 * t, 12 + 15 * t])
    for xx in (-19, 19):
        for d in (-3.0, 3.0):
            pts.append(c + [xx, 0, 0] + n * d)
cuts = [trimesh.convex.convex_hull(np.array(pts))]
cuts += [bx(x - 1.2, x + 1.2, 28, 39, 49, 51) for x in range(-15, 16, 5)]      # grille
cuts += [bx(sx * 26, sx * 20, 48, 60, z0, z1) for sx in (-1, 1)                # side windows
         for z0, z1 in ((-46, -24), (-20, 8))]
cuts += [bx(-19, 19, 48, 61, -55, -46.8)]                                      # rear window
cuts += [bx(sx * 26.3, sx * 28, 24, 43, z - 0.5, z + 0.5) for sx in (-1, 1)    # door lines
         for z in (-17, 11)]
cuts += [cyl_y(3 + FIT, 21, 28.5, 0, pz) for pz in (-25, 25)]                  # peg holes
cuts += [cyl_z(2.5 + FIT, -53, -47.5, 0, 33, sections=16)]                     # spare tire hole
body = D([body] + cuts)

# ---------- windows (black): plates that drop into the recesses, 0.2 mm gap per side ----------
GAP = 0.2
GLASS = [35, 45, 60, 255]


def plate(pts, outer_normal):
    """convex plate from points; returns (mesh in build coords, outer-face normal)."""
    return trimesh.convex.convex_hull(np.array(pts, dtype=float)), np.array(outer_normal, dtype=float)


plates = []
# windshield: recess floor at d=-3 -> plate d in [-3+GAP, 0], flush with the sloped face
wpts = []
for t in (0.15 + GAP / 25.8, 0.85 - GAP / 25.8):
    c = np.array([0, 64 - 21 * t, 12 + 15 * t])
    for xx in (-19 + GAP, 19 - GAP):
        for d in (-3.0 + GAP, 0.0):
            wpts.append(c + [xx, 0, 0] + n * d)
plates.append(plate(wpts, n * [0, 1, 1]))
# side windows: floor at |x|=20, outer face follows the cabin side plane
sn = np.array([21.0, 1.0, 0.0]) / np.linalg.norm([21.0, 1.0])
for sx in (-1, 1):
    for z0, z1 in ((-46, -24), (-20, 8)):
        pp = []
        for y in (48 + GAP, 60 - GAP):
            xo = 25 - (y - 43) / 21
            for z in (z0 + GAP, z1 - GAP):
                pp += [[sx * (20 + GAP), y, z], [sx * xo, y, z]]
        plates.append(plate(pp, sn * [sx, 1, 1]))
# rear window: floor at z=-46.8, outer face follows the sloped rear face
rpts = []
for y in (48 + GAP, 61 - GAP):
    zo = -52 + (y - 43) * 2 / 21
    for x in (-19 + GAP, 19 - GAP):
        rpts += [[x, y, -46.8 + GAP], [x, y, zo]]
plates.append(plate(rpts, [0, 2.0 / 21, -1.0]))

glass_game = []  # build coords, for the game model
placed, xcur, ycur, rowh = [], 0.0, 0.0, 0.0
for m, nn in plates:
    glass_game.append(m.copy())
    w = m.copy()
    nn = nn / np.linalg.norm(nn)
    w.apply_transform(trimesh.geometry.align_vectors(nn, [0, 0, -1]))  # outer face on the bed
    best = min(range(90), key=lambda a: np.prod(  # spin about z to the tightest footprint
        (w.copy().apply_transform(rot([0, 0, 1], np.radians(a))).extents[:2])))
    w.apply_transform(rot([0, 0, 1], np.radians(best)))
    if xcur + w.extents[0] > 150:  # wrap to a new row (bed is 180 mm)
        xcur, ycur, rowh = 0.0, ycur + rowh + 6, 0.0
    w.apply_translation([xcur - w.bounds[0][0], ycur - w.bounds[0][1], -w.bounds[0][2]])
    xcur += w.extents[0] + 6
    rowh = max(rowh, w.extents[1])
    placed.append(w)
windows = trimesh.util.concatenate(placed)
windows.merge_vertices()

for name, m in (("chassis", chassis), ("body", body), ("spare", spare), ("windows", windows)):
    print(f"{name}: watertight={m.is_watertight} faces={len(m.faces)} "
          f"size_mm={m.extents.round(1).tolist()}", flush=True)
    if name == "windows":
        s = m.copy()  # already laid out z-up on the bed
        print("  plates:", [p.extents.round(1).tolist() for p in placed],
              "watertight each:", [p.is_watertight for p in placed], flush=True)
    else:
        s = m.copy()
        s.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        s.apply_translation([0, 0, -s.bounds[0][2]])
    s.export(os.path.join(print_dir, f"{name}.stl"))

body.visual.face_colors = [110, 150, 70, 255]
chassis.visual.face_colors = [45, 45, 45, 255]
spare.visual.face_colors = [45, 45, 45, 255]
# game model uses the same window plates as the print (glass colour)
glass = trimesh.util.concatenate(glass_game)
glass.visual.face_colors = [35, 45, 60, 255]
trimesh.util.concatenate([body, chassis, spare, glass]).export(os.path.join(game_dir, "toy.glb"))
print("saved", root)
