import bpy,sys
import numpy as np
from pathlib import Path
kind=sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.fps=30
res=bpy.ops.import_scene.gltf(filepath=str(Path('../../outputs/YF29_HD_15/YF29_HD_15_'+kind+'.glb').resolve()))
assert 'FINISHED' in res
ref=np.load('motion15_'+kind+'.npz')
names=list(ref['names'])
nodes=[s.objects.get(str(n)) for n in names]
print("objects",len(nodes),"missing",[n for n,o in zip(names,nodes) if not o][:10])
assert all(nodes)
assert all(im.packed_file for im in bpy.data.images if im.source=='FILE')
diff=[]
for f in range(1,151):
 s.frame_set(f)
 actual=np.array([n.matrix_world for n in nodes])
 delta=np.max(abs(ref['world'][f-1]-actual),axis=(1,2))
 diff.append(max(delta))
 if f==50:print(f,max(delta),names[np.argmax(delta)])
print("import max matrix delta",max(diff),'at',np.argmax(diff)+1)
assert max(diff)<0.00015