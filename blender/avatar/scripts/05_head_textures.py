"""Step 05 (system Python). Build the head-skin textures by projecting the reference images onto the new UVs.

Layers: portrait (face, beard), no-glasses front (brows, eyes, bridge), left/right profile (cheeks, ears, sides),
old Meshy texture (fallback, collar fabric). Every layer = camera + thin-plate residual warp so landmarks land exactly.
Output: work/cache/head0_*.png and head_layers.npz; step 05b finishes them (colour, eyes, brows, beard band, roots) and writes head_*.png
"""
import sys
import numpy as np, cv2
from PIL import Image
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates, distance_transform_edt, binary_erosion, binary_dilation
from scipy.spatial import cKDTree
from avlib import *

SZ = 2048
SKIN_A, SKIN_B, OLD_NORMAL = 0.82, 0.86, 0.45
hs = np.load(CACHE + "/headskin.npz"); sp = np.load(CACHE + "/shape.npz"); shl = np.load(CACHE + "/shell.npz")
co = hs["co"].astype(float); pv = hs["pv"]; TL = np.arange(pv.size).reshape(-1, 3); X = co[pv.ravel()]
V0, Vn = sp["V0"], shl["V"]                       # original material points and their final position
P = np.stack([hs["uv"][:, 0] * SZ, (1 - hs["uv"][:, 1]) * SZ], 1)
_, tid, ba = raster(P, np.zeros(len(P)), TL, SZ, SZ)
cov = tid >= 0
pos = interp(X, TL, tid, ba).astype(float); vn = vnormals(co, pv)[pv.ravel()]; nor = interp(vn, TL, tid, ba).astype(float); nor /= np.maximum(np.linalg.norm(nor, axis=2, keepdims=True), 1e-9)
Q, NQ = pos[cov], nor[cov]
load = lambda p: np.asarray(Image.open(p).convert("RGB")).astype(np.float32)
def put(v, fill=0):
    o = np.full((SZ, SZ) + v.shape[1:], fill, np.float32); o[cov] = v; return o
def blur(a, m, s):   # normalised blur inside a mask
    w = gaussian_filter(m.astype(np.float32), s); w = np.maximum(w, 1e-4)
    if a.ndim == 3: return np.stack([gaussian_filter(a[..., k] * m, s) for k in range(a.shape[2])], -1) / w[..., None]
    return gaussian_filter(a * m, s) / w
def sample(im, xy): return np.stack([map_coordinates(im[..., k], [xy[:, 1] - .5, xy[:, 0] - .5], order=3, mode="nearest") for k in range(3)], 1).clip(0, 255)

# ---- cameras
def cam(params, X, D, axis_y):
    f, cx, cy, yaw, pit, rol = params
    O = np.array([-0.0045, -0.09, 1.845]); Y = X - O
    c, s = np.cos(yaw), np.sin(yaw); Y = Y @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]]).T
    c, s = np.cos(pit), np.sin(pit); Y = Y @ np.array([[1., 0, 0], [0, c, -s], [0, s, c]]).T
    h = (axis_y - cy) / f; k = f * D / (D + Y[:, 1]); u = Y[:, 0] * k; v = -(Y[:, 2] + h) * k + h * f
    c, s = np.cos(rol), np.sin(rol); return np.stack([cx + c * u - s * v, cy + s * u + c * v], 1), Y[:, 1]
CP = dict(D=1.7, axis_y=1168.0); CN = dict(D=6.0, axis_y=1920.0)
kd0 = cKDTree(V0)
def zpick(view):
    if view == "front": A = np.stack([(V0[:, 0] + .0045) / PX + 800, (1.85 - V0[:, 2]) / PX + 800], 1); Z = V0[:, 1]
    else: A = np.stack([(V0[:, 1] + .02) / PX + 800, (1.85 - V0[:, 2]) / PX + 800], 1); Z = -V0[:, 0]
    return raster(A, Z, sp["T"], 1600, 1600)
