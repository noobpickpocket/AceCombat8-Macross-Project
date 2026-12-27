from pathlib import Path
import bpy,numpy as np
s=bpy.context.scene
def read(seq,field,n,dt='f'):
 a=np.empty(len(seq)*n,dt);seq.foreach_get(field,a);return a.reshape(-1,n)
d={}
for f in [16,128,242]:
 s.frame_set(f)
 for o in s.objects:
  if o.type!='MESH' or o.hide_render:continue
  m=o.data;n=o.name
  p=read(m.vertices,'co',3);mat=np.asarray(o.matrix_world)
  w=d[n+'_'+str(f)]=p@mat[:3,:3].T+mat[:3,3]
  if f!=16:continue
  d[n+'_t']=read(m.loops,'vertex_index',1,'i').reshape(-1,3)
  d[n+'_m']=m.materials[0].name
  uv=d[n+'_u']=read(m.uv_layers.active.uv,'vector',2).reshape(-1,3,2)*[4096,-4096]+[0,4096]
  print(n,str(len(m.polygons)),m.materials[0].name,w.min(0).round(2),w.max(0).round(2),uv.min((0,1)).round().astype('i'),uv.max((0,1)).round().astype('i'))
np.savez('parts.npz',**d)
print([(i.name, i.size[:],i.colorspace_settings.name)for i in bpy.data.images if i.packed_file])
