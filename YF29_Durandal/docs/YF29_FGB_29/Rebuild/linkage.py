"""YF-29 leg bays, rigid local linkage in the original leg frames."""
import math,bpy,sys,numpy as np
from pathlib import Path
from mathutils import Vector,Quaternion,Matrix
s=bpy.context.scene
def mesh(n):return [o for o in n.children if o.type=='MESH']
from mathutils.bvhtree import BVHTree
import json
pref='mg_290_'
def cubic(t):
 t=max(0,min(1,t));return t*t*(3-2*t)
def local(ms,n):
 p=[];t=[]
 for o in ms:
  m=n.matrix_world.inverted()@o.matrix_world
  k=len(p);p.extend([m@v.co for v in o.data.vertices])
  t.extend([tuple(k+i for i in f.vertices)for f in o.data.polygons])
 def make(r=Matrix.Identity(3),xyz=Vector()):
  return BVHTree.FromPolygons([r@v+xyz for v in p],t,all_triangles=True)
 return make
class Joint:
 def __init__(self,side,u,k):
  self.u=u;self.k=k
  n=self.n=s.objects[pref+side+'_air_break'+(''if k==1 else '2')]
  lid=self.h=s.objects[n.name+'_cover']
  self.skin=mesh(n)
  self.shin=n.parent
  self.mount=mesh(n.parent)+mesh(s.objects[pref+side+'_hiza'])+mesh(s.objects[pref+side+'_sune_cover_decal'])
  self.sh=local(self.mount,n.parent)()
  self.rest=n.location.copy()
  self.make=local(self.skin,n)
  right=Vector((-forward.y,forward.x,0));up=Vector((0,0,1))
  bank=Quaternion(forward,-u*.068)
  target=Matrix((u*forward,-u*k*(bank@right),-k*(bank@up))).transposed()
  self.dest=(self.shin.matrix_world.to_3x3().inverted()@target).to_quaternion()
  self.twist=Quaternion((1,0,0),k*math.pi*.5)
  if self.dest.dot(self.twist)<0:self.dest.negate()
 def fit(self,t):
  u,k=self.u,self.k
  split=cubic(t/.155)
  roll=cubic((t-.155)/.26)
  turn=cubic((t-.415)/.285)
  flip=cubic((t-.742)/.258)
  # The panel first rolls about its own centre. Then it follows the shin
  # surface to the front and aligns to the common forward direction.
  q=Quaternion((1,0,0),k*math.pi*.5*roll) if turn==0 else self.twist.slerp(self.dest,turn)
  r=q.to_matrix()
  p=self.rest+Vector((u*(.20*split+(.50 if kind=='G' and k==1 else .08)*turn),k*(.77*split-.76*roll-((1.60 if kind=='G' else .86) if k==1 else (-.53 if kind=='G' else .15))*turn),2.33*math.sin(turn*math.pi/2)))
  if kind=='G' and k==1:
   p.x=u*(1.176+.20*split+.62*cubic((t-.29)/.225))
   p.y=self.rest.y+.77*split-.76*roll-1.87*cubic((t-.30)/.235)
  axis=Vector((u*math.cos(turn*math.pi/2),0,math.sin(turn*math.pi/2)))
  # The rear seat of the panel should stay in contact with the shin, avoiding any long lateral extension.
  if t>0:
   lo,hi=-.86,3.8
   for i in range(11):
    m=.5*(lo+hi)
    if self.make(r,p+m*axis).overlap(self.sh):lo=m
    else:hi=m
   p+=axis*((lo-.028)*cubic(t/.17))
  return p,q,-u*k*math.radians(129 if k==1 else 137)*flip
