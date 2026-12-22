"""Step 08 (Blender). Build the Hair object (volume + strand cards, one material, alpha MASK) skinned 100 % to the Head bone."""
import bpy, numpy as np
ROOT = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar"
ns = {"__name__": "avlib_materials"}; exec(compile(open(ROOT + r"\scripts\06_head_material.py", encoding="utf8").read(), "mat", "exec"), ns)
d = np.load(ROOT + r"\work\cache\hair.npz")
if "Hair" in bpy.data.objects:
    m0 = bpy.data.objects["Hair"].data; bpy.data.objects.remove(bpy.data.objects["Hair"]); bpy.data.meshes.remove(m0)
flat = lambda P: np.stack([.683 + (P[:, 0] * .12 + P[:, 2] * .01 - .019), .126 + (P[:, 1] - .02) * .12], 1)          # dark flat patch of the texture (07); needs a real UV area, otherwise the normal map has no tangent and shades garbage
ns_ = len(d["sv"]); nc = len(d["cv"]); nr = len(d["rv"]); V = np.concatenate([d["sv"], d["cv"], d["rv"]]); F = np.concatenate([d["st"], d["cf"] + ns_, d["rf"] + ns_ + nc]).astype(np.int32)
UV = np.concatenate([d["suv"], d["cuv"], flat(d["rv"])]); N = np.concatenate([d["sn"], d["cn"], d["rn"]]); C = np.concatenate([np.ones((ns_, 3)), d["cc"], np.ones((nr, 3))])
# dark cap across the open top of the head skin: nothing can be seen through gaps between ear and hair
hsm = bpy.data.objects["HeadSkin"].data; hc = np.empty(len(hsm.vertices) * 3, np.float32); hsm.vertices.foreach_get("co", hc); hc = hc.reshape(-1, 3); cnt = {}
for p in hsm.polygons:
    for k in p.edge_keys: cnt[k] = cnt.get(k, 0) + 1
be = np.array([k for k, c in cnt.items() if c == 1]); be = be[(hc[be].mean(1)[:, 2] > 1.735) & ~((hc[be].mean(1)[:, 1] < -.070) & (hc[be].mean(1)[:, 2] < 1.865))]; bi, bj = np.unique(be, return_inverse=True); bj = bj.reshape(-1, 2); cen = np.array([-.0045, .015, 1.885]); P = hc[bi]                      # exactly on the skin border: any inset shows as a pale slit from behind
cv = np.concatenate([P, cen[None]]); tr = np.c_[bj, np.full(len(bj), len(bi))]; nrm = np.cross(cv[tr[:, 1]] - cv[tr[:, 0]], cv[tr[:, 2]] - cv[tr[:, 0]]); fl = (nrm * np.array([0, .45, 1.0])).sum(1) < 0; tr[fl] = tr[fl][:, ::-1]
# border normals follow the skin next to it, otherwise the cap catches light as a pale line at the nape
F = np.concatenate([F, (tr + len(V)).astype(np.int32)]); V = np.concatenate([V, cv]); UV = np.concatenate([UV, flat(cv)]); vn = np.empty(len(hsm.vertices) * 3, np.float32); hsm.vertex_normals.foreach_get("vector", vn); N = np.concatenate([N, vn.reshape(-1, 3)[bi], [[0, .41, .91]]]); C = np.concatenate([C, np.full((len(cv), 3), .5)])
s_ = np.load(ROOT + r"\work\cache\strands.npz"); F = np.concatenate([F, s_["f"] + len(V)]).astype(np.int32); nstr = len(s_["v"]); V = np.concatenate([V, s_["v"]]); UV = np.concatenate([UV, s_["uv"]]); N = np.concatenate([N, s_["n"]]); C = np.concatenate([C, s_["c"]])          # round 3: single hairs of step 24
me = bpy.data.meshes.new("Hair"); me.from_pydata(V.tolist(), [], F.tolist()); L = F.ravel()
uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", UV[L].astype(np.float32).ravel())
ca = me.color_attributes.new("Tint", "FLOAT_COLOR", "POINT"); ca.data.foreach_set("color", np.c_[C, np.ones(len(C))].astype(np.float32).ravel()); me.color_attributes.active_color = ca
me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); me.update(); me.normals_split_custom_set_from_vertices(N.astype(np.float32).tolist())
o = bpy.data.objects.new("Hair", me); arm = bpy.data.objects["Armature"]; col = bpy.data.objects["char1"].users_collection[0]; col.objects.link(o)
o.parent = arm; o.matrix_parent_inverse = bpy.data.objects["char1"].matrix_parent_inverse.copy(); o.matrix_basis = bpy.data.objects["char1"].matrix_basis.copy()
for g in bpy.data.objects["char1"].vertex_groups: o.vertex_groups.new(name=g.name)
o.vertex_groups["Head"].add(list(range(len(V))), 1.0, "REPLACE"); hso = bpy.data.objects["HeadSkin"]; first = len(V) - nstr - len(cv)
for k, vi in enumerate(bi):                                                      # border of the cap moves with the skin it closes
    ws = {hso.vertex_groups[g.group].name: g.weight for g in hsm.vertices[int(vi)].groups}; tot = sum(ws.values())
    if ws.get("Head", 0) / tot > .999: continue
    o.vertex_groups["Head"].remove([first + k])
    for nme, w in ws.items(): o.vertex_groups[nme].add([first + k], w / tot, "REPLACE")
md = o.modifiers.new("Armature", "ARMATURE"); md.object = arm
m = ns["pbr"]("Alex_Hair", ns["image"]("Hair_BaseColor", "hair_base.png", False), ns["image"]("Hair_ORM", "hair_orm.png", True), ns["image"]("Hair_Normal", "hair_normal.png", True), alpha=0.42, spec=0.5)     # 0.5 = glTF default, keeps the export a plain metallic-roughness material
nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); src = b.inputs["Base Color"].links[0].from_socket
mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs["Factor"].default_value = 1; vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Tint"
cs = [i for i in mx.inputs if i.type == "RGBA"]; nt.links.new(src, cs[0]); nt.links.new(vc.outputs[0], cs[1]); nt.links.new(next(s for s in mx.outputs if s.type == "RGBA"), b.inputs["Base Color"])
m.use_backface_culling = True; m.use_backface_culling_shadow = False; me.materials.append(m)
result = {"tris": len(F), "verts": len(V)}
