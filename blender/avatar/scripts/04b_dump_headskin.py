"""Step 04b (Blender). Write the head skin mesh, its UVs and tangent frames to work/cache/headskin.npz for the texture, hair and glasses steps."""
import bpy, numpy as np
o=bpy.data.objects['HeadSkin']; me=o.data
def g(n,attr,k,t=np.float32):
    a=np.empty(n[0]*k,t); return a
L=len(me.loops); V=len(me.vertices)
uv=np.empty(L*2,np.float32); me.uv_layers['UVMap'].data.foreach_get('uv',uv)
ou=np.empty(L*2,np.float32); me.uv_layers['OldUV'].data.foreach_get('uv',ou)
pv=np.empty(L,np.int32); me.loops.foreach_get('vertex_index',pv)
co=np.empty(V*3,np.float32); me.vertices.foreach_get('co',co)
ov=np.empty(V,np.int32); me.attributes['OrigVert'].data.foreach_get('value',ov)
oN=np.empty(L*3,np.float32); me.attributes['oN'].data.foreach_get('vector',oN)
oT=np.empty(L*3,np.float32); me.attributes['oT'].data.foreach_get('vector',oT)
oS=np.empty(L,np.float32); me.attributes['oS'].data.foreach_get('value',oS)
me.calc_tangents(uvmap='UVMap')
nT=np.empty(L*3,np.float32); me.loops.foreach_get('tangent',nT); nN=np.empty(L*3,np.float32); me.loops.foreach_get('normal',nN); nS=np.empty(L,np.float32); me.loops.foreach_get('bitangent_sign',nS); me.free_tangents()
np.savez(r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\cache\headskin.npz",uv=uv.reshape(-1,2),olduv=ou.reshape(-1,2),pv=pv.reshape(-1,3),co=co.reshape(-1,3),ov=ov,oN=oN.reshape(-1,3),oT=oT.reshape(-1,3),oS=oS,nT=nT.reshape(-1,3),nN=nN.reshape(-1,3),nS=nS)
