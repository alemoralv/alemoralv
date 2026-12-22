"""Step 17 (system Python), round 2. Landmark table (review/round2/face_landmarks.md) and overlay sheets for ref_a and ref_b.
usage: python 17_face_review.py <folder with the registered web renders> <name>   (renders <name>_fa.png / <name>_fb.png of the exported GLB, taken with the
fitted photo cameras; r1_oa.png / r1_ob.png = round 1; meas.pkl = ratios from the fitted geometry; fit.json = crop boxes)"""
import sys, json, pickle, glob, os, numpy as np, cv2
D, NAME = sys.argv[1], sys.argv[2]; R = "C:/Users/alexm/projects/ALEMORALV/blender/avatar"; OUT = R + "/review/round2"; M = pickle.load(open(D + "/meas.pkl", "rb")); FJ = json.load(open(D + "/web/fit.json")); sys.path.insert(0, R + "/scripts"); os.chdir(R + "/scripts")
from facelm import PH
class Fr:
    def __init__(s, a, b): a, b = np.array(a, float), np.array(b, float); s.o = (a + b) / 2; d = b - a; s.pd = np.hypot(*d); s.u = d / s.pd; s.w = np.array([-s.u[1], s.u[0]])
    def __call__(s, p): r = np.asarray(p, float) - s.o; return np.array([r @ s.u, r @ s.w]) / s.pd
# read by hand on gridded crops in photo pixels (photo, round 2, round 1): things without a mesh landmark. Reading error about 1.5 px, that is 1.5 % of the pupil distance in ref_a
PUP = json.load(open(D + "/pup.json")); HAIR = dict(a=[(296, 130), (300, 129), (296, 126)], b=[(190, 152), (190, 149), (190, 146)]); BROW = {"brow top above pupil, viewer-left": (.284, .280, .320), "brow top above pupil, viewer-right": (.301, .301, .307), "brow length, viewer-left": (.782, .762, .637), "brow length, viewer-right": (.938, .911, .754)}
T = {}
for v in "ab":
    A, B, C = M[v]; T[v] = {k: [A[k], B.get(k), C[k]] for k in A}; h = [-Fr(*PUP[v][k])(p)[1] for k, p in zip(("photo", "after", "before"), HAIR[v])]; T[v]["pupil line up to hairline (centre)"] = [h[0], h[2], h[1]]
for k, (p, a, b) in BROW.items(): T["a"][k] = [p, b, a]
bt = [np.mean([BROW[k][i] for k in list(BROW)[:2]]) for i in range(3)]; hp, hb, ha = T["a"]["pupil line up to hairline (centre)"]; T["a"]["forehead height, brow top to hairline"] = [hp - bt[0], hb - bt[2], ha - bt[1]]; c = T["a"]["pupil line to chin bottom"]; T["a"]["face height, brow top to chin"] = [c[0] + bt[0], c[1] + bt[2], c[2] + bt[1]]
keys = list(dict.fromkeys(list(T["a"]) + list(T["b"]))); f = lambda x: "-" if x is None or not np.isfinite(x) else "%.3f" % x; pc = lambda x, p: "" if x is None or not np.isfinite(x) else " (%+.1f %%)" % (100 * (x / p - 1)); rows = []; worst = []
for k in keys:
    a, b = T["a"].get(k), T["b"].get(k); L = [t for t in (a, b) if t]; mp = np.mean([t[0] for t in L]); ma = np.mean([t[2] for t in L]); mb = np.mean([t[1] for t in L]) if all(t[1] is not None for t in L) else None; rows.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | **%s** |" % (k, *((f(a[0]), f(a[1]), f(a[2]) + pc(a[2], a[0])) if a else ("-",) * 3), *((f(b[0]), f(b[1]), f(b[2]) + pc(b[2], b[0])) if b else ("-",) * 3), f(mp), "-" if mb is None else pc(mb, mp).strip(" ()"), pc(ma, mp).strip(" ()"))); worst.append((100 * (ma / mp - 1), k))
worst.sort(key=lambda t: -abs(t[0])); prof = open(D + "/prof.txt").read().strip().splitlines(); cd = []
for v in "cde":
    A, B, C = M[v]
    for k in A: cd.append("| %s | %s | %s | %s | %s |" % ("ref_" + v, k, f(A[k]), f(B.get(k)) + pc(B.get(k), A[k]), f(C[k]) + pc(C[k], A[k])))
