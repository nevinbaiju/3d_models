"""Low-material, full-scale mock of the KWS rack's four legs, for test-fitting the board.

Only the legs touch the board, so that's all this prints: each leg's exact cross-section
(taken from the rack STEP above the base shelf, the same outline mount_tray.py clears),
cut short and hollow. The table stands in for the shelf: put the mount tray down between
the legs exactly as it would sit on the shelf.

The legs are held at their true spacing by low ties that run just OUTSIDE the rack outline
(in front, behind, and beside the legs), so nothing can touch the tray or the board.
Pieces: 4 corners + 2 front/back bars + 2 side bars, joined with push-down dovetails.
Push each joint closed: the shoulders bottom out at the exact spacing.

Everything is laid out on one 256 x 256 plate:  archive/rack_mock_plate.stl

Run:  ~/Documents/stl/shoe-rack/.venv/bin/python rack_mock.py
"""
from pathlib import Path

import cadquery as cq
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import rack_fit as rf

HERE = Path(__file__).resolve().parent

LEG_H = 45.0      # above the table: board top is ~16, rear I/O stacks reach ~30 above that
WALL = 1.2        # leg shell wall (3 lines at 0.4)
TIE_W = 12.0
TIE_T = 3.0       # ties and the solid bottom of each leg
FIT = 0.15        # dovetail clearance per side
DT_NECK, DT_HEAD, DT_LEN = 4.5, 7.0, 6.0

# rack outline: legs span x +-144, y 0..260 (front face y = 0)
X_OUT, Y_BACK = 144.0, 260.0
JX = 96.0          # front/back bar ends (rack x = +-JX)
JY = 50.0          # side bar ends (rack y = JY and Y_BACK - JY)


def dovetail(at, direction, female):
    """Dovetail at the joint point `at`; `direction` is the unit axis the male points along."""
    ux, uy = direction
    vx, vy = -uy, ux
    if female:
        c = FIT
        pts = [(-1.0, -(DT_NECK / 2 + c)), (0, -(DT_NECK / 2 + c)),
               (DT_LEN + 2 * c, -(DT_HEAD / 2 + c)), (DT_LEN + 2 * c, DT_HEAD / 2 + c),
               (0, DT_NECK / 2 + c), (-1.0, DT_NECK / 2 + c)]
    else:
        pts = [(-0.01, -DT_NECK / 2), (0, -DT_NECK / 2), (DT_LEN, -DT_HEAD / 2),
               (DT_LEN, DT_HEAD / 2), (0, DT_NECK / 2), (-0.01, DT_NECK / 2)]
    ax, ay = at
    return Polygon([(ax + u * ux + v * vx, ay + u * uy + v * vy) for u, v in pts])


def extrude(g, z0, h):
    out = None
    for poly in getattr(g, "geoms", [g]):
        if poly.area < 0.01:
            continue
        s = (cq.Workplane("XY").workplane(offset=z0).polyline(list(poly.exterior.coords)[:-1])
             .close().extrude(h))
        for ring in poly.interiors:
            s = s.cut(cq.Workplane("XY").workplane(offset=z0 - 1)
                      .polyline(list(ring.coords)[:-1]).close().extrude(h + 2))
        out = s if out is None else out.union(s)
    return out


def front_left_corner(leg):
    """Leg + an L of tie stubs outside it, with female dovetails for the bars."""
    front = box(-X_OUT - TIE_W, -TIE_W, -JX, 0)
    side = box(-X_OUT - TIE_W, -TIE_W, -X_OUT, JY)
    # fill the leg's chamfered outer corner so the stubs join it solidly
    foot = unary_union([front, side, leg, box(-X_OUT, 0, -X_OUT + 4, 4)])
    foot = foot.difference(dovetail((-JX, -TIE_W / 2), (-1, 0), True))
    foot = foot.difference(dovetail((-X_OUT - TIE_W / 2, JY), (0, -1), True))
    body = extrude(foot, 0, TIE_T)
    shell = leg.difference(leg.buffer(-WALL, join_style=2))
    return body.union(extrude(shell, TIE_T - 0.01, LEG_H - TIE_T + 0.01))


def bar(length):
    """Tie along +x from 0 to length, male dovetails on both ends."""
    g = unary_union([box(0, -TIE_W / 2, length, TIE_W / 2),
                     dovetail((0, 0), (-1, 0), False),
                     dovetail((length, 0), (1, 0), False)])
    return extrude(g, 0, TIE_T)


def corner_legs():
    parts = rf.load_parts()
    env = rf.envelope(parts, rf.SHELF_TOP, 300)
    legs = {}
    for g in env.geoms:
        x0, y0, _, _ = g.bounds
        key = ("L" if x0 < 0 else "R") + ("F" if y0 < 1 else "B")
        legs[key] = g.simplify(0.02)
    return legs


