"""Step 09 (system Python). Glasses: outline traced on the portrait, un-projected on to a tilted, slightly wrapped front plane,
moved forward until it clears the face; temples laid from the hinges over the ears. Writes work/cache/glasses.npz"""
import numpy as np
from scipy.interpolate import splprep, splev, interp1d
from scipy.spatial import cKDTree
from avlib import *

hs = np.load(CACHE + "/headskin.npz"); co = hs["co"].astype(float); T = hs["pv"]; N = vnormals(co, T); kd = cKDTree(co)
qp = np.load(CACHE + "/shape.npz")["qp"]; X0 = -0.0062
def cam(X, D=1.7, axis_y=1168.0):
    f, cx, cy, yaw, pit, rol = qp
    O = np.array([-0.0045, -0.09, 1.845]); Y = X - O
    c, s = np.cos(yaw), np.sin(yaw); Y = Y @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]]).T
    c, s = np.cos(pit), np.sin(pit); Y = Y @ np.array([[1., 0, 0], [0, c, -s], [0, s, c]]).T
    hz = (axis_y - cy) / f; k = f * D / (D + Y[:, 1]); u = Y[:, 0] * k; v = -(Y[:, 2] + hz) * k + hz * f
    c, s = np.cos(rol), np.sin(rol); return np.stack([cx + c * u - s * v, cy + s * u + c * v], 1)
TILT = (0.112 - 0.1036) / (1.861 - 1.8197)         # from the profile sheet: lower rim sits further back
WRAP = 0.0050 / 0.074 ** 2
def plane(x, z, dy): return -0.112 + dy - (z - 1.861) * TILT + WRAP * (x - X0) ** 2
def unproject(px, dy):
    px = np.asarray(px, float); q = np.stack([(px[:, 0] - 852) / 3129 + X0, 1.848 - (px[:, 1] - 491) / 3129], 1)
    for _ in range(12):
        X = np.c_[q[:, 0], plane(q[:, 0], q[:, 1], dy), q[:, 1]]; r = cam(X) - px; q = q + np.stack([-r[:, 0], r[:, 1]], 1) / 3129
    return q
top = [(615, 488), (617, 478), (628, 473), (640, 468.5), (660, 461.5), (680, 457), (700, 455), (720, 454.4), (740, 454.5), (760, 456), (780, 459.5), (795, 464.5), (806, 470), (816, 473.6), (830, 472), (842, 470), (851.5, 469.6)]
bot = [(851.5, 487), (842, 487.6), (832, 490.5), (825.5, 496), (823.6, 503), (826, 511), (825.3, 521), (821.5, 538), (815.5, 556), (808, 570), (799, 581), (788, 590.5), (775, 597.5), (760, 602.5), (740, 606), (720, 607), (700, 605), (685, 601), (672, 593), (660, 581), (650, 567), (642.5, 551), (637.5, 535), (634, 519), (631.5, 508), (627, 502), (620, 500), (615, 499)]
inner = [(646, 510), (647, 500), (650.5, 491), (657.5, 483), (668, 475.5), (682, 470), (700, 466.6), (720, 465), (740, 465), (760, 467), (775, 471), (790, 478), (801, 487), (808, 497), (811, 508), (811, 522), (808, 538), (803, 553), (796, 567), (787, 579), (776, 588), (760, 595), (740, 599.5), (720, 600.5), (700, 598.5), (685, 594), (672, 584), (662, 572), (654, 557), (649, 541), (646.4, 525)]
def smooth(p, n, closed=False, s=1.2):
    p = np.asarray(p, float); 
    if closed: p = np.r_[p, p[:1]]
    t, _ = splprep(p.T, s=s, per=closed); u = np.linspace(0, 1, n + 1)[:-1] if closed else np.linspace(0, 1, n); return np.stack(splev(u, t), 1)
def inside_depth(X):    # how far a point is behind the skin (positive = penetrates)
    d, i = kd.query(X, k=4); return -((X[:, None] - co[i]) * N[i]).sum(-1).min(1) * (d[:, 0] < .02)
THICK = .0038
dy = -0.0070             # about 18 mm from the eye to the lens; the pads then press the nose flanks by up to 2 mm
A, B, I = unproject(smooth(top, 40), dy), unproject(smooth(bot, 70), dy), unproject(smooth(inner, 56, True), dy)
rim = np.concatenate([A, B, I]); rim = np.r_[rim, np.c_[2 * A[-1, 0] - rim[:, 0], rim[:, 1]]]; pen = inside_depth(np.c_[rim[:, 0], plane(rim[:, 0], rim[:, 1], dy) + THICK, rim[:, 1]])
print("frame against skin before pressing: worst %.2f mm" % (pen.max() * 1000))
xm = X0
right_top = A[:-1]; left_top = np.c_[2 * A[-1, 0] - A[:, 0], A[:, 1]][::-1]; left_bot = np.c_[2 * A[-1, 0] - B[:, 0], B[:, 1]][::-1]; right_bot = B[1:]
outer = np.r_[right_top, left_top, left_bot, right_bot]; xm = A[-1, 0]; I2 = np.c_[2 * xm - I[:, 0], I[:, 1]][::-1]
# the profile sheet puts the top rim at z 1.863, the portrait at 1.858: between the two, touching the lower edge of the brow; the frame follows the 0.9 degree tilt of his eye line
lift = 1.8608 - outer[:, 1].max(); zc_ = outer[:, 1].mean(); rot = np.radians(0.8); print("outline raised %.1f mm" % (lift * 1000))
def place2(P): q = P - [xm, zc_]; return np.c_[np.cos(rot) * q[:, 0] - np.sin(rot) * q[:, 1] + xm, np.sin(rot) * q[:, 0] + np.cos(rot) * q[:, 1] + zc_ + lift]
outer, I, I2 = place2(outer), place2(I), place2(I2)
for dy in np.arange(-0.0040, -0.0095, -0.0005):       # closest position with no more than 1.8 mm of overlap (the pads press the nose)
    rim = np.concatenate([outer, I, I2]); pen = inside_depth(np.c_[rim[:, 0], plane(rim[:, 0], rim[:, 1], dy) + THICK, rim[:, 1]])
    if pen.max() < .0018: break
