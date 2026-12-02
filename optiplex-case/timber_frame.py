"""10-inch timber frame for the 22 mm dowels: corner brackets and rails.

Rack coordinates as in rack_fit.py: x across (centred), y front to back (0 = front face of
the rails), z up (0 = bottom of the bottom brackets).

  - Depth: the front-to-back dowels were cut 261 (same as side to side), so the rails are 319.2
    face to face instead of the KWS 260. The board keeps its KWS place against the back rails
    (rear I/O 0.5 mm in front of them); the extra 59.2 is in front of it.
  - AS BUILT (2026-11-26): uprights at x = +-144.3 (side-to-side dowels 261), but the rails
    printed are the earlier version made for uprights at +-140.05. Each rail sits 4.25 further
    out than it was drawn, so the rail holes are 245.8 apart (slots 245.0-246.6), not the
    standard 236.5. Everything that bolts to the rails is made to RAIL_HOLES_AS_BUILT.
    y = 15.3 (front) and 303.9 (back).
    checks() tests the frame against the board outline (DXF) and the KWS legs (STEP).
  - 4 rails, 6U (266.7), each sleeved onto an upright between the top and bottom brackets.
    Mounting faces at y = 0 (front) and y = 319.2 (back). Inner edge at x = +-111.1 (the KWS
    222.2 opening). #6-32 holes at +-118.25 (standard 236.5) slotted out to +-119.05 (KWS),
    with hex nut traps behind (5/16" nuts). All four rails are the same part: the right-hand
    ones are a left one turned upside down, the back ones a front one turned round.
  - 8 corner brackets, all the same part. The upright drops into a 35 deep socket; the two
    horizontal dowels go into side sockets at the same height, beside the upright's socket,
    so the bracket stays small. The top four are the same part turned over.
  - Wood screws (#4 x 1/2" flat head, ~9 mm into the dowel; 2 mm pilot): 2 per dowel end at
    90 deg, offset along the dowel so they can't meet; 5 per rail into its upright. Drill a
    pilot through each hole into the dowel after it's seated, then drive the screw.

Nominal lengths (22.1 dowels): 4 uprights 336.7, 4 side-to-side 261.0, 4 front-to-back 261.0 (as cut).

Outputs:
  final/timber_corner_bracket.stl   8, as printed (flat side down)
  final/timber_rail_6u.stl          4, as printed (face down, diagonal on the bed)
  archive/timber_rail_test_1u.stl   1U slice of the rail (test, done)
Also writes the meshes and placements for the 3D view (argument: output json path).

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python timber_frame.py [viz.json]
"""
import json
import math
import sys
from pathlib import Path

import cadquery as cq
import numpy as np
from shapely.geometry import Point, box
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
TRIALS = HERE / "trials"
FINAL = HERE / "final"   # bracket and rail as printed and built
V = cq.Vector
S = cq.Solid

# dowel joints
DOWEL = 22.1
BORE = 22.6            # set from the fit test (dowel_test.py)
WALL = 4.0
OD = BORE + 2 * WALL   # 30.6
SOCKET = 35.0          # upright socket
ARM_SOCKET = 30.0      # side sockets
FLOOR = 4.0
GAP = 2.5              # wall between the upright's socket and the end of a side socket
ARM0 = BORE / 2 + GAP  # side dowel end, from the upright axis
ARM1 = ARM0 + ARM_SOCKET
HZ = OD / 2            # side socket axis above the bracket bottom
V_TOP = FLOOR + SOCKET
MOUTH = 1.0            # lead-in chamfer
FLAT = 1.2             # side sockets print as teardrops, top flattened this far above the bore
GUSSET, GUSSET_T = 38.0, 5.0

# wood screws
SCREW_D = 3.3          # #4 clearance (screw is ~2.8)
HEAD_D = 6.1           # #4 flat head is ~5.7
SINK = 0.5             # head sits this far under the surface

