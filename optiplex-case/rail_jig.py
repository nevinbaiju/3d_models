"""Rail alignment jig for the timber frame: a narrow 10-inch strip that bolts across two rails.

The rails sleeve onto the round uprights, so before they're screwed down each one can still
turn a little on its upright and sit a little high or low. Bolting this strip across a pair of
rails (front pair from the front, back pair from the back) holds both faces flat in one plane,
at the same height. Use two: one near the top
and one near the bottom of the pair. Then drill the pilots and drive the rails' wood screws,
and take the jigs off.

v2 (2026-11-26): made for the rack as built, where the rail holes are 245.0-246.6 apart
(timber_frame.RAIL_HOLES_AS_BUILT), not the standard 236.5. The holes are slots side to side
covering 243-248.5, so the jig fits whatever the exact spacing came out; up and down they are
a close fit, which is what sets the rails' height and keeps their faces in one plane.

Strip: a flat plate, 258 wide, 28 tall, 3.5 thick. Two holes per side, 15.875 apart: either the lower two or the upper two
holes of any U. Prints face down, diagonally (258 is wider than the bed).
Screws: #6-32 x 1/2" or 5/8" into the rails' nut traps.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python rail_jig.py
"""
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

W, H, T = 258.0, 28.0, 3.5
SLOT_X0, SLOT_X1 = 243.0 / 2, 248.5 / 2   # slot centre travel, |x|
HOLE_PITCH = 22.225 - 6.35         # two neighbouring holes in a U
HOLE_D = 3.7                       # close fit on a #6-32 (3.5): no play to hide misalignment


def jig():
    body = cq.Workplane("XY").box(W, H, T, centered=(True, False, False))
    xc, L = (SLOT_X0 + SLOT_X1) / 2, SLOT_X1 - SLOT_X0
    holes = [(sx * xc, H / 2 + sy * HOLE_PITCH / 2) for sx in (-1, 1) for sy in (-1, 1)]
    return body.cut(cq.Workplane("XY").pushPoints(holes).slot2D(L + HOLE_D, HOLE_D)
                    .extrude(T + 1))


if __name__ == "__main__":
    j = jig()
    bb = j.val().BoundingBox()
    print(f"rail jig: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, "
          f"{j.val().Volume() / 1000:.1f} cm3, valid {j.val().isValid()}")
    j = j.rotate((0, 0, 0), (0, 0, 1), 45)      # diagonal on the bed
    cq.exporters.export(j, str(HERE / "final" / "rail_alignment_jig.stl"), tolerance=0.02,
                        angularTolerance=0.1)
