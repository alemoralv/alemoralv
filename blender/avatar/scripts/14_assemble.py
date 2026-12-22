"""Step 14 (Blender). One skinned mesh: head skin and hair are joined into char1 (materials Alex_Body, Alex_Head, Alex_Hair). Glasses stay two small
objects on the Head bone. Helper layers and unused data are removed, textures are packed into the .blend."""
import bpy, numpy as np
CA = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\cache"
for nme, f in (("Body_BaseColor", "bodyp_base.png"), ("Body_ORM", "bodyp_orm.png"), ("Body_Normal", "bodyp_normal.png")):          # maps in the packed layout (11b, 11c)
    im = bpy.data.images[nme]
    if im.packed_file: im.unpack(method="REMOVE")
    im.filepath = CA + "\\" + f; im.reload()
O = bpy.data.objects; body, head, hair, arm = O["char1"], O["HeadSkin"], O["Hair"], O["Armature"]; arm.data.pose_position = "REST"; bpy.context.view_layer.update()
def corner(me): a = np.empty(len(me.loops) * 3, np.float32); me.loops.foreach_get("normal", a); return a.reshape(-1, 3)
before = [corner(o.data) for o in (body, head, hair)]; counts = [len(o.data.polygons) for o in (body, head, hair)]
for o in (body, head):
    me = o.data
    if "Tint" in me.color_attributes: me.color_attributes.remove(me.color_attributes["Tint"])
    t = me.color_attributes.new("Tint", "FLOAT_COLOR", "POINT"); t.data.foreach_set("color", np.ones(len(me.vertices) * 4, np.float32)); me.color_attributes.active_color = t      # white, so a renderer that applies vertex colour to the whole mesh changes nothing
    for u in [u.name for u in me.uv_layers if u.name == "OldUV"]: me.uv_layers.remove(me.uv_layers[u])
    for a in ("oN", "oT", "oS", "OrigVert"):
        if a in me.attributes: me.attributes.remove(me.attributes[a])
    me.uv_layers[0].name = "UVMap"; me.uv_layers.active = me.uv_layers[0]; me.uv_layers[0].active_render = True
bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
bpy.ops.object.select_all(action="DESELECT")
for o in (head, hair, body): o.hide_set(False); o.select_set(True)
bpy.context.view_layer.objects.active = body; bpy.ops.object.join(); me = body.data; me.name = "Alex"
after = corner(me); parts = {"Alex_Body": before[0], "Alex_Head": before[1], "Alex_Hair": before[2]}; mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", mi); mi = np.repeat(mi, 3); err = {}        # compared per material: the join does not keep the order of the parts
for k, m in enumerate(me.materials): err[m.name] = float(np.degrees(np.arccos(np.clip((after[mi == k] * parts[m.name]).sum(1), -1, 1))).max().round(3))
for a in list(me.attributes):
    if a.name.startswith("o") and a.name in ("oN", "oT", "oS", "OrigVert"): me.attributes.remove(a)
for m in list(bpy.data.meshes):
    if m.users == 0: bpy.data.meshes.remove(m)
for m in list(bpy.data.materials):
    if m.users == 0: bpy.data.materials.remove(m)
for i in list(bpy.data.images):
    if i.users == 0: bpy.data.images.remove(i)
    elif i.source == "FILE" and not i.packed_file: i.pack()
# at most four bones per vertex (glTF), only the kept clips, no leftovers
for v in me.vertices:
    g = sorted(((x.weight, x.group) for x in v.groups), reverse=True)
    if len([1 for w, _ in g if w > 1e-4]) > 4:
        t = sum(w for w, _ in g[:4])
        for w, k in g[:4]: body.vertex_groups[k].add([v.index], w / t, "REPLACE")
        for w, k in g[4:]: body.vertex_groups[k].remove([v.index])
KEEP = ["Idle", "Talk_with_Hands_Open", "Talk_with_Right_Hand_Open", "Listening_Gesture"]
for x in list(O):
    if x.type == "ARMATURE" and x is not arm: bpy.data.objects.remove(x)
for x in list(bpy.data.armatures):
    if x.users == 0: bpy.data.armatures.remove(x)
for x in list(bpy.data.actions):
    if x.name not in KEEP: bpy.data.actions.remove(x)
arm.data.pose_position = "POSE"
inf = max(len([g for g in v.groups if g.weight > 1e-4]) for v in me.vertices); used = [0] * len(me.materials)
for p in me.polygons: used[p.material_index] += 1
result = {"tris": counts, "total": len(me.polygons), "materials": {m.name: n for m, n in zip(me.materials, used)}, "normal_error_deg": err, "uv": [u.name for u in me.uv_layers], "attrs": [a.name for a in me.attributes if not a.name.startswith(".")],
          "max_bones_per_vertex": inf, "images": [(i.name, tuple(i.size), bool(i.packed_file)) for i in bpy.data.images], "actions": [a.name for a in bpy.data.actions], "mods": [m.type for m in body.modifiers]}