print("front plane %.1f mm forward, overlap before pressing %.2f mm" % (-dy * 1000, pen.max() * 1000)); ends = {-1: outer[outer[:, 0] < xm - .070], 1: outer[outer[:, 0] > xm + .070]}
print("frame width %.1f mm, lens %.1f x %.1f mm, bridge gap %.1f mm" % (np.ptp(outer[:, 0]) * 1000, np.ptp(I[:, 0]) * 1000, np.ptp(I[:, 1]) * 1000, (2 * (xm - I[:, 0].max())) * 1000))
# temples
def skinx(side, y, z, r=.004):
    m = (np.abs(co[:, 1] - y) < r) & (np.abs(co[:, 2] - z) < r) & ((co[:, 0] - X0) * side > .04) & (np.abs(co[:, 0] - X0) < .0785); return (np.abs(co[m, 0] - X0)).max() if m.any() else np.nan
paths = {}
for side in (-1, 1):
    zE = ends[side][:, 1].mean() + .0012; xE = np.abs(outer[:, 0] - xm).max() - .0022; yE = plane(xm + side * xE, zE, dy) + THICK * .6
    e = co[((co[:, 0] - xm) * side > .0775) & (co[:, 2] > 1.80) & (co[:, 2] < 1.87)]; et = e[e[:, 2] > e[:, 2].max() - .004]; ytop, ztop, xtop = et[:, 1].mean(), et[:, 2].max(), np.abs(et[:, 0] - xm).mean()
    print("side", side, "hinge", np.round([xE, yE, zE], 4), "ear top", np.round([xtop, ytop, ztop], 4), "ear root", np.round(np.abs(e[:, 0] - xm).min(), 4))
    ys = np.r_[np.linspace(yE, ytop - .004, 11), ytop + .006, ytop + .015, ytop + .023, ytop + .029]; zl = ztop + .0012
    zs = np.r_[np.interp(ys[:11], [yE, ytop - .004], [zE, zl]), zl - .0008, zl - .0055, zl - .0135, zl - .0230]
    xs = np.r_[np.interp(ys[:11], [yE, ytop - .004], [xE, .0785]), .0780, .0765, .0745, .0730]
    for i in range(11):
        sx = skinx(side, ys[i], zs[i]); 
        if np.isfinite(sx): xs[i] = max(xs[i], sx + .0024)
    paths[side] = np.c_[xm + side * xs, ys, zs]; print(np.round(paths[side], 4).tolist())
# press the nose flanks where the pads sit
from matplotlib.path import Path
grow = lambda P, d: P + d * np.c_[np.gradient(P[:, 1]), -np.gradient(P[:, 0])] / np.maximum(np.linalg.norm(np.c_[np.gradient(P[:, 1]), -np.gradient(P[:, 0])], axis=1, keepdims=True), 1e-9)
po, pr, pl = Path(outer), Path(I), Path(I2)
def in_frame(X, m=.0007):
    q = X[:, [0, 2]]; t = np.linspace(0, 2 * np.pi, 9)[:-1]; hit = np.zeros(len(X), bool)
    for a_ in t: p = q + m * np.array([np.cos(a_), np.sin(a_)]); hit |= po.contains_points(p) & ~pr.contains_points(p) & ~pl.contains_points(p)
    y0 = plane(X[:, 0], X[:, 2], dy); return hit & (X[:, 1] < y0 + THICK + .0004) & (X[:, 1] > y0 - .03)
disp = np.zeros(len(co)); act = (co[:, 1] < -.085) & (co[:, 2] > 1.80) & (co[:, 2] < 1.875)
for _ in range(20):
    h_ = act & in_frame(co - N * disp[:, None]); 
    if not h_.any(): break
    disp[h_] += .00015
E_ = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); raw = disp.copy()
for _ in range(14):
    sm = np.zeros(len(co)); c_ = np.zeros(len(co)); np.add.at(sm, E_[:, 0], disp[E_[:, 1]]); np.add.at(c_, E_[:, 0], 1); np.add.at(sm, E_[:, 1], disp[E_[:, 0]]); np.add.at(c_, E_[:, 1], 1); disp = np.maximum(raw, .5 * disp + .5 * sm / np.maximum(c_, 1))
print("skin pressed: %d vertices, max %.2f mm; still touching %d" % ((raw > 0).sum(), disp.max() * 1000, (act & in_frame(co - N * disp[:, None])).sum())); skin = co - N * disp[:, None]
np.savez(CACHE + "/glasses.npz", outer=outer, inR=I, inL=I2, dy=dy, xm=xm, tR=paths[-1], tL=paths[1], thick=THICK, skin=skin, tilt=TILT, wrap=WRAP)
