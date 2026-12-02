"""Keystone fit strip for the patch panel: six openings, each the panel's full 12 mm depth
(6 mm plate + 6 mm lip, straight through like the panel), so the fit matches the real thing.

Widths 14.8 / 15.0 / 15.2 across, heights 16.4 (front row) and 16.8 (back row). The size is
engraved beside each opening as W-H. Pick the one a keystone slides through by hand without
forcing, and the panel gets that size.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B keystone_fit_test.py
"""
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

WIDTHS = (14.8, 15.0, 15.2)
HEIGHTS = (16.4, 16.8)
DEPTH = 12.0
WALL = 1.6
PITCH_X, PITCH_Y = 24.0, 32.0
BASE_T = 1.2


def strip():
    body = None
    for j, h in enumerate(HEIGHTS):
        for i, w in enumerate(WIDTHS):
            x, y = i * PITCH_X, j * PITCH_Y
            cell = (cq.Workplane("XY").center(x, y).rect(w + 2 * WALL, h + 2 * WALL).extrude(DEPTH)
                    .cut(cq.Workplane("XY").center(x, y).rect(w, h).extrude(DEPTH + 1)
                         .translate((0, 0, -0.5))))
            # label tab under each cell, joined to it
            tab = cq.Workplane("XY").center(x, y - h / 2 - WALL - 4).rect(w + 2 * WALL, 8).extrude(BASE_T + 0.6)
            txt = (cq.Workplane("XY").workplane(offset=BASE_T + 0.6 - 0.5)
                   .text(f"{w:.1f}-{h:.1f}", 3.2, 1.0, combine=False, fontPath=FONT,
                         halign="center", valign="center").translate((x, y - h / 2 - WALL - 4, 0)))
            cell = cell.union(tab).cut(txt)
            body = cell if body is None else body.union(cell)
    # thin strips tie the cells together
    xs = (len(WIDTHS) - 1) * PITCH_X
    for j in range(len(HEIGHTS)):
        y = j * PITCH_Y - HEIGHTS[j] / 2 - WALL - 8 + 1
        body = body.union(cq.Workplane("XY").center(xs / 2, y).rect(xs + 10, 2).extrude(BASE_T))
    body = body.union(cq.Workplane("XY").center(-(WIDTHS[0] / 2 + WALL) + 0.8, PITCH_Y / 2 - 4)
                      .rect(1.6, PITCH_Y + 4).extrude(BASE_T))
    return body


if __name__ == "__main__":
    s = strip()
    bb = s.val().BoundingBox()
    print(f"keystone_fit_test: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm, "
          f"{s.val().Volume() / 1000:.1f} cm3, solids {len(s.solids().vals())}")
    cq.exporters.export(s, str(HERE / "trials" / "keystone_fit_test.stl"), tolerance=0.02,
                        angularTolerance=0.1)
