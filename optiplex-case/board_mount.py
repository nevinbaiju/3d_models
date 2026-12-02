"""Board mount for the OptiPlex 7060 board in the timber rack (U1-U2), TRIAL v2.

v2 (2026-12-01, user): the mount bolts to the REAR rails; the front gets a separate patch plate
later (power switch etc.), so the front piece has no ear.

The plate RESTS ON the two bare bottom side-to-side dowels (axis z 15.3, top z 26.35), front and
back, so its weight goes straight into the wood; the long span is a simply supported beam with
22 mm deep ribs underneath (sag under the board ~0.2 mm).

  - Two pieces split across the rack at y 153 (the whole plate is 242 x 319, too big for the
    bed). The split walls bolt together with 4 x #6-32 x 1/2-5/8" bolts + nuts.
  - REAR piece: ear behind the rear rails, bolted to the three U1 holes per side (slots cover
    the as-built 243-248.5 spacing and +-1.5 up/down, so the plate sits on the dowel, not on
    the bolts). The ear is only a low bar (top z 38, under the board's rear I/O) plus a lobe
    behind each rail bar, so the I/O stays open. A web under each back corner of the board
    ties the plate to the ear over the bracket arms. Hook bar behind the back dowel.
  - FRONT piece: rests on the front dowel, 2 x #4 x 1/2" wood screws down into it.
  - Standoffs H1-H8 from motherboard_outline_v4.dxf, M3 heat-set insert holes as in the old
    tray. Board underside at z 39.5 (above every bracket), backplate (7.3) clears the plate.
    H9/H10 (M.2) stay loose pucks (trials/m2_pucks.stl).
  - Plate narrows to +-99 over the dowels to miss the bracket arms (|x| 100.5-130.5).

Print: both stand up with rack +y down: the front piece on its split wall, the rear piece on
its ear (turned 45 deg). Plate vertical, standoffs sideways with a teardrop underside, no
supports. Use a brim.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B board_mount.py
"""
import math
from pathlib import Path

import ezdxf
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

import timber_frame as tf

HERE = Path(__file__).resolve().parent
DXF = HERE / "motherboard_outline_v4.dxf"

# rack as built
DOWEL_TOP = tf.HZ + tf.DOWEL / 2          # 26.35
Y_FRONT_DOWEL, Y_BACK_DOWEL = tf.YF, tf.YB  # 15.3, 303.9
DEPTH = tf.DEPTH                          # 319.2, front rail face to back rail face
U1 = tf.RAIL_Z0                           # 39.0, bottom of U1
SHIFT = tf.SHIFT                          # board's DXF -> rack y offset

# plate
PLATE_T = 3.5
PLATE_Z = DOWEL_TOP                       # plate bottom sits on the dowels
TOP = PLATE_Z + PLATE_T
HALF_W = 121.0                            # main plate, |x|
TONGUE_W = 99.0                           # over the dowels, |x| (bracket arms start at 100.5)
Y_MAIN0, Y_MAIN1 = 50.0, 291.0            # full width between these (45 deg in from the front tongue)
Y_TONGUE0, Y_TONGUE1 = 28.0, 291.0        # tongue width here (clear of the arms)
Y_SPLIT = 153.0
SPLIT_T = 4.0
RIB_Z = 4.0                               # rib bottoms
RIB_T = 3.0
RIB_X = (-111.0, -74.0, -37.0, 0.0, 37.0, 74.0, 111.0)
JOINT_BOLTS_X = (-92.0, -55.0, 55.0, 92.0)
JOINT_BOLT_Z = 12.0
BOLT_D = 3.8
HEX_R = 8.0                               # lightening holes (circumradius), pointy along y
HEX_WEB = 4.0

# board
BOARD_Z = 39.5                            # board underside
STANDOFF_D = 9.0
INSERT_HOLE, INSERT_DEPTH = 4.0, 7.0      # M3 heat-set insert
POSTS = [f"H{i}" for i in range(1, 9)]