# layout (keeps the KWS internal dimensions)
OPEN_X = 111.1         # rail inner edge, |x|
HOLE_X, HOLE_X_KWS = 236.5 / 2, 238.1 / 2
XU = 129.0 + OD / 2    # upright axis, |x|, as built: side-to-side dowels 261
RAIL_XU = 129.0 + DOWEL / 2   # upright axis the printed rails were made for (holes 21.4 from it)
RAIL_SHIFT = XU - RAIL_XU     # so each rail sits 4.25 further out than designed
RAIL_HOLES_AS_BUILT = 2 * (XU - (RAIL_XU - (HOLE_X + HOLE_X_KWS) / 2))   # 245.8, slots +-0.8
YF = OD / 2
FB_CUT = 261.0         # front-to-back dowels as actually cut (KWS would be 201.8)
DEPTH = FB_CUT + 2 * (ARM0 + YF)   # front rail face to back rail face: 319.2 (KWS 260)
YB = DEPTH - YF
SHIFT = DEPTH - 262.0  # board 0.5 in front of the 10 mm back rails; extra depth is in front
U = 44.45
RAIL_U = 6
RAIL_L = RAIL_U * U
RAIL_Z0 = V_TOP
TOP = RAIL_Z0 + RAIL_L + V_TOP

# rails
FACE_T = 10.0          # rail depth as printed (KWS flange is 8; the board moves 2 mm forward)
PLATE_T = 4.0          # material in front of the nuts
CHANNEL = 10.0         # sleeve sides run this far behind the upright axis
HOLE_D = 3.8           # #6-32 clearance
NUT_AF = 8.1           # 5/16" hex nut + clearance
RAIL_HOLES = (6.35, 22.225, 38.1)
TAB_H = 30.0           # sleeve tabs round the upright: bottom, middle, top
RAIL_TABS = ((0.0, TAB_H), (RAIL_L / 2 - TAB_H / 2, RAIL_L / 2 + TAB_H / 2),
             (RAIL_L - TAB_H, RAIL_L))
RAIL_FRONT_SCREWS = (10.0, RAIL_L / 2, RAIL_L - 10.0)   # symmetric, so every rail is the same
RAIL_SIDE_SCREWS = (22.0, RAIL_L - 22.0)


def screw_cut(p, d, depth=WALL + 3.0):
    """Clearance hole + 90 deg countersink; p = centre of the head's top, d = into the part."""
    p, d = V(*p), V(*d).normalized()
    rc, rh = SCREW_D / 2, HEAD_D / 2
    return [S.makeCylinder(rh, 6.0, p - d * 6.0, d),
            S.makeCone(rh, rc, rh - rc, p, d),
            S.makeCylinder(rc, depth, p, d)]


def drop_pts(r, h, up=True):
    """Circle r with 45 deg tangents meeting a flat at distance h from the centre.
    up=True puts the point on top (a bore printed on its side), False underneath (an arm's
    outside, so it has a flat to sit on)."""
    hw = r * math.sqrt(2) - h
    a0 = 135 if up else -45
    pts = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))
           for a in np.linspace(a0, a0 + 270, 61)]
    s = 1 if up else -1
    return pts + [(s * hw, s * h), (-s * hw, s * h)]


def teardrop(r, origin, x_dir, normal, length, h=None, up=True):
    pl = cq.Plane(origin=origin, xDir=x_dir, normal=normal)
    pts = drop_pts(r, r + FLAT if h is None else h, up)
    return cq.Workplane(pl).polyline(pts).close().extrude(length).val()


def cut_all(body, cuts):
    for c in cuts:
        body = body.cut(c)
    return body.clean()


# screw positions in the bracket's own frame: (head point, direction)
BRACKET_SCREWS = [
    ((-(OD / 2 - SINK), 0, 17.0), (1, 0, 0)),             # upright, from outside
    ((0, -(OD / 2 - SINK), 31.0), (0, 1, 0)),             # upright, from the front
    ((ARM0 + 10, 0, SINK), (0, 0, 1)),                    # x dowel, from below
    ((ARM0 + 21, -(OD / 2 - SINK), HZ), (0, 1, 0)),       # x dowel, from the front
    ((0, ARM0 + 10, SINK), (0, 0, 1)),                    # y dowel, from below
    ((-(OD / 2 - SINK), ARM0 + 21, HZ), (1, 0, 0)),       # y dowel, from outside
]


