"""Step 07 (system Python), round 3 (round 2 version in round2_versions). Hair rebuilt on the photographs: the volume of step 03 is scaled to the hair outline of ref_a and ref_b (through the fitted
photo cameras), the hairline is the mean of the two photographed hairlines, and fine strand cards grow in about 130 locks, each with its own
direction, wave and curl; single hairs (hair_lines.npz, built by 24) loosen the outline and the hairline. Colour is a warm dark brown.
Texture layout: shell in the top-left 1536 x 1536, 24 strand tiles of 128 x 512 (right column and lower left), grey patch for single hairs.
Writes work/cache/hair_base.png (RGBA), hair_orm.png, hair_normal.png, hair.npz and hairline.npz (used by 05d for the painted roots)."""
import sys
import numpy as np, cv2
from PIL import Image
from scipy.ndimage import gaussian_filter, distance_transform_edt
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Ro
from avlib import *; from facelm import *

SZ, SH = 2048, 1536; rng = np.random.default_rng(11)
sl = np.load(CACHE + "/shell.npz"); C = sl["C"]; SV, ST, h, Pk = sl["SV"].copy(), sl["ST"], sl["h"].copy(), sl["Pskin"].copy()
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
rgb = lambda a: cv2.cvtColor(a.astype(np.float32), cv2.COLOR_LAB2RGB).clip(0, 1) * 255
# ---- fitted photo cameras (05b) and the fitted head
FF = np.load(CACHE + "/face_fit.npz"); co = FF["new"].astype(float); hs = np.load(CACHE + "/headskin.npz"); C0 = FF["C0"]; BASE = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float); VW = list(FF["views"])
def proj(X, v): p = FF["cams"][VW.index(v)]; R, t, s, D = Ro.from_rotvec(p[:3]).as_matrix(), p[3:5], np.exp(p[5]), DIST[v][0] * np.exp(p[6]); q = (X - C0) @ BASE.T @ R.T; z = D + q[:, 2]; return np.array(PP[v]) + (s * q[:, :2] + t - np.array(PP[v])) * (D / z)[:, None], z
kd = cKDTree(hs["co"].astype(float)); mv = (co / 1000 - hs["co"])                                           # the scalp moves with the head skin of 05b
def carry(X): d, i = kd.query(X, k=8); w = 1 / (d + 2e-3) ** 2; w /= w.sum(1, keepdims=True); return (mv[i] * w[..., None]).sum(1) * smoothstep(.045, .010, d[:, 0])[:, None]
dk = carry(Pk); SV += dk; Pk += dk
# ---- outline of the hair in the two front photographs (px, dense mass without single flying hairs)
A_ = [(165, 860), (125, 740), (110, 680), (95, 600), (90, 520), (100, 440), (130, 360), (165, 290), (230, 215), (310, 140), (390, 90), (480, 60), (560, 48), (640, 50), (720, 65), (800, 95), (880, 145), (950, 190), (1020, 225), (1065, 270), (1085, 330), (1090, 400), (1110, 470), (1130, 540), (1135, 610), (1125, 690), (1110, 740)]
B_ = [(1290, 900), (1265, 800), (1250, 700), (1248, 600), (1250, 520), (1275, 440), (1320, 370), (1390, 290), (1450, 210), (1500, 175), (1600, 150), (1680, 110), (1760, 70), (1850, 55), (1940, 75), (2050, 90), (2150, 120), (2250, 170), (2310, 230), (2350, 310), (2385, 380), (2410, 460), (2440, 560), (2450, 640), (2440, 720), (2425, 790)]
SIL = dict(a=np.array([(145 + x / 4, 45 + y / 4) for x, y in A_]), b=np.array([((x - 1200) / 3.4, 35 + y / 3.4) for x, y in B_])); PXMM = dict(a=95.9 / 66.3, b=129.6 / 66.3)
def polar2(q, v, ctr): d = q - ctr; return np.degrees(np.arctan2(d[:, 0], -d[:, 1])), np.linalg.norm(d, axis=1) / PXMM[v]
MARGIN = 3.4                                                       # cards stand this far outside the volume (mm)
rad = nz(SV - C)
for it in range(4):
    tot = 0; OFFS = lambda g: -5.0 * np.exp(-(g / 24.) ** 2) + 4.0 * np.exp(-((np.abs(g) - 72) / 26.) ** 2)
    for v in "ab":
        ctr = proj(C[None] * 1000, v)[0][0]; al, r = polar2(proj(SV * 1000, v)[0], v, ctr); sa, sr = polar2(SIL[v], v, ctr); g = np.arange(-180, 181, 4.); hm = np.array([r[(np.abs(al - a) < 5) & (h > 0)].max() for a in g])
        dl = np.where((g > sa.min()) & (g < sa.max()), np.interp(g, sa, sr) + OFFS(g) - MARGIN - hm, np.nan); ok = np.isfinite(dl); dl = np.interp(g, g[ok], dl[ok]); dl = gaussian_filter(dl, 1.6, mode="nearest"); tot = tot + np.interp(al, g, dl) * .5
        if it == 3: print("ref_%s outline minus volume, mm: mean %.1f max %.1f" % (v, dl[ok].mean(), np.abs(dl[ok]).max()))
    th = np.linalg.norm(SV - C, axis=1) - np.linalg.norm(Pk - C, axis=1); low = smoothstep(1.80, 1.86, SV[:, 2]); tot = np.where(tot > 0, tot * smoothstep(.055, .015, SV[:, 1]), tot); SV += rad * (tot / 1000 * smoothstep(.0, .018, th) * low)[:, None]          # only the front half may grow: the photographs do not show the back