_, tf, bf = zpick("front"); _, tl_, bl = zpick("left")
def track(px, t, b): x, y = int(px[0]), int(px[1]); return (Vn[sp["T"][t[y, x]]] * b[y, x][:, None]).sum(0)
F3 = np.array([track(p, tf, bf) for p in sp["front_px"]]); names = list(sp["front_names"])
def tps(src, dst, sm): return RBFInterpolator(src, dst - src, kernel="thin_plate_spline", smoothing=sm)
class Front:
    def __init__(s, q, C, tgt, extra3=None, extrap=None, sm=2.0):
        s.q, s.C = q, C; a = cam(q, F3, **C)[0]; b = tgt
        if extra3 is not None: a = np.concatenate([a, cam(q, extra3, **C)[0]]); b = np.concatenate([b, extrap])
        s.w = tps(a, b, sm); s.rng = (a.min(0) - 60, a.max(0) + 60); s.res = np.abs(b - a).mean()
    def __call__(s, X):
        p, z = cam(s.q, X, **s.C); q = np.clip(p, *s.rng); return p + s.w(q), z
# extra portrait anchors: hairline, ears, jaw edge, neck/collar
MSF = lambda px: front_px_to_xz(px)
def nearest_sil(side, z, ylim=0.02):
    m = (np.abs(co[:, 2] - z) < 0.0015) & (co[:, 1] < ylim) & (np.abs(co[:, 0] + .0045) < 0.072); s = co[m]; return s[np.argmax(s[:, 0] * side)]
ears = lambda side: co[((co[:, 0] + .0045) * side > 0.076) & (co[:, 2] > 1.77) & (co[:, 2] < 1.853)]
earpt = lambda side, f: ears(side)[f(ears(side))]
ex3 = [earpt(-1, lambda e: np.argmin(e[:, 2])), earpt(1, lambda e: np.argmin(e[:, 2])), earpt(-1, lambda e: np.argmin(e[:, 0])), earpt(1, lambda e: np.argmax(e[:, 0]))]
exp_ = [(628, 681), (1086, 680), (578, 522), (1136, 532)]
P_ = Front(sp["qp"], CP, sp["portrait"], np.array(ex3), np.array(exp_, float)); G_ = Front(sp["qn"], CN, sp["nogl"])
print("front residual px", P_.res, G_.res)

L_pairs = [((332, 955), (43.8, 928)), ((439, 996.5), (123.8, 945.7)), ((456.5, 979), (159, 930.5)), ((401.8, 1017), (95, 966)), ((517, 1073), (179.5, 1017.6)), ((427, 1093.5), (110.5, 1026.7)),
 ((577, 821), (243, 809)), ((504.7, 817), (201, 806.7)), ((953.5, 776), (534, 798)), ((1017, 849), (595, 861.4)), ((894.7, 1044.7), (467.6, 1002.9)), ((874, 1037.6), (440, 975.7)), ((950.6, 802), (525.7, 813.8)),
 ((883, 949), (460.5, 935)), ((918, 846), (497.6, 856.7)), ((903.5, 896), (479.5, 892)), ((988.8, 946.5), (572, 925.7)), ((936, 1026), (520, 975.7))]
R_pairs = [((1268, 961), (3804, 923)), ((1158, 996.5), (3730.5, 940)), ((1143.5, 979), (3699.5, 925.7)), ((1197.6, 1017), (3756.7, 960)), ((1087.6, 1086), (3678, 1013.8)), ((1174, 1097.6), (3735, 1019.5)),
 ((1020, 824.7), (3626.7, 809)), ((1096.5, 821), (3664.8, 804)), ((643.5, 779), (3337.6, 798)), ((581.8, 846.5), (3277, 866)), ((708, 1049), (3406.7, 1000)), ((733, 1031.8), (3432.9, 975.7)), ((646.5, 805), (3340, 814.8)),
 ((661, 937.6), (3413.8, 932.9)), ((667, 885), (3391, 890)), ((611, 961), (3306.7, 925.7)), ((658, 1026), (3352, 978))]
