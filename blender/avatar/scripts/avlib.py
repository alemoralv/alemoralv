"""Shared helpers for the off-Blender steps (system Python: numpy, scipy, numba, Pillow, OpenCV)."""
import os
import numpy as np
from numba import njit, prange

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
WORK = os.path.join(ROOT, "work")
CACHE = os.path.join(WORK, "cache")


@njit(cache=True)
def _raster(P, Z, T, w, h, zb, tid, bary):
    for t in range(T.shape[0]):
        a, b, c = T[t]
        ax, ay, bx, by, cx, cy = P[a, 0], P[a, 1], P[b, 0], P[b, 1], P[c, 0], P[c, 1]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if area == 0 or not np.isfinite(area):
            continue
        x0 = max(0, int(np.ceil(min(ax, bx, cx) - 0.5))); x1 = min(w - 1, int(np.floor(max(ax, bx, cx) - 0.5)))
        y0 = max(0, int(np.ceil(min(ay, by, cy) - 0.5))); y1 = min(h - 1, int(np.floor(max(ay, by, cy) - 0.5)))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + 0.5, y + 0.5
                u = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
                v = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
                q = 1 - u - v
                if u >= -1e-9 and v >= -1e-9 and q >= -1e-9:
                    z = u * Z[a] + v * Z[b] + q * Z[c]
                    if z < zb[y, x]:
                        zb[y, x] = z; tid[y, x] = t
                        bary[y, x, 0] = u; bary[y, x, 1] = v; bary[y, x, 2] = q


def raster(P, Z, T, w, h):
    """P: (n,2) pixel coords, Z: depth (smaller = nearer). Returns zbuffer, triangle id, barycentrics."""
    zb = np.full((h, w), np.inf); tid = np.full((h, w), -1, np.int32); ba = np.zeros((h, w, 3), np.float32)
    _raster(P.astype(np.float64), Z.astype(np.float64), T.astype(np.int64), w, h, zb, tid, ba)
    return zb, tid, ba


def interp(attr, T, tid, ba):
    out = np.zeros(tid.shape + (attr.shape[1],), np.float32)
    m = tid >= 0
    out[m] = (attr[T[tid[m]]] * ba[m][:, :, None]).sum(1)
    return out


def vnormals(co, T):
    n = np.cross(co[T[:, 1]] - co[T[:, 0]], co[T[:, 2]] - co[T[:, 0]])
    out = np.zeros_like(co, dtype=np.float64)
    for k in range(3):
        np.add.at(out, T[:, k], n)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, dtype=np.float64) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ortho review frame used for picking: 0.25 mm per px, centre (800, 800) = (x -0.0045, y -0.02, z 1.85)
PX = 0.00025
def front_px_to_xz(p):
    p = np.asarray(p, float); return np.stack([-0.0045 + (p[..., 0] - 800) * PX, 1.85 - (p[..., 1] - 800) * PX], -1)
def left_px_to_yz(p):
    p = np.asarray(p, float); return np.stack([-0.02 + (p[..., 0] - 800) * PX, 1.85 - (p[..., 1] - 800) * PX], -1)


# ---- hair flow (step 05 paints the hairline with it, step 07 grows the hair along it)
HC0 = np.array([-0.0045, 0.0, 1.865])     # centre of the hair volume
nz = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def fields(X, N):
    az = np.abs(np.degrees(np.arctan2(X[..., 0] - HC0[0], -(X[..., 1] - HC0[1])))); el = nz(X - HC0)[..., 2]
    bk = smoothstep(88, 145, az) * smoothstep(.95, .45, el); sd = smoothstep(28, 85, az) * (1 - bk)
    F = np.stack([np.sign(X[..., 0] - HC0[0]) * (.35 * (1 - bk) * smoothstep(.2, .8, el) * smoothstep(0.004, 0.03, np.abs(X[..., 0] - HC0[0]))), (1 - bk) * 1.0 + .12 * bk, .60 * (1 - sd) * (1 - bk) - .22 * sd - 1.0 * bk], -1)
    s1, s2, s3 = X[..., 0] * 230, X[..., 1] * 230, X[..., 2] * 230
    ang = .55 * np.sin(s1 * .9 + 1.7 * np.sin(s2 * .55) + 1.1) * np.cos(s3 * .8 + .6 * np.sin(s1 * .5)) + .35 * np.sin(s2 * 1.35 + s3 * .7 + 2.1)
    F = nz(F - (F * N).sum(-1, keepdims=True) * N); B = np.cross(N, F); return F * np.cos(ang)[..., None] + B * np.sin(ang)[..., None]



@njit(parallel=True, cache=True)
def lic(noise, U, cov, L):
    H, W = noise.shape; out = np.zeros((H, W), np.float32)
    for i in prange(H):
        for j in range(W):
            if not cov[i, j]: continue
            s = noise[i, j]; n = 1.0
            for sg in (1.0, -1.0):
                x, y = j + .5, i + .5; px, py = 0.0, 0.0
                for k in range(L):
                    a, b = int(y), int(x)
                    if a < 0 or b < 0 or a >= H or b >= W or not cov[a, b]: break
                    ux, uy = U[a, b, 0] * sg, U[a, b, 1] * sg; x += ux; y += uy; a, b = int(y), int(x)
                    if a < 0 or b < 0 or a >= H or b >= W: break
                    s += noise[a, b]; n += 1
            out[i, j] = s / n ** .5
    return out
