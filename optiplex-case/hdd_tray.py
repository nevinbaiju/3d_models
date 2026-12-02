"""1U tray for two 3.5 in hard drives, lying flat side by side (row U3, top of the board block).

Drives (SFF-8301): 101.6 W x 147 L x 26.1 H, 6-32 UNC tapped holes in the bottom, 95.25 apart
across the drive. The drives' own holes are threaded, so the screws go up through the tray floor
straight into them: 6-32 x 1/4" drive screws, no inserts needed.

Rack coordinates: x across (centred), y front to back (0 = front face of the rails), z up
(0 = bottom of the 1U part, 0.375 above the U boundary).

  - Front plate 259 x 43.7 x 5, bolted to the front rails like the other 1U parts: four #6-32
    slots on the 6.35 / 38.1 holes covering the as-built 243-248.5 spacing. Vent slots in front
    of each drive.
  - Drive fronts stop against the plate, SATA connectors face the back. No back lip, so the
    cables plug straight in.
  - Floor 3 thick, raised 3 off the bottom of the part, so the screw heads underneath stay
    inside the 1U and can't touch whatever is below.
  - Three walls (two sides + one between the drives), 6 thick, run the full length and down to
    the bottom of the part. They are the gussets: full plate height at the front, sloping to
    16 over the floor at the back, so the floor is braced to the plate in three places.
    A 45 deg fillet under the floor along the plate adds more.
  - Outer width 223.2 (+-111.6), inside the rail bars (+-115.35).

Prints face down (front plate on the bed), already turned diagonally (259 is wider than 256).
Screw the drives to the tray first, then bolt the tray in.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B hdd_tray.py
"""
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

# drive
D_W, D_L, D_H = 101.6, 147.0, 26.1
HOLE_SPAN = 95.25                  # bottom holes across the drive
HOLE_ROWS = (41.28, 117.48)       # ESTIMATE (SFF-8301 A7, A7+A13 from the front end): MEASURE before printing
CLEAR = 0.5                        # each side of each drive
SCREW_HOLE = 3.8                   # 6-32 clearance
SCREW_SLOT = 2.0                   # extra length front to back, for tolerance

# front plate (same mounting as the patch panel and switch tray)
W, H, T = 259.0, 43.7, 5.0
SLOT_X0, SLOT_X1 = 243.0 / 2, 248.5 / 2
RAIL_Z = (6.35, 38.1)
U = 44.45
BOTTOM_GAP = (U - H) / 2
SLOT_D = 3.8
FLANGE_IN = 115.35

# tray
FLOOR_Z, FLOOR_T = 3.0, 3.0
WALL_T = 6.0                       # v2: was 4, thicker per user
WALL_BACK_H = 16.0                 # wall height over the floor at the back (v2: was 10)
FILLET = 15.0
VENT_W, VENT_H, VENT_PITCH = 4.0, 26.0, 8.0

BAY = D_W + 2 * CLEAR
OUTER = 2 * BAY + 3 * WALL_T
DEPTH = T + D_L                    # floor ends at the drives' back face
BAY_X = (-(WALL_T + BAY) / 2, (WALL_T + BAY) / 2)   # drive centrelines


def tray(rows=HOLE_ROWS):
    plate = cq.Workplane("XY").box(W, T, H, centered=(True, False, False))
    floor = (cq.Workplane("XY").box(OUTER, DEPTH, FLOOR_T, centered=(True, False, False))
             .translate((0, 0, FLOOR_Z)))
    top = FLOOR_Z + FLOOR_T
    prof = [(0, 0), (DEPTH, 0), (DEPTH, top + WALL_BACK_H), (T, H), (0, H)]
    body = plate.union(floor)
    for x0 in (-OUTER / 2, -WALL_T / 2, OUTER / 2 - WALL_T):
        body = body.union(cq.Workplane("YZ").workplane(offset=x0).polyline(prof).close()
                          .extrude(WALL_T))
    fil = (cq.Workplane("YZ").polyline([(T, 0), (T + FILLET, FLOOR_Z), (T, FLOOR_Z)]).close()
           .extrude(OUTER / 2, both=True))
    body = body.union(fil)
    # vents in the plate in front of each drive
    n = int((BAY - 12) // VENT_PITCH)
    pts = [(bx + (i - (n - 1) / 2) * VENT_PITCH, top + 4 + VENT_H / 2)
           for bx in BAY_X for i in range(n)]
    body = body.cut(cq.Workplane("XZ").workplane(offset=1).pushPoints(pts)
                    .rect(VENT_W, VENT_H).extrude(-(T + 2)))
    # drive screw holes, front-to-back slots
    if rows:
        hp = [(bx + s * HOLE_SPAN / 2, T + r) for bx in BAY_X for s in (-1, 1) for r in rows]
        sl = (cq.Workplane("XY").workplane(offset=FLOOR_Z - 1).pushPoints(hp)
              .slot2D(SCREW_SLOT + SCREW_HOLE, SCREW_HOLE, angle=90).extrude(FLOOR_T + 2))
        body = body.cut(sl)
    # rail slots
    xc, L = (SLOT_X0 + SLOT_X1) / 2, SLOT_X1 - SLOT_X0
    pts = [(sx * xc, z - BOTTOM_GAP) for sx in (-1, 1) for z in RAIL_Z]
    body = body.cut(cq.Workplane("XZ").workplane(offset=1).pushPoints(pts)
                    .slot2D(L + SLOT_D, SLOT_D).extrude(-(T + 2)))
    return body


if __name__ == "__main__":
    t = tray()
    bb = t.val().BoundingBox()
    print(f"hdd_tray: {bb.xlen:.1f} W x {bb.ylen:.1f} D x {bb.zlen:.1f} H mm, "
          f"{t.val().Volume() / 1000:.1f} cm3, valid {t.val().isValid()}, "
          f"solids {len(t.solids().vals())}, walls +-{OUTER / 2:.1f} (rail bars +-{FLANGE_IN})")
    if HOLE_ROWS is None:
        raise SystemExit("HOLE_ROWS not set: measure the drive first, no STL written")
    p = t.rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 0, 1), 45)
    pb = p.val().BoundingBox()
    p = p.translate((-pb.xmin, -pb.ymin, -pb.zmin))
    pb = p.val().BoundingBox()
    print(f"on the bed: {pb.xlen:.0f} x {pb.ylen:.0f} x {pb.zlen:.0f}")
    out = HERE / "trials" / "hdd_tray.stl"
    cq.exporters.export(p, str(out), tolerance=0.02, angularTolerance=0.1)
    print("wrote", out)