def bracket():
    """Front-left bottom bracket: upright socket at the origin, arms along +x and +y."""
    body = S.makeCylinder(OD / 2, V_TOP, V(0, 0, 0), V(0, 0, 1))
    # arms: round on top, 45 deg keel underneath cut flat at z = 0, so they print flat
    body = body.fuse(teardrop(OD / 2, (0, 0, HZ), (0, 1, 0), (1, 0, 0), ARM1, OD / 2, up=False))
    body = body.fuse(teardrop(OD / 2, (0, 0, HZ), (-1, 0, 0), (0, 1, 0), ARM1, OD / 2, up=False))
    body = body.fuse(cq.Workplane("XY").polyline([(0, 0), (GUSSET, 0), (0, GUSSET)]).close()
                     .extrude(GUSSET_T).val())
    cuts = [S.makeCylinder(BORE / 2, SOCKET + 1, V(0, 0, FLOOR), V(0, 0, 1)),
            S.makeCone(BORE / 2, BORE / 2 + MOUTH, MOUTH, V(0, 0, V_TOP - MOUTH), V(0, 0, 1)),
            teardrop(BORE / 2, (ARM0, 0, HZ), (0, 1, 0), (1, 0, 0), ARM_SOCKET + 1),
            teardrop(BORE / 2, (0, ARM0, HZ), (-1, 0, 0), (0, 1, 0), ARM_SOCKET + 1),
            S.makeCone(BORE / 2, BORE / 2 + MOUTH, MOUTH, V(ARM1 - MOUTH, 0, HZ), V(1, 0, 0)),
            S.makeCone(BORE / 2, BORE / 2 + MOUTH, MOUTH, V(0, ARM1 - MOUTH, HZ), V(0, 1, 0))]
    for p, d in BRACKET_SCREWS:
        cuts += screw_cut(p, d)
    return cut_all(body, cuts)


def rail_profile():
    """Front-left rail bar seen from above, in rack coordinates."""
    return box(-(RAIL_XU - DOWEL / 2), 0, -OPEN_X, FACE_T)


def tab_profile():
    """Sleeve round the upright, joined to the bar; open at the back to slide on."""
    X = RAIL_XU
    c = Point(-X, YF)
    outer = unary_union([c.buffer(OD / 2, 32),
                         box(-X - OD / 2, YF, -X + OD / 2, YF + CHANNEL),
                         box(-X, 0, -(X - OD / 2) + 1, FACE_T)])
    inner = unary_union([c.buffer(BORE / 2, 32),
                         box(-X - BORE / 2, YF, -X + BORE / 2, YF + CHANNEL + 1)])
    return outer.difference(inner).intersection(box(-500, 0, 0, YF + CHANNEL))


def rail_screws(length, front, side):
    return ([((-RAIL_XU, SINK, z), (0, 1, 0)) for z in front]
            + [((-RAIL_XU - OD / 2 + SINK, YF, z), (1, 0, 0)) for z in side])


def extrude2d(g, z0, z1):
    return (cq.Workplane("XY").workplane(offset=z0).polyline(list(g.exterior.coords)[:-1])
            .close().extrude(z1 - z0).val())


def rail(length=RAIL_L, tabs=RAIL_TABS, front=RAIL_FRONT_SCREWS, side=RAIL_SIDE_SCREWS):
    """Front-left rail in rack coordinates, z from 0 to `length`."""
    body = extrude2d(rail_profile(), 0, length)
    for z0, z1 in tabs:
        body = body.fuse(extrude2d(tab_profile(), z0, z1))
    xc = -(HOLE_X + HOLE_X_KWS) / 2
    slot = HOLE_X_KWS - HOLE_X
    R = NUT_AF / math.sqrt(3)
    hexpts = []
    for a in range(0, 360, 60):
        x, y = R * math.cos(math.radians(a)), R * math.sin(math.radians(a))
        hexpts.append((x + math.copysign(slot / 2, x), y))
    cuts = []
    for n in range(round(length / U)):
        for off in RAIL_HOLES:
            z = n * U + off
            pl = cq.Plane(origin=(xc, -1, z), xDir=(1, 0, 0), normal=(0, 1, 0))
            cuts.append(cq.Workplane(pl).slot2D(slot + HOLE_D, HOLE_D).extrude(FACE_T + 2).val())
            pl = cq.Plane(origin=(xc, PLATE_T, z), xDir=(1, 0, 0), normal=(0, 1, 0))
            cuts.append(cq.Workplane(pl).polyline(hexpts).close().extrude(FACE_T).val())
    for p, d in rail_screws(length, front, side):
        cuts += screw_cut(p, d)
    return cut_all(body, cuts)


