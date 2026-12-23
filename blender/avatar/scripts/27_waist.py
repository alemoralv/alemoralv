"""Step 27 (Blender, round 4). Alex: "the waist is too thin". The torso ran in from the chest to a waist
of 0.36 m and out again to the hips, an hourglass his photos do not show (ref_f: the shirt hangs straight).
The trunk between the hip joints and the armpits is widened, most at the navel, by PEAK in width and a
third of that in depth; arms, legs, shoulders and head keep every vertex. Run once on the round 3 file.

Superseded: Alex found the straight column wrong too ("waist looks too wide and the part above it too thin").
The current shape is 28_taper.py, which starts from the round 3 file again. Never run both on one file."""
import bpy, numpy as np
PEAK, DEEP = 0.15, 0.05                 # share added to the half-width and to the depth where the waist was narrowest
LOW, FULL0, FULL1, HIGH = 0.96, 1.17, 1.21, 1.46   # metres above the floor: nothing below, all of it between, nothing above
ARMS = ("LeftArm", "LeftForeArm", "LeftHand", "RightArm", "RightForeArm", "RightHand")
o = bpy.data.objects["char1"]; me = o.data; n = len(me.vertices)
if me.get("waist_round4"): raise RuntimeError("the waist has been widened in this file already")
co = np.empty(n * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
idx = {g.name: g.index for g in o.vertex_groups}; arm_ids = {idx[a] for a in ARMS}
arm = np.zeros(n); tot = np.zeros(n)
for v in me.vertices:
    for g in v.groups:
        tot[v.index] += g.weight
        if g.group in arm_ids: arm[v.index] += g.weight
trunk = 1 - np.clip(arm / np.maximum(tot, 1e-9), 0, 1)
step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
z = co[:, 2]; s = step(LOW, FULL0, z) * (1 - step(FULL1, HIGH, z)) * trunk
spine = bpy.data.objects["Armature"].data.bones["Spine02"].head_local; cx, cy = spine.x, 0.0
before = co.copy()
co[:, 0] = cx + (co[:, 0] - cx) * (1 + PEAK * s)
co[:, 1] = cy + (co[:, 1] - cy) * (1 + DEEP * s)
me.vertices.foreach_set("co", co.ravel()); me.update(); me["waist_round4"] = PEAK
def width(c, lo):
    m = (c[:, 2] >= lo) & (c[:, 2] < lo + 0.03) & (trunk > 0.5)
    return round(float(c[m, 0].max() - c[m, 0].min()), 3) if m.sum() > 8 else None
result = {"moved": int((s > 1e-4).sum()), "furthest_m": round(float(np.abs(co - before).max()), 4), "custom_normals": bool(me.has_custom_normals),
          "width_before_after": {round(float(h), 2): [width(before, h), width(co, h)] for h in np.arange(0.93, 1.50, 0.03)}}
