"""Replacement shutter button + power lever for a Fujifilm X100-series camera.

Printed parts plus 3 steel pins (~0.8 mm wire):
  collar   - (+ collar_pin_marks, second AMS colour at the pin spots)
             power lever: sits on the grey ring, plug drops into the 10.5 mm
             recess, steel pins go down into the floor holes, tab points at OFF
  plunger  - flange (captive under the collar lip) + stem + tip into the 2 mm hole
  cap      - glued onto the stem top after the plunger is fed up through the
             collar from below (do this off the camera)
  retainer - fixed ring glued to the top plate; its lip holds the collar's
             flange down while the collar turns freely, tab swings in a window
  fitcheck - thin disc with all 6 holes to confirm the hole pattern first

z = 0 is the top of the grey ring. Angles are degrees CCW seen from above,
0 = tab direction. All dimensions in mm.
Usage: python -B fuji_shutter.py [out_dir] [--pip | --fitcheck | --bypass | --printed-pins | --jig]
  --pip   the current print-in-place units (pip_unit_G0.30/0.35.stl), plus each
          part on its own in pip_parts/
  out_dir defaults to the project folder (one level up from scripts/).
"""
import math
import sys
from pathlib import Path

import cadquery as cq

# ---- camera (measured) ----
RING_OD = 12.8          # grey power ring outer diameter
RING_ID = 10.5          # recess diameter inside the grey ring
RECESS = 1.8            # grey ring top -> floor (holes + centre hole are in the floor)
RING_ABOVE_PLATE = 1.8  # grey ring top above the camera top plate (first message)
CENTRE_HOLE_D = 2.0
HOLE_D = 1.0
HOLE_DEPTH = 2.0
TOUCH = 1.5             # floor -> switch first touched
FULL = 3.0              # floor -> full press
BOTTOM = 3.5            # floor -> where the plunger bottoms out

# Hole-to-hole spacing, clockwise from hole 1 (the hole next to the ON label).
# All six by caliper.
HOLE_CHORDS = [3.7, 2.7, 3.7, 3.7, 5.5, 5.9]
# Hole 1 sits this far clockwise of the OFF label (from the photo, switch at OFF).
HOLE1_FROM_TAB = 22.2
PIN_HOLES = [0, 2, 5]   # holes 1, 3, 6: where caliper and photo agree best

# ---- design ----
FIT = 0.10              # radial clearance on sliding fits
PIN_HOLE_D = 0.70       # pilot hole for 0.8 mm wire (heat-set, or press + CA)
# A 0.4 nozzle closes the 0.7 pilot holes, so each pin position is instead a
# solid full-height column printed in a second colour (AMS). The hot wire is
# pushed down through the coloured column.
PIN_MARK_D = 1.2
PIN_INTO_HOLE = 1.5     # how far each pin goes into the 2.0 mm floor holes
FLOOR_CLEAR = 0.3       # plug bottom / flange clearance above the floor
LIP_T = 0.8
FLANGE_T = 0.8
FLANGE_D = 6.0
STEM_D = 4.0
TIP_D = CENTRE_HOLE_D - 0.3
REST_GAP = 0.1          # tip clearance above the switch at rest
CAP_D = 8.0
CAP_ABOVE_COLLAR = 3.5  # cap top above collar top at rest
SOCKET_DEPTH = 0.9
TAB_REACH = 9.8         # tab tip radius; reaches ~1.9 past the retainer
ON_FROM_OFF = -36.4     # tab swing OFF -> ON (clockwise), from the photo
TAB_W = 2.6


# collar flange + retainer (45 deg cones so both print without supports)
FLANGE_EDGE_T = 0.4     # vertical edge of the collar flange above the grey ring
UPPER_D = 11.0          # collar body above the flange cone
RET_GAP = 0.2           # vertical play between collar cone and retainer lip
RET_FIT = 0.15          # radial clearance retainer bore -> collar flange
RET_WALL = 1.4
RET_LIP_ID = UPPER_D + 0.4
RET_TOP_ABOVE_CONE = 0.5
WINDOW_MARGIN = 8.0     # extra swing room past OFF and ON, degrees
GLUE_MOAT = 0.4         # rebate at the inner bottom edge for excess glue


