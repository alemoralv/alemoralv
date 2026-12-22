"""Step 12 (Blender). Keep five clips and correct their posture. Sources are re-read from avatar_v1.blend, so the step can be repeated.
Per clip (constant corrections, the motion itself is untouched):
  hips moved back over the feet with exact two-bone leg IK (ankles and feet stay where they were), torso pitched forward so the head
  sits over the hips, head pitch set to the one in his photos, soles on z = 0, Idle arms 3 (left) and 1 (right) degrees closer to the body, more would push the hands into the trousers,
  Stand_and_Chat recentred and turned towards the viewer."""
import bpy, math, re
from mathutils import Vector, Matrix, Quaternion
ROOT = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar"
KEEP = ["Idle", "Stand_and_Chat", "Talk_with_Hands_Open", "Talk_with_Right_Hand_Open", "Listening_Gesture"]
HIP_FWD, HEAD_OVER_HIP = -0.020, 0.0                        # metres in front of the ankles / of the hips (upright rest pose: -0.035, -0.026)
HEAD_PITCH = {"Idle": -7.0}; HEAD_PITCH_DEFAULT = -8.0       # degrees, mean over the clip
ARMS_IN = {"Idle": (3.0, 1.0)}; YAW = {"Stand_and_Chat": 24.0}; CENTRE = {"Stand_and_Chat": (-0.02, 0.07)}
arm = bpy.data.objects["Armature"]; body = bpy.data.objects["char1"]; sc = bpy.context.scene; ad = arm.animation_data
arm.data.pose_position = "POSE"
while ad.nla_tracks: ad.nla_tracks.remove(ad.nla_tracks[0])
ad.action = None
for a in list(bpy.data.actions): bpy.data.actions.remove(a)
with bpy.data.libraries.load(ROOT + r"\work\avatar_v1.blend") as (src, dst): dst.actions = [n for n in src.actions if n in KEEP]
def curves(act): return [f for l in act.layers for s in l.strips for cb in s.channelbags for f in cb.fcurves]
order = []
def walk(b): order.append(b.name); [walk(c) for c in b.children]
[walk(b) for b in arm.data.bones if not b.parent]
rest = {b.name: (b.parent.matrix_local.inverted() @ b.matrix_local if b.parent else b.matrix_local.copy()) for b in arm.data.bones}; par = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
RL = {b.name: b.matrix_local.copy() for b in arm.data.bones}
def rot_about(p, axis, ang): return Matrix.Translation(p) @ Matrix.Rotation(ang, 4, axis) @ Matrix.Translation(-p)
def facing(M, b="Hips"): d = (M[b] @ RL[b].inverted()).to_3x3() @ Vector((0, -1, 0)); d.z = 0; return d.normalized()
def pitch(M): d = (M["Head"] @ RL["Head"].inverted()).to_3x3() @ Vector((0, -1, 0)); return math.degrees(math.asin(max(-1, min(1, d.z / d.length))))
def sole():
    e = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh(); import numpy as np; c = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get("co", c); e.to_mesh_clear(); return float(c[2::3].min())