NOTE = open(D + "/notes.txt", encoding="utf8").read()
open(OUT + "/face_landmarks.md", "w", encoding="utf8").write("""# Face landmarks against the real photos

Unit: distance between the pupils (PD) = 1, measured along and across the pupil line of each picture. Every render camera is fitted to its photo (rotation, position, distance), so perspective and head turn are the same on both sides. "Round 1" uses its own fitted camera. Viewer-left = his right side.
Percentages are deviations from the photo value. The last column is the round 2 mean of ref_a and ref_b against the mean of the two photos; that is the number to judge, because the two photos differ from each other by up to 10 % for the same man (expression, lens, beard length).

| Ratio | ref_a photo | ref_a round 1 | ref_a round 2 | ref_b photo | ref_b round 1 | ref_b round 2 | photo mean | round 1 vs mean | round 2 vs mean |
|---|---|---|---|---|---|---|---|---|---|
""" + "\n".join(rows) + "\n\n" + NOTE.split("=====")[0].strip() + "\n\n## Profile, ref_g\n\nUnit: brow ridge to chin bottom = 1 (82 px in the photo, so one pixel is 1.2 %). Positive = in front of the brow-chin line, or down from the brow.\n\n| Measure | photo | round 1 | round 2 |\n|---|---|---|---|\n" + "\n".join("| " + l + " |" for l in prof) + "\n\n" + NOTE.split("=====")[1].strip() + "\n\n## Cross-check, selfies c, d, e\n\n" + NOTE.split("=====")[2].strip() + "\n\n| Photo | Ratio | photo | round 1 | round 2 |\n|---|---|---|---|---|\n" + "\n".join(cd) + "\n")
print("largest mean deviations", [(round(a, 1), k) for a, k in worst[:10]]); print("within 3 %%: %d of %d" % (sum(abs(a) <= 3 for a, _ in worst), len(worst)))
# ---- overlays: similarity transform from pupils and mouth (corners and middle) of the render to the photo, then photo | render | 50 % | outline
def sim(P, Q):
    P, Q = np.array(P, float), np.array(Q, float); p, q = P.mean(0), Q.mean(0); a = (P - p) @ [1, 1j]; b = (Q - q) @ [1, 1j]; z = (np.conj(a) @ b) / (np.conj(a) @ a); m = np.array([[z.real, -z.imag], [z.imag, z.real]]); return np.c_[m, q - m @ p], z
def lab(i, t): cv2.rectangle(i, (0, 0), (14 + 13 * len(t), 34), (0, 0, 0), -1); cv2.putText(i, t, (8, 25), cv2.FONT_HERSHEY_SIMPLEX, .72, (255, 255, 255), 1, cv2.LINE_AA); return i
VIEW = dict(a=(150, 45, 440, 465), b=(0, 85, 400, 605)); KS = ("pupR", "pupL", "mouR", "mouL", "moum")
for v in "ab":
    x0, y0, x1, y1 = VIEW[v]; k = 1200 / (y1 - y0); W = int((x1 - x0) * k); ph = cv2.imread(glob.glob(R + "/src/refs/ref_%s_*" % v)[0]); A = np.array([[k, 0, -x0 * k], [0, k, -y0 * k]], np.float32); P = cv2.warpAffine(ph, A, (W, 1200), flags=cv2.INTER_CUBIC); rowsI = []
    for tag, img, key, box in ((NAME, f"{D}/r2/{NAME}_f{v}.png", "after", "f" + v), ("round 1", f"{D}/r2/r1_o{v}.png", "before", "o" + v)):
        im = cv2.imread(img); fb = FJ[box]; s = fb["sc"]; S_, z = sim([PUP[v][key + "_all"][n] for n in KS], [PH[v][n] for n in KS]); print(v, tag, "registration: scale %.3f rotation %.2f deg" % (abs(z), np.degrees(np.angle(z))))
        T3 = np.r_[A, [[0, 0, 1]]] @ np.r_[S_, [[0, 0, 1]]] @ np.array([[1 / s, 0, fb["box"][0]], [0, 1 / s, fb["box"][1]], [0, 0, 1]]); I = cv2.warpAffine(im, T3[:2].astype(np.float32), (W, 1200), flags=cv2.INTER_CUBIC, borderValue=(245, 250, 248))
        g = cv2.GaussianBlur(cv2.cvtColor(I, cv2.COLOR_BGR2GRAY), (0, 0), 2.6); E = cv2.dilate(cv2.Canny(g, 14, 38), np.ones((2, 2), np.uint8)) > 0; O = P.copy(); O[E] = (60, 255, 0); bl = cv2.addWeighted(P, .5, I, .5, 0); n = "round 2 render" if key == "after" else "round 1 render"; rowsI.append(np.hstack([lab(P.copy(), "real photo ref_" + v), lab(I.copy(), n), lab(bl, "50 % blend"), lab(O, "outline of the render on the photo")]))
    cv2.imwrite(OUT + f"/overlay_ref_{v}.jpg", rowsI[0], [1, 93]); cv2.imwrite(OUT + f"/overlay_ref_{v}_round1.jpg", rowsI[1], [1, 93])
