"""Step 23 (system Python), round 3. Second paint pass on the head maps of 05d (head1_*.png -> head_*.png): eyes on their own tiles, softer lids."""
from texkit import *
from scipy.spatial import cKDTree
K = Kit(); P, N, cov, x, y, z = K.P, K.N, K.cov, K.x, K.y, K.z; O = lab(load("head1_base.png")); orm = load("head1_orm.png"); nm = load("head1_normal.png"); E = np.load(CACHE + "/eyes.npz"); HL = np.load(CACHE + "/head_layers.npz")
rng = np.random.default_rng(5); w_ = lambda s: (lambda a: a / a.std())(G(rng.standard_normal((SZ, SZ)), s).astype(np.float32)); pore = w_(1.0) - .6 * w_(2.4); pore /= pore.std(); SKIN = np.array([60.5, 17.4, 14.2], np.float32)
def nbs(I, m, s, ref=SKIN): c = S(.01, .10, G(np.asarray(m, np.float32), s))[..., None]; return K.nblur(I, m, s) * c + ref * (1 - c)          # weighted blur that falls back to plain skin where nothing is close enough

import gc, re
def tidy(mark):          # frees the maps that the rest of this script no longer names (the full set would need 5 GB)
    rest = open(__file__, encoding="utf8").read().split("tidy(%d)" % mark)[-1]
    for k, v in list(globals().items()):
        if isinstance(v, np.ndarray) and v.nbytes > 8e6 and not re.search(r"\b%s\b" % re.escape(k), rest): del globals()[k]
    gc.collect()

# ---- 1. lids: paint follows the new lid lines
eyem = HL["eyem"] / 255.; EYE = dict(); IR, PXE = float(E["IRIS"]), float(E["PXE"])
for s_ in "RL":
    ring, NU, pu = E[s_ + "_ring"], int(E[s_ + "_NU"]), E[s_ + "_pup"]; n = len(ring); t = np.linspace(0, n, n * 12 + 1)[:-1]; dense = np.stack([np.interp(t, np.arange(n + 1), np.r_[ring[:, k], ring[0, k]]) for k in (0, 1)], 1); near = cov & (y < -60) & (np.abs(x - pu[0]) < 34) & (np.abs(z - pu[1]) < 30); q = np.stack([x[near], z[near]], 1); d, i = cKDTree(dense).query(q); poly = (dense * 1000).astype(np.float32).reshape(-1, 1, 2); far = d > 3
    sg = np.ones(len(q)); idx = np.where(np.abs(q[:, 0] - pu[0]) < 20)[0]; sg[idx] = [-np.sign(cv2.pointPolygonTest(poly, (float(a * 1000), float(b * 1000)), False)) or 1 for a, b in q[idx]]
    D_ = np.full((SZ, SZ), 99., np.float32); D_[near] = d * sg; UP = np.zeros((SZ, SZ), np.float32); UP[near] = t[i] <= NU; TT = np.zeros((SZ, SZ), np.float32); TT[near] = np.where(t[i] <= NU, t[i] / NU, 1 - (t[i] - NU) / (n - NU)); EYE[s_] = (D_, UP, TT)
