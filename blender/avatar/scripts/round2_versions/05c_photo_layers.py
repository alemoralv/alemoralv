"""Step 05c (system Python). Bring the real photos into the head texture: every texel looks up its place in each photo through the fitted cameras (05b), with a small
2D correction that makes the landmarks coincide. Baked light is taken out. Writes photo_layers.npz: lower face / nose / forehead colour, real brows, masks."""
import numpy as np, cv2, glob
from scipy.ndimage import gaussian_filter as G
from scipy.interpolate import RBFInterpolator
from scipy.spatial.transform import Rotation as Ro
from avlib import *
from facelm import *
SZ = 2048; SKIN = np.array([60.5, 17.4, 14.2])
F = np.load(CACHE + "/face_fit.npz"); hs = np.load(CACHE + "/headskin.npz"); pv = hs["pv"]; TL = np.arange(pv.size).reshape(-1, 3); new = F["new"]; C0 = F["C0"]; BASE = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float); VW = list(F["views"]); X1 = dict(zip(F["names"], F["X1"]))
S = lambda a, b, v: smoothstep(a, b, v).astype(np.float32)
lab = lambda a: cv2.cvtColor((a / 255).astype(np.float32), cv2.COLOR_BGR2LAB)
def cam(v): p = F["cams"][VW.index(v)]; return Ro.from_rotvec(p[:3]).as_matrix(), p[3:5], np.exp(p[5]), DIST[v][0] * np.exp(p[6]), np.array(PP[v])
def proj(X, c): R, t, s, D, pp = c; q = (X - C0) @ BASE.T @ R.T; w = D / (D + q[:, 2:3]); return pp + (s * q[:, :2] + t - pp) * w, q[:, 2] + D
def eye(c): R, t, s, D, pp = c; return C0 - (R @ BASE).T @ np.array([(t - pp)[0] / s, (t - pp)[1] / s, D])
P = np.stack([hs["uv"][:, 0] * SZ, (1 - hs["uv"][:, 1]) * SZ], 1); _, tid, ba = raster(P, np.zeros(len(P)), TL, SZ, SZ); cov = tid >= 0
pos = interp(new[pv.ravel()], TL, tid, ba).astype(float); nor = nz(interp(vnormals(new, pv)[pv.ravel()], TL, tid, ba).astype(float)); x, y, z = pos[..., 0] + 8.6, pos[..., 1], pos[..., 2]; PXMM = 5.8
photo = {v: cv2.imread(glob.glob("../src/refs/ref_%s_*" % v)[0]).astype(np.float32) for v in "abcde"}
def warp2(v, c):                                    # landmark residual in the photo, spread smoothly
    ks = [k for k in PH[v] if k in X1 and k[:3] not in ("pup", "eye", "ear", "chi") and k not in SURF_ONLY]; A = proj(np.array([X1[k] for k in ks]), c)[0]; B = np.array([PH[v][k] for k in ks]); s = c[2]; far = np.array([[a, b] for a in np.linspace(-90, 90, 5) for b in (-110, 110)]) * s + A.mean(0); d = np.r_[B - A, np.zeros((len(far), 2))]; d *= np.minimum(1, 6 * s / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)); return RBFInterpolator(np.r_[A, far] / s, d, kernel="thin_plate_spline", smoothing=4.)
