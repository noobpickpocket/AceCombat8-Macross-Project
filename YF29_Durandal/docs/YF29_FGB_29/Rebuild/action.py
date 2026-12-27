"""Extend an existing transformation with isolated actions, no drivers on delivery."""
import bpy,math,json,sys
from pathlib import Path
from mathutils import Quaternion,Vector,Euler
import linkage as lk,studio
from linkage import cubic
from math import sin,pi,radians
s=bpy.context.scene
out=Path('../../outputs/YF29_FGB_29').resolve()
s.frame_end=896
s.render.fps=24;s.render.fps_base=1.;s.use_preview_range=False
clips=[
 ('TRANSFORM',1,264,16,0,0,0,(0,0,0),0),
 ('DORSAL',265,337,16,-58,-43,24,(0,3.6,20.4),19.6),
 ('BANK',338,434,128,-31,-14,12,(0,-1,12.4),54.7),
 ('G BAY',435,507,128,-41,-9,1,(6.45,1.06,9.8),19.1),
 ('TRACK',508,604,242,8,43,7,(-1.3,-1.6,17.1),36.9),
 ('B BAY',605,677,242,-22,23,5,(3.3,-5.1,7.5),19.5),
 ('VISOR',678,750,242,35,27,9,(-1.66,-1.56,24.27),10.2),
 ('WING',751,823,16,-10,-21,66,(0,0.1,16.5),56.4),
 ('ANKLE',824,896,242,60,97,3,(2.2,-1.55,.05),16.6)]
Path('clips.json').write_text(json.dumps(clips))
(out/'Checks/Clips.json').write_text(json.dumps(clips,indent=1))
def ob(k):return s.objects['mg_290_'+k]
s.frame_set(264)
obs=[x for x in s.objects if x.type in ('EMPTY','MESH') and (x.animation_data or ('air_break' in x.name and x.type=='EMPTY' and x.name.endswith('cover')))]
assert all(o.rotation_mode=='QUATERNION' for o in obs)
last={}
def key(o,f,l,q):
 q=q.normalized()
 if o in last and q.dot(last[o])<0:q.negate()
 last[o]=q.copy();o.location=l;o.rotation_quaternion=q
 for path in ['location','rotation_quaternion']:o.keyframe_insert(data_path=path,frame=f)
for o in obs:key(o,264,o.location.copy(),o.rotation_quaternion.copy())
print('animated',len(obs),flush=True)
def quat(x=0,y=0,z=0):return Euler(tuple(map(radians,(x,y,z))),'XYZ').to_quaternion()
s.camera.rotation_mode='XYZ'
def focus(f):
 cam=s.camera
 cam.keyframe_insert(data_path='location',frame=f)
 cam.keyframe_insert(data_path='rotation_euler',frame=f)
 cam.data.keyframe_insert(data_path='lens',frame=f)
s.frame_set(264)
# Preserve the original camera exactly, even if its animation is in quaternion form.
original=json.loads(Path('basecam.json').read_text())
s.camera.animation_data_clear();s.camera.data.animation_data_clear()
for f,(x,z,my,a,c,mb,lens) in enumerate(original,1):
 d=Vector((a,-mb,c));s.camera.location=Vector((x,-my,z))+d*70
 s.camera.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler();s.camera.data.lens=lens
 focus(f)
for label,start,end,base,az,az2,el,pt,width in clips[1:]:
 s.frame_set(base);bpy.context.view_layer.update()
 pose={o:(o.location.copy(),o.rotation_quaternion.copy()) for o in obs}
 parent={o:o.parent.matrix_world.to_quaternion() if o.parent else Quaternion() for o in obs}
 s.timeline_markers.new(label,frame=start)
 if label.endswith('BAY'):
  lk.kind=label[0]
  lk.forward=Vector((0,-1,0)) if lk.kind=='G' else Vector((-.56,-.828,0)).normalized()
  js=[lk.Joint(side,u,k)for side,u in [('l',1),('r',-1)]for k in [1,-1]]
 print(label,start,flush=True)
 for f in range(start,end+1):
  t=(f-start)/(end-start);d=cubic(t);v=sin(2*pi*t)*sin(pi*t)**.65;h=sin(pi*t)**2
  studio.look(az+(az2-az)*d,el,pt,width);focus(f)
  change={}
  def rot(name,q,local=False,shift=(0,0,0)):
   o=ob(name);l,a=pose[o];b=parent[o]
   change[o]=(l+Vector(shift),a@q if local else b.inverted()@q@b@a)
  if label=='DORSAL':
   rise=cubic(t/.81);slide=cubic((t-.4)/.6)
   rot('se2',quat(78*rise),True)
   rot('se3',quat(-78*rise)@quat(-12*rise,10*cubic((t-.8)/.2)),True)
   for side in ('l_','r_'):
    for part,step in [('can_huta',-1),('can_huta2',.38),('cannon',4.10)]:rot(side+part,Quaternion(),True,(0,0,step*slide))
  if label=='BANK':
   rot('ido',quat(-4*h,19*v,-13*v),False,(1.5*v,0,.9*h))
   for j,sign in [('l_',1),('r_',-1)]:
    rot(j+'momo',quat(8*v*sign,-3*h*sign,2*v))
    rot(j+'asi',quat(-13*v*sign,4*v,0))
   rot('r_nino',quat(-10*h,0,5*v))
  if label=='TRACK':
   rot('program',quat(-5*h,3*v,-23*v))
   rot('atama',quat(-5*h,0,-11*v))
  if label=='VISOR':rot('atama',quat(-8*h,0,29*v))
  if label=='WING':
   for j,sign in [('l_',1),('r_',-1)]:
    rot(j+'hane1',quat(0,-5*d*sign,24*d*sign))
    rot(j+'hane_03',quat(0,0,-10*d*sign))
  if label=='ANKLE':
   for j,sign in [('l_',1),('r_',-1)]:
    rot(j+'asi',quat(14*d,0,3*d*sign))
    rot(j+'tsume',quat(24*d))
    rot(j+'kakato',quat(-18*d))
  if label.endswith('BAY'):
   if label=='G BAY':
    rot('l_ude',Quaternion((0,0,1),-.36*cubic(t/.42)))
    rot('r_te',quat(0,0,-45*cubic(t/.42)))
   for j in js:
    l,q,z=j.fit(t);change[j.n]=(l,q)
    change[j.h]=(pose[j.h][0],Quaternion((0,0,1),z)@pose[j.h][1])
  for o,(l,q) in ({**pose,**change} if f in (start,end) else change).items():key(o,f,l,q)
for o in obs+[s.camera,s.camera.data]:
 for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
  for k in c.keyframe_points:k.interpolation='LINEAR'
s.frame_set(1)
