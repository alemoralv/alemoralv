"""Step 02 (system Python). Fit the head surface to the portrait and profile references.

Landmarks were picked by eye on gridded images: mesh pixels are in the 0.25 mm ortho frame of avlib,
portrait / no-glasses / sheet pixels are full-resolution image pixels.
Reads work/cache/mesh0.npz (welded later), writes work/cache/shape.npz with new vertex positions + cameras.
"""
import numpy as np
from scipy.optimize import least_squares
from scipy.interpolate import RBFInterpolator
from avlib import *

d = np.load(CACHE + "/mesh0.npz")
co, tri = d["co"].astype(np.float64), d["tri"]
key = np.round(co * 1e6).astype(np.int64)
_, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
inv = inv.ravel()
V = co[first]; T = inv[tri]
T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]

# ---- ray casting by ortho z-buffers
def zmap(axis):
    if axis == "front":
        P = np.stack([(V[:, 0] + 0.0045) / PX + 800, (1.85 - V[:, 2]) / PX + 800], 1); Z = V[:, 1]
    else:
        P = np.stack([(V[:, 1] + 0.02) / PX + 800, (1.85 - V[:, 2]) / PX + 800], 1); Z = -V[:, 0]
    z, t, b = raster(P, Z, T, 1600, 1600)
    return z
zf = zmap("front"); zl = zmap("left")
def P3f(px):
    x, z = front_px_to_xz(px); y = zf[int(px[1]), int(px[0])]; assert np.isfinite(y), px; return np.array([x, y, z])
def P3l(px):
    y, z = left_px_to_yz(px); x = -zl[int(px[1]), int(px[0])]; assert np.isfinite(x), px; return np.array([x, y, z])

# name: (mesh front px, portrait px, no-glasses px)
F = {
 "eyeR_out": ((583, 833), (700, 498), (974, 362)), "eyeR_in": ((717, 827), (786, 500), (1036, 364)),
 "eyeL_in": ((849, 823), (908, 497), (1100, 362)), "eyeL_out": ((986, 826), (993, 494), (1165, 361)),
 "pupR": ((651, 820), (748, 491), (1004.5, 355.5)), "pupL": ((913, 817), (948, 488), (1131, 355.5)),
 "browR_tail": ((542, 791), (651, 463), (949, 358)), "browR_top": ((623, 738), (735, 429), (995, 316)), "browR_head": ((743, 771), (816, 456), (1054, 333)),
 "browL_head": ((824, 763), (882, 440), (1085, 330)), "browL_top": ((914, 734), (968, 426), (1133, 314.5)), "browL_tail": ((1024, 776), (1039, 456), (1188, 346)),
 "noseR": ((718, 975), (777, 612), (1028, 434)), "noseL": ((850, 975), (922, 609), (1112, 434)), "nose_base": ((786, 1012), (850, 648), (1069.5, 459)),
 "nose_tip": ((785, 965), (850, 593), (1069.5, 425)),
 "mouthR": ((657, 1096), (761, 691), (1015, 497)), "mouthL": ((906, 1094), (946, 690), (1127, 494)), "mouth_c": ((786, 1102), (850, 708), (1071, 499)),
 "lip_up": ((786, 1074), (848, 684), (1071, 483)), "lip_lo": ((786, 1131), (850, 732), (1071, 517)),
 "chin": ((790, 1335), (853, 898), (1074, 618)),
}
# silhouettes at a height: (mesh row px, side, portrait px)
SIL = [(1100, -1, (653.6, 700)), (1100, 1, (1050, 700)), (1178, -1, (673, 760)), (1178, 1, (1037, 760)),
       (1232, -1, (702, 800)), (1232, 1, (1010, 800)), (1290, -1, (746, 850)), (1290, 1, (964, 850))]
def sil(row, side):
    z = 1.85 - (row - 800) * PX
    m = (np.abs(V[:, 2] - z) < 0.0012) & (V[:, 1] < 0.02) & (np.abs(V[:, 0]) < 0.09)   # beard/jaw, ears excluded by y
    s = V[m]; return s[np.argmax(s[:, 0] * side)]

