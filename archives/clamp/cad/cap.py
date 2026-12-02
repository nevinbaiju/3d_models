#!/usr/bin/env python3
"""Wrap-around corner cap for the printer stand's front corners (PETG).

One piece per front corner. It slides onto the corner from the front and wraps:
  - the leg below the rail on three sides (front plate, outer wall, gusset web),
    so the leg can't tilt inside it
  - the front edge of the top (steel rail + MDF) on the front, top (lip) and
    bottom (web)
Two wood screws through the top lip hold it to the MDF. Two #6-32 bolts go
through the outer wall, straight through the steel leg (drilled using the cap's
holes as a guide) and through the gusset web. The nuts go on inside the gusset's
triangular window, where they can be reached from the front.

Coordinates, left cap as installed:
  x along the rail; x = 0 at the leg's inner face, +x toward the far leg
  y front to back; y = 0 at the front faces, +y into the stand
  z up; z = 0 at the rail's underside, top surface at z = TOP_STACK
Writes print-ready STLs (front face down) to ../stl.
Run with the shared venv: ~/Documents/stl/shoe-rack/.venv/bin/python cap.py
All dimensions are millimetres.
"""
import math
from pathlib import Path

import cadquery as cq

# --- Measured (user, 2026-11-08) ---------------------------------------------
LEG_W = 20.0         # leg tube across the front (x); the cap's channel wraps this
LEG_D = 30.0         # leg tube front to back (y); the bolted side plate covers this face
RAIL = 25.0          # top rail tube, 25 x 25
TOP_STACK = 40.0     # front edge of the top: steel rail plus MDF

# --- Fit, from the PLA fit-test clips -------------------------------------------
LEG_OPENING = 20.0   # clip "leg 20.0" was a little loose; PETG prints a touch tighter
TOP_OPENING = 39.9   # clip "top 39.9" was a perfect fit

# --- Cap size --------------------------------------------------------------------
ARM_X = 65.0         # along the rail; a screw head under the rail sits ~80 mm out
ARM_Z = 70.0         # down the leg below the rail
FLANGE = 11.0        # solid band along each arm of the gusset
T_FRONT = 5.0        # front plate
T_TOP = 4.0          # top lip, sits on the MDF
D_TOP = 25.0         # how far the top lip reaches back over the MDF
T_SIDE = 7.0         # outer wall beside the leg; the screws thread into it
D_SIDE = D_TOP       # bolted side plate, same depth as the top lip (leg side is 30)
D_WEB = RAIL         # gusset depth behind the front plate
STRUT = 9.0          # diagonal band left between the window and the hypotenuse
WINDOW_MARGIN = 2.0
WINDOW_R = 3.0
EDGE_R = 2.0

# --- Hardware ----------------------------------------------------------------------
WOOD_HOLE = 3.8      # #6 wood screw clearance
WOOD_CSK = 7.8       # #6 flat head
WOOD_SCREW_LEN = 15.9          # #6 x 5/8 in
WOOD_SCREWS = [(20.0, D_TOP / 2), (52.0, D_TOP / 2)]   # (x, y) through the top lip
BOLT_HOLE = 4.0      # fits #6-32 and guides a 5/32 in drill bit into the steel
BOLT_LEN = 50.8      # #6-32 x 2 in pan head
NUT_T = 2.8          # #6-32 nut, 7/64 in thick
NUT_AC = 9.2         # nut across corners, has to sit on the flat face of the window
BOLTS = [(LEG_D / 2, -21.0), (LEG_D / 2, -41.0)]   # (y, z): through the middle of the 30 mm side

SIDE_GAP = (LEG_OPENING - LEG_W) / 2
X_IN_WALL = -LEG_W - SIDE_GAP        # outer wall's inner face
X_OUT = X_IN_WALL - T_SIDE           # outer face of the cap
Z_WEB = TOP_STACK - TOP_OPENING      # top of the web, just under the rail
Z_TOP = TOP_STACK + T_TOP            # top of the lip
OUT = Path(__file__).resolve().parent.parent / "stl"


def prism_y(points_xz, y0, y1):
    """Extrude an XZ polygon from y0 to y1."""
    return (
        cq.Workplane("XZ", origin=(0, y1, 0))
        .polyline(points_xz).close().extrude(y1 - y0)
    )


def box(x0, y0, z0, x1, y1, z1):
    return (
        cq.Workplane("XY", origin=(x0, y0, z0))
        .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
    )


def window_points():
    """Triangle inside the gusset, STRUT clear of the hypotenuse."""
    p1 = (ARM_X, -FLANGE)
    p2 = (FLANGE, -ARM_Z)
    dx, dz = p2[0] - p1[0], p2[1] - p1[1]
    length = math.hypot(dx, dz)
    nx, nz = -dz / length, dx / length
    if nx * (0 - p1[0]) + nz * (0 - p1[1]) < 0:
        nx, nz = -nx, -nz
    ox, oz = p1[0] + STRUT * nx, p1[1] + STRUT * nz
    x_left = FLANGE + WINDOW_MARGIN
    z_top = -FLANGE - WINDOW_MARGIN
    t_top = (z_top - oz) / dz
    t_left = (x_left - ox) / dx
    return [(x_left, z_top), (ox + t_top * dx, z_top), (x_left, oz + t_left * dz)]