Lsil = {n: (track(p, tl_, bl), s) for n, p, s in zip(sp["side_names"], sp["side_px"], sp["sheet"]) if n in ("chin_front", "chin_low", "glabella", "fore1", "bridge", "lip_lo_front")}
class Side:
    def __init__(s, pairs, sgn, sil):
        a = np.array([p for p, _ in pairs], float); b = np.array([q for _, q in pairs], float)
        yz = np.stack([-0.02 + sgn * (a[:, 0] - 800) * PX, 1.85 - (a[:, 1] - 800) * PX], 1)
        for v3, q in sil: yz = np.concatenate([yz, [v3[1:]]]); b = np.concatenate([b, [q]])
        A = np.c_[yz, np.ones(len(yz))]; s.M = np.linalg.lstsq(A, b, rcond=None)[0]; p = A @ s.M
        s.w = tps(p, b, 4.0); s.rng = (p.min(0) - 50, p.max(0) + 50); s.sgn = sgn; s.res = np.abs(p - b).mean()
    def __call__(s, X): p = np.c_[X[:, 1:], np.ones(len(X))] @ s.M; return p + s.w(np.clip(p, *s.rng)), -s.sgn * X[:, 0]
mirror = lambda q: (3847.5 - q[0], q[1] - 3.0)
S_L = Side(L_pairs, 1, list(Lsil.values())); S_R = Side(R_pairs, -1, [(v, mirror(q)) for v, q in Lsil.values()])
print("side affine residual px", S_L.res, S_R.res)

# ---- source images; the temple arms are painted out of the profiles
Ip = load(SRC + "/gen/master_portrait.png"); Ig = load(SRC + "/gen/apose_front_noglasses.png"); Is = load(SRC + "/gen/head_reference_sheet.png")
def paint_out(im, x0, x1, top, bot):
    xs = np.arange(x0, x1)
    for x in xs:
        t = (x - x0) / (x1 - x0); a = int(round(top[0] + (top[1] - top[0]) * t)); b = int(round(bot[0] + (bot[1] - bot[0]) * t))
        u = im[a - 7:a, x].mean(0); v = im[b:b + 7, x].mean(0); w = np.linspace(0, 1, b - a)[:, None]
        tex = im[b + 3:b + 3 + (b - a), x] - gaussian_filter(im[b + 3:b + 3 + (b - a), x], (6, 0)); im[a:b, x] = u * (1 - w) + v * w + tex