names = list(F); M3 = np.array([P3f(F[n][0]) for n in names]); Pp = np.array([F[n][1] for n in names], float); Pn = np.array([F[n][2] for n in names], float)
S3 = np.array([sil(r, s) for r, s, _ in SIL]); Sp = np.array([p for *_, p in SIL], float)

def cam(params, X, D, axis_y, cx0):
    """Perspective camera in front of the face. params: focal(px*m/m), cx, cy at eye plane, yaw, pitch, roll."""
    f, cx, cy, yaw, pit, rol = params
    O = np.array([-0.0045, -0.09, 1.845]); Y = X - O
    c, s = np.cos(yaw), np.sin(yaw); Y = Y @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]]).T
    c, s = np.cos(pit), np.sin(pit); Y = Y @ np.array([[1., 0, 0], [0, c, -s], [0, s, c]]).T
    h = (axis_y - cy) / f                      # camera height below the eye line, metres
    k = f * D / (D + Y[:, 1])
    u = Y[:, 0] * k; v = -(Y[:, 2] + h) * k + h * f
    c, s = np.cos(rol), np.sin(rol)
    return np.stack([cx + c * u - s * v, cy + s * u + c * v], 1), Y[:, 1]

stable = [i for i, n in enumerate(names) if not n.startswith("nose") and n not in ("mouthR", "mouthL", "lip_up", "lip_lo")]
def fit(P, D, axis_y, sil3=None, silp=None):
    def r(q):
        e = (cam(q, M3[stable], D, axis_y, 0)[0] - P[stable]).ravel()
        if sil3 is not None:
            e = np.concatenate([e, 0.5 * (cam(q, sil3, D, axis_y, 0)[0] - silp)[:, 0]])
        return np.concatenate([e, np.array(q[3:]) * 60])
    q0 = [np.hypot(*(P[5] - P[4])) / 0.0655, *P[4:6].mean(0), 0, 0, 0]
    return least_squares(r, q0, loss="soft_l1", f_scale=4, x_scale=[100, 10, 10, .05, .05, .05]).x
CP = dict(D=1.7, axis_y=1168.0); CN = dict(D=6.0, axis_y=1920.0)
qp = fit(Pp, CP["D"], CP["axis_y"], S3, Sp); qn = fit(Pn, CN["D"], CN["axis_y"])
rp = cam(qp, M3, CP["D"], CP["axis_y"], 0)[0] - Pp; rn = cam(qn, M3, CN["D"], CN["axis_y"], 0)[0] - Pn
print("portrait cam", np.round(qp, 4)); print("noglasses cam", np.round(qn, 4))
for i, n in enumerate(names): print(f"{n:11s} portrait err mm {np.round(rp[i]/qp[0]*1000,1)}  nogl {np.round(rn[i]/qn[0]*1000,1)}")
rs = cam(qp, S3, CP["D"], CP["axis_y"], 0)[0] - Sp
print("jaw silhouette err mm (x):", np.round(rs[:, 0] / qp[0] * 1000, 1))

# ---- profile
L = {  # mesh left px, sheet-left px
 "nose_tip": ((343.5, 968), (43.5, 927)), "subnasale": ((402, 1015), (96, 967)), "lip_up_front": ((409, 1072), (103, 1014)),
 "lip_lo_front": ((426, 1131), (101, 1049)), "chin_front": ((434, 1229), (94, 1136)), "chin_low": ((449, 1291), (118, 1185)), "chin_bottom": ((500, 1328), (201, 1214)),
 "glabella": ((431, 731), (129, 730)), "fore1": ((464, 654), (148, 664)), "fore2": ((500, 563), (178, 602)), "bridge": ((394, 886), (79, 867)),
 "cornea": ((501, 812), (201, 808)), "ear_top": ((950, 786), (539, 799)), "ear_back": ((1025, 857), (595, 867)), "ear_lobe": ((896, 1045), (469, 1000)),
}
ln = list(L); LM = np.array([left_px_to_yz(L[n][0]) for n in ln]); LS = np.array([L[n][1] for n in ln], float)
ear = np.array([n.startswith("ear") for n in ln])
def side(q, YZ, isear):
    k = q[0] * np.where(isear, 1.045, 1.0); c, s = np.cos(q[3]), np.sin(q[3])
    y = YZ[:, 0] + 0.02; z = YZ[:, 1] - 1.845
    return np.stack([q[1] + k * (c * y - s * z), q[2] - k * (s * y + c * z)], 1)
