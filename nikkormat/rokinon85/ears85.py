"""Meter-coupling fork ("rabbit ears") for Rokinon 85mm f/1.4 on Nikkormat FTn.

Screwless push-fit band on the aperture ring's 62 mm rear step, keyed against the
ledge on the ring past f/22 (same idea as the reference 50mm f/1.4 D adapter).

Coordinates: z = lens axis, z=0 at the lens's base (mounting face), +z toward the front.
+y = 12 o'clock (fork, centred on the f/5.6 mark). Viewed from the rear, the scale runs
5.6 -> 8 -> 11 -> 16 -> 22 toward +x, so the key sits clockwise of +y (angle < 90 deg).
All mm. Print with the z=11 face (front, against the 62->64 step) on the bed.
"""
import math
import sys
import cadquery as cq

# --- measured (user, 2026-11-22) ---
RING_D = 62.0                  # aperture ring rear section diameter (band sits here)
RING_Z0, RING_Z1 = 8.0, 11.0   # rear section spans 8..11 mm from lens base
PIN_D = 2.0
PIN_NEAR_R = RING_D / 2 + 2.5  # pin's near side, 33.5 from axis
KEY_CHORD = 37.5               # straight line from the 5.6 mark to the ledge, on the 62 ring

# --- design ---
FIT = 0.0            # band ID = ring diameter: snug push fit
WALL = 1.2
BAND_Z0 = RING_Z0 + 0.2
TOP = RING_Z1        # front face, prints on the bed
SLOT_W = 2.3         # pin 2.0 + play
TINE_T = 2.0
FORK_Z0 = 4.0        # tines reach back to here (>= 1.4 clearance from camera)
FORK_R_OUT = 37.5
SLOT_R_IN = PIN_NEAR_R - 0.5   # slot bottom
KEY_DEPTH = 1.5      # inward from the band's ID (user)
KEY_W = 3.0          # along the ring

r_in = (RING_D + FIT) / 2
r_out = r_in + WALL
key_angle = 2 * math.degrees(math.asin(KEY_CHORD / 2 / (RING_D / 2)))   # from the fork


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


band = (cq.Workplane("XY").workplane(offset=BAND_Z0)
        .circle(r_out).circle(r_in).extrude(TOP - BAND_Z0))

# fork at +y: U shape, open outward and toward the camera
fork_half = SLOT_W / 2 + TINE_T
fork = box(-fork_half, fork_half, r_in + 0.6, FORK_R_OUT, FORK_Z0, TOP)
fork = fork.cut(box(-SLOT_W / 2, SLOT_W / 2, SLOT_R_IN, FORK_R_OUT + 1, FORK_Z0 - 1, TOP + 1))
fork = fork.cut(cq.Workplane("XY").workplane(offset=FORK_Z0 - 1).circle(r_in + 0.6).extrude(TOP - FORK_Z0 + 2))

# key: inward tab built at +y, then rotated clockwise (toward +x) by key_angle
key = box(-KEY_W / 2, KEY_W / 2, r_in - KEY_DEPTH, r_in + 0.5, BAND_Z0, TOP)
key = key.rotate((0, 0, 0), (0, 0, 1), -key_angle)

part = band.union(fork).union(key)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "ears85.stl"
    cq.exporters.export(part.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, TOP)), out)
    bb = part.val().BoundingBox()
    print("bbox", round(bb.xmin, 2), round(bb.xmax, 2), round(bb.ymin, 2), round(bb.ymax, 2), round(bb.zmin, 2), round(bb.zmax, 2))
    print("band ID", 2 * r_in, "OD", round(2 * r_out, 2), "slot bottom r", SLOT_R_IN)
    print("key at", round(key_angle, 1), "deg from the fork, inner r", r_in - KEY_DEPTH)
