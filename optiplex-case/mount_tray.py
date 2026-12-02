"""Board mounting tray + separate cooler backplate for the OptiPlex 7060 MT board.

mount_tray.stl      frame with a standoff at each board hole H1-H10 (positions from the DXF).
                    Each standoff has a hole for an M3 heat-set insert; only install inserts
                    where the board's hole lines up. No cooler posts: the cooler clamps to
                    the backplate instead, so the tray never has to match the cooler holes.
cooler_backplate_v2.stl  exact 75 x 75 square of insert bosses joined by a low frame. It sits
                    under the socket, held only by the cooler screws. Bosses are as tall as
                    Dell's chassis standoffs (7.3) and touch the board only in a 6.5 mm ring,
                    like the standoffs did; the frame stays clear of the board.
cooler_spacers.stl  four 1.1 mm washers for the top of the board, standing in for the part
                    of Dell's standoff that pokes through the board, so the cooler sits at
                    its stock height and presses the CPU as hard as it did in the case.

The tray sits on the KWS base shelf (see rack_fit.py for the placement). Corner blocks butt
against the four front/back flanges so the board lands 0.5 mm off each, and everything is
trimmed 0.5 mm clear of every rack part it passes when lowered in from above. The optional
shelf stoppers must not be installed.

m2_pucks.stl        two loose discs for the M.2 standoffs (H9, H10). The standoff screws through
                    the board and taps straight into the puck, so the SSD never depends on how
                    well the tray lines up. The tray has no posts at H9/H10.

Run:  ~/Documents/stl/shoe-rack/.venv/bin/python mount_tray.py [dxf] [tray] [pucks] [backplate]
"""
import math
import sys
from pathlib import Path

import cadquery as cq
import ezdxf

HERE = Path(__file__).resolve().parent
_dxf = [a for a in sys.argv[1:] if a.endswith(".dxf")]
DXF = Path(_dxf[0]) if _dxf else HERE / "motherboard_outline_v4.dxf"
BUILD = [a for a in sys.argv[1:] if not a.endswith(".dxf")] or ["tray", "pucks", "backplate"]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# heat-set insert, M3 x 5.7 (about 4.6 OD)
INSERT_HOLE = 4.0
INSERT_DEPTH = 7.0
INSERT_CHAMFER = 0.5

# tray
RIB_W = 8.0
RIB_T = 4.0          # frame thickness
STANDOFF_D = 8.0     # >= 1.6 mm wall around the insert
STANDOFF_H = 10.0    # above the frame: leaves 4 mm under a 6 mm backplate
PAD_D = 14.0         # wider foot where the standoff meets the frame
POSTS = [f"H{i}" for i in range(1, 9)]   # H9/H10 are the M.2 standoffs: separate pucks
TRAY_RIBS = [
    ("H1", "H3"), ("H3", "H4"), ("H4", "H9"), ("H9", "H10"), ("H10", "H8"), ("H8", "H7"),
    ("H7", "H6"), ("H6", "H5"), ("H5", "H2"), ("H2", "H1"),   # outer loop
    ("H2", "H9"), ("H3", "H6"), ("H2", "H3"),                 # cross braces
]
LABEL_DIR = {"H1": (1, 1), "H2": (1, -1), "H3": (-1, 1), "H4": (-1, 1), "H5": (-1, -1),
             "H6": (-1, -1), "H7": (-1, -1), "H8": (-1, 1), "H9": (1, -1), "H10": (-1, -1)}
LABEL_PAD = (14.0, 8.0)
LABEL_SIZE = 5.0
LABEL_T = 0.6

# fitting into the rack, in rack coordinates (see rack_fit.py)
RACK_CLEAR = 0.5     # gap to every rack part
CORNER_BLOCKS = [    # x0, x1, y0, y1: butt the front (y 8) and back (y 252) flanges
    (-127, -103, 8.5, 30), (103, 127, 8.5, 30), (-127, -103, 226, 251.5), (103, 127, 212, 251.5)]
# |x| <= 127 keeps the tray under 256 for the bed; leaves ~2 mm to the leg bodies at 129

# M.2 standoff pucks (H9, H10): float under the board, the standoff's thread taps the plastic
PUCK_D = 8.0
PUCK_T = 5.0
PUCK_PILOT = 2.5     # tap hole for an M3 thread in PLA/PETG (M2 would be 1.6)