D_ = np.minimum(EYE["R"][0], EYE["L"][0]); r_ = EYE["R"][0] < EYE["L"][0]; UP = np.where(r_, EYE["R"][1], EYE["L"][1]); TT = np.where(r_, EYE["R"][2], EYE["L"][2]); TI = np.where(r_, TT, 1 - TT)          # TI: 0 outer corner, 1 inner corner
UPs = G(UP, 2.0)
heal = np.clip(G(((D_ < 1.2) | (distance_transform_edt(eyem < .4) < 1.7 * K.px)).astype(np.float32) * (D_ < 30), 1.5) * 1.3, 0, 1); browish = S(1858.5, 1861, z) * (D_ < 40)
src = cov * (1 - heal) * (1 - browish) * (O[..., 0] > 38) * (D_ < 26); wide = K.nblur(O, src, 30); mid = K.nblur(O, src, 7)
reg = S(20, 14, D_) * (1 - browish) * cov
tgt = wide.copy(); cheek = np.array([59.5, 18.6, 14.8]); tgt += .42 * np.clip(cheek - tgt, [-3, -4, -3], [14, 6, 6]) * reg[..., None]                       # shadows under and beside the eye: 40 % closer to the cheek
dev = O - wide; dev[..., 0] = np.clip(dev[..., 0], -9, 6); new = tgt + dev * (np.array([.45, .25, .25]) * (1 - .35 * (S(4, 7, D_) * (1 - UPs))[..., None])); new[..., 0] += .5 * pore
O = O * (1 - reg[..., None]) + new * reg[..., None]; fill = K.nblur(O, reg * (1 - heal) * (D_ < 9), 9); O = O * (1 - heal[..., None]) + (fill + np.stack([.9 * pore, 0 * pore, 0 * pore], -1)) * heal[..., None]
up_ = UPs * S(5.0, .5, D_) * (D_ > -3) * reg; lo_ = (1 - UPs) * S(3.0, .3, D_) * (D_ > -3) * reg; O += up_[..., None] * np.array([-4.5, 2.0, -1.0]) + lo_[..., None] * np.array([-2.0, 2.2, -.5])
fold = 4.3 + .9 * np.sin(np.pi * np.clip(TI, 0, 1)) - 1.2 * TI; O[..., 0] -= 5.0 * UPs * np.exp(-((D_ - fold) / .55) ** 2) * S(0.02, .15, TI) * S(1.0, .85, TI) * reg                  # lid crease
jag = .16 * w_(3.0) + .10 * w_(1.4); lash = UPs * S(.95, .20, D_ + jag - .35 * S(.45, .1, TI)) * S(-.75, -.45, D_) * S(1.02, .90, TI); lashl = (1 - UPs) * S(.55, .0, D_ + jag) * S(-.25, -.05, D_) * S(.95, .75, TI) * .38
lk = np.clip(lash * .92 + lashl, 0, 1)[..., None]; O = O * (1 - lk) + np.array([17., 5.5, 5.0]) * lk
wl = S(-.15, -.45, D_) * (D_ < 0) * (D_ > -6); wet = wl[..., None]; O = O * (1 - wet) + np.where(UPs[..., None] > .5, np.array([24., 9., 6.]), np.array([54., 20., 12.])) * wet          # inner lid edge: dark above, moist pink below
k_ = np.clip(G((D_ < 6).astype(np.float32), 2), 0, 1) * reg; nm[..., :2] = nm[..., :2] * (1 - .8 * k_[..., None]) + 127.5 * .8 * k_[..., None]; k2 = .5 * reg * (1 - k_); nm[..., :2] = nm[..., :2] * (1 - k2[..., None]) + 127.5 * k2[..., None]
orm[..., 1] = orm[..., 1] * (1 - k_) + 255 * .56 * k_; orm[..., 1] = orm[..., 1] * (1 - wl) + 255 * .25 * wl

