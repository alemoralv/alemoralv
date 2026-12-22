"""Step 26 (system Python), round 3. The landmark table and overlay sheets again, round 2 beside round 3 (review/round3). Needs 25 and the registered web
renders of both exports.   usage: python 26_face_review_round3.py <folder with m8_f?.png (round 2) and m11_f?.png (round 3)>"""
import sys, os, json, pickle, glob, numpy as np, cv2
SH = sys.argv[1]; R = "C:/Users/alexm/projects/ALEMORALV/blender/avatar"; D = R + "/work/cache/face_review"; OUT = R + "/review/round3"; sys.path[:0] = [D, R + "/scripts"]
old = pickle.load(open(D + "/meas.pkl", "rb")); oldpup = json.load(open(D + "/pup.json")); FJ = json.load(open(D + "/web/fit.json"))
# lip lines are paint, not mesh: read on the registered renders (photo pixels, y)
LIP = dict(a=dict(moum=347.5, lipb=359.5), b=dict(moum=447.6, lipb=463.8)); LIP2 = dict(a=dict(moum=347.0, lipb=362.5), b=dict(moum=446.4, lipb=466.7))
# measuring code of round 2, run on the round 3 head
src = open(D + "/meas.py", encoding="utf8").read().replace("import sys; sys.argv=['x','x','']", "", 1); src = src.replace("from ov import *", "from ov import *\nF = np.load(CACHE + '/face_fit_r3.npz')"); a, b = src.split("res={}"); loop = b.split("P=pts('a',1); print('projected after a'")[0]
loop = loop.replace("Af=pts(v,1);", "Af=pts(v,1); [Af.__setitem__(k_, np.array([Af[k_][0], y_])) for k_, y_ in LIP.get(v, {}).items()];")
import io, contextlib; sys.argv = ["x", "x", ""]; ns = {"__name__": "m", "LIP": LIP}
with contextlib.redirect_stdout(io.StringIO()) as log: exec(a + "res={}" + loop, ns)
new, pts, PH = ns["res"], ns["pts"], ns["PH"]
j = lambda Q, v: {k: [float(t) for t in Q[k]] for k in ("pupR", "pupL", "mouR", "mouL")} | {"moum": [float(Q["moum"][0]), LIP[v]["moum"]]}; pup3 = {v: j(pts(v, 1), v) for v in "ab"}
class Fr:
    def __init__(s, a, b): a, b = np.array(a, float), np.array(b, float); s.o = (a + b) / 2; d = b - a; s.pd = np.hypot(*d); s.u = d / s.pd; s.w = np.array([-s.u[1], s.u[0]])
    def __call__(s, p): r = np.asarray(p, float) - s.o; return np.array([r @ s.u, r @ s.w]) / s.pd
T = {v: {k: [new[v][0][k], old[v][2].get(k), new[v][2].get(k)] for k in new[v][0]} for v in "ab"}
HAIR = dict(a=[(296, 130), (296, 129), (296, 126)], b=[(190, 152), (190, 149), (190, 146)])          # hand readings: photo, round 2, round 3 (half density of the fringe); ref_b round 3 is filled below
g3 = cv2.imread(SH + "/m11_fb.png"); g2 = cv2.imread(SH + "/m8_fb.png"); fb = FJ["fb"]
def edge(im, x): c = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 3).astype(float); X = int((x - fb["box"][0]) * fb["sc"]); y0, y1 = [int((q - fb["box"][1]) * fb["sc"]) for q in (120, 200)]; p = c[y0:y1, X - 6:X + 7].mean(1); return ((np.where(p > (p.min() + p.max()) / 2)[0][0] + y0) / fb["sc"] + fb["box"][1])
e2, e3 = edge(g2, 190), edge(g3, 190); HAIR["b"][2] = (190, 149 + e3 - e2); print("hairline ref_b: round 2 edge %.1f, round 3 edge %.1f" % (e2, e3))
for v in "ab":
    p2 = oldpup[v]["after"]; h = [-Fr(*q)(p)[1] for q, p in zip((oldpup[v]["photo"], p2, [pup3[v]["pupR"], pup3[v]["pupL"]]), HAIR[v])]; T[v]["pupil line up to hairline (centre)"] = h
BROW = {"brow top above pupil, viewer-left": (.284, .280, .253), "brow top above pupil, viewer-right": (.301, .301, .279), "brow length, viewer-left": (.782, .762, .783), "brow length, viewer-right": (.938, .911, .872)}
for k, t in BROW.items(): T["a"][k] = list(t)
f = lambda x: "-" if x is None or not np.isfinite(x) else "%.3f" % x; pc = lambda x, p: "-" if x is None or not np.isfinite(x) else "%+.1f %%" % (100 * (x / p - 1)); rows = []; W = []
for k in dict.fromkeys(list(T["a"]) + list(T["b"])):
    L = [T[v][k] for v in "ab" if k in T[v]]; m = [np.mean([t[i] for t in L]) if all(t[i] is not None for t in L) else np.nan for i in range(3)]; c = [f(t[i]) for v in "ab" for t in [T[v].get(k, [None] * 3)] for i in range(3)]; rows.append("| %s | %s | %s | %s | **%s** | %s |" % (k, " | ".join(c), f(m[0]), pc(m[1], m[0]), pc(m[2], m[0]), "-" if not np.isfinite(m[1] * m[2]) else "%+.1f %%" % (100 * (m[2] - m[1]) / m[0]))); W.append((k, 100 * (m[1] / m[0] - 1), 100 * (m[2] / m[0] - 1), 100 * (m[2] - m[1]) / m[0]))
