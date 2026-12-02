"""1U mount for the ThinkCentre M720q Tiny router (row U4, under the switch tray in U5).

Based on the reference "Tiny-Rack-Mount-no-Keystone.stl" (reference/, from STL+files+pre+oriented.zip in
~/Downloads), kept as it is except where it meets our rack:

  - Reference: 254 x 44.45 x 190, front face down. Window 179.5 x 35 for the Tiny's front,
    side walls (inner faces 179.5 apart) with 21 mm floor ledges running back 190, a floor
    lip at the front. Its ears have M6 slots at +-119.06 (KWS 238.1) and are 4 mm thick.
  - Ours: the ears are cut off and replaced with 4 mm ears out to +-129.5 carrying #6-32
    slots (3.8 wide) that cover 243-248.5, like the patch panel and switch tray, three per
    side as in the reference (6.35 / 22.225 / 38.1 in the U). The walls (+-111.5 at most)
    clear the rail bars (+-115.35).
  - Trimmed to 43.7 tall like our other 1U parts (0.375 gap above and below), so it can't
    bind on the switch tray.

In the reference the floor is the +y side (pre-oriented file: z = depth, y = up/down).
Prints face down, already turned diagonally on the bed.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B thinkcentre_mount.py
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import Point, LineString

HERE = Path(__file__).resolve().parent
REF = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "reference" / "Tiny-Rack-Mount-no-Keystone.stl"

EAR_IN = 111.0            # new ear starts here, |x| (reference plate edge is 111.49)
EAR_OUT = 129.5
EAR_T = 4.0
H = 43.7
SLOT_X0, SLOT_X1 = 243.0 / 2, 248.5 / 2
SLOT_D = 3.8
HOLES_Y = (-15.875, 0.0, 15.875)   # around the U centre


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=(x1 - x0, y1 - y0, z1 - z0))
    b.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return b


def slot(xc, y, length, d, z0, z1):
    g = LineString([(xc - length / 2, y), (xc + length / 2, y)]).buffer(d / 2, 32)
    return trimesh.creation.extrude_polygon(g, z1 - z0).apply_translation((0, 0, z0))


def build(ref):
    m = ref
    # off with the old ears (everything outboard of the plate, in the 4 mm ear layer)
    for s in (-1, 1):
        x0, x1 = sorted((s * 111.45, s * 140))
        m = m.difference(box(x0, x1, -30, 30, -1, EAR_T + 0.05), engine="manifold")
    # new ears, overlapping the plate a little so they fuse
    for s in (-1, 1):
        x0, x1 = sorted((s * EAR_IN, s * EAR_OUT))
        m = m.union(box(x0, x1, -H / 2, H / 2, 0, EAR_T), engine="manifold")
    xc, L = (SLOT_X0 + SLOT_X1) / 2, SLOT_X1 - SLOT_X0
    for s in (-1, 1):
        for y in HOLES_Y:
            m = m.difference(slot(s * xc, y, L, SLOT_D, -1, EAR_T + 1), engine="manifold")
    # 43.7 tall like the other 1U parts
    m = m.intersection(box(-200, 200, -H / 2, H / 2, -1, 400), engine="manifold")
    return m


if __name__ == "__main__":
    ref = trimesh.load(REF)
    m = build(ref)
    print(f"reference: {np.round(ref.extents, 2)}, {ref.volume / 1000:.1f} cm3")
    print(f"thinkcentre_mount: {np.round(m.extents, 2)}, {m.volume / 1000:.1f} cm3, "
          f"watertight {m.is_watertight}, bodies {len(m.split())}")
    # diagonal on the bed, front face down
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 4, (0, 0, 1)))
    m.apply_translation(-m.bounds[0])
    print(f"on the bed: {np.round(m.extents, 0)}")
    out = HERE / "trials" / "thinkcentre_mount.stl"
    m.export(out)
    print("wrote", out)
