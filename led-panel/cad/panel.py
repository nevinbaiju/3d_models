#!/usr/bin/env python3
"""LED fill-light panel for cooking videos: box (PETG) and one-piece diffuser (white PLA).

Ten aluminum channels (18 mm wide, 7.1 mm tall) lie side by side on the box floor,
each holding a 200 mm piece of 24 V strip (two 100 mm cut segments), LEDs facing
the diffuser. The floor has two large windows, so the backs of the channels are
in open air and can shed heat. The channels rest on the floor at their ends,
along the top and bottom edges, and on a centre bar.

There's a 12 mm wiring space at each end of the rows, for the short links that
zigzag the rows into one chain. The cable leaves through a slot in the right-hand
end wall and is held by a zip tie looped under a small bridge next to it.

A 1/4"-20 hex nut drops into a pocket in the centre bar from inside, before the
channels go in. The channels then trap it. A metal cold-shoe ball head screws
into it from the back.

The diffuser is a 0.6 mm sheet with a skirt that pushes into the box opening and
clicks into a groove in the two long walls.

Coordinates: x along the rows, y across the rows, z out of the panel (z = 0 is
the back face, which is the build-plate face of the box).
Writes print-ready STLs to ../stl.
Run with the shared venv: ~/Documents/stl/shoe-rack/.venv/bin/python -B panel.py
All dimensions are millimetres.
"""
from pathlib import Path

import cadquery as cq

OUT = Path(__file__).resolve().parent.parent / "stl"

# --- Parts (user, 2026-11-09) -------------------------------------------------
ROWS = 10            # channels / strip rows
STRIP_LEN = 200.0    # two 100 mm cut segments per row; cut the channels to this too
CH_W = 18.0          # channel outside width
CH_H = 7.1           # channel outside height
LED_TOP = 3.0        # LED face above the channel's outside bottom (estimate)
NUT_AF = 11.11       # 1/4"-20 hex nut across flats (7/16")
NUT_T = 5.56         # 1/4"-20 hex nut thickness (7/32")

# --- Layout ----------------------------------------------------------------------
WIRE = 12.0          # wiring space at each end of the rows
GAP = 20.0           # LED face to diffuser: about the 16.7 mm LED pitch, or more
WALL = 2.4
FLOOR = 8.0          # floor thickness; deep enough to take the nut
R_OUT = 4.0          # outer corner radius
CLR = 0.5            # spare room across the stack of channels (y)
END_CLR = 0.4        # spare room at each end of a channel (x)

INNER_X = STRIP_LEN + 2 * WIRE                 # 224
INNER_Y = ROWS * CH_W + CLR                    # 180.5
OUTER_X = INNER_X + 2 * WALL                   # 228.8
OUTER_Y = INNER_Y + 2 * WALL                   # 185.3
RIM = FLOOR + LED_TOP + GAP                    # box height to the rim, 31.0

# Floor windows (one each side of the centre bar), under the channels
WIN_X0, WIN_X1 = 12.0, 86.0                    # leaves 14 mm of seat at each channel end
WIN_Y = INNER_Y / 2 - 6.0                      # 6 mm ledge under the top and bottom channels

# Diffuser
SHEET = 0.6          # light-area thickness (3 layers at 0.2 mm)
SKIRT_T = 1.6
SKIRT_D = 5.0
FIT = 0.15           # skirt-to-wall gap per side (0.15 mm worked on the shoe rack)
GROOVE_Z = RIM - 2.5 # groove centre height in the long walls
GROOVE_DEPTH = 0.6
GROOVE_H = 1.4
BUMP = 0.4           # click bump on the skirt


def rbox(x, y, h, r, z0=0.0):
    """Rounded-corner box, centred in x/y, from z0 up by h."""
    return cq.Workplane("XY").workplane(offset=z0).rect(x, y).extrude(h).edges("|Z").fillet(r)