# ---- hairline: signed distance (m, positive inside the hair) from the mean photographed line, front and temples only
def unproject(v):
    P, z = proj(co, v); T = hs["pv"]; sc = 2; lo = P.min(0) - 2; W, H = ((P.max(0) - lo + 2) * sc).astype(int); TL = np.arange(T.size).reshape(-1, 3); _, tid, ba = raster(((P - lo) * sc)[T.ravel()], z[T.ravel()], TL, W, H); pos = interp(co[T.ravel()], TL, tid, ba); q = ((np.array(HAIRL[v]) - lo) * sc).astype(int); ok = tid[q[:, 1], q[:, 0]] >= 0; X = pos[q[:, 1], q[:, 0]]; return X[ok & (X[:, 2] > 1800)]
OC = np.array([-8.6, 1845.]); pol = lambda X: (np.degrees(np.arctan2(X[..., 0] - OC[0], X[..., 2] - OC[1])), np.hypot(X[..., 0] - OC[0], X[..., 2] - OC[1]))
g = np.arange(-72, 73, 3.); rr = []
for v in "ab": a, r = pol(unproject(v)); o = np.argsort(a); rr.append(np.interp(g, a[o], r[o], left=np.nan, right=np.nan)); print("hairline ref_%s radius" % v, np.round(rr[-1][::6], 1))
rl = np.nanmean(rr, 0); ok = np.isfinite(rl); rl = np.interp(g, g[ok], rl[ok]); np.savez(CACHE + "/hairline.npz", ang=g, rad=rl, centre=OC)
def hdist(X, N): a, r = pol(X * 1000); return (r - np.interp(a, g, rl)) / 1000 / np.clip(-N[..., 1], .45, 1), smoothstep(-.030, -.050, X[..., 1]) * smoothstep(76, 66, np.abs(a)) * (X[..., 2] > 1.85)
hd, hw = hdist(Pk, vnormals(Pk, ST)); h = h * (1 - hw) + hd * hw
th = np.linalg.norm(SV - C, axis=1) - np.linalg.norm(Pk - C, axis=1); thn = np.minimum(th, .001 + 1.15 * np.maximum(h, -.004) + .9 * np.sqrt(np.maximum(h, 0) * .004)); SV = Pk + rad * np.where(hw > .02, thn * hw + th * (1 - hw), th)[:, None]      # the volume rises from the new line

