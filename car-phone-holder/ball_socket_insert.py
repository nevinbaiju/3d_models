"""Ball-socket insert for the CD-slot gravity phone holder.

Replaces INSERT.stl (the CD-slot fin). Same plate footprint and screw holes,
plus a split collet for the 17 mm vent-clip ball and an external thread for
the original lobed nut. Plate bottom on the bed, collet pointing up.
Run:  <venv>/bin/python -B ball_socket_insert.py

v2 (2026-11-28): v1 thread printed at 20.4 over the crests and the nut (20.6
across its crests) slid over it; v1 ball opening was 14.6 and the fingers
snapped when the ball was pressed in.
v3: thread stubs 21.3/P1.4, 21.3/P1.5 and 21.6/P1.4 all took the nut; using the
tightest (21.6/P1.4) and a longer 9 mm thread for more take-up.
v4: original adapter opening is 14.5 (molded plastic flexes, PETG does not);
taller fingers with the nut-squeeze taper above the nut's 13.3 reach.
"""
import math, pathlib
import manifold3d as m3
import trimesh

HERE = pathlib.Path(__file__).parent
OUT = HERE / "final" / "BALL_SOCKET_INSERT.stl"
SEG = 128

# ---- measurements (user, 2026-11-28) ----
BALL_D      = 16.8   # ball width
BALL_H      = 16.0   # ball height (flat on the end)
NUT_MINOR   = 20.6   # across the nut's internal crests
PITCH       = 1.4    # confirmed with printed stubs
THREAD_LEN  = 9.0    # longer than the original 6 for more take-up

# ---- design values ----
THREAD_OD   = 21.6   # modelled; tightest of the three test stubs
THREAD_DEP  = 0.75
FINGER_R    = 10.0   # finger OD 20.0, clears the nut's 20.6
THREAD_Z0   = 0.8    # thread starts this far above the plate
# The nut's inside depth is 13.3, so with the nut bottomed its end face sits 13.3
# above the plate. Its end-hole edge has to land on the tip taper above that
# height to wedge the fingers in; the 45 deg taper (20.0 -> 17.6 dia) does that
# for any end hole between ~17.6 and 20 (a smaller hole clamps the ball top directly).
COLLET_H    = 15.2   # collet height above plate top
CHAMFER_Z0  = 14.0   # tip taper (the nut squeezes this) starts here
OPEN_R      = 8.0    # top opening 16.0: slight click over the 16.8 ball (the 14.6 of v1 snapped)
TIP_R       = 8.8
SOCK_R      = BALL_D / 2 + 0.1
SLOTS, SLOT_W, SLOT_Z0 = 4, 1.6, 2.0

PLATE_T     = 3.0
PLATE_X     = (9.5, 66.5)           # INSERT.stl plate footprint (cover coords)
PLATE_Y     = (23.0, 43.0)
HOLES       = [(15.5, 37.0), (60.5, 37.0)]
HOLE_D      = 6.2
HEAD_CB_D, HEAD_CB_T = 10.0, 1.0    # counterbore so screw heads sit where they did on the 2 mm plate
CX, CY      = 38.0, 33.0            # collet centre (plate centre)
BOSS_D      = 26.0


def cyl(h, r1, r2=None, z=0.0):
    return m3.Manifold.cylinder(h, r1, r1 if r2 is None else r2, SEG).translate((0, 0, z))


