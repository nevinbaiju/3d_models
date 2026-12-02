"""Cutaway renders of the print-in-place unit: assembled at rest, and as printed.
Usage: python -B pip_render.py [out.png]   (default: a temp folder; the path is printed)"""
import sys, os, math, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cadquery as cq
import vtk
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import fuji_shutter as F
import camera_top as C

OUT = os.path.join(tempfile.gettempdir(), "fuji_pip_render")
FINAL = sys.argv[1] if len(sys.argv) > 1 else f"{OUT}/pip_cutaway.png"
os.makedirs(OUT, exist_ok=True)
G = 0.30
COL = {"collar": (0.24, 0.47, 0.78), "retainer": (0.36, 0.66, 0.50), "plunger": (0.93, 0.55, 0.22),
       "cap": (0.86, 0.33, 0.35), "pin": (0.80, 0.81, 0.84), "ring": (0.62, 0.63, 0.65), "plate": (0.18, 0.18, 0.19)}

half = cq.Workplane("XY").box(60, 30, 60, centered=(True, False, True)).translate((0, -30, 0))  # keeps y < 0


def pins(drop_top):
    out = None
    for i in F.PIN_HOLES:
        x, y = F.at_angle(F.hole_angles()[i], F.HOLE_R)
        c = cq.Workplane("XY").workplane(offset=F.PIP_COLLAR_TOP - F.PIP_PIN_LEN).center(x, y).circle(0.4).extrude(F.PIP_PIN_LEN)
        out = c if out is None else out.union(c)
    return out


def context():
    """Camera top from camera_top.py, split so the grey ring gets its own colour."""
    mock = C.camera_top(F.HOLE_D)
    band = F.cyl(F.RING_OD + 0.02, C.z_plate + 0.001, 0.02)
    return mock.cut(band), mock.intersect(band)


def to_actor(shape, colour, name):
    p = f"{OUT}/{name}.stl"
    cq.exporters.export(shape, p, tolerance=0.01, angularTolerance=0.1)
    r = vtk.vtkSTLReader(); r.SetFileName(p)
    n = vtk.vtkPolyDataNormals(); n.SetInputConnection(r.GetOutputPort()); n.SetFeatureAngle(35); n.SplittingOn()
    m = vtk.vtkPolyDataMapper(); m.SetInputConnection(n.GetOutputPort())
    a = vtk.vtkActor(); a.SetMapper(m)
    pr = a.GetProperty(); pr.SetColor(*colour); pr.SetSpecular(0.2); pr.SetSpecularPower(25); pr.SetAmbient(0.2); pr.SetDiffuse(0.85)
    return a


def render(items, fname, fp, scale, el=18, az=70, W=1400, H=1100):
    ren = vtk.vtkRenderer(); ren.SetBackground(1, 1, 1)
    for shape, col, name in items:
        ren.AddActor(to_actor(shape.intersect(half), col, name))
    ren.AutomaticLightCreationOff()
    kit = vtk.vtkLightKit(); kit.SetKeyLightIntensity(0.95); kit.AddLightsToRenderer(ren)
    win = vtk.vtkRenderWindow(); win.SetOffScreenRendering(1); win.AddRenderer(ren); win.SetSize(W, H); win.SetMultiSamples(8)
    cam = ren.GetActiveCamera(); cam.ParallelProjectionOn()
    e, a = math.radians(el), math.radians(az)
    d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    fp = np.array(fp); cam.SetFocalPoint(*fp); cam.SetPosition(*(fp + 200 * d)); cam.SetViewUp(0, 0, 1)
    cam.SetParallelScale(scale); ren.ResetCameraClippingRange(); win.Render()
    w2i = vtk.vtkWindowToImageFilter(); w2i.SetInput(win); w2i.Update()
    png = vtk.vtkPNGWriter(); png.SetFileName(f"{OUT}/{fname}.png"); png.SetInputConnection(w2i.GetOutputPort()); png.Write()

    def px(x, y, z):
        c = vtk.vtkCoordinate(); c.SetCoordinateSystemToWorld(); c.SetValue(x, y, z)
        u, v = c.GetComputedDoubleDisplayValue(ren); return u, H - v
    px.keep = (win, ren, cam)
    return px


plate, ring = context()
assembled = [(plate, COL["plate"], "a_plate"), (ring, COL["ring"], "a_ring"),
             (F.pip_collar(G), COL["collar"], "a_collar"), (F.pip_retainer(G), COL["retainer"], "a_ret"),
             (F.pip_plunger(0), COL["plunger"], "a_plu"),
             (pins(0), COL["pin"], "a_pins")]
pxA = render(assembled, "assembled", (0, 0, 1.0), 12.0)

flip = lambda s, top=F.PIP_BED_Z: F.flip_for_print(s, top)
bed = cq.Workplane("XY").box(30, 30, 0.6, centered=(True, True, False)).translate((0, 0, -0.6))
printed = [(bed, (0.55, 0.55, 0.57), "p_bed"), (flip(F.pip_collar(G)), COL["collar"], "p_collar"),
           (flip(F.pip_retainer(G)), COL["retainer"], "p_ret"),
           (flip(F.pip_plunger(F.PIP_PRINT_DROP)), COL["plunger"], "p_plu")]
