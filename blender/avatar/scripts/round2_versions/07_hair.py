"""Step 07 (system Python), round 2. Hair rebuilt on the photographs: the volume of step 03 is scaled to the hair outline of ref_a and ref_b (through the fitted
photo cameras), the hairline is the mean of the two photographed hairlines, and strand cards follow one coherent flow (up and back, fanning to the sides, soft waves).
Colour is neutral to cool near-black, no projected colour. Texture layout: shell in the top-left 1536 x 1536, sixteen 128 x 512 strand tiles in the right column.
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
MARGIN = 2.2                                                       # cards stand this far outside the volume (mm)
rad = nz(SV - C)
for it in range(4):
    tot = 0
    for v in "ab":
        ctr = proj(C[None] * 1000, v)[0][0]; al, r = polar2(proj(SV * 1000, v)[0], v, ctr); sa, sr = polar2(SIL[v], v, ctr); g = np.arange(-180, 181, 4.); hm = np.array([r[(np.abs(al - a) < 5) & (h > 0)].max() for a in g])
        dl = np.where((g > sa.min()) & (g < sa.max()), np.interp(g, sa, sr) - MARGIN - hm, np.nan); ok = np.isfinite(dl); dl = np.interp(g, g[ok], dl[ok]); dl = gaussian_filter(dl, 1.6, mode="nearest"); tot = tot + np.interp(al, g, dl) * .5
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
# ---- shell texture: near-black, neutral to cool
Lc = np.zeros((SH, SH, 3), np.float32); Lc[..., 0] = 16.5 + 1.9 * fine + 2.6 * clump + 2.2 * lock; Lc[..., 1] = 2.2; Lc[..., 2] = -2.8 - .25 * clump; Lc[..., 0] = np.clip(Lc[..., 0], 4, 30) * (.62 + .38 * smoothstep(.002, .016, hh)); shell_rgb = rgb(Lc)
alpha = smoothstep(.4, 3.4, hh * 1000 + fine * 1.0 + clump * .9); gy, gx = np.gradient(np.clip(gaussian_filter(Lc[..., 0], 2.4) - gaussian_filter(Lc[..., 0], 24), -8, 8)); nsh = nz(np.where(cov[..., None], np.stack([-gx * .42, gy * .42, np.ones_like(gx)], -1), [0, 0, 1]))

# ---- strand tiles: long continuous hairs gathered in soft clumps, tapering at both ends
tiles = np.zeros((SZ, 512, 4), np.float32); TW, THh = 128, 512; relief = np.zeros((SZ, 512), np.float32)
def draw_tile(n, spread, wid, tip, ncl, seed):
    r = np.random.default_rng(seed); K = 4; im = np.zeros((THh * K, TW * K), np.float32); al = im.copy(); t = np.linspace(0, 1, 70); cl = np.linspace(-.40, .40, ncl) * spread + r.normal(0, .03, ncl); cph = r.uniform(0, 6.28, ncl); cb = r.uniform(.82, 1.18, ncl); cend = r.uniform(tip, 1, ncl)
    for i in range(n):
        k = r.integers(ncl); x0 = cl[k] + r.normal(0, .5) * spread * .9 / ncl ** .55; end = np.clip(cend[k] * r.uniform(.80, 1.04), .2, .992); st = r.uniform(0, .05); s = st + t * (end - st); pull = 1 - .55 * s ** 1.5
        x = (cl[k] + (x0 - cl[k]) * pull + .030 * np.sin(cph[k] + 5.2 * s) * s + .010 * np.sin(17 * s + i)) * TW + TW * .5; br = cb[k] * r.uniform(.72, 1.28); w = wid * r.uniform(.65, 1.3); pts = np.stack([x, s * THh], 1) * K
        for q in range(len(t) - 1): th_ = max(1, int(round(w * K * (1 - .80 * t[q] ** 3) * min(1, .5 + t[q] * 7)))); a_, b_ = tuple(np.round(pts[q]).astype(int)), tuple(np.round(pts[q + 1]).astype(int)); cv2.line(im, a_, b_, float(br), th_); cv2.line(al, a_, b_, 1.0, th_)
    im = cv2.resize(im, (TW, THh), interpolation=cv2.INTER_AREA); al = cv2.resize(al, (TW, THh), interpolation=cv2.INTER_AREA); return im / np.maximum(al, .02), al
spec = [(150, .86, 1.45, .80, 6)] * 6 + [(95, .84, 1.3, .66, 6)] * 4 + [(34, .80, 1.15, .55, 5)] * 4 + [(7, .70, 1.25, .75, 4)] * 2       # dense, medium, wispy (hairline), single hairs
for i, s_ in enumerate(spec):
    b, a = draw_tile(*s_, seed=300 + i); r_, c_ = divmod(i, 4); sl_ = (slice(r_ * THh, (r_ + 1) * THh), slice(c_ * TW, (c_ + 1) * TW)); idx = distance_transform_edt(a < .25, return_distances=False, return_indices=True); b = b[idx[0], idx[1]]; relief[sl_] = b; tiles[sl_][..., :3] = (b * 118)[..., None].clip(0, 255); tiles[sl_][..., 3] = np.clip(a * 1.35, 0, 1) * 255; a4 = tiles[sl_][..., 3]; a4[:, :3] = 0; a4[:, -3:] = 0
gy, gx = np.gradient(gaussian_filter(relief, .9)); ntl = nz(np.stack([-gx * .9, gy * .4, np.ones_like(gx)], -1))
base = np.zeros((SZ, SZ, 4), np.float32); base[:, :, :3] = 24; base[SH + 20:, :SH - 20, 3] = 255; idx = distance_transform_edt(~cov, return_distances=False, return_indices=True); base[:SH, :SH, :3] = shell_rgb[idx[0], idx[1]]; base[:SH, :SH, 3] = np.where(cov, alpha, 0) * 255; base[:, SH:, :] = tiles
nm = np.zeros((SZ, SZ, 3), np.float32); nm[..., 2] = 1; nm[:SH, :SH] = nsh; nm[:, SH:] = ntl; orm = np.zeros((SZ, SZ, 3), np.float32); orm[..., 0] = 255; orm[:SH, :SH, 1] = 205; orm[:, SH:, 1] = (.76 - .12 * (relief - .9)) * 255; orm[SH:, :SH, 1] = 180
px = slice(int(.855 * 2048), int(.905 * 2048)), slice(int(.095 * 2048), int(.145 * 2048)); base[px] = (11, 10, 11, 255); orm[px] = (255, 255, 0)      # flat patch for the hidden scalp ring and cap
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
BASEC = lin(rgb(np.array([[[20.5, 2.2, -3.0]]], np.float32))[0, 0] / 255); CV, CF, CUV, CC, CN = [], [], [], [], []
# strands never hang below the nape border (they stuck out as single spikes there): a card that passes it is pulled back towards its root
bk = used_h = np.unique(T); bk = bk[(h[bk] > .0005) & (SV2[bk, 1] > C[1] + .02) & (SV2[bk, 2] < 1.80)]; gxb = np.arange(-.075, .0751, .005); nz_ = np.array([SV2[bk, 2][np.abs(SV2[bk, 0] - C[0] - g) < .005].min() if (np.abs(SV2[bk, 0] - C[0] - g) < .005).any() else np.nan for g in gxb]); ok_ = np.isfinite(nz_); nz_ = gaussian_filter(np.interp(gxb, gxb[ok_], nz_[ok_]), 1.5, mode="nearest"); print("nape border z", nz_.round(3))
def nape_trim(V):
    lim = np.interp(V[..., 0] - C[0], gxb, nz_) - .0050 + .0040 * np.sin(V[:, :1, 0] * 2900); R0 = V[:, :2].mean(1, keepdims=True); low = (V[..., 1] > C[1] + .012) & (V[..., 2] < lim); drop = np.maximum(R0[..., 2] - V[..., 2], 1e-4); f = np.where(low, np.clip((R0[..., 2] - lim) / drop, .12, 1), 1).min(1); return R0 + (V - R0) * f[:, None, None]
def grow_cards(roots, seg, length, width, lift, tileset, seat, two=False, tipout=0., jitter=.10, gain=1.0):
    n = len(roots); X, N, hr = surf(roots); el = nz(X - C)[:, 2]; lo = smoothstep(.55, -.45, el); L = length * (1 - .45 * lo) * rng.uniform(.82, 1.2, n); W = width * (1 - .22 * lo) * rng.uniform(.85, 1.2, n); de, _ = ke.query(X); ne_ = smoothstep(.030, .010, de); L *= 1 - .45 * ne_
    lf = lift * (1 - .45 * lo) * (1 - .8 * ne_) * rng.uniform(.6, 1.35, n) * (.4 + .6 * smoothstep(.002, .02, hr)); turn = rng.normal(0, jitter, n); tw = rng.normal(0, .14, n); to = tipout * rng.uniform(-.3, 1.2, n); pq = np.clip(px_of(X)[:, ::-1].astype(int), 0, SH - 1); lk = np.clip(1 + .30 * lockS[pq[:, 0], pq[:, 1]] + rng.normal(0, .14, n), .55, 1.6); cur = X.copy(); rows = []; step = L / seg
    for s in range(seg + 1):
        t = s / seg; S, N, hs_ = surf(cur); F = flow(S, N); B = np.cross(N, F); a = turn * t; D = F * np.cos(a)[:, None] + B * np.sin(a)[:, None]; side_ = nz(np.cross(N, D)); off = seat + lf * np.sin(np.pi * min(t * 1.02, 1)) ** .8 + to * t * t; w = W * (.72 + .28 * min(1, t * 4)) * (1 - .42 * t ** 2.2)
        up = side_ * np.cos(tw * t)[:, None] + N * np.sin(tw * t)[:, None]; mid = S + N * off[:, None]; ds, js = ks.query(mid); pen = .0012 - ((mid - co[js] / 1000) * SN[js]).sum(1); mid = mid + SN[js] * (np.clip(pen, 0, .004) * (ds < .01) * (t > .15))[:, None]; sh = (.58 + .42 * smoothstep(0, .35, t)) * lk
        for sg in (-1, 1): rows.append((mid + up * (w * .5 * sg)[:, None] - N * (w * w * 6.0)[:, None], N, BASEC * sh[:, None], np.full(n, t), sg))
        cur = S + D * step[:, None]
    ti = rng.choice(tileset, n); flip = rng.random(n) < .5; b0 = sum(len(v) for v in CV); m = len(rows); V_ = np.stack([r[0] for r in rows], 1); N_ = np.stack([r[1] for r in rows], 1); C_ = np.stack([r[2] * gain for r in rows], 1) / lin(np.array(118 / 255 * .95)); uu = np.stack([np.where(flip, -r[4], r[4]) * .5 + .5 for r in rows], 1); tt = np.stack([r[3] for r in rows], 1); r_, c_ = np.divmod(ti, 4)
    U_ = (SH + (c_[:, None] + .03 + .94 * uu) * TW) / SZ; V2 = 1 - ((r_[:, None] + .004 + .992 * tt) * THh) / SZ; V_ = nape_trim(V_); own = np.repeat(nz(np.cross(np.gradient(V_[:, ::2], axis=1), V_[:, 1::2] - V_[:, ::2])), 2, axis=1); own *= np.sign((own * N_).sum(-1, keepdims=True) + 1e-9); N_ = nz(N_ * .72 + own * .28); F_ = []
    for s in range(seg): a, b, c, d = 2 * s, 2 * s + 1, 2 * s + 2, 2 * s + 3; F_ += [(a, b, d), (a, d, c)]
    F_ = (np.array(F_)[None] + (np.arange(n) * m)[:, None, None] + b0).reshape(-1, 3); fv = V_.reshape(-1, 3); tn = np.cross(fv[F_[:, 1] - b0] - fv[F_[:, 0] - b0], fv[F_[:, 2] - b0] - fv[F_[:, 0] - b0]); fl = (tn * N_.reshape(-1, 3)[F_[:, 0] - b0]).sum(1) < 0; F_[fl] = F_[fl][:, ::-1]
    if two: F_ = np.concatenate([F_, F_[:, ::-1] + n * m]); V_, N_, C_, U_, V2 = [np.concatenate([a, a]) for a in (V_, N_, C_, U_, V2)]      # real back faces with the same outward normals
    CV.append(V_.reshape(-1, 3)); CN.append(N_.reshape(-1, 3)); CC.append(np.clip(C_, 0.002, 1).reshape(-1, 3)); CUV.append(np.stack([U_, V2], -1).reshape(-1, 2)); CF.append(F_)
ce = SV2[T].mean(1); behind = (ce[:, 2] < 1.815) & (np.abs(ce[:, 0] - C[0]) > .046) & (hm < .010); top = (hm > .005) & ~behind
grow_cards(poisson(660, top), 6, .070, .0165, .0030, np.arange(0, 8), -.0014, jitter=.17)                                          # body of the hair
grow_cards(poisson(330, top & (hm > .012)), 6, .062, .0150, .0050, np.arange(4, 12), -.0012, two=True, tipout=.0016, jitter=.22, gain=1.12)       # looser top layer, its lifted waves make the outline
line = (hm > -.0012) & (hm < .0060) & ~behind
grow_cards(poisson(380, line), 4, .032, .0080, .0016, np.arange(8, 14), -.0010, jitter=.26, gain=.9)                                 # soft irregular hairline
grow_cards(poisson(80, top & (hm > .02)), 5, .048, .0100, .0060, np.arange(14, 16), -.0008, two=True, tipout=.0050, jitter=.5, gain=1.2)    # a few flyaways
# over the top of the ears (ref_a: hair covers the upper rim of both ears)
over = (hm > .001) & (np.abs(ce[:, 0] - C[0]) > .066) & (ce[:, 1] > -.035) & (ce[:, 1] < .030) & (ce[:, 2] > 1.858) & (ce[:, 2] < 1.888)
def ear_cards(n):
    R0 = poisson(n, over * (.12 + .88 * smoothstep(-.035, -.012, ce[:, 1]) * smoothstep(.034, .004, ce[:, 1]))); X, N, _ = surf(R0); n = len(X); edge = smoothstep(-.035, -.010, X[:, 1]) * smoothstep(.032, .006, X[:, 1]); s_ = np.sign(X[:, 0] - C[0]); L = np.clip(X[:, 2] - 1.8535 + rng.normal(0, .0030, n), .008, .034) * (.55 + .45 * edge); W = .0105 * rng.uniform(.7, 1.25, n); b0 = sum(len(v) for v in CV); rows = []; P_ = X - N * .0012; D = np.stack([s_ * .05, rng.uniform(.35, .95, n), -.9 + 0 * s_], 1); D = nz(D)
    for q in range(4):
        t = q / 3; mid = P_ + D * (L * t)[:, None] + np.stack([s_ * .003 * np.sin(np.pi * t * .8), 0 * s_, 0 * s_], 1); d, i = kv.query(mid); d2, i2 = ks.query(mid); pn = .0014 - ((mid - co[i2] / 1000) * SN[i2]).sum(1); mid = mid + SN[i2] * np.clip(pn, 0, .006)[:, None]; sd_ = nz(np.cross(np.stack([s_, 0 * s_, .25 + 0 * s_], 1), D)); lk = rng.uniform(.34, .66, n) if q == 0 else lk
        for sg in (-1, 1): rows.append((mid + sd_ * (W * .5 * sg * (1 - .3 * t))[:, None], nz(.55 * N + np.stack([s_, 0 * s_, .15 + 0 * s_], 1)), BASEC * (lk * (.85 + .15 * t))[:, None], np.full(n, t), sg))
    m = len(rows); V_ = np.stack([r[0] for r in rows], 1); N_ = np.stack([r[1] for r in rows], 1); C_ = np.stack([r[2] for r in rows], 1) / lin(np.array(118 / 255 * .95)); ti = rng.choice(np.arange(0, 6), n); r_, c_ = np.divmod(ti, 4); uu = np.array([r[4] for r in rows]) * .5 + .5; tt = np.stack([r[3] for r in rows], 1) * .62 + .30; U_ = (SH + (c_[:, None] + .03 + .94 * uu[None]) * TW) / SZ; V2 = 1 - ((r_[:, None] + .004 + .992 * tt) * THh) / SZ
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
# dark scalp ring 3.6 mm under the skin: closes every gap between skin border and volume
PN = vnormals(Pk, ST); rt = ST[(h[ST] > -.0045).all(1) & (h[ST] < .016).any(1)]; ru = np.unique(rt); r2 = -np.ones(len(Pk), int); r2[ru] = np.arange(len(ru))
np.savez(CACHE + "/hair.npz", rv=Pk[ru] - PN[ru] * .0036, rf=r2[rt], rn=PN[ru], sv=SV2[used_], st=rm[T], suv=suv, sn=VN2[used_], cv=V_, cf=F_, cuv=UV_, cc=C_, cn=N_, sh=h[used_])
print("ring", len(rt), "shell", len(T), "cards", len(F_), "tris; top z shell %.4f cards %.4f; width %.4f" % (SV2[:, 2].max(), V_[:, 2].max(), np.ptp(V_[:, 0])))
