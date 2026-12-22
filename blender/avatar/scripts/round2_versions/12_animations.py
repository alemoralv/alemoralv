"""Step 12 (Blender), round 2. Keep the clips and correct their posture. Sources are re-read from avatar_v1.blend, so the step can be repeated.
Constant corrections per clip, the motion itself stays (only Idle is calmed):
  both soles flat on z = 0 at the ankle height of the bind pose, feet pinned to their mean place when they hardly move, hips over the ankles and lifted until the straighter
  leg is stretched as in the bind pose (exact two-bone leg IK), torso pitched so the head sits over the hips, head pitch as in his photos,
  Stand_and_Chat is left out (it is a turning walk, the head travels 45 cm), Idle: sway scaled down, arms brought in, forearms and hands turned so the palms face the thighs."""
import bpy, math, re
from mathutils import Vector, Matrix, Quaternion
ROOT = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar"
KEEP = ["Idle", "Talk_with_Hands_Open", "Talk_with_Right_Hand_Open", "Listening_Gesture"]
HIP_FWD, HEAD_OVER_HIP = -0.085, 0.004        # metres in front of the ankles / of the hips. The leg bones do not run through the middle of the legs: at -0.085 the middle of the thigh, knee and ankle of the mesh stand above each other
HEAD_PITCH = {"Idle": 0.0}; HEAD_PITCH_DEFAULT = -1.5       # degrees, mean over the clip. In ref_a, b and c the camera is level with the face (fitted elevation +0.4, -1.0, -0.8), so a level head is what the photos show; -7 / -8 in round 1 tucked the chin and hid the brows behind the frame
CALM = {"Idle": .26}; EXTEND = .9965                          # share of the original sway that stays; leg length / full length
ARMS = globals().get("ARMS", {"Idle": dict(Left=(4.0, 1.0, -4.0, 2.0), Right=(3.0, 1.0, -4.0, 2.0))})         # degrees towards the body at shoulder, elbow; twist of the hand; hand towards the body at the wrist
TURN = (); MID = Vector((-.004, .030, 0))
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
    ank = {s: [M[s + "Foot"].translation.copy() for M in poses] for s in ("Left", "Right")}
    if name in CALM:
        k = CALM[name]; loc = [{b: rest[b].inverted() @ (M[par[b]].inverted() @ M[b] if par[b] else M[b]) for b in order} for M in poses]; mean = {}
        for b in order:
            q0 = loc[0][b].to_quaternion(); q = Quaternion((0, 0, 0, 0))
            for L in loc: qi = L[b].to_quaternion(); q = q + (qi if qi.dot(q0) >= 0 else -qi)
            mean[b] = (sum((L[b].translation for L in loc), Vector()) / len(loc), q.normalized())
        for i, L in enumerate(loc):
            M = {}
            for b in order: kk = k if b in ("Hips", "Spine02", "Spine01", "Spine", "neck", "Head") else min(1, k * 1.6); t = mean[b][0].lerp(L[b].translation, kk); q = mean[b][1].slerp(L[b].to_quaternion(), kk); m_ = rest[b] @ Matrix.Translation(t) @ q.to_matrix().to_4x4(); M[b] = M[par[b]] @ m_ if par[b] else m_
            poses[i].update({b: M[b] for b in order if "Leg" not in b and "Foot" not in b and "Toe" not in b}); hj = {s: M[s + "UpLeg"].translation - poses[i][s + "UpLeg"].translation for s in ("Left", "Right")}
            for s in ("Left", "Right"):
                for q in ("UpLeg", "Leg", "Foot", "ToeBase"): poses[i][s + q] = Matrix.Translation(hj[s]) @ poses[i][s + q]
    def stats(P):
        hf = hd = pt = 0
        for M in P:
            F = facing(M); am = (M["LeftFoot"].translation + M["RightFoot"].translation) / 2; hj = (M["LeftUpLeg"].translation + M["RightUpLeg"].translation) / 2; hf += (hj - am).dot(F); hd += (M["Head"].translation - am).dot(F); pt += pitch(M)
        n = len(P); return hf / n, hd / n, pt / n
    hf, hd, pt = stats(poses); shift = HIP_FWD - hf; L_t = poses[0]["Head"].translation.z - poses[0]["Spine02"].translation.z
    tau = max(0, min(math.radians(7), math.atan((HEAD_OVER_HIP - (hd - hf)) / L_t))); nod = math.radians(pt - math.degrees(tau) - HEAD_PITCH.get(name, HEAD_PITCH_DEFAULT)) * 1.0   # positive = needs to look further down
    hm = sum((M['Hips'].translation + facing(M) * (HIP_FWD - hf) for M in poses), Vector()) / len(poses); G = Matrix.Translation(Vector((-.004 - hm.x, .030 - hm.y, 0))); yaw = 0        # hips above the same spot in every clip
    if name in TURN:
        am = sum(((M["LeftFoot"].translation + M["RightFoot"].translation) / 2 for M in poses), Vector()) / len(poses); am.z = 0; fm = sum((facing(M, "Hips") + facing(M, "Spine") + 2 * facing(M, "Head") for M in poses), Vector()); yaw = -math.atan2(fm.x, -fm.y); G = Matrix.Translation(MID) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Translation(-am)
    rng = {s: [round((max(p[k] for p in v) - min(p[k] for p in v)) * 1000) for k in range(3)] for s, v in ank.items()}; pin = {s: sum(v, Vector()) / len(v) for s, v in ank.items()}
    def foot(M, s, i):          # flat sole: rest attitude turned about z only, ankle at rest height
        d = (M[s + "Foot"] @ RL[s + "Foot"].inverted()).to_3x3() @ Vector((0, -1, 0)); y = yaws[s] if max(rng[s][:2]) < 45 else math.atan2(d.x, -d.y); p = (pin[s] if max(rng[s][:2]) < 45 else M[s + "Foot"].translation).copy(); r = RL[s + "Foot"].translation; p.z = r.z + (0 if max(rng[s][:2]) < 45 else max(0, M[s + "Foot"].translation.z - zlow[s] - .004))
        return Matrix.Translation(p) @ Matrix.Rotation(y, 4, "Z") @ Matrix.Translation(-r) @ RL[s + "Foot"]
    yaws = {}; zlow = {s: min(p.z for p in v) for s, v in ank.items()}
    for s in ("Left", "Right"): v = sum(((M[s + "Foot"] @ RL[s + "Foot"].inverted()).to_3x3() @ Vector((0, -1, 0)) for M in poses), Vector()); yaws[s] = math.atan2(v.x, -v.y)
    lifts = []
    for i, M in enumerate(poses):
        F = facing(M)
        for s in ("Left", "Right"): H, K, N_ = (M[s + q].translation for q in ("UpLeg", "Leg", "Foot")); l = ((K - H).length + (N_ - K).length) * EXTEND; n2 = foot(M, s, i).translation; v = H + F * shift - n2; lifts.append(math.sqrt(max(l * l - v.x ** 2 - v.y ** 2, 0)) - v.z)
    dz = min(lifts)
    new = []; stretch = 0
    for i, M in enumerate(poses):
        F = facing(M); A = Vector((0, 0, 1)).cross(F); FT = {s: foot(M, s, i) for s in ("Left", "Right")}; T = Matrix.Translation(F * shift + Vector((0, 0, dz))); D = {}
        # drop the hips a little if a leg would have to stretch
        drop = 0
        for s in ("Left", "Right"):
            H, K, N_ = (M[s + q].translation for q in ("UpLeg", "Leg", "Foot")); l = ((K - H).length + (N_ - K).length) * .9985; v = H + F * shift + Vector((0, 0, dz)) - FT[s].translation; h2 = v.x ** 2 + v.y ** 2; drop = max(drop, v.z - math.sqrt(max(l * l - h2, 0)))
        stretch = max(stretch, drop); T = Matrix.Translation((0, 0, -drop)) @ T; R = {}
        for b in order:
            p = M[b].translation; Dp = D[par[b]] if par[b] else T
            if b == "Hips": D[b] = T
            elif b in ("Spine02", "Spine01", "Spine"): D[b] = Dp @ rot_about(p, A, tau * {"Spine02": .5, "Spine01": .3, "Spine": .2}[b])
            elif b in ("neck", "Head"): D[b] = Dp @ rot_about(p, A, nod * (.4 if b == "neck" else .6))
            elif name in ARMS and b in ("LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand"):
                s = "Left" if b[0] == "L" else "Right"; sg = -1 if s == "Left" else 1; a1, a2, tw, a3 = ARMS[name][s]; fa = (M[s + "Hand"].translation - M[s + "ForeArm"].translation).normalized()
                if b.endswith("ForeArm"): D[b] = Dp @ rot_about(p, F, math.radians(a2) * sg) @ rot_about(p, fa, math.radians(tw * .45) * sg)
                elif b.endswith("Arm"): D[b] = Dp @ rot_about(p, F, math.radians(a1) * sg)
                else: D[b] = Dp @ rot_about(p, F, math.radians(a3) * sg) @ rot_about(p, fa, math.radians(tw * .55) * sg)
            elif b.endswith("UpLeg"):
                s = b[:-5]; H, K, N_ = (M[s + q].translation for q in ("UpLeg", "Leg", "Foot")); H2 = T @ H; N2 = FT[s].translation.copy(); l1, l2 = (K - H).length, (N_ - K).length; ax = (N2 - H2); dd = min(ax.length, (l1 + l2) * .99999); ax.normalize()
                pole = K - H; ax0 = (N_ - H).normalized(); pole = pole - ax0 * pole.dot(ax0); pole = ax0.rotation_difference(ax) @ pole; pole = (pole - ax * pole.dot(ax)).normalized()
                a_ = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd); h_ = math.sqrt(max(l1 * l1 - a_ * a_, 0)); K2 = H2 + ax * a_ + pole * h_
                D[b] = Matrix.Translation(H2) @ (K - H).rotation_difference(K2 - H2).to_matrix().to_4x4() @ Matrix.Translation(-H); D[s + "Leg"] = Matrix.Translation(K2) @ (N_ - K).rotation_difference(N2 - K2).to_matrix().to_4x4() @ Matrix.Translation(-K); D[s + "Foot"] = FT[s] @ M[s + "Foot"].inverted(); D[s + "ToeBase"] = FT[s] @ rest[s + "ToeBase"] @ M[s + "ToeBase"].inverted()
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
    h2, d2, p2 = stats(new); report[name] = dict(frames=round(times[-1], 1), seconds=round(times[-1] / sc.render.fps, 2), hip_fwd_cm=[round(hf * 100, 1), round(h2 * 100, 1)], head_fwd_cm=[round(hd * 100, 1), round(d2 * 100, 1)], head_pitch=[round(pt, 1), round(p2, 1)], torso_pitch=round(math.degrees(tau), 1), hips_lifted_mm=round(dz * 1000, 1), hips_lowered_mm=round(stretch * 1000, 1), ankle_range_mm=rng, yaw=round(math.degrees(yaw), 1), head_sway_cm=[round((max(M['Head'].translation[k] for M in new) - min(M['Head'].translation[k] for M in new)) * 100, 1) for k in range(3)])
for name in KEEP:
    act = bpy.data.actions[name]; tr = ad.nla_tracks.new(); tr.name = name; st = tr.strips.new(name, 0, act); tr.mute = True
ad.action = bpy.data.actions["Idle"]; ad.action_slot = ad.action.slots[0]; sc.frame_set(0)
result = report
