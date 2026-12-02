"""Rokinon 85mm f/1.4 rabbit ears, made from the reference 50mm f/1.4 D adapter (96_50.stl).

The reference band + its two ledge hooks fit the Rokinon as-is; only the fork is
clocked wrong (slot centre ~2.7 mm off the f/5.6 line, measured 2026-11-22).
This cuts the fork wedge out, rotates it about the lens axis, and re-fills the band.

usage: python ears85_from50.py <96_50.stl> <out_dir>
"""
import math
import sys
import numpy as np
import trimesh

OFFSET_MM = 2.7      # slot centre to the 5.6 line, straight across (user)
R_MEAS = 31.5        # radius it was measured at (band surface)
BAND_R = (30.9, 31.9)
BAND_H = 3.0

ref = trimesh.load(sys.argv[1])
out_dir = sys.argv[2]
delta = 2 * math.degrees(math.asin(OFFSET_MM / 2 / R_MEAS))


def wedge(a0, a1, r=50, z0=-1, z1=6):
    a = np.radians(np.linspace(a0, a1, 40))
    pts = [(0, 0)] + [(r * math.cos(t), r * math.sin(t)) for t in a]
    from shapely.geometry import Polygon
    w = trimesh.creation.extrude_polygon(Polygon(pts), z1 - z0)
    w.apply_translation([0, 0, z0])
    return w


ann = trimesh.creation.annulus(r_min=BAND_R[0], r_max=BAND_R[1], height=BAND_H, sections=256)
ann.apply_translation([0, 0, BAND_H / 2])
W = wedge(80, 118)
rest = ref.difference(W)
fork = ref.intersection(W)
for name, sign in [("A", +1), ("B", -1)]:
    f = fork.copy()
    f.apply_transform(trimesh.transformations.rotation_matrix(math.radians(sign * delta), [0, 0, 1]))
    part = trimesh.boolean.union([rest, f, ann])
    path = f"{out_dir}/ears85_{name}.stl"
    part.export(path)
    v = part.vertices
    print(name, "rotated", round(sign * delta, 2), "deg", "watertight", part.is_watertight, path)
