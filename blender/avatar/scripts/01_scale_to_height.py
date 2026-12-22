"""Step 01. Metres, 1.94 m barefoot stature, head-to-body ratio.

Input : work/avatar_work.blend as delivered (armature scale 0.01, 1.80 m overall incl. hair + shoes).
Output: armature object scale 1.0, mesh and bones in metres, every location key rescaled.

All constants are measured on the source mesh in rest pose, in source metres (before scaling).
"""
import bpy
import numpy as np

STATURE = 1.94          # barefoot, floor to top of skull (from Alex)
SOLE = 0.022            # standing surface above the ground (sole side wall measures 24-26 mm)
SKULL_TOP = 1.760       # vertex of the skull under the hair (hair tips at 1.7986)
HEAD_SCALE = 0.94       # head only; see report for the photo evidence
PIVOT = np.array([-0.004, 0.030, 1.500])   # top of the neck
FALL0, FALL1 = 1.465, 1.540                # neck blend, no effect below FALL0

arm = bpy.data.objects["Armature"]
meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
assert abs(arm.scale[0] - 0.01) < 1e-6, "already applied"

vertex_after = PIVOT[2] + HEAD_SCALE * (SKULL_TOP - PIVOT[2])
S = STATURE / (vertex_after - SOLE)


def remap(p):
    p = np.asarray(p, dtype=np.float64) * 0.01
    t = np.clip((p[:, 2] - FALL0) / (FALL1 - FALL0), 0, 1)
    w = (t * t * (3 - 2 * t))[:, None]
    # arms never reach this height in the rest pose; keep shoulders out by radius
    r = np.abs(p[:, 0] - PIVOT[0])[:, None]
    w = w * np.clip((0.16 - r) / 0.03, 0, 1)
    p = PIVOT + (p - PIVOT) * (1 - (1 - HEAD_SCALE) * w)
    return p * S


for o in meshes:
    me = o.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_set("co", remap(co.reshape(-1, 3)).astype(np.float32).ravel())
    me.update()

# bones
bpy.context.view_layer.objects.active = arm
for o in bpy.context.selected_objects:
    o.select_set(False)
arm.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
for b in arm.data.edit_bones:
    b.use_connect = False
rolls = {b.name: b.roll for b in arm.data.edit_bones}
new = {}
for b in arm.data.edit_bones:
    h = np.array(b.head)[None]
    d = np.array(b.tail) - np.array(b.head)
    if b.name in ("head_end", "headfront"):
        h2 = remap(h)[0]
    else:
        h2 = h[0] * 0.01 * S
    d = d / np.linalg.norm(d)
    new[b.name] = (h2, d)
for b in arm.data.edit_bones:
    h2, d = new[b.name]
    b.head = h2
    b.tail = h2 + d * 0.10     # direction kept (it defines the rest matrix), display length 10 cm
    b.roll = rolls[b.name]
bpy.ops.object.mode_set(mode="OBJECT")
arm.scale = (1, 1, 1)

# location keys are in armature units
n = 0
for act in bpy.data.actions:
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    if fc.data_path.endswith(".location"):
                        k = np.empty(len(fc.keyframe_points) * 2, np.float32)
                        for attr in ("co", "handle_left", "handle_right"):
                            fc.keyframe_points.foreach_get(attr, k)
                            k[1::2] *= 0.01 * S
                            fc.keyframe_points.foreach_set(attr, k)
                        fc.update()
                        n += 1
arm["stature_m"] = STATURE
arm["scale_factor"] = S
arm["skull_top_z"] = float(vertex_after * S)
arm["sole_m"] = SOLE * S
bpy.context.view_layer.update()
result = {"S": S, "skull_top_z": vertex_after * S, "sole": SOLE * S, "location_curves": n}
