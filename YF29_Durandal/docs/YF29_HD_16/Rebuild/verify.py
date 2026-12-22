import bpy,hashlib,sys,os,json,numpy as np
from pathlib import Path
out=Path('../../outputs/YF29_HD_16').resolve()
def snapshot():
 scene=bpy.context.scene
 names=sorted((o for o in scene.objects if o.type in ('EMPTY','ARMATURE','MESH')),key=lambda o:o.name)
 digest=hashlib.sha256()
 for obj in names:
  digest.update(obj.name.encode())
  if obj.type!='MESH':continue
  m=obj.data
  data=np.empty(len(m.vertices)*3,'f');m.vertices.foreach_get('co',data);digest.update(data.tobytes())
  ids=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',ids);digest.update(ids.tobytes())
  for u in m.uv_layers:
   data=np.empty(len(m.loops)*2,'f');u.uv.foreach_get('vector',data);digest.update(data.tobytes())
 frames=[]
 for f in range(scene.frame_start,scene.frame_end+1):
  scene.frame_set(f);frames.append(np.asarray([x.matrix_world for x in names],dtype='f'))
 imgs={im.name:hashlib.sha256(im.packed_file.data).hexdigest() for im in bpy.data.images if im.source=='FILE'}
 return digest.hexdigest(),np.stack(frames),imgs
src=Path(bpy.data.filepath)
filename=src.name.replace('HD_15','HD_16')
h1,m1,old=snapshot()
bpy.ops.wm.open_mainfile(filepath=str(out/filename),load_ui=False)
h2,m2,new=snapshot()
assert h1==h2 and np.array_equal(m1,m2)
assert set(old)==set(new) and len(new)==12
assert all(hashlib.sha256((out/'Textures'/'Forms'/k).read_bytes()).hexdigest()==v for k,v in new.items())
changes=sorted(k for k in new if old[k]!=new[k])
assert len(changes)==6
report=dict(model=filename,geometry_and_uv_equal=h1==h2,frames=len(m2),max_matrix_delta=float(abs(m1-m2).max()),matched_images=len(new),replaced=changes)
print('PASS',report)
(out/(src.stem.replace('HD_15','HD_16')+'_verification.json')).write_text(json.dumps(report,indent=2))