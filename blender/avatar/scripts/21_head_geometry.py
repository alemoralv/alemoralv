"""Step 21 (system Python), round 3. Real eyes instead of painted ones: the skin inside each eye opening is cut out, the lids are rebuilt as clean rings with a rounded edge,
and a separate eye surface (globe with a corneal bulge) sits behind them on its own texture tile. All sizes in mm, front view = (x, z), y towards the back.
Reads head_r2.npz, writes head_r3.npz (mesh) and eyes.npz (lid lines and frames, used by 22 to 25)."""
from avlib import *
import numpy as np, cv2
from scipy.ndimage import gaussian_filter, gaussian_filter1d, distance_transform_edt, binary_erosion, label
from scipy.spatial import Delaunay, cKDTree
D = np.load(CACHE + "/head_r2.npz"); co = D["co"].astype(float) * 1000; tri = D["tri"].astype(int); uv = D["uv"].astype(float); W = D["W"]
HL = np.load(CACHE + "/head_layers.npz"); NP = np.load(CACHE + "/photo_layers.npz")["npos"]; em = gaussian_filter(HL["eyem"] / 255., 1.5)
m_ = em > .5; ed_ = m_ & ~binary_erosion(m_); lb, nl = label(m_); big_ = np.argsort(np.bincount(lb.ravel())[1:])[-2:] + 1; cs = [np.argwhere(ed_ & (lb == k)) for k in big_]          # border texels (row, column) of the two openings
S = 12; X0, Z0, WI, HI = -80, 1890, 150 * S, 100 * S                                             # front height field, 12 px per mm
fp = lambda q: np.stack([(q[..., 0] - X0) * S, (Z0 - q[..., 1]) * S], -1)
def field(co, tri): P = fp(co[:, [0, 2]])[tri.ravel()]; T = np.arange(len(P)).reshape(-1, 3); zb, tid, ba = raster(P, co[tri.ravel(), 1], T, WI, HI); return np.where(tid >= 0, zb, np.nan), interp(uv.reshape(-1, 2), T, tid, ba), tid
H0, UVF, tid = field(co, tri); ok = np.isfinite(H0); Hf = H0[tuple(distance_transform_edt(~ok, return_distances=False, return_indices=True))]
H1 = gaussian_filter(Hf, .9 * S); H2 = gaussian_filter(Hf, 2.6 * S)
smp = lambda F, q: cv2.remap(F.astype(np.float32), (fp(q)[..., 0] - .5).astype(np.float32).reshape(-1, 1), (fp(q)[..., 1] - .5).astype(np.float32).reshape(-1, 1), cv2.INTER_LINEAR).reshape(q.shape[:-1] + F.shape[2:]).astype(float)
# softer creases under the eyes: old vertices there move halfway to the smooth surface
PUP = dict(R=(-41.5, 1844.3), L=(23.8, 1846.1)); LOWER_LID = dict(R=.9, L=.6); IRIS = 5.85; TILE = dict(R=(174, 174), L=(173, 1873)); PXE = 10.0
fr = co[:, 1] < -70; new = co.copy()
for s_ in "RL":
    px, pz = PUP[s_]; dx, dz = co[:, 0] - px, co[:, 2] - pz; k = smoothstep(21, 15, np.abs(dx)) * smoothstep(-21, -17, dz) * smoothstep(-5, -8, dz) * fr; vis = np.abs(co[:, 1] - smp(Hf, co[:, [0, 2]])) < .8; new[:, 1] += .62 * k * vis * (smp(H2, co[:, [0, 2]]) - co[:, 1])