tidy(1)
# ---- hair roots: the even dark band of 05d goes, single fine hairs with an irregular, soft density take its place
sdh, cn_, fn_ = (HL[k].astype(np.float32) for k in ("sd", "cn", "fn")); hl = np.load(CACHE + "/hairline.npz"); az = np.degrees(np.arctan2(x - HC0[0] * 1000, -(y - HC0[1] * 1000))); aa = np.abs(az); shift = 4.2 * np.exp(-(aa / 24) ** 2) - 3.0 * np.exp(-((aa - 47) / 11) ** 2); hang = np.degrees(np.arctan2(x - hl["centre"][0], z - hl["centre"][1])); hrad = np.hypot(x - hl["centre"][0], z - hl["centre"][1]); sdf = (hrad - np.interp(hang, hl["ang"], hl["rad"])) / np.clip(-N[..., 1], .45, 1); hw = S(-30, -50, y) * S(76, 66, np.abs(hang)) * (z > 1850); SDH = (sdh + shift) * (1 - hw) + sdf * hw; yb_ = np.interp(z, [1800, 1812, 1822, 1845, 1852, 1858, 1866, 1875, 1882, 1890, 1900], [-45, -40.5, -38, -37.5, -40, -43, -48.5, -57.5, -65, -72, -80]); wT = S(1895, 1884, z) * S(43, 47, np.abs(x + 8.6)); SDT = (y - yb_) * .8 - 8.0 + 3.0 * S(1884, 1870, z); SDH = SDH * (1 - wT) + SDT * wT          # temples: the front edge measured on round 2 (it followed the photographs), from the forehead corner to the sideburn
zone = cov * np.maximum(S(1856, 1862, z), S(1842, 1848, z) * S(43, 47, np.abs(x + 8.6))) * np.maximum(S(100, 88, aa) * S(-20, -30, y), wT * S(-8, -14, y)) * (1 - S(77.5, 79, np.abs(x + 4.5)) * S(-12, -5, y)); lowf = w_(16.) * 1.5 + w_(6.) * .8; e_ = SDH + lowf
clean = zone * S(-13, -10, SDH); src2 = cov * (SDH < -13) * (SDH > -45) * (O[..., 0] > 52) * ((z > 1884) | ((np.abs(x + 8.6) > 60) & (z > 1836) & (z < 1884) & (D_ > 14) & (O[..., 0] > 56))); far_ = nbs(O, src2, 60); skinf = far_ + np.stack([1.1 * pore - 1.0 * S(-8, 2, SDH), .4 * S(-8, 2, SDH), 0 * x], -1); O = O * (1 - clean[..., None]) + skinf * clean[..., None]
gro = zone * S(1, 11, e_); O = O * (1 - .92 * gro[..., None]) + np.array([15., 5.0, 5.5]) * .92 * gro[..., None]; dens = zone * S(-9.5, 6, e_) ** 1.7
FHm = fields(P / 1000., N).astype(np.float32); UH = K.flow(FHm); O = over(O, K.hairs(dens, UH, 1.9, (5, 10), (.07, .12), (15, 30), .42, .6, 61, (5.0, 7.0), .85)); O = over(O, K.hairs(zone * S(-14, -7, e_) * S(4, -4, e_), UH, .10, (3, 7), (.05, .08), (28, 40), .7, .8, 62, (7.0, 9.0), .7))
nk = clean * S(8, -2, SDH); nm[..., :2] = nm[..., :2] * (1 - .8 * nk[..., None]) + 127.5 * .8 * nk[..., None]; orm[..., 1] = orm[..., 1] * (1 - nk) + 255 * .57 * nk

tidy(2)
# ---- brows: cleared to skin, then drawn again: flatter arch, blunt tails, dark brown single hairs with skin between them at the edges (guide: ref_e)
from scipy.interpolate import PchipInterpolator as Pc
PL = np.load(CACHE + "/photo_layers.npz"); qa = PL["qa"]; mk_ = np.linalg.norm(P - P[PL["mole"][1], PL["mole"][0]], axis=-1)
BR = dict(R=([209, 214, 220, 226, 233, 243, 256, 266, 273, 278, 282], [233.5, 230.5, 228, 226, 224.3, 222.8, 222.4, 223.2, 225.6, 229, 233], [4.5, 6.5, 8, 9.3, 10.4, 11.4, 11.9, 11.6, 10.6, 9, 7]), L=([301, 306, 313, 326, 343, 359, 372, 381, 387, 391], [229, 224.5, 220.8, 218.6, 217.8, 217.8, 218.8, 220.2, 222, 224.5], [7.5, 9.5, 11.2, 11.8, 11.6, 10.8, 9.6, 8, 6.3, 4.2]))
vb, ends, lat = np.full((SZ, SZ), 9., np.float32), np.full((SZ, SZ), -9., np.float32), np.zeros((SZ, SZ), np.float32)
for s_, (bx, bt, bh) in BR.items():
    m = (x < 0 if s_ == "R" else x > 0) & cov & (y < -40) & (z > 1845); q0 = qa[..., 0].clip(bx[0], bx[-1]); v_ = (qa[..., 1] - Pc(bx, bt)(q0) - (2.7 if s_ == "R" else 1.7)) / np.maximum(.92 * Pc(bx, bh)(q0), 1); e2 = np.minimum(qa[..., 0] - bx[0], bx[-1] - qa[..., 0]); vb = np.where(m, v_, vb); ends = np.where(m, e2, ends); lat = np.where(m, ((bx[-1] - qa[..., 0]) if s_ == "R" else (qa[..., 0] - bx[0])) / 1.44, lat)
