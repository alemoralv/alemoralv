"""Step 28 (Blender, round 5). Alex, after round 4 made the trunk a straight column: "waist looks too wide and the
part above it too thin. imagine a dorito shape". Round 4 is dropped; this runs once on the round 3 file instead.

The trunk is reshaped by height into a V: chest and lats wider (most just under the armpit), the shoulder joints
further out on each side, the waist kept near its round 3 width, the shirt hem and hips a little narrower.
In depth the belly comes in at the front and the small of the back, and the chest goes forward of it.
The arms ride out with the shoulders and hang THETA degrees further from the body, so they clear the lats; their
bones move with them, so every clip keeps working. Legs below the hip keep every vertex.

Then Alex: "the face is now proportinally too small". On the wider frame it was: his full-body photo (ref_f) has the
shoulders about 1.9 times the head with its hair, the first V had 2.1. So the shoulders come out a little less
(1.6 cm a side, not 2.3) and the head, hair and glasses grow by GROW about the joint under the skull, the neck
with them in girth only. The face keeps its own proportions exactly: it is one uniform scale."""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

# height above the floor (m) -> share added to the half-width of the trunk
WIDE = [(0.76, 0), (0.82, -0.03), (0.875, -0.055), (0.905, -0.08), (0.95, -0.10), (1.00, -0.105), (1.055, -0.105), (1.085, -0.085), (1.115, -0.07),
        (1.145, -0.045), (1.175, -0.01), (1.205, 0.02), (1.235, 0.07), (1.265, 0.135), (1.30, 0.20), (1.35, 0.27), (1.41, 0.27), (1.47, 0.20),
        (1.52, 0.13), (1.565, 0.075), (1.62, 0.035), (1.67, 0)]
# the same for the depth in front of the spine line and behind it
FRONT = [(1.00, 0), (1.08, -0.08), (1.15, -0.15), (1.22, -0.10), (1.29, 0.0), (1.36, 0.07), (1.42, 0.09), (1.48, 0.06), (1.56, 0)]
BACK = [(1.02, 0), (1.10, -0.04), (1.18, -0.06), (1.26, -0.02), (1.33, 0.02), (1.41, 0.04), (1.50, 0.03), (1.58, 0)]
SMOOTH = 0.02          # metres: the tables are blurred by this much so the surface gets no crease
THETA = 0.5            # degrees the arms hang further out
JOINT = 1.565          # height at which the shoulder joints sit; the arms take the width added there
SIDES = {"Left": ("LeftArm", "LeftForeArm", "LeftHand"), "Right": ("RightArm", "RightForeArm", "RightHand")}
HEAD = ("Head", "headfront", "neck", "head_end")
GROW = 0.07            # share added to the head (uniform, about the Head joint) and to the girth of the neck
SKULL = ("Head", "headfront", "head_end")
ARM = (0.55, 0.92)     # share of a vertex held by the arm bones: none of the arm below the first, all of it above the second

o = bpy.data.objects["char1"]; me = o.data; n = len(me.vertices); rig = bpy.data.objects["Armature"]
if me.get("waist_round4") or me.get("taper_round5"): raise RuntimeError("run this on the round 3 file, once")

grid = np.arange(0.70, 1.90, 0.001)
def table(points):
    z, v = zip(*points); line = np.interp(grid, z, v, left=0, right=0)
    k = np.exp(-0.5 * (np.arange(-80, 81) * 0.001 / SMOOTH) ** 2); line = np.convolve(line, k / k.sum(), mode="same")
    return (lambda h: np.interp(h, grid, line)), (lambda h: np.interp(h, grid, np.gradient(line, 0.001)))
wide, dwide = table(WIDE); front, dfront = table(FRONT); back, dback = table(BACK)

co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); before = co.copy()
idx = {g.name: g.index for g in o.vertex_groups}; W = np.zeros((n, len(idx)))
for v in me.vertices:
    for g in v.groups: W[v.index, g.group] += g.weight
tot = np.maximum(W.sum(1), 1e-9); share = lambda names: W[:, [idx[b] for b in names]].sum(1) / tot
# the rig lets the arm bones reach well into the lats and the chest, so "arm" starts only where they clearly dominate
step = lambda lo, hi, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - lo) / (hi - lo), 0, 1))
arm = {s: step(*ARM, share(b)) for s, b in SIDES.items()}; trunk = np.clip(1 - arm["Left"] - arm["Right"] - share(HEAD), 0, 1)

