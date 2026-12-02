"""Hole-check template for the OptiPlex 7060 MT board.

A thin lattice with a peg at every mounting hole (H1-H10) and cooler hole (C1-C4),
positions read from the DXF. Lay it flat with the pegs up and set the board on it face up,
I/O edge on the side marked "I/O". A peg that pokes through its hole means that hole is right.

Run:  ~/Documents/stl/shoe-rack/.venv/bin/python hole_template.py [dxf] [stl]
"""
import math
import sys
from pathlib import Path

import cadquery as cq
import ezdxf

HERE = Path(__file__).resolve().parent
DXF = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "motherboard_outline_v3.dxf"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "trials" / "hole_template_v3.stl"

PLATE_T = 2.0      # lattice thickness
RIB_W = 6.0        # rib width
BOSS_D = 10.0      # round pad under each peg
PEG_D = 2.5        # passes a ~3.5 mm board hole with ~0.5 mm to spare each way
PEG_H = 6.0        # above the lattice: still pokes through if solder joints prop the board up
PEG_CHAMFER = 0.6  # pointed-ish tip so it finds the hole
LABEL_PAD = (14.0, 7.5)
LABEL_SIZE = 5.0
LABEL_T = 0.6      # raised text height
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

RIBS = [  # outer loop, cooler square, spokes from the square to the loop
    ("H1", "H3"), ("H3", "H4"), ("H4", "H9"), ("H9", "H10"), ("H10", "H8"), ("H8", "H7"),
    ("H7", "H6"), ("H6", "H5"), ("H5", "H2"), ("H2", "H1"),
    ("C1", "C2"), ("C2", "C3"), ("C3", "C4"), ("C4", "C1"),
    ("C1", "H2"), ("C2", "H3"), ("C2", "H9"), ("C3", "H10"), ("C3", "H6"), ("C4", "H5"),
]
# which diagonal each name label sits on, chosen to keep clear of the ribs
LABEL_DIR = {
    "H1": (1, 1), "H2": (1, -1), "H3": (1, 1), "H4": (-1, 1), "H5": (-1, -1),
    "H6": (1, -1), "H7": (-1, -1), "H8": (-1, 1), "H9": (1, -1), "H10": (-1, -1),
    "C1": (1, 1), "C2": (-1, 1), "C3": (-1, -1), "C4": (1, -1),
}


def read_holes(path):
    msp = ezdxf.readfile(path).modelspace()
    pts = {}
    for prefix, layer in (("H", "holes"), ("C", "cooler")):
        for i, e in enumerate(msp.query(f'CIRCLE[layer=="{layer}"]'), 1):
            pts[f"{prefix}{i}"] = (e.dxf.center.x, e.dxf.center.y)
    return pts


def text(s, x, y, angle=0.0):
    return (cq.Workplane("XY").workplane(offset=PLATE_T)
            .transformed(offset=(x, y, 0), rotate=(0, 0, angle))
            .text(s, LABEL_SIZE, LABEL_T, combine=False, fontPath=FONT,
                  halign="center", valign="center"))


def build(P):
    pts = list(P.values())
    body = cq.Workplane("XY").pushPoints(pts).circle(BOSS_D / 2).extrude(PLATE_T)
    for a, b in RIBS:
        (x1, y1), (x2, y2) = P[a], P[b]
        length = math.dist(P[a], P[b])
        ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
        rib = (cq.Workplane("XY").pushPoints([((x1 + x2) / 2, (y1 + y2) / 2)])
               .slot2D(length + RIB_W, RIB_W, ang).extrude(PLATE_T))
        body = body.union(rib)
    w, h = LABEL_PAD
    for name, (x, y) in P.items():
        dx, dy = LABEL_DIR[name]
        cx, cy = x + dx * 9.5, y + dy * 7.0
        body = body.union(cq.Workplane("XY").center(cx, cy).rect(w, h).extrude(PLATE_T))
        body = body.union(text(name, cx, cy))
    # "I/O" marker on the rib along the I/O side, reading bottom to top
    (x1, y1), (x2, y2) = P["H2"], P["H5"]
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
    body = body.union(cq.Workplane("XY").center(mx, my).transformed(rotate=(0, 0, ang))
                      .rect(22.0, 10.0).extrude(PLATE_T))
    body = body.union(text("I/O", mx, my, ang))
    pegs = (cq.Workplane("XY").workplane(offset=PLATE_T).pushPoints(pts)
            .circle(PEG_D / 2).extrude(PEG_H).faces(">Z").edges().chamfer(PEG_CHAMFER))
    return body.union(pegs)


if __name__ == "__main__":
    P = read_holes(DXF)
    assert len(P) == 14, sorted(P)
    part = build(P)
    solid = part.val()
    bb = solid.BoundingBox()
    print(f"solids: {len(part.solids().vals())}  volume: {solid.Volume() / 1000:.1f} cm3")
    print(f"size: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm  "
          f"(x {bb.xmin:.1f}..{bb.xmax:.1f}, y {bb.ymin:.1f}..{bb.ymax:.1f})")
    cq.exporters.export(part, str(OUT), tolerance=0.02, angularTolerance=0.1)
    print("saved", OUT)
