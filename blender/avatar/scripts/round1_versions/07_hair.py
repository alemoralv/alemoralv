"""Step 07 (system Python). Hair: photo-projected volume + alpha-cut strand cards sharing one 2048 texture set.

Texture layout: shell in the top-left 1536 x 1536, sixteen 128 x 512 strand tiles in the right 512 px column.
Card colour comes from vertex colours sampled from the projected photos (tiles are neutral), so locks keep his real tones.
Writes work/cache/hair_base.png (RGBA), hair_orm.png, hair_normal.png, hair.npz
"""
import sys
import numpy as np, cv2
from numba import njit, prange
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates, distance_transform_edt
from scipy.spatial import cKDTree
from avlib import *

SZ, SH = 2048, 1536
CARD_GAIN = .72
rng = np.random.default_rng(11)
sl = np.load(CACHE + "/shell.npz"); sp = np.load(CACHE + "/shape.npz"); C = sl["C"]
SV, ST, h = sl["SV"].copy(), sl["ST"], sl["h"]; qp, ql = sp["qp"], sp["ql"]
load = lambda p: np.asarray(Image.open(p).convert("RGB")).astype(np.float32)
lab = lambda a: cv2.cvtColor((a / 255).astype(np.float32), cv2.COLOR_RGB2LAB)
rgb = lambda a: cv2.cvtColor(a.astype(np.float32), cv2.COLOR_LAB2RGB).clip(0, 1) * 255
nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)

# ---- azimuthal-equidistant UV about an axis tilted to the back of the crown
AX = nz(np.array([0, 0.42, 1.0])); E1 = np.array([1.0, 0, 0]); E2 = np.cross(AX, E1)
def polar(X):
    D = nz(X - C); th = np.arccos(np.clip(D @ AX, -1, 1)); a, b = D @ E1, D @ E2; s = np.maximum(np.hypot(a, b), 1e-9); return th[..., None] * np.stack([a / s, b / s], -1)
used = h > -0.006; TMAX = np.linalg.norm(polar(SV[used]), axis=1).max() * 1.03; print("cap half angle deg", np.degrees(TMAX))
def px_of(X): return (polar(X) / TMAX * .5 + .5) * SH
keep = (h[ST] > -0.006).any(1) & (np.linalg.norm(polar(SV), axis=1)[ST] < TMAX).all(1); T = ST[keep]

P = px_of(SV); _, tid, ba = raster(P, np.zeros(len(P)), T, SH, SH); cov = tid >= 0
VN = vnormals(SV, ST); pos = interp(SV, T, tid, ba).astype(float); nor = nz(interp(VN, T, tid, ba).astype(float)); hh = interp(h[:, None], T, tid, ba)[..., 0]
Q, NQ = pos[cov], nor[cov]
def put(v): o = np.zeros((SH, SH) + v.shape[1:], np.float32); o[cov] = v; return o

# ---- photo projections
def cam(params, X, D=1.7, axis_y=1168.0):
    f, cx, cy, yaw, pit, rol = params
    O = np.array([-0.0045, -0.09, 1.845]); Y = X - O
    c, s = np.cos(yaw), np.sin(yaw); Y = Y @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]]).T
    c, s = np.cos(pit), np.sin(pit); Y = Y @ np.array([[1., 0, 0], [0, c, -s], [0, s, c]]).T
    hz = (axis_y - cy) / f; k = f * D / (D + Y[:, 1]); u = Y[:, 0] * k; v = -(Y[:, 2] + hz) * k + hz * f
    c, s = np.cos(rol), np.sin(rol); return np.stack([cx + c * u - s * v, cy + s * u + c * v], 1)
def side(X):
    y, z = X[:, 1] + .02, X[:, 2] - 1.845; c, s = np.cos(ql[3]), np.sin(ql[3]); return np.stack([ql[1] + ql[0] * (c * y - s * z), ql[2] + ql[0] * (-s * y - c * z)], 1)