def solve_hole_r(chords):
    """Radius at which the chord angles close to exactly 360 deg."""
    lo, hi = max(chords) / 2 + 1e-6, 20.0
    for _ in range(100):
        r = (lo + hi) / 2
        total = sum(2 * math.asin(c / (2 * r)) for c in chords)
        lo, hi = (r, hi) if total > 2 * math.pi else (lo, r)
    return r


HOLE_R = solve_hole_r(HOLE_CHORDS)


def hole_angles():
    a, out = -HOLE1_FROM_TAB, []
    for c in HOLE_CHORDS:
        out.append(a)
        a -= math.degrees(2 * math.asin(c / (2 * HOLE_R)))   # clockwise
    return out


# ---- derived stack ----
z_floor = -RECESS
z_tip_rest = z_floor - TOUCH + REST_GAP
z_tip_bottom = z_floor - BOTTOM
TRAVEL = z_tip_rest - z_tip_bottom
z_plug_bot = z_floor + FLOOR_CLEAR
COLLAR_TOP = z_plug_bot + LIP_T + FLANGE_T + TRAVEL
z_flange_top = COLLAR_TOP - LIP_T
z_flange_bot = z_flange_top - FLANGE_T
z_cap_bot = COLLAR_TOP + TRAVEL          # cap landing on the collar = hard stop
z_cap_top = COLLAR_TOP + CAP_ABOVE_COLLAR
CAP_T = z_cap_top - z_cap_bot
PLUG_D = RING_ID - 2 * FIT
POCKET_D = FLANGE_D + 0.4
PIN_LEN = COLLAR_TOP - z_plug_bot + FLOOR_CLEAR + PIN_INTO_HOLE

assert CAP_T >= SOCKET_DEPTH + 0.4, "cap too thin for the requested height"
assert HOLE_R - PIN_HOLE_D / 2 - POCKET_D / 2 >= 0.5, "pin hole too close to pocket"
assert PLUG_D / 2 - HOLE_R - PIN_HOLE_D / 2 >= 0.4, "pin hole too close to plug edge"


def cyl(d, z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).circle(d / 2).extrude(z1 - z0)


def at_angle(a, r):
    return r * math.cos(math.radians(a)), r * math.sin(math.radians(a))


def cone(r_bot, r_top, z0, z1):
    return cq.Workplane("XY").add(cq.Solid.makeCone(
        r_bot, r_top, z1 - z0, cq.Vector(0, 0, z0), cq.Vector(0, 0, 1)))


FL_R = RING_OD / 2
z_cone_top = FLANGE_EDGE_T + (FL_R - UPPER_D / 2)


def collar(marks=True):
    body = cyl(RING_OD, 0, FLANGE_EDGE_T)
    body = body.union(cone(FL_R, UPPER_D / 2, FLANGE_EDGE_T, z_cone_top))
    body = body.union(cyl(UPPER_D, z_cone_top - 0.01, COLLAR_TOP)).union(cyl(PLUG_D, z_plug_bot, 0))
    x0 = UPPER_D / 2 - 2.5                  # rounded root buried in the body
    body = body.union(cq.Workplane("XY").center((x0 + TAB_REACH) / 2, 0)
                      .slot2D(TAB_REACH - x0, TAB_W).extrude(COLLAR_TOP))
    body = body.edges(">Z").chamfer(0.3)
    body = body.cut(cyl(POCKET_D, z_plug_bot - 0.01, z_flange_top))
    body = body.cut(cyl(STEM_D + 2 * FIT + 0.1, z_flange_top - 0.01, COLLAR_TOP + 0.01))
    return body.cut(pin_marks()) if marks else body


