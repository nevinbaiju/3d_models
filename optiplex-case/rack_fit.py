"""Where the board sits inside the KWS rack, and the rack's solid parts around it.

Rack frame (from full-rack-assembled-9u.step): x across the rack (0 = centre), y front to back
(0 = front face), z up (0 = leg bottoms). The base shelf's plate is z 0-9 (top surface z 9).
Its four bolt-on tabs stand up from the plate to z 30, 4 mm thick against the inside of each
flange: |x| 110.4-126.6, y 8-12 (front) and 247-251 (back), filleted out to y 18.2 / 240.8 at
the plate. Anything under the board's corners has to clear them, and the board itself must sit
above z 30 because its corners overlap them.

Board frame (the DXF): X from the I/O edge, Y from the PCIe-slot edge.
The board goes in with the I/O edge across the rack at the back and the USB lump at the front:
    rack x = Y - 122        (board centred side to side; I/O edge is 244)
    rack y = 251.5 - X      (board body 243 front to back, 0.5 mm off each 244-apart flange)
"""
import pickle
from pathlib import Path

import numpy as np
import trimesh
from shapely import affinity
from shapely.ops import unary_union

KWS_STEP = (Path.home() / "Documents/stl/kws/KWS+Rack+v.2+-+Heavy‑Duty+10‑Inch+Homelab+Rack(1)"
            / "STEP files - for remixes/full-rack-assembled-9u.step")
CACHE = Path.home() / ".cache" / "kws_low_v2.pkl"   # tessellated parts below z 300
SHELF_TOP = 9.0      # plate surface; the bolt tabs reach z 30 (see above)
TAB_TOP = 30.0
BOARD_CX = 122.0      # board Y that lands on rack x = 0
BOARD_FRONT = 251.5   # rack y = BOARD_FRONT - X


def dxf_to_rack(g):
    return affinity.affine_transform(g, [0, 1, -1, 0, -BOARD_CX, BOARD_FRONT])


def rack_to_dxf(g):
    return affinity.affine_transform(g, [0, -1, 1, 0, BOARD_FRONT, BOARD_CX])


def load_parts():
    """Rack parts below z 300 as trimeshes, skipping the optional shelf stoppers."""
    if CACHE.exists() and CACHE.stat().st_mtime > KWS_STEP.stat().st_mtime:
        raw = pickle.loads(CACHE.read_bytes())
    else:
        import cadquery as cq
        raw = []
        for s in cq.importers.importStep(str(KWS_STEP)).solids().vals():
            bb = s.BoundingBox()
            if bb.zmin > 300:
                continue
            stopper = bb.xlen < 15 and abs(bb.ylen - 160) < 1 and bb.zmax < 61  # both types
            if stopper:
                continue
            vs, tris = s.tessellate(0.1, 0.2)
            raw.append((np.array([(v.x, v.y, v.z) for v in vs]), np.array(tris)))
        CACHE.write_bytes(pickle.dumps(raw))
    return [trimesh.Trimesh(v, t, process=True) for v, t in raw]


def section(parts, z):
    polys = []
    for m in parts:
        if not (m.bounds[0][2] < z < m.bounds[1][2]):
            continue
        s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if s is not None:
            p, _ = s.to_2D(to_2D=np.eye(4))
            polys += list(p.polygons_full)
    return unary_union(polys)


def envelope(parts, z0, z1, step=1.0):
    """Union of the rack's cross-sections from z0 to z1: everything a part dropped in from
    above, through that height range, has to clear."""
    return unary_union([section(parts, z) for z in np.arange(z0 + 0.2, z1, step)])
