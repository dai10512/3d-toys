import sys
import numpy as np
import trimesh
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
single = len(sys.argv) > 3 and sys.argv[3] == "top"  # one large view from above (print layout)
S = 1000 if single else 512

scene = trimesh.load(src)
mesh = scene.dump(concatenate=True) if isinstance(scene, trimesh.Scene) else scene
V = mesh.vertices - mesh.bounds.mean(axis=0)
V = V / np.abs(V).max()
F = mesh.faces

# face colors from texture at uv centroid
vis = mesh.visual
if hasattr(vis, "uv") and vis.uv is not None and vis.material is not None:
    tex = vis.material.baseColorTexture if hasattr(vis.material, "baseColorTexture") else vis.material.image
    tex = np.asarray(tex.convert("RGB")).astype(np.float32)
    uv = vis.uv[F].mean(axis=1)
    h, w = tex.shape[:2]
    px = np.clip((uv[:, 0] % 1) * (w - 1), 0, w - 1).astype(int)
    py = np.clip((1 - uv[:, 1] % 1) * (h - 1), 0, h - 1).astype(int)
    fcol = tex[py, px]
else:
    fcol = np.asarray(vis.face_colors)[:, :3].astype(np.float32) if hasattr(vis, "face_colors") else np.full((len(F), 3), 180.0)


def rot(yaw, pitch):
    cy, sy = np.cos(yaw), np.sin(yaw)
    cp, sp = np.cos(pitch), np.sin(pitch)
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    return Rx @ Ry


def render(yaw, pitch):
    P = V @ rot(yaw, pitch).T
    tri = P[F]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    shade = 0.35 + 0.65 * np.abs(n @ np.array([0.3, 0.5, 0.8]) / np.linalg.norm([0.3, 0.5, 0.8]))
    col = np.clip(fcol * shade[:, None], 0, 255)
    xy = (tri[:, :, :2] * 0.45 + 0.5) * S
    xy[:, :, 1] = S - xy[:, :, 1]
    z = tri[:, :, 2]
    img = np.full((S, S, 3), 245.0)
    zb = np.full((S, S), -np.inf)
    for i in range(len(F)):
        a, b, c = xy[i]
        x0, x1 = int(max(min(a[0], b[0], c[0]), 0)), int(min(max(a[0], b[0], c[0]) + 1, S))
        y0, y1 = int(max(min(a[1], b[1], c[1]), 0)), int(min(max(a[1], b[1], c[1]) + 1, S))
        if x0 >= x1 or y0 >= y1:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            continue
        w0 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        w1 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
        w2 = 1 - w0 - w1
        m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        if not m.any():
            continue
        zz = w0 * z[i, 0] + w1 * z[i, 1] + w2 * z[i, 2]
        sub = zb[y0:y1, x0:x1]
        m &= zz > sub
        sub[m] = zz[m]
        img[y0:y1, x0:x1][m] = col[i]
    return img.astype(np.uint8)


if single:
    grid = render(0, -0.35)
else:
    views = [(0, 0.3), (np.pi / 2, 0.3), (np.pi, 0.3), (-np.pi / 4, 0.6)]
    imgs = [render(y, p) for y, p in views]
    grid = np.vstack([np.hstack(imgs[:2]), np.hstack(imgs[2:])])
Image.fromarray(grid).save(out)
print("saved", out)
