#!/usr/bin/env python3
"""Stack copies of an STL with a peel-off PETG layer shaped like the part's underside.

Every seam lands on a layer boundary, because the layer height is chosen so the
part is a whole number of layers. Slices with the Bambu Studio flatpak and reports
the swaps, any layer that holds both filaments, and what the slicer prints around
the interface. Open the output 3MF in the GUI.

Usage: make_stack.py part.stl [--count N] [--interface-layers 2] [--set KEY=VALUE]
"""
import argparse
import json
import math
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parent
APP = "com.bambulab.BambuStudio"
BBL = "/app/share/BambuStudio/profiles/BBL"
MACHINE = "Bambu Lab P2S 0.4 nozzle"
PROCESS = "0.20mm Standard @BBL P2S"
PLA = "Bambu PLA Basic @BBL P2S"
PETG = "Bambu PETG HF @BBL P2S 0.4 nozzle"
BED = "Textured PEI Plate"
TARGET_LAYER = 0.2
PLATE_FILAMENT, INTERFACE_FILAMENT = 1, 2


def run_in_app(*args, roots=()):
    mounts = [f"--filesystem={r}" for r in (ROOT, *roots)]
    cmd = ["flatpak", "run", *mounts, "--command=" + args[0], APP, *args[1:]]
    # The CLI drops a result.json into its working directory, so keep that out of the project.
    return subprocess.run(cmd, capture_output=True, text=True, cwd=tempfile.gettempdir())


def resolve(kind, name):
    data = json.loads(run_in_app("cat", f"{BBL}/{kind}/{name}.json").stdout)
    parent = data.get("inherits")
    merged = resolve(kind, parent) if parent else {}
    merged.update(data)
    merged.pop("inherits", None)
    return merged


def write_profile(path, kind, name, extra=None):
    data = resolve(kind, name)
    for key, value in (extra or {}).items():
        # Speeds and similar settings are stored as lists, one entry per print mode.
        data[key] = [value] * len(data[key]) if isinstance(data.get(key), list) else value
    data.update({"from": "system", "name": name})
    path.write_text(json.dumps(data, indent=1))
    return str(path)


def bottom_footprint(part, thickness):
    """A flat sheet with the part's bottom outline, so the next part sits fully on it."""
    section = part.section(plane_origin=[0, 0, part.bounds[0][2] + 1e-3], plane_normal=[0, 0, 1])
    planar, to_3d = section.to_2D()
    sheets = [trimesh.creation.extrude_polygon(p, thickness) for p in planar.polygons_full]
    sheet = trimesh.util.concatenate(sheets)
    sheet.apply_transform(to_3d)
    sheet.apply_translation([0, 0, -sheet.bounds[0][2]])
    return sheet


def build_parts(part, count, layer, interface_layers):
    part = part.copy()
    part.apply_translation(-part.bounds[0])
    thickness = interface_layers * layer
    sheet = bottom_footprint(part, thickness)
    sheet.apply_translation(part.bounds[0] - sheet.bounds[0])
    pitch = part.extents[2] + thickness
    parts = []
    for i in range(count):
        plate = part.copy()
        plate.apply_translation([0, 0, i * pitch])
        parts.append((f"plate_{i + 1}", plate, PLATE_FILAMENT))
        if i < count - 1:
            spacer = sheet.copy()
            spacer.apply_translation([0, 0, i * pitch + part.extents[2]])
            parts.append((f"interface_{i + 1}", spacer, INTERFACE_FILAMENT))
    return parts, pitch


def assign_filaments(source, target, parts):
    """--assemble keeps the positions, so only the part filaments need setting."""
    by_name = {f"{label}.stl": filament for label, _, filament in parts}

    def set_part(match):
        name = re.search(r'key="name" value="([^"]+)"', match.group(0)).group(1)
        return re.sub(r'(key="extruder" value=")\d+', rf"\g<1>{by_name[name]}", match.group(0))

    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zout:
        for name in zin.namelist():
            data = zin.read(name)
            if name == "Metadata/model_settings.config":
                data = re.sub(r"<part .*?</part>", set_part, data.decode(), flags=re.S).encode()
            elif name == "Metadata/project_settings.config":
                config = json.loads(data)
                config["flush_volumes_matrix"] = ["0", "280", "280", "0"]
                config["flush_volumes_vector"] = ["140"] * 4
                config["filament_colour"] = ["#00AE42", "#F4EE2A"]
                config["filament_map"] = ["1", "1"]
                data = json.dumps(config, indent=1).encode()
            zout.writestr(name, data)


def read_layers(gcode):
    """Model extrusion per layer: tools used, mm of line by feature, and travels."""
    z_now, tool, feature, x, y = 0.0, 0, None, None, None
    layers, swaps, tower_top = {}, [], 0.0
    for line in gcode.splitlines():
        if line.startswith("; Z_HEIGHT:"):
            z_now = round(float(line.split(":")[1]), 3)
        elif line.startswith("; CHANGE_LAYER") or line.startswith("M620 S"):
            feature = None
        elif line.startswith("; FEATURE:"):
            feature = line.split(":", 1)[1].strip()
        elif match := re.match(r"^T(\d+)$", line):
            new_tool = int(match.group(1))
            if new_tool < 16:
                if new_tool != tool:
                    swaps.append((z_now, new_tool))
                tool, feature = new_tool, None
        elif line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            new_x = re.search(r" X(-?[\d.]+)", line)
            new_y = re.search(r" Y(-?[\d.]+)", line)
            extrude = re.search(r" E(-?[\d.]+)", line)
            old = (x, y)
            x = float(new_x.group(1)) if new_x else x
            y = float(new_y.group(1)) if new_y else y
            step = math.hypot(x - old[0], y - old[1]) if None not in (*old, x, y) else 0.0
            if not feature:
                continue
            if "tower" in feature.lower():
                if extrude and float(extrude.group(1)) > 0:
                    tower_top = max(tower_top, z_now)
                continue
            layer = layers.setdefault(z_now, {"tools": set(), "features": {}, "travels": 0})
            if extrude and float(extrude.group(1)) > 0 and step > 0:
                layer["tools"].add(tool)
                layer["features"][feature] = layer["features"].get(feature, 0.0) + step
            elif not extrude and step > 1.0:
                layer["travels"] += 1
    return layers, swaps, tower_top


