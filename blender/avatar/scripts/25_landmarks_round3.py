"""Step 25 (system Python), round 3. Did the landmarks move? Every landmark of the round 2 fit is carried onto the round 3 head: skin points by the
displacement of the same texture point on the new mesh, pupils and outer eye corners from the new eyes. Writes work/cache/face_fit_r3.npz for meas.py."""
import numpy as np
from scipy.spatial import cKDTree
from avlib import *
A, B, F, E = (np.load(CACHE + "/" + n, allow_pickle=True) for n in ("head_r2.npz", "head_r3.npz", "face_fit.npz", "eyes.npz")); mm = lambda c: c.astype(float) * (1000 if np.abs(c).max() < 10 else 1)
a, b = mm(A["co"]), mm(B["co"]); new = F["new"].astype(float).copy(); print("fit against dumped round 2 head: max %.2f mm" % np.linalg.norm(new - a, axis=1).max())
ub, tb = B["uv"].reshape(-1, 2), B["tri"].ravel(); d, i = cKDTree(ub).query(A["uv"].reshape(-1, 2)); ta = A["tri"].ravel(); ok = d < 2e-5; mv = np.full((len(a), 3), np.nan); mv[ta[ok]] = b[tb[i[ok]]] - a[ta[ok]]; has = np.isfinite(mv[:, 0]); print("vertices found again: %d of %d" % (has.sum(), len(a)))
new[has] += mv[has]; far = (a[:, 1] > -80) | (a[:, 2] < 1790) | (a[:, 2] > 1866); print("moved more than 0.05 mm: %d vertices; outside the eye and nose region: %d, max %.3f mm" % ((np.linalg.norm(mv[has], axis=1) > .05).sum(), (np.linalg.norm(mv[has & far], axis=1) > .05).sum(), np.linalg.norm(mv[has & far], axis=1).max()))
names = [str(n) for n in F["names"]]; X = F["X1"].astype(float).copy(); kd = cKDTree(a[has]); m_ = mv[has]
for k, n in enumerate(names):
    if n[:3] == "pup": s = n[3]; X[k, [0, 2]] = E[s + "_pup"]; continue
    if n[:4] == "eyeo": s = n[4]; r = E[s + "_ring"]; j = r[:, 0].argmin() if s == "R" else r[:, 0].argmax(); print("  ", n, "new lid corner", np.round(r[j], 1), "was", np.round(X[k, [0, 2]], 1)); X[k, [0, 2]] = r[j]; continue
    dd, ii = kd.query(X[k], k=4); w = 1 / np.maximum(dd, .3) ** 2; X[k] += (m_[ii] * w[:, None]).sum(0) / w.sum()
for n, p, q in zip(names, F["X1"], X):
    if np.linalg.norm(p - q) > .05: print("   %-6s moved %s mm" % (n, np.round(q - p, 2)))
np.savez(CACHE + "/face_fit_r3.npz", **{k: F[k] for k in F.files if k not in ("X1", "new")}, X1=X, new=new)