# rear ear (U1 holes on the back of the rear rails)
EAR_T = 4.0
REAR_EAR_T = EAR_T
EAR_X = 129.5
EAR_Z0, EAR_Z1 = 4.0, U1 + tf.U - 0.375
BAR_TOP = 38.0                            # under the board (top 41.1), so the rear I/O is open
RAIL_OPEN_X = 115.35                      # rail bars' inner edge, |x|
RAIL_CLEAR = 0.5
LOBE_X0 = 115.5                          # lobes only behind the rail bars (opening +-115.35)
# web under each back corner of the board: plate -> ear, over the bracket arm (top 30.6),
# under the board's I/O pins (board underside 39.5)
WEB_X0, WEB_Y0 = TONGUE_W, 285.0
WEB_Z1 = 35.0
WEB_ARM_Z = 31.5                          # bottom of the web over the arm
SLOT_X0, SLOT_X1 = 243.0 / 2, 248.5 / 2
SLOT_D, SLOT_PLAY_Z = 3.8, 1.5
RAIL_HOLES = (6.35, 22.225, 38.1)

# rear hook
HOOK_Y0 = Y_BACK_DOWEL + tf.DOWEL / 2 + 0.25   # just behind the back dowel
HOOK_T = 4.0
HOOK_Z0 = 4.0

# wood screws (#4 x 1/2" flat head) into the dowels
WS_D, WS_HEAD = 3.3, 6.1
WS_X = (-60.0, 60.0)


def holes_rack():
    msp = ezdxf.readfile(DXF).modelspace()
    out = {}
    for i, e in enumerate(msp.query('CIRCLE[layer=="holes"]'), 1):
        X, Y = e.dxf.center.x, e.dxf.center.y
        out[f"H{i}"] = (Y - 122.0, 251.5 - X + SHIFT)
    return out


def board_outline_rack():
    msp = ezdxf.readfile(DXF).modelspace()
    pl = [e for e in msp if e.dxftype() == "LWPOLYLINE"][0]
    return Polygon([(Y - 122.0, 251.5 - X + SHIFT) for X, Y, *_ in pl.get_points()])


# --- mesh helpers -------------------------------------------------------------------------
def prism_xy(poly, z0, z1):
    return trimesh.creation.extrude_polygon(poly, z1 - z0).apply_translation((0, 0, z0))


