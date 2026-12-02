"""PSU box for the Dell PSU, hung on the BACK of the rear rails, TRIAL (estimated PSU size).

A ventilated (hex mesh) open-top box with a solid lift-off lid, like a food container. The PSU
lies flat with its long side across the rack. The face against the rails carries ears out to
+-129.5 with #6-32 slots covering the as-built 243-248.5 spacing on every rail hole the box
covers, starting at PSU_U (default U1 = the lowest three holes, as asked). The box hangs
behind the rack: its front wall is flat against the rails' back face.

Every number below marked ESTIMATE has to be measured before printing:
  - PSU_L x PSU_W x PSU_H (user's rough figures: 228.6 x 85 x 63; an older note says
    ~240 x 90 x 75). PSU_L decides if it fits between the rail bolts at all: the box's
    outer ends must stay inside ~118 so the bolt heads (121.5 slot end - 3.3 head) clear.
  - which end has the AC inlet, and where the DC cables leave the PSU -> END_OPEN / CABLE_OPEN.

Print: box open side up, lid top down, both turned 45 deg on the bed. No supports: the hex
holes in the walls are pointy at the top.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B psu_box.py
"""
import math
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import timber_frame as tf
import board_mount as bm
from board_mount import prism_xy, prism_xz, prism_yz, union, diff, hexagon

HERE = Path(__file__).resolve().parent

# PSU (ESTIMATE)
PSU_L, PSU_W, PSU_H = 228.6, 85.0, 63.0
CLEAR = 1.0
CLEAR_TOP = 4.0              # room for the lid's front lip over the PSU

# box
PSU_U = 1                     # lowest U the box covers (ESTIMATE: user said "lower three holes")
WALL, FLOOR, FRONT_T = 2.5, 2.5, 4.0
EAR_X = 129.5
SLOT_X0, SLOT_X1 = 243.0 / 2, 248.5 / 2
SLOT_D = 3.8
BOLT_HEAD_R = 3.3             # #6 pan head
HEX_R, HEX_WEB, HEX_MARGIN = 6.0, 2.4, 5.0
# openings in the end walls (y, z size, centred on the wall): AC inlet one end, cables the
# other (ESTIMATE: both ends open until we know which end is which)
END_OPEN = {-1: (60.0, 45.0), 1: (60.0, 45.0)}
# lid
LID_T, SKIRT, LID_CLEAR = 2.5, 8.0, 0.4

IN_X = PSU_L / 2 + CLEAR
OUT_X = IN_X + WALL
Y0 = tf.DEPTH + bm.REAR_EAR_T              # behind the board mount's rear ear lobes (shared bolts)
Y_IN0 = Y0 + FRONT_T
Y_IN1 = Y_IN0 + PSU_W + 2 * CLEAR
Y1 = Y_IN1 + WALL
Z0 = tf.RAIL_Z0 + (PSU_U - 1) * tf.U + 0.375
Z_IN = Z0 + FLOOR
Z1 = Z_IN + PSU_H + CLEAR_TOP                 # top of the walls (lid sits here)


def meshed(outline, margin_shape):
    """outline minus a hex grid, holes only inside margin_shape."""
    pitch_x = HEX_R * math.sqrt(3) + HEX_WEB
    pitch_y = pitch_x * math.sqrt(3) / 2
    minx, miny, maxx, maxy = outline.bounds
    holes = []
    for j in range(int((maxy - miny) / pitch_y) + 2):
        for i in range(int((maxx - minx) / pitch_x) + 2):
            cx = minx + i * pitch_x + (pitch_x / 2 if j % 2 else 0)
            cy = miny + j * pitch_y
            h = hexagon(cx, cy, HEX_R)
            if margin_shape.contains(h):
                holes.append(h)
    return outline.difference(unary_union(holes)) if holes else outline


def rail_holes_z():
    zs = []
    for u in range(PSU_U - 1, PSU_U + 2):
        for h in tf.RAIL_HOLES:
            z = tf.RAIL_Z0 + u * tf.U + h
            if Z0 + SLOT_D / 2 + 2 <= z <= Z1 - SLOT_D / 2 - 2:
                zs.append(z)
    return zs


