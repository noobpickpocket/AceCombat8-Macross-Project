import sys,bpy,math,json,numpy as np
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from geo import upgrade
import controls,mount,studio
s=bpy.context.scene;s.name='YF-29 Durandal   /   19'
src=Path(sys.argv[-1])
out=(here/'../../outputs/YF29_GF_19').resolve()
tex=out/'Textures'
ref='--reference' in sys.argv
bpy.context.preferences.filepaths.save_version=0
n={o['part']:o for o in s.objects if o.type=='EMPTY'}
meshes=[(o,o['part']) for o in s.objects if o.type=='MESH']
for ob,k in list(meshes):
 if ob.data.materials[0].name.startswith('d0'):
  meshes.remove((ob,k));bpy.data.objects.remove(ob,do_unlink=True)
info={} if ref else upgrade.apply(meshes)
wep,gun=mount.attach(src,n['r_buki_fix'])
controls.animate(n)
studio.setup()
print('Gun',[(o.name,o.data.materials[0].name,o.data.materials[0]['source'],len(o.data.polygons)) for o,k in gun])
def mat(label,albedo=None,norm=None,orm=None,metal=.2,rough=.4,coat=0,em=None,intensity=1):
 m=bpy.data.materials.new(label);m.use_nodes=True
 t=m.node_tree;link=t.links.new;add=t.nodes.new
 bs=next(x for x in t.nodes if x.type=='BSDF_PRINCIPLED')
 bs.location=(240,320)
 next(x for x in t.nodes if x.type=='OUTPUT_MATERIAL').location=(670,330)
 def img(file,y,data=True):
  i=bpy.data.images.load(str(tex/(file+'.png')),check_existing=True)
  if data:i.colorspace_settings.name='Non-Color'
  x=add('ShaderNodeTexImage');x.image=i;x.location=(-500,y);x.label=file
  return x.outputs[0]
 bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
 bs.inputs['Coat Weight'].default_value=coat;bs.inputs['Coat Roughness'].default_value=.155 if label=='07_Canopy' else .245
 if albedo:link(img(albedo,460,False),bs.inputs['Base Color'])
 else:bs.inputs['Base Color'].default_value=(.025,.077,.142,1)
 if orm:
  spl=add('ShaderNodeSeparateColor');spl.location=(-85,110);link(img(orm,120),spl.inputs[0])
  link(spl.outputs[1],bs.inputs['Roughness']);link(spl.outputs[2],bs.inputs['Metallic'])
  tree=bpy.data.node_groups.get('glTF Material Output')
  if not tree:
   tree=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree');tree.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
  ao=add('ShaderNodeGroup');ao.node_tree=tree;ao.location=(-80,237);link(spl.outputs[0],ao.inputs['Occlusion'])
 if norm:
  nm=add('ShaderNodeNormalMap');nm.location=(-80,-235);link(img(norm,-235),nm.inputs['Color']);link(nm.outputs[0],bs.inputs['Normal'])
 if em:
  link(img(em,-570,False),bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=intensity
 return m
skin=mat('01_Airframe','gb290_00','gb290_Ref_N' if ref else 'gb290_N_GL','gb290_Ref_ORM' if ref else 'gb290_ORM',coat=.05 if ref else .18,em='gb290_E',intensity=1.2)
bodylight=mat('02_Luminaires','gb290_00',coat=.3,em='gb290_E',intensity=2.3)
lens=mat('03_Quartz','mb290_09','mb290_09_N','mb290_09_ORM',coat=.42,em='mb290_09',intensity=.68)
nose=mat('04_Sensor','mb290_08',metal=.1,rough=.24,coat=.42)
gear=mat('05_Undercarriage','mb250_tire','mb250_tire_N',metal=.16,rough=.54)
gunmat=mat('06_Gunpod','we_290','we_290_N_GL',metal=.44,rough=.37,coat=.07)
glass=mat('07_Canopy',metal=.38,rough=.14,coat=.68)
glassbs=next(x for x in glass.node_tree.nodes if x.type=='BSDF_PRINCIPLED')
glassbs.inputs['IOR'].default_value=1.49
glassbs.inputs['Transmission Weight'].default_value=.19
for ob,name in meshes+gun:
 a=ob.data;m=a.materials[0];source=m.get('source','')
 a.materials[0]=gunmat if (ob,name) in gun else (bodylight if m.name.startswith('body2') else {'gb290_00':skin,'mb290_02':glass,'mb290_09':lens,'mb290_08':nose,'mb250_tire':gear}[source])
 a.uv_layers.active.name='UVMap'
 ob.hide_render=False;ob.hide_set(False)
 if not ref and a.validate(verbose=False):raise RuntimeError('Invalid mesh '+ob.name)
 assert len(a.uv_layers.active.data)==len(a.loops)
 if ob.parent in n.values():ob['part']=name
 a.calc_loop_triangles()
bpy.ops.outliner.orphans_purge(do_recursive=True)
for im in bpy.data.images:
 if im.source=='FILE' and im.users:
  im.pack();im.filepath_raw='//Textures/'+Path(im.filepath).name
  for pack in im.packed_files:pack.filepath=im.filepath_raw
info.update(gun_triangles=sum(len(o.data.polygons) for o,k in gun),total_triangles=sum(len(o.data.polygons) for o,k in meshes+gun),gf_nodes=len(n),gun_nodes=len(wep),objects=len(meshes+gun))
print('STATS',info.get('before'),info.get('after'),info['total_triangles'],len(n),len(wep))
s.frame_set(96)
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   sp=area.spaces.active;sp.overlay.show_overlays=False;sp.shading.type='SOLID';sp.shading.color_type='TEXTURE';sp.shading.light='STUDIO';sp.shading.show_cavity=True;sp.region_3d.view_perspective='CAMERA'
if ref:
 bpy.ops.wm.save_as_mainfile(filepath=str(here/'ref.blend'),compress=True)
else:
 (out/'Checks/geometry.json').write_text(json.dumps(info,indent=2))
 bpy.ops.wm.save_as_mainfile(filepath=str(out/'YF29_GF_19.blend'),compress=True)
