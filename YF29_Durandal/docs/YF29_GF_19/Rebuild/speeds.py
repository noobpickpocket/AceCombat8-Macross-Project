import bpy,sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import studio
from fire import COLORS
from controls import val
s=bpy.context.scene;s.frame_set(248)
s.animation_data_clear();s.camera.animation_data_clear();s.camera.data.animation_data_clear()
studio.engine(20);studio.look(-125,21,(0,14.22,3.54),31.25,81)
s.render.resolution_x=1380;s.render.resolution_y=805
out=here/'../../outputs/YF29_GF_19/Preview'
jets=[o for o in s.objects if o.name.startswith('FX_')]
assert len(jets)==4
for k in [1050,2300,3900,5200,6500]:
 s['speed_kmh']=float(k)
 for o in s.objects:
  if o.name.startswith('BurnerLight_'):
   d=o.data;d.animation_data_clear()
   d.color=tuple(val(k,[(v,c[i]) for v,c in COLORS]) for i in range(3))
   d.energy=(12 if o.name.endswith('True') else 5)+(k/6500)*(205 if o.name.endswith('True') else 64)
 s.frame_set(248)
 for o in jets:
  speed=next(n for n in o.data.materials[0].node_tree.nodes if n.label=='Speed  /  km/h').outputs[0].default_value
  assert abs(speed-k)<.1,(o.name,speed,k)
 s.render.filepath=str((out/('Speed_'+str(k)+'.png')).resolve());bpy.ops.render.render(write_still=True)
