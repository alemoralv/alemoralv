"""Step 11b (Blender). The old atlas packs shoe, skin and trouser patches edge to edge, so mip-maps in a web renderer bleed white specks into the black
trousers. Head and hair no longer use it: repack the body patches alone with gaps of about 5 px (wider gaps cost too much sharpness: 1,346 patches). No rotation, so the tangent-space normal map stays valid."""
import bpy, numpy as np
C = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\cache"; o = bpy.data.objects["char1"]; me = o.data; assert len(me.polygons) == 62798
def uv(): a = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", a); return a.reshape(-1, 2)
old = np.load(C + "/body.npz")["uv"]; me.uv_layers[0].data.foreach_set("uv", old.astype(np.float32).ravel())      # always start from the original layout
if bpy.context.object and bpy.context.object.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; me.uv_layers.active = me.uv_layers[0]
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT")
bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=False, scale=True, merge_overlap=False, margin_method="FRACTION", margin=.0012, shape_method="CONCAVE"); bpy.ops.object.mode_set(mode="OBJECT")
new = uv(); np.savez(C + "/body_pack.npz", uv=new); e = lambda a: np.linalg.norm(a[1::3] - a[::3], axis=1); k = e(new) / np.maximum(e(old), 1e-9); ok = e(old) > 1e-3
result = {"scale_median": float(np.median(k[ok])), "scale_range": [float(np.percentile(k[ok], 1)), float(np.percentile(k[ok], 99))], "uv_min": new.min(0).tolist(), "uv_max": new.max(0).tolist()}