co = new; H0, _, _ = field(co, tri); Hf = np.where(np.isfinite(H0), H0, Hf); H1 = gaussian_filter(Hf, .9 * S)
addV, addT, addUV, addSrc, kill = [], [], [], [], np.zeros(len(tri), bool); base = len(co); out = {}
def emit(V, uvv): global base; b = base; addV.append(V); addUV.append(uvv); base += len(V); return b
VUV = {}                                                                     # uv of every new vertex (index -> uv)
for c in cs:
    q = NP[c[:, 0], c[:, 1]][:, [0, 2]].astype(float); s_ = "L" if q[:, 0].mean() > 0 else "R"; pu = np.array(PUP[s_]); a, b = q[q[:, 0].argmin()], q[q[:, 0].argmax()]; mid = lambda x: a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])
    NU, NL = 44, 36; lids = []
    for up, n in ((1, NU), (0, NL)):
        m = (q[:, 1] > mid(q[:, 0])) == bool(up); o = np.argsort(q[m, 0]); xs, zs = q[m][o].T; t = np.linspace(0, np.pi, 200); xg = (a[0] + b[0]) / 2 - (b[0] - a[0]) / 2 * np.cos(t); zz = np.interp(xg, np.r_[a[0], xs, b[0]], np.r_[a[1], zs, b[1]]); dv = zz - mid(xg); dv = np.r_[-dv[60:0:-1], dv, -dv[-2:-62:-1]]; dv = gaussian_filter1d(dv, 9)[60:260] * np.sin(t) ** .06; dv[[0, -1]] = 0
        if up: dv -= LOWER_LID[s_] * np.sin(t) ** .8
        g = np.linspace(0, 199, n + 1); xi, zi = np.interp(g, np.arange(200), xg), np.interp(g, np.arange(200), mid(xg) + dv); lids.append(np.stack([xi, zi], 1))
    ring = np.concatenate([lids[0], lids[1][-2:0:-1]]); N = len(ring); isup = np.zeros(N); isup[:NU + 1] = np.sin(np.linspace(0, np.pi, NU + 1)); islo = np.zeros(N); islo[NU:] = np.sin(np.linspace(0, np.pi, NL + 1))[:N - NU]      # clockwise seen from the front, starts at the image-left corner
    tan = nz(np.roll(ring, -1, 0) - np.roll(ring, 1, 0)); nout = np.stack([-tan[:, 1], tan[:, 0]], 1); nout *= np.sign((nout * (ring - ring.mean(0))).sum(1, keepdims=True)); nout[0] = [-1, 0]; nout[NU] = [1, 0]
    nout = nz(gaussian_filter1d(nout, 1.3, axis=0, mode="wrap")); corner = np.exp(-(np.minimum(np.linalg.norm(ring - ring[0], axis=1), np.linalg.norm(ring - ring[NU], axis=1)) / 3.2) ** 2); half = np.array([np.linalg.norm((lids[1] if i <= NU else lids[0]) - ring[i], axis=1).min() for i in range(N)])
    # globe: radius 12.3, continued as a cone outside 9 mm, a flat corneal bulge on top; near each corner it runs smoothly (in x only) to the depth of the old corner
    R_ = 12.3; sph = lambda r: np.where(r < 9, R_ - np.sqrt(np.maximum(R_ * R_ - np.minimum(r, 9) ** 2, 0)), R_ - np.sqrt(R_ * R_ - 81) + (r - 9) * .55); bulge = lambda r: -.75 * np.clip(1 - (r / 6.1) ** 2, 0, None) ** 1.3
    yo = smp(H1, ring + nout * .6); yo = gaussian_filter1d(yo, 2.0, mode="wrap"); cen = yo[np.r_[int(NU * .35):int(NU * .65), NU + int(NL * .35):NU + int(NL * .65)]].mean(); y0 = cen + 1.35                 # apex of the globe without the bulge
    dc = [yo[i] + .7 - y0 - sph(np.linalg.norm(ring[i] - pu)) for i in (0, NU)]; xc = [ring[0, 0], ring[NU, 0]]
    def globe(p): d = np.linalg.norm(p - pu, axis=-1); X = p[..., 0]; return y0 + sph(d) + dc[0] * smoothstep(pu[0] - 5, xc[0], np.maximum(X, xc[0])) + dc[1] * smoothstep(pu[0] + 5, xc[1], np.minimum(X, xc[1]))
    ye = globe(ring); th = .45 + 1.25 * isup + .75 * islo; ym = ye - th
    # eye surface: rings from the pupil to 0.9 mm behind the lid edge
    ce = np.r_[0, .16, .32, .46, .58, .70, .81, .91, 1.0]; E, Eu = [], []; edge = ring + nout * (.9 * (1 - .7 * corner))[:, None]
    for r in ce[1:]: p = pu + (edge - pu) * r; E.append(np.c_[p[:, 0], globe(p) + bulge(np.linalg.norm(p - pu, axis=1)) + .3 * r ** 8, p[:, 1]])
    E = np.concatenate([[[pu[0], y0 + bulge(0.), pu[1]]]] + E); tile = np.array(TILE[s_], float); eu = np.stack([(tile[0] + (E[:, 0] - pu[0]) * PXE) / 2048, 1 - (tile[1] - (E[:, 2] - pu[1]) * PXE) / 2048], 1); b0 = emit(E, eu); f = [(b0, b0 + 1 + (i + 1) % N, b0 + 1 + i) for i in range(N)]
    for k in range(len(ce) - 2):
        u, v = b0 + 1 + k * N, b0 + 1 + (k + 1) * N; f += [t_ for i in range(N) for t_ in ((u + i, u + (i + 1) % N, v + (i + 1) % N), (u + i, v + (i + 1) % N, v + i))]
    eyeT = np.array(f)
    # lid: back edge, front edge, then rings over the skin that run into the old surface
    skin_uv = lambda p: smp(UVF, p)
    rows = [(ring - nout * (.12 * isup + .50 * islo)[:, None], ye + .30 - .25 * islo), (ring, ym), ]; OFF = (.35, .9, 1.7, 2.8, 4.2, 5.8)
    for s in OFF:
        p = ring + nout * s; lid = globe(p) - th - .18 * smoothstep(0, .9, s); w = smoothstep(.4, 5.2 - 1.2 * isup, np.full(N, s)); rows.append((p, lid * (1 - w) + smp(H1, p) * w))
    uvr = [skin_uv(ring - nout * np.minimum(1.0, .3 * half)[:, None])] + [skin_uv(r[0]) for r in rows[1:]]; V = np.concatenate([np.c_[r[0][:, 0], r[1], r[0][:, 1]] for r in rows]); b1 = emit(V, np.concatenate(uvr)); f = []
    for k in range(len(rows) - 1):
        u, v = b1 + k * N, b1 + (k + 1) * N; f += [t_ for i in range(N) for t_ in ((u + i, u + (i + 1) % N, v + (i + 1) % N), (u + i, v + (i + 1) % N, v + i))]
    lidT = np.array(f)
    # remove the old skin under the rings and stitch the gap in the front view
    last = ring + nout * OFF[-1]; poly = (last * 1000).astype(np.float32).reshape(-1, 1, 2); big = ((last + nout * .7) * 1000).astype(np.float32).reshape(-1, 1, 2); near = np.where((co[:, 1] < -60) & (np.abs(co[:, 0] - pu[0]) < 32) & (np.abs(co[:, 2] - pu[1]) < 28))[0]; ins = np.zeros(len(co), bool)
    for i in near: ins[i] = cv2.pointPolygonTest(big, (float(co[i, 0] * 1000), float(co[i, 2] * 1000)), False) >= 0
    k_ = ins[tri].any(1); sel = np.where(k_)[0]
    ed = {}
    for t in sel:
        for e in ((tri[t, 0], tri[t, 1]), (tri[t, 1], tri[t, 2]), (tri[t, 2], tri[t, 0])): ed[e] = t
    bd = {e[0]: e[1] for e in ed if (e[1], e[0]) not in ed}; st = next(iter(bd)); loop = [st]
    while bd[loop[-1]] != st: loop.append(bd[loop[-1]])
    assert len(loop) == len(bd), (len(loop), len(bd)); kill |= k_; bv = np.array(loop); uvb = {}
    for t in sel:
        for j in range(3): uvb.setdefault(int(tri[t, j]), uv[t, j])
    fn_ = b1 + (len(rows) - 1) * N; idx = np.r_[bv, np.arange(fn_, fn_ + N)]; P2 = np.r_[co[bv][:, [0, 2]], last]; de = Delaunay(P2); outer = (co[bv][:, [0, 2]] * 1000).astype(np.float32).reshape(-1, 1, 2); f = []
    for t in de.simplices:
        g = P2[t].mean(0); x_ = (float(g[0] * 1000), float(g[1] * 1000))
        if cv2.pointPolygonTest(outer, x_, False) > 0 and cv2.pointPolygonTest(poly, x_, False) < 0 and not (t >= len(bv)).all(): f.append(idx[t])
    gapT = np.array(f); VUV.update({int(k): v for k, v in uvb.items()}); addT += [eyeT, lidT, gapT]
    out.update({s_ + "_ring": ring, s_ + "_ym": ym, s_ + "_ye": ye, s_ + "_nout": nout, s_ + "_y0": y0, s_ + "_pup": pu, s_ + "_NU": NU, s_ + "_tile": tile}); print(s_, "opening %.1f x %.1f mm" % (np.ptp(ring[:, 0]), np.ptp(ring[:, 1])), "apex y %.1f lid %.1f..%.1f" % (y0 - .75, ym.min(), ym.max()), "loop", len(loop), "tris", len(eyeT), len(lidT), len(gapT))
