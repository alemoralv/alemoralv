"""Step 12a (Blender), round 2. The hands of the source avatar are stretched flat. The four fingers of each hand are bent in the bind pose along one smooth
curve (knuckle, middle joint, end joint), a little more from index to little finger, the two hands not quite alike. The thumb keeps its shape.
Original positions are kept in work/cache/hands_orig.npz, so the step can be repeated."""
import bpy, os, numpy as np
CA = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\cache"; b = bpy.data.objects["char1"]; me = b.data; arm = bpy.data.objects["Armature"]; n = len(me.vertices)
if not os.path.exists(CA + r"\hands_orig.npz"): a = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", a); np.savez(CA + r"\hands_orig.npz", co=a.reshape(-1, 3))
Z = dict(np.load(CA + r"\hands_orig.npz")); co = Z["co"].astype(float); assert len(co) == n
if "n" not in Z: me.vertices.foreach_set("co", Z["co"].ravel()); me.update(); a = np.empty(len(me.loops) * 3, np.float32); me.loops.foreach_get("normal", a); Z["n"] = a.reshape(-1, 3); np.savez(CA + r"\hands_orig.npz", **Z)
_, w = np.unique(np.round(co, 5), axis=0, return_inverse=True); w = w.ravel(); T = np.array([p.vertices[:] for p in me.polygons]); wt = w[T]; m = w.max() + 1; cm = np.zeros((m, 3)); cm[w] = co
E = np.unique(np.sort(np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]]]), 1), axis=0); S = lambda a, c, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (c - a), 0, 1))
def comps(mask):
    p = np.arange(m)
    def f(i):
        while p[i] != i: p[i] = p[p[i]]; i = p[i]
        return i
    for a, c in E[mask[E].all(1)]:
        a, c = f(a), f(c)
        if a != c: p[a] = c
    ids = np.where(mask)[0]; return ids, np.array([f(i) for i in ids])
