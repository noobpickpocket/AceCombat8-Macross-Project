from pathlib import Path
import bpy,json
from mathutils import Vector
s=bpy.context.scene;cam=s.camera;positions=[]
def v(p):return [round(k,5)for k in (p.x,p.z,-p.y)]
for f in range(1,s.frame_end+1):
 s.frame_set(f)
 m=cam.matrix_world
 loc=m.translation;target=m@Vector((0,0,-70))
 positions.append([*v(target),*v((loc-target)/70),round(cam.data.lens,4)])
Path('cameras.json').write_text(json.dumps(positions,separators=(',',':')))
