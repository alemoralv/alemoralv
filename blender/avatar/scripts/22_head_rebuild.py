"""Step 22 (Blender), round 3. Replace the mesh of HeadSkin by head_r3.npz (step 21); weights, parent and material stay."""
import bpy, numpy as np
CA = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\cache"; d = np.load(CA + r"\head_r3.npz"); o = bpy.data.objects["HeadSkin"]; old = o.data; mat = bpy.data.materials["Alex_Head"]
me = bpy.data.meshes.new("HeadSkin"); me.from_pydata(d["co"].tolist(), [], d["tri"].tolist()); uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", d["uv"].astype(np.float32).ravel()); me.polygons.foreach_set("use_smooth", np.ones(len(d["tri"]), bool)); me.materials.append(mat); me.update()
assert len(me.polygons) == len(d["tri"]); o.data = me; names = [str(n) for n in d["names"]]; W = d["W"]          # vertex groups live on the mesh: make them again
o.vertex_groups.clear()
for n in names: o.vertex_groups.new(name=n)
if old.users == 0: bpy.data.meshes.remove(old)
for k, n in enumerate(names):
    g = o.vertex_groups[n]; ws = W[:, k]
    for w in np.unique(ws[ws > 0]) if (ws > 0).any() and len(np.unique(ws)) < 400 else []: g.add(np.where(ws == w)[0].tolist(), float(w), "REPLACE")
    if len(np.unique(ws)) >= 400:
        for i in np.where(ws > 0)[0]: g.add([int(i)], float(ws[i]), "REPLACE")
for n in ("Head_BaseColor", "Head_ORM", "Head_Normal"): bpy.data.images[n].reload()
result = {"verts": len(me.vertices), "tris": len(me.polygons), "unweighted": sum(1 for v in me.vertices if not v.groups), "images": [bpy.data.images[n].filepath for n in ("Head_BaseColor", "Head_ORM", "Head_Normal")]}
