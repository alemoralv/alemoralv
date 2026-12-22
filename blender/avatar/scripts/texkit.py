"""Shared painting tools for round 3 (system Python): head texture frame in final millimetres, single hairs drawn along a direction field."""
from avlib import *
import numpy as np, cv2, os
from PIL import Image
from scipy.ndimage import gaussian_filter, distance_transform_edt
cv2.setNumThreads(1)          # with its own threads OpenCV fails now and then next to numba
SZ = 2048; G = gaussian_filter
S = lambda a, b, v: smoothstep(a, b, v).astype(np.float32)
lab = lambda a: cv2.cvtColor((a / 255).astype(np.float32), cv2.COLOR_RGB2LAB)
rgb = lambda a: cv2.cvtColor(a.astype(np.float32), cv2.COLOR_LAB2RGB).clip(0, 1) * 255
load = lambda n: np.asarray(Image.open(CACHE + "/" + n).convert("RGB")).astype(np.float32)
save = lambda a, n: Image.fromarray(a.clip(0, 255).round().astype(np.uint8)).save(CACHE + "/" + n)


def frame():
    """position (mm), normal, coverage of every texel of the fitted head, and the 2 x 3 matrix that turns a surface direction in mm into texture pixels"""
    f = CACHE + "/texframe.npz"
    if os.path.exists(f) and os.path.getmtime(f) > os.path.getmtime(CACHE + "/photo_layers.npz"): d = np.load(f); return tuple(d[k] for k in ("P", "N", "cov", "J"))
    hs = np.load(CACHE + "/headskin.npz"); co = np.load(CACHE + "/face_fit.npz")["new"].astype(float); pv = hs["pv"]; TL = np.arange(pv.size).reshape(-1, 3); U = np.stack([hs["uv"][:, 0] * SZ, (1 - hs["uv"][:, 1]) * SZ], 1); _, tid, ba = raster(U, np.zeros(len(U)), TL, SZ, SZ); cov = tid >= 0
    P = interp(co[pv.ravel()], TL, tid, ba).astype(np.float32); N = nz(interp(vnormals(co, pv)[pv.ravel()], TL, tid, ba).astype(np.float32))
    a = co[pv]; u = U.reshape(-1, 3, 2); E = np.stack([a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]], 2); D = np.stack([u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]], 2); Jt = (D @ np.linalg.pinv(E)).astype(np.float32); J = np.zeros((SZ, SZ, 2, 3), np.float32); J[cov] = Jt[tid[cov]]
    for i in range(2):
        for k in range(3): J[..., i, k] = np.where(cov, G(J[..., i, k] * cov, 3) / np.maximum(G(cov.astype(np.float32), 3), 1e-3), 0)
    np.savez(f, P=P, N=N, cov=cov, J=J); return P, N, cov, J


class Kit:
    def __init__(s): s.P, s.N, s.cov, s.J = frame(); s.x, s.y, s.z = s.P[..., 0], s.P[..., 1], s.P[..., 2]; s.px = float(np.median(np.linalg.norm(s.J[s.cov], axis=2).mean(1)))
    def nblur(s, a, w, sig):            # blur that only listens to the pixels in w; coarse blurs on a reduced copy
        k = max(1, int(sig // 6)); f = lambda m: G(cv2.resize(m.astype(np.float32), None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA) if k > 1 else m.astype(np.float32), sig / k); ww = np.maximum(f(w), 1e-4)
        o = np.stack([f(a[..., c] * w) / ww for c in range(a.shape[2])], -1) if a.ndim == 3 else f(a * w) / ww; return cv2.resize(o, (SZ, SZ), interpolation=cv2.INTER_LINEAR) if k > 1 else o
    def tangent(s, F): F = np.broadcast_to(F, s.P.shape); return nz(F - (F * s.N).sum(-1, keepdims=True) * s.N)
    def flow(s, F): return np.einsum("...ij,...j->...i", s.J, s.tangent(F).astype(np.float32))          # texture pixels per mm along F
    def hairs(s, dens, U, per_mm2, length, width, Lr, jitter=.35, curl=.5, seed=0, tint=(1.6, 1.0), alpha=.9, taper=.75, relief=False):
        """dens 0..1 root chance, U from flow(), length mm, width mm, Lr lightness range. Returns (alpha, Lab)."""
        r = np.random.default_rng(seed); K = 2; area = 1 / np.maximum(np.abs(np.linalg.det(s.J[..., :, :] @ np.swapaxes(s.J, -1, -2))) ** .5, 1e-3) * s.cov; pr = (np.clip(dens, 0, 1) * area).ravel().astype(np.float64); n = int(pr.sum() * per_mm2); i = r.choice(pr.size, n, p=pr / pr.sum()); Y, X = np.divmod(i, SZ); X = X + r.random(n); Y = Y + r.random(n)
        A = np.zeros((SZ * K, SZ * K), np.uint8); C = np.zeros((SZ * K, SZ * K), np.uint8); st = 9; ln = r.uniform(*length, n); wd = r.uniform(*width, n) * s.px * K; lv = r.uniform(*Lr, n); a0 = r.normal(0, jitter, n); a1 = r.normal(0, curl, n); Q = np.stack([X, Y], 1); rows = [Q.copy()]
        for q in range(st):
            u = U[np.clip(Q[:, 1].astype(int), 0, SZ - 1), np.clip(Q[:, 0].astype(int), 0, SZ - 1)]; g = a0 + a1 * q / st; c, d = np.cos(g), np.sin(g); Q = Q + np.stack([u[:, 0] * c - u[:, 1] * d, u[:, 0] * d + u[:, 1] * c], 1) * (ln / st)[:, None]; rows.append(Q.copy())
        R = np.round(np.stack(rows, 1) * K * 8).astype(np.int32)
        for m in range(n):
            for q in range(st):
                th = max(1, int(round(wd[m] * (1 - .6 * q / st)))); p0, p1 = tuple(map(int, R[m, q])), tuple(map(int, R[m, q + 1])); cv2.line(C, p0, p1, int(lv[m] * 2.5), th + 1, cv2.LINE_8, 3); cv2.line(A, p0, p1, int(255 * min(1, wd[m]) * (1 - taper * (q / st) ** 2)), th, cv2.LINE_AA, 3)
        al = cv2.resize(A.astype(np.float32) / 255, (SZ, SZ), interpolation=cv2.INTER_AREA); Cw = (C > 0).astype(np.float32); cl = cv2.resize(C.astype(np.float32), (SZ, SZ), interpolation=cv2.INTER_AREA) / np.maximum(cv2.resize(Cw, (SZ, SZ), interpolation=cv2.INTER_AREA), 1e-3) / 2.5
        print("  hairs", n); return al * alpha * s.cov, np.stack([cl, tint[0] + 0 * cl, tint[1] + 0 * cl], -1)


def over(O, L): k = L[0][..., None]; return O * (1 - k) + L[1] * k