def make_cap():
    """Left-corner cap, as installed."""
    outline = [
        (X_OUT, Z_TOP), (ARM_X, Z_TOP), (ARM_X, -FLANGE),
        (FLANGE, -ARM_Z), (X_OUT, -ARM_Z),
    ]
    cap = prism_y(outline, -T_FRONT, 0).edges("|Y").fillet(EDGE_R)

    # Top lip over the MDF, outer wall beside the leg, gusset web in the inside corner.
    cap = cap.union(box(X_OUT, -0.01, TOP_STACK, ARM_X, D_TOP, Z_TOP))
    cap = cap.union(box(X_OUT, -0.01, -ARM_Z, X_IN_WALL, D_SIDE, Z_TOP))
    web = [(SIDE_GAP, Z_WEB), (ARM_X, Z_WEB), (ARM_X, -FLANGE),
           (FLANGE, -ARM_Z), (SIDE_GAP, -ARM_Z)]
    cap = cap.union(prism_y(web, -0.01, D_WEB))


    window = prism_y(window_points(), -T_FRONT - 1, D_WEB + 1).edges("|Y").fillet(WINDOW_R)
    cap = cap.cut(window)

    # Wood screws down through the top lip, countersunk.
    for x, y in WOOD_SCREWS:
        hole = cq.Workplane("XY", origin=(x, y, TOP_STACK - 1)).circle(WOOD_HOLE / 2).extrude(T_TOP + 2)
        csk_depth = (WOOD_CSK - WOOD_HOLE) / 2   # 90 degree cone
        csk = cq.Solid.makeCone(WOOD_HOLE / 2, WOOD_CSK / 2, csk_depth,
                                cq.Vector(x, y, Z_TOP - csk_depth), cq.Vector(0, 0, 1))
        cap = cap.cut(hole).cut(cq.Workplane().add(csk))

    # Bolt holes along x: outer wall, (leg), gusset web, out into the window.
    x_window = FLANGE + WINDOW_MARGIN
    for y, z in BOLTS:
        hole = (cq.Workplane("YZ", origin=(X_OUT - 1, 0, 0)).center(y, z)
                .circle(BOLT_HOLE / 2).extrude(x_window - X_OUT + 2))
        cap = cap.cut(hole)
    return cap


def nut_seat_ok():
    """Each nut must sit on the straight part of the window's leg-side face, clear of the fillets."""
    (x_left, z_top), (_, _), (_, z_bottom) = window_points()
    # Fillet tangent lengths: 90 degree corner at the top, the acute corner at the bottom.
    p1, p2 = (ARM_X, -FLANGE), (FLANGE, -ARM_Z)
    slope = math.atan2(abs(p2[1] - p1[1]), abs(p2[0] - p1[0]))   # hypotenuse angle from horizontal
    bottom_angle = math.pi / 2 - slope
    flat_top = z_top - WINDOW_R
    flat_bottom = z_bottom + WINDOW_R / math.tan(bottom_angle / 2)
    return all(flat_bottom <= z - NUT_AC / 2 and z + NUT_AC / 2 <= flat_top for _, z in BOLTS), (flat_bottom, flat_top)


def print_pose(part):
    """Front plate down on the bed."""
    return part.rotate((0, 0, 0), (1, 0, 0), 90).translate((0, 0, T_FRONT))


def main():
    OUT.mkdir(exist_ok=True)
    cap = make_cap()
    petg = 1.27e-3
    for name, part in (("cap_left", cap), ("cap_right", cap.mirror("YZ"))):
        flat = print_pose(part)
        cq.exporters.export(flat, str(OUT / f"{name}.stl"), tolerance=0.02, angularTolerance=0.2)
        bb = flat.val().BoundingBox()
        print(f"{name}: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm as printed, "
              f"{flat.val().Volume() * petg:.0f} g if solid")
    wood_in = WOOD_SCREW_LEN - T_TOP
    print(f"wood screws #6 x 5/8 in flat head: {wood_in:.1f} mm into the "
          f"{TOP_STACK - RAIL:.0f} mm MDF, {TOP_STACK - RAIL - wood_in:.1f} mm clear of the rail")
    grip = (FLANGE + WINDOW_MARGIN) - X_OUT
    print(f"bolts #6-32 x 2 in: grip {grip:.1f} mm (wall + leg + web), "
          f"{BOLT_LEN - grip - NUT_T:.1f} mm sticks out past the nut; needs at least {grip + NUT_T + 1:.0f} mm")
    ok, (lo, hi) = nut_seat_ok()
    print(f"nut seats on the window face between z {lo:.1f} and {hi:.1f}: {'OK' if ok else 'CLASH'}")
    head_r, nut_r = 3.45, NUT_AC / 2
    inside = all(y - max(head_r, nut_r) >= 0 and y + max(head_r, nut_r) <= min(D_SIDE, D_WEB) for y, _ in BOLTS)
    print(f"side plate {D_SIDE:.0f} mm deep on a {LEG_D:.0f} mm leg side, bolts at y {BOLTS[0][0]:.0f}: "
          f"{'OK' if inside and D_SIDE < LEG_D else 'CHECK'}")


if __name__ == "__main__":
    main()
