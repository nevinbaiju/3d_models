"""Turn hole_measurements.xlsx into the next DXF revision.

- Every center is (a + b) / 2, which doesn't depend on the hole size.
- Holes measured from another hole (notes "measured from H1 b"): that wall sits at
  ref center + d/2, where d is the average mount-hole size (b - a) from the sheet.
- Holes known to share a line get one averaged value: Y of H1/H3/H4, Y of H5/H6/H7,
  X of H1/H2, X of H9/H10.
- Cooler: an exact 75 x 75 square, least-squares fitted (shift + rotation) to the
  four measured centers.

Run:  ~/Documents/stl/shoe-rack/.venv/bin/python measurements_to_dxf.py SHEET SRC_DXF DST_DXF
"""
import math
import re
import sys

import ezdxf
from openpyxl import load_workbook

SHEET, SRC, DST = sys.argv[1:4]
COOLER = 75.0
ROWS_Y = [("H1", "H3", "H4"), ("H5", "H6", "H7")]
COLS_X = [("H1", "H2"), ("H9", "H10")]
# known typos in the sheet: (hole, axis) -> which reading to trust
TYPOS = {("C3", "y"): "b"}   # a = 117.4 can't be right (b = 197.8, span would be 80)

ws = load_workbook(SHEET, data_only=True)["Holes"]
M = {}
for r in range(10, 24):
    name = ws.cell(r, 1).value
    M[name] = dict(xa=ws.cell(r, 6).value, xb=ws.cell(r, 7).value,
                   ya=ws.cell(r, 11).value, yb=ws.cell(r, 12).value,
                   note=ws.cell(r, 16).value or "")
assert len(M) == 14, M.keys()

spans = [m["xb"] - m["xa"] for k, m in M.items() if k[0] == "H"]
d_mount = sum(spans) / len(spans)
cspans = [s for k, m in M.items() if k[0] == "C"
          for s in (m["xb"] - m["xa"], m["yb"] - m["ya"]) if 3.0 < s < 5.0]
d_cool = sum(cspans) / len(cspans)
print(f"mount hole size (avg X b-a): {d_mount:.2f}   cooler hole size: {d_cool:.2f}")


def center(name, axis):
    m = M[name]
    a, b = m[axis + "a"], m[axis + "b"]
    d = d_mount if name[0] == "H" else d_cool
    trust = TYPOS.get((name, axis))
    if trust == "a":
        return a + d / 2
    if trust == "b":
        return b - d / 2
    return (a + b) / 2


P = {}
order = ["H1", "H2", "H5", "H8", "H9", "H10", "H3", "H4", "H6", "H7"]  # refs first
for name in order:
    x, y = center(name, "x"), center(name, "y")
    ref = re.search(r"from\s+(H\d+)", M[name]["note"])
    if ref:  # X was measured from the far wall of another hole
        x += P[ref.group(1)][0] + d_mount / 2
    P[name] = [x, y]
for group in ROWS_Y:
    avg = sum(P[k][1] for k in group) / len(group)
    for k in group:
        P[k][1] = avg
for group in COLS_X:
    avg = sum(P[k][0] for k in group) / len(group)
    for k in group:
        P[k][0] = avg

# cooler: fit an exact square
meas = {k: (center(k, "x"), center(k, "y")) for k in ("C1", "C2", "C3", "C4")}
ideal = {"C1": (-1, -1), "C2": (1, -1), "C3": (1, 1), "C4": (-1, 1)}
cx = sum(p[0] for p in meas.values()) / 4
cy = sum(p[1] for p in meas.values()) / 4
s = c = 0.0
for k, (px, py) in meas.items():
    qx, qy = ideal[k][0] * COOLER / 2, ideal[k][1] * COOLER / 2
    px, py = px - cx, py - cy
    s += qx * py - qy * px
    c += qx * px + qy * py
th = math.atan2(s, c)
print(f"cooler square: center ({cx:.2f}, {cy:.2f}), rotation {math.degrees(th):+.2f} deg")
for k, (ix, iy) in ideal.items():
    qx, qy = ix * COOLER / 2, iy * COOLER / 2
    fx = cx + qx * math.cos(th) - qy * math.sin(th)
    fy = cy + qx * math.sin(th) + qy * math.cos(th)
    mx, my = meas[k]
    print(f"  {k}: measured ({mx:.2f}, {my:.2f}) -> square ({fx:.2f}, {fy:.2f}), "
          f"off by {math.dist((mx, my), (fx, fy)):.2f}")
    P[k] = [fx, fy]

# write the DXF: same entities and order, new centers, labels follow
doc = ezdxf.readfile(SRC)
msp = doc.modelspace()
old = {}
for prefix, layer in (("H", "holes"), ("C", "cooler")):
    for i, e in enumerate(msp.query(f'CIRCLE[layer=="{layer}"]'), 1):
        k = f"{prefix}{i}"
        old[k] = (e.dxf.center.x, e.dxf.center.y)
        e.dxf.center = (round(P[k][0], 2), round(P[k][1], 2))
for t in msp.query('TEXT[layer=="labels"]'):
    k = t.dxf.text
    if k in P:
        dx, dy = P[k][0] - old[k][0], P[k][1] - old[k][1]
        ins = t.dxf.insert
        t.dxf.insert = (ins.x + dx, ins.y + dy)
        if t.dxf.hasattr("align_point"):
            ap = t.dxf.align_point
            t.dxf.align_point = (ap.x + dx, ap.y + dy)
doc.saveas(DST)

print(f"\n{'hole':5}{'old X':>8}{'old Y':>8}{'new X':>8}{'new Y':>8}{'dX':>7}{'dY':>7}")
for k in old:
    (ox, oy), (nx, ny) = old[k], P[k]
    print(f"{k:5}{ox:8.1f}{oy:8.1f}{nx:8.2f}{ny:8.2f}{nx - ox:+7.2f}{ny - oy:+7.2f}")
print("saved", DST)
