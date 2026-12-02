#!/usr/bin/env python3
"""Stackable single-column shoe rack: 4 identical trays + 12 identical legs.

Coordinates, tray as printed: x = across the shoe, y = depth (y=0 is the front),
z = up. Run with the project venv: .venv/bin/python rack.py
All dimensions are millimetres.
"""
import sys
from pathlib import Path

import cadquery as cq

# --- Measurements from the shelf and shoes -----------------------------------
SHELF_HEIGHT = 400.0     # "a little shy of 16 in"; re-measure and set exactly
SHOE_TALL = 109.0        # 4.3 in, relaxed
SHOE_PRESSED = 84.0      # 3.3 in, loafer pressed down
SHOE_PRESSED_WIDE = 117.0  # 4.6 in, width once pressed

# --- Layout ------------------------------------------------------------------
GAP = 120.0        # clear width between the bosses; the shoe slides through this
DEPTH = 240.0      # tray depth, prints straight on the 256 mm bed
PITCH = 98.0       # tray bottom to tray bottom

# --- Corner bosses and the leg joint -----------------------------------------
BOSS = 12.0        # square boss size
BOSS_H = 24.0      # boss height, holds a plug from above and one from below
PLUG = 7.0         # square plug size
PLUG_LEN = 11.5    # plug depth into the boss
FIT = 0.15         # clearance per side, chosen from the printed fit_test.stl (3 notches)
SOCKET = PLUG + 2 * FIT
SOCKET_OFFSET = (BOSS - SOCKET) / 2

# --- Tray members ------------------------------------------------------------
RAIL_H = 14.0      # outer rails sit outside the shoe path, so they can be tall
RAIL_WEB = 1.2     # upper web thickness
RAIL_FOOT = 6.0    # width of the flared foot on the bed
RAIL_FLARE_H = 7.0
RIB_H = 6.0        # the shoe rests on these
RIB_BASE = 6.0
RIB_TOP = 1.5
RIB_COUNT = 5
GUSSET = 14.0      # corner brace, keeps the tray square
GUSSET_T = 1.2

# --- Leg ---------------------------------------------------------------------
LEG_SIZE = 9.0     # L-section outer size
LEG_WALL = 2.4
LEG_EXPOSED = PITCH - BOSS_H
LEG_TOTAL = LEG_EXPOSED + 2 * PLUG_LEN
WEDGE_LEN = 10.0   # stiffens the plug root
TOP_LEG_TRIM = 8.0  # top tray's legs are 89 mm long, moving room from tier 3 to the top shoe

WIDTH = GAP + 2 * BOSS
OUT = Path(__file__).parent / "out"


def prism_y(points_xz, y0, y1):
    """Extrude an XZ polygon from y0 to y1."""
    return (
        cq.Workplane("XZ", origin=(0, y1, 0))
        .polyline(points_xz).close().extrude(y1 - y0)
    )


def prism_x(points_yz, x0, x1):
    """Extrude a YZ polygon from x0 to x1."""
    return (
        cq.Workplane("YZ", origin=(x0, 0, 0))
        .polyline(points_yz).close().extrude(x1 - x0)
    )


def box(x0, y0, z0, x1, y1, z1):
    return (
        cq.Workplane("XY", origin=(x0, y0, z0))
        .box(x1 - x0, y1 - y0, z1 - z0, centered=False)
    )


def socket_cutter(x0, y0, size, height):
    """Through-socket with small lead-in chamfers at both openings."""
    lead = 0.5
    body = box(x0, y0, -1, x0 + size, y0 + size, height + 1)
    for z, flare_up in ((0.0, False), (height, True)):
        z_a, z_b = (z, z + lead) if flare_up else (z - lead, z)
        # The wider end of the flare is at the opening.
        wide_at_b = flare_up
        small, big = size, size + 2 * lead
        first = big if not wide_at_b else small
        second = small if not wide_at_b else big
        flare = (
            cq.Workplane("XY", origin=(x0 + size / 2, y0 + size / 2, z_a))
            .rect(first, first)
            .workplane(offset=z_b - z_a)
            .rect(second, second)
            .loft(combine=True)
        )
        body = body.union(flare)
    return body


def make_tray():
    w, d = WIDTH, DEPTH
    corners = [(0, 0), (w - BOSS, 0), (0, d - BOSS), (w - BOSS, d - BOSS)]

    tray = box(0, 0, 0, BOSS, BOSS, BOSS_H)
    for cx, cy in corners[1:]:
        tray = tray.union(box(cx, cy, 0, cx + BOSS, cy + BOSS, BOSS_H))

    # Rails: vertical inner face at the shoe gap, flared foot on the outside.
    inner = BOSS
    web_out = inner - RAIL_WEB
    foot_out = inner - RAIL_FOOT
    left = [
        (inner, 0), (inner, RAIL_H), (web_out, RAIL_H),
        (web_out, RAIL_FLARE_H), (foot_out, 0),
    ]
    right = [(w - x, z) for x, z in left]
    tray = tray.union(prism_y(left, BOSS - 1, d - BOSS + 1))
    tray = tray.union(prism_y(right, BOSS - 1, d - BOSS + 1))

    # Ribs: the end ones tie the front and rear boss pairs together.
    first = BOSS - RIB_BASE / 2
    last = d - first
    step = (last - first) / (RIB_COUNT - 1)
    half_b, half_t = RIB_BASE / 2, RIB_TOP / 2
    for i in range(RIB_COUNT):
        c = first + i * step
        section = [
            (c - half_b, 0), (c + half_b, 0),
            (c + half_t, RIB_H), (c - half_t, RIB_H),
        ]
        tray = tray.union(prism_x(section, web_out, w - web_out))

    # Corner gussets, low enough to stay under the shoe.
    for x_sign, x_edge in ((1, inner), (-1, w - inner)):
        for y_sign, y_edge in ((1, BOSS), (-1, d - BOSS)):
            tri = (
                cq.Workplane("XY")
                .polyline([
                    (x_edge - x_sign, y_edge - y_sign),
                    (x_edge + x_sign * GUSSET, y_edge - y_sign),
                    (x_edge - x_sign, y_edge + y_sign * GUSSET),
                ]).close().extrude(GUSSET_T)
            )
            tray = tray.union(tri)

    for cx, cy in corners:
        tray = tray.cut(socket_cutter(cx + SOCKET_OFFSET, cy + SOCKET_OFFSET, SOCKET, BOSS_H))
    return tray


