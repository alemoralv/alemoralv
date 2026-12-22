"""Step 11 (system Python). Body maps: arms and hands take the tone of the new face and neck, cloth loses its colour speckle,
one stray light sliver on the trousers is filled, roughness is set per material. Layout and detail of the original maps stay."""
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
trous = cov & ~skin & ~shoe & (z < 1.10) & (np.abs(x) < .30); shirt = cov & ~skin & ~shoe & ~trous
# face tone to aim for
hs = np.load(CACHE + "/headskin.npz"); H = lab(load(CACHE + "/head_base.png")); c = hs["co"][hs["pv"].ravel()]; px = np.clip(np.stack([(1 - hs["uv"][:, 1]) * SZ, hs["uv"][:, 0] * SZ], 1).astype(int), 0, SZ - 1); HL = H[px[:, 0], px[:, 1]]
ref = np.median(HL[(c[:, 2] > 1.668) & (c[:, 2] < 1.70) & (c[:, 1] < -.01) & (HL[:, 0] > 50)], 0); chk = np.median(HL[(c[:, 2] > 1.80) & (c[:, 2] < 1.83) & (np.abs(c[:, 0] + .008) > .025) & (np.abs(c[:, 0] + .008) < .05) & (c[:, 1] < -.07)], 0)
print("neck Lab", ref.round(1), "cheek Lab", chk.round(1), "arms Lab", np.median(L[skin], 0).round(1)); aim = .5 * ref + .5 * chk
hand = skin & (z < .98); fore = skin & ~hand
O = L.copy()
for m, off in ((fore, (0, 0, 0)), (hand, (-1, 2.0, -1.0))):
    md = np.median(L[m], 0); print("n", m.sum(), md.round(1)); tgt = aim + off; w = soft(m, 3)[..., None] * m[..., None]
    N_ = np.stack([tgt[0] + (L[..., 0] - md[0]) * .95, tgt[1] + (L[..., 1] - md[1]) * .55, tgt[2] + (L[..., 2] - md[2]) * .55], -1); O = np.where(m[..., None], N_, O)
ab = np.median(L[shirt & (ch < 10)], 0); O[shirt] = np.stack([L[shirt][:, 0], ab[1] + (L[shirt][:, 1] - ab[1]) * .15, ab[2] * .6 + (L[shirt][:, 2] - ab[2]) * .15], 1)
bad = trous & (L[..., 0] > 26) & (z > .17) & (z < 1.02); lb, n = label(cv2.dilate(bad.astype(np.uint8), np.ones((3, 3), np.uint8))); print("light texels on trousers", bad.sum(), "in", n, "spots")
fill = cv2.dilate(bad.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & trous; idx = distance_transform_edt(fill | ~trous, return_distances=False, return_indices=True); O[fill] = O[idx[0], idx[1]][fill]
out = rgb(O); out[~cov] = B[~cov]
rough = np.full((SZ, SZ), .85, np.float32)
det = (R[..., 1] - gaussian_filter(R[..., 1], 12)) / 255
for m, r in ((skin, .55), (shoe, .48), (trous, .86), (shirt, .93)): rough[m] = r + det[m] * .8
idx = distance_transform_edt(~cov, return_distances=False, return_indices=True); rough = rough[idx[0], idx[1]]; out = np.where(cov[..., None], out, out[idx[0], idx[1]])
orm = np.stack([np.full((SZ, SZ), 255.), rough.clip(.05, 1) * 255, np.zeros((SZ, SZ))], -1)
k = np.ones((SZ, SZ), np.float32); k[skin] = .7; n = Nm / 127.5 - 1; n[..., :2] *= k[..., None]; n[..., 2] = np.maximum(n[..., 2], .2); n /= np.linalg.norm(n, axis=-1, keepdims=True)
for a, f in ((out, "body_base"), (orm, "body_orm"), (n * 127.5 + 127.5, "body_normal")): Image.fromarray(a.clip(0, 255).round().astype(np.uint8)).save(f"{CACHE}/{f}.png")