def prism_yz(poly, x0, x1):
    """poly in (y, z), extruded along x."""
    m = trimesh.creation.extrude_polygon(poly, x1 - x0)
    m.apply_transform(np.array([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
    return m


def prism_xz(poly, y0, y1):
    """poly in (x, z), extruded along y."""
    m = trimesh.creation.extrude_polygon(poly, y1 - y0)
    m.apply_transform(np.array([[1, 0, 0, 0], [0, 0, -1, y1], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
    return m


def cyl(r, p0, p1, sections=40):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    return trimesh.creation.cylinder(radius=r, segment=[p0, p1], sections=sections)


def union(ms):
    return trimesh.boolean.union(ms, engine="manifold")


def diff(a, bs):
    return trimesh.boolean.difference([a] + list(bs), engine="manifold")


def teardrop(cx, cy, r, apex_dir):
    """Circle with a 45 deg point toward apex_dir (+1 = +y, -1 = -y): prints sideways."""
    c = Point(cx, cy).buffer(r, 48)
    tip = (cx, cy + apex_dir * r * math.sqrt(2))
    return Polygon(list(c.exterior.coords) + [tip]).convex_hull


def hexagon(cx, cy, r):
    return Polygon([(cx + r * math.sin(math.radians(a)), cy + r * math.cos(math.radians(a)))
                    for a in range(0, 360, 60)])


# --- the plate (both halves) --------------------------------------------------------------
def plate_outline():
    return Polygon([(-TONGUE_W, 0), (TONGUE_W, 0), (TONGUE_W, Y_TONGUE0), (HALF_W, Y_MAIN0),
                    (HALF_W, Y_MAIN1), (TONGUE_W, Y_TONGUE1), (TONGUE_W, HOOK_Y0),
                    (-TONGUE_W, HOOK_Y0), (-TONGUE_W, Y_TONGUE1), (-HALF_W, Y_MAIN1),
                    (-HALF_W, Y_MAIN0), (-TONGUE_W, Y_TONGUE0)])


def plate_2d(y0, y1, posts):
    outline = plate_outline().intersection(box(-200, y0, 200, y1))
    keep = [Point(p).buffer(STANDOFF_D / 2 + 4, 32) for p in posts.values()]
    keep += [box(x - RIB_T / 2 - 1, -1, x + RIB_T / 2 + 1, 400) for x in RIB_X]
    keep += [box(-200, Y_SPLIT - SPLIT_T - 3, 200, Y_SPLIT + SPLIT_T + 3)]
    keep += [Point(x, y).buffer(WS_HEAD / 2 + 3) for x in WS_X for y in (Y_FRONT_DOWEL, Y_BACK_DOWEL)]
    keep = unary_union(keep)
    inner = outline.buffer(-6)
    pitch_x = (HEX_R * math.sqrt(3) + HEX_WEB)
    pitch_y = pitch_x * math.sqrt(3) / 2
    holes = []
    for j in range(int(400 / pitch_y)):
        for i in range(-20, 21):
            cx = i * pitch_x + (pitch_x / 2 if j % 2 else 0)
            cy = j * pitch_y
            h = hexagon(cx, cy, HEX_R)
            if inner.contains(h) and not h.intersects(keep):
                holes.append(h)
    return outline.difference(unary_union(holes))


def rib_profile(y0, y1, z0, chamfer_start, chamfer_end):
    """(y, z) profile of a rib under the plate: 45 deg ends so it prints standing up."""
    d = PLATE_Z - z0
    pts = [(y0, PLATE_Z + 0.5)]
    pts += [(y0, PLATE_Z), (y0 + d, z0)] if chamfer_start else [(y0, z0)]
    pts += [(y1 - d, z0), (y1, PLATE_Z)] if chamfer_end else [(y1, z0)]
    pts += [(y1, PLATE_Z + 0.5)]
    return Polygon(pts)


def rib_extent(x, y0, y1):
    """Where the plate is at least 2 mm wider than the rib at x, between y0 and y1."""
    w = abs(x) + RIB_T / 2 + 2
    o = plate_outline()
    ys = [y for y in np.arange(y0, y1 + 0.01, 0.5)
          if o.contains(box(-w, y - 0.01, w, y + 0.01))]
    return min(ys), max(ys)


def half(front, posts):
    y0, y1 = (0.0, Y_SPLIT) if front else (Y_SPLIT, HOOK_Y0)
    parts = [prism_xy(plate_2d(y0, y1, posts), PLATE_Z, TOP)]
    # ribs: stop short of the dowel (y 26.35 / 292.85) with a 45 deg end
    for x in RIB_X:
        if front:
            a, _ = rib_extent(x, Y_TONGUE0, Y_SPLIT)
            prof = rib_profile(max(a, Y_TONGUE0), Y_SPLIT - SPLIT_T, RIB_Z, True, False)
        else:
            _, b = rib_extent(x, Y_SPLIT, Y_TONGUE1)
            prof = rib_profile(Y_SPLIT + SPLIT_T, min(b, Y_TONGUE1), RIB_Z, False, True)
        parts.append(prism_yz(prof, x - RIB_T / 2, x + RIB_T / 2))
    # split wall
    ys = (Y_SPLIT - SPLIT_T, Y_SPLIT) if front else (Y_SPLIT, Y_SPLIT + SPLIT_T)
    parts.append(prism_xy(box(-HALF_W, ys[0], HALF_W, ys[1]), RIB_Z, TOP))
    # standoffs, teardrop toward the bed
    apex = 1                                   # both print with rack +y down
    for name, (x, y) in posts.items():
        if (y < Y_SPLIT) == front:
            parts.append(prism_xy(teardrop(x, y, STANDOFF_D / 2, apex), TOP - 0.5, BOARD_Z))
    if not front:
        ear = box(-EAR_X, EAR_Z0, EAR_X, BAR_TOP)
        ear = ear.union(box(-EAR_X, BAR_TOP - 1, -LOBE_X0, EAR_Z1))
        ear = ear.union(box(LOBE_X0, BAR_TOP - 1, EAR_X, EAR_Z1))
        parts.append(prism_xz(ear, DEPTH, DEPTH + EAR_T))
        parts.append(prism_xy(box(-TONGUE_W, HOOK_Y0, TONGUE_W, HOOK_Y0 + HOOK_T), HOOK_Z0, TOP))
        parts.append(prism_xy(box(-TONGUE_W, HOOK_Y0 + HOOK_T - 0.5, TONGUE_W, DEPTH + 0.5),
                              PLATE_Z, TOP))
        # arm top reaches the plate top (29.85) from y ~297.5 back
        y_arm = Y_BACK_DOWEL - math.sqrt((tf.OD / 2) ** 2 - (TOP - tf.HZ) ** 2)
        web = Polygon([(WEB_Y0, TOP - 0.5), (y_arm - 1, TOP - 0.5), (y_arm + 1, WEB_ARM_Z),
                       (DEPTH + 0.5, WEB_ARM_Z), (DEPTH + 0.5, WEB_Z1), (WEB_Y0, WEB_Z1)])
        # v3: the web must not run under the rail bars (|x| > 115.35, y 309.2-319.2) or the
        # piece can't be lowered into the built rack. Inside the rail opening it runs on to the
        # ear; outside it stops 0.5 in front of the rail bar, with a 45 deg end so it prints.
        x_in = RAIL_OPEN_X - RAIL_CLEAR
        y_stop = DEPTH - tf.FACE_T - RAIL_CLEAR
        for s_ in (-1, 1):
            x0, x1 = sorted((s_ * WEB_X0, s_ * x_in))
            parts.append(prism_yz(web, x0, x1))
            x0, x1 = sorted((s_ * (x_in - 0.5), s_ * HALF_W))
            outer = prism_yz(web, x0, x1)
            keep = Polygon([(s_ * (x_in - 1), 0), (s_ * (HALF_W + 1), 0),
                            (s_ * (HALF_W + 1), y_stop - (HALF_W + 1 - x_in)),
                            (s_ * x_in, y_stop), (s_ * (x_in - 1), y_stop)])
            parts.append(trimesh.boolean.intersection([outer, prism_xy(keep.buffer(0), 0, 60)],
                                                      engine="manifold"))
    body = union(parts)

    cuts = []
    for name, (x, y) in posts.items():
        if (y < Y_SPLIT) == front:
            cuts.append(cyl(INSERT_HOLE / 2, (x, y, BOARD_Z - INSERT_DEPTH), (x, y, BOARD_Z + 1)))
    for x in JOINT_BOLTS_X:
        cuts.append(cyl(BOLT_D / 2, (x, Y_SPLIT - SPLIT_T - 1, JOINT_BOLT_Z),
                        (x, Y_SPLIT + SPLIT_T + 1, JOINT_BOLT_Z)))
    yd = Y_FRONT_DOWEL if front else Y_BACK_DOWEL
    for x in WS_X:
        cuts.append(cyl(WS_D / 2, (x, yd, PLATE_Z - 1), (x, yd, TOP + 1)))
        cuts.append(trimesh.creation.cone(WS_HEAD / 2, WS_HEAD / 2, sections=40)
                    .apply_transform(np.array([[1, 0, 0, x], [0, 1, 0, yd], [0, 0, -1, TOP + 0.01],
                                               [0, 0, 0, 1.0]])))
    if not front:
        xc, L = (SLOT_X0 + SLOT_X1) / 2, SLOT_X1 - SLOT_X0
        for s in (-1, 1):
            for h in RAIL_HOLES:
                z = U1 + h
                sl = box(s * xc - L / 2, z - SLOT_PLAY_Z, s * xc + L / 2, z + SLOT_PLAY_Z)
                cuts.append(prism_xz(sl.buffer(SLOT_D / 2, 24), DEPTH - 1, DEPTH + EAR_T + 1))
    return diff(body, cuts)


def rack_parts():
    posts = {k: v for k, v in holes_rack().items() if k in POSTS}
    return {"board_mount_front": half(True, posts), "board_mount_rear": half(False, posts)}


def for_print(m, front):
    m = m.copy()
    # rack +y down: front piece stands on its split wall, rear piece on its ear
    m.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, (1, 0, 0)))
    if not front:
        m.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 4, (0, 0, 1)))
    m.apply_translation(-m.bounds[0])
    return m


if __name__ == "__main__":
    posts = holes_rack()
    for k, (x, y) in posts.items():
        print(f"{k}: x {x:7.2f}  y {y:6.2f}")
    parts = rack_parts()
    for name, m in parts.items():
        p = for_print(m, name.endswith("front"))
        print(f"{name}: rack bounds {np.round(m.bounds, 1).tolist()}, {m.volume / 1000:.1f} cm3, "
              f"watertight {m.is_watertight}, bodies {len(m.split())}, "
              f"on the bed {np.round(p.extents, 0).tolist()}")
        p.export(HERE / "trials" / f"{name}.stl")