cx = rig.data.bones["Spine02"].head_local.x; cy = 0.0; x, y, z = co[:, 0], co[:, 1], co[:, 2]
a = wide(z) * trunk; isfront = y < cy; f = np.where(isfront, front(z), back(z)) * trunk
move = np.zeros_like(co); move[:, 0] = (x - cx) * a; move[:, 1] = (y - cy) * f

# the arms: out with the shoulder, then swung about the joint in the frontal plane
out = float(wide(JOINT)); rigid = {}
for side, bones in SIDES.items():
    j = rig.data.bones[bones[0]].head_local.copy(); sign = 1.0 if j.x > cx else -1.0
    M = Matrix.Translation(Vector(((j.x - cx) * out, 0, 0))) @ Matrix.Translation(j) @ Matrix.Rotation(math.radians(-sign * THETA), 4, "Y") @ Matrix.Translation(-j)
    rigid[side] = M; A = np.array(M); move += arm[side][:, None] * ((before @ A[:3, :3].T + A[:3, 3]) - before)
# the head: one uniform scale about the joint under the skull; the neck thickens with it but keeps its length
P = rig.data.bones["Head"].head_local.copy(); skull = share(SKULL); girth = np.clip(skull + share(("neck",)), 0, 1)
move[:, 0] += (x - P.x) * GROW * girth; move[:, 1] += (y - P.y) * GROW * girth; move[:, 2] += (z - P.z) * GROW * skull
co = before + move
me.vertices.foreach_set("co", co.ravel())
bigger = Matrix.Translation(P) @ Matrix.Scale(1 + GROW, 4) @ Matrix.Translation(-P)
for name in ("Glasses_Frame", "Glasses_Lenses"):          # they sit on the Head bone alone
    g = bpy.data.objects[name]; g.data.transform(g.matrix_world.inverted() @ bigger @ g.matrix_world); g.data.update()

# custom normals follow the stretch (inverse transpose of its Jacobian), so the shading stays true
ln = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get("vector", ln); ln = ln.reshape(-1, 3)
lv = np.empty(len(me.loops), dtype=np.int32); me.loops.foreach_get("vertex_index", lv)
da = dwide(z) * trunk; df = np.where(isfront, dfront(z), dback(z)) * trunk
mx = ln[:, 0] / (1 + a[lv]); my = ln[:, 1] / (1 + f[lv]); mz = ln[:, 2] - da[lv] * (before[lv, 0] - cx) * mx - df[lv] * (before[lv, 1] - cy) * my
m = np.stack([mx, my, mz], 1); m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
me.normals_split_custom_set([tuple(v) for v in m]); me.update(); me["taper_round5"] = 1

# the arm bones go with the arms
bpy.ops.object.select_all(action="DESELECT"); rig.hide_set(False); rig.select_set(True); bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for side, bones in SIDES.items():
    for b in bones: rig.data.edit_bones[b].transform(rigid[side], scale=False, roll=True)
for b in SKULL: rig.data.edit_bones[b].transform(bigger, scale=True, roll=True)
bpy.ops.object.mode_set(mode="OBJECT")

def width(c, lo, pick):
    s = (c[:, 2] >= lo) & (c[:, 2] < lo + 0.03) & pick
    return [round(float(c[s, 0].max() - c[s, 0].min()), 3), round(float(c[s, 1].max() - c[s, 1].min()), 3)] if s.sum() > 8 else None
core = (arm["Left"] + arm["Right"]) < 0.5
result = {"moved": int((np.abs(move).max(1) > 1e-4).sum()), "furthest_m": round(float(np.abs(move).max()), 4), "shoulders_out_m": round(0.21 * out, 4),
          "custom_normals": bool(me.has_custom_normals),
          "top_m": [round(float(before[:, 2].max()), 3), round(float(co[:, 2].max()), 3)],
          "width_depth_before_after": {round(float(h), 2): [width(before, h, core), width(co, h, core)] for h in np.arange(0.89, 1.64, 0.03)},
          "span_with_arms": {round(float(h), 2): [width(before, h, core | True)[0], width(co, h, core | True)[0]] for h in (1.31, 1.40, 1.52, 1.55)}}