zoneb = cov * S(1854, 1857, z) * S(1889, 1884, z) * S(-42, -48, y) * S(3, 7, D_) * S(2.6, 3.4, mk_) * S(70, 62, np.abs(x + 8.6)) * S(1, -4, y - yb_); srcb = cov * S(1878, 1884, z) * (z < 1908) * (O[..., 0] > 54) * (y < -50) * (np.abs(x + 8.6) < 62); lidb = cov * (D_ > 1.5) * (D_ < 6) * UP * (O[..., 0] > 44)
ft, lt = nbs(O, srcb, 60), K.nblur(O, lidb, 24); cf = S(.02, .12, G(lidb.astype(np.float32), 24))[..., None]; lt = lt * cf + (ft + np.array([-1.5, 1.0, -.5])) * (1 - cf); wv = S(1866, 1857, z)[..., None]; bs = ft * (1 - wv) + (.55 * lt + .45 * ft) * wv; bs[..., 0] += 1.1 * pore; O = O * (1 - zoneb[..., None]) + bs * zoneb[..., None]
nb = .10 * w_(9.) + .07 * w_(3.); body = S(-.10, .30, vb + nb) * S(1.12, .74, vb + nb) * S(-2, 5, ends); body *= .62 + .38 * S(0, 9, lat); sgx = np.where(x < -8.6, -1., 1.); inn_, out_ = S(9, 1, lat), S(22, 40, lat); FBm = np.stack([sgx * (1 - .75 * inn_), 0 * x, .34 * (1 - out_) + .9 * inn_ - .38 * out_ + .55 * (.55 - np.clip(vb, 0, 1))], -1).astype(np.float32); UB = K.flow(FBm)
O[..., 0] -= 9.5 * G(body, 4); O[..., 1:] -= G(body, 4)[..., None] * np.array([3.5, 2.0])
O = over(O, K.hairs(body ** 1.2, UB, 1.9, (5, 9), (.09, .15), (17, 29), .24, .30, 71, (5.0, 6.5), .86)); O = over(O, K.hairs(body, UB, .8, (4.5, 8), (.07, .11), (26, 38), .30, .35, 72, (6.0, 9.0), .8)); O = over(O, K.hairs(np.clip(G(body, 7) * 1.4, 0, 1) * (1 - body), UB, .22, (3, 6), (.06, .09), (26, 40), .45, .5, 73, (6.5, 8.5), .7))
nz_b = np.clip(zoneb, 0, 1); nm[..., :2] = nm[..., :2] * (1 - .85 * nz_b[..., None]) + 127.5 * .85 * nz_b[..., None]; orm[..., 1] = orm[..., 1] * (1 - nz_b) + 255 * (.57 + .08 * body) * nz_b
tidy(3)
# ---- nose: even skin instead of the projected shadow, nostrils where the dimples are
L1 = O[..., 0].copy(); CX = -8.6; ax_ = np.abs(x - CX); sg_ = np.where(x < CX, -1., 1.).astype(np.float32); front = cov & (y < -80)
und = S(-.02, -.40, N[..., 2]) * (z > 1791.5) * S(1812, 1801, z) * (ax_ < 26) * (y < -100); tipf = S(-123.5, -126, y) * (z > 1791.5) * (z < 1822) * (ax_ < 22); wing = (z > 1800.5) * (z < 1822) * S(27, 24, ax_) * (y < -104); nose = np.clip(np.maximum.reduce([und, tipf, wing]), 0, 1); low_ = nose * S(1813, 1806, z)
sn = K.nblur(O, nose * S(1808, 1811, z) * S(1826, 1822, z) * (O[..., 0] > 50), 40); ud = S(-.05, -.75, N[..., 2]); tone = sn + np.stack([1.1 * pore - 8.0 * ud, 1.2 + 1.5 * ud, 0 * x - .3], -1); low_ = np.clip(G(low_, 1.2), 0, 1); O = O * (1 - low_[..., None]) + tone * low_[..., None]
nost = np.zeros((SZ, SZ), np.float32)
for sx in (-1, 1):
    dx_, dy_ = x - (CX + sx * 10.9), y + 119.0; a_ = np.radians(28) * sx; al, ac = dx_ * np.sin(a_) + dy_ * np.cos(a_), dx_ * np.cos(a_) - dy_ * np.sin(a_); nost = np.maximum(nost, S(1.25, .70, np.sqrt((al / 5.0) ** 2 + (ac / 2.7) ** 2)) * und)
