import bpy,numpy as np
s=bpy.context.scene;s.frame_set(1)
allp=[];alluv=[];allm=[]
for o in s.objects:
 if o.type!='MESH' or not o.parent or not o.parent.name.startswith('mf_'):continue
 m=o.data
 v=np.asarray([o.matrix_world@x.co for x in m.vertices])
 tri=np.array([p.vertices[:] for p in m.polygons])
 uv=np.array([x.vector[:] for x in m.uv_layers.active.uv]).reshape(-1,3,2)
 uv[:,:,1]=1-uv[:,:,1]
 alluv.extend(uv)
 allp.extend(v[tri])
 allm.extend([int(m.materials[0].name.split('_')[-1])]*len(uv))
np.savez('source.npz',uv=alluv,p=allp,m=allm)