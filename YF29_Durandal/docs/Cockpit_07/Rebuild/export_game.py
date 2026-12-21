import bpy,os,sys,json,math
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
s=bpy.context.scene
root=Path(__file__).resolve().parent
out=root/'Rebuilt'
out.mkdir(exist_ok=True)
cfg=json.loads((root/'materials07.json').read_text(encoding='utf-8-sig'))
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
panels='--panels' in args
template=next((Path(a).resolve() for a in args if not a.startswith('--')),None)
assert s.get('screens')==14, 'Open the CP07 source scene before exporting.'
assert template or not panels, 'Supply a PP0026-based CP07 FBX for the skinned panels variant.'
meshdata=[]; mats={}
vs=[];faces=[];uvs=[]
dg=bpy.context.evaluated_depsgraph_get()
count=0
for o in list(s.objects):
 if o.type not in {'MESH','FONT'} or o.name.startswith('Feed_'):continue
 ev=o.evaluated_get(dg);m=ev.to_mesh()
 if m is None or not len(m.polygons):continue
 mat=m.materials[0]
 nd=mat.node_tree.nodes.get('Principled BSDF')
 name=mat.name.split(' | ')[-1]
 props=[list(nd.inputs['Base Color'].default_value)[:3],nd.inputs['Roughness'].default_value,nd.inputs['Metallic'].default_value,list(nd.inputs['Emission Color'].default_value)[:3],nd.inputs['Emission Strength'].default_value]
 if name not in mats:mats[name]=[cfg[name][0],*props]
 idx=mats[name][0]
 count+=1
 n=len(vs)
 vs.extend(o.matrix_world@v.co for v in m.vertices)
 m.calc_loop_triangles()
 for tri in m.loop_triangles:
  v=tuple(n+i for i in tri.vertices)
  if tri.area<1.e-12:continue
  faces.append(v)
  if name in ('ENG','MDE','MFD'):
   u,v0,w,h={'MFD':(32,32,2400,1024),'ENG':(2464,32,1600,640),'MDE':(2464,704,1600,640)}[name]
   for li in tri.loops:
    x,z=m.uv_layers.active.data[li].uv
    uvs.append(((u+x*w)/4096,1-(v0+(1-z)*h)/2048))
  else:
   x=128+(idx%9)*240;y=1200+(idx//9)*255
   uvs.extend([((x+u)/4096,1-(y+v)/2048) for u,v in ((-22,-22),(23,-19),(17,24))])
 ev.to_mesh_clear()

print(count,len(vs),len(faces),len(uvs),list(mats))
assert len(uvs)==len(faces)*3

if panels:
 # Optional two-material build: retain interior-facing display surfaces for a translucent effect.
 first_panel=len(faces)
 uv_panels=uvs.copy()
 panel_count=0
 for o in sorted(s.objects,key=lambda ob:ob.name):
  if o.type!='MESH' or not o.name.startswith('Feed_'):continue
  panel_count+=1
  m=o.data
  n=len(vs)
  m.calc_loop_triangles()
  vs.extend(o.matrix_world@v.co for v in m.vertices)
  assert len(m.vertices)==29*29
  for tri in m.loop_triangles:
   ids=list(tri.loops)
   ijk=[m.loops[k].vertex_index for k in ids]
   if sum(i>=28*29 for i in ijk)>=2:continue
   a,b,c=[vs[n+idx] for idx in ijk]
   if (b-a).cross(c-a).dot(a)>0:ids.reverse()
   faces.append(tuple(n+m.loops[li].vertex_index for li in ids))
   for li in ids:
    vid=m.loops[li].vertex_index
    uvs.append(tuple(m.uv_layers.active.data[li].uv))
    uv_panels.append(((vid%29)/28,(vid//29)/28))
 assert panel_count==14
 assert len(uvs)==len(uv_panels)==len(faces)*3
s=bpy.data.scenes.new('CP07 Transfer')
bpy.context.window.scene=s
s.unit_settings.system='METRIC'
data=bpy.data.meshes.new('CP07 integrated surface')
data.from_pydata(vs,[],faces);data.update()
obj=bpy.data.objects.new('YF29_Cockpit_07',data);s.collection.objects.link(obj)
uv=data.uv_layers.new(name='UVMap')
for lp,co in zip(data.loops,uvs):
 uv.data[lp.index].uv=co
m=bpy.data.materials.new('MI_YF29_Cockpit_07')
m.use_nodes=True
nt=m.node_tree;link=nt.links.new
bs=nt.nodes.get('Principled BSDF')
def texture(kind,y):
 t=nt.nodes.new('ShaderNodeTexImage');t.location=(-650,y)
 t.image=bpy.data.images.load(str(root.parent/'Textures'/('T_CP07_'+kind+'.png')))
 if kind=='ORM':t.image.colorspace_settings.name='Non-Color'
 return t.outputs[0]
link(texture('BaseColor',300),bs.inputs['Base Color'])
link(texture('Emission',-325),bs.inputs['Emission Color'])
bs.inputs['Emission Strength'].default_value=1.35
orm=texture('ORM',0)
sep=nt.nodes.new('ShaderNodeSeparateColor');sep.location=(-300,-50)
link(orm,sep.inputs[0]);link(sep.outputs[1],bs.inputs['Roughness']);link(sep.outputs[2],bs.inputs['Metallic'])
data.materials.append(m)
if panels:
 surface=bpy.data.materials.new('MI_YF29_Panoramic_07')
 surface.use_nodes=True
 surface.diffuse_color=(.04,.21,.37,.04)
 pane=surface.node_tree.nodes.get('Principled BSDF')
 pane.inputs['Base Color'].default_value=(.04,.21,.37,1)
 pane.inputs['Alpha'].default_value=.04
 pane.inputs['Roughness'].default_value=.55
 data.materials.append(surface)
 for poly in data.polygons:
  if poly.index>=first_panel:poly.material_index=1;poly.use_smooth=True
 uv2=data.uv_layers.new(name='UVPanel',do_init=False)
 for a,b in zip(uv2.data,uv_panels):a.uv=b
 data.uv_layers.active_index=0
 data.uv_layers[0].active_render=True

obj.select_set(True);bpy.context.view_layer.objects.active=obj
bpy.context.view_layer.update()
if not panels:
 bpy.ops.export_scene.gltf(filepath=str(out/'YF29_Cockpit_07.glb'),export_format='GLB',use_selection=True,export_animations=False,export_cameras=False,export_extras=False,export_lights=False,export_yup=True,export_apply=True)
# Map the eye space axes to aircraft coordinates in cm.
from math import radians
s.unit_settings.scale_length=.01
if template:
 if template.parent==out.resolve():raise ValueError("Keep the input outside Rebuilt.")
 bpy.ops.import_scene.fbx(filepath=str(template),use_anim=False)
 rigs=[o for o in s.objects if o.type=='ARMATURE']
 assert len(rigs)==1
 arm=rigs[0]
 assert len(arm.data.bones)==51 and arm.data.bones[0].name=='BN_Body' and 'BN_CP' in arm.data.bones
 eye=(arm.matrix_world@arm.data.bones[0].matrix_local)@Vector((985.3535,76.0969,0.))
 assert (eye-Vector((985.3535,0.,76.0969))).length<.01
 for donor in list(s.objects):
  if donor.type=='MESH' and donor!=obj:
   bpy.data.objects.remove(donor,do_unlink=True)
 bpy.ops.object.select_all(action='DESELECT')
 arm.select_set(True);obj.select_set(True)
 bpy.context.view_layer.objects.active=arm
 data.transform(Matrix.Translation(eye)@Matrix.Rotation(-math.pi/2,4,'Z')@Matrix.Scale(100,4))
 data.update()
 obj.parent=arm
 obj.matrix_parent_inverse=arm.matrix_world.inverted()
 vg=obj.vertex_groups.new(name='BN_CP')
 vg.add(list(range(len(data.vertices))),1.0,'REPLACE')
 mod=obj.modifiers.new('CP','ARMATURE');mod.object=arm
 obj.name='SK_YF29_CP07_Panels' if panels else 'SK_YF29_CP07'
 bpy.context.view_layer.update()
 bpy.ops.export_scene.fbx(filepath=str(out/(obj.name+'.fbx')),use_selection=True,object_types={'ARMATURE','MESH'},mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,path_mode='RELATIVE',embed_textures=False)
print('CP07 export',len(data.polygons),len(data.materials),len(data.uv_layers))
