"""Step 09 (system Python), round 2. Glasses: outline traced on ref_c (sharpest view), then one rigid, symmetric frame fitted to the lens openings read on
ref_a, b, c, d through the fitted photo cameras (05b). Temples run from the hinges over the ears of the fitted head. Writes work/cache/glasses.npz"""
import numpy as np
from scipy.interpolate import splprep, splev
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Ro
from avlib import *; from facelm import *

F = np.load(CACHE + "/face_fit.npz"); T = np.load(CACHE + "/headskin.npz")["pv"]; co = F["new"].astype(float); N = vnormals(co, T); kd = cKDTree(co)
C0 = F["C0"]; BASE = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float); VW = list(F["views"])
def proj(X, v): p = F["cams"][VW.index(v)]; R, t, s, D = Ro.from_rotvec(p[:3]).as_matrix(), p[3:5], np.exp(p[5]), DIST[v][0] * np.exp(p[6]); q = (X - C0) @ BASE.T @ R.T; return np.array(PP[v]) + (s * q[:, :2] + t - np.array(PP[v])) * (D / (D + q[:, 2:3]))
# half outline in mm from the centre line, front view: outer edge (bridge top centre -> round the lens -> bridge bottom centre) and lens opening
OUT = [(0, 10.1), (5, 9.9), (8.3, 9.0), (10.5, 9.4), (15, 11.6), (20, 13.6), (25, 14.8), (30, 15.4), (35, 15.6), (40, 15.6), (45, 15.3), (50, 14.7), (55, 13.9), (60, 12.9), (65, 12.0), (70, 11.0), (72.2, 10.6), (72.9, 9.8), (72.9, 4.6), (72.4, 3.8), (70.7, 3.1), (68.9, 1.8), (68.1, -.6), (67.8, -5), (67.1, -10), (65.8, -15), (63.9, -20), (61, -25), (56.6, -28.9), (50, -31.6), (45, -32.6), (40, -32.9), (35, -32.5), (30, -31.6), (25, -29.8), (20, -27.1), (16.2, -23.9), (13, -20), (10, -15), (7.8, -10), (6.4, -5), (6.2, -3), (6.7, -.6), (6.6, 1.4), (5.8, 3.0), (3.9, 4), (1.5, 4.3), (0, 4.3)]
INN = [(10.2, -.3), (10.7, 2.9), (12.5, 5.6), (15, 7.7), (20, 10.1), (25, 11.3), (30, 12), (35, 12.2), (40, 12.1), (45, 11.6), (50, 10.9), (55, 9.7), (60, 7.5), (62.5, 5.2), (64.1, 2), (64.7, -2), (64.6, -6.6), (64, -12), (63, -16.2), (61.2, -20.7), (58, -24.8), (54.4, -27.5), (50, -29.4), (45, -30.3), (40, -30.6), (35, -30.5), (30, -29.6), (25, -27.9), (20, -24.9), (16.2, -20.5), (13.5, -15), (11.4, -10), (10.4, -5)]
def smooth(p, n, closed=False, s=.6):
    p = np.asarray(p, float); p = np.r_[p, p[:1]] if closed else p; t, _ = splprep(p.T, s=s, per=closed); u = np.linspace(0, 1, n + 1)[:-1] if closed else np.linspace(0, 1, n); return np.stack(splev(u, t), 1)
O1 = np.r_[smooth(OUT[:17], 26, s=.15), smooth(OUT[17:23], 11, s=.05), smooth(OUT[23:], 40, s=.5)]; I1 = smooth(INN, 56, True, .5); mir = lambda P: P * [-1, 1]
# observed lens openings: pixels of the check sheets (plane y = -121 - w sin 8 + .001 u^2, 12 or 22 px per mm), turned back into photo pixels
t8 = np.radians(8)
def sheet(v, P, S, u0, w1, roll=0, du=0, dv=0, m=1):
    P = np.asarray(P, float); u, w = (P[:, 0] / S + u0) * m, w1 - P[:, 1] / S; r = np.radians(roll); a, b = u * np.cos(r) - w * np.sin(r) + du, u * np.sin(r) + w * np.cos(r) + dv; return proj(np.stack([a - 8.6, -121 - b * np.sin(t8) + .001 * a ** 2, 1840 + b * np.cos(t8)], 1), v)
