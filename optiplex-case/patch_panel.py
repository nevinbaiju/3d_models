"""1U keystone patch panel for the timber rack as built (row U6, above the GS108E in U5).

Keystone openings are exactly the test coupon's "T" cell, the only one the couplers fit
(test print 2026-11-15): 14.8 W x 16.3 H straight through a 6.0 plate. The coupler goes in
from the back with its face flush with the panel front and is held with hot glue at the back.
To set it flush, lay the panel face-down on a flat table, push the coupler down until its
face touches the table, then glue.

Panel: 259 W x 43.7 H x 6.0, flat against the front face of the rails (rack y = 0).
The rails as built have their holes 245.0-246.6 apart (timber_frame.RAIL_HOLES_AS_BUILT), not
the standard 236.5. Four #6-32 slots, on the outer two holes of the U (6.35 and 38.1 above
the U boundary), run sideways to cover 243-248.5 like the alignment jig. Every opening stays
inside the rail bars (|x| < 115.35) so the coupler bodies (32 deep, ~26 behind the plate)
pass between them.

Openings line up with the switch ports so the patch cables drop straight. Set SWITCH_* from
measurements; the switch is assumed centred side to side in the rack, ports facing front.
Openings are numbered 1-8 left to right as seen from the front, like the switch ports.

The openings are 12 mm deep in total: the 6 mm plate plus a 6 mm lip behind it, walls round
every keystone to hot-glue to.
The openings run straight through plate and lip, 14.8 W x 16.4 H, no step.

Prints face down, lip up, already turned diagonally on the bed (259 is wider than 256).

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B patch_panel.py
"""
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

# panel
W, H, T = 259.0, 43.7, 6.0
U = 44.45
BOTTOM_GAP = (U - H) / 2                # panel bottom sits 0.375 above the U boundary
SLOT_X0, SLOT_X1 = 243.0 / 2, 248.5 / 2   # slot centre travel, |x| (as-built holes 245.0-246.6)
RAIL_Z = (6.35, 38.1)                  # above the U boundary: the outer two of the three
SLOT_D = 3.8                           # #6-32 clearance
FLANGE_IN = 115.35                     # inner edge of the rail bars as built, |x|

# keystone opening ("T" cell)
HOLE_W, HOLE_H = 14.8, 16.4            # picked from keystone_fit_test 2026-11-26; straight through
MIN_WEB = 2.0                          # thinnest wall allowed between two openings

# lip behind the openings: walls to hot-glue the keystones to
LIP_D = 12.0 - T                        # 12 mm total including the 6 mm plate
LIP_WALL = 1.6
LIP_IN_H = HOLE_H                      # same as the opening: straight through, no step

# switch (GS108E): MEASURE and fill in; None = not measured yet
SWITCH_W = 158.0         # case width (measured 2026-11-26)
PORT1_FROM_LEFT = 22.0   # left case edge to port 1 centre
PORT1_TO_8 = 127.0       # port 1 centre to port 8 centre
N = 8


def port_x():
    """Rack x of each opening centre, left to right from the front."""
    if None in (SWITCH_W, PORT1_FROM_LEFT, PORT1_TO_8):
        raise SystemExit("switch measurements missing: set SWITCH_W, PORT1_FROM_LEFT, PORT1_TO_8")
    pitch = PORT1_TO_8 / (N - 1)
    x0 = -SWITCH_W / 2 + PORT1_FROM_LEFT
    xs = [x0 + i * pitch for i in range(N)]
    if pitch < HOLE_W + MIN_WEB:
        raise SystemExit(f"port pitch {pitch:.2f} leaves under {MIN_WEB} mm between openings")
    if max(abs(x) for x in xs) + HOLE_W / 2 > FLANGE_IN - 1:
        raise SystemExit("an opening would sit over the rack flange")
    return xs


def panel(xs):
    p = cq.Workplane("XY").box(W, H, T, centered=(True, False, False))
    # one block behind all the openings; neighbouring lips share a wall
    x0 = min(xs) - HOLE_W / 2 - LIP_WALL
    x1 = max(xs) + HOLE_W / 2 + LIP_WALL
    lip_h = LIP_IN_H + 2 * LIP_WALL
    p = p.union(cq.Workplane("XY").workplane(offset=T).center((x0 + x1) / 2, H / 2)
                .rect(x1 - x0, lip_h).extrude(LIP_D))
    p = p.cut(cq.Workplane("XY").workplane(offset=T).pushPoints([(x, H / 2) for x in xs])
              .rect(HOLE_W, LIP_IN_H).extrude(LIP_D + 1))
    # openings: centred in the panel height
    p = p.cut(cq.Workplane("XY").pushPoints([(x, H / 2) for x in xs])
              .rect(HOLE_W, HOLE_H).extrude(T + 1).translate((0, 0, -0.5)))
    # ear slots, measured from the panel bottom
    xc, L = (SLOT_X0 + SLOT_X1) / 2, SLOT_X1 - SLOT_X0
    pts = [(sx * xc, z - BOTTOM_GAP) for sx in (-1, 1) for z in RAIL_Z]
    p = p.cut(cq.Workplane("XY").pushPoints(pts).slot2D(L + SLOT_D, SLOT_D)
              .extrude(T + 1).translate((0, 0, -0.5)))
    return p


if __name__ == "__main__":
    xs = port_x()
    pitch = xs[1] - xs[0]
    print("opening centres (rack x):", ", ".join(f"{x:.2f}" for x in xs))
    print(f"pitch {pitch:.2f}, web between openings {pitch - HOLE_W:.2f}")
    p = panel(xs)
    bb = p.val().BoundingBox()
    print(f"patch_panel: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, "
          f"{p.val().Volume() / 1000:.1f} cm3")
    out = HERE / "trials" / "patch_panel.stl"
    p = p.rotate((0, 0, 0), (0, 0, 1), 45)      # diagonal on the bed
    cq.exporters.export(p, str(out), tolerance=0.02, angularTolerance=0.1)
    print("wrote", out)
