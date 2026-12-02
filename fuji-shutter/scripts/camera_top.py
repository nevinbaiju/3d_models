"""Mock of the X100V top plate around the shutter / power switch, built only
from the measurements in fuji_shutter.py, so it always matches the button.

What it models (z = 0 is the top of the grey ring, as in fuji_shutter.py):
  - top plate: flat, RING_ABOVE_PLATE below the ring top
  - grey ring: RING_OD across, standing on the plate, with the RING_ID recess
    down to the floor (RECESS deep)
  - 6 pin holes in the floor on the solved hole circle (HOLE_CHORDS spacings,
    hole 1 at HOLE1_FROM_TAB clockwise of OFF), HOLE_DEPTH deep
  - centre bore (CENTRE_HOLE_D) deep enough for the plunger tip at full press.
    The switch itself isn't modelled; on the camera it sits somewhere in the
    bore (test print: about 5 mm deeper than the measured depths).
  - OFF and ON tick marks on the plate, where the original lever points

Not modelled: the dials and edges around the button (only "at least 3 mm
clearance" was measured), and the ring turning: the ring is fixed to the plate.

Usage: python -B camera_top.py [out_dir] [--true-holes]
  Writes camera_top_mock.stl (flat bottom on the bed) to the project folder
  and runs a fit check of the print-in-place unit seated on it.
  Pin holes print at MOCK_HOLE_D (a 0.4 nozzle prints small holes undersize;
  1.1 is what worked for the pin jig); --true-holes uses the measured 1.0.
"""
import math
import os
import sys
from pathlib import Path

import cadquery as cq

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fuji_shutter as F  # noqa: E402

MOCK_PLATE = 38.0          # square plate, covers both levers' swing and the OFF / ON labels
MOCK_CORNER_R = 4.0
MOCK_HOLE_D = 1.1          # printed pin holes (camera: F.HOLE_D = 1.0)
MOCK_BORE_D = F.CENTRE_HOLE_D + 0.1
MOCK_BORE_MARGIN = 1.0     # bore goes this far past the tip at full press
MOCK_FLOOR_UNDER = 1.5     # solid plastic under the bore
TICK = (10.5, 13.0, 0.8, 0.4)   # r from, r to, width, depth of the OFF / ON marks

z_plate = -F.RING_ABOVE_PLATE
z_floor = F.z_floor
z_tip_full = F.pz_tip_bot - F.PIP_TRAVEL     # deepest the plunger tip goes
z_bore_bot = z_tip_full - MOCK_BORE_MARGIN
z_bottom = z_bore_bot - MOCK_FLOOR_UNDER


def tick(angle, label):
    r0, r1, w, d = TICK
    t = (cq.Workplane("XY").workplane(offset=z_plate - d).center((r0 + r1) / 2, 0)
         .rect(r1 - r0, w).extrude(d + 0.01).rotate((0, 0, 0), (0, 0, 1), angle))
    x, y = F.at_angle(angle, r1 + 2.8)
    try:
        txt = (cq.Workplane("XY").workplane(offset=z_plate - d).center(x, y)
               .text(label, 2.2, d + 0.01, halign="center", valign="center", combine=False))
        t = t.union(txt)
    except Exception:          # no font available: ticks only
        pass
    return t


def camera_top(hole_d=MOCK_HOLE_D):
    plate = (cq.Workplane("XY").workplane(offset=z_bottom)
             .rect(MOCK_PLATE, MOCK_PLATE).extrude(z_plate - z_bottom)
             .edges("|Z").fillet(MOCK_CORNER_R))
    body = plate.union(F.cyl(F.RING_OD, z_plate - 0.01, 0))
    body = body.cut(F.cyl(F.RING_ID, z_floor, 0.01))
    for a in F.hole_angles():
        x, y = F.at_angle(a, F.HOLE_R)
        body = body.cut(cq.Workplane("XY").workplane(offset=z_floor - F.HOLE_DEPTH)
                        .center(x, y).circle(hole_d / 2).extrude(F.HOLE_DEPTH + 0.01))
    body = body.cut(F.cyl(MOCK_BORE_D, z_bore_bot, z_floor + 0.01))
    body = body.cut(tick(0.0, "OFF")).cut(tick(F.ON_FROM_OFF, "ON"))
    return body


def pins():
    out = None
    for i in F.PIN_HOLES:
        x, y = F.at_angle(F.hole_angles()[i], F.HOLE_R)
        p = (cq.Workplane("XY").workplane(offset=F.PIP_COLLAR_TOP - F.PIP_PIN_LEN)
             .center(x, y).circle(0.4).extrude(F.PIP_PIN_LEN))
        out = p if out is None else out.union(p)
    return out


def overlap(a, b):
    return round(a.intersect(b).val().Volume(), 4) if a.intersect(b).vals() else 0.0


def fit_check(mock):
    """The print-in-place unit seated on the mock must not overlap it anywhere."""
    print("fit check, unit seated on the mock (all should be 0):")
    for g in F.PIP_GAPS:
        col, ret = F.pip_collar(g), F.pip_retainer(g)
        res = {
            "collar": overlap(mock, col),
            "retainer": overlap(mock, ret),
            "plunger rest": overlap(mock, F.pip_plunger(0)),
            "plunger full press": overlap(mock, F.pip_plunger(F.PIP_TRAVEL)),
            "pins": overlap(mock, pins()),
        }
        for a in (F.ON_FROM_OFF, F.ON_FROM_OFF / 2):
            res[f"collar at {a:+.1f} deg"] = overlap(mock, col.rotate((0, 0, 0), (0, 0, 1), a))
        print(f"  G{g:.2f}: " + ", ".join(f"{k} {v}" for k, v in res.items()))
    print(f"  pin tips stop {F.FLOOR_CLEAR + F.PIN_INTO_HOLE:.1f} below the plug, "
          f"holes are {F.HOLE_DEPTH:.1f} deep")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = Path(args[0] if args else Path(__file__).resolve().parent.parent)
    mock = camera_top(F.HOLE_D if "--true-holes" in sys.argv else MOCK_HOLE_D)
    print(f"mock: {MOCK_PLATE:.0f} x {MOCK_PLATE:.0f} plate, {z_plate - z_bottom:.1f} thick; "
          f"ring {F.RING_OD} / {F.RING_ID}, {-z_plate:.1f} above the plate; floor {-z_floor:.1f} down; "
          f"bore {MOCK_BORE_D:.1f} to {z_floor - z_bore_bot:.1f} below the floor")
    fit_check(mock)
    cq.exporters.export(mock.translate((0, 0, -z_bottom)), str(out / "camera_top_mock.stl"),
                        tolerance=0.01, angularTolerance=0.1)
    print("wrote", out / "camera_top_mock.stl")