def backcam(X): return np.stack([2365.5 - (X[:, 0] + .0045) * 235 / .192, 44 + (1.993 - X[:, 2]) * 279 / .250], 1)
Ip, Is, It = load(SRC + "/gen/master_portrait.png"), load(SRC + "/gen/head_reference_sheet.png"), load(SRC + "/gen/turnaround_noglasses.png")
def hairmask(im, xmax=1e9):
    L = lab(im); m = ((L[..., 0] < 48) & (np.hypot(L[..., 1], L[..., 2]) < 9.5 + .28 * L[..., 0])).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    return cv2.GaussianBlur(cv2.erode(m, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), 2)
def sample(im, xy): return np.stack([map_coordinates(im[..., k], [xy[:, 1] - .5, xy[:, 0] - .5], order=3, mode="nearest") for k in range(3)], 1).clip(0, 255)
views = []
for nm, im, xy, fc in (("front", Ip, cam(qp, Q), -NQ[:, 1] - .10 * NQ[:, 2]), ("left", Is, side(Q), NQ[:, 0]), ("right", Is, side(Q) * [-1, 1] + [3847.5, -3], -NQ[:, 0]), ("back", It, backcam(Q), NQ[:, 1])):
    M = hairmask(im)
    if nm == "front": M[455:, 600:1110] = 0
    m = map_coordinates(M, [xy[:, 1] - .5, xy[:, 0] - .5], order=1, mode="constant"); w = np.clip(fc, 0, 1) ** 2.5 * m * (.55 if nm == "back" else 1)
    if nm in ("left", "right"): w = w * smoothstep(1.735, 1.76, Q[:, 2])
    c = lab(sample(im, xy)[None])[0]; ok = w > .1; views.append((nm, c, w, c[ok].mean(0), c[ok].std(0))); print(nm, "coverage %.2f mean Lab" % ok.mean(), np.round(views[-1][3], 1), np.round(views[-1][4], 1))
ref_m = np.array([16.5, 4.4, 6.6]); ref_s = 11.0
num = 0; den = 0
for nm, c, w, mu, sd_ in views:
    c = (c - mu) * [ref_s / sd_[0], .8, .8] + ref_m; num = num + c * w[:, None]; den = den + w
col = num / np.maximum(den, 1e-4)[:, None]; conf = put(np.clip(den * 3.5, 0, 1).astype(np.float32)); colI = put(col.astype(np.float32))
low = cv2.resize(colI * conf[..., None], (192, 192), interpolation=cv2.INTER_AREA); lw = cv2.resize(conf, (192, 192), interpolation=cv2.INTER_AREA)
fillL = np.stack([gaussian_filter(low[..., k], 7) for k in range(3)], -1) / np.maximum(gaussian_filter(lw, 7), 1e-3)[..., None]; fillL = cv2.resize(fillL, (SH, SH), interpolation=cv2.INTER_CUBIC)

