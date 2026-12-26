from pathlib import Path
import bpy,numpy as np,json,struct,hashlib
out=(Path.cwd()/'../../outputs/YF29_GF_19').resolve()
glb=out/'YF29_GF_19.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
assert 'FINISHED' in bpy.ops.import_scene.gltf(filepath=str(glb))
s=bpy.context.scene;d=np.load('motion.npz')
obs=[s.objects.get(str(n)) for n in d['names']]
assert all(obs)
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
 textures.append(sums[sha(data[st:st+v['byteLength']])])
count=0
for a in g['meshes']:
 for p in a['primitives']:
  v=g['accessors'][p['indices']]
  assert v['count']%3==0
  count+=v['count']//3
  assert 'TEXCOORD_0' in p['attributes'] and 'NORMAL' in p['attributes']
  if 'normalTexture' in g['materials'][p['material']]:assert 'TANGENT' in p['attributes']
assert count==70799
assert max(delta)<.00015 and 'gb290_N_GL.png' in textures and 'gb290_ORM.png' in textures
report=dict(triangles=count,objects=len(obs),frames=len(delta),maximum_matrix_error=float(max(delta)),images=textures,tangents=True,animation_channels=len(g['animations'][0]['channels']))
print(report)
(out/'Checks/glb.json').write_text(json.dumps(report,indent=2))
