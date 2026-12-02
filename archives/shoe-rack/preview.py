#!/usr/bin/env python3
"""Check the exported meshes and render the assembled rack."""
import matplotlib
import numpy as np
import trimesh

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

import rack

OUT = rack.OUT
PLA = 1.24e-3  # g per mm3

meshes = {}
for name in ("tray", "leg", "fit_test", "fit_test_plug"):
    m = trimesh.load(OUT / f"{name}.stl")
    meshes[name] = m
    print(
        f"{name:14s} size {np.round(m.extents, 1)} watertight={m.is_watertight} "
        f"bodies={len(m.split(only_watertight=False))} solid={m.volume * PLA:.1f} g"
    )

total = 4 * meshes["tray"].volume + 12 * meshes["leg"].volume
print(f"rack if fully solid: {total * PLA:.0f} g")


def placed_legs(z0):
    """Legs for one level, moved from the print pose to standing at each corner."""
    leg = meshes["leg"].vertices
    faces = meshes["leg"].faces
    u, s, v = leg[:, 0], leg[:, 1], leg[:, 2]
    inset = rack.SOCKET_OFFSET + rack.FIT
    out = []
    for fx in (False, True):
        for fy in (False, True):
            x = rack.WIDTH - (u + inset) if fx else u + inset
            y = rack.DEPTH - (v + inset) if fy else v + inset
            z = s + z0 + rack.BOSS_H - rack.PLUG_LEN
            out.append((np.column_stack([x, y, z]), faces))
    return out


def draw(ax, verts, faces, color, alpha=1.0):
    poly = Poly3DCollection(verts[faces], facecolor=color, edgecolor="none", alpha=alpha)
    tri = verts[faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    norm = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.where(norm == 0, 1, norm)
    shade = 0.55 + 0.45 * np.abs(n @ np.array([0.45, -0.6, 0.66]))
    base = np.array(matplotlib.colors.to_rgb(color))
    poly.set_facecolor(np.column_stack([np.outer(shade, base), np.full(len(tri), alpha)]))
    ax.add_collection3d(poly)


def shoe_box(z0, height):
    """Stand-in for a 330 mm shoe with its toe at the back wall."""
    x0 = rack.BOSS + 1.5
    x1 = rack.WIDTH - rack.BOSS - 1.5
    y0, y1 = rack.DEPTH - 330, rack.DEPTH
    return trimesh.creation.box(
        extents=(x1 - x0, y1 - y0, height),
        transform=trimesh.transformations.translation_matrix(
            ((x0 + x1) / 2, (y0 + y1) / 2, z0 + height / 2)
        ),
    )


fig = plt.figure(figsize=(16, 9))
for idx, (with_shoes, title) in enumerate(((False, "Frame"), (True, "With stand-in shoes (13 in long)"))):
    ax = fig.add_subplot(1, 2, idx + 1, projection="3d")
    for level in range(4):
        z0 = level * rack.PITCH
        tray = meshes["tray"].vertices + [0, 0, z0]
        draw(ax, tray, meshes["tray"].faces, "#3f7cac")
        if level < 3:
            for v, f in placed_legs(z0):
                draw(ax, v, f, "#d1603d")
        if with_shoes:
            clear = rack.PITCH - rack.RIB_H if level < 3 else 90.0
            shoe = shoe_box(z0 + rack.RIB_H, clear - 2)
            draw(ax, shoe.vertices, shoe.faces, "#8b5a2b", alpha=0.55)
    ax.set_box_aspect((rack.WIDTH, 340, 400))
    ax.set_xlim(0, rack.WIDTH)
    ax.set_ylim(rack.DEPTH - 330, rack.DEPTH + 10)
    ax.set_zlim(0, 400)
    ax.view_init(elev=18, azim=-58)
    ax.set_title(title)
    ax.set_xlabel("width mm")
    ax.set_ylabel("depth mm")
    ax.set_zlabel("height mm")
plt.tight_layout()
plt.savefig(OUT / "preview.png", dpi=80)

fig = plt.figure(figsize=(16, 7))
for idx, (name, view) in enumerate((("tray", (45, -60)), ("leg", (25, -40)), ("fit_test", (40, -60)))):
    ax = fig.add_subplot(1, 3, idx + 1, projection="3d")
    m = meshes[name]
    draw(ax, m.vertices, m.faces, "#3f7cac" if name != "leg" else "#d1603d")
    ax.set_box_aspect(tuple(m.extents))
    ax.set_xlim(m.bounds[0][0], m.bounds[1][0])
    ax.set_ylim(m.bounds[0][1], m.bounds[1][1])
    ax.set_zlim(m.bounds[0][2], m.bounds[1][2])
    ax.view_init(elev=view[0], azim=view[1])
    ax.set_title(name)
plt.tight_layout()
plt.savefig(OUT / "parts.png", dpi=80)