paint_out(Is, 128, 420, (765, 772), (795, 797)); paint_out(Is, 3447, 3722, (768, 762), (797, 792))
def fgmask(im, bg, thr, er):
    L = cv2.cvtColor((im / 255).astype(np.float32), cv2.COLOR_RGB2LAB); d = np.linalg.norm((L - np.array(bg, np.float32)) * [0.8, 1.3, 1.3], axis=2)
    m = cv2.morphologyEx((d > thr).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    return cv2.GaussianBlur(cv2.erode(m, np.ones((er, er), np.uint8)).astype(np.float32), (0, 0), 1.5)
def bgof(im, box): b = im[box[1]:box[3], box[0]:box[2]].reshape(-1, 3); return np.median(cv2.cvtColor((b[None] / 255).astype(np.float32), cv2.COLOR_RGB2LAB)[0], 0)
Mp = fgmask(Ip, bgof(Ip, (100, 100, 400, 600)), 13, 7); Mg = fgmask(Ig, bgof(Ig, (300, 100, 800, 600)), 10, 7); Ms = fgmask(Is, bgof(Is, (20, 340, 160, 600)), 13, 7)
def project(C, im, M, eps=0.004):
    pv_all, z_all = C(X); w, h = im.shape[1], im.shape[0]
    zb, _, _ = raster(pv_all, z_all, TL, w, h); xy, z = C(Q)
    xi = np.clip(xy.astype(int), 0, [w - 1, h - 1]); zz = zb[xi[:, 1], xi[:, 0]]; vis = (z < zz + eps) * map_coordinates(M, [xy[:, 1] - .5, xy[:, 0] - .5], order=1, mode='constant')
    return put(sample(im, xy)), put(vis.astype(np.float32))
cp, vp = project(P_, Ip, Mp); cg, vg = project(G_, Ig, Mg); cl, vl = project(S_L, Is, Ms); cr, vr = project(S_R, Is, Ms)

# ---- old texture (fallback + collar)
ouv = interp(hs["olduv"], TL, tid, ba); T0 = load(CACHE + "/tex_Image_0.png")
old = put(sample(T0, np.stack([ouv[..., 0] * 2048, 2048 - ouv[..., 1] * 2048], -1)[cov]))

# ---- region masks in head space
x, y, z = pos[..., 0] + 0.0045, pos[..., 1], pos[..., 2]
az = np.abs(np.degrees(np.arctan2(x, -(y + 0.015))))
up = smoothstep(1.800, 1.825, z)                                   # 0 = beard level, 1 = eye level and above
low = smoothstep(1.768, 1.748, z); e0, e1 = 40 + 7 * up - 16 * low, 56 + 3 * up - 16 * low                                # the profile takes over earlier on the beard than beside the eyes
sidev = np.where(x > 0, vl, vr)
frontw = np.clip((e1 - az) / (e1 - e0), 0, 1); frontw = frontw * frontw * (3 - 2 * frontw)
sidew = (1 - frontw) * sidev; frontw = frontw * vp
eye = smoothstep(1.802, 1.809, z) * np.maximum(smoothstep(0.010, 0.016, np.abs(x)), smoothstep(1.807, 1.814, z)) * cov     # brows, eyes, bridge, forehead from the no-glasses image
frontw = np.where(eye > .5, np.clip((e1 - az) / (e1 - e0), 0, 1) * vg, frontw)
side = np.where(x[..., None] > 0, cl, cr)
TH = [0, 25, 42.7, 59.7, 75, 92.8, 106.8, 129, 180]; ZI = [1.6470, 1.6520, 1.6620, 1.6768, 1.6900, 1.7062, 1.7138, 1.7152, 1.7154]
from scipy.interpolate import PchipInterpolator, CubicSpline
sym = lambda t, v, q: CubicSpline(t, gaussian_filter(np.asarray(v, float), .6, mode="nearest"), bc_type="clamped")(q)
zc = sym(TH, ZI, np.abs(np.degrees(np.arctan2(pos[..., 0] + 0.004, -(y - 0.02)))))
shirt = smoothstep(0.0004, -0.0006, z - zc)

def lab(a): return cv2.cvtColor((a / 255).astype(np.float32), cv2.COLOR_RGB2LAB)
def rgb(a): return cv2.cvtColor(a.astype(np.float32), cv2.COLOR_LAB2RGB).clip(0, 1) * 255
def fill(d, m, sig):       # smooth field from sparse support: fine where supported, coarser further away, mean beyond
    out = np.broadcast_to((d * m[..., None]).sum((0, 1)) / max(m.sum(), 1), d.shape).astype(np.float32).copy()
    for s_ in sorted(sig, reverse=True):
        k = 8 if s_ >= 60 else 4; ms = cv2.resize(m.astype(np.float32), None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA); ds = cv2.resize((d * m[..., None]).astype(np.float32), None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA)
        w = gaussian_filter(ms, s_ / k); v = np.stack([gaussian_filter(ds[..., c], s_ / k) for c in range(3)], -1); a_ = np.clip(w / 0.12, 0, 1); v = v / np.maximum(w, 1e-5)[..., None]
        v = cv2.resize(v, (d.shape[1], d.shape[0]), interpolation=cv2.INTER_LINEAR); a_ = cv2.resize(a_, (d.shape[1], d.shape[0]), interpolation=cv2.INTER_LINEAR)[..., None]; out = out * (1 - a_) + v * a_
    return out
def match(src, ref, m, sig=(60, 160, 320), lim=(14, 7, 9)):
    a, b = lab(src), lab(ref); d = fill(b - a, m.astype(np.float32), sig); g = ((b - a) * m[..., None]).sum((0, 1)) / max(m.sum(), 1)
    return rgb(a + np.clip(d, g - np.array(lim) * .6, g + np.array(lim) * .6).astype(np.float32))
skinlike = lambda c: (lab(c)[..., 0] > 45)
ov = (vg > .5) & (vp > .5) & (az < 45) & skinlike(cg) & skinlike(cp) & ((z > 1.881) | (z < 1.80)) & (z > 1.75) & cov
cg2 = match(cg, cp, ov.astype(np.float32), (320,), (6, 4, 5))
front = cp * (1 - eye[..., None]) + cg2 * eye[..., None]
ov = (sidev > .5) & (vp > .5) & (vg > .5) & (az > 24) & (az < 68) & (z > 1.71) & cov
ovw = ov * 1.0
side2 = match(side, front, ovw * (np.where(x > 0, vl, vr) > .5) * skinlike(side) * skinlike(front), (160, 320))
# head-skin colour: front, sides, then old texture matched to both
W1, W2 = frontw, sidew; tot = W1 + W2
comp = (front * W1[..., None] + side2 * W2[..., None]) / np.maximum(tot, 1e-3)[..., None]
trust = np.clip(tot * 1.2, 0, 1) * cov
sf = smoothstep(.10, .32, -nor[..., 1] * .9) * (1 - up) + smoothstep(.0, .10, -nor[..., 1]) * up; ss = smoothstep(.02, .22, np.abs(nor[..., 0]))      # how squarely the camera in use sees the texel
trust *= (sf * frontw + ss * sidew) / np.maximum(tot, 1e-3)
trust = np.minimum(trust, gaussian_filter(trust, 3) * 1.2)
back = match(old, comp, (trust > .8).astype(np.float32) * skinlike(old) * (z < 1.80), (320,))
head = comp * trust[..., None] + back * (1 - trust[..., None])

# ---- eyes: outline picked on the no-glasses image
xyg = np.zeros((SZ, SZ, 2), np.float32); xyg[cov] = G_(Q)[0]
K = 8; ox, oy = 940, 320
eR = [(979, 361), (984, 356), (991, 350.5), (997, 348), (1004, 347), (1013, 348.5), (1020, 353), (1027, 358), (1036, 363), (1030, 364.5), (1021, 365), (1012, 367), (1003, 368), (995, 367), (987, 364.5), (981, 362.5)]
eL = [(1100, 361.5), (1107, 356), (1114, 350.5), (1121, 347), (1130, 346), (1139, 347), (1146, 351), (1152, 356), (1155, 359), (1150, 361), (1143, 363.5), (1135, 366), (1126, 366), (1118, 364), (1108, 362.5)]
def polymask(pols, soft):
    m = np.zeros((80 * K, 260 * K), np.uint8)
    for p in pols: cv2.fillPoly(m, [np.round((np.array(p) - [ox, oy]) * K).astype(np.int32)], 255)
    m = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), soft * K)
    u = np.stack([(xyg[..., 1] - oy) * K, (xyg[..., 0] - ox) * K]); return map_coordinates(m, u, order=1, mode="constant") * (cov & (y < -0.05))
