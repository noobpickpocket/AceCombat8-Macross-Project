import bpy,sys,json,numpy as np
from pathlib import Path
s=bpy.context.scene
out=Path(bpy.data.filepath).parent
s.frame_set(1)
obs=sorted([o for o in s.objects if o.type in ('MESH','EMPTY')],key=lambda o:o.name)
bpy.ops.object.select_all(action='DESELECT')
for o in obs:o.select_set(True)
names=[o.name for o in obs];mats=[]
for f in range(1,301):
 s.frame_set(f);mats.append([np.array(x.matrix_world) for x in obs])
np.savez('motion.npz',names=names,matrices=np.array(mats))
s.frame_set(1)
res=bpy.ops.export_scene.gltf(filepath=str(out/'YF29_GF_19.glb'),export_format='GLB',use_selection=True,
 export_frame_range=True,export_animation_mode='SCENE',export_anim_scene_split_object=False,
 export_current_frame=True,export_cameras=False,export_lights=False,export_yup=True,export_extras=False,
 export_normals=True,export_tangents=True,export_texcoords=True,export_draco_mesh_compression_enable=False)
print(res)