def make_leg(exposed=LEG_EXPOSED, wedge=True):
    """L-section post with a square plug at each end. Prints flat, no supports."""
    total = exposed + 2 * PLUG_LEN
    s, t, p = LEG_SIZE, LEG_WALL, PLUG
    section = [(0, 0), (s, 0), (s, t), (t, t), (t, s), (0, s)]
    plug_section = [(0.4, 0), (p - 0.4, 0), (p, 0.4), (p, p), (0, p), (0, 0.4)]

    leg = prism_y(section, PLUG_LEN, total - PLUG_LEN)
    for y0, y1, end_face in ((0, PLUG_LEN + 0.01, "<Y"), (total - PLUG_LEN - 0.01, total, ">Y")):
        plug = prism_y(plug_section, y0, y1).faces(end_face).edges().chamfer(0.3)
        leg = leg.union(plug)

    if wedge:
        for y_root, sign in ((PLUG_LEN, 1), (total - PLUG_LEN, -1)):
            profile = [
                (y_root - sign * 0.01, t - 0.01),
                (y_root + sign * WEDGE_LEN, t - 0.01),
                (y_root - sign * 0.01, p),
            ]
            leg = leg.union(prism_x(profile, t - 0.01, p))
    return leg


def make_fit_test():
    """Short bar with four socket sizes (notches on the edge count 1 to 4)."""
    clearances = [0.05, 0.10, 0.15, 0.20]
    pitch = 13.0
    height = 12.0
    bar = box(0, 0, 0, pitch * len(clearances) + 2, 12, height)
    for i, c in enumerate(clearances):
        size = PLUG + 2 * c
        x0 = 1 + i * pitch + (pitch - size) / 2
        bar = bar.cut(socket_cutter(x0, (12 - size) / 2, size, height))
        for n in range(i + 1):
            nx = 1 + i * pitch + 2 + n * 2.4
            bar = bar.cut(box(nx, -1, height - 1.5, nx + 1.2, 1, height + 1))
    return bar


def check_layout():
    relaxed_clear = PITCH - RIB_H
    top_clear = SHELF_HEIGHT - (3 * PITCH + RIB_H)
    assert SHOE_PRESSED < relaxed_clear, "tier too low even for a pressed shoe"
    assert SHOE_PRESSED < top_clear, "top shoe will not fit under the shelf above"
    assert SHOE_PRESSED_WIDE < GAP, "pressed shoe wider than the gap"
    assert SOCKET_OFFSET + FIT + LEG_SIZE <= BOSS, "leg flange intrudes on the shoe gap"
    assert 2 * PLUG_LEN < BOSS_H, "plugs collide inside the boss"
    assert DEPTH <= 256 and WIDTH <= 256 and LEG_TOTAL <= 256, "part exceeds the bed"
    print(f"tray {WIDTH:.0f} x {DEPTH:.0f} x {BOSS_H:.0f} mm, leg {LEG_TOTAL:.1f} mm long")
    print(f"clearance per tier {relaxed_clear:.0f} mm ({relaxed_clear / 25.4:.2f} in)")
    print(f"top shoe headroom {top_clear:.0f} mm ({top_clear / 25.4:.2f} in)")
    print(f"frame height {3 * PITCH + BOSS_H:.0f} mm")

    # Top layer variant: the third set of legs is shorter.
    tier3_clear = PITCH - TOP_LEG_TRIM - RIB_H
    top_tray_z = 3 * PITCH - TOP_LEG_TRIM
    if tier3_clear <= SHOE_PRESSED:
        print(f"WARNING: tier 3 clearance is under the {SHOE_PRESSED:.0f} mm pressed shoe height")
    print(f"with top layer: tier 3 clearance {tier3_clear:.0f} mm ({tier3_clear / 25.4:.2f} in)")
    for shelf in (SHELF_HEIGHT, 16 * 25.4):
        room = shelf - top_tray_z - RIB_H
        print(f"with top layer, {shelf:.0f} mm shelf: top shoe headroom {room:.1f} mm ({room / 25.4:.2f} in)")
    print(f"with top layer: frame height {top_tray_z + BOSS_H:.0f} mm")


def main():
    check_layout()
    OUT.mkdir(exist_ok=True)
    builders = {
        "tray": make_tray,
        "leg": make_leg,
        "top_leg": lambda: make_leg(exposed=LEG_EXPOSED - TOP_LEG_TRIM),
        "fit_test": make_fit_test,
        "fit_test_plug": lambda: make_leg(exposed=10.0, wedge=False),
    }
    # Optional part names on the command line limit what gets rewritten.
    for name in sys.argv[1:] or builders:
        part = builders[name]()
        cq.exporters.export(part, str(OUT / f"{name}.stl"), tolerance=0.02, angularTolerance=0.2)
        cq.exporters.export(part, str(OUT / f"{name}.step"))


if __name__ == "__main__":
    main()
