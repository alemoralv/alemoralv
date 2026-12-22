"""Step 11c (system Python). Move the edited body maps from the old layout to the packed one (bicubic) and fill the gutters."""
import numpy as np, cv2
from PIL import Image
from scipy.ndimage import distance_transform_edt
from avlib import *
SZ = 2048; d = np.load(CACHE + "/body.npz"); nu = np.load(CACHE + "/body_pack.npz")["uv"]; T = np.arange(len(nu)).reshape(-1, 3)
P = np.stack([nu[:, 0] * SZ, (1 - nu[:, 1]) * SZ], 1); _, t, b = raster(P, np.zeros(len(P)), T, SZ, SZ); cov = t >= 0; ou = interp(d["uv"], T, t, b); mx, my = (ou[..., 0] * SZ - .5).astype(np.float32), ((1 - ou[..., 1]) * SZ - .5).astype(np.float32)
idx = distance_transform_edt(~cov, return_distances=False, return_indices=True); print("atlas used %.1f %%" % (cov.mean() * 100))
for n in ("base", "orm", "normal"):
    a = np.asarray(Image.open(f"{CACHE}/body_{n}.png").convert("RGB")).astype(np.float32); r = cv2.remap(a, mx, my, cv2.INTER_LINEAR if n == "orm" else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    if n == "normal": v = r / 127.5 - 1; r = (v / np.linalg.norm(v, axis=-1, keepdims=True).clip(1e-6) + 1) * 127.5
    Image.fromarray(r[idx[0], idx[1]].clip(0, 255).round().astype(np.uint8)).save(f"{CACHE}/bodyp_{n}.png")
