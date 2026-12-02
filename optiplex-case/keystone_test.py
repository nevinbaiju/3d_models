"""Test coupon for the keystone couplers: one opening per plate thickness.

Reading of the coupler (photos 2026-11-14): face 14.5 wide x 15 tall; the latch arm's hook
is a 4 mm arrowhead whose tip is 5 mm behind the face, so its flat catch face is ~9 mm back.
Behind that the body steps out (~15 mm from the face), which should stop it against the back of
the plate. The plate thickness is the gap between the hook's flat and that step: about 6 mm
from the photo, so the coupon sweeps 5.0-7.0. The jack goes in face first from behind.

Cells print front face down. The thickness is engraved on the back under each opening; the extra
cell marked "T" is 6.0 thick with a taller opening, in case the hook can't fold flat enough
to pass a 15.3 opening.

Run:  ~/Documents/stl/shoe-rack/.venv/bin/python keystone_test.py
"""
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

HOLE_W, HOLE_H = 14.8, 15.3      # face 14.5 x 15 + clearance
CELL_W = 24.0
FRAME = 3.0                      # full-thickness wall around each opening
STRIP_H = 10.0                   # thin label strip under the frames joins the cells
WEB_T = 2.0
HOLE_Y = STRIP_H + FRAME + 16.3 / 2   # opening centre above the coupon bottom
CELLS = [(5.0, HOLE_H, "5.0"), (5.5, HOLE_H, "5.5"), (6.0, HOLE_H, "6.0"),
         (6.5, HOLE_H, "6.5"), (7.0, HOLE_H, "7.0"), (6.0, 16.3, "T")]


def coupon():
    n = len(CELLS)
    body = cq.Workplane("XY").box(n * CELL_W, STRIP_H + 1.0, WEB_T, centered=False)
    for i, (t, hh, label) in enumerate(CELLS):
        x0 = i * CELL_W
        cx = x0 + CELL_W / 2
        cell = (cq.Workplane("XY").center(cx, HOLE_Y)
                .rect(HOLE_W + 2 * FRAME, 16.3 + 2 * FRAME).extrude(t))
        body = body.union(cell)
        body = body.cut(cq.Workplane("XY").center(cx, HOLE_Y).rect(HOLE_W, hh).extrude(t + 1))
        txt = (cq.Workplane("XY").workplane(offset=t - 0.6)
               .text(label, 5.0, 1.0, combine=False, fontPath=FONT, halign="center",
                     valign="center").translate((cx, STRIP_H / 2, WEB_T - t)))
        body = body.cut(txt)
    return body


if __name__ == "__main__":
    c = coupon()
    bb = c.val().BoundingBox()
    print(f"keystone_test: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.1f} mm, "
          f"{c.val().Volume() / 1000:.1f} cm3")
    cq.exporters.export(c, str(HERE / "archive" / "keystone_test.stl"), tolerance=0.02,
                        angularTolerance=0.1)