eyem = polymask([eR, eL], 0.7)
circ = lambda c, r: [(c[0] + r * np.cos(t), c[1] + r * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 48)]
iris = polymask([circ((1004, 357.5), 12.6), circ((1131, 354.5), 12.6)], 0.8) * eyem
L = lab(head); spec = smoothstep(55, 75, L[..., 0]) * iris                       # painted catchlights stay
L2 = L.copy(); L2[..., 0] = np.where(L[..., 0] < 60, L[..., 0] * 0.92 + np.maximum(L[..., 0] - 22, 0) * .25, L[..., 0]); L2[..., 1] = L[..., 1] + 3.0; L2[..., 2] = L[..., 2] + 5
w = (iris * (1 - spec))[..., None]; L = L * (1 - w) + L2 * w
scl = (eyem * (1 - iris))[..., None] * smoothstep(45, 60, L[..., 0])[..., None]
L = L * (1 - scl) + (L * [1.05, .75, .75]) * scl
head = rgb(L)

# ---- collar: cloth colour below the seam line, skin above it, soft contact line between
Lo = lab(old); ZB = [.0225, .0225, .0215, .019, .016, .0135, .0135, .016, .0175]; band = sym(TH, ZB, np.abs(np.degrees(np.arctan2(pos[..., 0] + 0.004, -(y - 0.02)))))
cloth = (z < zc - .72 * band) & (Lo[..., 0] < 40) & (np.hypot(Lo[..., 1], Lo[..., 2]) < 6) & cov
cl_med = np.median(old[cloth], 0); print("cloth rgb", cl_med)
idx = distance_transform_edt(~cloth, return_distances=False, return_indices=True); near = old[idx[0], idx[1]]
near = np.stack([gaussian_filter(near[..., k], 14) for k in range(3)], -1)
rng = np.random.default_rng(3); grain = gaussian_filter(rng.standard_normal((SZ, SZ)), .8); grain /= grain.std()
# the seam itself is painted in step 05b
seam = np.exp(-((zc - z - .80 * band) / .0009) ** 2); fold = 0 * seam[..., None]; cw = gaussian_filter(cloth.astype(np.float32), 4)[..., None]
shirtc = (near + grain[..., None] * 2.4) * (1 - .22 * fold); shirtc = shirtc * (1 - cw) + old * cw
bs = np.load(CACHE + "/body.npz"); Bb = load(CACHE + "/body_base.png"); bc = bs["co"][bs["pv"].ravel()]; bpx = np.clip(np.stack([(1 - bs["uv"][:, 1]) * 2048, bs["uv"][:, 0] * 2048], 1).astype(int), 0, 2047)      # same cloth as the body shirt, rib band a touch darker
sel = (bc[:, 2] > 1.50) & (bc[:, 2] < 1.62) & (np.abs(bc[:, 0]) < .12); ref = np.median(lab(Bb[bpx[sel, 0], bpx[sel, 1]][None])[0], 0); Ls = lab(shirtc); print("shirt Lab", ref.round(1), "collar was", np.median(Ls[shirt > .9], 0).round(1))
Ls = np.stack([ref[0] - 1.5 + (Ls[..., 0] - np.median(Ls[shirt > .9][:, 0])) * .45, np.full(Ls.shape[:2], ref[1]), np.full(Ls.shape[:2], ref[2])], -1); shirtc = rgb(Ls)
Lh = lab(head); badskin = ((Lh[..., 0] < 44) | (np.hypot(Lh[..., 1], Lh[..., 2]) < 13)) & (z < zc + 0.035) & (z < 1.735) & cov & (shirt < .6)      # shirt or outline pixels that leaked on to the neck
badskin = binary_dilation(badskin, iterations=5); good = cov & ~badskin & (shirt < .2) & (z < 1.75)
idx = distance_transform_edt(~good, return_distances=False, return_indices=True); fillc = head[idx[0], idx[1]]; fillc = np.stack([gaussian_filter(fillc[..., k], 7) for k in range(3)], -1)
bw = gaussian_filter(badskin.astype(np.float32), 2.5)[..., None]; bw = np.clip(bw * 1.6, 0, 1) * (z < 1.74)[..., None]
head = head * (1 - bw) + (fillc + grain[..., None] * 1.6) * bw
nape = smoothstep(.055, .075, y) * smoothstep(1.752, 1.744, z) * (1 - shirt) * cov; Ln = lab(head); nm_ = (nape > .4) & (Ln[..., 0] > 45) & (np.hypot(Ln[..., 1], Ln[..., 2]) > 18); nmed = np.median(Ln[nm_], 0)      # even out the pale folds above the collar
Ln = nmed + (Ln - nmed) * np.array([.45, .30, .30]); head = head * (1 - nape[..., None]) + rgb(Ln) * nape[..., None]
line = np.exp(-((z - zc) / 0.0011) ** 2) * (z < 1.73); sh_ = np.exp(-np.maximum(z - zc, 0) / 0.004) * (z > zc)
head = head * (1 - .30 * sh_[..., None])
base = head * (1 - shirt[..., None]) + shirtc * shirt[..., None]

