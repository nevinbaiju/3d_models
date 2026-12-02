#!/usr/bin/env python3
"""Slice the plates with the installed Bambu Studio flatpak, P2S 0.4 nozzle.

Reads the stock profiles out of the flatpak, resolves their inheritance, applies
OVERRIDES, then writes one sliced 3MF per plate plus a time and filament report.
"""
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "out"
WORK = OUT / "slice_profiles"
PLATES = OUT / "plates"
APP = "com.bambulab.BambuStudio"
BBL = "/app/share/BambuStudio/profiles/BBL"

MACHINE = "Bambu Lab P2S 0.4 nozzle"
PROCESS = "0.20mm Standard @BBL P2S"
FILAMENT = "Bambu PLA Basic @BBL P2S"
BED = "Textured PEI Plate"

OVERRIDES = {
    "wall_loops": "3",
    "sparse_infill_density": "10%",
    "sparse_infill_pattern": "gyroid",
    "top_shell_layers": "3",
    "bottom_shell_layers": "2",
    "enable_support": "0",
    "brim_type": "no_brim",
}

JOBS = {
    "tier_tray_plus_3_legs": ["tray.stl", "leg.stl", "leg.stl", "leg.stl"],
    "fit_test": ["fit_test.stl", "fit_test_plug.stl"],
    "top_layer": ["tray.stl", "top_leg.stl", "top_leg.stl", "top_leg.stl", "top_leg.stl"],
}


def run_in_app(*args, check=True):
    cmd = ["flatpak", "run", f"--filesystem={ROOT}", "--command=" + args[0], APP, *args[1:]]
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def read_profile(kind, name):
    path = f"{BBL}/{kind}/{name}.json"
    return json.loads(run_in_app("cat", path).stdout)


def resolve(kind, name):
    data = read_profile(kind, name)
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
    path = WORK / f"{kind}.json"
    path.write_text(json.dumps(data, indent=1))
    return path


def report(path):
    with zipfile.ZipFile(path) as z:
        info = z.read("Metadata/slice_info.config").decode()
    secs = float(re.search(r'key="prediction" value="(\d+)"', info).group(1))
    grams = float(re.search(r'key="weight" value="([\d.]+)"', info).group(1))
    warnings = re.findall(r'<warning msg="([^"]+)"', info)
    print(f"{path.name}: {secs / 3600:.2f} h, {grams:.1f} g, warnings={warnings}")
    return secs, grams


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    PLATES.mkdir(parents=True, exist_ok=True)
    machine = write_profile("machine", MACHINE)
    process = write_profile("process", PROCESS, OVERRIDES)
    filament = write_profile("filament", FILAMENT)

    results = {}
    # Optional job names on the command line limit which plates get rewritten.
    for name in sys.argv[1:] or JOBS:
        stls = JOBS[name]
        target = PLATES / f"{name}.3mf"
        proc = run_in_app(
            "bambu-studio",
            "--load-settings", f"{machine};{process}",
            "--load-filaments", str(filament),
            "--curr-bed-type", BED,
            "--arrange", "1",
            "--orient", "0",
            "--slice", "0",
            "--export-3mf", str(target),
            *[str(OUT / s) for s in stls],
            check=False,
        )
        if not target.exists():
            print(name, "FAILED, exit", proc.returncode)
            print(proc.stdout[-1500:], proc.stderr[-1500:])
            continue
        results[name] = report(target)

    if "tier_tray_plus_3_legs" in results:
        secs, grams = results["tier_tray_plus_3_legs"]
        print(f"whole rack (4 plates): {4 * secs / 3600:.1f} h, {4 * grams:.0f} g")


if __name__ == "__main__":
    main()
