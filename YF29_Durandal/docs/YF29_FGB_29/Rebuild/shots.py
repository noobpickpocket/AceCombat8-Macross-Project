from pathlib import Path
import sys,bpy,math
sys.path.insert(0,str(Path.cwd()))
from mathutils import Vector
import studio
s=bpy.context.scene
s.camera.animation_data_clear();s.camera.data.animation_data_clear();s.camera.rotation_mode='XYZ'
mode,ver=sys.argv[-2:]
studio.engine(8 if mode=='proof' else 24)
s.render.resolution_x=s.render.resolution_y=650 if mode=='proof' else 1300
s.render.image_settings.compression=14
s.view_settings.exposure=-.28
def output(name):
 base=Path.cwd() if mode=='proof' else Path('../../outputs/YF29_FGB_29/Preview').resolve()
 s.render.filepath=str(base/(name+'_'+ver+'.png'))
 bpy.ops.render.render(write_still=True)
for loc in [(-9,1,26),(3,-9,25)]+([(0,17,14),(0,11,8)] if 'hands' in sys.argv or 'all' in sys.argv else []):
 l=bpy.data.lights.new('Edge','AREA');l.energy=1100;l.shape='RECTANGLE';l.size=8;l.size_y=5
 o=bpy.data.objects.new(l.name,l);s.collection.objects.link(o);o.location=loc
 if loc[1]>10:l.energy=850;l.size=4
 o.rotation_euler=(Vector((0,10 if loc[1]>10 else 0,15))-o.location).to_track_quat('-Z','Y').to_euler()
from angles import shots,cap
names=sys.argv[sys.argv.index('--')+1:-2]
if names and names!=['clay']:shots={n:shots[n]for n in names}
if 'clay' in sys.argv:
 for air in [a for a in bpy.data.materials if a.name.startswith(('01_Air','Crown ','Detail ','Trim '))]:
  n=air.node_tree;bs=next(x for x in n.nodes if x.type=='BSDF_PRINCIPLED')
  for slot,value in [('Base Color',(.36,.38,.41,1)),('Metallic',.34),('Roughness',.38),('Emission Color',(0,0,0,1))]:
   a=bs.inputs[slot]
   for l in list(a.links):n.links.remove(l)
   a.default_value=value
 for o in s.objects:
  if o.type=='LIGHT':o.data.energy*=.25
 d=bpy.data.lights.new('Rake','SUN');d.energy=4.8;d.angle=.13
 o=bpy.data.objects.new('Rake',d);s.collection.objects.link(o);o.rotation_euler=(-Vector((1,-.4,.48))).to_track_quat('-Z','Y').to_euler()
 shots={'Relief':shots['Head'],'ReliefB':shots['Collar']}
if mode=='still' and 'all' in sys.argv:shots={k:v for k,v in shots.items() if k in ['Head','Tail','Rail','Macro','Plan','Hands','Face','FinL','FinR','ObliqueL','ObliqueR','GL','GR']}
for key,(f,az,el,pt,w) in shots.items():
 s.frame_set(f)
 studio.look(az,el,pt,w,22)
 output(key)