O = O * (1 - .94 * nost[..., None]) + np.array([13., 9., 6.]) * .94 * nost[..., None]

tidy(4)
# ---- lips: thin upper lip, defined lower edge, muted rose
zm = np.interp(x, [-41, -35, -30, -25, -20, -15, -10, -5, 0, 5, 10, 15, 20, 23], [1781.6, 1781.2, 1780, 1779, 1778.2, 1777.8, 1777.7, 1777.9, 1778.6, 1779.5, 1780.7, 1782, 1783.2, 1783.6]); t_ = np.clip(1 - ((x + 9) / 28.5) ** 2, 0, 1); ed = .22 * w_(5.0)
zl = zm - 8.2 * t_ ** .75; zu = zm + 4.4 * t_ ** .8 + .7 * np.exp(-((ax_ - 5.5) / 3.) ** 2) - .5 * np.exp(-(ax_ / 2.2) ** 2); mz = front * (z > 1762) * (z < 1792) * S(32, 29, np.abs(x + 9)) * (N[..., 2] > -.8)
oldlip = cov * front * S(1763, 1765, z) * S(1788, 1786, z) * S(34, 31, np.abs(x + 9)); clean_l = oldlip * np.maximum(S(20.5, 24, G(O[..., 1], 1.5)), S(1786, 1784, z) * S(1764, 1767, z) * S(25, 29, 60 - np.abs(O[..., 0] - 58) * 2) * .0)
ring_ = cov * front * (z > 1756) * (z < 1772) * (O[..., 0] > 50) * (O[..., 1] < 20.5) * (np.abs(x + 9) < 34); sk_l = K.nblur(O, ring_, 34) + np.stack([1.1 * pore, 0 * x, 0 * x], -1); O = O * (1 - clean_l[..., None]) + sk_l * clean_l[..., None]
wr = G(rng.standard_normal((SZ, SZ)), (5.5, .9)).astype(np.float32); wr /= wr.std()          # fine creases across the lips (texture rows run across the mouth)
lo_l = mz * S(-.35, .35, z - zl + ed) * S(.3, -.3, z - zm); up_l = mz * S(.45, -.45, z - zu + 1.4 * ed) * S(-.3, .3, z - zm); vv = np.clip((z - zl) / np.maximum(zm - zl, .5), 0, 1); lipm = np.clip(lo_l + up_l, 0, 1) * S(.02, .22, t_)
lc_l = np.stack([49.5 + 4.0 * np.sin(np.pi * vv) - 3.5 * vv + 1.3 * wr, 22.0 + 1.5 * vv + .3 * wr, 10.5 + 0 * x], -1); lc_u = np.stack([45.5 + 1.0 * wr, 21.0 + .3 * wr, 10.0 + 0 * x], -1); lc_ = lc_l * lo_l[..., None] + lc_u * (1 - lo_l[..., None]); O = O * (1 - .92 * lipm[..., None]) + lc_ * .92 * lipm[..., None]
O[..., 0] -= mz * 4.0 * np.exp(-((z - zl + 1.6) / 1.5) ** 2) * t_ ** .5; mline = mz * np.exp(-((z - zm) / .55) ** 2) * S(-.02, .10, t_ + .05) * .9; O = O * (1 - mline[..., None]) + np.array([15., 11., 6.]) * mline[..., None]