def report(path):
    with zipfile.ZipFile(path) as z:
        info = z.read("Metadata/slice_info.config").decode()
        gcode = z.read("Metadata/plate_1.gcode").decode()
    layers, swaps, tower_top = read_layers(gcode)
    names = {0: "PLA", 1: "PETG"}
    used = re.findall(r'<filament [^>]*type="(\w+)"[^>]*used_g="([\d.]+)"', info)
    secs = float(re.search(r'key="prediction" value="(\d+)"', info).group(1))
    mixed = sorted(z for z, layer in layers.items() if len(layer["tools"]) > 1)
    print(f"  time {secs / 3600:.2f} h, filament {used}, prime tower top z={tower_top}")
    print(f"  swaps {len(swaps)}: {[(z, names[t]) for z, t in swaps]}")
    print(f"  layers with both filaments: {mixed if mixed else 'none'}")

    # The interface and the layer above it are where the print goes wrong, if it does.
    heights = sorted(layers)
    petg = [z for z in heights if 1 in layers[z]["tools"]]
    if petg:
        band = [z for z in heights if petg[0] <= z <= petg[0] + 1.0]
        last = next(i for i, z in enumerate(band) if z in petg and (i + 1 == len(band) or band[i + 1] not in petg))
        for z in band[: last + 2]:
            layer = layers[z]
            who = "PETG" if 1 in layer["tools"] else "PLA"
            parts = ", ".join(f"{k} {v:.0f}" for k, v in sorted(layer["features"].items(), key=lambda t: -t[1]))
            print(f"  z={z:<7} {who:<4} travels {layer['travels']:>2} | {parts} (mm)")
    return {"swaps": len(swaps), "mixed": mixed, "hours": secs / 3600, "used": used}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("part", type=Path)
    ap.add_argument("--count", type=int, default=2)
    ap.add_argument("--interface-layers", type=int, default=2)
    ap.add_argument("--layer", type=float, help="force a layer height instead of fitting it")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="override any process setting, for example top_surface_pattern=concentric")
    ap.add_argument("--reverse-order", action="store_true", help="test: list the parts backwards")
    ap.add_argument("--out", type=Path, help="output 3MF")
    args = ap.parse_args()

    part = trimesh.load(args.part)
    height = part.extents[2]
    layer = args.layer or round(height / round(height / TARGET_LAYER), 4)
    parts, pitch = build_parts(part, args.count, layer, args.interface_layers)
    print(f"{args.part.name}: height {height:.3f} mm, {height / layer:.2f} layers at {layer} mm, pitch {pitch:.3f} mm")
    if args.reverse_order:
        parts.reverse()

    out = (args.out or ROOT / "out" / f"{args.part.stem}_{args.count}high.3mf").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        work = Path(tmp)
        files = []
        for label, mesh, _ in parts:
            files.append(work / f"{label}.stl")
            mesh.export(files[-1])
        machine = write_profile(work / "machine.json", "machine", MACHINE)
        process = write_profile(work / "process.json", "process", PROCESS, {
            "layer_height": str(layer),
            "initial_layer_print_height": str(layer),
            "enable_support": "0",
            "brim_type": "no_brim",
            **dict(item.split("=", 1) for item in args.set),
        })
        pla = write_profile(work / "pla.json", "filament", PLA)
        petg = write_profile(work / "petg.json", "filament", PETG)
        settings = ("--load-settings", f"{machine};{process}", "--load-filaments", f"{pla};{petg}",
                    "--curr-bed-type", BED, "--allow-mix-temp")
        raw = work / "raw.3mf"
        result = run_in_app("bambu-studio", *settings, "--assemble", "--export-3mf", str(raw),
                            *map(str, files), roots=(out.parent,))
        if not raw.exists():
            raise SystemExit(f"assemble failed: {result.stdout[-800:]}{result.stderr[-400:]}")
        assign_filaments(raw, out, parts)
        # Check a throwaway sliced copy. A CLI re-export shifts the part "matrix" field,
        # so the project you open stays the clean, unsliced one.
        check = work / "check.3mf"
        result = run_in_app("bambu-studio", *settings, "--slice", "0", "--export-3mf", str(check),
                            str(out), roots=(out.parent,))
        if not check.exists():
            raise SystemExit(f"slice failed (exit {result.returncode}): {result.stdout[-800:]}")
        print(f"  wrote {out}, stack height {max(m.bounds[1][2] for _, m, _ in parts):.2f} mm")
        report(check)

    sheet = bottom_footprint(part, args.interface_layers * layer)
    sheet_path = out.parent / f"{args.part.stem}_interface.stl"
    sheet.export(sheet_path)
    print(f"  interface for building by hand: {sheet_path}")


if __name__ == "__main__":
    main()