# ---- line integral convolution of noise along the flow = strand detail everywhere
FQ = fields(Q, NQ); e = 1e-4; dU = px_of(Q + FQ * e) - px_of(Q); mm = np.linalg.norm(dU, axis=1) / (e * 1000); U = put(nz(dU).astype(np.float32)); print("shell px per mm", np.percentile(mm, [10, 50, 90]).round(2))
fine = lic(gaussian_filter(rng.standard_normal((SH, SH)).astype(np.float32), .55), U, cov, 26); fine /= fine[cov].std()
clump = lic(gaussian_filter(rng.standard_normal((SH, SH)).astype(np.float32), 3.2) * 10, U, cov, 34); clump /= clump[cov].std()
k = conf[..., None]; Lc = colI * k + fillL * (1 - k)
ch = np.hypot(Lc[..., 1], Lc[..., 2]); sk = np.clip((ch - 7.5 - .16 * Lc[..., 0]) / 5, 0, 1) * smoothstep(.030, .014, hh)                       # skin picked up through thin hair at the edges
sk = np.clip(gaussian_filter(sk, 5) * 1.5, 0, 1)[..., None]; Lc = Lc * (1 - sk) + np.stack([np.minimum(Lc[..., 0], 13 + .12 * Lc[..., 0]), fillL[..., 1] * .8, fillL[..., 2] * .8], -1) * sk
cap = 26 + 40 * smoothstep(.008, .024, hh); Lc[..., 0] = np.where(Lc[..., 0] > cap, cap + (Lc[..., 0] - cap) * .25, Lc[..., 0])
Lc[..., 0] += fine * (1.6 + 2.6 * (1 - conf)) + clump * (1.0 + 4.0 * (1 - conf))
Lc[..., 0] = np.clip(Lc[..., 0], 3.5, 62) * (.55 + .45 * smoothstep(0.0, 0.010, hh))               # roots in shade
shell_rgb = rgb(Lc)
edge = hh * 1000 + fine * .9 + clump * 1.6                                                             # frayed hairline
alpha = smoothstep(0.2, 2.6, edge)
lum = Lc[..., 0]; H = np.clip(gaussian_filter(lum, 7) - gaussian_filter(lum, 38), -10, 10)
gy, gx = np.gradient(np.clip(gaussian_filter(lum, 3.0) - gaussian_filter(lum, 22), -12, 12)); amp = .30
nsh = np.stack([-gx * amp, gy * amp, np.ones_like(gx)], -1); nsh = nz(np.where(cov[..., None], nsh, [0, 0, 1]))

# ---- displaced volume: locks stand out, the whole grows a little towards the traced silhouette
ij = np.clip(P[:, ::-1].astype(int), 0, SH - 1); inn = np.linalg.norm(polar(SV), axis=1) < TMAX
rel = np.where(inn, H[ij[:, 0], ij[:, 1]], 0) / 6.0; grow = smoothstep(0.004, 0.035, h)
SV2 = SV + VN * ((.0014 + .0034 * rel) * grow)[:, None]

# ---- strand tiles
tiles = np.zeros((SZ, 512, 4), np.float32); TW, THh = 128, 512; relief = np.zeros((SZ, 512), np.float32)
def draw_tile(n, spread, wave, wid, tip, seed):
    r = np.random.default_rng(seed); K = 3; im = np.zeros((THh * K, TW * K), np.float32); al = im.copy(); t = np.linspace(0, 1, 90)
    ph0 = r.uniform(0, 6.3); fr0 = r.uniform(1.1, 1.9)
    for i in r.permutation(n):
        x0 = r.normal(0, .5) * spread; cl = r.normal(0, 1) * .10; ph = ph0 + r.normal(0, .5); fr = fr0 * r.uniform(.9, 1.1); a = wave * r.uniform(.6, 1.3)
        end = np.clip(r.uniform(tip, 1.03), 0, .985); s = t * end
        x = (x0 * (1 - .62 * s ** 1.3) + cl * s + a * np.sin(ph + 6.28 * fr * s) * s ** .7 + .012 * np.sin(6.28 * 5 * s + i)) * TW * .92 + TW * .5; yy = s * THh
        br = r.uniform(.62, 1.25) * (1 + .18 * np.sin(6.28 * (s * 1.5 + r.uniform()))); w = wid * r.uniform(.7, 1.3)
        pts = np.stack([x, yy], 1) * K
        for q in range(len(t) - 1):
            th = max(1, int(round(w * K * (1 - .75 * t[q] ** 2.5) * min(1, .55 + t[q] * 6)))); a_, b_ = tuple(np.round(pts[q]).astype(int)), tuple(np.round(pts[q + 1]).astype(int))
            cv2.line(im, a_, b_, float(br[q]), th); cv2.line(al, a_, b_, 1.0, th)
    im = cv2.resize(im, (TW, THh), interpolation=cv2.INTER_AREA); al = cv2.resize(al, (TW, THh), interpolation=cv2.INTER_AREA); return im / np.maximum(al, .02), al