# ---- alternative: pins printed as part of the collar (PETG) ----
# One tapered pin in each of the 6 holes (the camera has only 6). Shorter
# engagement than the wire version keeps the bending arm short.
PP_INTO_HOLE = 1.2       # pin depth into the 2.0 mm holes
PP_TAPER = 0.2           # diameter loss from hole entry to tip
PP_ENTRY_DS = [0.75, 0.85, 0.95]   # pin diameter at the hole entry; print all, keep the best fit


def collar_printed_pins(entry_d):
    body = collar(marks=False)
    z_entry = z_floor                     # top of the camera holes
    z_tip = z_floor - PP_INTO_HOLE
    slope = PP_TAPER / PP_INTO_HOLE       # diameter change per mm
    d_root = entry_d + slope * (z_plug_bot - z_entry)
    d_tip = entry_d - PP_TAPER
    for a in hole_angles():
        x, y = at_angle(a, HOLE_R)
        pin = cq.Workplane("XY").add(cq.Solid.makeCone(
            d_tip / 2, d_root / 2, z_plug_bot - z_tip + 0.01, cq.Vector(x, y, z_tip), cq.Vector(0, 0, 1)))
        body = body.union(pin)
    return body


def pin_jig():
    """Stand-in for the camera's grey ring: rim at z=0, 10.5 recess, floor at
    -RECESS with blind holes at pins 1/3/6. Wires stand in the holes, the
    single-colour collar (1.2 mm holes) drops over them, glue from the top.
    Wires end up protruding exactly as far as the real holes need."""
    base_t = 1.0
    z_bot = z_floor - PIN_INTO_HOLE - base_t
    j = cyl(16.0, z_bot, 0).cut(cyl(RING_ID, z_floor, 0.01))
    angles = hole_angles()
    for i in PIN_HOLES:
        x, y = at_angle(angles[i], HOLE_R)
        j = j.cut(cq.Workplane("XY").workplane(offset=z_floor - PIN_INTO_HOLE).center(x, y)
                  .circle((HOLE_D + 0.1) / 2).extrude(PIN_INTO_HOLE + 0.01))
    # notch on the rim pointing where the tab goes (OFF)
    return j.cut(cq.Workplane("XY").workplane(offset=-0.5).center(7.5, 0).rect(2.0, 1.2).extrude(0.6))


def pin_stress(entry_d, force_n):
    """Bending stress (MPa) at the hole entry for one pin carrying force_n,
    load taken at the middle of the engaged length."""
    arm = PP_INTO_HOLE / 2
    return force_n * arm / (math.pi * entry_d ** 3 / 32)


def pin_marks():
    """Second-colour columns at the pin positions; fill the holes in collar()."""
    angles = hole_angles()
    marks = None
    for i in PIN_HOLES:
        x, y = at_angle(angles[i], HOLE_R)
        col = (cq.Workplane("XY").workplane(offset=z_plug_bot).center(x, y)
               .circle(PIN_MARK_D / 2).extrude(COLLAR_TOP - z_plug_bot))
        marks = col if marks is None else marks.union(col)
    return marks


def plunger():
    p = cyl(FLANGE_D, z_flange_bot, z_flange_top)
    p = p.union(cyl(STEM_D, z_flange_top, z_cap_bot + SOCKET_DEPTH))
    p = p.union(cyl(TIP_D, z_tip_rest, z_flange_bot))
    return p.faces("<Z").chamfer(0.2)


def cap():
    c = cyl(CAP_D, z_cap_bot, z_cap_top)
    c = c.cut(cyl(STEM_D + 0.05, z_cap_bot - 0.01, z_cap_bot + SOCKET_DEPTH))
    return c.faces(">Z").edges().fillet(0.6)


