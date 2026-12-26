import bpy,sys,math
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import fire,studio
from controls import val,SPEED
s=bpy.context.scene
out=(root/'../../outputs/YF29_GF_19').resolve()
s.render.film_transparent=False
def camera(f):
 if f<=36:
  k=(f-1)/35;return (-58+13*k,10+4*k,(0,-7.28,5.25),10.7+3.5*k,35)
 if f<=96:
  k=(f-37)/59;return (-63+22*k,-24-11*k,(0,-1.58+k*1.4,2.78),34+6*k,59)
 if f<=146:
  k=(f-97)/49;return (-64-47*k,21-6*k,(8.56,6.15+1.37*k,3.66),18.5+4.5*k,48)
 if f<=196:
  k=(f-147)/49;return (-151-8*k,14.5+6.5*k,(0,8.3+3.9*k,4.14+1.67*k),36.5+3.4*k,68)
 k=(f-197)/103
 return (-141+21*k,21-3.5*k,(0,6.8+2.17*math.sin(k*math.pi),4.04),44.5+3.8*math.sin(k*math.pi)-4.3*k,81)
def save():
 bpy.context.preferences.filepaths.save_version=0
 fire.install();studio.engine(16)
 for f in range(1,301):
  studio.look(*camera(f));s.camera.keyframe_insert(data_path='location',frame=f);s.camera.keyframe_insert(data_path='rotation_euler',frame=f);s.camera.data.keyframe_insert(data_path='lens',frame=f)
 s.frame_set(242);s.render.fps=24;s.render.resolution_x=1600;s.render.resolution_y=900
 s.render.filepath='//Demo/Flight_'
 for o in s.objects:
  if o.name.startswith('FX_'):o.display_type='BOUNDS'
 bpy.ops.wm.save_as_mainfile(filepath=str(out/'YF29_GF_19_FX.blend'),compress=True)
def render():
 frames=root/'frames';frames.mkdir(exist_ok=True)
 studio.engine(7)
 s.render.resolution_x=1280;s.render.resolution_y=720
 for f in range(1,301):
  dst=frames/('%04d.png'%f)
  if dst.exists() and dst.stat().st_size>65000:continue
  s.frame_set(f);s.render.filepath=str(dst);bpy.ops.render.render(write_still=True)
def qa():
 studio.engine(5);s.render.resolution_x=800;s.render.resolution_y=450
 for f in (1,48,75,119,148,191,200,244,300):
  s.frame_set(f);s.render.filepath=str(root/('qa'+str(f)+'.png'));bpy.ops.render.render(write_still=True)
if sys.argv[-1]=='save':save()
if sys.argv[-1]=='qa':qa()
if sys.argv[-1]=='render':render()
