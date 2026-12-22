"""Step 03 (system Python). Replace the sculpted hair blob by a clean hair volume.

The volume is a star-shaped surface around the skull whose silhouette follows the portrait (front) and the
profile sheet (side). It tucks 4 mm under the skin outside the hairline. Old hair triangles above the hairline
are dropped. Writes work/cache/shell.npz.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator, interp1d
from scipy.optimize import fsolve
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve
from avlib import *

d = np.load(CACHE + "/shape.npz"); V, T, qp, ql = d["V"], d["T"], d["qp"], d["ql"]
C = np.array([-0.0045, 0.0, 1.865])

# ---- inverse cameras for silhouettes on a known plane
import importlib.util, sys, io, contextlib
def cam(params, X, D=1.7, axis_y=1168.0):
    f, cx, cy, yaw, pit, rol = params
    O = np.array([-0.0045, -0.09, 1.845]); Y = X - O
    c, s = np.cos(yaw), np.sin(yaw); Y = Y @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]]).T
    c, s = np.cos(pit), np.sin(pit); Y = Y @ np.array([[1., 0, 0], [0, c, -s], [0, s, c]]).T
    h = (axis_y - cy) / f; k = f * D / (D + Y[:, 1]); u = Y[:, 0] * k; v = -(Y[:, 2] + h) * k + h * f
    c, s = np.cos(rol), np.sin(rol); return np.stack([cx + c * u - s * v, cy + s * u + c * v], 1)
def inv_front(p, y0):
    f = lambda q: cam(qp, np.array([[q[0], y0, q[1]]]))[0] - p
    return fsolve(f, [0, 1.9])
def inv_side(p, isear=False):
    k = ql[0] * (1.045 if isear else 1.0); a = (np.asarray(p, float) - ql[1:3]) / k; c, s = np.cos(ql[3]), np.sin(ql[3])
    A = np.array([[c, -s], [-s, -c]]); y, z = np.linalg.solve(A, a); return np.array([y - 0.02, z + 1.845])

# hair silhouettes, traced just inside the loose strands
front = [(592, 488), (572, 450), (560, 410), (553, 370), (550, 325), (556, 280), (568, 240), (590, 195), (620, 155), (660, 122), (705, 95), (755, 70), (805, 54), (850, 50),
         (900, 56), (950, 72), (1000, 97), (1040, 125), (1075, 165), (1100, 205), (1122, 250), (1138, 295), (1147, 340), (1146, 390), (1130, 440), (1112, 482)]
FR = np.array([inv_front(p, 0.0) for p in front])
top = FR[:, 1].argmax()
xr = interp1d(*np.array(sorted(map(tuple, FR[:top + 1][:, ::-1]))).T, fill_value="extrapolate")   # his right (-x)
xl = interp1d(*np.array(sorted(map(tuple, FR[top:][:, ::-1]))).T, fill_value="extrapolate")
sfront = [(176, 545), (164, 520), (168, 490), (182, 455), (205, 420), (240, 393), (300, 378), (360, 371), (420, 368)]
sback = [(420, 368), (500, 370), (570, 380), (630, 405), (690, 450), (740, 495), (780, 550), (806, 605), (819, 665), (817, 725), (812, 800), (797, 890), (772, 955), (742, 1010), (712, 1060), (690, 1105), (668, 1140)]
SF = np.array([inv_side(p) for p in sfront]); SB = np.array([inv_side(p) for p in sback])
ztop = min(FR[:, 1].max(), SB[:, 1].max()); print("hair volume top z %.4f (front) %.4f (side)" % (FR[:, 1].max(), SB[:, 1].max()))
yb = interp1d(*np.array(sorted(map(tuple, SB[:, ::-1]))).T, fill_value="extrapolate"); yf = interp1d(*np.array(sorted(map(tuple, SF[:, ::-1]))).T, bounds_error=False, fill_value=(SF[0, 0], SF[-1, 0]))
zlow = SF[:, 1].min()

INSET = 0.0032   # leave room for the strand cards outside the volume
def inside(X):
    z = X[:, 2] ; zz = np.minimum(z + INSET, ztop - 1e-4)
    half_side = 0.0775
    a_r = np.where(zz > FR[0, 1], np.abs(xr(zz) + 0.0045), 0.0045 + 0.0) ; a_l = np.where(zz > FR[-1, 1], np.abs(xl(zz) + 0.0045), 0.0)
    # below the ears' top the front silhouette is not hair: taper to the nape
    t = np.clip((zz - 1.735) / (1.848 - 1.735), 0, 1); nape = 0.050 + (0.0795 - 0.050) * t ** 0.75
    a_r = np.where(zz < 1.852, nape, a_r); a_l = np.where(zz < 1.852, nape, a_l)
    b_f = yf(np.maximum(zz, zlow)); b_b = yb(np.maximum(zz, SB[:, 1].min()))
    b_f = np.where(zz < zlow, -0.02, b_f)
    cy = np.where(zz > zlow, 0.45 * b_f + 0.55 * b_b, 0.02)
    dx = X[:, 0] + 0.0045; ax = np.maximum(np.where(dx < 0, a_r, a_l) - INSET, 1e-4)
    dy = X[:, 1] - cy; ay = np.maximum(np.where(dy < 0, cy - b_f, b_b - cy) - INSET, 1e-4)
    n = 2.35
    return ((np.abs(dx) / ax) ** n + (np.abs(dy) / ay) ** n < 1) & (z < ztop - INSET)

# ---- geodesic sphere of directions
def geodesic(f):
    g = (1 + 5 ** .5) / 2
    v = np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)], float)
    t = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    P, F = [], []
    for a, b, c in t:
        base = {}
        for i in range(f + 1):
            for j in range(f + 1 - i):
                base[(i, j)] = len(P); P.append(v[a] * (f - i - j) + v[b] * i + v[c] * j)
        for i in range(f):
            for j in range(f - i):
                F.append((base[i, j], base[i + 1, j], base[i, j + 1]))
                if j < f - i - 1: F.append((base[i + 1, j], base[i + 1, j + 1], base[i, j + 1]))
    P = np.array(P); P /= np.linalg.norm(P, axis=1, keepdims=True)
    k, i0, iv = np.unique(np.round(P * 1e6).astype(int), axis=0, return_index=True, return_inverse=True)
    return P[i0], iv.ravel()[np.array(F)]
DV, DF = geodesic(26)

# ---- hairline: lower limit of hair as z over azimuth (0 = front, + = his left)
zfm = None
def skin_front(px):   # portrait pixel -> 3D on the skin
    P = cam(qp, V); 
    global zfm
    if zfm is None: zfm = raster(P, V[:, 1], T, 1744, 1000)
    zb, t, b = zfm; x, y = int(px[0]), int(px[1]); return (V[T[t[y, x]]] * b[y, x][:, None]).sum(0)
hl_front = [(634, 455), (637, 420), (645, 380), (656, 345), (676, 313), (703, 284), (740, 260), (790, 243), (850, 236), (905, 240), (955, 254), (992, 277), (1018, 308), (1036, 342), (1050, 385), (1058, 425), (1062, 455)]
AZ = lambda p: np.degrees(np.arctan2(p[0] - C[0], -(p[1] - C[1])))
pts = []
for p in hl_front:
    q = skin_front(p); pts.append((AZ(q), min(q[2], 1.95)))
pts = np.array(pts); print("front hairline (az,z)", np.round(pts, 3).tolist())
side_pts = [(368, 760, .074), (400, 800, .077), (470, 806, .079), (539, 797, .080), (582, 812, .079), (592, 850, .077), (590, 900, .074), (580, 960, .070), (570, 1010, .066), (577, 1060, .061), (610, 1098, .052), (640, 1112, .036), (672, 1130, .012)]
sp = []
for u, v, x in side_pts:
    y, z = inv_side((u, v)); sp.append((AZ((x - .0045, y)), z))
sp = np.array(sp); print("side hairline (az,z)", np.round(sp, 3).tolist())
fa = np.abs(pts[:, 0]); 
R_ = np.array(sorted([(-a, z) for a, z in sp] + [tuple(p) for p in pts if p[0] < 0])); L_ = np.array(sorted([tuple(p) for p in pts if p[0] >= 0] + [tuple(p) for p in sp]))
hl = np.concatenate([R_, L_]); hl = hl[np.argsort(hl[:, 0])]
keep = np.concatenate([[True], np.diff(hl[:, 0]) > 0.8]); hl = hl[keep]
hl = np.concatenate([hl[-1:] - [360, 0], hl, hl[:1] + [360, 0]])
zh = PchipInterpolator(hl[:, 0], hl[:, 1])
def above(X):   # vertical distance to the hairline
    return X[:, 2] - zh(np.degrees(np.arctan2(X[:, 0] - C[0], -(X[:, 1] - C[1]))))

# ---- skin radius by ray casting against old skin below the hairline, harmonic fill elsewhere
from scipy.spatial import cKDTree
abv = above(V); skinv = (abv < 0.004) & (V[:, 2] > 1.68)
TS = T[skinv[T].all(1)]
def raycast(O, D, V, T):
    out = np.full(len(D), np.nan); a = V[T[:, 0]] - O; e1 = V[T[:, 1]] - V[T[:, 0]]; e2 = V[T[:, 2]] - V[T[:, 0]]
    for i, r in enumerate(D):
        p = np.cross(r, e2); det = (e1 * p).sum(1); ok = np.abs(det) > 1e-14; idet = np.where(ok, 1 / np.where(ok, det, 1), 0)
        u = -(a * p).sum(1) * idet; q = np.cross(-a, e1); v = (q @ r) * idet; t = (e2 * q).sum(1) * idet
        h = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 0.03)
        if h.any(): out[i] = t[h].min()      # nearest hit = skull side, not the ear flap
    return out
Rs = raycast(C, DV, V, TS)
# skull ellipsoid under the hair: glabella -0.112, back +0.086, half width 0.0765, vertex 1.9648
ec = np.array([-0.0045, -0.013, 1.862]); er = np.array([0.0765, 0.099, 0.1028])
def ell(D):
    o = (C - ec) / er; v = D / er; A = (v ** 2).sum(1); B = (o * v).sum(1); Q = (o ** 2).sum() - 1; return (-B + np.sqrt(B * B - A * Q)) / A
Re = ell(DV)
tol = np.where((DV[:, 2] < -0.35) & (DV[:, 1] > 0.1), 0.09, 0.03)     # the nape falls away from the ellipsoid
known = np.isfinite(Rs) & (np.abs(np.nan_to_num(Rs) - Re) < tol)
n = len(DV); E = np.concatenate([DF[:, [0, 1]], DF[:, [1, 2]], DF[:, [2, 0]]]); A = coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(n, n)).tocsr(); A = ((A + A.T) > 0).astype(float)
Lp = diags(np.asarray(A.sum(1)).ravel()) - A
delta = np.where(known, np.nan_to_num(Rs) - Re, 0); wk = np.where(known, 50.0, 0.02)
Rskin = Re + spsolve((Lp + diags(wk)).tocsc(), wk * delta)

# ---- true signed distance to the hairline curve on the skin
azs = np.linspace(-180, 180, 1081)[:-1]; Pk0 = C + DV * Rskin[:, None]
tre = cKDTree(np.stack([np.cos(np.arctan2(DV[:, 0], -DV[:, 1])), np.sin(np.arctan2(DV[:, 0], -DV[:, 1])), Pk0[:, 2] / 0.085], 1))
_, ii = tre.query(np.stack([np.cos(np.radians(azs)), np.sin(np.radians(azs)), zh(azs) / 0.085], 1), k=4)
rad = np.hypot(Pk0[ii][:, :, 0] - C[0], Pk0[ii][:, :, 1] - C[1]).mean(1); rad = np.convolve(np.r_[rad[-6:], rad, rad[:6]], np.ones(13) / 13, "valid")
HC = np.stack([C[0] + rad * np.sin(np.radians(azs)), C[1] - rad * np.cos(np.radians(azs)), zh(azs)], 1); hct = cKDTree(HC)
def hdist(X): return np.sign(above(X)) * hct.query(X)[0]

# ---- outer hair radius
ts = np.linspace(0.05, 0.19, 281); Renv = np.zeros(n)
for t in ts: ins = inside(C + DV * t); Renv[ins] = t
for _ in range(3): Renv = 0.5 * Renv + 0.5 * (A @ Renv) / np.asarray(A.sum(1)).ravel()
Pskin = C + DV * Rskin[:, None]; h = hdist(Pskin)
front_w = smoothstep(60, 30, np.abs(np.degrees(np.arctan2(DV[:, 0], -DV[:, 1]))))
ramp = 0.014 * front_w + 0.026 * (1 - front_w)
k = smoothstep(0, 1, np.clip((h + 0.001) / ramp, 0, 1)) ** 0.8
Rh = np.maximum(Renv, Rskin + 0.004)
R = np.where(h > -0.001, (Rskin - 0.004) * (1 - k) + Rh * k, Rskin - 0.004 - np.clip(-h - 0.001, 0, 0.02) * 0.3)
for _ in range(2): R = 0.6 * R + 0.4 * (A @ R) / np.asarray(A.sum(1)).ravel()
SV = C + DV * R[:, None]
keepT = (h[DF] > -0.007).any(1); 
# drop old hair; an old vertex counts as hair by its direction, so overhanging flaps go too
Dv = V - C; rv_ = np.linalg.norm(Dv, axis=1); Dv /= rv_[:, None]; dtree = cKDTree(DV); w, j = dtree.query(Dv, k=3)
w = 1 / (w + 1e-4); w /= w.sum(1, keepdims=True); Rsk_v = (Rskin[j] * w).sum(1); Rsh_v = (R[j] * w).sum(1); hdv = hdist(C + Dv * Rsk_v[:, None])
lowb = (V[:, 2] < 1.79) & (V[:, 1] > 0.02); hdv[lowb] = hdist(V)[lowb]; hdv[V[:, 2] < 1.70] = -1
# old texture colour per vertex tells ear skin from hair
from PIL import Image
m0 = np.load(CACHE + "/mesh0.npz"); tx = np.asarray(Image.open(CACHE + "/tex_Image_0.png").convert("RGB")).astype(float)
luv = m0["uv"][m0["tl"]].reshape(-1, 2); lv = d["inv"][m0["tri"]].ravel()
px_ = np.clip((luv * [2048, -2048] + [0, 2048]).astype(int), 0, 2047); lc = tx[px_[:, 1], px_[:, 0]].mean(1)
lum = np.bincount(lv, lc, len(V)) / np.maximum(np.bincount(lv, minlength=len(V)), 1)
earlike = (lum > 95) & (np.abs(V[:, 0] + 0.0045) > 0.076) & (V[:, 2] < 1.8535) & (V[:, 1] > -0.002) & (V[:, 1] < 0.062) & (rv_ > Rsk_v + 0.003)
old = (hdv > 0.003) & ~earlike
dropT = old[T].sum(1) >= 2
# what is left near the hairline must sit under the volume; old hair slab behind the ear is pulled to the skin
Vn = V.copy(); near = (hdv > -0.012) & ~earlike & (V[:, 2] > 1.752) & (V[:, 2] < 1.97)
lim = np.where(hdv > 0, Rsh_v - 0.0015, Rsk_v + 0.0012); rr = np.where(near, np.minimum(rv_, lim), rv_); Vn = C + Dv * rr[:, None]; Vn[~near] = V[~near]
# relax: raised sideburn edge strongly, the rest of the skin lightly (volume preserving)
E2 = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); nV = len(V); A2 = coo_matrix((np.ones(len(E2)), (E2[:, 0], E2[:, 1])), shape=(nV, nV)).tocsr(); A2 = ((A2 + A2.T) > 0).astype(float)
L2 = diags(1 / np.maximum(np.asarray(A2.sum(1)).ravel(), 1)) @ A2
ax_ = np.abs(V[:, 0] + 0.0045)
temple = (smoothstep(0.050, 0.060, ax_) * smoothstep(1.785, 1.80, V[:, 2]) * smoothstep(-0.075, -0.060, V[:, 1]) * smoothstep(0.012, 0.000, V[:, 1]) * ~earlike)[:, None]
behind = (smoothstep(0.045, 0.055, ax_) * smoothstep(1.752, 1.765, V[:, 2]) * smoothstep(0.045, 0.055, V[:, 1]) * ~earlike)[:, None]
for _ in range(60): Vn += 0.6 * np.maximum(temple, 0.6 * behind) * (L2 @ Vn - Vn)
face = (smoothstep(1.70, 1.715, V[:, 2]) * smoothstep(0.03, 0.0, V[:, 1]))[:, None]
# keep nostrils, lips and eyelids crisp
crisp = np.zeros(nV)
for c, r in (((-0.008, -0.13, 1.803), .017), ((-0.008, -0.12, 1.777), .030), ((-0.042, -0.105, 1.846), .019), ((0.023, -0.105, 1.846), .019)):
    crisp = np.maximum(crisp, smoothstep(r * 1.3, r * 0.8, np.linalg.norm(V - np.array(c), axis=1)))
fw = face * (1 - 0.75 * crisp[:, None])
for _ in range(14): Vn += 0.50 * fw * (L2 @ Vn - Vn); Vn += -0.53 * fw * (L2 @ Vn - Vn)
print("old tris dropped", dropT.sum(), "of", len(T), "| shell tris", keepT.sum(), "| shell top z %.4f" % SV[:, 2].max(), "| hair over skull mm %.1f" % ((R - Rskin)[np.argmax(DV[:, 2])] * 1000))
used = np.unique(DF[keepT]); mp = -np.ones(n, int); mp[used] = np.arange(len(used))
np.savez(CACHE + "/shell.npz", SV=SV[used], ST=mp[DF[keepT]], h=h[used], Rskin=Rskin[used], dirs=DV[used], Pskin=Pskin[used], dropT=dropT, hdv=hdv, hl=hl, HC=HC, V=Vn, earlike=earlike, C=C)

if __name__ == "__main__" and len(sys.argv) > 1:
    sys.path.insert(0, sys.argv[1]); from geo import shade; from PIL import Image
    TK = T[~dropT]; VV = np.concatenate([Vn, SV]); TT = np.concatenate([TK, DF[keepT] + len(V)])
    col = np.concatenate([np.full((len(V), 3), 215.), np.tile([[110., 85, 60]], (n, 1))])
    ims = [shade(VV, TT, az, c, 760, .00042, col) for az, c in ((0, (-.004, 0, 1.86)), (45, (0, 0, 1.86)), (90, (0, .0, 1.86)), (180, (0, 0, 1.86)), (-45, (0, 0, 1.86)))]
    s = Image.new("RGB", (2280, 1520))
    for i, m in enumerate(ims): s.paste(m, ((i % 3) * 760, (i // 3) * 760))
    im = np.array(Image.open(SRC + "/gen/master_portrait.png").convert("RGB")); P = cam(qp, SV); _, t, _ = raster(P, SV[:, 1], DF[keepT], 1744, 1100); m = t >= 0
    e = m & ~(np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)); im[:1100][e | np.roll(e, 1, 0)] = (0, 255, 80)
    s.paste(Image.fromarray(im).crop((480, 0, 1240, 760)), (1520, 760)); s.save(sys.argv[1] + "/shell.png")