aL = [(180, 250), (185, 330), (192, 420), (225, 500), (280, 570), (350, 602), (460, 612), (560, 604), (640, 575), (700, 535), (750, 470), (785, 380), (798, 300), (795, 240), (775, 180), (740, 140), (660, 108), (560, 96), (480, 97), (400, 102)]
aR = [(1037, 250), (1040, 200), (1058, 150), (1100, 105), (1160, 75), (1240, 55), (1330, 45), (1430, 42), (1520, 50), (1590, 68), (1640, 100), (1675, 160), (1692, 230), (1692, 320), (1680, 400), (1650, 470), (1590, 530), (1500, 562), (1400, 573), (1300, 568), (1200, 540), (1130, 490), (1080, 400), (1050, 320)]
bL = [(193, 960), (197, 1030), (215, 1110), (250, 1200), (310, 1275), (390, 1310), (480, 1318), (580, 1300), (670, 1255), (740, 1180), (780, 1090), (800, 1000), (798, 950), (780, 900), (740, 865), (680, 845), (600, 835), (500, 832), (400, 840), (300, 860), (240, 885), (205, 925)]
bR = [(1043, 960), (1050, 900), (1090, 850), (1150, 815), (1230, 785), (1330, 767), (1430, 758), (1520, 757), (1600, 768), (1660, 800), (1695, 850), (1710, 920), (1712, 1000), (1700, 1080), (1670, 1160), (1610, 1220), (1520, 1250), (1410, 1265), (1300, 1262), (1200, 1225), (1130, 1160), (1085, 1090), (1055, 1020)]
cL = [(275, 370), (290, 280), (375, 170), (484, 95), (594, 60), (704, 45), (814, 40), (924, 42), (1034, 48), (1144, 55), (1254, 75), (1364, 130), (1430, 200), (1455, 330), (1458, 440), (1445, 560), (1420, 660), (1370, 770), (1300, 860), (1200, 930), (1100, 970), (924, 1005), (814, 1010), (704, 1000), (594, 965), (484, 890), (400, 790), (340, 690), (295, 560), (275, 460)]
dR = [(285, 400), (290, 310), (320, 250), (375, 200), (484, 145), (594, 110), (704, 98), (814, 92), (924, 90), (1034, 95), (1144, 108), (1254, 135), (1330, 180), (1390, 250), (1420, 330), (1427, 440), (1415, 560), (1390, 660), (1340, 760), (1254, 860), (1144, 925), (1034, 955), (814, 975), (704, 960), (594, 920), (484, 830), (375, 690), (310, 540)]
dL = [(248, 420), (255, 340), (290, 260), (375, 170), (484, 115), (594, 95), (704, 88), (814, 90), (924, 88), (1034, 92), (1144, 100), (1254, 135), (1364, 210), (1420, 290), (1440, 370), (1435, 500), (1410, 610), (1364, 730), (1300, 830), (1210, 920), (1100, 980), (924, 1010), (814, 1012), (704, 1000), (594, 970), (484, 900), (375, 790), (310, 680), (265, 550)]
Y = lambda P: [(x, y - 672) for x, y in P]
OBS = {("a", -1): sheet("a", aL, 12, -78, 22), ("a", 1): sheet("a", aR, 12, -78, 22), ("b", -1): sheet("b", Y(bL), 12, -78, 22), ("b", 1): sheet("b", Y(bR), 12, -78, 22), ("c", 1): sheet("c", np.c_[(np.array(INN)[:, 0] + 2) * 22, (17 - np.array(INN)[:, 1]) * 22], 22, -2, 17, -2.6, 0, 1.5), ("c", -1): sheet("c", cL, 22, -2, 17, -2.6, 0, 1.5, -1), ("d", 1): sheet("d", dR, 22, -2, 17, -.4, -3.8, -1), ("d", -1): sheet("d", dL, 22, -2, 17, -.4, -3.8, -1, -1)}
PXMM = dict(a=95.9 / 66.3, b=129.6 / 66.3, c=295 / 66.3, d=308 / 66.3)
def place(P, q): xm, zm, r, sx, sz, y0, ta, tb, wr = q; u, w = P[:, 0] * sx, P[:, 1] * sz; x, z = np.cos(r) * u - np.sin(r) * w + xm, np.sin(r) * u + np.cos(r) * w + zm; return np.stack([x, y0 + ta * (z - 1840) + tb * (x - xm) + wr * (x - xm) ** 2, z], 1)
DEN = smooth(INN, 600, True, .5); vs = "abcd"
def res(p):
    q = p[:9]; r = []
    for (v, s), ob in OBS.items(): d = cKDTree(proj(place(DEN if s > 0 else mir(DEN), q), v) + p[9 + 2 * vs.index(v):][:2] * PXMM[v]).query(ob)[0] / PXMM[v]; r.append(d / np.sqrt(len(ob)) * dict(a=1.6, b=1.4, c=.3, d=.4)[v])
    return np.r_[np.concatenate(r), (q[3] - 1) / .06, (q[4] - 1) / .06, (q[5] + 122) / 4, (q[6] + .19) / .05, q[7] / .004, (q[8] - .0009) / .0003, p[9:] / 3] * np.r_[np.ones(sum(len(o) for o in OBS.values())), np.full(14, .25)]
