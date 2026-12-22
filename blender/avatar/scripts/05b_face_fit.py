"""Step 05b (system Python). Fit the head to the real photos: solve one camera per photo together with a smooth 3D correction (kernel ridge field) that brings the
landmarks and the jaw outline of the model onto the photos. Writes face_fit.npz: cameras, control nodes and coefficients of the field (metres)."""
import numpy as np, cv2, sys
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Ro
from avlib import *
from facelm import *
hs = np.load(CACHE + "/headskin.npz"); co = hs["co"].astype(float) * 1000; pv = hs["pv"]
def surf(x, z):                                     # front-most surface point at x, z
    P = co[pv]; a, b, c = P[:, 0][:, [0, 2]], P[:, 1][:, [0, 2]], P[:, 2][:, [0, 2]]; p = np.array([x, z]); v0, v1, v2 = b - a, c - a, p - a; d = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / d; v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / d; ok = (u >= -1e-3) & (v >= -1e-3) & (u + v <= 1.001); y = P[:, 0, 1] + u * (P[:, 1, 1] - P[:, 0, 1]) + v * (P[:, 2, 1] - P[:, 0, 1]); return np.array([x, y[ok].min(), z])
X0 = {k: surf(*v) for k, v in MODEL.items()}
# chin and ears: extremes of the mesh
ear = np.abs(co[:, 0] + 8.6) > 74; R_, L_ = ear & (co[:, 0] < 0), ear & (co[:, 0] > 0)
for k, m, s in (("earbR", R_, 1), ("earbL", L_, 1), ("eartR", R_, -1), ("eartL", L_, -1)):
    q = co[m & (np.abs(co[:, 2] - 1820) < 34) & (co[:, 1] > (6 if s < 0 else -20)) & (co[:, 1] < 28)]; X0[k] = q[np.argmin(s * q[:, 2])]
q = co[(np.abs(co[:, 0] + 8.6) < 12) & (co[:, 1] < -60) & (co[:, 2] < 1760)]; nv = vnormals(co, pv); mc = (np.abs(co[:, 0] + 8.6) < 14) & (co[:, 1] < -60) & (co[:, 2] < 1750) & (co[:, 2] > 1700); X0["chin"] = co[mc][np.argmin(np.abs(nv[mc][:, 2] + .82))]
print({k: v.round(1).tolist() for k, v in X0.items() if k[:3] in ("ear", "chi", "tip")})
C0 = np.array([-8.6, -60., 1815.])
def cam(p, v):     # p: rotvec(3), image place of the head centre px(2), log scale, log distance
    return Ro.from_rotvec(p[:3]).as_matrix(), p[3:5], np.exp(p[5]), DIST[v][0] * np.exp(p[6]), np.array(PP[v])
BASE = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)     # model axes -> camera axes (x right, y down, z away)
def proj(X, c):
    R, t, s, D, pp = c; q = (X - C0) @ BASE.T @ R.T; w = D / (D + q[:, 2:3]); return pp + (s * q[:, :2] + t - pp) * w
def dproj(X, c):   # 2x3 Jacobian
    R, t, s, D, pp = c; A = R @ BASE; q = (X - C0) @ A.T; w = D / (D + q[:, 2]); h = s * q[:, :2] + t - pp; J = np.zeros((len(X), 2, 3))
    for i in (0, 1): J[:, i] = s * w[:, None] * A[i] - (h[:, i] * w * w / D)[:, None] * A[2]
    return J
def eye(c): R, t, s, D, pp = c; return C0 - (R @ BASE).T @ np.array([(t - pp)[0] / s, (t - pp)[1] / s, D])
def gaze(k, X, c):                                  # he looks into the lens: the pupil turns with the eyeball (12 mm radius)
    if k[:3] != "pup": return X
    d = nz(eye(c) - X); return X + 12 * (d - np.array([0, -1., 0]))
PA = PH; PH = {v: {k: q for k, q in d.items() if k not in SURF_ONLY} for v, d in PH.items()}; views = "abcdeg"; pdpx = dict(a=95.9, b=129.6, c=295, d=308, e=310, g=49.)
def fitcam(v, Xc, extra, p0, soft=8.):
    ks = [k for k in PH[v] if k in Xc]; X = np.array([Xc[k] for k in ks]); Y = np.array([PH[v][k] for k in ks]); w = np.array([WL.get(k, 1.) * WX.get((v, k), 1.) for k in ks]); sd = DIST[v][1]
    def f(p):
        c = cam(p, v); r = (proj(np.array([gaze(k, x, c) for k, x in zip(ks, X)]), c) - Y) * w[:, None] / pdpx[v] * 66; r = [np.arctan(r / soft).ravel() * soft]
        if extra is not None: E, Q, N = extra; r.append((((proj(E, c) - Q) * N).sum(1)) / pdpx[v] * 66 * .5)
        r.append([p[6] / sd * 1.5]); return np.concatenate(r)
    return least_squares(f, p0, x_scale="jac", max_nfev=300).x
