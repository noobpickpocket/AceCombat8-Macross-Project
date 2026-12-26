from math import radians,cos,pi
from mathutils import Quaternion,Vector
from motion import gear
import bpy
def smooth(x):
 t=max(0.,min(1.,x));return t*t*(3-2*t)
SPEED=[(1,0),(36,280),(96,1050),(132,2300),(168,3900),(204,5200),(240,6500),(255,6500),(300,1250)]
def val(f,seq):
 for (a,p),(b,q) in zip(seq,seq[1:]):
  if f<=b:return p+(q-p)*smooth((f-a)/(b-a))
 return seq[-1][1]
def animate(n):
 s=bpy.context.scene;s.frame_start=1;s.frame_end=300;s.render.fps=24
 gear.apply(n)
 s.frame_set(1)
 pose={k:(o.rotation_quaternion.copy(),o.location.copy()) for k,o in n.items()}
 for f in range(1,301):
  def rot(k,axis,angle):
   o=n[k];o.rotation_quaternion=pose[k][0]@Quaternion(axis,radians(angle))
   o.keyframe_insert('rotation_quaternion',frame=f,group=k)
  def slide(k,dist):
   o=n[k];o.location=pose[k][1]+Vector((0,0,dist));o.keyframe_insert('location',frame=f,group=k)
  X=(1,0,0);Y=(0,1,0)
  rot('canopy02',X,-29*(1-smooth((f-5)/27)))
  rot('mune',X,-3*smooth((f-37)/48))
  flap=val(f,[(1,0),(29,8),(48,11),(91,0),(104,0),(119,10),(131,-7),(146,0)])
  yaw=val(f,[(1,0),(96,0),(110,14),(129,-13),(146,0)])
  tilt=val(f,[(1,0),(95,0),(117,-24),(128,-24),(149,0)])
  d=val(f,[(1,0),(146,0),(193,1),(243,1),(286,0)])
  up=smooth(d/.86);eject=smooth((d-.42)/.58);turn=smooth((d-.82)/.18)
  az=val(f,[(1,0),(190,0),(210,-29),(235,24),(249,0)])
  pitch=val(f,[(1,8),(191,8),(210,14),(230,9),(250,8)])
  rot('se2',X,78*up)
  rack=n['se3']
  rack.rotation_quaternion=Quaternion(X,radians(-78*up))@Quaternion(Y,radians(az*turn))@Quaternion(X,radians(-pitch*up))
  rack.keyframe_insert('rotation_quaternion',frame=f,group='se3')
  for side in ('l_','r_'):
   rot(side+'hane_02',X,tilt)
   rot(side+'hane2',X,-flap)
   rot(side+'biyoku2',Y,yaw)
   for key,offset in [('can_huta',-1.),('can_huta2',.38),('cannon',4.1)]:slide(side+key,eject*offset)
 for f,t in [(1,'01 | Ramp'),(36,'02 | Gear'),(96,'03 | Vectors'),(146,'04 | Lift'),(193,'05 | Traverse'),(240,'06 | Overdrive'),(286,'07 | Cruise')]:s.timeline_markers.new(t,frame=f)
 s.frame_set(1)
 for o in n.values():
  if o.animation_data and o.animation_data.action:
   ac=o.animation_data.action;ac.name='GF / '+o.name[6:]
   for c in ac.layers[0].strips[0].channelbags[0].fcurves:
    for p in c.keyframe_points:p.interpolation='LINEAR'
