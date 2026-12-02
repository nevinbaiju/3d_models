#!/usr/bin/env python3
"""Overnight plate: two stacked trays plus 5 standard and 4 short legs.

PLA throughout, with a PETG interface where supports touch the upper tray.
PETG does not bond to PLA, which is what makes the supports peel off.

The upper tray is shifted so its bars sit over the lower tray's openings and
most supports can stand on the bed instead of on the lower tray.

Usage: stack.py [support_type] [output_name]
"""
import re
import sys
import zipfile

import numpy as np
import trimesh

import slice as slicer

OUT = slicer.OUT
PLATES = slicer.PLATES

UPPER_SHIFT = (7.0, 12.0)  # mm, moves the upper tray's bars off the lower tray's
Z_GAP = 1.0                # air gap above the lower tray's boss tops
TRAY_H = 24.0
LEG_X = 153.0              # legs run along X, to the right of the trays
LEG_PITCH = 12.0
NORMAL_LEGS = 5
SHORT_LEGS = 4
GROUP_GAP = 12.0           # visible gap between the two leg lengths

PETG = "Bambu PETG HF @BBL P2S 0.4 nozzle"

SUPPORT = {
    "enable_support": "1",
    "support_on_build_plate_only": "0",
    "support_filament": "1",
    "support_interface_filament": "2",
    "support_top_z_distance": "0",
    "support_bottom_z_distance": "0",
    "support_interface_top_layers": "2",
    "support_interface_bottom_layers": "2",
    "support_interface_spacing": "0",
    "independent_support_layer_height": "0",
    "support_base_pattern_spacing": "4",
    "wipe_tower_x": ["195"],
    "wipe_tower_y": ["175"],
}


def lay_leg(mesh, y):
    """Turn a leg to run along X and place it, keeping it flat on the bed."""
    turned = mesh.copy()
    turned.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1]))
    low = turned.bounds[0]
    turned.apply_translation([LEG_X - low[0], y - low[1], -low[2]])
    return turned


def build_plate():
    tray = trimesh.load(OUT / "tray.stl")
    leg = trimesh.load(OUT / "leg.stl")
    short = trimesh.load(OUT / "top_leg.stl")

    upper = tray.copy()
    upper.apply_translation([UPPER_SHIFT[0], UPPER_SHIFT[1], TRAY_H + Z_GAP])
    parts = [tray, upper]

    y = 0.0
    for _ in range(NORMAL_LEGS):
        parts.append(lay_leg(leg, y))
        y += LEG_PITCH
    y += GROUP_GAP
    for _ in range(SHORT_LEGS):
        parts.append(lay_leg(short, y))
        y += LEG_PITCH

    plate = trimesh.util.concatenate(parts)
    path = OUT / "overnight_stack.stl"
    plate.export(path)
    print("plate size", np.round(plate.extents, 1), "shells", len(plate.split(only_watertight=False)))
    return path


def report(path):
    with zipfile.ZipFile(path) as z:
        info = z.read("Metadata/slice_info.config").decode()
        gcode = z.read("Metadata/plate_1.gcode").decode()
    secs = float(re.search(r'key="prediction" value="(\d+)"', info).group(1))
    print(f"{path.name}: {secs / 3600:.2f} h")
    for match in re.finditer(r"<filament [^>]*>", info):
        tag = match.group(0)
        print("  ", " ".join(re.findall(r'(?:type|used_g|used_m)="[^"]*"', tag)))
    print("   warnings", re.findall(r'<warning msg="([^"]+)"', info))
    print("   outside plate", re.findall(r'key="outside" value="([^"]+)"', info))
    print("   filament changes", len(re.findall(r"^M620 S\d+A?", gcode, re.M)))
    layers = []
    current = 0.0
    tool = None
    for line in gcode.splitlines():
        if line.startswith("; Z_HEIGHT:"):
            current = float(line.split(":")[1])
        change = re.match(r"^T(\d+)$", line)
        if change and int(change.group(1)) < 16:
            tool = int(change.group(1))
            layers.append((current, tool))
    print("   tool changes at z:", layers)


def main():
    support_type = sys.argv[1] if len(sys.argv) > 1 else "normal(auto)"
    name = sys.argv[2] if len(sys.argv) > 2 else "overnight_stack"
    plate = build_plate()
    PLATES.mkdir(parents=True, exist_ok=True)
    work = OUT / "slice_profiles"
    work.mkdir(exist_ok=True)

    machine = slicer.write_profile("machine", slicer.MACHINE)
    process = slicer.write_profile(
        "process", slicer.PROCESS, {**slicer.OVERRIDES, **SUPPORT, "support_type": support_type}
    )
    pla = slicer.write_profile("filament", slicer.FILAMENT, {"filament_colour": ["#00AE42"]})
    second = work / "filament_petg.json"
    petg = slicer.resolve("filament", PETG)
    petg.update({"from": "system", "name": PETG, "filament_colour": ["#F4EE2A"]})
    second.write_text(slicer.json.dumps(petg, indent=1))

    target = PLATES / f"{name}.3mf"
    target.unlink(missing_ok=True)
    proc = slicer.run_in_app(
        "bambu-studio",
        "--load-settings", f"{machine};{process}",
        "--load-filaments", f"{pla};{second}",
        "--curr-bed-type", slicer.BED,
        "--allow-mix-temp",
        "--arrange", "0",
        "--orient", "0",
        "--slice", "0",
        "--export-3mf", str(target),
        str(plate),
        check=False,
    )
    if not target.exists():
        print("FAILED, exit", proc.returncode)
        print(proc.stdout[-2500:], proc.stderr[-1500:])
        return
    report(target)


if __name__ == "__main__":
    main()
