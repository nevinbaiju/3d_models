"""Stand that holds six 22 mm dowels upright for spray priming.

3 x 2 grid of sockets on a flat base, 70 mm apart so the spray can reach all round each one.
Sockets are 22.8 for 22.1 dowels (0.35 a side) with a chamfered mouth, 30 deep. The ends
that sit in the sockets stay bare, which is fine: they go into the frame brackets anyway.
Four corner holes let the base be screwed to a scrap board if full-length dowels feel tippy.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python dowel_stand.py
"""
import math
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

DOWEL = 22.1
BORE = DOWEL + 0.7
WALL = 2.4
DEPTH = 30.0
CHAMFER = 1.5
PITCH = 70.0
COLS, ROWS = 3, 2
BASE_T = 3.0
MARGIN = 25.0
SCREW = 4.5          # #8 wood screw clearance
PAD = 36.0           # base pad under each socket
TAB = 16.0           # screw tab at each corner
BAR = 10.0


def stand():
    xs = [(i - (COLS - 1) / 2) * PITCH for i in range(COLS)]
    ys = [(j - (ROWS - 1) / 2) * PITCH for j in range(ROWS)]
    pts = [(x, y) for x in xs for y in ys]
    w = (COLS - 1) * PITCH + 2 * MARGIN + BORE
    h = (ROWS - 1) * PITCH + 2 * MARGIN + BORE
    od = BORE + 2 * WALL
    cx, cy = w / 2 - 10.0, h / 2 - 10.0
    corners = [(cx, cy), (-cx, cy), (cx, -cy), (-cx, -cy)]
    # open base: a pad under each socket, bars between neighbours, arms out to screw tabs
    body = cq.Workplane("XY").pushPoints(pts).circle(PAD / 2).extrude(BASE_T)
    body = body.union(cq.Workplane("XY").pushPoints(corners).circle(TAB / 2).extrude(BASE_T))
    links = [(p, q) for p in pts for q in pts if p < q and abs(p[0] - q[0]) + abs(p[1] - q[1]) <= PITCH + 0.1]
    links += [(c, min(pts, key=lambda q: (q[0] - c[0]) ** 2 + (q[1] - c[1]) ** 2)) for c in corners]
    for (x1, y1), (x2, y2) in links:
        ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
        L = math.hypot(x2 - x1, y2 - y1)
        body = body.union(cq.Workplane("XY").center((x1 + x2) / 2, (y1 + y2) / 2)
                          .slot2D(L + BAR, BAR, ang).extrude(BASE_T))
    body = body.union(cq.Workplane("XY").pushPoints(pts).circle(od / 2).extrude(DEPTH))
    # four low ribs per socket so it doesn't snap off the base
    for x, y in pts:
        for ang in (0, 90):
            rib = (cq.Workplane("XY").center(x, y).rect(od + 16, 3.0).extrude(12.0)
                   .rotate((x, y, 0), (x, y, 1), ang))
            body = body.union(rib)
    body = body.cut(cq.Workplane("XY").workplane(offset=BASE_T - 1.0).pushPoints(pts)
                    .circle(BORE / 2).extrude(DEPTH))
    cones = [cq.Solid.makeCone(BORE / 2, BORE / 2 + CHAMFER, CHAMFER,
                               pnt=cq.Vector(x, y, DEPTH - CHAMFER)) for x, y in pts]
    body = body.cut(cq.Workplane("XY").add(cq.Compound.makeCompound(cones)))
    body = body.cut(cq.Workplane("XY").pushPoints(corners)
                    .circle(SCREW / 2).extrude(BASE_T))
    return body


if __name__ == "__main__":
    s = stand()
    bb = s.val().BoundingBox()
    print(f"dowel_stand: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm, "
          f"{s.val().Volume() / 1000:.1f} cm3, solids {len(s.solids().vals())}")
    cq.exporters.export(s, str(HERE / "archive" / "dowel_paint_stand.stl"), tolerance=0.02,
                        angularTolerance=0.1)