spec = [(46, .62, .10, 2.6, .72)] * 6 + [(30, .60, .13, 2.2, .60)] * 6 + [(13, .62, .15, 1.7, .55)] * 4       # dense, medium, wispy
for i, s_ in enumerate(spec):
    b, a = draw_tile(*s_, seed=100 + i); r_, c_ = divmod(i, 4); sl_ = (slice(r_ * THh, (r_ + 1) * THh), slice(c_ * TW, (c_ + 1) * TW))
    idx = distance_transform_edt(a < .25, return_distances=False, return_indices=True); b = b[idx[0], idx[1]]; relief[sl_] = b; tiles[sl_][..., :3] = (b * 118)[..., None].clip(0, 255); tiles[sl_][..., 3] = np.clip(a * 1.25, 0, 1) * 255
    a4 = tiles[sl_][..., 3]; a4[:, :3] = 0; a4[:, -3:] = 0
gy, gx = np.gradient(gaussian_filter(relief, .8)); ntl = nz(np.stack([-gx * 1.1, gy * .5, np.ones_like(gx)], -1))

base = np.zeros((SZ, SZ, 4), np.float32); base[:, :, :3] = [30, 22, 18]; base[SH + 20:, :SH - 20, 3] = 255
idx = distance_transform_edt(~cov, return_distances=False, return_indices=True); base[:SH, :SH, :3] = shell_rgb[idx[0], idx[1]]; base[:SH, :SH, 3] = np.where(cov, alpha, 0) * 255; base[:, SH:, :] = tiles
nm = np.zeros((SZ, SZ, 3), np.float32); nm[..., 2] = 1; nm[:SH, :SH] = nsh; nm[:, SH:] = ntl
orm = np.zeros((SZ, SZ, 3), np.float32); orm[..., 0] = 255; orm[:SH, :SH, 1] = (.82 - .004 * np.clip(lum - 20, -15, 25)) * 255; orm[:, SH:, 1] = (.80 - .06 * (relief - .9)) * 255; orm[SH:, :SH, 1] = 180
px = slice(int(.855 * 2048), int(.905 * 2048)), slice(int(.095 * 2048), int(.145 * 2048)); base[px] = (12, 9, 7, 255); orm[px] = (255, 255, 0)      # flat patch for the hidden scalp ring and cap: very dark, fully rough
Image.fromarray(base.clip(0, 255).round().astype(np.uint8), "RGBA").save(CACHE + "/hair_base.png"); Image.fromarray((nm * 127.5 + 127.5).round().astype(np.uint8)).save(CACHE + "/hair_normal.png"); Image.fromarray(orm.clip(0, 255).round().astype(np.uint8)).save(CACHE + "/hair_orm.png")

# ---- cards
VN2 = vnormals(SV2, ST); kv = cKDTree(SV2); ctri = SV2[T].mean(1); kc = cKDTree(ctri)
def surf(X):            # nearest point on the volume, smooth normal, hairline distance
    d, i = kv.query(X, k=6); w = 1 / (d + 1e-3) ** 2; w /= w.sum(1, keepdims=True); n = nz((VN2[i] * w[..., None]).sum(1)); a = (SV2[i] * w[..., None]).sum(1); return X - ((X - a) * n).sum(1, keepdims=True) * n, n, (h[i] * w).sum(1)
lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
smooth_rgb = np.stack([gaussian_filter(shell_rgb[..., k], 6) for k in range(3)], -1)
def colour(X): p = np.clip(px_of(X)[:, ::-1].astype(int), 0, SH - 1); return lin(smooth_rgb[p[:, 0], p[:, 1]] / 255)
ears = sl["V"][sl["earlike"]]; ke = cKDTree(ears)
areas = np.linalg.norm(np.cross(SV2[T[:, 1]] - SV2[T[:, 0]], SV2[T[:, 2]] - SV2[T[:, 0]]), axis=1) / 2; hm = h[T].mean(1)
def poisson(n, mask, wt=None):
    pr = areas * mask * (1 if wt is None else wt); t = rng.choice(len(T), n * 14, p=pr / pr.sum()); r = rng.random((n * 14, 2)); r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r)
    X = SV2[T[t, 0]] * (1 - r.sum(1))[:, None] + SV2[T[t, 1]] * r[:, :1] + SV2[T[t, 2]] * r[:, 1:]; A = (pr > 0).__mul__(areas).sum(); rad = .78 * np.sqrt(A / n)
    out = []; cell = {}
    for i, x in enumerate(X):
        key = tuple((x / rad).astype(int)); good = True
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for c in (-1, 0, 1):
                    for y in cell.get((key[0] + a, key[1] + b, key[2] + c), ()):
                        if ((y - x) ** 2).sum() < rad * rad: good = False; break
                    if not good: break
                if not good: break
            if not good: break
        if good: cell.setdefault(key, []).append(x); out.append(i)
        if len(out) >= n: break
    return X[out]