use = [ln.index(n) for n in ("subnasale", "glabella", "fore1", "cornea", "chin_bottom", "lip_up_front", "ear_top", "ear_lobe", "ear_back")]
ql = least_squares(lambda q: np.concatenate([(side(q, LM[use], ear[use]) - LS[use]).ravel(), [q[3] * 100]]), [3100, 480, 808, 0], loss="soft_l1", f_scale=6, x_scale=[100, 10, 10, .05]).x
rl = side(ql, LM, ear) - LS
print("side cam", np.round(ql, 4))
for i, n in enumerate(ln): print(f"{n:13s} side err mm {np.round(rl[i]/ql[0]*1000,1)}")
np.savez(CACHE + "/fit_debug.npz", qp=qp, qn=qn, ql=ql)

# ---- displacement field (millimetres; x = his left, y = back, z = up)
W = lambda x, y, z: np.array([x, y, z], float) / 1000
CTRL = {}
def ctl(n, p, dmm): CTRL[n] = (p, W(*dmm))
m = dict(zip(names, M3))
ctl("noseR", m["noseR"], (-5.4, -0.8, 0)); ctl("noseL", m["noseL"], (5.2, -0.8, 0))
ctl("nose_tip", m["nose_tip"], (0, -4.2, -0.6)); ctl("nose_base", m["nose_base"], (0, -1.0, -0.4))
ctl("bridge", P3f((785, 886)), (0, -3.6, 0)); ctl("bridge_hi", P3f((785, 815)), (0, -1.0, 0))
ctl("noseR_hi", P3f((735, 900)), (-1.8, -1.5, 0)); ctl("noseL_hi", P3f((835, 900)), (1.8, -1.5, 0))
ctl("mouthR", m["mouthR"], (1.2, 1.0, 4.2)); ctl("mouthL", m["mouthL"], (0.4, 1.0, 4.2))
ctl("mouth_c", m["mouth_c"], (0, 0, 1.6)); ctl("lip_up", m["lip_up"], (0, 0, 2.0)); ctl("lip_lo", m["lip_lo"], (0, -3.8, 1.2))
ctl("chin_front", P3f((788, 1229)), (0, -5.5, 0)); ctl("chin_low", P3f((788, 1291)), (0, -4.0, -0.5)); ctl("chin", m["chin"], (0, -2.0, -1.0))
for s, xs in ((-1, (690, 640)), (1, (886, 936))):
    ctl(f"chinside{s}", P3f((xs[0], 1250)), (2.0 * s, -3.0, 0)); ctl(f"jawfront{s}", P3f((xs[1], 1200)), (2.5 * s, -1.0, 0))
JAW = {1100: 1.0, 1160: 3.0, 1210: 3.5, 1260: 3.0, 1300: 1.5}
for row, dx in JAW.items():
    for s in (-1, 1): ctl(f"jaw{row}{s}", sil(row, s), (dx * s, 0, 0))
