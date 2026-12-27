import bpy,sys,math
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from studio import engine,look
s=bpy.context.scene
s.camera.animation_data_clear();s.camera.data.animation_data_clear();s.camera.rotation_mode='XYZ'
engine(7)
s.render.resolution_x=960;s.render.resolution_y=720
dest=Path('../../outputs/YF29_FGB_29/Preview/Survey').resolve()
dest.mkdir(exist_ok=True)
for form,frame,at,w in [('F',16,(0,1,17),45),('G',128,(0,.4,13.4),46),('B',242,(0,-.2,12.6),46)]:
 s.frame_set(frame)
 for i,(az,el) in enumerate([(-35,33),(50,-47),(118,12),(-152,-20),(180,44),(0,86)]):
  look(az,el,at,55 if i==5 else w+6,79)
  s.render.filepath=str(dest/f'{form}_{i}.png')
  bpy.ops.render.render(write_still=True)