from scipy.ndimage import map_coordinates
def map_coordinates_2(g, m): return np.stack([map_coordinates(g[..., i], [m[:, 1], m[:, 0]], order=1, mode="nearest") for i in (0, 1)], 1)
def sample(v, k=1.):
    c = cam(v); q, zz = proj(pos[cov], c); f = warp2(v, c); gx = np.linspace(q[:, 0].min(), q[:, 0].max(), 70); gy = np.linspace(q[:, 1].min(), q[:, 1].max(), 70); gg = f(np.stack(np.meshgrid(gx, gy), -1).reshape(-1, 2) / c[2]).reshape(70, 70, 2).astype(np.float32); m = np.stack([(q[:, 0] - gx[0]) / (gx[1] - gx[0]), (q[:, 1] - gy[0]) / (gy[1] - gy[0])], 1).astype(np.float32); dq = map_coordinates_2(gg, m)
    Q = np.full((SZ, SZ, 2), -99, np.float32); Q[cov] = q + dq; o = cv2.remap(photo[v], Q[..., 0], Q[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).clip(0, 255); face = (nz(eye(c) - pos) * nor).sum(-1) * cov
    kk = 3. if v in "ab" else 1.; W, H = int(PP[v][0] * 2 * kk), int(PP[v][1] * 2 * kk); qq, Z = proj(new, c); zb = raster((qq * kk)[pv.ravel()], Z[pv.ravel()], TL, W, H)[0]; dz = np.zeros((SZ, SZ)); dz[cov] = zz; q0 = np.full((SZ, SZ, 2), -99, np.float32); q0[cov] = q; zs = cv2.remap(zb.astype(np.float32), q0[..., 0] * kk, q0[..., 1] * kk, cv2.INTER_NEAREST, borderValue=0); vis = (dz < zs + 3) & cov
    return lab(o), face.astype(np.float32), vis, Q
def nblur(a, w, s):
    k = max(1, int(s // 5)); f = lambda m: G(cv2.resize(m.astype(np.float32), None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA) if k > 1 else m.astype(np.float32), s / k); ww = np.maximum(f(w), 1e-5); o = np.stack([f(a[..., i] * w) / ww for i in range(a.shape[2])], -1); return cv2.resize(o, (SZ, SZ), interpolation=cv2.INTER_LINEAR) if k > 1 else o
LB = {v: sample(v) for v in "abcde"}
def delit(v, zone, sig=15., lo=46, keep=.12, hi=5.):
    """photo colour with its light removed: a wide blur over the bare skin inside the zone is moved to one skin tone"""
    I, f, vis, _ = LB[v]; ok = vis * S(.10, .3, f) * zone; L = I[..., 0]; loc = nblur(I, ok, 4 * PXMM)[..., 0]; sk = ok * S(lo - 6, lo + 4, G(L, 1.5)) * S(-3, 0, L - loc + 1.5)
    ill = nblur(I, sk + 1e-4 * ok, sig * PXMM); t = S(18, 48, L); o = I.copy(); o[..., 0] = I[..., 0] * (SKIN[0] / np.maximum(ill[..., 0], 25)) ; d = I[..., 1:] - ill[..., 1:]; o[..., 1:] = SKIN[1:] * t[..., None] + np.array([2.6, 2.0]) * (1 - t[..., None]) + d * (.55 * t[..., None] + .10)
    e = o[..., 0] - SKIN[0]; o[..., 0] = SKIN[0] + np.where(e > 0, hi * np.tanh(e / (hi * 1.6)), e); return o, ok
hp = lambda L, s: L - G(L, s * PXMM)
AZ = np.degrees(np.arctan2(x, -(y + 15)))
# ---- lower face: light and colour from ref_b, single hairs from ref_c / ref_d where no shadow edge runs through
top = S(1804, 1797, z - 9 * S(17, 9, np.abs(x)) * S(-106, -116, y)) * S(-20, -30, y)
B, okb = delit("b", S(1812, 1808, z)); A, oka = delit("a", S(1812, 1808, z)); C, okc = delit("c", S(1809, 1805, z)); Dd, okd = delit("d", S(1809, 1805, z))
wb = okb * S(.12, .34, LB["b"][1]) + 1e-5; wa = .25 * oka * S(.12, .34, LB["a"][1]) * (1 - .9 * S(.2, .5, okb * LB["b"][1])); base = (B * wb[..., None] + A * wa[..., None]) / (wb + wa)[..., None]
shadow = np.maximum(S(34, 28, np.abs(x)) * S(1767, 1771, z), S(1798, 1801, z))                                # nose and lip shadows in ref_c
hc = np.clip(hp(C[..., 0], 1.0), -15, 9); hd = np.clip(hp(Dd[..., 0], 1.0), -15, 9); edge_d = S(9, 5, np.abs(x - (1.05 * (z - 1748) - 2))) * S(1783, 1779, z)
wc = okc * S(.2, .4, LB["c"][1]) * (1 - shadow); wd = okd * S(.2, .4, LB["d"][1]) * (1 - edge_d) * shadow * S(1800, 1797, z) * .8
bl = np.clip(G(S(50, 30, base[..., 0]), 4), 0, 1); det = hc * wc + hd * wd; L = base[..., 0] + det * (.30 + .60 * bl)
L = np.where(L < 24, 14.5 + (L - 14.5) * S(-20, 24, L) * 1.0, L); L = np.maximum(L, 11.5)
lipm = np.clip(G(((B[..., 1] - .35 * (B[..., 2] - 12)) * (okb > .3)).astype(np.float32), 5) - 14.5, 0, 5) / 5 * S(27, 22, np.abs(x)) * S(1763, 1767, z) * S(1788, 1785, z) * S(28, 40, L)
t = S(16, 54, L); a_ = 2.8 + (SKIN[1] - 2.8) * t ** .9; b_ = 2.0 + (SKIN[2] - 2.0) * t; va = np.clip(G(B[..., 1] - SKIN[1], 5), -2.5, 3.5) * S(45, 56, G(L, 3)); a_ = a_ + va * .7
LOWER = np.stack([L, a_, b_], -1); wL = np.clip((okb * S(.10, .28, LB["b"][1]) + oka * S(.12, .3, LB["a"][1])), 0, 1) * top
# ---- forehead: freckles from ref_b, pores from ref_c; the squint folds near the brows are left out
Bf, okf = delit("b", S(1866, 1870, z) * S(-10, -25, y), 14, 50); Cf, okcf = delit("c", S(1866, 1870, z) * S(-10, -25, y), 10, 50); calmz = S(1872, 1884, z)
FD = (.95 * np.clip(hp(Bf[..., 0], 2.6), -14, 3) * okf + .45 * np.clip(hp(Cf[..., 0], .8), -5, 3) * okcf * S(.3, .5, LB["c"][1])) * calmz; wF = okf * S(.15, .35, LB["b"][1]) * calmz
# ---- brows: his right one is fully visible in ref_e (raised); lowered to the relaxed height of ref_a and mirrored for the left, where ref_e is foreshortened
fr = (np.abs(x) < 70) & (y < -40) & cov & (nor[..., 1] < -.2)
def lookup(px, pz):                                 # texel of the front surface at x, z
    if not hasattr(lookup, "t"):
        from scipy.spatial import cKDTree
        ii = np.argwhere(fr); lookup.t = cKDTree(np.stack([x[fr], z[fr]], 1)[::3]), ii[::3]
    return lookup.t[1][lookup.t[0].query(np.stack([px, pz], -1))[1]]
gx, gz = np.meshgrid(np.arange(-62, -6, .16), np.arange(1888, 1846, -.16)); ij = lookup(gx.ravel(), gz.ravel()); E = LB["e"][0][ij[:, 0], ij[:, 1]].reshape(gx.shape + (3,)); np.save(CACHE + "/brow_e.npy", E)
np.savez(CACHE + "/brow_grid.npz", gx=gx, gz=gz, L=E[..., 0])
# ---- marks: place on the skin that agrees best with the photos
def place(m, w):
    e = np.zeros((SZ, SZ)); 
    for v, p in m.items(): e += w[v] * ((LB[v][3] - np.array(p)) ** 2).sum(-1) / cam(v)[2] ** 2
    e[~fr] = 1e9; i = np.unravel_index(np.argmin(e), e.shape); return np.array([i[1], i[0]]), {v: round(float(np.linalg.norm(LB[v][3][i] - np.array(p)) / cam(v)[2]), 2) for v, p in m.items()}, pos[i].round(1)
mole = place({v: PA_["mole"] for v, PA_ in PH.items() if "mole" in PA_}, dict(a=1, b=0, c=0, d=0)); spot = place(dict(a=(329.5, 150.5), b=(235, 175.2)), dict(a=1, b=1)); print("mole", mole, "forehead spot", spot)
up = S(38, 50, np.abs(x)); wL = wL * (1 - up + up * S(1804, 1788, z + 2.5 * G(np.random.default_rng(3).standard_normal((SZ, SZ)), 6) * 20)); neck = S(1746, 1738, z) * S(-78, -66, y); wL = wL * (1 - neck)
np.savez_compressed(CACHE + "/photo_layers.npz", lower=LOWER.astype(np.float16), wL=wL.astype(np.float16), lip=lipm.astype(np.float16), FD=FD.astype(np.float16), wF=wF.astype(np.float16), mole=mole[0], spot=spot[0], qa=LB["a"][3], fa=LB["a"][1], npos=pos.astype(np.float32), shadow=shadow)