CV, CF, CUV, CC, CN = [], [], [], [], []
def grow_cards(roots, seg, length, width, lift, tileset, seat, wav, two=False):
    n = len(roots); X, N, hr = surf(roots); az = np.abs(np.degrees(np.arctan2(X[:, 0] - C[0], -(X[:, 1] - C[1])))); el = nz(X - C)[:, 2]
    lo = smoothstep(.55, -.55, el); L = length * (1 - .52 * lo) * rng.uniform(.75, 1.25, n); W = width * (1 - .25 * lo) * rng.uniform(.8, 1.2, n)
    de, _ = ke.query(X); nearear = smoothstep(.030, .012, de); L *= 1 - .45 * nearear; lf = lift * (1 - .55 * lo) * (1 - .8 * nearear) * rng.uniform(.55, 1.45, n) * (.35 + .65 * smoothstep(.002, .022, hr))
    ph, am = rng.uniform(0, 6.28, n), wav * rng.uniform(.5, 1.4, n) * (1 - .4 * lo); fq = rng.uniform(.8, 1.5, n); turn = rng.normal(0, .22, n); tipk = rng.uniform(-.5, .55, n); tw = rng.normal(0, .20, n)
    cur = X.copy(); rows = []; step = L / seg; c0 = colour(X)
    for s in range(seg + 1):
        t = s / seg; S, N, hs_ = surf(cur); F = fields(S, N); B = np.cross(N, F); a = turn * t + am / .012 * .35 * np.cos(ph + 6.28 * fq * t); D = F * np.cos(a)[:, None] + B * np.sin(a)[:, None]; side_ = nz(np.cross(N, D))
        off = seat + lf * (np.sin(np.pi * min(t * 1.05, 1)) * .85 + t * t * tipk * .75) + .0010 * np.sin(ph * 2 + 9 * t)
        w = W * (1 - .30 * t ** 2) * (.80 + .20 * min(1, t * 4)); up = side_ * np.cos(tw * t)[:, None] + N * np.sin(tw * t)[:, None]; mid = S + N * off[:, None]
        cshade = (c0 * .55 + colour(S) * .45) * (.42 + .58 * smoothstep(0, .45, t)) * 1.0
        for sg in (-1, 1): rows.append((mid + up * (w * .5 * sg)[:, None] - N * (w * w * 5.0)[:, None], N, cshade, np.full(n, t), sg))
        cur = S + D * step[:, None]
    ti = rng.choice(tileset, n); flip = rng.random(n) < .5; gain = CARD_GAIN * rng.uniform(.88, 1.14, n)[:, None]; b0 = sum(len(v) for v in CV); m = len(rows)
    V_ = np.stack([r[0] for r in rows], 1); N_ = np.stack([r[1] for r in rows], 1); C_ = np.stack([r[2] * gain for r in rows], 1) / lin(np.array(118 / 255 * .93)); uu = np.stack([np.where(flip, -r[4], r[4]) * .5 + .5 for r in rows], 1); tt = np.stack([r[3] for r in rows], 1)
    r_, c_ = np.divmod(ti, 4); U_ = (SH + (c_[:, None] + .03 + .94 * uu) * TW) / SZ; V2 = 1 - ((r_[:, None] + .004 + .992 * tt) * THh) / SZ
    own = np.repeat(nz(np.cross(np.gradient(V_[:, ::2], axis=1), V_[:, 1::2] - V_[:, ::2])), 2, axis=1); own *= np.sign((own * N_).sum(-1, keepdims=True) + 1e-9); N_ = nz(N_ * .62 + own * .38)
    F_ = [];
    for s in range(seg): a, b, c, d = 2 * s, 2 * s + 1, 2 * s + 2, 2 * s + 3; F_ += [(a, b, d), (a, d, c)]
    F_ = (np.array(F_)[None] + (np.arange(n) * m)[:, None, None] + b0).reshape(-1, 3); 
    tn = np.cross(V_.reshape(-1, 3)[F_[:, 1] - b0] - V_.reshape(-1, 3)[F_[:, 0] - b0], V_.reshape(-1, 3)[F_[:, 2] - b0] - V_.reshape(-1, 3)[F_[:, 0] - b0]); fl = (tn * N_.reshape(-1, 3)[F_[:, 0] - b0]).sum(1) < 0; F_[fl] = F_[fl][:, ::-1]
    if two:          # real back faces with the same outward normals: no dark flips when a loose lock is seen from behind
        k_ = n * m; F_ = np.concatenate([F_, F_[:, ::-1] + k_]); V_, N_, C_, U_, V2 = [np.concatenate([a, a]) for a in (V_, N_, C_, U_, V2)]
    CV.append(V_.reshape(-1, 3)); CN.append(N_.reshape(-1, 3)); CC.append(np.clip(C_, 0.002, 1).reshape(-1, 3)); CUV.append(np.stack([U_, V2], -1).reshape(-1, 2)); CF.append(F_)