def init(v):
    yaw = dict(a=0, b=0, c=0, d=0, e=-.6, g=-1.57)[v]; Y = np.array(list(PH[v].values())); X = np.array([X0[k] for k in PH[v]]); s = pdpx[v] / 66; best = None
    for ya in (yaw - .4, yaw - .2, yaw, yaw + .2, yaw + .4):
        for pi in (-.3, 0, .3):
            r = (Ro.from_euler("x", pi) * Ro.from_euler("y", ya)).as_rotvec(); p = np.r_[r, 0, 0, np.log(s), 0]; p[3:5] = Y.mean(0) - proj(X, cam(p, v)).mean(0); p = fitcam(v, X0, None, p, 200.); p = fitcam(v, X0, None, p); e = np.abs(proj(X, cam(p, v)) - Y).mean()
            if best is None or e < best[0]: best = (e, p)
    return best[1]
cams = {v: init(v) for v in views}
def rep(tag, Xc):
    for v in views:
        ks = list(PH[v]); cc = cam(cams[v], v); e = (proj(np.array([gaze(k, Xc[k], cc) for k in ks]), cc) - np.array([PH[v][k] for k in ks])) / pdpx[v] * 66; R, t, s, D, _ = cam(cams[v], v); eu = Ro.from_matrix(R).as_euler("yxz", degrees=True)
        print(tag, v, "yaw/pitch/roll", eu.round(1), "px/mm %.2f D %.0f" % (s, D), "mm rms %.2f" % np.sqrt((e ** 2).sum(1).mean()), {k: e[i].round(1).tolist() for i, k in enumerate(ks) if np.hypot(*e[i]) > 2.5})