# ---- placement -------------------------------------------------------------------------

def mat(R=np.eye(3), t=(0, 0, 0)):
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = t
    return M


def rz(deg):
    c, s = round(math.cos(math.radians(deg))), round(math.sin(math.radians(deg)))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


FLIP = np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1]])   # 180 deg about the x=y diagonal


def placements():
    """(part, name, 4x4 matrix from the part's frame to rack coordinates)."""
    out = []
    corners = [("FL", -XU, YF, 0), ("FR", XU, YF, 90), ("BR", XU, YB, 180), ("BL", -XU, YB, 270)]
    for name, x, y, a in corners:
        out.append(("bracket", f"bracket {name} bottom", mat(rz(a), (x, y, 0))))
        out.append(("bracket", f"bracket {name} top", mat(rz(a) @ FLIP, (x, y, TOP))))
    z0, z1 = RAIL_Z0, RAIL_Z0 + RAIL_L
    d = RAIL_SHIFT
    out += [("rail", "rail FL", mat(np.eye(3), (-d, 0, z0))),
            ("rail", "rail FR", mat(np.diag([-1, 1, -1]), (d, 0, z1))),
            ("rail", "rail BL", mat(np.diag([1, -1, -1]), (-d, DEPTH, z1))),
            ("rail", "rail BR", mat(np.diag([-1, -1, 1]), (d, DEPTH, z0)))]
    return out


def dowels():
    """(name, start, end) of each dowel's axis."""
    out = []
    for x in (-XU, XU):
        for y in (YF, YB):
            out.append(("upright", (x, y, FLOOR), (x, y, TOP - FLOOR)))
    for z in (HZ, TOP - HZ):
        for y in (YF, YB):
            out.append(("side-to-side", (-XU + ARM0, y, z), (XU - ARM0, y, z)))
        for x in (-XU, XU):
            out.append(("front-to-back", (x, YF + ARM0, z), (x, YB - ARM0, z)))
    return out


def placed(shape, M):
    R, t = M[:3, :3], M[:3, 3]
    m = cq.Matrix([list(R[0]) + [t[0]], list(R[1]) + [t[1]], list(R[2]) + [t[2]]])
    return shape.transformGeometry(m)


def checks(parts):
    """Nothing collides, the dowels clear their sockets, the KWS keep-clear area is free."""
    solids = [placed(parts[p], M) for p, _, M in placements()]
    clash = sum(a.intersect(b).Volume() for i, a in enumerate(solids) for b in solids[i + 1:])
    print(f"printed parts overlap: {clash:.2f} mm3 (should be 0)")
    fused = cq.Compound.makeCompound(solids)
    hit = 0.0
    for _, a, b in dowels():
        a, b = V(*a), V(*b)
        cyl = S.makeCylinder(DOWEL / 2, (b - a).Length, a, b - a)
        hit += sum(cyl.intersect(p).Volume() for p in solids)
    print(f"dowels vs printed parts: {hit:.2f} mm3 (should be 0)")
    # above the brackets only the rails and uprights stand: check them against the real board
    # outline and against the space the KWS legs left clear
    import ezdxf
    from shapely import affinity
    from shapely.geometry import Polygon
    import rack_fit as rf
    pl = [e for e in ezdxf.readfile(HERE / "motherboard_outline_v4.dxf").modelspace()
          if e.dxftype() == "LWPOLYLINE"][0]
    board = affinity.translate(rf.dxf_to_rack(Polygon([(q[0], q[1]) for q in pl.get_points()])),
                               0, SHIFT)
    prof = affinity.translate(rail_profile().union(tab_profile()), -RAIL_SHIFT, 0)
    feet = [prof, affinity.scale(prof, -1, 1, origin=(0, 0)),
            affinity.scale(prof, 1, -1, origin=(0, DEPTH / 2)),
            affinity.scale(prof, -1, -1, origin=(0, DEPTH / 2))]
    feet += [Point(x, y).buffer(DOWEL / 2) for x in (-XU, XU) for y in (YF, YB)]
    frame = unary_union(feet)
    env = rf.envelope(rf.load_parts(), rf.SHELF_TOP, 300)
    # KWS legs with the back pair moved back to our depth
    env = unary_union([env.intersection(box(-200, -1, 200, 130)),
                       affinity.translate(env.intersection(box(-200, 130, 200, 261)), 0, SHIFT)])
    inside = box(-129, 0, 129, DEPTH).difference(env)     # KWS clear space between the legs
    print(f"frame vs board: {frame.intersection(board).area:.2f} mm2 (should be 0), "
          f"closest {frame.distance(board):.2f} mm (KWS: {env.distance(board):.2f})")
    print(f"frame inside the space the KWS left clear: {frame.intersection(inside).area:.2f} mm2 "
          f"(should be 0)")
    print(f"rail holes as built: {RAIL_HOLES_AS_BUILT - 0.8:.1f}-{RAIL_HOLES_AS_BUILT + 0.8:.1f} apart")
    print(f"rack: {2 * (XU + OD / 2):.1f} W x {DEPTH:.1f} D x {TOP:.1f} H mm (no feet)")
    cuts = {}
    for kind, a, b in dowels():
        cuts.setdefault(kind, []).append(math.dist(a, b))
    for k, v in cuts.items():
        print(f"  {len(v)} x {k:14s} {v[0]:.1f} mm")


