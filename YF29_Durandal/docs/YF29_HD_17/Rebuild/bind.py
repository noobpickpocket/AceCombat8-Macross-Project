import bpy,numpy as np,sys,hashlib,json
from pathlib import Path
out=Path('../../outputs/YF29_HD_17').resolve()
src=Path(bpy.data.filepath);target=out/src.name.replace('_16','_17')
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
 f0=scene.frame_current;frames=[]
 for f in range(scene.frame_start,scene.frame_end+1):
  scene.frame_set(f);frames.append(np.asarray([x.matrix_world for x in names],dtype='f'))
 scene.frame_set(f0)
 imgs={im.name:hashlib.sha256(im.packed_file.data).hexdigest() for im in bpy.data.images if im.source=='FILE'}
 return digest.hexdigest(),np.stack(frames),imgs
h1,m1,old=snapshot()
maps={}
for k in ('mb290_00','we_290'):
 f=out/'Textures/Forms'/(k+'_N_GL.png')
 im=bpy.data.images.load(str(f),check_existing=False)
 im.colorspace_settings.name='Non-Color';im.pack()
 rel='//'+f.relative_to(out).as_posix()
 im.filepath_raw=rel
 for pack in im.packed_files:pack.filepath=rel
 maps[k+'.png']=im
targets={}
for mat in bpy.data.materials:
 t=mat.node_tree
 if t is None:continue
 for p in [n for n in t.nodes if n.type=='BSDF_PRINCIPLED']:
  color=p.inputs['Base Color']
  if not color.is_linked:continue
  source=color.links[0].from_node
  if source.type!='TEX_IMAGE' or not source.image or source.image.name not in maps:continue
  assert not p.inputs['Normal'].is_linked
  im=maps[source.image.name]
  normal=t.nodes.new('ShaderNodeNormalMap');normal.name='YF29 Tangent';normal.label='Tangent space  /  +Y';normal.space='TANGENT';normal.uv_map='UVMap';normal.inputs['Strength'].default_value=1.0
  tex=t.nodes.new('ShaderNodeTexImage');tex.name='YF29 Relief';tex.label='4K  /  Non-Color';tex.image=im;tex.interpolation='Linear';tex.extension=source.extension
  x,y=p.location; tex.location=x-655,y-410;normal.location=x-286,y-400;source.location=x-655,y+45
  t.links.new(tex.outputs['Color'],normal.inputs['Color']);t.links.new(normal.outputs['Normal'],p.inputs['Normal'])
  targets[mat.name]=im.name
assert len(targets)==(6 if 'G_to_B' in src.name else 8)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False)
h2,m2,new=snapshot()
assert h1==h2 and np.array_equal(m1,m2) and len(new)==len(old)+2
assert all(new[k]==v for k,v in old.items())
assert all(hashlib.sha256((out/'Textures/Forms'/k).read_bytes()).hexdigest()==v for k,v in new.items())
for name,img in targets.items():
 nt=bpy.data.materials[name].node_tree; normal=next(x for x in nt.nodes if x.type=='BSDF_PRINCIPLED').inputs['Normal'].links[0].from_node
 tex=normal.inputs['Color'].links[0].from_node
 assert normal.type=='NORMAL_MAP' and normal.space=='TANGENT' and tex.image.name==img and tex.image.colorspace_settings.name=='Non-Color'
for o in bpy.context.scene.objects:
 if o.type=='MESH' and any(m and m.name in targets for m in o.data.materials):assert o.data.uv_layers.active.name=='UVMap'
report=dict(model=target.name,geometry_and_uv_equal=h1==h2,frames=len(m2),max_matrix_delta=float(abs(m1-m2).max()),matched_images=len(new),original_color_images=len(old),normal_mappings=targets)
print('PASS',report)
(out/'Checks'/(target.stem+'_verification.json')).write_text(json.dumps(report,indent=2))