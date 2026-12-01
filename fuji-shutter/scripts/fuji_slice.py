#!/usr/bin/env python3
"""Make MakerWorld print-profile 3MFs (all four parts on one plate) with the
Bambu Studio flatpak CLI, P2S 0.4 nozzle.

Parts are turned to their print orientation first:
  collar   - top face (with the lever) down, plug up   -> flipped
  plunger  - wide stem end down, thin tip up           -> flipped
  cap      - socket side down                          -> as modelled
  retainer - glue side down                            -> as modelled

Print-in-place mode (--pip): both pip_unit gap variants on one plate (already
exported upside down), 0.08 mm layers and the accuracy settings.

Usage: python -B fuji_slice.py [--pip] [work_dir]
  Reads the STLs from and writes the 3MFs to the project folder (one level up
  from scripts/). work_dir holds the oriented STLs and resolved profiles
  (default: a temp folder).
"""
import json
import re
import subprocess
import tempfile
import sys
import zipfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuji_shutter as F  # noqa: E402  (only for whether the pip print needs supports)

ROOT = Path(__file__).resolve().parent.parent   # project folder
PIP = "--pip" in sys.argv
_args = [a for a in sys.argv[1:] if a != "--pip"]
WORK = Path(_args[0]).resolve() if _args else Path(tempfile.gettempdir()) / "fuji_slice_work"
APP = "com.bambulab.BambuStudio"
BBL = "/app/share/BambuStudio/profiles/BBL"

MACHINE = "Bambu Lab P2S 0.4 nozzle"
PROCESS = "0.12mm High Quality @BBL P2S"
BED = "Textured PEI Plate"
FILAMENTS = {
    "PLA": "Bambu PLA Basic @BBL P2S",
    "PETG": "Bambu PETG HF @BBL P2S 0.4 nozzle",
}

OVERRIDES = {
    "wall_loops": "4",
    "sparse_infill_density": "100%",
    "sparse_infill_pattern": "zig-zag",
    "enable_support": "0",
    "brim_type": "outer_only",
    "brim_width": "3",
}

PARTS = [("collar", True), ("plunger", True), ("cap", False), ("retainer", False)]

# ---- print-in-place: accuracy profile ----
PIP_PROCESS = "0.08mm High Quality @BBL P2S"
PIP_OVERRIDES = {
    "initial_layer_print_height": "0.16",
    "initial_layer_line_width": "0.42",      # stock 0.5 spreads into the 0.3 mm gaps
    "elefant_foot_compensation": "0.15",
    "xy_hole_compensation": "0", "xy_contour_compensation": "0",   # pin holes fit as is
    "wall_generator": "arachne",
    "seam_position": "back", "seam_slope_type": "none",
    "enable_arc_fitting": "0",
    "outer_wall_speed": ["30"] * 3, "inner_wall_speed": ["60"] * 3,
    "small_perimeter_speed": ["20"] * 3, "small_perimeter_threshold": ["6"] * 3,
    "outer_wall_acceleration": ["1000"] * 3,
    "wall_loops": "4", "sparse_infill_density": "100%", "sparse_infill_pattern": "zig-zag",
    "brim_type": "no_brim",
    # on only when the plunger head sticks out past the collar as printed
    "enable_support": "1" if F.PIP_NEEDS_SUPPORT else "0", "support_type": "normal(auto)",
    "support_on_build_plate_only": "1",      # never inside the pocket / gaps
    "support_threshold_angle": "30",         # leaves the 45 deg cones alone
    "support_top_z_distance": "0.16", "support_object_xy_distance": "0.8",  # clear of the chamfered plunger head
    "support_interface_top_layers": "3", "support_interface_spacing": "0.3",
}
PIP_FILAMENTS = {"PLA": "Bambu PLA Basic @BBL P2S"}
PIP_FIL_OVERRIDES = {"slow_down_layer_time": ["12"]}
# STLs are already upside down; spread out so each layer gets time to cool
PIP_PARTS = [("pip_unit_G0.30", (108, 128)), ("pip_unit_G0.35", (148, 128))]


def run_in_app(*args, check=True):
    cmd = ["flatpak", "run", f"--filesystem={ROOT}", f"--filesystem={WORK}",
           "--command=" + args[0], APP, *args[1:]]
    WORK.mkdir(parents=True, exist_ok=True)
    return subprocess.run(cmd, capture_output=True, text=True, check=check, cwd=WORK)  # CLI drops result.json in cwd


def resolve(kind, name):
    data = json.loads(run_in_app("cat", f"{BBL}/{kind}/{name}.json").stdout)
    parent = data.get("inherits")
    merged = resolve(kind, parent) if parent else {}
    merged.update(data)
    merged.pop("inherits", None)
    return merged


def write_profile(kind, name, extra=None):
    data = resolve(kind, name)
    data.update(extra or {})
    data["from"] = "system"
    data["name"] = name
    path = WORK / f"{kind}_{re.sub(r'[^A-Za-z0-9]+', '_', name)}.json"
    path.write_text(json.dumps(data, indent=1))
    return path


def oriented_parts():
    paths = []
    for name, flip in PARTS:
        m = trimesh.load(ROOT / f"{name}.stl")
        if flip:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
        m.apply_translation([0, 0, -m.bounds[0][2]])
        out = WORK / f"{name}.stl"
        m.export(out)
        paths.append(out)
    return paths


def placed_pip_parts():
    paths = []
    for name, (x, y) in PIP_PARTS:
        m = trimesh.load(ROOT / f"{name}.stl")
        c = (m.bounds[0] + m.bounds[1]) / 2
        m.apply_translation([x - c[0], y - c[1], -m.bounds[0][2]])
        out = WORK / f"{name}.stl"
        m.export(out)
        paths.append(out)
    return paths


def report(path):
    with zipfile.ZipFile(path) as z:
        info = z.read("Metadata/slice_info.config").decode()
    secs = float(re.search(r'key="prediction" value="(\d+)"', info).group(1))
    grams = float(re.search(r'key="weight" value="([\d.]+)"', info).group(1))
    warnings = re.findall(r'<warning msg="([^"]+)"', info)
    print(f"{path.name}: {secs / 60:.0f} min, {grams:.2f} g, warnings={warnings}")


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    stls = placed_pip_parts() if PIP else oriented_parts()
    machine = write_profile("machine", MACHINE)
    process = write_profile("process", *((PIP_PROCESS, PIP_OVERRIDES) if PIP else (PROCESS, OVERRIDES)))
    for label, fil_name in (PIP_FILAMENTS if PIP else FILAMENTS).items():
        filament = write_profile("filament", fil_name, PIP_FIL_OVERRIDES if PIP else None)
        stem = "fuji_x100v_shutter_pip" if PIP else "fuji_x100v_shutter"
        target = ROOT / f"{stem}_{label}_P2S.3mf"
        proc = run_in_app(
            "bambu-studio",
            "--load-settings", f"{machine};{process}",
            "--load-filaments", str(filament),
            "--curr-bed-type", BED,
            "--arrange", "0" if PIP else "1",
            "--orient", "0",
            "--slice", "0",
            "--export-3mf", str(target),
            *[str(s) for s in stls],
            check=False,
        )
        if not target.exists():
            print(label, "FAILED, exit", proc.returncode)
            print(proc.stdout[-1500:], proc.stderr[-1500:])
            continue
        report(target)


if __name__ == "__main__":
    main()