def mesh(shape, tol=0.08):
    vs, ts = shape.tessellate(tol, 0.25)
    return {"v": [round(c, 2) for p in vs for c in (p.x, p.y, p.z)],
            "i": [i for t in ts for i in t]}


def for_print_rail(r):
    """Face down on the bed, turned 45 deg so 266.7 fits a 256 bed."""
    r = r.rotate(V(0, 0, 0), V(1, 0, 0), -90)       # rail front (y = 0) onto z = 0
    r = r.rotate(V(0, 0, 0), V(0, 0, 1), 45)
    bb = r.BoundingBox()
    return r.translate(V(-bb.xmin, -bb.ymin, -bb.zmin))


if __name__ == "__main__":
    parts = {"bracket": bracket(), "rail": rail()}
    for k, s in parts.items():
        bb = s.BoundingBox()
        print(f"{k}: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm, "
              f"{s.Volume() / 1000:.1f} cm3, valid {s.isValid()}")
    checks(parts)

    TRIALS.mkdir(exist_ok=True)
    cq.exporters.export(cq.Workplane().add(parts["bracket"]),
                        str(FINAL / "timber_corner_bracket.stl"), tolerance=0.02,
                        angularTolerance=0.1)
    pr = for_print_rail(parts["rail"])
    bb = pr.BoundingBox()
    print(f"rail on the bed: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.1f}")
    cq.exporters.export(cq.Workplane().add(pr), str(FINAL / "timber_rail_6u.stl"),
                        tolerance=0.02, angularTolerance=0.1)
    test = rail(U, tabs=((0.0, TAB_H),), front=(10.0,), side=(22.0,))
    t = test.rotate(V(0, 0, 0), V(1, 0, 0), -90)
    bb = t.BoundingBox()
    t = t.translate(V(-bb.xmin, -bb.ymin, -bb.zmin))
    print(f"rail test: {test.Volume() / 1000:.1f} cm3")
    cq.exporters.export(cq.Workplane().add(t), str(HERE / "archive" / "timber_rail_test_1u.stl"),
                        tolerance=0.02, angularTolerance=0.1)

    if len(sys.argv) > 1:
        viz = {
            "meshes": {k: mesh(s) for k, s in parts.items()},
            "screws": {"bracket": BRACKET_SCREWS,
                       "rail": rail_screws(RAIL_L, RAIL_FRONT_SCREWS, RAIL_SIDE_SCREWS)},
            "placements": [{"part": p, "name": n, "m": [round(float(c), 3) for c in M.flatten()]}
                           for p, n, M in placements()],
            "dowels": [{"kind": k, "a": a, "b": b, "r": DOWEL / 2} for k, a, b in dowels()],
            "dims": {"HOLES": RAIL_HOLES_AS_BUILT, "SHIFT": SHIFT, "XU": XU, "YF": YF, "YB": YB, "DEPTH": DEPTH, "TOP": TOP, "U": U,
                     "RAIL_Z0": RAIL_Z0, "OPEN_X": OPEN_X, "HZ": HZ, "V_TOP": V_TOP},
        }
        Path(sys.argv[1]).write_text(json.dumps(viz, separators=(",", ":")))
        print(f"wrote {sys.argv[1]}")