def box(x0, y0, z0, x1, y1, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def make_box():
    part = rbox(OUTER_X, OUTER_Y, RIM, R_OUT)
    part = part.cut(rbox(INNER_X, INNER_Y, RIM, R_OUT - WALL, z0=FLOOR))

    # Floor windows under the channels
    for s in (-1, 1):
        cx = s * (WIN_X0 + WIN_X1) / 2
        win = (cq.Workplane("XY").center(cx, 0).rect(WIN_X1 - WIN_X0, 2 * WIN_Y)
               .extrude(FLOOR).edges("|Z").fillet(3.0))
        part = part.cut(win)

    # Nut pocket (opens toward the channels) and the through hole for the ball-head screw
    pocket_d = NUT_T + 0.25
    part = part.cut(cq.Workplane("XY").workplane(offset=FLOOR - pocket_d)
                    .polygon(6, (NUT_AF + 0.3) / 0.8660254).extrude(pocket_d))
    part = part.cut(cq.Workplane("XY").circle(6.6 / 2).extrude(FLOOR))

    # End stops: short blocks just past each channel end, below the strip so wires pass over
    x_stop = STRIP_LEN / 2 + END_CLR
    for s in (-1, 1):
        for y in (-60.0, 0.0, 60.0):
            x0 = x_stop if s > 0 else -x_stop - 2.0
            part = part.union(box(x0, y - 5, FLOOR, x0 + 2.0, y + 5, FLOOR + 3.0))

    # Cable slot through the right-hand end wall, near the bottom row
    slot_y = -INNER_Y / 2 + 9.0
    part = part.cut(box(INNER_X / 2 - 1, slot_y - 3.5, FLOOR, OUTER_X / 2 + 1, slot_y + 3.5, FLOOR + 6.0))

    # Zip-tie bridge beside the slot: tunnel runs along y, the cable lies across it along x
    bx0, bx1 = INNER_X / 2 - 9.0, INNER_X / 2 - 3.0
    by = slot_y + 14.0
    bridge = box(bx0, by - 5, FLOOR, bx1, by + 5, FLOOR + 4.0)
    bridge = bridge.cut(box(bx0 - 1, by - 2.5, FLOOR, bx1 + 1, by + 2.5, FLOOR + 2.2))
    part = part.union(bridge)

    # Click grooves along the inside of the two long walls
    for s in (-1, 1):
        y0 = s * INNER_Y / 2
        g = box(-INNER_X / 2 + 3, min(y0, y0 + s * GROOVE_DEPTH), GROOVE_Z - GROOVE_H / 2,
                INNER_X / 2 - 3, max(y0, y0 + s * GROOVE_DEPTH), GROOVE_Z + GROOVE_H / 2)
        part = part.cut(g)
    return part


def make_diffuser():
    """Diffuser as printed: sheet on the plate (z = 0 is the outside face), skirt up."""
    sheet = rbox(OUTER_X, OUTER_Y, SHEET, R_OUT)
    sx, sy = INNER_X - 2 * FIT, INNER_Y - 2 * FIT
    r = R_OUT - WALL - FIT
    skirt = rbox(sx, sy, SKIRT_D, r, z0=SHEET).cut(
        rbox(sx - 2 * SKIRT_T, sy - 2 * SKIRT_T, SKIRT_D, max(r - SKIRT_T, 0.3), z0=SHEET))
    part = sheet.union(skirt)

    # Click bumps on the long sides: triangular, 45 deg below so they print without support
    z_bump = SHEET + (RIM - GROOVE_Z)          # groove height measured from the rim
    for s in (-1, 1):
        y_face = s * sy / 2
        for x in (-60.0, 60.0):
            prof = (cq.Workplane("YZ").workplane(offset=x - 15)
                    .polyline([(y_face - s * 0.01, z_bump - 0.6), (y_face + s * BUMP, z_bump + 0.0),
                               (y_face + s * BUMP, z_bump + 0.3), (y_face - s * 0.01, z_bump + 0.6)])
                    .close().extrude(30))
            part = part.union(prof)
    return part


def main():
    OUT.mkdir(exist_ok=True)
    for name, part in (("box", make_box()), ("diffuser", make_diffuser())):
        path = OUT / f"{name}.stl"
        cq.exporters.export(part, str(path), tolerance=0.02, angularTolerance=0.2)
        bb = part.val().BoundingBox()
        print(f"{path.name}: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, "
              f"{part.val().Volume() / 1000:.0f} cm3")


if __name__ == "__main__":
    main()
