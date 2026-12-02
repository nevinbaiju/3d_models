"""Whole-server layout in the as-built timber rack: every printed part at its U, the board,
drives, router, switch and PSU (some as estimated boxes), collision checks, and a GLB for
the 3D view.

  U1-U2  OptiPlex board on board_mount (plate on the bottom dowels, front ear on U1)
  U3     hdd_tray (2 x 3.5")
  U4     thinkcentre_mount (M720q)
  U5     switch_tray (GS108E)
  U6     patch_panel
  rear   psu_box hung on the back of the rear rails at PSU_U

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B layout.py [out.glb]
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import box

import timber_frame as tf
import board_mount as bm
import psu_box as pb
import hdd_tray as ht
import switch_tray as st
import patch_panel as pp
import thinkcentre_mount as tc

HERE = Path(__file__).resolve().parent


def ubase(u):
    return tf.RAIL_Z0 + (u - 1) * tf.U + 0.375


def cq_mesh(shape, tol=0.1):
    s = shape.val() if hasattr(shape, "val") else shape
    vs, ts = s.tessellate(tol, 0.3)
    return trimesh.Trimesh([(v.x, v.y, v.z) for v in vs], ts, process=True)


def blk(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=(x1 - x0, y1 - y0, z1 - z0))
    return b.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def build():
    items = []   # (name, group, mesh, colour, estimate?)

    def add(name, group, m, colour, est=False):
        items.append((name, group, m, colour, est))

    # frame
    br, ra = cq_mesh(tf.bracket()), cq_mesh(tf.rail())
    for part, name, M in tf.placements():
        m = (br if part == "bracket" else ra).copy()
        m.apply_transform(M)
        add(name, "frame", m, "#9aa3ad")
    for kind, a, b in tf.dowels():
        add(f"dowel {kind}", "frame", trimesh.creation.cylinder(tf.DOWEL / 2, segment=[a, b], sections=32),
            "#c8a36a")

    # board block
    for name, m in bm.rack_parts().items():
        add(name, "board mount", m, "#3d8bd9")
    outline = bm.board_outline_rack()
    bz = bm.BOARD_Z
    add("OptiPlex board", "board", trimesh.creation.extrude_polygon(outline, 1.6)
        .apply_translation((0, 0, bz)), "#2f8f4e")
    top = bz + 1.6
    cx, cy = 36.2, 203.1                         # cooler holes centre (DXF C1-C4)
    add("cooler backplate", "board", blk(cx - 43, cx + 43, cy - 43, cy + 43, bz - 7.3, bz), "#555555")
    add("CPU cooler (est. 95 sq)", "board", blk(cx - 47.5, cx + 47.5, cy - 47.5, cy + 47.5,
                                                top + 1.1, top + 1.1 + 56.3), "#b0b0b0", True)
    # network card: slot, length and exact height unknown
    add("PCIe card (est.)", "board", blk(-108, -88, 308.7 - 170, 308.7, top, top + 112), "#c0392b", True)

    # U3 drives
    z3 = ubase(3)
    t = cq_mesh(ht.tray()).apply_translation((0, -ht.T, z3))
    add("hdd_tray (U3)", "trays", t, "#e08a2c")
    for bx in ht.BAY_X:
        zf = z3 + ht.FLOOR_Z + ht.FLOOR_T
        add("3.5in drive", "devices", blk(bx - ht.D_W / 2, bx + ht.D_W / 2, 0, ht.D_L, zf, zf + ht.D_H),
            "#6c6f75")

    # U4 router
    ref = trimesh.load(HERE / "reference" / "Tiny-Rack-Mount-no-Keystone.stl")
    m = tc.build(ref)
    z4 = ubase(4)
    M = np.array([[1, 0, 0, 0], [0, 0, 1, -4], [0, -1, 0, z4 + tc.H / 2], [0, 0, 0, 1.0]])
    add("thinkcentre_mount (U4)", "trays", m.apply_transform(M), "#8e5bd0")
    # reference: floor ledges at ref y 17.5 (floor side +y) -> rack z = centre - 17.5
    zc = z4 + tc.H / 2
    add("M720q (est. 179x179x34.5)", "devices", blk(-89.5, 89.5, 0.2, 179.0, zc - 17.4, zc + 17.1),
        "#333333", True)

    # U5 switch
    z5 = ubase(5)
    add("switch_tray (U5)", "trays", cq_mesh(st.tray()).apply_translation((0, -st.T, z5)), "#d94f8b")
    add("GS108E", "devices", blk(-79, 79, 0, 102, z5 + st.FLOOR_T, z5 + st.FLOOR_T + 30), "#222222")

    # U6 patch panel
    z6 = ubase(6)
    p = cq_mesh(pp.panel(pp.port_x()))
    p.apply_transform(np.array([[-1, 0, 0, 0], [0, 0, 1, -pp.T], [0, 1, 0, z6], [0, 0, 0, 1.0]]))
    add("patch_panel (U6)", "trays", p, "#e0c341")

    # PSU at the back
    for name, m in pb.rack_parts().items():
        add(name, "psu", m, "#4fb3a9")
    add("PSU (est.)", "devices", blk(-pb.PSU_L / 2, pb.PSU_L / 2, pb.Y_IN0 + pb.CLEAR,
                                     pb.Y_IN0 + pb.CLEAR + pb.PSU_W, pb.Z_IN, pb.Z_IN + pb.PSU_H),
        "#444444", True)
    return items


def clashes(items, tol=1.0):
    """Pairwise overlaps between everything that isn't meant to touch (frame vs frame skipped)."""
    out = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a[1] == "frame" and b[1] == "frame":
                continue
            if not trimesh.bounds.contains(np.array([a[2].bounds[0] - 0.1, a[2].bounds[1] + 0.1]),
                                           [b[2].bounds.mean(0)]).any():
                lo = np.maximum(a[2].bounds[0], b[2].bounds[0])
                hi = np.minimum(a[2].bounds[1], b[2].bounds[1])
                if (hi - lo <= 0).any():
                    continue
            try:
                v = trimesh.boolean.intersection([a[2], b[2]], engine="manifold").volume
            except Exception as e:      # noqa: BLE001
                v = float("nan")
            if not v <= tol:
                out.append((a[0], b[0], v))
    return out


if __name__ == "__main__":
    items = build()
    for a, b, v in clashes(items):
        print(f"CLASH {a} x {b}: {v:.1f} mm3")
    print("clash check done")
    if len(sys.argv) > 1:
        scene = trimesh.Scene()
        for name, group, m, colour, est in items:
            m = m.copy()
            c = trimesh.visual.color.hex_to_rgba(colour)
            if est:
                c[3] = 150
            m.visual = trimesh.visual.ColorVisuals(m, face_colors=np.tile(c, (len(m.faces), 1)))
            scene.add_geometry(m, node_name=f"{group}|{name}|{'est' if est else 'real'}")
        scene.export(sys.argv[1])
        print("wrote", sys.argv[1])
