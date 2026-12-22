"""Step 24 (system Python), round 3. Single hairs as thin tapered strips of real geometry: eyelashes, brow edges, beard outline. Writes strands.npz, joined to the hair by 08.
Colour comes from the tint (vertex colour) on a grey strand patch of the hair texture."""
from texkit import *
from scipy.spatial import cKDTree
H3 = np.load(CACHE + "/head_r3.npz"); hv, ht = H3["co"].astype(float) * 1000, H3["tri"]; HN = vnormals(hv, ht); kd = cKDTree(hv); E = np.load(CACHE + "/eyes.npz"); rng = np.random.default_rng(3); lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); PATCH = (1064, 1584, 1236, 2040); GREY = lin(118 / 255.)          # x0, y0, x1, y1 of the strand patch in hair_base.png
tint = lambda L, a, b: lin(rgb(np.stack(np.broadcast_arrays(np.asarray(L, np.float32), np.float32(a), np.float32(b)), -1).reshape(1, -1, 3))[0] / 255) / GREY
OUT = dict(v=[], f=[], uv=[], n=[], c=[]); nv = 0
def strips(C, w, nrm, col, side=None, tip=.12, both=True):
    """C (n, m, 3) centre lines in mm, w (n,) root width in mm, nrm (n, 3) shading normal, col (n, 3) linear tint, side (n, 3) width direction; both faces are built, or only the one turned outwards"""
    global nv
    n, m = C.shape[:2]; t = np.linspace(0, 1, m); D = nz(np.gradient(C, axis=1)); side = nz(rng.standard_normal((n, 3))) if side is None else side; Sd = np.cross(D, np.cross(np.broadcast_to(side[:, None], D.shape), D)); Sd = nz(Sd); wd = w[:, None] * (1 - (1 - tip) * t ** 1.6); a, b = C - Sd * wd[..., None] / 2, C + Sd * wd[..., None] / 2; V = np.stack([a, b], 2).reshape(n, 2 * m, 3); N = np.broadcast_to(nrm[:, None], V.shape); u0 = PATCH[0] + 8 + (PATCH[2] - PATCH[0] - 16) * rng.random(n) * .9; U = np.stack([np.stack([u0, u0 + 12], 1)[:, None].repeat(m, 1).reshape(n, -1), np.repeat(PATCH[1] + 8 + (PATCH[3] - PATCH[1] - 16) * t, 2)[None].repeat(n, 0)], -1) / SZ; U[..., 1] = 1 - U[..., 1]
    f = np.array([x for s in range(m - 1) for x in ((2 * s, 2 * s + 1, 2 * s + 3), (2 * s, 2 * s + 3, 2 * s + 2))]); F = (f[None] + (np.arange(n) * 2 * m)[:, None, None]).reshape(-1, 3); k = n * 2 * m; Cc = np.repeat(col[:, None], 2 * m, 1)
    if not both:
        g = np.cross(D[:, m // 2], Sd[:, m // 2]); fl = np.repeat((g * nrm).sum(1) > 0, len(f)); F = np.where(fl[:, None], F[:, ::-1], F); OUT["v"].append(V.reshape(-1, 3)); OUT["n"].append(N.reshape(-1, 3)); OUT["uv"].append(U.reshape(-1, 2)); OUT["c"].append(Cc.reshape(-1, 3)); OUT["f"].append(F + nv); nv += k; return len(F)
    for F_ in (F, F[:, ::-1]): OUT["v"].append(V.reshape(-1, 3)); OUT["n"].append(N.reshape(-1, 3)); OUT["uv"].append(U.reshape(-1, 2)); OUT["c"].append(Cc.reshape(-1, 3)); OUT["f"].append(F_ + nv); nv += k
    return 2 * len(F)
# ---- lashes: upper row long and forward, clumped, longer towards the outer corner; lower row short and sparse
for s_ in "RL":
    ring, NU, ym, no = E[s_ + "_ring"], int(E[s_ + "_NU"]), E[s_ + "_ym"], E[s_ + "_nout"]; N = len(ring); sx = -1. if s_ == "R" else 1.
    for up, n in ((True, 104), (False, 40)):
        o = np.sort(rng.random(n)) if up else rng.random(n); o = .03 + .90 * (np.arange(n) + rng.random(n)) / n if up else .10 + .75 * o; o = o + .010 * np.sin(o * 2 * np.pi * 17)
        t = (o if s_ == "R" else 1 - o) * NU if up else NU + (1 - o if s_ == "R" else o) * (N - NU)          # o = 0 at the outer corner on both sides
        g = lambda a: np.stack([np.interp(t, np.arange(N + 1), np.r_[a[:, k], a[0, k]]) for k in range(a.shape[1])], 1); p, nn_ = g(ring), nz(g(no)); y = np.interp(t, np.arange(N + 1), np.r_[ym, ym[0]]); root = np.c_[p[:, 0], y - .05, p[:, 1]] + np.c_[nn_[:, 0], 0 * y, nn_[:, 1]] * rng.uniform(-.05, .35, n)[:, None]; m = 5; q = np.linspace(0, 1, m)[None, :, None]
        L = ((8.2 - 3.4 * o) if up else (3.1 - 1.0 * o)) * rng.uniform(.72, 1.1, n); cl = .16 * np.sin(o * 2 * np.pi * 13 + rng.normal(0, .5, n)); fan = sx * (.62 - 1.0 * o) + cl; d0 = nz(np.c_[fan * .7, -np.ones(n), nn_[:, 1] * (.10 if up else .55)]); d1 = nz(np.c_[fan, -np.full(n, .70 if up else .55), nn_[:, 1] * (.62 if up else .85) + rng.normal(0, .10, n)])
        C = root[:, None] + (d0[:, None] * (q - q ** 2 / 2) + d1[:, None] * q ** 2 / 2) * L[:, None, None] * 1.0
        k = strips(C, np.full(n, .13 if up else .07) * rng.uniform(.8, 1.2, n), np.tile([0, -.8, .6], (n, 1)), tint(rng.uniform(8, 13, n) + (0 if up else 8), 3.0, 3.0), side=np.tile([1., 0, .15], (n, 1))); print(s_, "upper" if up else "lower", n, "lashes", k, "tris, front y %.1f" % C[..., 1].min())
# ---- hairs that grow from the painted density maps of 23: roots on the skin, lifted off it, bending with the flow
KT = Kit(); MP = np.load(CACHE + "/strand_maps.npz"); AREA = (1 / np.maximum(np.linalg.det(KT.J @ np.swapaxes(KT.J, -1, -2)), 1e-4) ** .5 * KT.cov)
def grow(dens, F, n, seg, length, width, lift, bend, jitter, L, ab, tilt=.9, tip=.2, sink=.15):
    pr = (dens.astype(np.float64) * AREA).ravel(); i = rng.choice(pr.size, n, p=pr / pr.sum()); r, c = np.divmod(i, SZ); X, Nn = KT.P[r, c].astype(float), KT.N[r, c].astype(float); d3, j3 = kd.query(X); X = X + HN[j3] * np.clip(((hv[j3] - X) * HN[j3]).sum(1), -3, 3)[:, None]          # onto the present mesh
    f = F[r, c].astype(float); f = nz(f - (f * Nn).sum(1, keepdims=True) * Nn); b = np.cross(Nn, f); a = rng.normal(0, jitter, n); f = f * np.cos(a)[:, None] + b * np.sin(a)[:, None]; le = rng.uniform(*length, n); lf = rng.uniform(*lift, n); d0 = nz(f * np.cos(lf)[:, None] + Nn * np.sin(lf)[:, None]); d1 = nz(f * np.cos(lf * bend)[:, None] + Nn * np.sin(lf * bend)[:, None] + np.cross(Nn, f) * rng.normal(0, .22, n)[:, None]); q = np.linspace(0, 1, seg + 1)[None, :, None]
    C = X[:, None] - Nn[:, None] * sink + (d0[:, None] * (q - q ** 2 / 2) + d1[:, None] * q ** 2 / 2) * le[:, None, None]; an = rng.uniform(-tilt, tilt, n); side = np.cross(Nn, f) * np.cos(an)[:, None] + Nn * np.sin(an)[:, None]; k = strips(C, rng.uniform(*width, n), Nn, tint(rng.uniform(*L, n), *ab), side=side, tip=tip, both=False); return n, "hairs", k, "tris"
print("brows", *grow((MP["brow"] / 255.) ** 1.3, MP["brow_dir"], 640, 3, (5, 9.5), (.10, .17), (.12, .42), .35, .22, (15, 32), (5.5, 7.5)))
bd = MP["beard"] / 255.; edge_ = .55 + .45 * np.abs(KT.N[..., 0]) + .5 * (KT.N[..., 2] < -.2); print("beard", *grow(bd ** 1.4 * edge_ * (KT.z < 1845), MP["beard_dir"], 2100, 3, (3.2, 6.8), (.12, .19), (.35, 1.0), .45, .5, (11, 32), (5.0, 7.0), tip=.25)); print("temples", *grow(MP["temple"] / 255., MP["temple_dir"], 330, 3, (9, 18), (.13, .20), (.10, .40), .5, .30, (13, 30), (5.0, 6.5), tip=.25))
# ---- loose hairs of the head (centre lines from 07)
HLN = np.load(CACHE + "/hair_lines.npz")
for i in range(len([k for k in HLN.files if k.startswith("M")])):
    M, L = HLN["M%d" % i] * 1000, HLN["L%d" % i]; k = strips(M, HLN["w%d" % i] * 1000, HLN["N%d" % i], tint(L, 4.5 + .10 * L, 5.0 + .22 * L), side=HLN["side%d" % i], tip=.25, both=False); print("head hairs", len(M), k, "tris")
np.savez(CACHE + "/strands.npz", patch=np.array(PATCH), **{k: (np.concatenate(v) / (1000 if k == "v" else 1)).astype(np.int32 if k == "f" else np.float32) for k, v in OUT.items()}); print("strands", nv, "verts", sum(len(f) for f in OUT["f"]), "tris")
