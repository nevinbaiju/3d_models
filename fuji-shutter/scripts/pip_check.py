"""Fit checks for the print-in-place unit: plunger stops, lever swing, gaps, first layer.
Run after `fuji_shutter.py --pip`. Usage: python -B pip_check.py"""
import sys, os, math, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import numpy as np
import trimesh
import cadquery as cq
import fuji_shutter as F

TMP = os.path.join(tempfile.gettempdir(), "fuji_pip_check")
os.makedirs(TMP, exist_ok=True)


def mesh(shape, name):
    p = f"{TMP}/{name}.stl"
    cq.exporters.export(shape, p, tolerance=0.01, angularTolerance=0.1)
    return trimesh.load(p)


def inter(a, b):
    try:
        v = a.intersection(b).volume
    except Exception as e:
        return f"err {e}"
    return round(v, 4)


def rotz(m, deg):
    m = m.copy(); m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(deg), [0, 0, 1])); return m


def tz(m, dz):
    m = m.copy(); m.apply_translation([0, 0, dz]); return m


def min_gap(a, b, n=40000):
    pts, _ = trimesh.sample.sample_surface_even(a, n)
    d = np.abs(trimesh.proximity.signed_distance(b, pts))
    return d.min()


for g in F.PIP_GAPS:
    print(f"=== gap {g}")
    col = mesh(F.pip_collar(g), f"col{g}")
    ret = mesh(F.pip_retainer(g), f"ret{g}")
    plu = mesh(F.pip_plunger(0), f"plu{g}")
    print(" watertight", col.is_watertight, ret.is_watertight, plu.is_watertight)
    T = F.PIP_TRAVEL
    for label, dz in [("rest", 0), ("raised 0.05 (expect hit)", 0.05), ("as printed", -F.PIP_PRINT_DROP),
                      ("full travel -0.05", -(T - 0.05)), ("full travel +0.1 (expect hit)", -(T + 0.1))]:
        print(f"  plunger {label}: overlap {inter(col, tz(plu, dz))}")
    for a in [F.ON_FROM_OFF - 6, F.ON_FROM_OFF, -18, 0, 6]:
        print(f"  collar at {a:+.1f} deg vs retainer: {inter(rotz(col, a), ret)}")
    print(f"  collar lifted {g - 0.05:.2f}: {inter(tz(col, g - 0.05), ret)} | lifted {g + 0.1:.2f} (expect hit): {inter(tz(col, g + 0.1), ret)}")
    pp = tz(plu, -F.PIP_PRINT_DROP)
    print(f"  as-printed min gaps: collar-retainer {min_gap(ret, col):.3f}, collar-plunger {min_gap(pp, col):.3f}")
    u = trimesh.load(os.path.join(PROJECT, f"pip_unit_G{g:.2f}.stl"))
    bodies = u.split(only_watertight=False)
    print(f"  export: bounds {u.bounds.round(2).tolist()}, bodies {len(bodies)}")
    s = u.section(plane_origin=[0, 0, 0.06], plane_normal=[0, 0, 1])
    p2, _ = s.to_2D()
    for zz in [0.5, F.PIP_BED_Z - F.PIP_COLLAR_TOP - 0.05, F.PIP_BED_Z - F.PIP_COLLAR_TOP + 0.05]:
        q = u.section(plane_origin=[0, 0, zz], plane_normal=[0, 0, 1])
        if q is not None: print(f"  section z={zz:.2f}: {[round(r.area, 1) for r in q.to_2D()[0].polygons_full]}")
    print(f"  first layer islands: {[round(q.area, 1) for q in p2.polygons_full]}")
