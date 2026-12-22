"""Step 08b (Blender), round 2. Move the head skin to the photo-fitted shape of 05b. Run on avatar_v7_before_join.blend, before 08 (hair) and 10 (glasses)."""
import bpy, numpy as np
CA = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\cache"; F = np.load(CA + r"\face_fit.npz"); me = bpy.data.objects["HeadSkin"].data; n = len(me.vertices)
old = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", old); old = old.reshape(-1, 3); new = F["new"].astype(np.float32) / 1000
assert len(new) == n
cnt = {}
for p in me.polygons:
    for k in p.edge_keys: cnt[k] = cnt.get(k, 0) + 1
b = np.unique([k for k, c in cnt.items() if c == 1]); neck = b[old[b, 2] < 1.72]; gap = np.linalg.norm(new[neck] - old[neck], axis=1).max() * 1000
new[neck] = old[neck]; me.vertices.foreach_set("co", new.ravel()); me.update()
result = {"verts": n, "max_move_mm": float(np.linalg.norm(new - old, axis=1).max() * 1000), "neck_border_moved_mm_before_pin": float(gap), "top_z": float(new[:, 2].max())}
