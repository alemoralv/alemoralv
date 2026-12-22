"""Step 04c (Blender). Write the body mesh to work/cache/body.npz for step 11 and the collar colour in step 05 (order: 04, 04b, 04c, 11, 05, 07, 09, then 06, 10, 08, 12, 13, 14)."""
import bpy, numpy as np
me=bpy.data.objects['char1'].data; L=len(me.loops); V=len(me.vertices)
uv=np.empty(L*2,np.float32); me.uv_layers[0].data.foreach_get('uv',uv); pv=np.empty(L,np.int32); me.loops.foreach_get('vertex_index',pv); co=np.empty(V*3,np.float32); me.vertices.foreach_get('co',co)
nN=np.empty(L*3,np.float32); me.loops.foreach_get('normal',nN)
np.savez(r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\cache\body.npz",uv=uv.reshape(-1,2),pv=pv.reshape(-1,3),co=co.reshape(-1,3),n=nN.reshape(-1,3))
result={'v':V,'t':L//3,'mats':[m.name for m in me.materials],'uv':[u.name for u in me.uv_layers],'mats_all':[(m.name,m.users) for m in bpy.data.materials]}