sol = least_squares(res, np.r_[-8.6, 1841, np.radians(.8), 1, 1, -122, -.19, 0, .0009, np.zeros(8)], x_scale=np.r_[1, 1, .02, .02, .02, 2, .03, .01, .0002, np.ones(8)], diff_step=1e-3); p = sol.x; q = p[:9]
print("frame", dict(zip("xm zm roll sx sz y0 tilt yaw wrap".split(), np.round(q, 4)))); print("photo offsets mm", np.round(p[9:].reshape(4, 2), 2).tolist())
for (v, s), ob in OBS.items(): d = cKDTree(proj(place(DEN if s > 0 else mir(DEN), q), v) + p[9 + 2 * vs.index(v):][:2] * PXMM[v]).query(ob)[0] / PXMM[v]; print("  ref_%s %s lens outline: rms %.2f mm" % (v, "left " if s < 0 else "right", np.sqrt((d ** 2).mean())))
q[1] += .4;                 # ref_a and ref_c carry them higher on the nose, b and d lower: a little above the mean
THICK = 3.6; TILTK = q[6]
# round 3: squarer lenses and less flare at the outer corners. Applied after the fit, so size and position of the frame stay as fitted
def square(P, g=1.0):
    c = np.array([37.5, -9.25]); h = np.array([27.3, 21.5]); d = (P - c) / h; r = np.linalg.norm(d, axis=1); th = np.arctan2(d[:, 1], d[:, 0]); k = np.where(d[:, 0] > 0, .060, np.where(d[:, 1] > 0, .035, .018)) * np.sin(2 * th) ** 2 * g
    e = d * (1 + k)[:, None]; lim = np.maximum(np.abs(d), 1.0) if g == 1 else np.maximum(np.abs(d), 1.16); return c + np.clip(e, -lim, lim) * h
I1 = square(I1); w1 = np.clip((O1[:, 0] - 12) / 8, 0, 1); up_ = np.clip((O1[:, 1] + 5) / 4, 0, 1); w1 = (w1 * (1 - up_ * np.clip((O1[:, 0] - 46) / 20, 0, 1)))[:, None]; O1 = O1 * (1 - w1) + square(O1, .999) * w1
O1[:, 0] -= np.clip((O1[:, 0] - 69.0) / 3.9, 0, 1) * 1.1 * (O1[:, 1] > -1.2)
outer2 = np.r_[mir(O1)[::-1][1:], O1[:-1]]; outer2 = np.r_[O1, mir(O1)[::-1][1:-1]]      # one closed loop: right half from the bridge top round to the bridge bottom, then the left half back
def depth(X): d, i = kd.query(X, k=4); return (-((X[:, None] - co[i]) * N[i]).sum(-1)).min(1) * (d[:, 0] < 20)
for k in range(24):                                                       # forward until at most 1.6 mm of overlap (the pads press the nose)
    P = np.concatenate([place(outer2, q), place(I1, q), place(mir(I1), q)]); pen = depth(P + [0, THICK, 0])
    if pen.max() < 1.6: break
    q[5] -= .3
