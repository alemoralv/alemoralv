"""Step 20 (Blender), round 3. Write the round 2 head skin (avatar_v7i_round2_before_join.blend) to work/cache/head_r2.npz: start point of 21."""
import bpy, numpy as np
R = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work"; o = bpy.data.objects["HeadSkin"]; me = o.data; n = len(me.vertices); L = len(me.loops)
co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); uv = np.empty(L * 2, np.float32); me.uv_layers["UVMap"].data.foreach_get("uv", uv); W = np.zeros((n, len(o.vertex_groups)), np.float32)
for v in me.vertices:
    for g in v.groups: W[v.index, g.group] = g.weight
np.savez(R + r"\cache\head_r2.npz", co=co.reshape(-1, 3), tri=np.array([p.vertices[:] for p in me.polygons]), uv=uv.reshape(-1, 3, 2), W=W, names=np.array([g.name for g in o.vertex_groups]))
result = {"verts": n, "tris": len(me.polygons)}
