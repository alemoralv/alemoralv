"""Step 11 (system Python), round 2. Body maps, all set to fixed target colours: arms and hands (a little darker than the face), nails, tee, trousers, shoes.
Layout and detail of the original maps stay. Needs body.npz (04c) and hands_orig.npz (12a). Then 11c moves the maps to the packed layout."""
import numpy as np, cv2
from PIL import Image
from scipy.ndimage import gaussian_filter, distance_transform_edt, label
from avlib import *
SZ = 2048
d = np.load(CACHE + "/body.npz"); co = d["co"].astype(float); T = np.arange(d["pv"].size).reshape(-1, 3); X = co[d["pv"].ravel()]
P = np.stack([d["uv"][:, 0] * SZ, (1 - d["uv"][:, 1]) * SZ], 1); _, t, b = raster(P, np.zeros(len(P)), T, SZ, SZ); cov = t >= 0; pos = interp(X, T, t, b)
load = lambda p: np.asarray(Image.open(p).convert("RGB")).astype(np.float32)
lab = lambda a: cv2.cvtColor((a / 255).astype(np.float32), cv2.COLOR_RGB2LAB); rgb = lambda a: cv2.cvtColor(a.astype(np.float32), cv2.COLOR_LAB2RGB).clip(0, 1) * 255
B, R, Nm = load(CACHE + "/tex_Image_0.png"), load(CACHE + "/tex_Image_1.png"), load(CACHE + "/tex_normal.png"); L = lab(B); ch = np.hypot(L[..., 1], L[..., 2]); x, y, z = pos[..., 0] + .004, pos[..., 1], pos[..., 2]
soft = lambda m, s=1.2: gaussian_filter(m.astype(np.float32), s)
arm = cov & (np.abs(x) > .20) & (z > .75) & (z < 1.60); skin = arm & (ch > 11) & (L[..., 0] > 40)
from scipy.ndimage import binary_closing, binary_opening
skin = binary_closing(binary_opening(skin, iterations=1), iterations=4) & arm
skin |= cov & (np.abs(x) > .10) & (z > .75) & (z < 1.60) & (L[..., 0] > 44) & (ch > 8)     # thin islands and the inside of the upper arm
shoe = cov & (z < .16) & (L[..., 0] > 45); shoe = binary_closing(shoe, iterations=5) & cov & (z < .16)
trous = cov & ~skin & ~shoe & (z < 1.10) & (np.abs(x) < .30); cv_ = gaussian_filter((trous & (z > .99)).astype(np.float32), 2.5); hem = trous & (z > 1.0) & ((gaussian_filter(np.where(trous & (z > .99), L[..., 0], 0).astype(np.float32), 2.5) / np.maximum(cv_, 1e-3) > 20) | (z > 1.058))        # the tee ends at z about 1.03 to 1.05: told apart by brightness (tee L 32, trousers L 7)
trous &= ~hem; shirt = cov & ~skin & ~shoe & ~trous
# skin tone to aim for: fixed numbers a little darker than the face base colour of step 05d (60.5, 17.4, 14.2), so this step no longer waits for the head texture
AIM = np.array([57.0, 16.6, 15.0]); hand = skin & (z < 1.02)
def nblur(a, m, sg): w = gaussian_filter(m.astype(np.float32), sg); return gaussian_filter(np.where(m, a, 0).astype(np.float32), sg) / np.maximum(w, 1e-4)
O = L.copy(); md = np.median(L[skin], 0); hw = nblur(hand.astype(np.float32), skin, 10); parts = {}
low = np.stack([nblur(L[..., k], skin, 24) for k in range(3)], -1); mid = nblur(L[..., 0], skin, 5); hf = np.clip(L[..., 0] - mid, -3.5, 3.5)          # clipped: thin dark scratches and pale specks go, pores stay
lp = np.clip(.55 * (low[..., 0] - np.where(hand, np.median(L[hand][:, 0]), np.median(L[skin & ~hand][:, 0]))), -5, 4) + .85 * np.clip(mid - low[..., 0], -11, 6)
O = np.where(skin[..., None], np.stack([AIM[0] - 1.0 * hw + lp + .9 * hf, AIM[1] + 1.4 * hw + .30 * (L[..., 1] - low[..., 1]) + .10 * (low[..., 1] - md[1]), AIM[2] - .8 * hw + .30 * (L[..., 2] - low[..., 2]) + .10 * (low[..., 2] - md[2])], -1), O)
# nails: seen from the back of the hand, 11 x 14 mm, a lighter and pinker plate with a soft darker rim
Hz = np.load(CACHE + "/hands_orig.npz")["co"].astype(float); nail = np.zeros((SZ, SZ), np.float32); rim = nail.copy(); nn3 = interp(d["n"], T, t, b)
for sg, H0, cut in ((1, (.429, .032, 1.005), .112), (-1, (-.429, .044, 1.001), .102)):
    H0 = np.array(H0); reg = (Hz[:, 0] * sg > .33) & (Hz[:, 2] < H0[2] + .03); q = Hz[reg] - H0; tip = q[q[:, 2].argmin()]; u = tip / np.linalg.norm(tip); s_ = q @ u; v = np.array([.12 * sg, .99, 0]); v -= u * (v @ u); v /= np.linalg.norm(v); nb = np.cross(u, v); nb /= np.linalg.norm(nb); nb *= np.sign(nb[0]) * sg        # nb: back of the hand, away from the body
    fing = (s_ > .150) & (q @ v > -.05); a_ = (q @ v)[fing]; sf = s_[fing]; far = sf > .165; lo, hi = np.percentile(a_[far], [.5, 99.5]); edges = np.linspace(lo, hi, 5); Q = pos - H0; S1, A1, B1 = Q @ u, Q @ v, nn3 @ nb; tm = skin & (pos[..., 0] * sg > .33)
    for k in range(4):
        m = (a_ >= edges[k]) & (a_ <= edges[k + 1]); top = sf[m].max(); ac = np.median(a_[m & (sf > top - .022)]); da, ds = (A1 - ac) / .0056, (S1 - (top - .0088)) / .0072; r = np.sqrt(np.abs(da) ** 2.6 + np.abs(ds) ** 2.6); w = tm * np.clip((B1 - .25) / .2, 0, 1); nail = np.maximum(nail, w * np.clip((1.05 - r) / .18, 0, 1)); rim = np.maximum(rim, w * np.exp(-((r - 1.08) / .14) ** 2))
    th = q[(s_ > cut) & (q @ v < -.05)]; ax = th[(th @ u).argmax()] - th[(th @ u).argmin()]; ax = np.linalg.svd(th - th.mean(0))[2][0]; ax *= np.sign(ax @ u); bk = -.75 * v + .55 * nb; bk -= ax * (bk @ ax); bk /= np.linalg.norm(bk); wd = np.cross(ax, bk); tc = th[(th @ ax) > (th @ ax).max() - .020].mean(0); da, ds = ((Q - tc) @ wd) / .0068, (Q @ ax - ((th @ ax).max() - .0098)) / .0080
    r = np.sqrt(np.abs(da) ** 2.6 + np.abs(ds) ** 2.6); w = tm * (np.linalg.norm(Q - tc, axis=-1) < .022) * np.clip((nn3 @ bk - .25) / .2, 0, 1); nail = np.maximum(nail, w * np.clip((1.05 - r) / .18, 0, 1)); rim = np.maximum(rim, w * np.exp(-((r - 1.08) / .14) ** 2))
