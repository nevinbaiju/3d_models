#!/usr/bin/env python3
"""Generate a practice baseplate with a chosen ridge width and underside.

--ridge is the wall width where one plate meets the next, and is the main thing
to experiment with. By default the underside mirrors the top chamfer, so a plate
starts on the same ridge the plate below ends on and nothing overhangs.

Usage: make_cell.py [--cells NX NY] [--ridge 0.8] [--height 4.0] [--flat-bottom]
"""
import argparse
from pathlib import Path

import cadquery as cq
import trimesh

PITCH = 42.0
WALL = 2.15          # widest wall, matches ../2x2.stl
R_OUTER = 1.0
R_HOLE = 0.5


def hole_cutter(x, y, ridge, height, flat_bottom):
    chamfer = WALL - ridge
    waist = PITCH - 2 * WALL
    outline = cq.Sketch().rect(waist, waist).vertices().fillet(R_HOLE)
    z_top_flare = height - chamfer
    z_bore = 0.0 if flat_bottom else chamfer
    centre = cq.Workplane("XY").center(x, y)

    bore = centre.workplane(offset=z_bore).placeSketch(outline).extrude(z_top_flare - z_bore)
    top = centre.workplane(offset=z_top_flare).placeSketch(outline).extrude(chamfer, taper=-45)
    cutter = bore.union(top)
    if not flat_bottom:
        under = centre.workplane(offset=chamfer).placeSketch(outline).extrude(-chamfer, taper=-45)
        cutter = cutter.union(under)
    return cutter


def build(nx, ny, ridge, height, flat_bottom):
    solid = (
        cq.Workplane("XY")
        .box(PITCH * nx, PITCH * ny, height, centered=False)
        .edges("|Z").fillet(R_OUTER)
    )
    for i in range(nx):
        for j in range(ny):
            cx, cy = PITCH * (i + 0.5), PITCH * (j + 0.5)
            solid = solid.cut(hole_cutter(cx, cy, ridge, height, flat_bottom))
    return solid


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cells", type=int, nargs=2, default=[1, 2], metavar=("NX", "NY"))
    ap.add_argument("--ridge", type=float, default=0.8, help="wall width at the join, mm")
    ap.add_argument("--height", type=float, default=4.0, help="use a whole number of layers")
    ap.add_argument("--flat-bottom", action="store_true", help="square underside, overhangs the ridge below")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    nx, ny = args.cells
    kind = "flat" if args.flat_bottom else "mirror"
    out = args.out or Path(__file__).parent / f"cell_{nx}x{ny}_r{args.ridge:.2f}_{kind}.stl"
    solid = build(nx, ny, args.ridge, args.height, args.flat_bottom)
    cq.exporters.export(solid, str(out), tolerance=0.01, angularTolerance=0.2)

    mesh = trimesh.load(out)
    mesh.merge_vertices(digits_vertex=3)
    mesh.update_faces(mesh.nondegenerate_faces())
    mesh.remove_unreferenced_vertices()
    if not mesh.is_watertight:
        raise SystemExit(f"{out} is not watertight")
    mesh.export(out)
    print(f"wrote {out}: {mesh.extents.round(2)} mm, {mesh.volume:.0f} mm3")


if __name__ == "__main__":
    main()