V = np.concatenate([co] + addV); CX = -8.6
# nose: bridge filled by 1 mm, tip 5 % slimmer (wings stay), shallow nostrils
vn_ = vnormals(V, np.r_[tri[~kill], np.concatenate(addT)]); v0 = V.copy(); r_ = np.abs(V[:, 0] - CX); fr_ = V[:, 1] < -96
V[:, 1] -= 1.0 * smoothstep(1824, 1831, V[:, 2]) * smoothstep(1861, 1852, V[:, 2]) * smoothstep(9.5, 3, r_) * fr_
w_ = smoothstep(-116, -126, V[:, 1]) * smoothstep(1792, 1797, V[:, 2]) * smoothstep(1828, 1820, V[:, 2]); V[:, 0] = CX + (V[:, 0] - CX) * (1 - .05 * w_)
for sx in (-1, 1):
    d_ = V[:, :2] - np.array([CX + sx * 10.9, -119.0]); a_ = np.radians(28) * sx; al, ac = d_[:, 0] * np.sin(a_) + d_[:, 1] * np.cos(a_), d_[:, 0] * np.cos(a_) - d_[:, 1] * np.sin(a_); V[:, 2] += 3.0 * np.exp(-((al / 5.2) ** 2 + (ac / 3.2) ** 2)) * smoothstep(-.15, -.5, vn_[:, 2]) * (V[:, 2] > 1791) * (V[:, 2] < 1806)