def psu_box():
    parts = []
    # floor
    fl = box(-OUT_X, Y0, OUT_X, Y1)
    parts.append(prism_xy(meshed(fl, box(-IN_X + HEX_MARGIN, Y_IN0 + HEX_MARGIN,
                                         IN_X - HEX_MARGIN, Y_IN1 - HEX_MARGIN)), Z0, Z_IN))
    # front wall (against the rails) with the ears
    front = box(-EAR_X, Z0, EAR_X, Z1)
    zs = rail_holes_z()
    mesh_zone = box(-IN_X + HEX_MARGIN, Z_IN + HEX_MARGIN, IN_X - HEX_MARGIN, Z1 - HEX_MARGIN)
    parts.append(prism_xz(meshed(front, mesh_zone), Y0, Y_IN0))
    # back wall
    back = box(-OUT_X, Z0, OUT_X, Z1)
    parts.append(prism_xz(meshed(back, mesh_zone), Y_IN1, Y1))
    # end walls
    for s in (-1, 1):
        w, h = END_OPEN[s]
        yc, zc = (Y_IN0 + Y_IN1) / 2, (Z_IN + Z1) / 2
        opening = box(yc - w / 2, zc - h / 2, yc + w / 2, zc + h / 2)
        end = box(Y0, Z0, Y1, Z1)
        zone = box(Y_IN0 + HEX_MARGIN, Z_IN + HEX_MARGIN, Y_IN1 - HEX_MARGIN, Z1 - HEX_MARGIN)
        end = meshed(end, zone.difference(opening.buffer(HEX_WEB))).difference(opening)
        x0 = IN_X if s > 0 else -OUT_X
        parts.append(prism_yz(end, x0, x0 + WALL))
    body = union(parts)
    xc, L = (SLOT_X0 + SLOT_X1) / 2, SLOT_X1 - SLOT_X0
    cuts = [prism_xz(box(s * xc - L / 2, z, s * xc + L / 2, z + 0.01).buffer(SLOT_D / 2, 24),
                     Y0 - 1, Y_IN0 + 1) for s in (-1, 1) for z in zs]
    return diff(body, cuts), zs


def lid():
    ox, oy0, oy1 = OUT_X + LID_CLEAR, Y0 - 0.0, Y1 + LID_CLEAR
    top = prism_xy(box(-ox - WALL, Y0, ox + WALL, oy1 + WALL), Z1, Z1 + LID_T)
    # skirt round the back and the two ends (the front wall is the ears: lid stops flush)
    ring = box(-ox - WALL, Y_IN0, ox + WALL, oy1 + WALL).difference(box(-ox, Y0 - 1, ox, oy1))
    skirt = prism_xy(ring, Z1 - SKIRT, Z1)
    # front lip drops inside the front wall so the lid can't slide back
    lip = prism_xy(box(-IN_X + 1, Y_IN0 + LID_CLEAR, IN_X - 1, Y_IN0 + LID_CLEAR + 2),
                   Z1 - CLEAR_TOP + 1.5, Z1)
    return union([top, skirt, lip])


def rack_parts():
    b, _ = psu_box()
    return {"psu_box": b, "psu_lid": lid()}


if __name__ == "__main__":
    b, zs = psu_box()
    l = lid()
    print(f"PSU {PSU_L} x {PSU_W} x {PSU_H} (ESTIMATE), box outer x +-{OUT_X:.1f}, "
          f"y {Y0:.1f}-{Y1:.1f}, z {Z0:.1f}-{Z1 + LID_T:.1f}")
    print(f"rail holes used (z): {[round(z, 1) for z in zs]}")
    print(f"bolt head clearance to the box end: {SLOT_X0 - BOLT_HEAD_R - OUT_X:.2f} mm")
    for name, m, flip in (("psu_box", b, False), ("psu_lid", l, True)):
        p = m.copy()
        if flip:
            p.apply_transform(trimesh.transformations.rotation_matrix(math.pi, (1, 0, 0)))
        p.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 4, (0, 0, 1)))
        p.apply_translation(-p.bounds[0])
        print(f"{name}: {m.volume / 1000:.1f} cm3, watertight {m.is_watertight}, "
              f"bodies {len(m.split())}, on the bed {np.round(p.extents, 0).tolist()}")
        p.export(HERE / "trials" / f"{name}.stl")