tidy(5)
# ---- beard: density read from the photographs (low frequency), then drawn again hair by hair: brown, some golden, skin between them
O1 = lab(load("head1_base.png")); M1 = np.load(CACHE + "/head_masks.npz")["beard"] / 255.; earz = S(77.5, 79, np.abs(x + 4.5)) * S(1770, 1780, z) * S(-12, -5, y); shirt = HL["shirt"] / 255.
Lb = K.nblur(O1[..., 0], cov * 1., 5); Lw = K.nblur(O1[..., 0], cov * 1., 17); r0 = np.clip((54.5 - Lb) / 25., 0, 1); r1 = np.clip((55 - Lw) / 25., 0, 1); below = np.maximum(S(-.25, -.55, N[..., 2]) * S(1768, 1755, z), S(1738, 1730, z)); rho = r0 * (1 - below) + r1 * below
rho *= S(1712, 1722, z) * (1 - shirt) * (1 - earz) * S(10, 0, y - 0) * cov; sideb = S(1800, 1812, z); rho = rho * (1 - sideb) + sideb * S(-1, 10, (y - yb_) + 1.2 * w_(5)) * S(-3, -8, y) * S(1851, 1845, z) * (1 - earz) * cov * np.interp(z, [1806, 1830, 1850], [.92, .72, .78])
rho *= 1 - S(1796, 1801, z) * S(60, 54, np.abs(x + 8.6)) * front                                                  # not in the fold beside the nose
mst = front * S(1799, 1795.5, z) * (z > zu - .5) * S(28, 22, ax_) * (1 - nose) * (.42 + .58 * S(2.0, 6.0, ax_)) * (.94 + .06 * w_(6)); rho = np.maximum(rho, .88 * mst); rho *= (1 - nose) * (1 - np.clip(lo_l * 1.2, 0, 1)) * (1 - .55 * up_l * S(-1.5, 2.5, zu - z)); rho = np.clip(rho, 0, 1); bare_ = np.clip(G(rho, 9) * 7, 0, 1) * np.clip(1 - .9 * lipm, 0, 1) * (1 - nose)
skb = np.stack([57.5 + 1.0 * pore, 17.0 + 0 * x, 14.0 + 0 * x], -1); sm = G(rho, 3)[..., None]; skb += sm * np.array([-25.0, -8.0, -5.5]); skb[..., 0] -= 6.5 * G(mst, 3); O = O * (1 - bare_[..., None]) + skb * bare_[..., None]
FBe = np.stack([np.where(front & (z > 1776) & (ax_ < 40), sg_ * (.75 * S(1, 7, ax_)), -.12 * sg_), -.35 + 0 * x, -1 + 0 * x], -1).astype(np.float32); UBe = K.flow(FBe)
for q_, (d_, le_, wd_, Lr_, ab_) in enumerate(((.85, (3.5, 7.5), (.13, .21), (10, 20), (3.5, 4.0)), (.30, (3.5, 7.0), (.11, .17), (24, 36), (6.0, 8.0)), (.055, (3.0, 6.5), (.09, .13), (40, 50), (8.0, 14.0)))): O = over(O, K.hairs(rho ** 1.15, UBe, d_, le_, wd_, Lr_, .45, .9, 81 + q_, ab_, .84))
O = over(O, K.hairs(np.clip(G(rho, 12) * 1.3, 0, 1) * (1 - rho) * (1 - nose) * (1 - lipm) * (1 - earz) * S(1712, 1722, z) * S(1812, 1804, z), UBe, .16, (2.5, 5), (.06, .10), (22, 36), .6, .9, 85, (6., 8.), .75))
nb_ = np.clip(np.maximum.reduce([bare_, low_, lipm, clean_l]), 0, 1); nm[..., :2] = nm[..., :2] * (1 - .9 * nb_[..., None]) + 127.5 * .9 * nb_[..., None]; orm[..., 1] = orm[..., 1] * (1 - nb_) + 255 * (.56 + .16 * rho - .02 * lipm) * nb_
# the underside of the nose leans its normals forward, so it falls off softly instead of going black
Jp = np.linalg.pinv(K.J[und > .01]); Tn, Bn = nz(Jp[..., 0]), nz(-Jp[..., 1]); dl_ = np.array([0, -.75, .45]); u_ = und[und > .01][:, None]; ad = np.stack([(Tn * dl_).sum(-1), (Bn * dl_).sum(-1)], -1) * u_ * (1 - .7 * nost[und > .01][:, None]); nxy = nm[und > .01][:, :2] / 127.5 - 1 + ad; nn2 = nz(np.concatenate([nxy, np.full((len(nxy), 1), .85)], 1)); nm[und > .01] = nn2 * 127.5 + 127.5
MAPS_B = dict(beard=(rho * (1 - front * (z > zl - 3.5) * (z < zm + .4) * (np.abs(x + 9) < 27)) * 255).astype(np.uint8), beard_dir=FBe.astype(np.float16))
MAPS_T = dict(temple=(np.clip(zone * wT * S(-3, 3, e_), 0, 1) * 255).astype(np.uint8), temple_dir=(np.stack([0 * x, .85 + 0 * x, .25 + 0 * x], -1)).astype(np.float16))
MAPS = dict(brow=(body * 255).astype(np.uint8), brow_dir=FBm.astype(np.float16))

