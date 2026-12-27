import bpy,sys,json,numpy as np
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path.cwd()))
from draw import tiles,patches
s=bpy.context.scene
s.name='YF-29  /  F + G + B    29'
out=Path('../../outputs/YF29_FGB_29').resolve()
bpy.context.preferences.filepaths.save_version=0
air=bpy.data.materials['01_Airframe']
def assign(patches,tiles,prefix):
 def mirror(n):return ('r_'+n[2:]) if n.startswith('l_') else n.replace('r_tuno','l_tuno').replace('l_neck','r_neck')
 detail=air.copy();detail.name=prefix+' | engraved shell'
 nt=detail.node_tree
 coord=nt.nodes.new('ShaderNodeUVMap');coord.uv_map='Crown_UV';coord.location=(-1300,150)
 for node in nt.nodes:
  if node.type!='TEX_IMAGE':continue
  if 'gb290_E' in node.image.name:continue
  name=node.image.name.replace('gb290',prefix).replace('_8K','')
  assert name.startswith(prefix+'_')
  kind=node.image.colorspace_settings.name
  img=bpy.data.images.load(str(out/'Textures'/name))
  img.colorspace_settings.name=kind;img.pack();img.filepath_raw='//Textures/'+name
  for f in img.packed_files:f.filepath=img.filepath_raw
  node.image=img
  nt.links.new(coord.outputs[0],node.inputs[0])

 counts=[0]*len(tiles)
 for name in sorted(set(p.part for p in patches)|set(mirror(p.part)for p in patches)):
  m=s.objects[name].data
  assert m.materials[0]==air
  m.materials.append(detail)
  new=m.uv_layers.get('Crown_UV') or m.uv_layers.new(name='Crown_UV')
  m.uv_layers.active_index=0;m.uv_layers[0].active_render=True
  for face in m.polygons:
   if face.material_index:continue
   xy=np.array([tuple(m.uv_layers[0].uv[i].vector)for i in face.loop_indices])*[4096,-4096]+[0,4096]
   for j,(x,y,w,h,tx,ty) in enumerate(tiles):
    if name not in (patches[j].part,mirror(patches[j].part)):continue
    if (xy.min(0)<[x+1,y+1]).any() or (xy.max(0)>[x+w-1,y+h-1]).any():continue
    face.material_index=len(m.materials)-1;counts[j]+=1
    for i,(u,v) in zip(face.loop_indices,xy):new.uv[i].vector=((tx+u-x)/1024,1-(ty+v-y)/1024)
    break
 print('UV1',counts,flush=True)
 assert min(counts)>0
 (out/'Checks'/('UV1_'+prefix+'.json')).write_text(json.dumps(dict(zip([p.name for p in patches],counts)),indent=2))

from draw import trim_patches,trim_tiles
assign(patches,tiles,'Detail')
assign(trim_patches,trim_tiles,'Trim')
if 'rig' in sys.argv:import action
s.frame_set(16)
s.render.fps=24
dest=out/'YF29_FGB_29.blend'
if 'proof' not in sys.argv:bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
