import bpy,math,os
from mathutils import Vector,Quaternion,Matrix
import numpy as np
s=bpy.context.scene
cam=s.camera
objs=s.objects
g=[o for o in objs if o.name.startswith('mg_290_') and o.type=='EMPTY']
b=[o for o in objs if o.name.startswith('mb_290_') and o.type=='EMPTY']
w=[o for o in objs if o.name.startswith('we_290_') and o.type=='EMPTY']
def children(n):return [o for o in n.children if o.type=='MESH']
def pts(o,inv=Matrix.Identity(4)):
 m=np.asarray(inv@o.matrix_world)
 v=np.empty(len(o.data.vertices)*3,dtype=np.float32)
 o.data.vertices.foreach_get('co',v)
 return v.reshape((-1,3))@m[:3,:3].T+m[:3,3]
def vlist(n):return np.vstack([pts(o) for o in children(n)])
def bb(v):return np.round(np.r_[v.min(0),v.max(0)],2)

def shot(a,e,pt,width):
 az=math.radians(a);el=math.radians(e)
 dr=Vector((-math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
 cam.location=Vector(pt)+dr*70
 cam.rotation_euler=(-dr).to_track_quat('-Z','Y').to_euler()
 cam.data.ortho_scale=width

air=[o for o in objs if o.name.startswith('mf_290_') and o.type=='EMPTY']
def rot(n,x=0,y=0,z=0):
 n.rotation_quaternion=Quaternion((0,1,0),math.radians(y))@Quaternion((1,0,0),math.radians(x))@Quaternion((0,0,1),math.radians(z))

batches=[air,g,b]
def pack(fr):return air if fr<=150 else (g if fr<=215 else b)
def node(row,tail):return next(n for n in row if n.name.endswith('_'+tail))

from pathlib import Path
import sys
kind=sys.argv[-1]
rig=batches['FGB'.index(kind)]
prefix=rig[0].name
frame={'F':1,'G':151,'B':216}[kind]
s.frame_set(frame)
assert not s['1 手动控制']
for obj in [*rig,*w]:
 for m in children(obj):
  m.animation_data_clear()
  m.hide_viewport=m.hide_render=False
socket=node(rig,'r_buki_fix')
w[0].animation_data_clear()
w[0].constraints.clear()
w[0].parent=socket
w[0].matrix_parent_inverse=Matrix.Identity(4)
w[0].matrix_basis=Matrix.Identity(4)
affected=[n for n in rig if n.animation_data and len(n.animation_data.drivers)]
print("Driven nodes", len(affected))
assert len(affected)==(10 if kind=='B' else 8)
s.frame_start=1;s.frame_end=150
samples=[]
saved=[]
refnames=[n.name for n in list(rig)+list(w)]
for f in range(1,151):
 s.frame_set(f)
 samples.append([n.matrix_basis.copy() for n in affected])
 saved.append([np.array(n.matrix_world) for n in list(rig)+list(w)])
ref=np.asarray(saved)
np.savez('motion17_'+kind+'.npz',world=ref,names=refnames)
assert np.max(abs(ref[0]-ref[-1]))<0.0005
for i,n in enumerate(affected):
 n.animation_data_clear()
 n.rotation_mode='QUATERNION'
 n.delta_location=Vector((0,0,0))
 n.delta_rotation_euler=(0,0,0)
 n.delta_rotation_quaternion=(1,0,0,0)
 n.delta_scale=(1,1,1)
 prev=None
 for f,pose in enumerate(samples,1):
  loc,rotation,scale=pose[i].decompose()
  if prev is not None and rotation.dot(prev)<0:rotation.negate()
  prev=rotation.copy()
  n.location=loc
  n.rotation_quaternion=rotation
  for path in ['location','rotation_quaternion']:
   n.keyframe_insert(data_path=path,frame=f)
 for c in n.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
  for key in c.keyframe_points:key.interpolation='LINEAR'
 s.frame_set(1)
bpy.ops.object.select_all(action='DESELECT')
for obj in [rig[0],*rig[0].children_recursive]:
 obj.select_set(True)
bpy.context.view_layer.objects.active=rig[0]
s.frame_set(1)
for f in [1,26,50,80,104,127,150]:
 s.frame_set(f)
 err=np.max(abs(ref[f-1]-np.array([n.matrix_world for n in rig+w])))
 assert err<0.0001,(f,err)
s.frame_set(1)
path=Path('../../outputs/YF29_HD_17/YF29_HD_17_'+kind+'.glb').resolve()

res=bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,
  export_frame_range=True,export_animation_mode='SCENE',export_anim_scene_split_object=False,
  export_current_frame=True,export_cameras=False,export_lights=False,
  export_yup=True,export_extras=False,export_normals=True,export_tangents=True,export_texcoords=True,export_draco_mesh_compression_enable=False)
print('exported',kind,res,path.stat().st_size)