tidy(6)
# ---- skin: a little more blood in nose, cheeks and ears, forehead less pale and less yellow, pores in relief and roughness
sk = cov * (1 - shirt) * S(34, 46, O[..., 0]) * (1 - lipm) * (D_ > 1); bl = lambda c, r: np.exp(-((P - np.array(c)) ** 2 / np.array(r) ** 2).sum(-1)); ck = np.maximum(bl((-50, -92, 1816), (19, 30, 15)), bl((33, -92, 1818), (19, 30, 15))); ntip = bl((-8.6, -134, 1806), (17, 22, 14)); fh = S(1872, 1886, z) * front; O[..., 1] += sk * (2.0 * ck + 2.2 * ntip + 3.0 * earz + 1.3 * fh); O[..., 2] += sk * (-.4 * ck - .4 * ntip - .8 * fh); O[..., 0] -= sk * (.8 * ck + 1.0 * ntip + 1.0 * earz + .9 * fh); mott = w_(14) * .5 + w_(5) * .35; O[..., 1] += sk * .55 * mott; O[..., 0] += sk * .30 * pore * S(1862, 1868, z)
hp = G(pore, .7); hp /= hp.std(); gy_, gx_ = np.gradient(hp * sk * (1 - rho)); f_ = 127.5 * .050; nm[..., 0] -= gx_ * f_; nm[..., 1] += gy_ * f_; tz = np.maximum(ntip, .7 * bl((-8.6, -108, 1890), (38, 40, 18))); orm[..., 1] += 255 * sk * (.028 * np.clip(pore, -2, 2) + .02 * mott - .045 * tz) * (1 - rho)