def thread(od, pitch, length, z0, depth=THREAD_DEP):
    """Right-hand 60 deg thread from z0 to z0+length, 45 deg lead-ins at both ends."""
    rmaj, rmin = od / 2, od / 2 - depth
    fl = depth * math.tan(math.radians(30)) / pitch
    crest = 0.16
    root = 1 - crest - 2 * fl

    def prof(u):
        u %= 1.0
        if u < crest: return rmaj
        u -= crest
        if u < fl: return rmaj - (rmaj - rmin) * u / fl
        u -= fl
        if u < root: return rmin
        u -= root
        return rmin + (rmaj - rmin) * u / fl

    # Built directly as one closed surface: outer radius r(theta, z) follows the
    # helix, clipped by 45 deg lead-ins, inner wall at r_in (buried in the body).
    import numpy as np
    r_in = rmin - 0.9
    nt = 360
    nz = int(length / 0.03) + 1
    th = np.linspace(0, 2 * np.pi, nt, endpoint=False)
    zs = np.linspace(z0, z0 + length, nz)
    T, Z = np.meshgrid(th, zs, indexing="ij")
    u = (Z - z0) / pitch - T / (2 * np.pi)
    R = np.vectorize(prof)(u)
    env = rmin + np.minimum(Z - z0, z0 + length - Z)
    R = np.minimum(R, env)
    outer = np.stack([R * np.cos(T), R * np.sin(T), Z], -1).reshape(-1, 3)
    ring = np.stack([r_in * np.cos(th), r_in * np.sin(th)], -1)
    inner = np.vstack([np.c_[ring, np.full(nt, z0)], np.c_[ring, np.full(nt, z0 + length)]])
    verts = np.vstack([outer, inner]).astype(np.float32)
    O = lambda i, j: (i % nt) * nz + j
    Ib = lambda i: nt * nz + (i % nt)
    It = lambda i: nt * nz + nt + (i % nt)
    tris = []
    for i in range(nt):
        for j in range(nz - 1):
            a, b, c, d = O(i, j), O(i + 1, j), O(i + 1, j + 1), O(i, j + 1)
            tris += [(a, b, c), (a, c, d)]
        tris += [(Ib(i), It(i + 1), Ib(i + 1)), (Ib(i), It(i), It(i + 1))]          # inner wall
        tris += [(O(i, 0), Ib(i), Ib(i + 1)), (O(i, 0), Ib(i + 1), O(i + 1, 0))]     # bottom cap
        tris += [(O(i, nz - 1), It(i + 1), It(i)), (O(i, nz - 1), O(i + 1, nz - 1), It(i + 1))]  # top cap
    t = m3.Manifold(m3.Mesh(vert_properties=verts, tri_verts=np.array(tris, dtype=np.uint32)))
    assert t.status() == m3.Error.NoError and t.volume() > 0, t.status()
    return t


def export(man, path, shift=None):
    assert man.status() == m3.Error.NoError and len(man.decompose()) == 1
    mesh = man.to_mesh()
    tm = trimesh.Trimesh(mesh.vert_properties[:, :3], mesh.tri_verts)
    if shift is not None:
        tm.apply_translation(shift)
    path.parent.mkdir(exist_ok=True)
    tm.export(path)
    print(f"wrote {path.relative_to(HERE)}  extents {tm.extents.round(2)}  watertight {tm.is_watertight}")


# ---------------- insert ----------------
T_TOP = THREAD_Z0 + THREAD_LEN
body = (cyl(T_TOP - 0.1, THREAD_OD / 2 - THREAD_DEP - 0.4)
        + cyl(CHAMFER_Z0 - (T_TOP - 0.3), FINGER_R, z=T_TOP - 0.3)
        + cyl(COLLET_H - CHAMFER_Z0, FINGER_R, TIP_R, CHAMFER_Z0)
        + thread(THREAD_OD, PITCH, THREAD_LEN, THREAD_Z0))

ball_cz = COLLET_H - math.sqrt(SOCK_R**2 - OPEN_R**2)
floor_z = ball_cz - (BALL_H - BALL_D / 2) - 0.2
seat = m3.Manifold.sphere(SOCK_R, SEG).translate((0, 0, ball_cz))
seat = seat ^ m3.Manifold.cube((40, 40, 40)).translate((-20, -20, floor_z))
seat = seat + cyl(5, OPEN_R, z=COLLET_H - 0.01)
# small lead-in so the ball starts square
seat = seat + cyl(0.6, OPEN_R, OPEN_R + 0.4, COLLET_H - 0.6)
body = body - seat
for k in range(SLOTS):
    s = m3.Manifold.cube((30, SLOT_W, COLLET_H)).translate((0, -SLOT_W / 2, SLOT_Z0))
    body = body - s.rotate((0, 0, 45.7 + 360.0 * k / SLOTS))
body = body.translate((CX, CY, PLATE_T))

(x0, x1), (y0, y1) = PLATE_X, PLATE_Y
r = 3.0
plate_cs = (m3.CrossSection.square((x1 - x0 - 2 * r, y1 - y0 - 2 * r)).translate((x0 + r, y0 + r))
            .offset(r, m3.JoinType.Round, circular_segments=SEG))
plate_cs = plate_cs + m3.CrossSection.circle(BOSS_D / 2, SEG).translate((CX, CY))
plate = m3.Manifold.extrude(plate_cs, PLATE_T)
for hx, hy in HOLES:
    plate = plate - cyl(PLATE_T + 2, HOLE_D / 2, z=-1).translate((hx, hy, 0))
    plate = plate - cyl(HEAD_CB_T + 1, HEAD_CB_D / 2, z=PLATE_T - HEAD_CB_T).translate((hx, hy, 0))

export(plate + body, OUT, shift=(-x0, -(CY - BOSS_D / 2), 0))
print(f"ball centre {ball_cz:.2f} above plate, floor {floor_z:.2f}, opening {2*OPEN_R:.1f}, "
      f"finger wall at ball equator {FINGER_R - SOCK_R:.2f}")