def build():
    legs = corner_legs()
    # every corner, brought into the front-left orientation (the rack is mirror-symmetric,
    # checked below), so all four print from one shape with its mirror copies
    mid_y = Y_BACK / 2
    to_fl = {"LF": lambda g: g,
             "RF": lambda g: affinity.scale(g, -1, 1, origin=(0, 0)),
             "LB": lambda g: affinity.scale(g, 1, -1, origin=(0, mid_y)),
             "RB": lambda g: affinity.scale(g, -1, -1, origin=(0, mid_y))}
    ref = legs["LF"]
    for k, f in to_fl.items():
        d = f(legs[k]).symmetric_difference(ref).area
        print(f"leg {k}: differs from front-left by {d:.2f} mm2")
    fl = front_left_corner(ref)
    corners = {"LF": fl, "RF": fl.mirror("YZ"), "LB": fl.mirror("XZ", (0, mid_y, 0)),
               "RB": fl.mirror("YZ").mirror("XZ", (0, mid_y, 0))}
    fb_len = 2 * JX
    side_len = Y_BACK - 2 * JY
    return corners, bar(fb_len), bar(side_len), legs


def assembled(corners, fb, side):
    """Pieces in rack position, for checking."""
    out = list(corners.values())
    out.append(fb.translate((-JX, -TIE_W / 2, 0)))
    out.append(fb.translate((-JX, Y_BACK + TIE_W / 2, 0)))
    for sx in (-1, 1):
        out.append(side.rotate((0, 0, 0), (0, 0, 1), 90)
                   .translate((sx * (X_OUT + TIE_W / 2), JY, 0)))
    return out


def plate(corners, fb, side):
    """All eight pieces laid out on a 256 bed."""
    out = []
    gap = 6.0
    # corners in a 2 x 2 grid: each one's bounding box shifted into its slot
    for i, k in enumerate(("LF", "RF", "LB", "RB")):
        bb = corners[k].val().BoundingBox()
        sx, sy = 3.0 + (i % 2) * (bb.xlen + gap), 3.0 + (i // 2) * (bb.ylen + gap)
        out.append(corners[k].translate((sx - bb.xmin, sy - bb.ymin, 0)))
    y = 3.0 + 2 * (bb.ylen + gap) + TIE_W / 2
    for b in (fb, fb, side, side):
        bb = b.val().BoundingBox()
        out.append(b.translate((3.0 - bb.xmin, y, 0)))
        y += TIE_W + gap
    return out


def compound(pieces):
    return cq.Workplane("XY").add(cq.Compound.makeCompound([p.val() for p in pieces]))


if __name__ == "__main__":
    corners, fb, side, legs = build()

    # checks in rack position: pieces don't collide, legs match the rack, nothing
    # reaches into the space the tray and board use
    rack = assembled(corners, fb, side)
    vols = sum(p.val().Volume() for p in rack)
    union = rack[0]
    for p in rack[1:]:
        union = union.union(p)
    print(f"pieces overlap by {vols - union.val().Volume():.2f} mm3 (should be 0)")
    inner = box(-111.1, 8.0, 111.1, 252.0).union(box(-129, 34, 129, 226))
    tie_xy = unary_union([box(-JX, -TIE_W, JX, 0), box(-JX, Y_BACK, JX, Y_BACK + TIE_W),
                          box(-X_OUT - TIE_W, JY, -X_OUT, Y_BACK - JY),
                          box(X_OUT, JY, X_OUT + TIE_W, Y_BACK - JY)])
    print(f"ties inside the rack outline: {tie_xy.intersection(inner).area:.2f} mm2 (should be 0)")
    print(f"mock legs vs rack legs: {unary_union(list(legs.values())).symmetric_difference(rf.envelope(rf.load_parts(), rf.SHELF_TOP, 300)).area:.2f} mm2")

    pl = compound(plate(corners, fb, side))
    bb = pl.val().BoundingBox()
    v = sum(p.val().Volume() for p in rack) / 1000
    print(f"plate: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, {v:.1f} cm3 "
          f"(~{v * 1.24:.0f} g PLA solid)")
    cq.exporters.export(pl, str(HERE / "archive" / "rack_mock_plate.stl"), tolerance=0.02,
                        angularTolerance=0.1)
    cq.exporters.export(compound(rack), str(HERE / "archive" / "rack_mock_assembled_check.stl"),
                        tolerance=0.05, angularTolerance=0.2)
    print("saved archive/rack_mock_plate.stl")