# ---- skin under the hair: frayed strands painted along the hair flow, solid before the mesh ends
from scipy.interpolate import PchipInterpolator
zh = PchipInterpolator(shl["hl"][:, 0], shl["hl"][:, 1]); azq = np.degrees(np.arctan2(Q[:, 0] - HC0[0], -(Q[:, 1] - HC0[1])))
sd = cKDTree(shl["HC"]).query(Q)[0] * np.where(Q[:, 2] > zh(azq), 1, -1) * 1000
E_ = np.sort(np.concatenate([pv[:, [0, 1]], pv[:, [1, 2]], pv[:, [2, 0]]]), 1); u_, ct = np.unique(E_, axis=0, return_counts=True); be = u_[ct == 1]; mid = co[be].mean(1); be = be[mid[:, 2] > 1.735]
bp = np.concatenate([co[be[:, 0]] * (1 - t) + co[be[:, 1]] * t for t in (0, .25, .5, .75)]); db = cKDTree(bp).query(Q)[0] * 1000
FQ = fields(Q, NQ); inv = np.linalg.pinv
nTq, nNq, nSq = [interp(hs[k].reshape(-1, hs[k].shape[1] if hs[k].ndim > 1 else 1), TL, tid, ba)[cov] for k in ("nT", "nN", "nS")]; nBq = np.cross(nNq, nTq) * np.sign(nSq)
U = put(nz(np.stack([(FQ * nTq).sum(1), -(FQ * nBq).sum(1)], 1)).astype(np.float32)); rng = np.random.default_rng(5)
fn = lic(gaussian_filter(rng.standard_normal((SZ, SZ)).astype(np.float32), .7), U, cov, 30); fn /= fn[cov].std(); cn = lic(gaussian_filter(rng.standard_normal((SZ, SZ)).astype(np.float32), 4) * 12, U, cov, 34); cn /= cn[cov].std()
prox = np.maximum(np.clip((sd + 1.8) / 5.0, -1, 1.6), np.clip((3.0 - db) / 2.2, -1, 1.6)); isear = put((np.abs(Q[:, 0] + .0045) > .0785).astype(np.float32)) > .5
root = np.clip((put(prox.astype(np.float32)) + .36 * fn + .12 * cn - .35) * 1.7, 0, 1) * cov; root = gaussian_filter(root, .6) * (1 - .85 * gaussian_filter(isear.astype(np.float32), 4))
np.savez_compressed(CACHE + "/head_layers.npz", head=base.clip(0, 255).astype(np.uint8), root=(root * 255).astype(np.uint8), trust=(trust * 255).astype(np.uint8), shirt=(shirt * 255).astype(np.uint8), cov=cov, sd=put(sd.astype(np.float32)), db=put(db.astype(np.float32)), fn=fn.astype(np.float32), cn=cn.astype(np.float32), U=U, isear=isear, nape=nape.astype(np.float32), xyg=xyg, zc=zc.astype(np.float32), band=band.astype(np.float32), line=line.astype(np.float32), sideb=np.stack([frontw, sidew], -1).astype(np.float32), eyem=(eyem * 255).astype(np.uint8), iris=(iris * 255).astype(np.uint8), old=old.astype(np.uint8))

