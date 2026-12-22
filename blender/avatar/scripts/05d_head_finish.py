"""Step 05d (system Python). Finish the head skin made by step 05 and the photo layers of 05c: one even, neutral skin tone (no baked light, no bands), leftovers of the
glasses removed, neutral dark grey-brown eyes, full near-black brows, beard band from ear to chin, graded hair roots, small mole, muted lips,
smooth ribbed collar. Reads head_layers.npz and head0_*.png, writes head_base / head_orm / head_normal.png."""
import sys
import numpy as np, cv2
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates, distance_transform_edt
from avlib import *
SZ = 2048
SKIN_L, SKIN_A, SKIN_B = 60.5, 17.4, 14.2            # tone of the base colour; the render under the site's warm key adds a little of both
hs = np.load(CACHE + "/headskin.npz"); D = np.load(CACHE + "/head_layers.npz"); co = hs["co"].astype(float); pv = hs["pv"]; TL = np.arange(pv.size).reshape(-1, 3)
P = np.stack([hs["uv"][:, 0] * SZ, (1 - hs["uv"][:, 1]) * SZ], 1); _, tid, ba = raster(P, np.zeros(len(P)), TL, SZ, SZ); cov = tid >= 0
pos = interp(co[pv.ravel()], TL, tid, ba).astype(float); nor = nz(interp(vnormals(co, pv)[pv.ravel()], TL, tid, ba).astype(float))
lab = lambda a: cv2.cvtColor((a / 255).astype(np.float32), cv2.COLOR_RGB2LAB); rgb = lambda a: cv2.cvtColor(a.astype(np.float32), cv2.COLOR_LAB2RGB).clip(0, 1) * 255
S = lambda a, b, v: smoothstep(a, b, v).astype(np.float32)
G = gaussian_filter
x, y, z = pos[..., 0] + .0045, pos[..., 1], pos[..., 2]; ax = np.abs(x); az = np.degrees(np.arctan2(x, -(y + .015)))
shirt, eyem, iris0 = D["shirt"] / 255., D["eyem"] / 255., D["iris"] / 255.; sd, db, fn, cn = D["sd"], D["db"], D["fn"], D["cn"]; xyg = D["xyg"]; PL = np.load(CACHE + "/photo_layers.npz"); wL, LOWER, FD, wF = (PL[k].astype(np.float32) for k in ("wL", "lower", "FD", "wF")); NP = PL["npos"]; ux, uy, uz = NP[..., 0] + 8.6, NP[..., 1], NP[..., 2]; zc, band = D["zc"], D["band"]
def ell(c, r, s=.35): return S(1 + s, 1 - s, np.sqrt((((pos - np.array(c)) / np.array(r)) ** 2).sum(-1))) * cov
def nblur(a, w, s):                     # blur that only listens to the pixels in w; coarse blurs on a reduced copy
    k = max(1, int(s // 6)); f = lambda m: G(cv2.resize(m.astype(np.float32), None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA) if k > 1 else m.astype(np.float32), s / k); ww = np.maximum(f(w), 1e-4)
    o = np.stack([f(a[..., c] * w) / ww for c in range(a.shape[2])], -1) if a.ndim == 3 else f(a * w) / ww; r = cv2.resize(o, (SZ, SZ), interpolation=cv2.INTER_LINEAR) if k > 1 else o; return r[..., None] if a.ndim == 3 and r.ndim == 2 else r
fr = lambda k: interp(hs[k].reshape(-1, 3) if hs[k].ndim > 1 else hs[k][:, None], TL, tid, ba)
nT, nN, nS = fr("nT"), fr("nN"), fr("nS"); nB = np.cross(nN, nT) * np.sign(nS)
def flow(F): F = nz(F - (F * nor).sum(-1, keepdims=True) * nor); return np.where(cov[..., None], nz(np.stack([(F * nT).sum(-1), -(F * nB).sum(-1)], -1)), 0).astype(np.float32)
def strands(F, sig, L, seed): n = lic(G(np.random.default_rng(seed).standard_normal((SZ, SZ)).astype(np.float32), sig), flow(F), cov, L); return n / n[cov].std()
L0 = lab(D["head"].astype(np.float32)); Lm = L0[..., 0].copy()
rng = np.random.default_rng(8); pore = G(rng.standard_normal((SZ, SZ)), 1.0) - G(rng.standard_normal((SZ, SZ)), 2.5) * .6; pore = (pore / pore.std()).astype(np.float32)

# ---- regions
brow = S(1.852, 1.858, z) * S(1.887, 1.881, z) * S(.006, .010, ax) * S(.066, .060, ax) * S(-.05, -.06, y)
lips = ell((-.0075, -.112, 1.776), (.029, .022, .0105)) * S(9, 15, L0[..., 1] - .25 * (L0[..., 2] - 10)) * S(30, 40, Lm)
lips = np.clip(G(lips, 2.0), 0, 1)
earz = S(.0775, .0790, ax) * S(1.77, 1.78, z)
hairy = np.maximum(S(46, 34, G(Lm, 1.5)), 0) * (1 - eyem)
skinw = cov * S(43, 54, G(Lm, 2.2)) * (1 - eyem) * (1 - lips) * S(.5, .1, shirt) * S(1.0, -1.0, sd) * (1 - G((ell((-.0075, -.13, 1.803), (.017, .02, .006)) > .5).astype(np.float32), 3))
skinw = np.where(G(skinw.astype(np.float32), 3) > .55, skinw, 0)

# ---- 1. even skin: remove the baked light, the bands and everything the old glasses left
low = nblur(L0, skinw, 55); mid = nblur(L0, skinw, 7)
calm = np.maximum.reduce([S(1.880, 1.886, z) * S(-.02, -.03, y), S(38, 50, np.abs(az)) * S(1.795, 1.805, z) * S(.0, -.012, y), .55 * S(1.80, 1.79, z) * S(1.735, 1.745, z), S(1.735, 1.725, z)]) * (1 - earz)   # forehead, temples and side of the face, neck
under = S(1.838, 1.834, z) * S(1.806, 1.812, z) * S(.014, .020, ax) * S(-.06, -.07, y)                 # below the eyes
kmid = 1 - .72 * calm - .30 * under * (1 - calm)
dm = mid - low; det = L0 - mid
gone = np.clip(calm + .0, 0, 1) * S(-3.0, -9.0, det[..., 0]) * S(1.80, 1.81, z) * (1 - brow) * S(-4, -7, sd)         # dark leftovers: wisps, temple-arm line, frame edge
det[..., 0] = det[..., 0] * (1 - gone) + (pore * 1.1) * gone
fm = np.clip(det[..., 0], -7, 5)                                                                       # keep pores and freckles, cap strong marks on clean skin
det[..., 0] = np.where(skinw > .5, fm * (1 - .15 * calm), det[..., 0])
lowL = SKIN_L + .38 * np.clip(low[..., 0] - np.median(low[skinw > .5][:, 0]), -14, 12)
Ls = lowL + dm[..., 0] * kmid + det[..., 0]
blush = 1.8 * np.maximum(ell((-.0045, -.13, 1.812), (.018, .03, .016)), .7 * np.maximum(ell((-.045, -.09, 1.812), (.018, .03, .014)), ell((.036, -.09, 1.812), (.018, .03, .014)))) + 1.6 * earz
As = SKIN_A + blush + .22 * np.clip(low[..., 1] - np.median(low[skinw > .5][:, 1]), -6, 6) + (dm[..., 1] * .35 + det[..., 1] * .55)
Bs = SKIN_B - .3 * blush + .18 * np.clip(low[..., 2] - np.median(low[skinw > .5][:, 2]), -8, 8) + (dm[..., 2] * .35 + det[..., 2] * .55)
sk = np.stack([Ls, As, Bs], -1)
# hair on skin (beard, stubble, brows): keeps its lightness, colour slides from the skin tone to near-neutral as it gets darker
t = S(18, 50, Lm); la = nblur(L0[..., 1:], cov * 1., 30)
hb = np.stack([Lm + (lowL - low[..., 0]) * S(24, 56, Lm), 2.0 + (SKIN_A - 2.0) * t + .30 * (L0[..., 1] - la[..., 0]) * t, 1.4 + (SKIN_B - 1.4) * t + .20 * (L0[..., 2] - la[..., 1]) * t], -1)
hb[..., 0] = np.where(hb[..., 0] < 22, 11 + hb[..., 0] * .5, hb[..., 0])                                  # no solid black
w = np.clip(G(skinw, 2.0), 0, 1)[..., None]; O = hb * (1 - w) + sk * w

# ---- single hairs, drawn one by one along a direction field: tapered, jittered, irregular
def uvpix(p3): d = np.where(cov, np.linalg.norm(pos - np.array(p3), axis=-1), 9); i = np.unravel_index(np.argmin(d), d.shape); return i[1], i[0]
gx3 = np.linalg.norm(np.diff(pos, axis=1, append=pos[:, -1:]), axis=-1); gx3 = np.where(cov & (gx3 < .002) & (gx3 > 2e-5), gx3, np.nan); pxmm = 1 / np.nanmedian(gx3) / 1000; print("texture px per mm %.2f" % pxmm)
def hairs(dens, U, per_mm2, length, width, Lr, jitter=.35, curl=.5, seed=0, tint=(1.6, 1.0), alpha=.9):
    """dens 0..1 (chance of a root), length mm (lo, hi), width px (lo, hi), Lr lightness range. Returns alpha and Lab layers."""
    r = np.random.default_rng(seed); K = 2; pr = np.clip(dens, 0, 1).ravel().astype(np.float64); n = int(pr.sum() / pxmm ** 2 * per_mm2); i = r.choice(pr.size, n, p=pr / pr.sum()); Y, X = np.divmod(i, SZ); X = X + r.random(n); Y = Y + r.random(n)
    A = np.zeros((SZ * K, SZ * K), np.uint8); C = np.zeros((SZ * K, SZ * K), np.uint8); st = 9; ln = r.uniform(*length, n) * pxmm; wd = r.uniform(*width, n) * K; lv = r.uniform(*Lr, n); a0 = r.normal(0, jitter, n); a1 = r.normal(0, curl, n)
    P_ = np.stack([X, Y], 1); rows = [P_.copy()]
    for q in range(st):
        u = U[np.clip(P_[:, 1].astype(int), 0, SZ - 1), np.clip(P_[:, 0].astype(int), 0, SZ - 1)]; g_ = a0 + a1 * q / st; c_, s_ = np.cos(g_), np.sin(g_); P_ = P_ + np.stack([u[:, 0] * c_ - u[:, 1] * s_, u[:, 0] * s_ + u[:, 1] * c_], 1) * (ln / st)[:, None]; rows.append(P_.copy())
    R = np.round(np.stack(rows, 1) * K * 8).astype(np.int32)
    for m in range(n):
        for q in range(st):
            a_ = 1 - .75 * (q / st) ** 2; th = max(1, int(round(wd[m] * (1 - .6 * q / st)))); p0, p1 = tuple(map(int, R[m, q])), tuple(map(int, R[m, q + 1])); cv2.line(C, p0, p1, int(lv[m] * 2.5), th + 1, cv2.LINE_8, 3); cv2.line(A, p0, p1, int(255 * a_), th, cv2.LINE_AA, 3)
    al = cv2.resize(A.astype(np.float32) / 255, (SZ, SZ), interpolation=cv2.INTER_AREA); Cw = (C > 0).astype(np.float32); cl = cv2.resize(C.astype(np.float32), (SZ, SZ), interpolation=cv2.INTER_AREA) / np.maximum(cv2.resize(Cw, (SZ, SZ), interpolation=cv2.INTER_AREA), 1e-3) / 2.5
    print("  hairs", n); return al * alpha * cov, np.stack([cl, 0 * cl + tint[0], 0 * cl + tint[1]], -1)
def over(O, L_): k = L_[0][..., None]; return O * (1 - k) + L_[1] * k
relief = np.zeros((SZ, SZ), np.float32); sg = np.sign(x); wob = lambda a, b: np.sin(x * a + z * b + 1.3) * np.cos(y * a * .8 - z * b * .6)

# ---- 2. clear the generated mole and brows, bring in the photographed forehead and lower face
yy, xx = np.mgrid[0:SZ, 0:SZ]; pores = pore * 1.0; bare3 = np.stack([lowL + pores, SKIN_A + blush, SKIN_B - .3 * blush], -1)
gb = S(1853.8, 1856, uz) * S(1882, 1878, uz) * S(68, 63, np.abs(ux)) * S(-45, -52, uy) * (1 - G(eyem, 4)); gb = np.maximum(gb, S(26, 18, np.hypot(xx - 304, yy - 1475))) * cov
O = O * (1 - gb[..., None]) + bare3 * gb[..., None]
fz = S(1864, 1872, uz) * S(-15, -30, uy) * cov * S(1.0, -1.0, sd); fo = bare3.copy(); fo[..., 0] = lowL + FD + .35 * pore; fo[..., 1:] += np.clip(-FD, 0, 8)[..., None] * np.array([.12, .10]); O = O * (1 - fz[..., None]) + fo * fz[..., None]
low3 = LOWER.copy(); bump = S(3.2, 1.8, np.hypot(ux - 8.6, uz - 1772.2)) * (uy < -90); low3 = low3 * (1 - bump[..., None]) + nblur(low3, wL * (1 - bump), 10) * bump[..., None]
lm = np.clip(G(lips, 4), 0, 1); hk = np.maximum(46 - low3[..., 0], 0); low3 = low3 + np.stack([.24 * hk * (1 - lm) + 1.5 * lm, .03 * hk * (1 - lm) + 8.5 * lm, .03 * hk * (1 - lm) - .5 * lm], -1); lowl = lm * S(1779, 1776, uz); lc_ = nblur(low3, lm * (low3[..., 0] > 38), 14); low3[..., 1:] += (lm * .75)[..., None] * (lc_[..., 1:] - low3[..., 1:]); low3[..., 0] += .45 * lm * (lc_[..., 0] - low3[..., 0]) * (low3[..., 0] > 38); low3 += np.stack([-7.5 * lowl - 2.0 * lm, 2.5 * lowl, -2.0 * lm], -1); bd = np.clip(G(np.clip((50 - low3[..., 0]) / 25, 0, 1) * wL, 7) * 1.5, 0, 1) * (1 - lm); low3[..., 0] -= 3.0 * bd * S(30, 50, low3[..., 0]); low3[..., 1:] *= (1 - .20 * bd * S(24, 44, low3[..., 0]))[..., None]; O = O * (1 - wL[..., None]) + low3 * wL[..., None]
hole = np.zeros((SZ, SZ, 1), np.float32); near_mole = np.zeros((SZ, SZ), bool); real = wL

# ---- 3. eyes: painted iris in the frame of the no-glasses image
for cx, cy in ((1004., 357.2), (1131., 354.2)):
    ic = np.unravel_index(np.where(cov & (y < -.05), np.hypot(xyg[..., 0] - cx, xyg[..., 1] - cy), 1e9).argmin(), (SZ, SZ)); q = np.stack([NP[..., 0] - NP[ic][0], NP[ic][2] - NP[..., 2]], -1) / 5.95; q[..., 1] += .10; near_ = (np.hypot(q[..., 0], q[..., 1]) < 4.2) & cov & (y < -.05); r = np.hypot(q[..., 0], q[..., 1]); an = np.arctan2(q[..., 1], q[..., 0])
    f1 = G(np.random.default_rng(int(cx)).standard_normal(240), .9, mode="wrap"); f1 /= f1.std(); f2 = np.random.default_rng(int(cy)).standard_normal(60)
    fib = np.interp((an * 57.2958) % 360, np.arange(0, 361, 1.5), np.r_[f1, f1[0]]); fib2 = np.interp((an * 57.2958) % 360, np.arange(0, 361, 6), np.r_[f2, f2[0]])
    ringi = S(1.0, .80, r); pup = S(.42, .35, r); IL = 21.0 + 4.5 * S(.95, .55, r) + (2.0 * fib + 1.3 * fib2) * S(.38, .5, r) * S(1.0, .8, r) - 11 * (1 - ringi) - 5.0 * S(.15, -.75, q[..., 1]) + 3.0 * S(.0, .7, q[..., 1]) * S(.95, .7, r)
    IL = IL * (1 - pup) + 4.5 * pup; irisL = np.stack([IL, 3.4 + .8 * S(.8, .45, r), 6.0 + 2.4 * S(.85, .45, r)], -1); irisL[..., 1:] *= (1 - .8 * pup)[..., None]
    sc = nblur(L0, (eyem > .8) * (r > 1.12) * near_ * 1., 5); sL = np.clip(sc[..., 0], 50, 76); sL = 59 + .40 * (sL - 62) - 17 * S(-.05, -.75, q[..., 1]) - 8 * S(1.4, 2.3, r)
    scl = np.stack([sL, 4.2 + 4.5 * S(1.5, 2.4, r), np.full_like(sL, 5.0)], -1); wi = S(1.08, .95, r)[..., None]; E = scl * (1 - wi) + irisL * wi
    ca = .85 * S(.17, .07, np.hypot(q[..., 0] + .27, q[..., 1] + .33)); E = E * (1 - ca[..., None]) + np.array([84., 0, -1]) * ca[..., None]        # one small catchlight, window side
    we = (eyem * near_)[..., None]; O = np.where(near_[..., None], O * (1 - we) + E * we, O)
eyd = distance_transform_edt(eyem < .5); eyn = S(10 * pxmm, 5 * pxmm, eyd) * (1 - eyem) * S(-.05, -.06, y) * S(1.861, 1.856, z) * cov              # skin around the eyes: less purple and less dark, softer lower lashes
belowlid = S(0, 4, xyg[..., 1] - np.where(x < 0, 360., 357.)) * eyn; soft = nblur(O, (1 - eyem) * cov, 6); O[..., 0] -= np.minimum(O[..., 0] - soft[..., 0], 0) * .72 * belowlid; wide = nblur(O, (1 - eyem) * cov * S(44, 54, O[..., 0]), 26); lidz = S(16 * pxmm, 9 * pxmm, eyd) * (1 - eyem) * S(-45, -52, uy) * S(1858, 1855, uz) * S(1.2 * pxmm, 3.2 * pxmm, eyd); belw = S(0, 5, xyg[..., 1] - np.where(x < 0, 366., 363.)); O[..., 0] += lidz * (.50 + .32 * belw) * np.maximum(wide[..., 0] - 3.5 - O[..., 0], 0)
hue = np.clip(np.maximum(lidz, eyn) * 1.2, 0, 1); tl = S(12, 52, O[..., 0]); O[..., 1] += hue * (3.2 + (SKIN_A + .5 - 3.2) * tl - O[..., 1]); O[..., 2] += hue * (2.4 + (SKIN_B - 1.5 - 2.4) * tl - O[..., 2])
tmp = cov * S(44, 50, np.abs(az)) * S(74, 66, np.abs(az)) * S(1838, 1844, uz) * S(1868, 1862, uz) * S(-8, -20, uy) * S(-1, -4, sd) * (1 - G(eyem, 4)); O = O * (1 - tmp[..., None]) + bare3 * tmp[..., None]
tt = S(15, 48, O[..., 0]) * eyn; O[..., 0] += 4.0 * tt * S(60, 42, nblur(O[..., :1], (1 - eyem) * cov, 9)[..., 0]); O[..., 1] += tt * (np.minimum(O[..., 1], SKIN_A + 1.0) - O[..., 1]) * .8; O[..., 2] += tt * (np.maximum(O[..., 2], SKIN_B - 3.5) - O[..., 2]) * .7

# ---- 4. brows: outline measured on ref_e (thickness, arch) and ref_a (relaxed height); drawn hair by hair
BR = dict(R=([206, 211, 216, 222.7, 231, 242.7, 256, 266, 272.7, 277, 281], [238, 233.5, 229.8, 226.5, 223.2, 220.8, 220.2, 221.8, 225.4, 230, 235], [1, 4, 7, 9.5, 11, 12, 12.3, 11.8, 10.5, 8.5, 6]), L=([303, 307.7, 314.3, 326, 342.7, 359.3, 372.7, 381, 388, 393], [230, 224.5, 219.3, 216.4, 215.5, 216.2, 218, 220.3, 223.8, 227.5], [7, 9.5, 11.5, 12.2, 12.2, 11.5, 10, 8, 5, 1.5]))
from scipy.interpolate import PchipInterpolator as Pc
qa = PL["qa"]; bz = np.zeros((SZ, SZ), np.float32); vb = np.full((SZ, SZ), 9., np.float32); lat = np.zeros((SZ, SZ), np.float32)
for sd_, (bx, bt, bh) in BR.items():
    m = (ux < 0 if sd_ == "R" else ux > 0) & cov & (uy < -40); q0 = qa[..., 0].clip(bx[0], bx[-1]); v_ = (qa[..., 1] - Pc(bx, bt)(q0) - (2.7 if sd_ == 'R' else 1.7)) / np.maximum(.92 * Pc(bx, bh)(q0), 1); e_ = np.minimum(qa[..., 0] - bx[0], bx[-1] - qa[..., 0]); vb = np.where(m, v_, vb); bz = np.where(m, S(-.5, 4, e_), bz); med = (bx[-1] - qa[..., 0]) if sd_ == "R" else (qa[..., 0] - bx[0]); lat = np.where(m, med / 1.44, lat)
bz = (bz * (1 - G(eyem, 3))).astype(np.float32); body = S(-.06, .34, vb) * S(1.10, .84, vb) * bz; body *= .50 + .42 * S(1, 12, lat)
O[..., 0] -= 5.0 * bz * S(.7, 1.3, vb) * S(1850, 1855, uz) * S(30, 50, O[..., 0])
out_ = S(18, 36, lat); inn = S(10, 1, lat); up_b = .42 * (1 - out_) + 1.0 * inn - .50 * out_ + .35 * (vb - .5); FB = np.stack([sg * (1 - .72 * inn), .0 * x, up_b], -1); UB = flow(FB)
O[..., 0] -= 20 * G(body, 3) * S(25, 50, O[..., 0]); O[..., 1:] -= G(body, 3)[..., None] * np.array([6., 8.])
for q, (n_, ln_, wd_, lr_) in enumerate((((1.5), (4.5, 8.0), (.7, 1.15), (12, 18)), ((1.6), (4.0, 8.5), (.5, .9), (13, 25)))): Lb_ = hairs(body ** 1.3, UB, n_, ln_, wd_, lr_, .22, .28, 21 + q, alpha=.88); O = over(O, Lb_); relief += 2.0 * Lb_[0]

# ---- 5. beard: one band from the ear to the chin, no solid black under the jaw
fwd = np.interp(z, [1.735, 1.752, 1.772, 1.786, 1.796, 1.806, 1.822, 1.850, 1.866], [-.115, -.104, -.086, -.0640, -.0490, -.0400, -.0355, -.0335, -.031])       # front edge of the band, by height
bck = np.interp(z, [1.735, 1.752, 1.762, 1.772, 1.786, 1.850], [-.055, -.040, -.022, -.013, -.0095, -.0095]); jit = .0020 * cn
bandm = S(-.0045, .0065, y - fwd + jit) * S(.0025, -.0025, y - bck + jit * .5) * S(.045, .054, ax) * (1 - earz) * S(1.742, 1.752, z) * S(1.872, 1.862, z)
FD = np.stack([-.10 * sg, -.30 + .25 * wob(210, 180), -1 + 0 * x], -1); UD = flow(FD); bare = S(20, 44, nblur(O[..., :1], cov * 1., 5)[..., 0]); s1 = strands(FD, .9, 15, 31)
bandm = bandm * (1 - real); O[..., 0] -= 11 * bandm * bare * S(30, 50, O[..., 0]); Ls_ = hairs(bandm * (.25 + .75 * bare), UD, 1.7, (4, 8.5), (.55, 1.05), (13, 26), .38, .6, 31, alpha=.88); O = over(O, Ls_); relief += 2.5 * Ls_[0]
cheek = S(-.016, .004, y - fwd + jit * 1.6) * (1 - bandm) * S(.030, .042, ax) * S(1.752, 1.765, z) * S(1.812, 1.800, z) * bare; cheek = cheek * (1 - real); Lc_ = hairs(cheek, UD, .30, (3, 6), (.5, .8), (18, 32), .5, .6, 32, alpha=.75); O = over(O, Lc_)
flatb = nblur(O[..., :1], cov * 1., 9)[..., 0]; under_ = S(.10, .45, -nor[..., 2]) * S(1.715, 1.724, z) * S(1.765, 1.755, z) * S(.0, -.012, y) * S(.070, .062, ax) * S(21, 14, flatb) * (1 - real); O[..., 0] = O[..., 0] * (1 - under_) + (17.5 + 3.4 * np.clip(s1, -1.5, 2)) * under_
# the join of beard and throat: the projection left a bright slit and a hard dark dash
jz = S(1.716, 1.724, z) * S(1.752, 1.745, z) * S(-.030, -.040, y) * S(.060, .050, ax) * S(26, 38, flatb) * (1 - real); O = O * (1 - jz[..., None]) + nblur(O, (O[..., 0] > 40) * cov * (1 - shirt), 12) * jz[..., None]; O[..., 0] += jz * pore
thr = S(1.722, 1.730, z) * S(1.750, 1.742, z) * S(-.030, -.045, y) * S(.055, .045, ax) * S(24, 40, flatb); Lt_ = hairs(thr, UD, .55, (3, 7), (.45, .8), (18, 34), .7, .8, 33, alpha=.7); O = over(O, Lt_)

# ---- 6. hair roots: single hairs over about 9 mm of skin, flatter at the top, squarer at the temples, irregular
azh = np.degrees(np.arctan2(pos[..., 0] - HC0[0], -(pos[..., 1] - HC0[1]))); aa = np.abs(azh); shift = 4.2 * np.exp(-(aa / 24) ** 2) - 3.0 * np.exp(-((aa - 47) / 11) ** 2) + 1.2 * cn
sdm = sd + shift; frontal = S(125, 105, aa); wid = 9.0 * frontal + 6.0 * (1 - frontal); notear = (1 - .9 * G(D["isear"].astype(np.float32), 4)) * S(1.735, 1.745, z) * cov
HL = np.load(CACHE + "/hairline.npz"); ha = np.degrees(np.arctan2(NP[..., 0] - HL["centre"][0], NP[..., 2] - HL["centre"][1])); hr_ = np.hypot(NP[..., 0] - HL["centre"][0], NP[..., 2] - HL["centre"][1])
sdf = (hr_ - np.interp(ha, HL["ang"], HL["rad"])) / np.clip(-nor[..., 1], .45, 1) + .9 * cn + .5 * fn; hw = S(-30, -50, uy) * S(76, 66, np.abs(ha)) * (uz > 1850); sdm = sdm * (1 - hw) + sdf * hw; wid = wid * (1 - hw) + 4.6 * hw          # front: the mean photographed hairline
g = np.clip((sdm + wid) / (wid + 1.5), 0, 1) ** 1.6 * notear; solid = np.maximum(np.clip((1.6 - db) / 1.2, 0, 1) * notear, hw * S(3.5, 7, sdf) * cov)
wv = wob(150, 120); FH = fields(pos, nor); BH = np.cross(nor, FH); FH = nz(FH * np.cos(.35 * wv)[..., None] + BH * np.sin(.35 * wv)[..., None]); O[..., 0] -= 13 * g * S(25, 50, O[..., 0])
g2 = np.clip(g * 1.15, 0, 1); Lr_ = hairs(g2, flow(FH), 3.0, (3, 7.5), (.45, .9), (10, 20), .45, .6, 41, (1.2, .3), .90); O = over(O, Lr_); O = O * (1 - solid[..., None]) + np.stack([11 + 1.6 * np.clip(fn, -2, 2), 0 * x + 1.2, 0 * x + .3], -1) * solid[..., None]; root = np.maximum(Lr_[0], solid)
mx, my = PL["mole"]; J2 = np.linalg.norm(NP - NP[my, mx], axis=-1); e1 = np.array([1., 0, 0]); e2 = np.cross(nor[my, mx], e1); dm_ = NP - NP[my, mx]; near2 = (J2 < 9) & cov; mu, mv = (dm_ * e1).sum(-1), (dm_ * nz(e2)).sum(-1)
dd = np.sqrt((mu / 1.75) ** 2 + (mv / 2.35) ** 2) + .10 * G(rng.standard_normal((SZ, SZ)), 4) * 7; mo = S(1.25, .55, dd) * near2; O = O + np.stack([-25 * mo + 1.8 * mo * pore, 1.5 * mo, -2.0 * mo], -1)

# ---- 7. lips, ears, throat
ll = lips[..., None]; mL = np.stack([O[..., 0] * 0 + L0[..., 0] + 1.0, SKIN_A + 4.2 + .45 * (L0[..., 1] - 26), SKIN_B - 4.5 + .4 * (L0[..., 2] - 12)], -1); crack = S(36, 26, Lm); mL[..., 1] = mL[..., 1] * (1 - .5 * crack); ll = ll * (1 - real[..., None]); O = O * (1 - ll) + mL * ll
backear = earz * S(.05, .30, nor[..., 1]) * (1 - root); es = nblur(O, earz * (O[..., 0] > 40), 16); O = O * (1 - .8 * backear[..., None]) + es * .8 * backear[..., None]
base = rgb(O)

# ---- 8. collar: ribbed band, one line of stitching, soft contact shadow on the neck
bs = lab(np.asarray(Image.open(CACHE + "/head0_base.png").convert("RGB")).astype(np.float32)); th = np.arctan2(pos[..., 0] + .004, -(y - .02)); dn = zc - z
rib = np.cos(th * 260) * S(.0012, .0025, dn) * S(.86, .78, dn / band); st_ = np.exp(-((dn / band - .90) / .035) ** 2) * (.5 + .5 * np.sign(np.cos(th * 190))) ; edge_ = np.exp(-(dn / .0013) ** 2); fold = np.exp(-((dn / band - .80) / .045) ** 2)
grain = G(rng.standard_normal((SZ, SZ)), .8); grain /= grain.std(); shL = np.median(bs[(shirt > .9) & cov][:, 0]) + .9 * grain + .9 * rib - 3.0 * fold + 1.6 * st_ + 1.3 * edge_; ab = np.median(bs[(shirt > .9) & cov][:, 1:], 0); sh3 = rgb(np.stack([shL, 0 * shL + ab[0], 0 * shL + ab[1]], -1))
up_ = np.maximum(z - zc, 0); cont = 1 - .34 * np.exp(-up_ / .0035) * (z > zc - .001) * S(1.74, 1.73, z) * (1 - shirt); base = (base * cont[..., None]) * (1 - shirt[..., None]) + sh3 * shirt[..., None]

# ---- maps
lum = lab(base)[..., 0]; dark = G(S(44, 30, G(lum, 2.0)) * (1 - shirt) * (1 - eyem), 2)
orm = np.asarray(Image.open(CACHE + "/head0_orm.png").convert("RGB")).astype(np.float32) / 255; tz = np.maximum(ell((-.0045, -.13, 1.815), (.016, .03, .028)), .6 * ell((-.0045, -.10, 1.890), (.040, .04, .022)))
rough = .585 - .05 * tz - np.clip(G(lum, .7) - G(lum, 5), -6, 6) * .005; rough = rough * (1 - dark) + .78 * dark; rough = rough * (1 - lips) + .50 * lips; rough = rough * (1 - eyem) + .16 * eyem; rough = rough * (1 - shirt) + .93 * shirt
orm = np.stack([np.ones((SZ, SZ)), rough.clip(.05, 1), np.zeros((SZ, SZ))], -1) * 255
nm = np.asarray(Image.open(CACHE + "/head0_normal.png").convert("RGB")).astype(np.float32) / 127.5 - 1; nx, ny = nm[..., 0] / np.maximum(nm[..., 2], .3), nm[..., 1] / np.maximum(nm[..., 2], .3)
mcn = sum(S(-.5, 3, (NP[..., 0] - cx_) * s_) * S(14, 8, (NP[..., 0] - cx_) * s_) * S(9, 5, np.abs(uz - cz_)) for cx_, cz_, s_ in ((-39.5, 1779.8, -1), (22.2, 1782.3, 1))) * (uy < -55); kill = np.clip(np.maximum.reduce([D["nape"], .75 * calm * (1 - dark), shirt * S(.0, .002, dn), .9 * eyem, .85 * mcn]), 0, 1); nx, ny = nx * (1 - kill), ny * (1 - kill)
# broken patches of the generated normal map (they showed as blue-grey dashes on the nose and cheeks): small outliers on bare skin take the direction around them
bare = cov & (dark < .15) & (eyem < .05) & (shirt < .05) & (np.clip(bandm, 0, 1) < .3) & (pos[..., 1] < -.02); lx, ly = nblur(nx, bare.astype(np.float32), 14), nblur(ny, bare.astype(np.float32), 14); bad = bare & (np.hypot(nx - lx, ny - ly) > .16); bad = cv2.dilate(bad.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0; ok_ = (bare & ~bad).astype(np.float32); mk = G(bad.astype(np.float32), 1.5) * bare; nx, ny = nx * (1 - mk) + nblur(nx, ok_, 10) * mk, ny * (1 - mk) + nblur(ny, ok_, 10) * mk; print("normal patches healed", int(bad.sum()), "px of", int(bare.sum()))
hg = G(pore, .6) * .9 * (1 - dark) * (1 - eyem) * (1 - shirt) + (rib * 1.2 - 5 * fold + 1.6 * st_ + .5 * grain) * shirt + relief; gy, gx = np.gradient(hg); nx, ny = nx - gx * .045, ny + gy * .045
nm = np.stack([nx, ny, np.ones_like(nx)], -1); nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
np.savez_compressed(CACHE + "/head_masks.npz", skin=(np.clip(w[..., 0], 0, 1) * 255).astype(np.uint8), root=(root * 255).astype(np.uint8), g=(g * 255).astype(np.uint8), beard=(np.clip(bandm, 0, 1) * 255).astype(np.uint8))
idx = distance_transform_edt(~cov, return_distances=False, return_indices=True)
for a, n in ((base, "head_base"), (orm, "head_orm"), (nm * 127.5 + 127.5, "head_normal")): Image.fromarray(a[idx[0], idx[1]].clip(0, 255).round().astype(np.uint8)).save(f"{CACHE}/{n.replace('head_', 'head1_')}.png")          # round 3: step 23 paints on top of head1_* and writes head_*
print("skin Lab", np.median(lab(base)[skinw > .5], 0).round(1))
