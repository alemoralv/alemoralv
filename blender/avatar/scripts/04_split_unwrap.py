"""Step 04 (Blender). Apply the new surface, drop the old hair, split head skin from body, unwrap the head.

char1     -> body only (shirt below the collar band, arms, trousers, shoes), original UVs + custom normals
HeadSkin  -> face, ears, neck, collar band: welded, face refined once, new UV layer "UVMap" (old one kept as "OldUV")
"""
import bpy, bmesh, math
import numpy as np

ROOT = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar"
sh = np.load(ROOT + r"\work\cache\shell.npz"); sp = np.load(ROOT + r"\work\cache\shape.npz")
Vn, inv, dropT = sh["V"], sp["inv"], sh["dropT"]
o = bpy.data.objects["char1"]
if "HeadSkin" in bpy.data.objects or "Body" in o.data.name:      # re-run: fetch the untouched step 01 mesh again
    if "HeadSkin" in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects["HeadSkin"])
    with bpy.data.libraries.load(ROOT + r"\work\avatar_v1.blend") as (src, dst): dst.meshes = ["Mesh_0"]
    mat = o.data.materials[0]; o.data = dst.meshes[0]; o.data.materials[0] = mat
    for m_ in [m for m in bpy.data.meshes if m.users == 0]: bpy.data.meshes.remove(m_)
me = o.data
N0 = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", N0); N0 = N0.reshape(-1, 3)
if "OrigVert" not in me.attributes: me.attributes.new("OrigVert", "INT", "POINT").data.foreach_set("value", np.arange(len(me.vertices), dtype=np.int32))
me.vertices.foreach_set("co", Vn[inv].astype(np.float32).ravel()); me.update()

# collar: height of its inner edge by azimuth around the neck, and how far below it the band ends
TH = [0, 25, 42.7, 59.7, 75, 92.8, 106.8, 129, 180]; ZI = [1.6470, 1.6520, 1.6620, 1.6768, 1.6900, 1.7062, 1.7138, 1.7152, 1.7154]
ZB = [0.0225, 0.0225, 0.0215, 0.019, 0.016, 0.0135, 0.0135, 0.016, 0.0175]
def cut(co):
    th = np.abs(np.degrees(np.arctan2(co[:, 0] + 0.004, -(co[:, 1] - 0.02)))); return np.interp(th, TH, ZI) - np.interp(th, TH, ZB)
co = Vn[inv]
isH = (co[:, 2] > cut(co)) & (co[:, 2] > 1.60) & ((co[:, 2] > 1.76) | (np.hypot(co[:, 0] + 0.004, (co[:, 1] - 0.02) * 0.9) < 0.135))
pv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", pv); pv = pv.reshape(-1, 3)   # all triangles
# dropT is indexed on the source triangles, same order as polygons
fh = isH[pv].all(1); keep = ~dropT

# tangent frames of the old map for the normal transfer
me.calc_tangents(uvmap=me.uv_layers[0].name)
TA = np.empty(len(me.loops) * 3, np.float32); me.loops.foreach_get("tangent", TA); SG = np.empty(len(me.loops), np.float32); me.loops.foreach_get("bitangent_sign", SG); me.free_tangents()
for nm, arr in (("oN", N0), ("oT", TA.reshape(-1, 3))):
    a = me.attributes.get(nm) or me.attributes.new(nm, "FLOAT_VECTOR", "CORNER"); a.data.foreach_set("vector", arr.astype(np.float32).ravel())
a = me.attributes.get("oS") or me.attributes.new("oS", "FLOAT", "CORNER"); a.data.foreach_set("value", SG)

def subset(mask, name):
    m2 = me.copy(); m2.name = name; bm = bmesh.new(); bm.from_mesh(m2); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, mask) if not k], context="FACES"); bm.to_mesh(m2); bm.free(); return m2
body = subset(keep & ~fh, "Body"); head = subset(keep & fh, "HeadSkin")
ho = bpy.data.objects.new("HeadSkin", head); bpy.context.scene.collection.objects.link(ho); ho.parent = o.parent
for g in o.vertex_groups: ho.vertex_groups.new(name=g.name)
mod = ho.modifiers.new("Armature", "ARMATURE"); mod.object = o.parent
old_mesh = o.data; o.data = body; bpy.data.meshes.remove(old_mesh)
head.uv_layers[0].name = "OldUV"

# weld, keep the biggest component, refine the face
bm = bmesh.new(); bm.from_mesh(head)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
seen = set(); comps = []
for v in bm.verts:
    if v in seen: continue
    st = [v]; seen.add(v); c = []
    while st:
        q = st.pop(); c.append(q)
        for e in q.link_edges:
            w = e.other_vert(q)
            if w not in seen: seen.add(w); st.append(w)
    comps.append(c)