n2, n3 = (sum(abs(w[i]) <= 3 for w in W) for i in (1, 2)); mov = sorted((w for w in W if abs(w[3]) > .5), key=lambda w: -abs(w[3])); lip2 = {v: Fr(*oldpup[v]["after"]) for v in "ab"}
print("within 3 %%: round 2 %d, round 3 %d of %d" % (n2, n3, len(W))); [print("  changed %+.1f %%  %s (%.1f -> %.1f)" % (w[3], w[0], w[1], w[2])) for w in mov]
open(OUT + "/face_landmarks.md", "w", encoding="utf8").write("""# Face landmarks, round 2 against round 3

Unit: distance between the pupils (PD) = 1, along and across the pupil line of each picture, cameras fitted to the photos as in round 2. Percentages are deviations from the photo; "moved" is round 3 minus round 2. Mean = ref_a and ref_b.

| Ratio | ref_a photo | ref_a round 2 | ref_a round 3 | ref_b photo | ref_b round 2 | ref_b round 3 | photo mean | round 2 vs mean | round 3 vs mean | moved |
|---|---|---|---|---|---|---|---|---|---|---|
""" + "\n".join(rows) + f"""

Within 3 % of the photo mean: round 2 {n2} of {len(W)}, round 3 {n3} of {len(W)}.

- Skin mesh: 9,474 of the 10,133 round 2 vertices were found again on the round 3 head. Outside the eyes and the nose bridge and tip, none of them moved (0.000 mm). Of the 659 others, 654 lie in the eye region that was cut out and rebuilt, 5 could not be matched. Small changes at ear lobe and chin come from the pupil line, which tilts by 0.4 degrees less.
- Outer eye corners come from the new lids, which are 0.9 and 1.5 mm shorter at the outside.
- The hairline edge reads about 2 mm higher than in round 2: the even fringe is now sparse single hairs, so the visible edge is the hair behind them.
- Pupils: the viewer-right pupil went down 0.4 mm so that both sit centred in their openings. The unit itself changes with it, by less than 0.1 %.
- Brows are lower on purpose (arch flattened after ref_e). In ref_a, the one neutral photo, they were closer to the photo before.
- Mouth line and lower lip edge are paint. Round 3 is read on the registered renders (error about 1 px). The round 2 column kept the fitted mesh landmark; read the same way, round 2 was at y {LIP2['a']['moum']} / {LIP2['a']['lipb']} px in ref_a and {LIP2['b']['moum']} / {LIP2['b']['lipb']} px in ref_b, against {PH['a']['moum'][1]} / {PH['a']['lipb'][1]} and {PH['b']['moum'][1]} / {PH['b']['lipb'][1]} in the photos and {LIP['a']['moum']} / {LIP['a']['lipb']} and {LIP['b']['moum']} / {LIP['b']['lipb']} now.
- Hairline and brows are read by hand or at half density on gridded crops (error about 1.5 px, 1.5 % of PD).
- Widths are the skin outline. The new beard hairs stand 2 to 4 mm outside it.
""")
# overlays: photo | render | 50 % | outline
def sim(P, Q): P, Q = np.array(P, float), np.array(Q, float); p, q = P.mean(0), Q.mean(0); a = (P - p) @ [1, 1j]; b = (Q - q) @ [1, 1j]; z = (np.conj(a) @ b) / (np.conj(a) @ a); m = np.array([[z.real, -z.imag], [z.imag, z.real]]); return np.c_[m, q - m @ p]
def lab(i, t): cv2.rectangle(i, (0, 0), (14 + 13 * len(t), 34), (0, 0, 0), -1); cv2.putText(i, t, (8, 25), cv2.FONT_HERSHEY_SIMPLEX, .72, (255, 255, 255), 1, cv2.LINE_AA); return i
VIEW = dict(a=(150, 45, 440, 465), b=(0, 85, 400, 605)); KS = ("pupR", "pupL", "mouR", "mouL", "moum")
for v in "ab":
    x0, y0, x1, y1 = VIEW[v]; k = 1200 / (y1 - y0); w = int((x1 - x0) * k); ph = cv2.imread(glob.glob(R + "/src/refs/ref_%s_*" % v)[0]); A = np.array([[k, 0, -x0 * k], [0, k, -y0 * k]], np.float32); P = cv2.warpAffine(ph, A, (w, 1200), flags=cv2.INTER_CUBIC); im = cv2.imread(f"{SH}/m11_f{v}.png"); q = FJ["f" + v]; s = q["sc"]
    M = np.r_[A, [[0, 0, 1]]] @ np.r_[sim([pup3[v][n] for n in KS], [PH[v][n] for n in KS]), [[0, 0, 1]]] @ np.array([[1 / s, 0, q["box"][0]], [0, 1 / s, q["box"][1]], [0, 0, 1]]); I = cv2.warpAffine(im, M[:2].astype(np.float32), (w, 1200), flags=cv2.INTER_CUBIC, borderValue=(245, 250, 248))
    e = cv2.dilate(cv2.Canny(cv2.GaussianBlur(cv2.cvtColor(I, cv2.COLOR_BGR2GRAY), (0, 0), 3.2), 14, 38), np.ones((2, 2), np.uint8)) > 0; Oo = P.copy(); Oo[e] = (60, 255, 0)
    cv2.imwrite(OUT + f"/overlay_ref_{v}.jpg", np.hstack([lab(P.copy(), "real photo ref_" + v), lab(I.copy(), "round 3 render"), lab(cv2.addWeighted(P, .5, I, .5, 0), "50 % blend"), lab(Oo, "outline of the render on the photo")]), [1, 93])