def retainer():
    bore_r = FL_R + RET_FIT
    lip_r = RET_LIP_ID / 2
    z_bot = -RING_ABOVE_PLATE
    # lip underside = collar cone raised by RET_GAP
    z_at = lambda r: FLANGE_EDGE_T + RET_GAP + (FL_R - r)
    z_top = z_at(lip_r) + RET_TOP_ABOVE_CONE
    od = 2 * (bore_r + RET_WALL)
    r = cyl(od, z_bot, z_top).edges(">Z").chamfer(0.3)
    r = r.cut(cyl(2 * bore_r, z_bot - 0.01, z_at(bore_r) + 0.001))
    r = r.cut(cone(bore_r, lip_r, z_at(bore_r), z_at(lip_r)))
    r = r.cut(cyl(2 * lip_r, z_at(lip_r) - 0.01, z_top + 0.01))
    r = r.cut(cyl(2 * (bore_r + GLUE_MOAT), z_bot - 0.01, z_bot + GLUE_MOAT))
    # window for the tab: OFF (0) to ON, plus margin and the tab's half-width
    half = math.degrees(math.asin((TAB_W / 2 + 0.3) / lip_r)) + WINDOW_MARGIN
    a0, a1 = min(0, ON_FROM_OFF) - half, max(0, ON_FROM_OFF) + half
    pts = [(0, 0)] + [at_angle(a0 + (a1 - a0) * k / 12, 15) for k in range(13)]
    wedge = cq.Workplane("XY").workplane(offset=-0.2).polyline(pts).close().extrude(z_top + 1)
    return r.cut(wedge)


# ---- TEST ONLY: cap for a collar mounted upside down ----
# With the collar flipped, the stem top sits inside the 6.4 mm flange pocket
# (now facing up), so the 8 mm cap can't reach it. This slim cap drops into the
# pocket and stands proud of it. Not part of the intended assembly.
BYPASS_D = POCKET_D - 0.6       # 5.8 in the 6.4 pocket
BYPASS_H = 5.0
BYPASS_SOCKET = 1.2


def cap_bypass_test():
    c = cyl(BYPASS_D, 0, BYPASS_H)
    c = c.cut(cyl(STEM_D + 0.05, -0.01, BYPASS_SOCKET))
    return c.faces(">Z").edges().fillet(0.6)


def fitcheck():
    """1.2 mm disc that drops into the recess; all 6 holes, knob to lift it out,
    notch on the rim marks the tab (OFF) direction."""
    t = 1.2
    d = cyl(PLUG_D, 0, t).union(cyl(3.0, t, t + 3.0))
    for a in hole_angles():
        x, y = at_angle(a, HOLE_R)
        d = d.cut(cq.Workplane("XY").workplane(offset=-0.01).center(x, y)
                  .circle((HOLE_D + 0.1) / 2).extrude(t + 0.02))
    notch = cq.Workplane("XY").workplane(offset=-0.01).center(PLUG_D / 2, 0).rect(1.2, 1.0).extrude(t + 0.02)
    return d.cut(notch)