rep("start", X0); cams0 = {v: cams[v].copy() for v in views}
# ---- field: d(x) = sum_j K(x, n_j) c_j, two widths
jawreg = (co[:, 2] < 1812) & (co[:, 2] > 1700) & (co[:, 1] < -2) & (np.abs(co[:, 0] + 8.6) < 73)
def K(A, B): d2 = ((A[:, None] - B[None]) ** 2).sum(-1); return .65 * np.exp(-d2 / 2 / 17 ** 2) + .35 * np.exp(-d2 / 2 / 45 ** 2) + .5 * np.exp(-d2 / 2 / 130 ** 2)
MIR = np.array([-1., 1, 1]); CX = -8.6
def field(X, nodes, coef):                          # depth change is kept left-right symmetric: single photos cannot tell the two sides apart in depth
    f = lambda Q: np.concatenate([K(b, nodes) @ coef for b in np.array_split(Q, max(1, len(Q) // 500))]); d = f(X); m = f((X - [CX, 0, 0]) * MIR + [CX, 0, 0]); d[:, 1] = .5 * (d[:, 1] + m[:, 1]); d[:, 0] = .85 * d[:, 0] - .15 * m[:, 0]; d[:, 2] = .85 * d[:, 2] + .15 * m[:, 2]; return d
def contour(v, Y3, N3):
    c = cam(cams[v], v); Q = np.array(CONT[v]); T = np.gradient(Q, axis=0); N = np.stack([T[:, 1], -T[:, 0]], 1); N /= np.linalg.norm(N, axis=1, keepdims=True); s = c[2]; vd = nz(Y3 - eye(c)); fac = np.abs((N3 * vd).sum(1)); reg = jawreg
    ii = np.where(reg & (fac < .22))[0]; q = proj(Y3[ii], c); ctr = q.mean(0); N *= np.sign(((Q - ctr) * N).sum(1))[:, None]; o = []
    for m in range(len(Q)):
        r = q - Q[m]; tn = np.abs((r * [-N[m, 1], N[m, 0]]).sum(1)); nn = (r * N[m]).sum(1); near = tn < 1.6 * s; near = near if near.any() else tn < 5 * s
        if not near.any(): continue
        j = np.where(near)[0][np.argmax(nn[near])]
        if np.abs(nn[j]) < 14 * s: o.append((ii[j], m))
    o = np.array(o, int).reshape(-1, 2); return o[:, 0], Q[o[:, 1]], N[o[:, 1]]
AN = np.array([1., .45, 1.]); nodesX, coef = None, None; Y3 = co.copy(); pins = np.array([[x, y, z] for x in (-75, -45, -8.6, 28, 58) for y in (-90, -50, -10, 30) for z in (1690., 1670.)] + [[x, y, 1935.] for x in (-60, -8.6, 43) for y in (-60, -20)] + [[-8.6 + s * 90, 15., z] for s in (-1, 1) for z in (1800., 1840., 1880.)])
ks = list(X0); lamb = float(sys.argv[1]) if len(sys.argv) > 1 else .02
for it in range(9):
    N3 = vnormals(Y3, pv); ex = {v: contour(v, Y3, N3) for v in CONT}; Xc = {k: X0[k] + field(X0[k][None], nodesX, coef)[0] if coef is not None else X0[k] for k in ks}
    for v in views: E = ex.get(v); cams[v] = fitcam(v, Xc, None if E is None or it == 0 else (Y3[E[0]], E[1], E[2]), cams[v])
    # linear system for the field around the undeformed points
    src, J, e = [], [], []
    for v in views:
        c = cam(cams[v], v); n = 66 / pdpx[v]
        for k in PH[v]:
            j = dproj(Xc[k][None], c)[0] * n; r = (np.array(PH[v][k]) - proj(gaze(k, Xc[k], c)[None], c)[0]) * n; w = WL.get(k, 1.) * WX.get((v, k), 1.) * WV[v] / max(1, np.hypot(*r) / 5); d = Xc[k] - X0[k]; src += [X0[k]] * 2; J += list(j * w); e += list((r + j @ d) * w)
        if v in ex:
            I, Q, N = ex[v]; jj = dproj(Y3[I], c) * n; q = proj(Y3[I], c)
            for m, i in enumerate(I): g_ = N[m] @ jj[m]; w = .8 * WV[v]; src.append(co[i]); J.append(g_ * w); e.append((((Q[m] - q[m]) @ N[m]) * n + g_ @ (Y3[i] - co[i])) * w)
    for p in pins:
        for a_ in range(3): src.append(p); J.append(np.eye(3)[a_] * 1.); e.append(0.)
    src, J, e = np.array(src), np.array(J), np.array(e); Kss = K(src, src); A = Kss * ((J * AN) @ J.T); al = np.linalg.solve(A + lamb * np.eye(len(A)), e); nodesX, coef = src, J * AN * al[:, None]; Y3 = co + field(co, nodesX, coef)
Xc = {k: X0[k] + field(X0[k][None], nodesX, coef)[0] for k in ks}; rep("fit", Xc); d = Y3 - co; print("displacement mm: median %.2f p95 %.2f max %.2f" % tuple(np.percentile(np.linalg.norm(d, axis=1), [50, 95, 100]))); print({k: (Xc[k] - X0[k]).round(1).tolist() for k in ks})
newV = np.array(Y3, float)              # relaxed lids: the opening is about 13 % lower than on the generated head (measured on ref_a)
for k_ in ("pupR", "pupL"): c_ = Xc[k_]; dx_, dz_ = newV[:, 0] - c_[0], newV[:, 2] - c_[2]; rr_ = np.hypot(dx_ / 1.7, dz_); w_ = np.clip((16 - rr_) / 9, 0, 1); w_ = w_ * w_ * (3 - 2 * w_) * (newV[:, 1] < -60); newV[:, 2] -= .14 * dz_ * w_
# local trim read on the registered renders (the nose wings stay as fitted, 0.70 PD on the mean of ref_a-d): the fold that made the mouth line run 6 mm past its corners is smoothed away
S_ = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1)); dx_ = newV[:, 0] - Xc["subn"][0]; w_ = S_(1791, 1798, newV[:, 2]) * S_(1826, 1814, newV[:, 2]) * S_(-88, -98, newV[:, 1]) * S_(30, 22, np.abs(dx_))
pv_ = np.load(CACHE + "/headskin.npz")["pv"]; E_ = np.concatenate([pv_[:, [0, 1]], pv_[:, [1, 2]], pv_[:, [2, 0]]]); wm = 0
for k_, sg_ in (("mouR", -1), ("mouL", 1)): c_ = Xc[k_]; u_ = (newV[:, 0] - c_[0]) * sg_; wm = wm + S_(-.5, 3, u_) * S_(14, 8, u_) * S_(11, 6, np.abs(newV[:, 2] - c_[2] - .15 * u_)) * (newV[:, 1] < -55)
for _ in range(25): sm_, ct_ = np.zeros_like(newV), np.zeros(len(newV)); np.add.at(sm_, E_[:, 0], newV[E_[:, 1]]); np.add.at(ct_, E_[:, 0], 1); np.add.at(sm_, E_[:, 1], newV[E_[:, 0]]); np.add.at(ct_, E_[:, 1], 1); newV += (sm_ / np.maximum(ct_, 1)[:, None] - newV) * (.6 * wm)[:, None]
# squarer beard corners (0.9 mm a side; ref_b and ref_c show 5-9 % more width there, ref_a 1 % less) and the viewer-right ear lobe 1.2 mm higher (mean of ref_a-d)
dc_ = newV[:, 0] - Xc["chin"][0]; newV[:, 0] += .9 * np.sign(dc_) * S_(14, 28, np.abs(dc_)) * S_(1704, 1716, newV[:, 2]) * S_(1752, 1733, newV[:, 2]) * S_(-35, -60, newV[:, 1])
newV[:, 2] += 1.2 * S_(58, 64, newV[:, 0]) * S_(1814, 1796, newV[:, 2]) * S_(1770, 1782, newV[:, 2]) * S_(-30, -20, newV[:, 1])
np.savez(CACHE + "/face_fit.npz", nodes=nodesX, coef=coef, C0=C0, dist=np.array([DIST[v][0] for v in views], float), cams=np.array([cams[v] for v in views]), cams0=np.array([cams0[v] for v in views]), views=np.array(list(views)), X0=np.array([X0[k] for k in ks]), X1=np.array([Xc[k] for k in ks]), names=np.array(ks), new=newV)
