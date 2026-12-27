import bpy,sys,json,math,numpy as np
from pathlib import Path
from mathutils import Quaternion,Vector,Matrix
from mathutils.bvhtree import BVHTree
s=bpy.context.scene
raw={}
def geo(o):
 if o in raw:return raw[o]
 m=o.data
 v=np.empty(len(m.vertices)*3,'f');m.vertices.foreach_get('co',v)
 i=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',i)
 raw[o]=(v.reshape(-1,3),i.reshape(-1,3))
 return raw[o]
def bbox(o):
 v,i=geo(o);mat=np.asarray(o.matrix_world)
 p=v@mat[:3,:3].T+mat[:3,3]
 return p.min(0),p.max(0),p,i
def hits(a,b):
 d={};trees={}
 def tree(o):
  if o not in trees:trees[o]=BVHTree.FromPolygons(d[o][2],d[o][3],all_triangles=True)
  return trees[o]
 found={}
 for x in a:
  d[x]=bbox(x)
  p,q=d[x][:2]
  for y in b:
   if y not in d:d[y]=bbox(y)
   u,v=d[y][:2]
   if (p>v).any() or (u>q).any():continue
   n=len(tree(x).overlap(tree(y)))
   if n:found[x.name+' '+y.name]=n
 return found
def hand(a):
 return [o for o in s.objects if o.type=='MESH' and (o.name.startswith(a+'_yubi')or o.name.startswith(a+'_te'))]
r=hand('r');l=hand('l')
others=[o for o in s.objects if o.type=='MESH' and not o.hide_render and o not in r+l]
def status():
 return hits(r,l),hits(l+r,others)
if __name__=='__main__':
 s.frame_set(16)
 print('original',status())
 wr=s.objects['mg_290_r_te'];wl=s.objects['mg_290_l_te']
 wr.rotation_quaternion=(.70710678,0,-.70710678,0)
 bpy.context.view_layer.update()
 print('stored',status())
 for o in r+l:
  print(o.name,*[x.round(2) for x in bbox(o)[:2]])