ce = SV2[T].mean(1); behind = (ce[:, 2] < 1.815) & (np.abs(ce[:, 0] - C[0]) > .046) & (hm < .010)      # short fuzz behind the ears stays painted
top = (hm > .006) & ~behind
grow_cards(poisson(720, top), 5, .058, .0160, .0040, np.arange(4, 14), -.0012, .0042)
grow_cards(poisson(520, top, None), 5, .052, .0125, .0095, np.arange(6, 16), -.0005, .0055, True)          # looser top layer for the silhouette
line = (hm > .0003) & (hm < .0065) & ~behind
grow_cards(poisson(430, line), 4, .026, .0095, .0026, np.arange(8, 16), -.0016, .0022)                  # hairline
V_, F_, UV_, C_, N_ = map(np.concatenate, (CV, CF, CUV, CC, CN))
# keep everything out of the skin of the forehead and the ears
used_ = np.unique(T); rm = -np.ones(len(SV2), int); rm[used_] = np.arange(len(used_)); suv = P[used_] / SZ; suv[:, 1] = 1 - suv[:, 1]
# dark scalp ring 3.6 mm under the skin: closes every gap between skin border and volume
Pk = sl["Pskin"]; PN = vnormals(Pk, ST); rt = ST[(h[ST] > -.0045).all(1) & (h[ST] < .016).any(1)]; ru = np.unique(rt); r2 = -np.ones(len(Pk), int); r2[ru] = np.arange(len(ru))
np.savez(CACHE + "/hair.npz", rv=Pk[ru] - PN[ru] * .0036, rf=r2[rt], rn=PN[ru], sv=SV2[used_], st=rm[T], suv=suv, sn=VN2[used_], cv=V_, cf=F_, cuv=UV_, cc=C_, cn=N_, sh=h[used_])
print("ring tris", len(rt), "shell tris", len(T), "cards", sum(len(f) for f in CF) , "tris; top z shell %.4f cards %.4f" % (SV2[:, 2].max(), V_[:, 2].max()))
if len(sys.argv) > 1: Image.fromarray(np.concatenate([base[..., :3] * (base[..., 3:] / 255) + 90 * (1 - base[..., 3:] / 255), nm * 127.5 + 127.5], 1).clip(0, 255).astype(np.uint8)).resize((2000, 1000), Image.LANCZOS).save(sys.argv[1] + "/hairtex.png")
