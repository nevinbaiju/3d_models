#!/usr/bin/env python3
"""Boot version of the rack: same joints and socket fit, taller legs, wider gap.

Writes to out/boots/ and leaves the shoe rack's files alone.
A pair of boots needs 2 trays and 4 legs, so there are two plates:
boot_tray_plus_4_legs.3mf and boot_tray.3mf.
"""
import cadquery as cq

import rack
import slice as slicer

BOOT_HEIGHT = 7 * 25.4
BOOT_WIDTH = 4.8 * 25.4
BOOT_GAP = BOOT_WIDTH + 3.0   # clear width between the legs, same slack as the shoe rack
HEAD_SLACK = 4.0              # so a boot slides in without being pressed

rack.GAP = BOOT_GAP
rack.WIDTH = BOOT_GAP + 2 * rack.BOSS
rack.PITCH = BOOT_HEIGHT + HEAD_SLACK + rack.RIB_H
rack.LEG_EXPOSED = rack.PITCH - rack.BOSS_H
rack.LEG_TOTAL = rack.LEG_EXPOSED + 2 * rack.PLUG_LEN

OUT = rack.OUT / "boots"
JOBS = {
    "boot_tray_plus_4_legs": ["boot_tray.stl"] + ["boot_leg.stl"] * 4,
    "boot_tray": ["boot_tray.stl"],
}


def check_joints(tray, leg):
    inset = rack.SOCKET_OFFSET + rack.FIT
    standing = leg.rotate((0, 0, 0), (1, 0, 0), 90).mirror("XZ").translate(
        (inset, inset, rack.BOSS_H - rack.PLUG_LEN))
    upper = tray.translate((0, 0, rack.PITCH))
    for label, other in (("lower", tray), ("upper", upper)):
        try:
            volume = other.intersect(standing).val().Volume()
        except Exception:
            volume = 0.0
        print(f"leg overlap with {label} tray: {volume:.4f} mm3")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tray = rack.make_tray()
    leg = rack.make_leg(exposed=rack.LEG_EXPOSED)
    for name, part in (("boot_tray", tray), ("boot_leg", leg)):
        cq.exporters.export(part, str(OUT / f"{name}.stl"), tolerance=0.02, angularTolerance=0.2)
        cq.exporters.export(part, str(OUT / f"{name}.step"))

    clear = rack.PITCH - rack.RIB_H
    print(f"tray {rack.WIDTH:.1f} x {rack.DEPTH:.0f} mm ({rack.WIDTH / 25.4:.2f} x {rack.DEPTH / 25.4:.2f} in)")
    print(f"gap {rack.GAP:.1f} mm, leg {rack.LEG_TOTAL:.1f} mm ({rack.LEG_TOTAL / 25.4:.2f} in)")
    print(f"tray spacing {rack.PITCH:.1f} mm, boot clearance {clear:.1f} mm ({clear / 25.4:.2f} in)")
    print(f"frame height {rack.PITCH + rack.BOSS_H:.1f} mm ({(rack.PITCH + rack.BOSS_H) / 25.4:.2f} in)")
    for shelf in (400.0, 16 * 25.4):
        room = shelf - rack.PITCH - rack.RIB_H
        print(f"{shelf:.0f} mm shelf: top boot room {room:.1f} mm ({room / 25.4:.2f} in)")
    check_joints(tray, leg)

    machine = slicer.write_profile("machine", slicer.MACHINE)
    process = slicer.write_profile("process", slicer.PROCESS, slicer.OVERRIDES)
    filament = slicer.write_profile("filament", slicer.FILAMENT)
    for name, stls in JOBS.items():
        target = OUT / f"{name}.3mf"
        target.unlink(missing_ok=True)
        proc = slicer.run_in_app(
            "bambu-studio",
            "--load-settings", f"{machine};{process}",
            "--load-filaments", str(filament),
            "--curr-bed-type", slicer.BED,
            "--arrange", "1",
            "--orient", "0",
            "--slice", "0",
            "--export-3mf", str(target),
            *[str(OUT / s) for s in stls],
            check=False,
        )
        if not target.exists():
            print(name, "FAILED, exit", proc.returncode, proc.stdout[-1500:], proc.stderr[-1500:])
            continue
        slicer.report(target)


if __name__ == "__main__":
    main()
