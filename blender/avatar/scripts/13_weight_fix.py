"""Step 13 (Blender). Skin weights: long sliver triangles turned inside out when an arm lifts and showed as dark dots on the shirt.
The tip of each such triangle takes the weights of the point below it on the long edge, so it follows that edge and cannot flip.
(General weight smoothing was tried first and made more faces flip, so it is not used.)"""
import bpy, numpy as np
KEEP = ["Idle", "Talk_with_Hands_Open", "Talk_with_Right_Hand_Open", "Listening_Gesture"]
def slivers(X, bad, ok, cm, wt, hmax=.0045):
    X = X.copy()
    for t in np.where(bad & ok)[0]:
        P = cm[wt[t]]; L = [np.linalg.norm(P[(k + 1) % 3] - P[(k + 2) % 3]) for k in range(3)]; k = int(np.argmax(L)); a, b_, v = wt[t][(k + 1) % 3], wt[t][(k + 2) % 3], wt[t][k]
        u = (cm[b_] - cm[a]) / L[k]; q = (cm[v] - cm[a]) @ u / L[k]; h = np.linalg.norm(cm[v] - cm[a] - u * q * L[k])
        if h > hmax or not 0 < q < 1: continue
        w = X[a] * (1 - q) + X[b_] * q; w = np.maximum(w - np.sort(w)[-5], 0); X[v] = w / w.sum()                                     # at most four bones per vertex
    return X
def flips(Wx, cm, wt, mats):
    h = np.c_[cm, np.ones(len(cm))]; nrm = lambda P: (lambda N: N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12))(np.cross(P[wt[:, 1]] - P[wt[:, 0]], P[wt[:, 2]] - P[wt[:, 0]])); N0 = nrm(cm); bad = np.zeros(len(wt), bool)
    for M in mats:
        A = np.einsum("vb,bij->vij", Wx, M); P = np.einsum("vij,vj->vi", A, h)[:, :3]; bad |= (nrm(P) * np.einsum("fij,fj->fi", A[wt[:, 0], :3, :3], N0)).sum(1) < .05
    return bad
if True:
    b = bpy.data.objects["char1"]; arm = bpy.data.objects["Armature"]; me = b.data; sc = bpy.context.scene; n = len(me.vertices); names = [g.name for g in b.vertex_groups]; arm.data.pose_position = "POSE"
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3).astype(float); tri = np.array([p.vertices[:] for p in me.polygons]); W = np.zeros((n, len(names)))
    for v in me.vertices:
        for g in v.groups: W[v.index, g.group] = g.weight
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9); _, weld = np.unique(np.round(co, 5), axis=0, return_inverse=True); weld = weld.ravel(); m = weld.max() + 1; wt = weld[tri]     # vertices are split along texture seams: work on welded positions
    Wm = np.zeros((m, W.shape[1])); np.add.at(Wm, weld, W); Wm /= np.bincount(weld, minlength=m)[:, None]; cm = np.zeros((m, 3)); cm[weld] = co
    e = np.unique(np.sort(np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]]]), 1), axis=0); e = e[e[:, 0] != e[:, 1]]; mats = []
    for name in KEEP:
        act = bpy.data.actions[name]; arm.animation_data.action = act; arm.animation_data.action_slot = act.slots[0]
        for f in range(0, int(act.frame_range[1]) + 1, 8):
            sc.frame_set(f); bpy.context.view_layer.update(); mats.append(np.array([np.array(arm.pose.bones[g].matrix @ arm.data.bones[g].matrix_local.inverted()) if g in arm.pose.bones else np.eye(4) for g in names]))
    c = cm[wt].mean(1); ok = (c[:, 2] > .2) & (np.abs(c[:, 0]) < .40); b0 = flips(Wm, cm, wt, mats); Wn, b1 = Wm, b0
    for _ in range(2): Wn = slivers(Wn, b1, ok, cm, wt); b1 = flips(Wn, cm, wt, mats)
    assert b1.sum() < b0.sum(), "worse than before: not applied"
    Wn = Wn[weld]; ch = np.where(np.abs(Wn - W).max(1) > 1e-3)[0]
    for i in ch:
        for g in range(len(names)):
            if Wn[i, g] > 1e-5: b.vertex_groups[g].add([int(i)], float(Wn[i, g]), "REPLACE")
            elif W[i, g] > 0: b.vertex_groups[g].remove([int(i)])
    arm.animation_data.action = bpy.data.actions["Idle"]; arm.animation_data.action_slot = bpy.data.actions["Idle"].slots[0]; sc.frame_set(0)
    result = {"flipped": [int(b0.sum()), int(b1.sum())], "verts_changed": len(ch)}