# ---- print-in-place unit: collar + retainer + plunger in one print ----
# Printed upside down (collar top on the bed). Every part starts on the bed or
# hangs off 45 deg slopes, so no supports and no break-off tabs: the parts are
# captive by shape and separated only by air gaps.
#   - bottom lip (45 deg funnel) under the plunger flange: lower hard stop, so
#     the plunger can't drop out and the cap is only a finger pad
#   - one-piece plunger, no cap: head PIP_HEAD_ABOVE above the lever at rest.
#     If that is more than the print drop, the head sticks out past the collar
#     when printed: the head goes on the bed and the collar + retainer need
#     build-plate-only supports (fuji_slice.py turns them on), and the head's
#     top edge stays square so the first support layer can't creep under it.
#   - flat plunger flange ("neck"), PIP_FLANGE_T thick
#   - overall plunger length fixed at PIP_TOTAL_LEN (tip end where the test
#     prints put it). The thick stem carries on below the flange as far as it
#     can go without reaching the floor at full press; only the rest is thin tip.
#   - second lever opposite the first, for the index finger
PIP_GAPS = [0.30, 0.35]   # air gap between moving parts; print both, keep the freer one
PIP_PRINT_GAP = 0.4       # plunger flange -> bottom-lip funnel, as printed
PIP_FUNNEL_HOLE_R = 2.4   # flange r 3.0 stops on the funnel at r 3.0
PIP_TABS = [0.0, 180.0]   # lever directions at OFF (0 = original lever)
PIP_HEAD_ABOVE = 6.7      # plunger top above the lever top at rest (1.7, then +5 mm again on 2026-11-30)
PIP_FLANGE_T = 1.0        # flat flange, user's spec (the glued version keeps FLANGE_T 0.8)
PIP_TOTAL_LEN = 15.5      # head top to tip end (7.0 tip below the flange in the tested print)
PIP_LIP_T = 0.6           # top lip over the flange (LIP_T 0.8 before): +0.2 travel, collar top unchanged
PIP_THICK_CLEAR = 0.2     # thick stem bottom above the floor at full press
PIP_TIP_FILLET = 0.3      # rounds the inside corner where the thin tip meets the thick stem
PIP_WINDOW_FLOOR = -0.8   # retainer base under the lever windows; bridges over the levers when printed

pz_stop = z_plug_bot + (FLANGE_D / 2 - PIP_FUNNEL_HOLE_R)   # flange bottom at full press
PIP_COLLAR_TOP = pz_stop + TRAVEL + PIP_FLANGE_T + LIP_T    # 3.0, as printed and tested
pz_flange_top = PIP_COLLAR_TOP - PIP_LIP_T                  # at rest, against the top lip
pz_flange_bot = pz_flange_top - PIP_FLANGE_T
PIP_TRAVEL = pz_flange_bot - pz_stop                        # rest -> flange on the funnel
PIP_PRINT_DROP = PIP_TRAVEL - PIP_PRINT_GAP                 # rest -> as-printed
pz_stem_top = PIP_COLLAR_TOP + PIP_HEAD_ABOVE              # at rest
PIP_BED_Z = pz_stem_top - PIP_PRINT_DROP                    # plunger top as printed = bed
PIP_NEEDS_SUPPORT = PIP_BED_Z > PIP_COLLAR_TOP + 1e-6        # head proud of the collar as printed
pz_tip_bot = pz_stem_top - PIP_TOTAL_LEN                    # at rest
pz_thick_bot = z_floor + PIP_THICK_CLEAR + PIP_TRAVEL       # at rest
PIP_TIP_LEN = pz_thick_bot - pz_tip_bot                     # thin part only
assert pz_thick_bot < pz_flange_bot and STEM_D / 2 + max(PIP_GAPS) <= PIP_FUNNEL_HOLE_R
PIP_PIN_LEN = PIP_COLLAR_TOP - z_plug_bot + FLOOR_CLEAR + PIN_INTO_HOLE