ctl("glab", P3f((785, 731)), (0, -0.5, 0)); ctl("fore1", P3f((785, 654)), (0, -2.0, 0)); ctl("fore2", P3f((785, 563)), (0, -2.2, 0))
# zero anchors: eyes, brows, cheeks, temples, ears, neck, everything away from the face
for n in ("eyeR_out", "eyeL_out", "eyeR_in", "eyeL_in", "pupR", "pupL", "browR_tail", "browL_tail", "browR_top", "browL_top"): ctl(n, m[n], (0, 0, 0))
for p in ((560, 900), (1010, 900), (620, 930), (950, 930), (660, 1000), (905, 1000), (560, 1040), (1010, 1040), (600, 620), (970, 620), (550, 700), (1030, 700)): ctl(f"ck{p}", P3f(p), (0, 0, 0))
rng = np.random.default_rng(1)
far = V[(V[:, 2] > 1.60) & ((V[:, 1] > -0.03) | (V[:, 2] < 1.70) | (V[:, 2] > 1.94))]
for i, p in enumerate(far[rng.choice(len(far), 260, replace=False)]): ctl(f"far{i}", p, (0, 0, 0))
A = np.array([p for p, _ in CTRL.values()]); D_ = np.array([q for _, q in CTRL.values()])
# relax the field on the surface so the linear kernel leaves no cusps at control points,
# then correct the residual at the controls a few times
from scipy.sparse import coo_matrix, diags
from scipy.spatial import cKDTree
E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); n = len(V)
Adj = coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(n, n)).tocsr(); Adj = ((Adj + Adj.T) > 0).astype(float)
Lz = diags(1 / np.maximum(np.asarray(Adj.sum(1)).ravel(), 1)) @ Adj
sel = V[:, 2] > 1.60
near = cKDTree(V).query(A)[1]
gate = smoothstep(0.03, -0.01, V[:, 1])[:, None] * smoothstep(1.655, 1.70, V[:, 2])[:, None]
disp = np.zeros_like(V)
for it in range(5):
    res = D_ - disp[near]
    f = RBFInterpolator(A * 1000, res * 1000, kernel="linear", smoothing=0.5)
    d1 = np.zeros_like(V); d1[sel] = f(V[sel] * 1000) / 1000
    d1 *= gate
    for _ in range(8): d1 = 0.5 * d1 + 0.5 * (Lz @ d1)
    disp += d1
print("control residual mm (rms)", np.sqrt((((D_ - disp[near]) * 1000) ** 2).mean(0)))
V2 = V + disp
print("max displacement mm", np.abs(disp * 1000).max(0))
np.savez(CACHE + "/shape.npz", V0=V, V=V2, T=T, inv=inv, first=first, qp=qp, qn=qn, ql=ql, front_names=np.array(names), front_px=np.array([F[n][0] for n in names]), portrait=Pp, nogl=Pn,
         side_names=np.array(ln), side_px=np.array([L[n][0] for n in ln]), sheet=LS)

# ---- overlays
if __name__ == "__main__":
    from PIL import Image, ImageDraw
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else CACHE
    hv = V2[:, 2] > 1.68
    TT = T[hv[T].all(1)]
    def contour(P, Z, size):
        _, t, _ = raster(P, Z, TT, *size); mk = t >= 0
        e = mk & ~(np.roll(mk, 1, 0) & np.roll(mk, -1, 0) & np.roll(mk, 1, 1) & np.roll(mk, -1, 1)); return e
    im = np.array(Image.open(SRC + "/gen/master_portrait.png").convert("RGB")); h, w = im.shape[:2]
    for VV, c in ((V, (255, 230, 0)), (V2, (0, 255, 80))):
        P, Z = cam(qp, VV, CP["D"], CP["axis_y"], 0); e = contour(P, Z, (w, h)); im[e] = c
    I = Image.fromarray(im); dr = ImageDraw.Draw(I)
    idx = {n: np.argmin(((V - p) ** 2).sum(1)) for n, p in zip(names, M3)}
    for n in names:
        q = cam(qp, V2[[idx[n]]], CP["D"], CP["axis_y"], 0)[0][0]; t = F[n][1]
        dr.ellipse([q[0]-4, q[1]-4, q[0]+4, q[1]+4], outline=(0, 255, 0), width=2); dr.line([tuple(q), tuple(t)], fill=(255, 0, 255), width=2)
    I.crop((480, 0, 1220, 1000)).save(out + "/ov_front.png")
    im = np.array(Image.open(SRC + "/gen/head_reference_sheet.png").convert("RGB").crop((0, 0, 900, 1400)))
    for VV, c in ((V, (255, 230, 0)), (V2, (0, 255, 80))):
        P = side(ql, VV[:, 1:], np.zeros(len(VV), bool)); e = contour(P, -VV[:, 0], (900, 1400)); im[e] = c
    Image.fromarray(im).crop((0, 300, 900, 1300)).save(out + "/ov_side.png")