# backplate. Dell's chassis standoff (measured): 6 OD x 7.3 body the board rests on, then a
# 4.3 OD x 2.7 pin through the board hole, so the cooler's feet sit 1.1 mm above the board.
COOLER = 75.0
BP_T = 7.3           # = Dell standoff body: a screw that fit the Dell standoff never pokes out
BP_BOSS_D = 10.0
BP_LIP_D = 6.5       # only this ring touches the board (Dell's 6 mm footprint + 0.5)
BP_LIP_T = 0.5
BP_FRAME_W = 8.0
BP_FRAME_T = 3.0     # frame top stays 4.3 mm below the board
SPACER_T = 1.1       # replaces the pin height above the board, under each cooler foot
SPACER_D = 7.0
SPACER_HOLE = 3.4    # M3 clearance


def read_holes(path):
    msp = ezdxf.readfile(path).modelspace()
    return {f"H{i}": (e.dxf.center.x, e.dxf.center.y)
            for i, e in enumerate(msp.query('CIRCLE[layer=="holes"]'), 1)}


def bar(p, q, w, t):
    (x1, y1), (x2, y2) = p, q
    ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
    return (cq.Workplane("XY").pushPoints([((x1 + x2) / 2, (y1 + y2) / 2)])
            .slot2D(math.dist(p, q) + w, w, ang).extrude(t))


def text(s, x, y, z, angle=0.0):
    return (cq.Workplane("XY").workplane(offset=z)
            .transformed(offset=(x, y, 0), rotate=(0, 0, angle))
            .text(s, LABEL_SIZE, LABEL_T, combine=False, fontPath=FONT,
                  halign="center", valign="center"))


def chamfers(pts, top):
    """Entry cones at the top of each insert hole."""
    r1, r2 = INSERT_HOLE / 2, INSERT_HOLE / 2 + INSERT_CHAMFER + 0.01
    cones = [cq.Solid.makeCone(r1, r2, INSERT_CHAMFER + 0.01,
                               pnt=cq.Vector(x, y, top - INSERT_CHAMFER)) for x, y in pts]
    return cq.Workplane("XY").add(cq.Compound.makeCompound(cones))


def insert_holes(body, pts, top):
    cut = (cq.Workplane("XY").workplane(offset=top - INSERT_DEPTH).pushPoints(pts)
           .circle(INSERT_HOLE / 2).extrude(INSERT_DEPTH + 1))
    body = body.cut(cut)
    return body.cut(chamfers(pts, top))


def tray(P):
    pts = list(P.values())
    body = cq.Workplane("XY").pushPoints(pts).circle(PAD_D / 2).extrude(RIB_T)
    for a, b in TRAY_RIBS:
        body = body.union(bar(P[a], P[b], RIB_W, RIB_T))
    w, h = LABEL_PAD
    for name, (x, y) in P.items():
        dx, dy = LABEL_DIR[name]
        cx, cy = x + dx * 10.5, y + dy * 8.5
        body = body.union(cq.Workplane("XY").center(cx, cy).rect(w, h).extrude(RIB_T))
        body = body.union(bar((x, y), (cx, cy), 6.0, RIB_T))
        body = body.union(text(name, cx, cy, RIB_T))
    (x1, y1), (x2, y2) = P["H2"], P["H5"]
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
    body = body.union(cq.Workplane("XY").center(mx, my).transformed(rotate=(0, 0, ang))
                      .rect(22.0, RIB_W + 2).extrude(RIB_T))
    body = body.union(text("I/O", mx, my, RIB_T, ang))
    top = RIB_T + STANDOFF_H
    post_pts = [P[k] for k in POSTS]
    posts = (cq.Workplane("XY").workplane(offset=RIB_T).pushPoints(post_pts)
             .circle(STANDOFF_D / 2).extrude(STANDOFF_H))
    body = body.union(posts)
    return insert_holes(body, post_pts, top), top


def shapely_solid(g, z0, h):
    out = None
    for poly in getattr(g, "geoms", [g]):
        if poly.area < 0.01:
            continue
        pts = list(poly.exterior.coords)[:-1]
        sol = cq.Workplane("XY").workplane(offset=z0).polyline(pts).close().extrude(h)
        out = sol if out is None else out.union(sol)
    return out


