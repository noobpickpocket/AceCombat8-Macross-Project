"""Compare input and rebuilt scenes after saving and loading them independently."""
import sys,bpy,numpy as np,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import mode,labels,OUT,read,groups_data
def snapshot():
 s=bpy.context.scene;s.frame_set(s.frame_start)
 objs=sorted((o for o in s.objects if o.type in ['MESH','ARMATURE','EMPTY']),key=lambda x:x.name)
 refs={};total=0;zero=0;loose={}
 for o in objs:
  if o.type!='MESH':continue
  m=o.data;m.calc_loop_triangles()
  p=read(m.vertices,'co',3);t=read(m.loop_triangles,'vertices',3,'i')
  total+=len(t)
  a,b,c=p[t].astype('d').transpose(1,0,2)
  zero+=int((np.linalg.norm(np.cross(b-a,c-a),axis=1)==0).sum())
  assert np.isfinite(p).all()
  refs[o.name]=([l.name for l in m.uv_layers],[g.name for g in o.vertex_groups],p,groups_data(o,m),[v.name for v in m.materials if v])
 times=list(range(s.frame_start,s.frame_end+1)) if mode in ['fg','phase','forms'] else [1]
 poses=[]
 for f in times:
  s.frame_set(f)
  mat=[x.matrix_world for x in objs]
  mat.extend(b.matrix for x in objs if x.type=='ARMATURE' for b in x.pose.bones)
  poses.append(np.asarray(mat,dtype=np.float32))
 return refs,np.stack(poses),total,zero
old,m1,n1,z1=snapshot()
bpy.ops.wm.open_mainfile(filepath=str(OUT/(labels[mode]+'.blend')),load_ui=False)
new,m2,n2,z2=snapshot()
assert set(old)==set(new)
maxerr=float(np.abs(m1-m2).max())
assert maxerr<1e-4,maxerr
for key,(uv,gn,p,w,mats) in old.items():
 uv2,g2,p2,w2,mats2=new[key]
 assert (uv,gn,mats)==(uv2,g2,mats2),key
 assert np.array_equal(p,p2[:len(p)]),key
 if w is not None:assert np.array_equal(w,w2[:len(w)])
tex={}
for im in bpy.data.images:
 if im.source=='FILE' and im.users:
  tex[im.name]=[im.size[:],bool(im.packed_file)]
  assert min(im.size)>0 and im.packed_file,im.name
data=dict(source_triangles=n1,final_triangles=n2,zero_area_source=z1,zero_area_final=z2,frames=len(m1),nodes=len(m1[0]),max_matrix_delta=maxerr,meshes=len(old),maps=tex)
print('VALID',mode,n1,n2,z1,z2,len(m1),maxerr,len(tex),flush=True)
(OUT/'Checks'/(mode+'_verification.json')).write_text(json.dumps(data,indent=2))