print("front plane y0 %.1f after clearing, overlap %.2f mm at %s" % (q[5], pen.max(), np.round(P[pen.argmax()], 1)))
O3, R3, L3 = place(outer2, q), place(I1, q), place(mir(I1), q)
print("frame width %.1f, lens %.1f x %.1f, gap %.1f mm" % (np.ptp(O3[:, 0]), np.ptp(R3[:, 0]), np.ptp(R3[:, 2]), R3[:, 0].min() - L3[:, 0].max()))
def skinx(side, y, z, r=4.): m = (np.abs(co[:, 1] - y) < r) & (np.abs(co[:, 2] - z) < r) & ((co[:, 0] + 8.6) * side > 40) & (np.abs(co[:, 0] + 8.6) < 78.5); return np.abs(co[m, 0] - q[0]).max() if m.any() else np.nan
paths = {}
for side in (-1, 1):
    h = place(np.array([[side * 71.6, 7.6]]), q)[0]; e = co[(co[:, 1] > 6) & ((co[:, 0] - q[0]) * side > 77.5) & (co[:, 2] > 1800) & (co[:, 2] < 1875)]; et = e[e[:, 2] > e[:, 2].max() - 4]; yt, zt = et[:, 1].mean(), et[:, 2].max(); xE, yE, zE = np.abs(h[0] - q[0]), h[1] + THICK * .6, h[2]
    ys = np.r_[np.linspace(yE, yt - 4, 11), yt + 6, yt + 15, yt + 23, yt + 29]; zl = zt + .8; zs = np.r_[np.interp(ys[:11], [yE, yt - 4], [zE, zl]), zl - .8, zl - 5.5, zl - 13.5, zl - 23]; xs = np.r_[np.interp(ys[:11], [yE, yt - 4], [xE, 78.0]), 77.6, 76.2, 74.4, 73]
    for i in range(11): sx = skinx(side, ys[i], zs[i]); xs[i] = max(xs[i], sx + 1.8) if np.isfinite(sx) else xs[i]
    paths[side] = np.c_[q[0] + side * xs, ys, zs]; print("side", side, "hinge", np.round(h, 1), "ear top", round(yt, 1), round(zt, 1), "path x", np.round(xs, 1).tolist())
# press the nose flanks where the pads sit: 0.15 mm steps along the normal, then relaxed
from matplotlib.path import Path
po, pr, pl = Path(O3[:, [0, 2]]), Path(R3[:, [0, 2]]), Path(L3[:, [0, 2]]); plane = lambda x, z: q[5] + q[6] * (z - 1840) + q[7] * (x - q[0]) + q[8] * (x - q[0]) ** 2
def inframe(X, m=.7):
    s, hit = X[:, [0, 2]], np.zeros(len(X), bool)
    for a in np.linspace(0, 2 * np.pi, 9)[:-1]: g = s + m * np.array([np.cos(a), np.sin(a)]); hit |= po.contains_points(g) & ~pr.contains_points(g) & ~pl.contains_points(g)
    y0 = plane(X[:, 0], X[:, 2]); return hit & (X[:, 1] < y0 + THICK + .4) & (X[:, 1] > y0 - 30)
disp = np.zeros(len(co)); act = (co[:, 1] < -85) & (co[:, 2] > 1800) & (co[:, 2] < 1875)
for _ in range(24):
    h_ = act & inframe(co - N * disp[:, None])
    if not h_.any(): break
    disp[h_] += .15
E_ = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); raw = disp.copy()
for _ in range(14): sm, c_ = np.zeros(len(co)), np.zeros(len(co)); np.add.at(sm, E_[:, 0], disp[E_[:, 1]]); np.add.at(c_, E_[:, 0], 1); np.add.at(sm, E_[:, 1], disp[E_[:, 0]]); np.add.at(c_, E_[:, 1], 1); disp = np.maximum(raw, .5 * disp + .5 * sm / np.maximum(c_, 1))
print("skin pressed: %d vertices, max %.2f mm; still touching %d" % ((raw > 0).sum(), disp.max(), (act & inframe(co - N * disp[:, None])).sum()))
np.savez(CACHE + "/glasses.npz", outer=O3[:, [0, 2]] / 1000, inR=R3[:, [0, 2]] / 1000, inL=L3[:, [0, 2]] / 1000, plane=q, tR=paths[-1] / 1000, tL=paths[1] / 1000, thick=THICK / 1000, skin=(co - N * disp[:, None]) / 1000)