JOINT = ((.088, .020, 24.), (.138, .014, 30.), (.178, .011, 16.)); GAIN = dict(Left=1.0, Right=.90)          # place along the hand (m), half width, degrees for the middle finger
res = {}; new = cm.copy(); rot = np.zeros(m); axis = np.tile([0., 0, 1], (m, 1))
for s_, sg, cut in (("Left", 1, .112), ("Right", -1, .102)):
    H = np.array(arm.data.bones[s_ + "Hand"].head_local); reg = (cm[:, 0] * sg > .33) & (cm[:, 2] < H[2] + .03); tip = cm[reg][cm[reg][:, 2].argmin()]; u = (tip - H) / np.linalg.norm(tip - H); q = cm - H; s = q @ u
    ids, r = comps(reg & (s > cut)); k, c = np.unique(r, return_counts=True); big = k[c.argmax()]; fing = np.zeros(m, bool); fing[ids[r == big]] = True; thumb = np.zeros(m, bool); thumb[ids[r != big]] = True
    P = q[fing & (s > .14) & (s < .19)]; P = P - np.outer(P @ u, u); ev, V = np.linalg.eigh(np.cov(P.T)); v = V[:, 2]; v = v - u * (v @ u); v /= np.linalg.norm(v); v *= np.sign(v[1]); nn = np.cross(u, v); nn /= np.linalg.norm(nn); nn *= -np.sign(nn[0]) * sg      # v: index -> little finger, nn: towards the body
    a, h = q @ v, q @ nn; fs = np.where(fing)[0]; lo, hi = np.percentile(a[fs][s[fs] > .14], [1, 99]); bins = np.linspace(.05, .24, 20); c0 = np.array([np.median(h[(reg & ~thumb & (np.abs(s - x) < .008) & (a > lo - .005))]) if (reg & ~thumb & (np.abs(s - x) < .008) & (a > lo - .005)).any() else np.nan for x in bins]); ok = np.isfinite(c0); c0 = np.interp(bins, bins[ok], c0[ok])
    gain = GAIN[s_] * (.80 + .42 * np.clip((a - lo) / (hi - lo), 0, 1)); W = np.where(fing, 1., np.where(thumb, 0., S(lo - .014, lo + .010, a))) * reg
    g = np.linspace(0, .26, 521); th = sum(np.radians(d) * S(x - wd, x + wd, g) for x, wd, d in JOINT); ds = g[1] - g[0]
    out = []
    for i in np.where(reg & (W > 0) & (s > .06))[0]:
        t = th * gain[i] * W[i]; cs = np.concatenate([[0], np.cumsum((np.cos(t[1:]) + np.cos(t[:-1])) / 2) * ds]); sn = np.concatenate([[0], np.cumsum((np.sin(t[1:]) + np.sin(t[:-1])) / 2) * ds]); tt = np.interp(s[i], g, t); x, y = np.interp(s[i], g, cs), np.interp(s[i], g, sn); base = np.interp(s[i], bins, c0); hh = h[i] - base
        rot[i] = tt; axis[i] = np.cross(u, nn); new[i] = H + a[i] * v + (x - np.sin(tt) * hh) * u + (y + np.cos(tt) * hh + base) * nn; out.append(np.linalg.norm(new[i] - cm[i]))
    web = reg & (s > .062) & (s < .130) & (a < lo + .016) & ~(thumb & (s > cut + .012)); e2 = E[web[E].any(1)]; dp = new - cm      # the web between thumb and index finger: spread the bend over the skin there
    for _ in range(40):
        sm, ct = np.zeros((m, 3)), np.zeros(m); np.add.at(sm, e2[:, 0], dp[e2[:, 1]]); np.add.at(ct, e2[:, 0], 1); np.add.at(sm, e2[:, 1], dp[e2[:, 0]]); np.add.at(ct, e2[:, 1], 1); dp[web] += .5 * (sm[web] / np.maximum(ct[web], 1)[:, None] - dp[web])
    new = cm + dp
    res[s_] = dict(u=u.round(3).tolist(), v=v.round(3).tolist(), n=nn.round(3).tolist(), width_mm=[round(lo * 1e3), round(hi * 1e3)], fingers=int(fing.sum()), thumb=int(thumb.sum()), moved=len(out), max_mm=round(max(out) * 1e3, 1), centre=[round(x * 1e3) for x in c0[::4]])
me.vertices.foreach_set("co", new[w].astype(np.float32).ravel()); me.update()
# stored normals turn with the skin: rotation between the smooth normals before and after
def sn(P): f = np.cross(P[wt[:, 1]] - P[wt[:, 0]], P[wt[:, 2]] - P[wt[:, 0]]); N = np.zeros((m, 3)); [np.add.at(N, wt[:, k], f) for k in range(3)]; return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
A, B_ = sn(cm), sn(new); lw = w[T.ravel()]; N = Z["n"].astype(float).copy(); mv = np.linalg.norm(new - cm, axis=1)[lw] > 1e-6; a_, b_, x = A[lw][mv], B_[lw][mv], N[mv]; ax = np.cross(a_, b_); c = (a_ * b_).sum(1, keepdims=True)
N[mv] = x * c + np.cross(ax, x) + ax * (ax * x).sum(1, keepdims=True) / np.maximum(1 + c, .05); N[mv] /= np.maximum(np.linalg.norm(N[mv], axis=1, keepdims=True), 1e-9); me.normals_split_custom_set(N.astype(np.float32).tolist())
# triangles turned over by the bend
fn = lambda P: np.cross(P[wt[:, 1]] - P[wt[:, 0]], P[wt[:, 2]] - P[wt[:, 0]]); A0, A1 = fn(cm), fn(new); res["areas_shrunk_below_30pct"] = int((np.linalg.norm(A1, axis=1) < .3 * np.linalg.norm(A0, axis=1))[np.linalg.norm(A0, axis=1) > 1e-9].sum()); result = res