print("nail texels", int((nail > .5).sum())); O += (nail[..., None] * (np.array([66.5, 14.5, 9.5]) - O)) * .85; O[..., 0] -= 6 * rim; O[..., 1] += 1.5 * rim
# tee: even neutral charcoal; stains, flecks and the purple hem go, folds and seams stay, a fine knit instead of the smeared grain
rng = np.random.default_rng(4); knit = gaussian_filter(rng.standard_normal((SZ, SZ)), (.8, .5)); knit /= knit.std(); ms = np.median(L[shirt][:, 0]); l6, l30 = nblur(L[..., 0], shirt, 5), nblur(L[..., 0], shirt, 40)
L0s = np.where(shirt & (L[..., 0] < 22), l6, L[..., 0]); O[shirt] = np.stack([33.0 + .35 * np.clip(l30 - ms, -4, 3) + .9 * np.clip(l6 - l30, -2.6, .9) + .30 * np.clip(L0s - l6, -1.8, .8) + .55 * knit, np.full((SZ, SZ), .3), np.full((SZ, SZ), -1.2)], -1)[shirt]
# trousers: washed black about sRGB (30, 30, 31), so the folds read
bad = trous & (L[..., 0] > 26) & (z > .17) & (z < 1.02); fill = cv2.dilate(bad.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & trous; idx = distance_transform_edt(fill | ~trous, return_distances=False, return_indices=True); Lt = L[..., 0].copy(); Lt[fill] = Lt[idx[0], idx[1]][fill]; mt = np.median(Lt[trous])
O[trous] = np.stack([11.6 + 1.5 * np.clip(Lt - mt, -3.5, 5) + .35 * knit, np.full((SZ, SZ), .1), np.full((SZ, SZ), -1.3)], -1)[trous]; print("light texels on trousers", int(bad.sum()))
# shoes: off-white leather about sRGB (225, 220, 215), seams, laces and eyelets lifted out
mo = np.median(L[shoe][:, 0]); ls = nblur(L[..., 0], shoe, 14); O[shoe] = np.stack([88.3 + 1.2 * np.clip(ls - mo, -9, 1.5) + 2.6 * np.clip(L[..., 0] - ls, -16, 2.0), np.full((SZ, SZ), .9), 2.9 + .06 * np.clip(mo - L[..., 0], 0, 20)], -1)[shoe]
for n_, m in (("skin", skin), ("shirt", shirt), ("trousers", trous), ("shoes", shoe)): print(n_, "Lab", np.median(O[m], 0).round(1), "sRGB", np.median(rgb(O)[m], 0).round())
out = rgb(O); out[~cov] = B[~cov]
rough = np.full((SZ, SZ), .85, np.float32)
det = (R[..., 1] - gaussian_filter(R[..., 1], 12)) / 255
for m, r in ((skin, .58), (shoe, .52), (trous, .84), (shirt, .93)): rough[m] = r + det[m] * .8
rough = rough * (1 - nail) + .38 * nail
idx = distance_transform_edt(~cov, return_distances=False, return_indices=True); rough = rough[idx[0], idx[1]]; out = np.where(cov[..., None], out, out[idx[0], idx[1]])
orm = np.stack([np.full((SZ, SZ), 255.), rough.clip(.05, 1) * 255, np.zeros((SZ, SZ))], -1)
k = np.ones((SZ, SZ), np.float32); k[skin] = .7; n = Nm / 127.5 - 1; n[..., :2] *= k[..., None]; n[..., 2] = np.maximum(n[..., 2], .2); n /= np.linalg.norm(n, axis=-1, keepdims=True)
for a, f in ((out, "body_base"), (orm, "body_orm"), (n * 127.5 + 127.5, "body_normal")): Image.fromarray(a.clip(0, 255).round().astype(np.uint8)).save(f"{CACHE}/{f}.png")
