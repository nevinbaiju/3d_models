"""Cheap fit tests cut straight from the real parts, so each one fits exactly like the part.

  trials/fit_rail_and_thinkcentre_front.stl
      The ThinkCentre mount's front plate, 2 mm thick instead of 4. Bolt it on the front rails:
      checks the ear slots against the rail holes (same slots as the patch panel and switch
      tray), and hold the Tiny's front up to the 179.5 x 35 window.
  trials/fit_thinkcentre_width.stl
      A 10 mm slice of the mount's side walls and floor ledges, tied by a thin bar under the
      ledges. Set the Tiny in it: checks the 179.5 width and that it sits on the ledges.
  trials/fit_switch_width.stl
      A 10 mm slice of the switch tray's floor and side walls. Set the switch in it: checks
      the 159 width between the walls.
  (trials/keystone_fit_test.stl, from keystone_fit_test.py, is the patch panel's test.)

Run:  ~/Documents/stl/archives/shoe-rack/.venv/bin/python -B fit_tests.py
"""
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh

import switch_tray
import thinkcentre_mount as tcm

HERE = Path(__file__).resolve().parent
OUT = HERE / "trials"


def report(name, m):
    print(f"{name}: {np.round(m.extents, 1)}, {m.volume / 1000:.1f} cm3, "
          f"watertight {m.is_watertight}, bodies {len(m.split())}")


def save(name, m):
    m.apply_translation(-m.bounds[0])
    report(name, m)
    m.export(OUT / f"{name}.stl")


if __name__ == "__main__":
    mount = tcm.build(trimesh.load(tcm.REF))
    # front plate, 2 mm: ears, slots and window exactly as the mount
    front = mount.intersection(tcm.box(-200, 200, -50, 50, 0, 2.0), engine="manifold")
    front.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 4, (0, 0, 1)))
    save("fit_rail_and_thinkcentre_front", front)

    # 10 mm slice of the walls + ledges, 60-70 mm behind the front; +y is the floor side
    sl = mount.intersection(tcm.box(-200, 200, -50, 50, 60.0, 70.0), engine="manifold")
    ledge_top = 17.5                     # the Tiny sits on y = 17.5 (floor side is +y)
    bar = tcm.box(-80, 80, ledge_top + 2.0, tcm.H / 2, 60.0, 62.0)
    sl = sl.union(bar, engine="manifold")
    save("fit_thinkcentre_width", sl)

    # switch tray: floor + side walls, 30-40 mm behind the front face
    t = switch_tray.tray().intersect(cq.Workplane("XY").box(400, 10, 100, centered=(True, False, False))
                                     .translate((0, 30, -1)))
    t = t.rotate((0, 0, 0), (1, 0, 0), 90)       # slice face down
    p = OUT / "fit_switch_width.stl"
    cq.exporters.export(t, str(p), tolerance=0.02, angularTolerance=0.1)
    save("fit_switch_width", trimesh.load(p))
