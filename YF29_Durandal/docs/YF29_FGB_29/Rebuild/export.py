import bpy,sys,json,numpy as np
from pathlib import Path
s=bpy.context.scene
out=Path(bpy.data.filepath).parent
air=bpy.data.materials['01_Airframe']
import hashlib
tex={}
for im in bpy.data.images:
 if im.source!='FILE' or not im.users:continue
 assert im.packed_file,im.name
 name=Path(im.filepath.lstrip('/')).name
 data=bytes(im.packed_file.data)
 assert data==(out/'Textures'/name).read_bytes(),name
 tex[name]=hashlib.sha256(data).hexdigest()
for name in ['gb290_E.png','we_290.png','we_290_N_GL.png']:
 assert tex[name]==hashlib.sha256((out.parent/'YF29_GF_26/Textures'/name).read_bytes()).hexdigest()
(out/'Checks/Textures.json').write_text(json.dumps(tex,indent=1))
s.frame_set(1)
obs=sorted([o for o in s.objects if o.type in ('MESH','EMPTY')],key=lambda o:o.name)
bpy.ops.object.select_all(action='DESELECT')
for o in obs:o.select_set(True)
names=[o.name for o in obs];mats=[]
for f in range(1,s.frame_end+1):
 s.frame_set(f);mats.append([np.array(x.matrix_world) for x in obs])
np.savez('motion.npz',names=names,matrices=np.array(mats))
s.frame_set(1)
res=bpy.ops.export_scene.gltf(filepath=str(out/'YF29_FGB_29.glb'),export_format='GLB',use_selection=True,
 export_frame_range=True,export_animation_mode='SCENE',export_anim_scene_split_object=False,
 export_current_frame=True,export_cameras=False,export_lights=False,export_yup=True,export_extras=False,
 export_normals=True,export_tangents=True,export_texcoords=True,export_draco_mesh_compression_enable=False)
assert 'FINISHED' in res











from pathlib import Path
import bpy,numpy as np,json,struct,hashlib
out=(Path.cwd()/'../../outputs/YF29_FGB_29').resolve()
glb=out/'YF29_FGB_29.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
assert 'FINISHED' in bpy.ops.import_scene.gltf(filepath=str(glb))
s=bpy.context.scene;d=np.load('motion.npz')
obs=[s.objects.get(str(n)) for n in d['names']]
assert all(obs),[str(x)for x,o in zip(d['names'],obs)if o is None][:12]
delta=[]
for f,m in enumerate(d['matrices'],1):
 s.frame_set(f)
 delta.append(np.abs(m-np.array([np.asarray(o.matrix_world) for o in obs])).max())
print('motion',max(delta),np.argmax(delta)+1)
data=glb.read_bytes();end=20+struct.unpack_from('<I',data,12)[0]
g=json.loads(data[20:end])
sha=lambda b:hashlib.sha256(b).hexdigest()
sums={sha(f.read_bytes()):f.name for f in (out/'Textures').glob('*.png')}
textures=[]
for im in g['images']:
 v=g['bufferViews'][im['bufferView']];st=end+8+v.get('byteOffset',0)
 textures.append(sums.get(sha(data[st:st+v['byteLength']]),im['name']))
count=0
for a in g['meshes']:
 for p in a['primitives']:
  v=g['accessors'][p['indices']]
  assert v['count']%3==0
  count+=v['count']//3
  assert 'TEXCOORD_0' in p['attributes'] and 'NORMAL' in p['attributes']
  if 'normalTexture' in g['materials'][p['material']]:assert 'TANGENT' in p['attributes']
assert count==194598
assert all(name in textures for name in ('Fin_Outer.png','Crown_00.png','Crown_N_GL.png','Crown_ORM.png','Detail_00.png','Detail_ORM.png','Detail_N_GL.png','Trim_N_GL.png','Trim_00.png','Trim_ORM.png'))
assert all('biyoku_decalShape' not in nd.get('name','') for nd in g['nodes'])
for mat in g['materials']:
 if mat.get('name','').startswith(('Fin |','Crown |','Detail |','Trim |')):
  assert mat['pbrMetallicRoughness']['baseColorTexture']['texCoord']==1,mat
  if mat['name'].startswith(('Crown','Detail','Trim')):assert mat['normalTexture']['texCoord']==1
assert 'gb290_00.png' in textures
assert max(delta)<.00015 and 'gb290_N_GL.png' in textures and 'gb290_ORM.png' in textures
report=dict(triangles=count,objects=len(obs),frames=len(delta),maximum_matrix_error=float(max(delta)),images=textures,tangents=True,animation_channels=len(g['animations'][0]['channels']))
print(report)
(out/'Checks/glb.json').write_text(json.dumps(report,indent=2))