def fit_to_rack(body, top):
    """Add the corner blocks, then trim everything that would touch the rack."""
    from shapely.geometry import box
    import rack_fit as rf
    for x0, x1, y0, y1 in CORNER_BLOCKS:
        b = shapely_solid(rf.rack_to_dxf(box(x0, y0, x1, y1)), 0, RIB_T)
        body = body.union(b)
    parts = rf.load_parts()
    env = rf.envelope(parts, rf.SHELF_TOP, 300)
    keep_out = env.buffer(RACK_CLEAR, join_style=2).simplify(0.05)
    tray_zone = box(-160, -20, 160, 280)
    cutter = shapely_solid(rf.rack_to_dxf(keep_out.intersection(tray_zone)), -1, top + 2)
    before = body.val().Volume()
    body = body.cut(cutter)
    print(f"trimmed {before - body.val().Volume():.0f} mm3 where the tray met the rack")
    return body, parts


def pucks():
    """Two loose discs for the M.2 standoffs, printed flat, chamfered entry on top."""
    pts = [(-PUCK_D * 0.75, 0), (PUCK_D * 0.75, 0)]
    body = cq.Workplane("XY").pushPoints(pts).circle(PUCK_D / 2).extrude(PUCK_T)
    body = body.cut(cq.Workplane("XY").pushPoints(pts).circle(PUCK_PILOT / 2).extrude(PUCK_T))
    cones = [cq.Solid.makeCone(PUCK_PILOT / 2, PUCK_PILOT / 2 + 0.41, 0.41,
                               pnt=cq.Vector(x, y, PUCK_T - 0.4)) for x, y in pts]
    return body.cut(cq.Workplane("XY").add(cq.Compound.makeCompound(cones)))


def backplate():
    h = COOLER / 2
    pts = [(-h, -h), (h, -h), (h, h), (-h, h)]
    body = cq.Workplane("XY").pushPoints(pts).circle(BP_BOSS_D / 2).extrude(BP_T - BP_LIP_T)
    body = body.union(cq.Workplane("XY").workplane(offset=BP_T - BP_LIP_T).pushPoints(pts)
                      .circle(BP_LIP_D / 2).extrude(BP_LIP_T))
    for i in range(4):
        body = body.union(bar(pts[i], pts[(i + 1) % 4], BP_FRAME_W, BP_FRAME_T))
    # through holes: insert flush at the top, screw tip can pass out the bottom
    cut = cq.Workplane("XY").pushPoints(pts).circle(INSERT_HOLE / 2).extrude(BP_T)
    body = body.cut(cut)
    return body.cut(chamfers(pts, BP_T))


def spacers():
    """Four washers that go on top of the board under the cooler feet."""
    pts = [(x * 10.0, y * 10.0) for x in (0, 1) for y in (0, 1)]
    return (cq.Workplane("XY").pushPoints(pts).circle(SPACER_D / 2).circle(SPACER_HOLE / 2)
            .extrude(SPACER_T))


def report(name, part):
    s = part.val()
    bb = s.BoundingBox()
    print(f"{name}: solids {len(part.solids().vals())}, {s.Volume() / 1000:.1f} cm3, "
          f"{bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm")


if __name__ == "__main__":
    if "tray" in BUILD:
        P = read_holes(DXF)
        assert len(P) == 10, sorted(P)
        t, top = tray(P)
        t, parts = fit_to_rack(t, top)
        report("mount_tray", t)
        cq.exporters.export(t, str(HERE / "trials" / "mount_tray_v3.stl"), tolerance=0.02,
                            angularTolerance=0.1)
        print(f"board sits at {top:.1f} mm above the tray bottom")
    if "pucks" in BUILD:
        m = pucks()
        report("m2_pucks", m)
        cq.exporters.export(m, str(HERE / "trials" / "m2_pucks.stl"), tolerance=0.01,
                            angularTolerance=0.1)
    if "backplate" in BUILD:
        b = backplate()
        report("cooler_backplate", b)
        cq.exporters.export(b, str(HERE / "trials" / "cooler_backplate_v2.stl"),
                            tolerance=0.02, angularTolerance=0.1)
        w = spacers()
        report("cooler_spacers", w)
        cq.exporters.export(w, str(HERE / "trials" / "cooler_spacers.stl"), tolerance=0.01,
                            angularTolerance=0.1)