# ---- final maps: base colour, ORM (glTF: G roughness, B metallic), tangent-space normal
def dilate(im, it=12):
    idx = distance_transform_edt(~cov, return_distances=False, return_indices=True); return im[idx[0], idx[1]]
hair_rgb = np.array([30, 22, 18], np.float32)
rk = root[..., None] * .92; base = base * (1 - rk) + (hair_rgb * (1 + .22 * fn[..., None])).clip(6, 90) * rk
Lb = lab(base); lum = Lb[..., 0]; warm = np.array([1.0, SKIN_A, SKIN_B], np.float32); skinw = (smoothstep(38, 52, gaussian_filter(Lb[..., 0], 3)) * (1 - shirt) * (1 - eyem))[..., None]      # slightly less red, a touch more olive
base = rgb(Lb * (1 - skinw) + (Lb * warm) * skinw)
dark = smoothstep(46, 30, gaussian_filter(lum, 2.0)) * (1 - shirt) * (1 - eyem); dark = gaussian_filter(dark, 2)       # beard, brows, roots
def ell(c, r, s=.35): d = np.sqrt((((pos - np.array(c)) / np.array(r)) ** 2).sum(-1)); return smoothstep(1 + s, 1 - s, d) * cov
tz = np.maximum(ell((-.0045, -.13, 1.815), (.016, .03, .028)), .7 * ell((-.0045, -.10, 1.885), (.040, .04, .022)))
lipm = ell((-.0075, -.112, 1.776), (.027, .02, .0085)) * smoothstep(8, 16, Lb[..., 1]) * (1 - dark)
pore = gaussian_filter(lum, .7) - gaussian_filter(lum, 5)
rough = .54 - .07 * tz - .13 * lipm; rough = rough * (1 - dark) + .74 * dark; rough = rough - np.clip(pore, -6, 6) * .006 * (1 - dark)
rough = rough * (1 - eyem) + .10 * eyem; rough = rough * (1 - shirt) + .93 * shirt
orm = np.stack([np.full((SZ, SZ), 255.0), rough.clip(.05, 1) * 255, np.zeros((SZ, SZ))], -1)
hgt = (gaussian_filter(lum, .8) - gaussian_filter(lum, 9)); hgt = np.clip(hgt, -14, 14)
amp = (.040 * (1 - dark) + .050 * dark) * (1 - eyem) * (1 - .4 * shirt); gy, gx = np.gradient(hgt)
nx, ny = -gx * amp, gy * amp
# relief carried by the old normal map, turned from its old tangent frame into the new one
On = load(CACHE + "/tex_normal.png"); o_ = np.stack([ouv[..., 0] * 2048, 2048 - ouv[..., 1] * 2048], -1)[cov]; tn = sample(On, o_) / 127.5 - 1
fr = lambda k: interp(hs[k].reshape(-1, 3) if hs[k].ndim > 1 else hs[k][:, None], TL, tid, ba)[cov]
oN, oT, oS, nN, nT, nS = [fr(k) for k in ("oN", "oT", "oS", "nN", "nT", "nS")]
pert = oT * tn[:, :1] + np.cross(oN, oT) * np.sign(oS) * tn[:, 1:2]; pert /= np.maximum(tn[:, 2:3], .35)
nB = np.cross(nN, nT) * np.sign(nS); ox_, oy_ = put((pert * nT).sum(1)), put((pert * nB).sum(1)); lim = lambda a: np.clip(gaussian_filter(np.where(cov, a, 0), 1.2), -.6, .6)
kold = OLD_NORMAL * (1 - eyem) * (1 - .6 * dark) * cov; kold = kold * (1 - .7 * nape); kold = np.maximum(kold, .8 * shirt); nx = nx + lim(ox_) * kold; ny = ny + lim(oy_) * kold
nm = np.stack([nx, ny, np.ones_like(nx)], -1); nm /= np.linalg.norm(nm, axis=-1, keepdims=True)
for a, n in ((base, "head0_base"), (orm, "head0_orm"), (nm * 127.5 + 127.5, "head0_normal")): Image.fromarray(dilate(a).clip(0, 255).round().astype(np.uint8)).save(f"{CACHE}/{n}.png")
print("written")