def pip_collar(g):
    pocket_r = FLANGE_D / 2 + g
    funnel_h = pocket_r - PIP_FUNNEL_HOLE_R
    top = PIP_COLLAR_TOP
    body = cyl(RING_OD, 0, FLANGE_EDGE_T)
    body = body.union(cone(FL_R, UPPER_D / 2, FLANGE_EDGE_T, z_cone_top))
    body = body.union(cyl(UPPER_D, z_cone_top - 0.01, top)).union(cyl(PLUG_D, z_plug_bot, 0))
    x0 = UPPER_D / 2 - 2.5
    for a in PIP_TABS:
        tab = (cq.Workplane("XY").center((x0 + TAB_REACH) / 2, 0)
               .slot2D(TAB_REACH - x0, TAB_W).extrude(top)
               .rotate((0, 0, 0), (0, 0, 1), a))
        body = body.union(tab)
    body = body.edges(">Z").chamfer(0.3)
    # funnel lip at the plug bottom, pocket, stem hole through the top lip
    body = body.cut(cyl(2 * PIP_FUNNEL_HOLE_R, z_plug_bot - 0.01, z_plug_bot + 0.01))
    body = body.cut(cone(PIP_FUNNEL_HOLE_R, pocket_r, z_plug_bot, z_plug_bot + funnel_h))
    body = body.cut(cyl(2 * pocket_r, z_plug_bot + funnel_h - 0.01, pz_flange_top))
    body = body.cut(cyl(STEM_D + 2 * g, pz_flange_top - 0.01, top + 0.01))
    for i in PIN_HOLES:
        x, y = at_angle(hole_angles()[i], HOLE_R)
        body = body.cut(cq.Workplane("XY").workplane(offset=z_plug_bot - 0.01).center(x, y)
                        .circle(PIN_MARK_D / 2).extrude(top - z_plug_bot + 0.02))
    return body


def pip_plunger(drop=0.0):
    """At rest when drop=0; drop=PIP_PRINT_DROP gives the as-printed position."""
    p = cyl(FLANGE_D, pz_flange_bot, pz_flange_top)
    p = p.union(cyl(STEM_D, pz_flange_top, pz_stem_top))
    p = p.union(cyl(STEM_D, pz_thick_bot, pz_flange_bot + 0.01))
    p = p.union(cyl(TIP_D, pz_tip_bot, pz_thick_bot + 0.01))
    p = p.faces("<Z").chamfer(0.2)
    p = p.edges(cq.selectors.NearestToPointSelector((TIP_D / 2, 0, pz_thick_bot))).fillet(PIP_TIP_FILLET)
    if not PIP_NEEDS_SUPPORT:
        p = p.faces(">Z").chamfer(0.2)
    return p.translate((0, 0, -drop))


def pip_retainer(g):
    bore_r = FL_R + g
    lip_r = UPPER_D / 2 + g
    z_bot = -RING_ABOVE_PLATE
    z_at = lambda r: FLANGE_EDGE_T + g + (FL_R - r)
    z_top = PIP_COLLAR_TOP                   # flush with the collar top: both start on the bed
    od = 2 * (bore_r + RET_WALL)
    r = cyl(od, z_bot, z_top).edges(">Z").chamfer(0.3)
    r = r.cut(cyl(2 * bore_r, z_bot - 0.01, z_at(bore_r) + 0.001))
    r = r.cut(cone(bore_r, lip_r, z_at(bore_r), z_at(lip_r)))
    r = r.cut(cyl(2 * lip_r, z_at(lip_r) - 0.01, z_top + 0.01))
    r = r.cut(cone(lip_r, lip_r + 0.31, z_top - 0.3, z_top + 0.01))   # opens the gap at the bed
    r = r.cut(cyl(2 * (bore_r + GLUE_MOAT), z_bot - 0.01, z_bot + GLUE_MOAT))
    half = math.degrees(math.asin((TAB_W / 2 + g) / lip_r)) + WINDOW_MARGIN
    for t in PIP_TABS:
        a0, a1 = t + min(0, ON_FROM_OFF) - half, t + max(0, ON_FROM_OFF) + half
        pts = [(0, 0)] + [at_angle(a0 + (a1 - a0) * k / 12, 15) for k in range(13)]
        r = r.cut(cq.Workplane("XY").workplane(offset=PIP_WINDOW_FLOOR).polyline(pts).close()
                  .extrude(z_top + 1 - PIP_WINDOW_FLOOR))
    return r


def pip_unit(g):
    """Collar + retainer + plunger as printed, in camera coordinates."""
    return (pip_collar(g).add(pip_retainer(g)).add(pip_plunger(PIP_PRINT_DROP)))