report = {}
for name in KEEP:
    act = bpy.data.actions[name]; act.use_fake_user = True; ad.action = act; ad.action_slot = act.slots[0]; fc = curves(act)
    times = [k.co.x for k in fc[0].keyframe_points]; assert all(len(f.keyframe_points) == len(times) for f in fc)
    poses = []; soles = []
    for i, t in enumerate(times):
        sc.frame_set(int(t), subframe=t - int(t)); poses.append({b: arm.pose.bones[b].matrix.copy() for b in order})
        if i % 6 == 0: soles.append(sole())
    def stats(P):
        hf = hd = pt = 0
        for M in P:
            F = facing(M); am = (M["LeftFoot"].translation + M["RightFoot"].translation) / 2; hj = (M["LeftUpLeg"].translation + M["RightUpLeg"].translation) / 2; hf += (hj - am).dot(F); hd += (M["Head"].translation - am).dot(F); pt += pitch(M)
        n = len(P); return hf / n, hd / n, pt / n
    hf, hd, pt = stats(poses); shift = HIP_FWD - hf; L_t = poses[0]["Head"].translation.z - poses[0]["Spine02"].translation.z
    tau = max(0, min(math.radians(7), math.atan((HEAD_OVER_HIP - (hd - hf)) / L_t))); nod = math.radians(pt - math.degrees(tau) - HEAD_PITCH.get(name, HEAD_PITCH_DEFAULT)) * 1.0   # positive = needs to look further down
    dz = -min(soles); G = Matrix.Identity(4)
    if name in YAW:
        am = sum(((M["LeftFoot"].translation + M["RightFoot"].translation) / 2 for M in poses), Vector()) / len(poses); am.z = 0; G = Matrix.Translation(Vector((*CENTRE[name], 0))) @ Matrix.Rotation(math.radians(YAW[name]), 4, "Z") @ Matrix.Translation(-am)
    new = []; stretch = 0
    for M in poses:
        F = facing(M); A = Vector((0, 0, 1)).cross(F); up = Matrix.Translation((0, 0, dz)); T = Matrix.Translation(F * shift + Vector((0, 0, dz))); D = {}
        # drop the hips a little if a leg would have to stretch
        drop = 0
        for s in ("Left", "Right"):
            H, K, N_ = (M[s + q].translation for q in ("UpLeg", "Leg", "Foot")); l = ((K - H).length + (N_ - K).length) * .9985; v = H + F * shift - N_; h2 = v.x ** 2 + v.y ** 2; drop = max(drop, v.z - math.sqrt(max(l * l - h2, 0)))
        stretch = max(stretch, drop); T = Matrix.Translation((0, 0, -drop)) @ T; R = {}
        for b in order:
            p = M[b].translation; Dp = D[par[b]] if par[b] else T
            if b == "Hips": D[b] = T
            elif b in ("Spine02", "Spine01", "Spine"): D[b] = Dp @ rot_about(p, A, tau * {"Spine02": .5, "Spine01": .3, "Spine": .2}[b])
            elif b in ("neck", "Head"): D[b] = Dp @ rot_about(p, A, nod * (.4 if b == "neck" else .6))
            elif b in ("LeftArm", "RightArm") and name in ARMS_IN: D[b] = Dp @ rot_about(p, F, math.radians(ARMS_IN[name][b[0] == "R"]) * (-1 if b[0] == "L" else 1))
            elif b.endswith("UpLeg"):
                s = b[:-5]; H, K, N_ = (M[s + q].translation for q in ("UpLeg", "Leg", "Foot")); H2 = T @ H; N2 = up @ N_; l1, l2 = (K - H).length, (N_ - K).length; ax = (N2 - H2); dd = min(ax.length, (l1 + l2) * .99999); ax.normalize()
                pole = K - H; ax0 = (N_ - H).normalized(); pole = pole - ax0 * pole.dot(ax0); pole = ax0.rotation_difference(ax) @ pole; pole = (pole - ax * pole.dot(ax)).normalized()
                a_ = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd); h_ = math.sqrt(max(l1 * l1 - a_ * a_, 0)); K2 = H2 + ax * a_ + pole * h_
                D[b] = Matrix.Translation(H2) @ (K - H).rotation_difference(K2 - H2).to_matrix().to_4x4() @ Matrix.Translation(-H); D[s + "Leg"] = Matrix.Translation(K2) @ (N_ - K).rotation_difference(N2 - K2).to_matrix().to_4x4() @ Matrix.Translation(-K); D[s + "Foot"] = up
            elif b in D: pass
            else: D[b] = Dp
            R[b] = G @ D[b] @ M[b]
        new.append(R)
    by = {}
    for f in fc:
        m = re.match(r'pose\.bones\["(.+?)"\]\.(\w+)', f.data_path); by[(m.group(1), m.group(2), f.array_index)] = f
    prev = {}
    for i, R in enumerate(new):
        for b in order:
            if (b, "location", 0) not in by: continue            # head_end / headfront are helper bones without curves
            loc = rest[b].inverted() @ ((R[par[b]].inverted() @ R[b]) if par[b] else R[b]); l, q, s = loc.decompose()
            if b in prev and prev[b].dot(q) < 0: q.negate()
            prev[b] = q.copy()
            for j in range(3): by[(b, "location", j)].keyframe_points[i].co.y = l[j]
            for j in range(4): by[(b, "rotation_quaternion", j)].keyframe_points[i].co.y = q[j]
    for f in fc: f.update()
    h2, d2, p2 = stats(new); report[name] = dict(frames=round(times[-1], 1), seconds=round(times[-1] / sc.render.fps, 2), hip_fwd_cm=[round(hf * 100, 1), round(h2 * 100, 1)], head_fwd_cm=[round(hd * 100, 1), round(d2 * 100, 1)], head_pitch=[round(pt, 1), round(p2, 1)], torso_pitch=round(math.degrees(tau), 1), lifted_mm=round(dz * 1000, 1), hips_lowered_mm=round(stretch * 1000, 1))
for name in KEEP:
    act = bpy.data.actions[name]; tr = ad.nla_tracks.new(); tr.name = name; st = tr.strips.new(name, 0, act); tr.mute = True
ad.action = bpy.data.actions["Idle"]; ad.action_slot = ad.action.slots[0]; sc.frame_set(0)
result = report