base = rgb(O)
tidy(7)
# ---- 2. eye tiles, 10 px per mm: sclera darker towards the corners and under the lids, brown iris, the catchlight comes from the light on the corneal bulge
yy, xx = np.mgrid[0:SZ, 0:SZ]
for s_ in "RL":
    tx, ty = E[s_ + "_tile"]; ring, NU, pu = E[s_ + "_ring"], int(E[s_ + "_NU"]), E[s_ + "_pup"]; sl = (slice(max(0, int(ty) - 174), min(SZ, int(ty) + 174)), slice(max(0, int(tx) - 174), min(SZ, int(tx) + 174))); X = (xx[sl] + .5 - tx) / PXE; Z = -(yy[sl] + .5 - ty) / PXE; q = np.stack([X + pu[0], Z + pu[1]], -1)
    n = len(ring); t = np.linspace(0, n, n * 12 + 1)[:-1]; dense = np.stack([np.interp(t, np.arange(n + 1), np.r_[ring[:, k], ring[0, k]]) for k in (0, 1)], 1); u_ = t <= NU; du = cKDTree(dense[u_]).query(q)[0]; dl = cKDTree(dense[~u_]).query(q)[0]; inn, outc = (ring[NU], ring[0]) if s_ == "R" else (ring[0], ring[NU]); di, do = np.linalg.norm(q - inn, axis=-1), np.linalg.norm(q - outc, axis=-1)
    inside = cv2.fillPoly(np.zeros(X.shape, np.uint8), [np.round(np.stack([(dense[:, 0] - pu[0]) * PXE + tx - sl[1].start, ty - sl[0].start - (dense[:, 1] - pu[1]) * PXE], 1)).astype(np.int32)], 1) > 0; du = np.where(inside, du, -du * (du < dl)); dl = np.where(inside, dl, 0)
    r = np.hypot(X, Z) / IR; an = np.degrees(np.arctan2(Z, X)) % 360; rg = np.random.default_rng(17 if s_ == "R" else 18); f1 = gaussian_filter(rg.standard_normal(720), 1.6, mode="wrap"); f1 /= f1.std(); f2 = gaussian_filter(rg.standard_normal(720), 6, mode="wrap"); f2 /= f2.std(); fib = np.interp(an, np.arange(0, 360, .5), f1); fib2 = np.interp(an + 6 * r, np.arange(0, 360, .5), f2, period=360)
    nse = gaussian_filter(rg.standard_normal(X.shape), 2.2); nse /= nse.std(); crn = np.exp(-(np.minimum(di, do) / 4.0) ** 2)
    sL = 68 - 12 * S(1.2, 2.6, r) - 14 * crn + .5 * nse; sA = 3.0 + 3.5 * S(1.4, 2.6, r) + 5 * crn; sB = 5.0 + 1.5 * S(1.4, 2.6, r)
    v = gaussian_filter(rg.standard_normal(X.shape), (1.0, 5.0)); v /= v.std(); ve = S(1.6, 2.6, np.abs(v)) * S(1.5, 2.3, r) * .5; sL -= 4 * ve; sA += 5 * ve
    car = S(3.4, 1.6, di + .15 * nse); sL = sL * (1 - car) + (50 + 1.5 * nse) * car; sA = sA * (1 - car) + 19 * car; sB = sB * (1 - car) + 11 * car
    col = S(.30, .44, r) * S(.78, .50, r); iL = 18.5 + 5.0 * col + (2.6 * fib + 2.0 * fib2) * S(.36, .5, r) * S(1.0, .75, r) - 9 * S(.80, .99, r); iA = 4.6 + 1.2 * col + .4 * fib2; iB = 6.6 + 3.2 * col - 4 * S(.8, 1, r) + .6 * fib2; pup = S(.375, .335, r); iL = iL * (1 - pup) + 3.5 * pup; iA *= 1 - pup; iB *= 1 - pup
    wi = S(1.055, .955, r); L_ = np.stack([sL * (1 - wi) + iL * wi, sA * (1 - wi) + iA * wi, sB * (1 - wi) + iB * wi], -1)
    shu = np.exp(-(np.maximum(du, 0) / 2.1) ** 1.3); shl = np.exp(-np.maximum(dl, 0) / .7); L_[..., 0] *= (1 - .60 * shu) * (1 - .22 * shl); L_[..., 1] += 2.0 * shu * (1 - wi)
    ca = .0 * S(1.25, .75, np.hypot((X + 1.75) / .50, (Z - 1.15) / .58)); L_ = L_ * (1 - ca[..., None]) + np.array([90., 0, 0]) * ca[..., None]
    base[sl] = rgb(L_.astype(np.float32)); nm[sl] = (127.5, 127.5, 255); orm[sl + (0,)] = 255; orm[sl + (1,)] = 255 * (.30 * (1 - wi) + .17 * wi); orm[sl + (2,)] = 0
save(base, "head_base.png"); save(orm, "head_orm.png"); save(nm, "head_normal.png")
np.savez_compressed(CACHE + "/strand_maps.npz", **MAPS, **MAPS_B, **MAPS_T)