print("nose moved up to %.1f mm" % np.linalg.norm(V - v0, axis=1).max()); au = np.concatenate(addUV); T = np.concatenate(addT); n0 = len(co)
P = V[T]; sgn = []; o_ = 0
for t in addT:                                                                 # one winding per strip (majority faces the front), never per triangle
    p = P[o_:o_ + len(t)]; q2 = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])[:, 1]; v = q2.sum() > 0
    if v: T[o_:o_ + len(t)] = T[o_:o_ + len(t)][:, ::-1]
    sgn.append(float(((q2 > 0) != v).mean())); o_ += len(t)
print("share of faces turned away from the front per strip", np.round(sgn, 3))
Tu = np.array([[au[i - n0] if i >= n0 else VUV[int(i)] for i in t] for t in T]); kd = cKDTree(D["co"] * 1000); Wn = np.r_[W, W[kd.query(V[n0:])[1]]]
keep = ~kill; FT = np.r_[tri[keep], T]; FU = np.r_[uv[keep], Tu]; used = np.unique(FT); rm = -np.ones(len(V), int); rm[used] = np.arange(len(used))
np.savez(CACHE + "/head_r3.npz", co=(V[used] / 1000).astype(np.float32), tri=rm[FT], uv=FU.astype(np.float32), W=Wn[used].astype(np.float32), names=D["names"], eye=np.isin(np.arange(len(FT)), np.arange(len(FT) - len(T), len(FT)))); np.savez(CACHE + "/eyes.npz", IRIS=IRIS, PXE=PXE, **out)
print("head", len(used), "verts", len(FT), "tris (was", len(tri), ")")