def flip_for_print(shape, top):
    """Upside down with the given camera-z on the bed (z = 0)."""
    return shape.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, top))


def report():
    print(f"hole circle r={HOLE_R:.2f}; holes at "
          + ", ".join(f"{a:.1f}" for a in hole_angles()) + " deg (0 = tab/OFF)")
    print(f"travel {TRAVEL:.2f} | collar top +{COLLAR_TOP:.2f} | cap top +{z_cap_top:.2f} above grey ring")
    print(f"tip rest {z_tip_rest - z_floor:+.2f} / bottom {z_tip_bottom - z_floor:+.2f} from floor "
          f"(touch {-TOUCH}, full {-FULL})")
    print(f"retainer OD {2 * (FL_R + RET_FIT + RET_WALL):.1f}, sits on top plate "
          f"{RING_ABOVE_PLATE} below grey ring top; collar top {COLLAR_TOP:.2f}")
    print(f"pin wire length {PIN_LEN:.1f} x {len(PIN_HOLES)} | cap {CAP_D} x {CAP_T:.2f}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = Path(args[0] if args else Path(__file__).resolve().parent.parent)
    out.mkdir(parents=True, exist_ok=True)
    report()
    parts = [("collar", collar), ("collar_pin_marks", pin_marks), ("plunger", plunger), ("cap", cap),
             ("retainer", retainer)]
    if "--fitcheck" in sys.argv:
        parts = [("fitcheck", fitcheck)]
    if "--printed-pins" in sys.argv:
        parts = [(f"collar_printed_pins_D{d:.2f}", lambda d=d: collar_printed_pins(d)) for d in PP_ENTRY_DS]
        for d in PP_ENTRY_DS:
            print(f"  D{d:.2f}: stress for 0.5 / 1 / 2 N on one pin = "
                  + " / ".join(f"{pin_stress(d, f):.0f}" for f in (0.5, 1, 2)) + " MPa")
    if "--jig" in sys.argv:
        parts = [("pin_jig", pin_jig)]
    if "--bypass" in sys.argv:
        parts = [("TEST_cap_bypass_reversed_collar", cap_bypass_test)]
    if "--pip" in sys.argv:
        print(f"PIP: collar top +{PIP_COLLAR_TOP:.2f} | plunger top +{pz_stem_top:.2f} above grey ring "
              f"({PIP_HEAD_ABOVE:.1f} above the lever at rest, {PIP_HEAD_ABOVE - PIP_TRAVEL:.1f} pressed) | "
              f"pin wire {PIP_PIN_LEN:.1f}")
        print(f"PIP plunger: travel {PIP_TRAVEL:.2f} | length {pz_stem_top - pz_tip_bot:.2f} | "
              f"thick stem {pz_thick_bot - pz_flange_bot:+.2f} past the flange | thin tip {PIP_TIP_LEN:.2f} "
              f"({pz_thick_bot - z_floor:.2f} of it above the floor at rest)")
        parts = [(f"pip_unit_G{g:.2f}", lambda g=g: flip_for_print(pip_unit(g), PIP_BED_Z))
                 for g in PIP_GAPS]
        # the same parts one per file, in their print positions (load them together
        # as one object to get the unit back; they only work printed together)
        (out / "pip_parts").mkdir(exist_ok=True)
        parts += [("pip_parts/plunger", lambda: flip_for_print(pip_plunger(PIP_PRINT_DROP), PIP_BED_Z))]
        for g in PIP_GAPS:
            parts += [(f"pip_parts/collar_G{g:.2f}", lambda g=g: flip_for_print(pip_collar(g), PIP_BED_Z)),
                      (f"pip_parts/retainer_G{g:.2f}", lambda g=g: flip_for_print(pip_retainer(g), PIP_BED_Z))]
    for name, fn in parts:
        cq.exporters.export(fn(), str(out / f"{name}.stl"), tolerance=0.01, angularTolerance=0.1)
    print("wrote", out)
