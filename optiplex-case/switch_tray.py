"""1U tray for the Netgear GS108E (row U5, under the patch panel in U6).

Switch: 158 W x 102 D x 30 H including its rubber feet (measured 2026-11-26).

Rack coordinates: x across (centred), y front to back (0 = front face of the rails), z up
(0 = bottom of the 1U panel, 0.375 above the U boundary).

  - Front plate, 259 x 43.7 x 5, bolted to the front rails like the patch panel: four #6-32
    slots on the 6.35 / 38.1 holes, covering the as-built 243-248.5 spacing.
  - A window in the plate shows the switch's whole front. It is 2 mm narrower than the switch
    each side, so the switch's front corners stop against the plate. Port 1 starts ~14 mm in
    from the edge, so the ports stay clear.
  - Floor 3 thick behind the plate. Side walls (3 thick) hold the switch centred side to side,
    which lines its ports up under the patch panel's openings. They are gussets too: full
    plate height at the front, sloping down to 6 mm over the floor at the back, bracing the
    floor to the plate along both edges.
  - Low back lip only (6 mm over the floor), so the power socket can be anywhere on the back.
    Its switch side is a 45 deg slope: that face prints as the underside.

Prints face down (front plate on the bed), already turned diagonally (259 is wider than 256).
Slide the switch in from above before bolting the tray in.

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B switch_tray.py
"""
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent

# switch
SW_W, SW_D, SW_H = 158.0, 102.0, 30.0
CLEAR = 0.5            # each side, and behind

# front plate (same mounting as the patch panel)
W, H, T = 259.0, 43.7, 5.0
SLOT_X0, SLOT_X1 = 243.0 / 2, 248.5 / 2
RAIL_Z = (6.35, 38.1)
U = 44.45
BOTTOM_GAP = (U - H) / 2
SLOT_D = 3.8
WIN_OVERLAP = 2.0      # plate overlaps the switch front this much each side
WIN_TOP_CLEAR = 2.0    # window top above the switch top

# tray
FLOOR_T = 3.0
LIP_H = 6.0            # side and back lips, above the floor
SIDE_T = 3.0            # side walls / gussets
BACK_LIP = LIP_H       # wedge: as long as it is tall (45 deg)


def tray():
    inner_w = SW_W + 2 * CLEAR
    outer_w = inner_w + 2 * SIDE_T
    y_back = T + SW_D + CLEAR                 # switch back + clearance
    depth = y_back + BACK_LIP                 # floor end
    plate = cq.Workplane("XY").box(W, T, H, centered=(True, False, False))
    floor = cq.Workplane("XY").box(outer_w, depth, FLOOR_T, centered=(True, False, False))
    # side walls double as gussets: full plate height at the front, sloping down to the
    # lip height at the back, so the floor is braced to the plate along both edges
    prof = [(0, 0), (depth, 0), (depth, FLOOR_T + LIP_H), (T, H), (0, H)]
    sides = None
    for x0 in (inner_w / 2, -inner_w / 2 - SIDE_T):
        w = cq.Workplane("YZ").workplane(offset=x0).polyline(prof).close().extrude(SIDE_T)
        sides = w if sides is None else sides.union(w)
    # back lip: 45 deg slope facing the switch, vertical back
    wedge = (cq.Workplane("YZ").polyline([(y_back, FLOOR_T), (depth, FLOOR_T),
                                          (depth, FLOOR_T + LIP_H)]).close()
             .extrude(outer_w / 2, both=True))
    body = plate.union(floor).union(sides).union(wedge)
    # window: switch front minus the overlap, from the floor to above the switch
    win_w = SW_W - 2 * WIN_OVERLAP
    win_h = SW_H + WIN_TOP_CLEAR
    body = body.cut(cq.Workplane("XY").box(win_w, T + 2, win_h, centered=(True, False, False))
                    .translate((0, -1, FLOOR_T)))
    # rail slots
    xc, L = (SLOT_X0 + SLOT_X1) / 2, SLOT_X1 - SLOT_X0
    pts = [(sx * xc, z - BOTTOM_GAP) for sx in (-1, 1) for z in RAIL_Z]
    body = body.cut(cq.Workplane("XZ").workplane(offset=1).pushPoints(pts)
                    .slot2D(L + SLOT_D, SLOT_D).extrude(-(T + 2)))
    return body


if __name__ == "__main__":
    t = tray()
    bb = t.val().BoundingBox()
    print(f"switch_tray: {bb.xlen:.1f} W x {bb.ylen:.1f} D x {bb.zlen:.1f} H mm, "
          f"{t.val().Volume() / 1000:.1f} cm3, valid {t.val().isValid()}, "
          f"solids {len(t.solids().vals())}")
    # face down: rack y (depth) becomes print z, then diagonal on the bed
    p = t.rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 0, 1), 45)
    pb = p.val().BoundingBox()
    p = p.translate((-pb.xmin, -pb.ymin, -pb.zmin))
    pb = p.val().BoundingBox()
    print(f"on the bed: {pb.xlen:.0f} x {pb.ylen:.0f} x {pb.zlen:.0f}")
    out = HERE / "trials" / "switch_tray.stl"
    cq.exporters.export(p, str(out), tolerance=0.02, angularTolerance=0.1)
    print("wrote", out)