comps.sort(key=len, reverse=True)
for c in comps[1:]: bmesh.ops.delete(bm, geom=c, context="VERTS")
for _ in range(3):      # single-triangle flaps hanging on an edge, then pinholes
    fl = [f for f in bm.faces if any(len(e.link_faces) > 2 for e in f.edges) and any(e.is_boundary for e in f.edges)]
    if fl: bmesh.ops.delete(bm, geom=fl, context="FACES")
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=14)
# upper border: slide the ragged edge on to a smooth line on the skull a few millimetres inside the hair
import mathutils
_s = np.load(ROOT + r"\work\cache\shell.npz"); Pk, St, hs_ = _s["Pskin"], _s["ST"], _s["h"]
near = St[(hs_[St] > -0.004).any(1) & (hs_[St] < 0.018).all(1)]; bc = np.array([(i, j, 9 - i - j) for i in range(10) for j in range(10 - i)]) / 9.0
smp = np.einsum("kb,tbc->tkc", bc, Pk[near]).reshape(-1, 3); shh = (bc @ hs_[near].T).T.ravel(); ok = np.abs(shh - 0.0055) < 0.0007; smp = smp[ok]
kd = mathutils.kdtree.KDTree(len(smp)); [kd.insert(q, i) for i, q in enumerate(smp)]; kd.balance()
def upper(): return [v for v in bm.verts if v.is_boundary and v.co.z > 1.735 and abs(v.co.x + 0.0045) < 0.0775]
long_ = [e for e in bm.edges if e.is_boundary and e.calc_length() > 0.004 and all(v.co.z > 1.735 for v in e.verts)]
bmesh.ops.subdivide_edges(bm, edges=long_, cuts=1); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
ub = upper(); mv = []
for v in ub:
    q, i, dist = kd.find(v.co)
    if dist < 0.024: mv.append(dist); v.co = q
ubs = set(ub); ring = set(ub)
for _ in range(4): ring |= {e.other_vert(v) for v in ring for e in v.link_edges}
ring = [v for v in ring if v not in ubs and not v.is_boundary and abs(v.co.x + 0.0045) < 0.0775]
for _ in range(8): bmesh.ops.smooth_vert(bm, verts=ring, factor=0.4, use_axis_x=True, use_axis_y=True, use_axis_z=True)
for _ in range(2):      # border vertices bunch up after the slide: merge them along the line
    bmesh.ops.dissolve_degenerate(bm, dist=0.0004, edges=[e for e in bm.edges if e.is_boundary])
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
tri0 = len(bm.faces)
def inface(p): return p.y < -0.035 and p.z > 1.705 and p.z < 1.92 and abs(p.x + 0.0045) < 0.062
es = [e for e in bm.edges if inface(e.verts[0].co) and inface(e.verts[1].co) and e.calc_length() > 0.0016]
bmesh.ops.subdivide_edges(bm, edges=es, cuts=1, smooth=0.0, use_grid_fill=True)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
nv = [v for v in bm.verts if inface(v.co)]
for _ in range(3): bmesh.ops.smooth_vert(bm, verts=nv, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)
bm.to_mesh(head); bm.free()
for a in [x.name for x in head.attributes if x.name in ("custom_normal", "sharp_edge", "sharp_face")]: head.attributes.remove(head.attributes[a])
head.shade_smooth(); head.update()

# seam down the back of the neck, unwrap
uvn = head.uv_layers.new(name="UVMap"); head.uv_layers.active = uvn; uvn.active_render = True
bpy.ops.object.select_all(action="DESELECT") if bpy.context.mode == "OBJECT" else None
ho.select_set(True); bpy.context.view_layer.objects.active = ho
bm = bmesh.new(); bm.from_mesh(head)
back = [v for v in bm.verts if v.is_boundary and v.co.z > 1.735 and v.co.y > 0.05]; bot = [v for v in bm.verts if v.is_boundary and v.co.z < 1.7045 and v.co.y > 0.082]
a = min(back, key=lambda v: abs(v.co.x + 0.004)); b = min(bot, key=lambda v: abs(v.co.x + 0.004))
import heapq
D = {a: 0}; pr = {}; hq = [(0, 0, a)]; c = 0
while hq:
    d0, _, v = heapq.heappop(hq)
    if v == b: break
    for e in v.link_edges:
        w = e.other_vert(v); nd = d0 + e.calc_length() * (1 + 40 * abs(w.co.x + 0.004))
        if nd < D.get(w, 1e9): D[w] = nd; pr[w] = (v, e); c += 1; heapq.heappush(hq, (nd, c, w))
v = b; ns = 0
while v != a: v, e = pr[v]; e.seam = True; ns += 1
bcount = sum(1 for e in bm.edges if e.is_boundary); nonman = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
bm.to_mesh(head); bm.free()
co = np.empty(len(head.vertices) * 3, np.float32); head.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
def bump(c, r): return np.clip(1.6 - np.linalg.norm((co - np.array(c)) / np.array(r), axis=1), 0, 1)
wgt = np.maximum.reduce([bump((-0.008, -0.14, 1.815), (.028, .040, .034)), bump((-0.008, -0.115, 1.765), (.050, .05, .036)), 0.8 * bump((-0.008, -0.105, 1.846), (.062, .05, .022))])
g = ho.vertex_groups.get("UVW") or ho.vertex_groups.new(name="UVW")
for i, w in enumerate(wgt): g.add([i], float(w), "REPLACE")
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.unwrap(method="MINIMUM_STRETCH", fill_holes=True, no_flip=True, iterations=40, use_weights=True, weight_group="UVW", weight_factor=1.6, margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")
ho.vertex_groups.remove(ho.vertex_groups["UVW"])
result = {"body_tris": len(body.polygons), "head_tris0": tri0, "head_tris": len(head.polygons), "components": [len(c) for c in comps][:6], "seam_edges": ns, "boundary": bcount, "nonmanifold": nonman, "border_moved": [len(mv), round(max(mv) * 1000, 1), round(sum(mv) / len(mv) * 1000, 1)], "body_verts": len(body.vertices)}