pxP = render(printed, "printed", (0, 0, 6.3), 10.5)

# ---- the camera mock on its own ----
render([(plate, COL["plate"], "m_plate"), (ring, COL["ring"], "m_ring")], "mock_half", (0, 0, -4.0), 13.0, el=28)
FULL_MOCK = f"{OUT}/camera_top_mock.png"


def render_whole(fname):
    ren = vtk.vtkRenderer(); ren.SetBackground(1, 1, 1)
    for shape, col, name in [(plate, COL["plate"], "w_plate"), (ring, COL["ring"], "w_ring")]:
        ren.AddActor(to_actor(shape, col, name))
    ren.AutomaticLightCreationOff()
    kit = vtk.vtkLightKit(); kit.SetKeyLightIntensity(0.95); kit.AddLightsToRenderer(ren)
    win = vtk.vtkRenderWindow(); win.SetOffScreenRendering(1); win.AddRenderer(ren); win.SetSize(1400, 1100); win.SetMultiSamples(8)
    cam = ren.GetActiveCamera(); cam.ParallelProjectionOn()
    e, a = math.radians(40), math.radians(-60)
    d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    fp = np.array((0, 0, -5.0)); cam.SetFocalPoint(*fp); cam.SetPosition(*(fp + 200 * d)); cam.SetViewUp(0, 0, 1)
    cam.SetParallelScale(16); ren.ResetCameraClippingRange(); win.Render()
    w2i = vtk.vtkWindowToImageFilter(); w2i.SetInput(win); w2i.Update()
    png = vtk.vtkPNGWriter(); png.SetFileName(fname); png.SetInputConnection(w2i.GetOutputPort()); png.Write()


render_whole(FULL_MOCK)
print("saved", FULL_MOCK, "and", f"{OUT}/mock_half.png")

# ---- labelled sheet ----
A = plt.imread(f"{OUT}/assembled.png"); P = plt.imread(f"{OUT}/printed.png")
W, H = 1400, 1100
M = 560
fig, axs = plt.subplots(1, 2, figsize=(34, 11), dpi=100, gridspec_kw={"wspace": 0.0, "width_ratios": [W + 2 * M, W]})
axs[0].imshow(A, extent=(0, W, H, 0)); axs[0].set_xlim(-M, W + M); axs[0].set_ylim(H, 0)
axs[1].imshow(P, extent=(0, W, H, 0)); axs[1].set_xlim(0, W); axs[1].set_ylim(H, 0)
for ax, t in [(axs[0], "On the camera, at rest (cutaway)"), (axs[1], "As printed: upside down, head on the bed,\ncollar + retainer on supports (not shown)" if F.PIP_NEEDS_SUPPORT else "As printed: upside down, one print, no supports")]:
    ax.axis("off"); ax.set_title(t, fontsize=26, color="#222", pad=10)


def lab(px, xyz, text, side, ty):
    x, y = px(*xyz)
    tx = -30 if side == "L" else W + 30
    axs[0].annotate(text, xy=(x, y), xytext=(tx, ty), fontsize=21, color="#222", va="center",
                    ha="right" if side == "L" else "left",
                    arrowprops=dict(arrowstyle="-", color="#777", lw=1.4, shrinkA=4, shrinkB=0))
    axs[0].plot([x], [y], "o", color="#444", ms=5)


top = F.PIP_COLLAR_TOP
lab(pxA, (0, 0, F.pz_stem_top - 1.0), f"Plunger head:\n{F.PIP_HEAD_ABOVE:.1f} mm above the lever", "R", 150)
lab(pxA, (F.TAB_REACH - 1.0, 0, top - 0.2), "Original lever (thumb)", "L", 330)
lab(pxA, (-F.TAB_REACH + 1.0, 0, top - 0.2), "Second lever\n(index finger)", "R", 400)
lab(pxA, (0, 0, F.pz_flange_bot + 0.4), f"Plunger flange (neck):\nflat, {F.PIP_FLANGE_T:.1f} mm thick", "L", 520)
lab(pxA, (-2.7, 0, F.z_plug_bot + 0.45), "Funnel lip: lower stop,\nplunger can't fall out", "R", 640)
lab(pxA, (7.9, 0, -1.4), "Retainer (glued to\nthe top plate)", "L", 680)
lab(pxA, (4.0, 0, -3.0), "Camera top plate", "L", 800)
lab(pxA, (0, 0, F.pz_tip_bot + 1.5), f"Thin tip: {F.PIP_TIP_LEN:.1f} mm\nthick stem goes\n{F.pz_flange_bot - F.pz_thick_bot:.1f} mm past the flange", "R", 860)
fig.savefig(FINAL, dpi=100, facecolor="white", bbox_inches="tight")
print("saved", FINAL)