# ---- azimuthal-equidistant UV about an axis tilted to the back of the crown
AX = nz(np.array([0, 0.42, 1.0])); E1 = np.array([1.0, 0, 0]); E2 = np.cross(AX, E1)
def polar(X): D = nz(X - C); t = np.arccos(np.clip(D @ AX, -1, 1)); a, b = D @ E1, D @ E2; s = np.maximum(np.hypot(a, b), 1e-9); return t[..., None] * np.stack([a / s, b / s], -1)
TMAX = np.linalg.norm(polar(SV[h > -.006]), axis=1).max() * 1.03
def px_of(X): return (polar(X) / TMAX * .5 + .5) * SH
keep = (h[ST] > -0.006).any(1) & (np.linalg.norm(polar(SV), axis=1)[ST] < TMAX).all(1); T = ST[keep]; P = px_of(SV); _, tid, ba = raster(P, np.zeros(len(P)), T, SH, SH); cov = tid >= 0
VN = vnormals(SV, ST); pos = interp(SV, T, tid, ba).astype(float); nor = nz(interp(VN, T, tid, ba).astype(float)); hh = interp(h[:, None], T, tid, ba)[..., 0]; Q, NQ = pos[cov], nor[cov]
def put(v): o = np.zeros((SH, SH) + v.shape[1:], np.float32); o[cov] = v; return o
# ---- flow: up and back from the forehead, fanning out from a line left of the middle, back along the sides, down at the back; soft waves of about 45 mm
def flow(X, N, wave=1.0):
    d = X - HC0; az = np.abs(np.degrees(np.arctan2(d[..., 0], -d[..., 1]))); el = nz(d)[..., 2]; bk = smoothstep(92, 150, az) * smoothstep(.93, .35, el); sd = smoothstep(35, 85, az) * smoothstep(.85, .35, el) * (1 - bk); u = X[..., 0] * 1000 + 26
    F = np.stack([.62 * np.tanh(u / 26) * (1 - .75 * sd) * (1 - .8 * bk), (1 - bk) + .10 * bk, .75 * (1 - sd) * (1 - bk) + .10 * sd - 1.0 * bk], -1); F = nz(F - (F * N).sum(-1, keepdims=True) * N); B = np.cross(N, F)
    s = X * 1000; run = s[..., 1] * .75 + np.where(d[..., 1] < .03, s[..., 2] * .55, -s[..., 2] * .55); lat = s[..., 0] * .8 + s[..., 2] * .35 * np.sign(d[..., 0]); a = .42 * np.sin(6.2832 * run / 46 + 1.3 * np.sin(lat / 13.) + .9 * np.sin(lat / 27. + 1)) + .27 * np.sin(6.2832 * run / 25 + 1.7 * np.sin(lat / 9. + 2) + 2)
    a = a * wave * (.75 + .5 * np.maximum(sd, bk)); return F * np.cos(a)[..., None] + B * np.sin(a)[..., None]
FQ = flow(Q, NQ); e = 1e-4; dU = px_of(Q + FQ * e) - px_of(Q); U = put(nz(dU).astype(np.float32)); mm = np.linalg.norm(dU, axis=1) / (e * 1000); print("shell px per mm", np.percentile(mm, [10, 50, 90]).round(2))
def L_(sig, n, seed): r = np.random.default_rng(seed); x = lic(gaussian_filter(r.standard_normal((SH, SH)).astype(np.float32), sig) * (1 + sig * 3), U, cov, n); x -= x[cov].mean(); return x / x[cov].std()
fine, clump, lock = L_(.55, 34, 1), L_(3.2, 46, 2), L_(11., 60, 3); lock = gaussian_filter(lock, 5); lock /= lock[cov].std()
# ---- the volume itself carries the big locks
ij = np.clip(P[:, ::-1].astype(int), 0, SH - 1); inn = np.linalg.norm(polar(SV), axis=1) < TMAX; rel = np.where(inn, np.clip(gaussian_filter(lock, 6)[ij[:, 0], ij[:, 1]], -1.8, 1.8), 0); SV2 = SV + VN * (.0017 * rel * smoothstep(.006, .03, h))[:, None]; VN2 = vnormals(SV2, ST)
# ---- shell texture: dark warm brown, darker than the cards above it
Lc = np.zeros((SH, SH, 3), np.float32); Lc[..., 0] = 13.0 + 2.6 * fine + 1.6 * clump + 1.0 * lock; Lc[..., 1] = 3.6; Lc[..., 2] = 4.0 + .3 * fine; Lc[..., 0] = np.clip(Lc[..., 0], 4, 26) * (.62 + .38 * smoothstep(.002, .016, hh)); shell_rgb = rgb(Lc)
alpha = smoothstep(.4, 3.4, hh * 1000 + fine * 1.0 + clump * .9); gy, gx = np.gradient(np.clip(gaussian_filter(Lc[..., 0], 2.4) - gaussian_filter(Lc[..., 0], 24), -8, 8)); nsh = nz(np.where(cov[..., None], np.stack([-gx * .42, gy * .42, np.ones_like(gx)], -1), [0, 0, 1]))

