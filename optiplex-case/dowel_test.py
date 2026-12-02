"""Bore test for the 22.1 mm dowels, before printing the timber frame brackets.

Two rows of five bores, 22.2 to 23.0 mm, size engraved on the bar between them:
  - front row: rings standing up, like the brackets' upright sockets
  - back row: rings on their side with the teardrop roof, like the brackets' side sockets
Holes printed on their side come out a little different from upright ones, so check both.
Push a dowel end into each: pick the smallest one in each row that goes on by hand all the way
with no wobble (the screws do the holding, so snug is right). Set BORE in timber_frame.py to it,
or tell Claude both numbers if the rows disagree.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python dowel_test.py
"""
from pathlib import Path

import cadquery as cq

from timber_frame import drop_pts, FLAT

HERE = Path(__file__).resolve().parent
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BORES = [22.2, 22.4, 22.6, 22.8, 23.0]
WALL = 3.0
RING_H = 10.0
PITCH = 32.0
BAR_W, BAR_T = 12.0, 3.0


def test_bar():
    n = len(BORES)
    od = max(BORES) + 2 * WALL
    front_y = 0.0
    back_y = od / 2 + BAR_W - 2.0          # back rings start on the bar
    bar_y = od / 2 + BAR_W / 2 - 0.5
    body = (cq.Workplane("XY").center((n - 1) * PITCH / 2, bar_y)
            .rect((n - 1) * PITCH + od, BAR_W + 1.0).extrude(BAR_T))
    for i, d in enumerate(BORES):
        x = i * PITCH
        # upright ring
        body = body.union(cq.Workplane("XY").center(x, front_y).circle(d / 2 + WALL).extrude(RING_H))
        body = body.cut(cq.Workplane("XY").center(x, front_y).circle(d / 2).extrude(RING_H + 1))
        # ring on its side: flat keel underneath, teardrop bore
        r_out = d / 2 + WALL
        pl = cq.Plane(origin=(x, back_y, r_out), xDir=(-1, 0, 0), normal=(0, 1, 0))
        ring = cq.Workplane(pl).polyline(drop_pts(r_out, r_out, up=False)).close().extrude(RING_H)
        hole = (cq.Workplane(cq.Plane(origin=(x, back_y - 1, r_out), xDir=(-1, 0, 0),
                                      normal=(0, 1, 0)))
                .polyline(drop_pts(d / 2, d / 2 + FLAT)).close().extrude(RING_H + 2))
        body = body.union(ring).cut(hole)
        txt = (cq.Workplane("XY").workplane(offset=BAR_T - 0.6)
               .text(f"{d:.1f}", 5.0, 1.0, combine=False, fontPath=FONT, halign="center",
                     valign="center").translate((x, bar_y, 0)))
        body = body.cut(txt)
    return body


if __name__ == "__main__":
    b = test_bar()
    bb = b.val().BoundingBox()
    print(f"dowel_bore_test_22: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm, "
          f"{b.val().Volume() / 1000:.1f} cm3, solids {len(b.solids().vals())}")
    cq.exporters.export(b, str(HERE / "archive" / "dowel_bore_test_22.stl"), tolerance=0.01,
                        angularTolerance=0.1)
