#!/usr/bin/env python3
"""Quick fit-check version of the corner cap, printed before the final caps.

Same channels and footprint as cap.py: leg channel, top-edge channel, top lip,
side plate and arm lengths, all taken from cap.py. But it is only
15 mm tall as printed, with 2 mm walls, no gusset and no holes. It is for
checking that the cap slides onto the corner and sits right, not for strength.
Writes ../stl/test_cap_left.stl, front face down.
Run with the shared venv: ~/Documents/stl/shoe-rack/.venv/bin/python -B fit_test.py
"""
import cadquery as cq

import cap as c

T = 2.0             # every wall, and the front plate
HEIGHT = 15.0       # as printed: front plate plus how far the walls reach back
D = HEIGHT - T      # depth of the walls behind the front plate


def make_test_cap():
    """Left-corner test cap, as installed (same coordinates as cap.py)."""
    x_out = c.X_IN_WALL - T
    z_top = c.TOP_STACK + T
    x_flange = c.SIDE_GAP + T        # wall beside the leg's inner face
    z_flange = c.Z_WEB - T           # wall under the rail
    outline = [(x_out, z_top), (c.ARM_X, z_top), (c.ARM_X, z_flange),
               (x_flange, z_flange), (x_flange, -c.ARM_Z), (x_out, -c.ARM_Z)]
    part = c.prism_y(outline, -T, 0).edges("|Y").fillet(1.0)
    part = part.union(c.box(x_out, -0.01, c.TOP_STACK, c.ARM_X, D, z_top))         # top lip
    part = part.union(c.box(x_out, -0.01, -c.ARM_Z, c.X_IN_WALL, D, z_top))        # side plate
    part = part.union(c.box(c.SIDE_GAP, -0.01, z_flange, c.ARM_X, D, c.Z_WEB))      # under the rail
    part = part.union(c.box(c.SIDE_GAP, -0.01, -c.ARM_Z, x_flange, D, c.Z_WEB))    # beside the leg
    return part


def main():
    c.OUT.mkdir(exist_ok=True)
    flat = make_test_cap().rotate((0, 0, 0), (1, 0, 0), 90).translate((0, 0, T))
    cq.exporters.export(flat, str(c.OUT / "test_cap_left.stl"), tolerance=0.02, angularTolerance=0.2)
    bb = flat.val().BoundingBox()
    print(f"test_cap_left: {bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm as printed, "
          f"{flat.val().Volume() * 1.24e-3:.0f} g if solid PLA")
    print(f"leg channel {c.LEG_OPENING} mm, top-edge channel {c.TOP_OPENING} mm, "
          f"arms {c.ARM_X:.0f} mm along the rail and {c.ARM_Z:.0f} mm down the leg")


if __name__ == "__main__":
    main()