# ---- strand tiles: single hairs, each with its own brightness, loosely gathered, crossing, tapering at both ends
TW, THh = 128, 512; TPOS = [(SH + (i % 4) * TW, (i // 4) * THh) for i in range(16)] + [(i * TW, SH) for i in range(8)]; tiles, relief, THR = [], [], []
def draw_tile(n, spread, wid, tip, ncl, seed, wavy=1.0):
    r = np.random.default_rng(seed); K = 4; im = np.zeros((THh * K, TW * K), np.float32); al = im.copy(); t = np.linspace(0, 1, 90); cl = np.linspace(-.38, .38, ncl) * spread + r.normal(0, .04, ncl); cph = r.uniform(0, 6.28, ncl); cb = r.uniform(.80, 1.2, ncl); cend = r.uniform(tip, 1, ncl)
    for i in range(n):
        k = r.integers(ncl); x0 = np.clip(cl[k] + r.normal(0, .55) * spread / ncl ** .6, -.47, .47); end = np.clip(cend[k] * r.uniform(.72, 1.06), .2, .992); st = r.uniform(0, .10) if r.random() < .8 else r.uniform(.05, .4); s_ = st + t * (end - st); pull = 1 - .50 * s_ ** 1.5; ph = r.uniform(0, 6.28)
        x = (cl[k] + (x0 - cl[k]) * pull + wavy * (.032 * np.sin(cph[k] + 5.5 * s_) * s_ + .020 * np.sin(ph + r.uniform(5, 13) * s_))) * TW + TW * .5; br = cb[k] * np.exp(r.normal(-.05, .36)); w = wid * r.uniform(.6, 1.35); pts = np.stack([x, s_ * THh], 1) * K
        for q in range(len(t) - 1): th_ = max(1, int(round(w * K * (1 - .78 * t[q] ** 2.5) * min(1, .45 + t[q] * 6)))); a_, b_ = tuple(np.round(pts[q]).astype(int)), tuple(np.round(pts[q + 1]).astype(int)); cv2.line(im, a_, b_, float(br), th_); cv2.line(al, a_, b_, 1.0, th_)
    im = cv2.resize(im, (TW, THh), interpolation=cv2.INTER_AREA); al = cv2.resize(al, (TW, THh), interpolation=cv2.INTER_AREA); return im / np.maximum(al, .02), al
spec = [(92, .92, 1.45, .84, 7)] * 6 + [(60, .90, 1.35, .70, 7)] * 6 + [(26, .84, 1.25, .60, 6)] * 6 + [(9, .74, 1.25, .60, 4)] * 6          # dense 0-5, medium 6-11, wispy 12-17, single hairs 18-23
base = np.zeros((SZ, SZ, 4), np.float32); base[:, :, :3] = 24; idx = distance_transform_edt(~cov, return_distances=False, return_indices=True); base[:SH, :SH, :3] = shell_rgb[idx[0], idx[1]]; base[:SH, :SH, 3] = np.where(cov, alpha, 0) * 255; ntiles = []
for i, (sp_, (tx_, ty_)) in enumerate(zip(spec, TPOS)):
    b, a = draw_tile(*sp_, seed=700 + i); idx = distance_transform_edt(a < .25, return_distances=False, return_indices=True); b = b[idx[0], idx[1]]; a4 = np.clip(a * 1.35, 0, 1) * 255; a4[:, :3] = 0; a4[:, -3:] = 0; a4[-3:] = 0; base[ty_:ty_ + THh, tx_:tx_ + TW, :3] = (b * 112)[..., None].clip(0, 255); base[ty_:ty_ + THh, tx_:tx_ + TW, 3] = a4; gy, gx = np.gradient(gaussian_filter(b, .9)); ntiles.append(nz(np.stack([-gx * .7, gy * .25, np.ones_like(gx)], -1)))
nm = np.zeros((SZ, SZ, 3), np.float32); nm[..., 2] = 1; nm[:SH, :SH] = nsh; orm = np.zeros((SZ, SZ, 3), np.float32); orm[..., 0] = 255; orm[:SH, :SH, 1] = 215; orm[:, SH:, 1] = .68 * 255; orm[SH:, :, 1] = .68 * 255
for nt_, (tx_, ty_) in zip(ntiles, TPOS): nm[ty_:ty_ + THh, tx_:tx_ + TW] = nt_
fp_ = slice(1600, 1980), slice(1300, 1500); base[fp_] = (24, 21, 19, 255); base[1580:2044, 1060:1240] = (118, 118, 118, 255); orm[1580:2044, 1060:1240] = (255, .58 * 255, 0)          # dark patch (scalp ring, cap) and grey patch for the single hairs of step 24
px = slice(1700, 1880), slice(1330, 1470); base[px] = (16, 13, 12, 255); orm[px] = (255, 235, 0)
Image.fromarray(base.clip(0, 255).round().astype(np.uint8), "RGBA").save(CACHE + "/hair_base.png"); Image.fromarray((nm * 127.5 + 127.5).round().astype(np.uint8)).save(CACHE + "/hair_normal.png"); Image.fromarray(orm.clip(0, 255).round().astype(np.uint8)).save(CACHE + "/hair_orm.png")

# ---- cards
lockS = gaussian_filter(lock, 4)
kv = cKDTree(SV2); ks = cKDTree(co / 1000); SN = vnormals(co, hs["pv"])
def surf(X): d, i = kv.query(X, k=6); w = 1 / (d + 1e-3) ** 2; w /= w.sum(1, keepdims=True); n = nz((VN2[i] * w[..., None]).sum(1)); a = (SV2[i] * w[..., None]).sum(1); return X - ((X - a) * n).sum(1, keepdims=True) * n, n, (h[i] * w).sum(1)
ears = sl["V"][sl["earlike"]]; ke = cKDTree(ears + carry(ears)); areas = np.linalg.norm(np.cross(SV2[T[:, 1]] - SV2[T[:, 0]], SV2[T[:, 2]] - SV2[T[:, 0]]), axis=1) / 2; hm = h[T].mean(1)
def poisson(n, mask):
    pr = areas * mask; t = rng.choice(len(T), n * 14, p=pr / pr.sum()); r = rng.random((n * 14, 2)); r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r); X = SV2[T[t, 0]] * (1 - r.sum(1))[:, None] + SV2[T[t, 1]] * r[:, :1] + SV2[T[t, 2]] * r[:, 1:]; rd = .74 * np.sqrt((areas * (mask > 0)).sum() / n); out = []; cell = {}
    for i, x in enumerate(X):
        key = tuple((x / rd).astype(int)); near = [y for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) for y in cell.get((key[0] + a, key[1] + b, key[2] + c), ())]
        if near and (((np.array(near) - x) ** 2).sum(1) < rd * rd).any(): continue
        cell.setdefault(key, []).append(x); out.append(i)
        if len(out) >= n: break
    return X[out]
BASEC = lin(rgb(np.array([[[21.0, 4.8, 5.6]]], np.float32))[0, 0] / 255); CV, CF, CUV, CC, CN = [], [], [], [], []
# strands never hang below the nape border (they stuck out as single spikes there): a card that passes it is pulled back towards its root
bk = used_h = np.unique(T); bk = bk[(h[bk] > .0005) & (SV2[bk, 1] > C[1] + .02) & (SV2[bk, 2] < 1.80)]; gxb = np.arange(-.075, .0751, .005); nz_ = np.array([SV2[bk, 2][np.abs(SV2[bk, 0] - C[0] - g) < .005].min() if (np.abs(SV2[bk, 0] - C[0] - g) < .005).any() else np.nan for g in gxb]); ok_ = np.isfinite(nz_); nz_ = gaussian_filter(np.interp(gxb, gxb[ok_], nz_[ok_]), 1.5, mode="nearest"); print("nape border z", nz_.round(3))
def nape_trim(V):
    lim = np.interp(V[..., 0] - C[0], gxb, nz_) - .0050 + .0040 * np.sin(V[:, :1, 0] * 2900); R0 = V[:, :2].mean(1, keepdims=True); low = (V[..., 1] > C[1] + .012) & (V[..., 2] < lim); drop = np.maximum(R0[..., 2] - V[..., 2], 1e-4); f = np.where(low, np.clip((R0[..., 2] - lim) / drop, .12, 1), 1).min(1); return R0 + (V - R0) * f[:, None, None]
ce = SV2[T].mean(1); behind = (ce[:, 2] < 1.815) & (np.abs(ce[:, 0] - C[0]) > .046) & (hm < .010); top = (hm > .005) & ~behind
LK = poisson(130, top | ((hm > -.001) & ~behind)); nl = len(LK); kl = cKDTree(LK); LD, LA, LW, LP, LO, LB = rng.normal(0, .24, nl), rng.uniform(.20, .62, nl), rng.uniform(.034, .066, nl), rng.uniform(0, 6.28, nl), rng.uniform(.0008, .0034, nl), np.exp(rng.normal(0, .11, nl)); LT = rng.uniform(0, .5, nl)
def paths(roots, seg, length, lift, seat, tipout, jitter, wave=1.0):
    """centre lines of hairs or cards: base flow plus the wave of the nearest lock, lifted from the volume"""
    n = len(roots); X, N, hr = surf(roots); el = nz(X - C)[:, 2]; lo = smoothstep(.55, -.45, el); L = length * (1 - .45 * lo) * rng.uniform(.78, 1.25, n); de, _ = ke.query(X); ne_ = smoothstep(.030, .010, de); L *= 1 - .45 * ne_; lk = kl.query(X + rng.normal(0, .0035, X.shape))[1]; lf = lift * (1 - .30 * lo) * (1 - .8 * ne_) * rng.uniform(.5, 1.5, n) * (.35 + .65 * smoothstep(.002, .02, hr)); turn = LD[lk] + rng.normal(0, jitter, n); ph = LP[lk] + rng.normal(0, .35, n); am = LA[lk] * wave * rng.uniform(.7, 1.3, n) * (1 - .4 * lo); lam = LW[lk] * rng.uniform(.85, 1.15, n); oo = LO[lk] * wave * (1 - .8 * ne_); to = tipout * rng.uniform(-.2, 1.3, n) * (1 - .7 * ne_); cur = X.copy(); step = L / seg; M, NN, DD = [], [], []
    for s in range(seg + 1):
        t = s / seg; S, N, _ = surf(cur); F = flow(S, N, .45); B = np.cross(N, F); al = step * s; a = turn * min(1, t * 2.5) + am * np.sin(6.2832 * al / lam + ph) * smoothstep(0, .25, t); D = F * np.cos(a)[:, None] + B * np.sin(a)[:, None]; off = seat + lf * np.sin(np.pi * min(t * 1.02, 1)) ** .8 + oo * np.sin(6.2832 * al / lam + ph + 1.6) * smoothstep(0, .3, t) + to * t * t
        mid = S + N * off[:, None]; ds, js = ks.query(mid); pen = .0012 - ((mid - co[js] / 1000) * SN[js]).sum(1); mid = mid + SN[js] * (np.clip(pen, 0, .004) * (ds < .01) * (t > .15))[:, None]; M.append(mid); NN.append(N); DD.append(D); cur = S + D * step[:, None]
    return np.stack(M, 1), np.stack(NN, 1), np.stack(DD, 1), lk, L
def grow_cards(roots, seg, length, width, lift, tileset, seat, two=False, tipout=0., jitter=.10, gain=1.0, wave=1.0, root=.42, tw=.35):
    n = len(roots); M, N_, D, lk, L = paths(roots, seg, length, lift, seat, tipout, jitter, wave); W = width * rng.uniform(.75, 1.3, n) * np.clip(L / length, .7, 1.1); t = np.linspace(0, 1, seg + 1)[None]; tw_ = (LT[lk] * rng.choice([-1, 1], n) * .6 + rng.normal(0, tw, n))[:, None] * (.35 + .65 * t); side = nz(np.cross(N_, D)); up = side * np.cos(tw_)[..., None] + N_ * np.sin(tw_)[..., None]; w = W[:, None] * (.62 + .38 * np.minimum(1, t * 4)) * (1 - .50 * t ** 2.0); shade = (root + (1 - root) * smoothstep(0, .45, t) + .22 * smoothstep(.5, 1, t)) * (LB[lk] * np.exp(rng.normal(0, .10, n)))[:, None] * gain; warm = rng.uniform(-1, 1, n)[:, None]; col = BASEC[None, None] * shade[..., None] * np.stack([1 + .05 * warm, 1 + 0 * warm, 1 - .10 * warm], -1)
    V_ = np.stack([M - up * (w / 2)[..., None], M + up * (w / 2)[..., None]], 2) - (N_ * (w * w * 6.0)[..., None])[:, :, None]; m = 2 * (seg + 1); V_ = V_.reshape(n, m, 3); N_ = np.repeat(N_, 2, 1); C_ = np.repeat(col, 2, 1) / lin(np.array(112 / 255 * .93)); ti = rng.choice(tileset, n); flip = rng.random(n) < .5; px0 = np.array(TPOS)[ti]; sg = np.tile([0., 1.], seg + 1)[None]; uu = np.where(flip[:, None], 1 - sg, sg); tt = np.repeat(t, 2, 1); U_ = (px0[:, :1] + (.03 + .94 * uu) * TW) / SZ; V2 = 1 - (px0[:, 1:] + (.004 + .992 * tt) * THh) / SZ; b0 = sum(len(v) for v in CV)
    V_ = nape_trim(V_); own = np.repeat(nz(np.cross(np.gradient(V_[:, ::2], axis=1), V_[:, 1::2] - V_[:, ::2])), 2, axis=1); own *= np.sign((own * N_).sum(-1, keepdims=True) + 1e-9); N_ = nz(N_ * .62 + own * .38); F_ = []
    for s in range(seg): a, b, c, d = 2 * s, 2 * s + 1, 2 * s + 2, 2 * s + 3; F_ += [(a, b, d), (a, d, c)]
    F_ = (np.array(F_)[None] + (np.arange(n) * m)[:, None, None] + b0).reshape(-1, 3); fv = V_.reshape(-1, 3); tn = np.cross(fv[F_[:, 1] - b0] - fv[F_[:, 0] - b0], fv[F_[:, 2] - b0] - fv[F_[:, 0] - b0]); fl = (tn * N_.reshape(-1, 3)[F_[:, 0] - b0]).sum(1) < 0; F_[fl] = F_[fl][:, ::-1]
    if two: F_ = np.concatenate([F_, F_[:, ::-1] + n * m]); V_, N_, C_, U_, V2 = [np.concatenate([a, a]) for a in (V_, N_, C_, np.broadcast_to(U_, (n, m)), np.broadcast_to(V2, (n, m)))]      # real back faces with the same outward normals
    CV.append(V_.reshape(-1, 3)); CN.append(N_.reshape(-1, 3)); CC.append(np.clip(C_, 0.002, 1).reshape(-1, 3)); CUV.append(np.stack([np.broadcast_to(U_, V_.shape[:2]), np.broadcast_to(V2, V_.shape[:2])], -1).reshape(-1, 2)); CF.append(F_); print("  cards", n, "tris", len(F_))
grow_cards(poisson(780, top), 5, .068, .0125, .0030, np.arange(0, 6), -.0012, jitter=.14, gain=.80)                                          # body of the hair
grow_cards(poisson(520, top & (hm > .010)), 6, .064, .0095, .0052, np.arange(5, 14), -.0008, two=True, tipout=.0018, jitter=.20, gain=1.10, wave=1.15, tw=.45)       # loose upper layer: waves, gaps, depth
line = (hm > -.0022) & (hm < .0065) & ~behind
grow_cards(poisson(300, line), 4, .030, .0085, .0022, np.arange(12, 20), -.0010, jitter=.30, gain=.92, root=.6)                                 # soft irregular hairline
# single hairs: outline, loose hairs over the locks, fine hairs along the hairline
LN = []
def lines(n, mask, seg, length, lift, tipout, jitter, wd, gain, wave, seat=-.0005, root=.5):
    R0 = poisson(n, mask); M, N_, D, lk, L = paths(R0, seg, length, lift, seat, tipout, jitter, wave); n = len(M); M = nape_trim(np.repeat(M, 2, 1))[:, ::2]; ang = rng.uniform(-1.1, 1.1, n); side = np.cross(N_[:, seg // 2], D[:, seg // 2]) * np.cos(ang)[:, None] + N_[:, seg // 2] * np.sin(ang)[:, None]; LN.append(dict(M=M, w=np.full(n, wd) * rng.uniform(.7, 1.3, n), N=N_[:, seg // 2], side=side, L=np.clip(gain * 22.0 * LB[lk] * np.exp(rng.normal(0, .22, n)), 10, 46))); print("  hairs", n)
lines(950, top & (hm > .008), 5, .066, .0058, .0035, .28, .00019, 1.35, 1.15)
lines(260, top & (hm > .015), 6, .050, .0085, .0110, .60, .00017, 1.15, 1.6)
lines(520, line, 5, .030, .0035, .0010, .35, .00015, 1.05, .8)
lines(170, (hm > -.0065) & (hm < .0) & ~behind & (ce[:, 1] < -.03), 4, .014, .0016, .0004, .55, .00011, 1.25, .6)
# over the top of the ears (ref_a: hair covers the upper rim of both ears)
over = (hm > .001) & (np.abs(ce[:, 0] - C[0]) > .066) & (ce[:, 1] > -.035) & (ce[:, 1] < .030) & (ce[:, 2] > 1.858) & (ce[:, 2] < 1.888)
def ear_cards(n):
    R0 = poisson(n, over * (.12 + .88 * smoothstep(-.035, -.012, ce[:, 1]) * smoothstep(.034, .004, ce[:, 1]))); X, N, _ = surf(R0); n = len(X); edge = smoothstep(-.035, -.010, X[:, 1]) * smoothstep(.032, .006, X[:, 1]); s_ = np.sign(X[:, 0] - C[0]); L = np.clip(X[:, 2] - 1.8535 + rng.normal(0, .0030, n), .008, .034) * (.55 + .45 * edge); W = .0105 * rng.uniform(.7, 1.25, n); b0 = sum(len(v) for v in CV); rows = []; P_ = X - N * .0012; D = np.stack([s_ * .05, rng.uniform(.35, .95, n), -.9 + 0 * s_], 1); D = nz(D)
    for q in range(4):
        t = q / 3; mid = P_ + D * (L * t)[:, None] + np.stack([s_ * .003 * np.sin(np.pi * t * .8), 0 * s_, 0 * s_], 1); d, i = kv.query(mid); d2, i2 = ks.query(mid); pn = .0014 - ((mid - co[i2] / 1000) * SN[i2]).sum(1); mid = mid + SN[i2] * np.clip(pn, 0, .006)[:, None]; sd_ = nz(np.cross(np.stack([s_, 0 * s_, .25 + 0 * s_], 1), D)); lk = rng.uniform(.34, .66, n) if q == 0 else lk
        for sg in (-1, 1): rows.append((mid + sd_ * (W * .5 * sg * (1 - .3 * t))[:, None], nz(.55 * N + np.stack([s_, 0 * s_, .15 + 0 * s_], 1)), BASEC * (lk * (.85 + .15 * t))[:, None], np.full(n, t), sg))
    m = len(rows); V_ = np.stack([r[0] for r in rows], 1); N_ = np.stack([r[1] for r in rows], 1); C_ = np.stack([r[2] for r in rows], 1) / lin(np.array(112 / 255 * .93)); ti = rng.choice(np.arange(0, 8), n); px0 = np.array(TPOS)[ti]; uu = np.array([r[4] for r in rows]) * .5 + .5; tt = np.stack([r[3] for r in rows], 1) * .62 + .30; U_ = (px0[:, :1] + (.03 + .94 * uu[None]) * TW) / SZ; V2 = 1 - (px0[:, 1:] + (.004 + .992 * tt) * THh) / SZ
    F_ = np.array([f for q in range(3) for f in ((2 * q, 2 * q + 1, 2 * q + 3), (2 * q, 2 * q + 3, 2 * q + 2))]); F_ = (F_[None] + (np.arange(n) * m)[:, None, None] + b0).reshape(-1, 3); fv = V_.reshape(-1, 3); tn = np.cross(fv[F_[:, 1] - b0] - fv[F_[:, 0] - b0], fv[F_[:, 2] - b0] - fv[F_[:, 0] - b0]); fl = (tn * N_.reshape(-1, 3)[F_[:, 0] - b0]).sum(1) < 0; F_[fl] = F_[fl][:, ::-1]; F_ = np.concatenate([F_, F_[:, ::-1] + n * m]); V_, N_, C_, U_, V2 = [np.concatenate([a, a]) for a in (V_, N_, C_, U_, V2)]
    CV.append(V_.reshape(-1, 3)); CN.append(N_.reshape(-1, 3)); CC.append(np.clip(C_, .002, 1).reshape(-1, 3)); CUV.append(np.stack([U_, V2], -1).reshape(-1, 2)); CF.append(F_)
ear_cards(150)
V_, F_, UV_, C_, N_ = map(np.concatenate, (CV, CF, CUV, CC, CN)); used_ = np.unique(T); rm = -np.ones(len(SV2), int); rm[used_] = np.arange(len(used_)); suv = P[used_] / SZ; suv[:, 1] = 1 - suv[:, 1]
# side outline: in ref_a the hair narrows towards the top of the ear (about 7 mm on the viewer's left, 4 mm on the right); without this it hung straight down like a fringe
def taper(X):
    sd = np.sign(X[:, 0] - C[0]); w = smoothstep(1.890, 1.857, X[:, 2]) * smoothstep(.045, .065, np.abs(X[:, 0] - C[0])) * smoothstep(-.095, -.075, X[:, 1]) * smoothstep(.050, .022, X[:, 1]); Y = X.copy(); Y[:, 0] -= sd * w * np.where(sd < 0, .0072, .0046)
    for _ in range(2): d, i = ks.query(Y); gap = ((Y - co[i] / 1000) * SN[i]).sum(1); gx = ((X - co[i] / 1000) * SN[i]).sum(1); Y += SN[i] * (np.clip(np.minimum(.0013, gx) - gap, 0, .006) * (w > 0))[:, None]        # never deeper into skin or ear than before, 1.3 mm clear where it was clear
    r = smoothstep(.045, .065, np.abs(X[:, 0] - C[0])) * smoothstep(-.095, -.075, X[:, 1]) * smoothstep(.040, .015, X[:, 1]) * (X[:, 2] < 1.889)        # tips lie against the head: distance to the skin at most 2.5 mm at the ear, 12 mm at 1.888
    for _ in range(3): d, i = ks.query(Y); gap = ((Y - co[i] / 1000) * SN[i]).sum(1); Y -= SN[i] * (np.clip(gap - np.interp(X[:, 2], [1.852, 1.888], [.0025, .012]), 0, .012) * r * .8)[:, None]
    return Y
V_ = taper(V_); SV2 = taper(SV2)
for d in LN: d["M"] = taper(d["M"].reshape(-1, 3)).reshape(d["M"].shape)
np.savez(CACHE + "/hair_lines.npz", **{"%s%d" % (k, i): v for i, d in enumerate(LN) for k, v in d.items()})
# dark scalp ring 3.6 mm under the skin: closes every gap between skin border and volume
PN = vnormals(Pk, ST); rt = ST[(h[ST] > -.0045).all(1) & (h[ST] < .016).any(1)]; ru = np.unique(rt); r2 = -np.ones(len(Pk), int); r2[ru] = np.arange(len(ru))
np.savez(CACHE + "/hair.npz", rv=Pk[ru] - PN[ru] * .0036, rf=r2[rt], rn=PN[ru], sv=SV2[used_], st=rm[T], suv=suv, sn=VN2[used_], cv=V_, cf=F_, cuv=UV_, cc=C_, cn=N_, sh=h[used_])
print("ring", len(rt), "shell", len(T), "cards", len(F_), "tris; top z shell %.4f cards %.4f; width %.4f" % (SV2[:, 2].max(), V_[:, 2].max(), np.ptp(V_[:, 0])))
