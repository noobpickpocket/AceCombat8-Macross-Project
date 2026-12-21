import bpy,math,os,sys,random
from pathlib import Path
from mathutils import Vector,Matrix,Euler
from math import sin,cos,pi,radians as rad,sqrt,atan2
from collections import defaultdict
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
root=Path(__file__).resolve().parent
out=root/'Rebuilt'
out.mkdir(parents=True,exist_ok=True)
bpy.context.preferences.filepaths.save_version=0
def group(name):
 c=bpy.data.collections.new(name);s.collection.children.link(c);return c
hull=group('10  |  Windscreen & longerons')
front=group('20  |  Flight deck')
left=group('30  |  Port console')
right=group('31  |  Starboard console')
seat=group('40  |  Seat & footwell')
pilot=group('45  |  Pilot • optional')
studio=group('90  |  Preview rig')
def mat(name,color,metal=.27,rough=.46,glow=0):
 m=bpy.data.materials.new(name)
 m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF')
 m.diffuse_color=(*color,1)
 p.inputs['Base Color'].default_value=(*color,1)
 p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 if glow:
  p.inputs['Emission Color'].default_value=(*color,1)
  p.inputs['Emission Strength'].default_value=glow
 return m
def tex(name,file,power,emit=True):
 m=mat(name,(.0025,.006,.014),.06,.33)
 p=m.node_tree.nodes.get('Principled BSDF')
 t=m.node_tree.nodes.new('ShaderNodeTexImage')
 t.image=bpy.data.images.load(str(root/file),check_existing=True)
 t.location=(-510,30);t.interpolation='Linear'
 if emit:
  m.node_tree.links.new(t.outputs[0],p.inputs['Emission Color']);p.inputs['Emission Strength'].default_value=power
  p.inputs['Specular IOR Level'].default_value=.048
 else:m.node_tree.links.new(t.outputs[0],p.inputs['Base Color'])
 return m
def alloy(n,c,m=.38,r=.43,e=0):return mat('CP09 | '+n,c,m,r,e)
bk=alloy('Seals',(.007,.009,.018),.16,.58)
rub=alloy('Elastomer',(.019,.022,.039),.09,.69)
gun=alloy('Shadow alloy',(.057,.063,.097),.42,.4)
frame=alloy('Frame',(.102,.116,.166),.4,.4)
slate=alloy('Titanium',(.221,.232,.293),.62,.38)
pale=alloy('Ceramic',(.455,.464,.53),.38,.39)
dark=alloy('Panel bed',(.003,.007,.016),.1,.52)
grey=alloy('Steel',(.285,.308,.374),.32,.47)
trim=alloy('Signal red',(.64,.061,.025),.21,.39,.48)
paint=alloy('Red enamel',(.35,.019,.025),.39,.33)
lime=alloy('Status',(.51,.89,.059),.2,.4,1.05)
dim=alloy('Legend',(.61,.729,.885),.08,.44,.37)
amber=alloy('Amber',(.96,.574,.039),.1,.4,.78)
ice=alloy('Ice',(.09,.568,.778),.09,.44,.86)
glove=alloy('Glove',(.028,.025,.04),.07,.63)
pad=alloy('Padding',(.068,.061,.083),.08,.62)
suit=alloy('Suit',(.09,.111,.208),.19,.6)
mfd=tex('CP09 | MFD','MFD.png',1.29)
C=hull
I=Matrix.Identity(4)
def tr(x,y,z,rx=0,ry=0,rz=0):
 return Matrix.Translation((x,y,z))@Euler((rad(rx),rad(ry),rad(rz)),'XYZ').to_matrix().to_4x4()
def mesh(name,vs,fs,m,T=I,be=0,uv=None,smooth=False):
 me=bpy.data.meshes.new(name);me.from_pydata(vs,[],fs);me.update()
 if uv is not None:
  layer=me.uv_layers.new(name='ScreenUV')
  for loop in me.loops:layer.data[loop.index].uv=uv[loop.vertex_index]
 o=bpy.data.objects.new(name,me);C.objects.link(o)
 o.matrix_world=T;me.materials.append(m)
 if be:
  b=o.modifiers.new('Machined edges','BEVEL');b.width=be;b.segments=2;b.harden_normals=True;b.use_clamp_overlap=True;b.limit_method='ANGLE'
  n=o.modifiers.new('Face normals','WEIGHTED_NORMAL');n.keep_sharp=True;n.weight=50
 if smooth:
  for poly in me.polygons:poly.use_smooth=True
 return o
def solid(name,xz,y1,y2,m,T=I,be=0):
 if sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(xz,xz[1:]+xz[:1]))<0:xz=xz[::-1]
 n=len(xz);vs=[(x,y,z) for y in [y1,y2] for x,z in xz]
 fs=[tuple(range(n)),tuple(reversed(range(n,n*2)))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
 return mesh(name,vs,fs,m,T,be)
def box(name,T,at,sz,m,be=0,ang=0):
 x,y,z=at;a,b,d=(q/2 for q in sz)
 return solid(name,[(-a,-d),(a,-d),(a,d),(-a,d)],-b,b,m,T@tr(x,y,z,0,ang),be)
def ring(name,pts,r,m,sides=8,closed=False):
 vs=[];fs=[];v0=None
 pts=[Vector(p) for p in pts]
 for i,p in enumerate(pts):
  f=(pts[(i+1)%len(pts)] if closed else pts[min(i+1,len(pts)-1)])-(pts[i-1] if i or closed else p)
  f.normalize()
  if not v0:v0=Vector((0,1,0)) if abs(f.y)<.94 else Vector((0,0,1))
  u=f.cross(v0).normalized();v0=u.cross(f).normalized()
  for j in range(sides):
   a=j*tau/sides
   vs.append(p+r*(v0*cos(a)+u*sin(a)))
 for i in range(len(pts) if closed else len(pts)-1):
  for j in range(sides):
   a=i*sides+j;b=i*sides+(j+1)%sides
   fs.append((a,b,(b+sides)%len(vs),(a+sides)%len(vs)))
 if not closed:fs.extend([tuple(reversed(range(sides))),tuple(range(len(vs)-sides,len(vs)))])
 return mesh(name,vs,fs,m,smooth=True)
tau=2*pi
def disc(name,T,x,y,z,r,d,m,k=16,be=0):
 return solid(name,[(r*cos(i*tau/k),r*sin(i*tau/k)) for i in range(k)],0,d,m,T@tr(x,y,z),be)
def screw(T,x,y,z,r=3):
 disc('Recess',T,x,y,z,r,1.4,bk,12)
 disc('Ti fastener',T,x,y-.45,z,r*.74,1.2,slate,8)
 disc('Hex socket',T,x,y-.83,z,r*.39,1,bk,6)
def octo(w,h,cut,bottom=None):
 a=w/2;b=h/2;u=cut;k=bottom if bottom!=None else cut
 return [(-a+u,b),(-a,b-u),(-a,-b+k),(-a+k,-b),(a-k,-b),(a,-b+k),(a,b-u),(a-u,b)]
def screen(name,T,w,h,k,bt,m):
 pts=octo(w,h,k,bt)
 return mesh(name,[(x,0,z) for x,z in pts],[tuple(range(8))],m,T,uv=[(x/w+.5,z/h+.5) for x,z in pts])
def badge(T,x,y,z,sz,word,m):
 cv=bpy.data.curves.new('Placard','FONT');cv.body=word;cv.align_x='CENTER';cv.align_y='CENTER';cv.size=sz;cv.resolution_u=2;cv.extrude=.00012
 o=bpy.data.objects.new('Mark '+word,cv);C.objects.link(o);cv.materials.append(m);o.matrix_world=T@tr(x,y,z,90)

# Relative to the pilot's eye, before correcting the deck rake.
F=820.
def Q(x,y,d=820):return Vector((x*d/F,d,(392-y)*d/F))
def sheet(name,pts,dep,th,m,T=I,be=1):
 return solid(name,[(x,392-y) for x,y in pts],dep,dep+th,m,T,be)
def mirrored(side,pts):return [(side*x,z) for x,z in pts]
def plate(T,x,z,y,w,h,d,be,cut,m,ang=0,name='Inset'):
 return solid(name,octo(w,h,cut),0,d,m,T@tr(x,y,z,0,ang),be)
def loft(n,paths,m,smooth=False):
 size=len(paths[0]);vs=[p for path in paths for p in path];fs=[]
 for i in range(len(paths)-1):
  for j in range(size):
   v=i*size+j;w=i*size+(j+1)%size
   fs.append((v,w,w+size,v+size))
 fs.extend([tuple(reversed(range(size))),tuple(range(len(vs)-size,len(vs)))])
 o=mesh(n,vs,fs,m,smooth=smooth)
 import bmesh
 b=bmesh.new();b.from_mesh(o.data);bmesh.ops.recalc_face_normals(b,faces=list(b.faces));b.to_mesh(o.data);b.free()
 return o
def capsule(n,T,centers,ma,sides=20):
 return loft(n,[[T@Vector((x+a*cos(tau*j/sides),y+b*sin(tau*j/sides),z)) for j in range(sides)] for x,y,z,a,b in centers],ma,True)
def pill(n,T,loc,sz,ma,be):
 return box(n,T,loc,sz,ma,be)

C=front
D=tr(0,820,0)
# One continuous instrument housing with a single full-width blue flight display.
def split_shape(name,half,y,d,mat,b):
 return sheet(name,half+mirrored(-1,half[::-1]),y,d,mat,D,b)
half=[(51,302),(123,306),(162,320),(177,345),(231,452),(224,579),(208,631),(116,660)]
split_shape('Main instrument barrel',half,1,136,bk,6)
split_shape('Main deck',[(52,304),(123,307),(161,323),(176,347),(229,454),(222,577),(206,629),(115,657)],-3,33,gun,4)
split_shape('Octagonal seal',[(149,344),(166,372),(214,451),(210,568),(119,637)],-6,12,bk,3)
split_shape('Glazed face',[(145,350),(160,377),(210,452),(206,566),(117,630)],-7.7,10,dark,2)
# The original 2400 by 1024 panel is sampled at its native aspect.
W=408;H=W*1024/2400
screen('MFD | Radar, flight, spectrum',D@tr(0,-9,-89),W,H,43,16,mfd)
for side in [-1,1]:
 a=side
 def plate2(n,pts,y,d,m,b=1.2):return sheet(n,mirrored(a,pts),y,d,m,D,b)
 plate2('Raked keypad bezel',[(154,353),(179,342),(233,455),(210,465)],-13,32,frame,2.5)
 for j in range(6):
  T=D@tr(a*(174+j*8.48),-13,392-(363+j*17.75),0,-a*25.6)
  for w,h,d,y,k,m in [(21,15.8,4,-2,3.6,bk),(17.8,13.1,4,-3.7,3,slate),(15.6,11,4,-5.4,2.4,grey)]:
   plate(T,0,0,y,w,h,d,.95,k,m,name='MFD rocker')
  plate(T,0,0,-6.6,8.1,6.5,2,.5,1.6,gun)
  plate(T,0,0,-7.5,4.7,3.3,1,.33,1,lime)
 plate2('Vertical key bed',[(207,467),(229,463),(223,567),(208,565)],-12,21,bk,1.5)
 for j in range(4):
  T=D@tr(a*(218-1.27*j),-12,392-(480+j*24))
  plate(T,0,0,-2,10.5,16.9,4,1.4,3.2,frame);plate(T,0,0,-3,5,10,3,1,2,slate)
 plate2('Shoulder underneath',[(107,636),(194,570),(220,574),(209,625),(168,651),(107,659)],-17,31,bk,3.7)
 plate2('Ceramic cheek',[(111,637),(194,576),(215,580),(204,621),(163,647),(112,653)],-20,12,grey,3)
 plate2('Pad face',[(118,638),(189,587),(202,592),(195,618),(159,640),(121,645)],-22,8,pale,2)
 screw(D,a*201,-22,392-589,6.2)
 plate2('Ready bar',[(7,639),(98,637),(105,647),(44,652),(9,650)],-16,16,slate,2)
 for j in [24,35,73,91]:box('Ready light',D,(j*a,-17,-253),(6,2,2.25),lime,.45)
 plate2('Spine',[(31,307),(83,296),(166,312),(169,346),(57,353),(32,341)],-10,49,gun,3)
 plate2('Shield rim',[(40,320),(88,306),(154,321),(155,343),(76,346),(45,340)],-15,20,bk,2)
 plate2('Shield fairing',[(45,322),(88,310),(151,324),(151,340),(72,343),(48,338)],-17,8,grey,1.7)
 plate2('Indicator bed',[(57,330),(71,322),(124,330),(85,337),(67,337)],-20,6,bk,1)
 plate2('Indicator',[(63,330),(72,326),(84,328),(83,334),(71,333)],-21,2,lime,.7)
 plate2('Arrow',[(88,327),(112,330),(88,333)],-21,2,lime,.5)
 for j in [99,138]:screw(D,j*a,-17.6,392-331,1.65)
 # Cowl fins and silver HUD combiner supports
 plate2('Outer glare fin',[(134,322),(149,261),(158,244),(170,243),(181,346),(160,350)],21,116,frame,3.8)
 plate2('Fin bevel',[(160,247),(168,247),(177,333),(166,321)],19,23,slate,1.8)
 plate2('Centre blade',[(52,300),(54,238),(64,234),(67,302)],30,86,gun,1.8)
 plate2('Blade rail',[(56,241),(60,240),(62,300),(57,300)],28,32,slate,.6)
 plate2('Red trim',[(158,282),(196,295),(259,343),(259,357),(187,320)],105,57,paint,2)
 for j in range(3):
  x=127+j*10
  box('Panel trim',D,(x*a,-10,16),(6,3,1.2),slate,.3)
split_shape('Hood cap',[(37,301),(47,314),(45,341),(20,351)],-16,41,bk,2)
split_shape('Hood cap face',[(35,305),(45,317),(42,338),(20,347)],-19,12,grey,2)
plate(D,0,63,-23,28,13,7,1.8,5,bk);plate(D,0,63,-24,21,8,4,1,3,gun)
box('Centre lamp',D,(-5,-27,63),(4,2,4),lime,.4)
for a in [-1,1]:
 screw(D,35*a,-20,68,3.3);plate(D,17*a,79,-21,14,6,4,.7,2,slate)
# Matched top and bottom ledges keep the original screen clear of the slanted key columns.
plate(D,0,21,-12,262,15,5,1.4,4,gun)
badge(D,0,-13,20,6.7,'Y F - 2 9       /       D U R A N D A L',dim)
for a in [-1,1]:
 for j in range(5):box('Header slot',D,(a*(83+j*9),-13,20),(5.5,2.2,3),bk,.5)
plate(D,0,-207,-11,256,31,13,2,8,gun)
for j in range(8):
 x=-101.5+29*j
 plate(D,x,-207,-15,26.6,18,6,1.5,3,bk)
 plate(D,x,-207,-17,23,15.4,4,1,2.5,frame)
 box('Softkey line',D,(x,-19,-203),(9,2,1.4),ice if j==2 else slate,.35)
badge(D,0,-12,-231,5,'M U L T I   F U N C T I O N     /     D I S P L A Y',slate)
# Deep cowling visible beyond the instrument pack, rising into a forward crest.
for ang in [0]:
 paths=[]
 for d,w,z,b in [(865,181,124,-14),(940,253,145,-49),(1020,290,169,-21),(1160,237,154,-60),(1370,178,99,-49)]:
  paths.append([(w*cos(tau*i/40),d,b+(z-b)*sin(tau*i/40)) for i in range(40)])
 loft('Instrument dome',paths,frame,True)
for v,r0,ma in [(0,14,bk),(-8,5,gun),(-12,2.5,slate)]:
 ring('Cowl lip',[(x,1030+v,174-47*(x/180)**2+v*.2) for x in range(-180,181,6)],r0,ma,12)

C=hull
# Windscreen and the rear roll hoop, connected by longitudinal rails at elbow height.
def bow(phi,rear=False):
 a=rad(phi)
 if rear:return Vector((365*sin(a),-348-62*cos(a),-136+502*cos(a)))
 return Vector((286*sin(a),925+75*cos(a),12+396*cos(a)))
for rear in [False,True]:
 for offset,d,R,ma in [(0,0,19,bk),(2,-5,14,rub),(-13,-4,9,gun),(-19,-8,5,slate),(-23,-8,2,frame),(14,-9,5,gun)]:
  pts=[bow(a,rear)+Vector((offset*sin(rad(a)),d*(-1 if rear else 1),offset*cos(rad(a)))) for a in range(-93,94,1)]
  ring('Roll hoop' if rear else 'Front arch',pts,R,ma,12)
 for a in [-83,-69,-46,-21,-10,10,21,46,69,83]:
  p0=bow(a,rear);T=tr(*p0,0,a,180 if rear else 0)
  if abs(a) in [10,46,69,83]:
   plate(T,0,-14,-15,12,18,7,1,2,frame)
   for k in [-1,1]:screw(T,k*4.3,-16,-16,2.6)
 for side in [-1,1]:
  for j in range(6):
   a=side*(70+2.3*j);T=tr(*bow(a,rear),0,a,180 if rear else 0)
   plate(T,0,-14,-16,13.6,12.8,6,1,2.4,bk)
   screw(T,0,-17,-14,3.7)
def sill(d):
 q=(d-360)/570
 return (318-39*q-7*q*q,-78+.16*(d-360)+.000026*(d-360)**2+(.000070*max(0,240-d)**2))
for side in [-1,1]:
 a=side
 C=left if a<0 else right
 def sr(d,u,h):
  x,z=sill(d);return Vector(((x+u)*a,d,z+h))
 ds=list(range(-378,940,20))+[960]
 def beam(n,coords,ma):
  return loft(n,[[sr(y,x,z) for x,z in coords] for y in ds],ma)
 beam('Armoured coaming',[(16,3),(33,3),(42,-27),(38,-603),(-39,-602),(-59,-273),(-58,-179),(-37,-100),(-17,-33)],gun)
 beam('Tub liner',[(-52,-152),(-59,-211),(-87,-229),(-90,-490),(-56,-621),(-12,-622),(-37,-171)],rub)
 beam('Edge bolster',[(-48,-156),(-78,-169),(-83,-192),(-74,-210),(-49,-200)],bk)
 beam('Shoulder strip',[(-56,-147),(-65,-148),(-69,-163),(-51,-162)],frame)
 beam('Upper track',[(15,-11),(-12,-23),(-28,-54),(-31,-70),(-4,-68),(24,-42)],frame)
 for u,h,R,ma in [(15,0,17,bk),(3,-11,9,rub),(-9,-20,5,slate),(-11,-23,1.6,grey),(-18,-32,3,gun),(-28,-61,2.25,slate),(-56,-134,3.5,slate),(-62,-150,4,bk)]:
  ring('Continuous rim',[sr(y,u,h) for y in ds],R,ma,10)
 # Slotted metal covers are set into the sidewalls rather than free standing switches.
 for j,d in enumerate([-239,-50,139,328,517,706,895]):
  x,z=sill(d);angle=-a*(90-3.6)
  slope=math.degrees(math.atan((sill(d+2)[1]-sill(d-2)[1])/4))*a
  A=tr(*sr(d,-45,-98),-22,slope,angle)
  # Local +Z leans toward the canopy, local -Y faces the pilot.

  plate(A,0,0,-3,185,71,28,3,9,frame,name='Removable side panel')
  plate(A,0,0,-6,139,39,14,2.2,7,gun)
  if j in (2,4,6):
   plate(A,0,0,-9,116,20,5,1.6,6,bk)
   plate(A,0,0,-10,96,5,2,.8,1.7,slate)
  else:
   plate(A,0,0,-8.5,121,26,4,1.2,6,bk)
   for k in range(13):
    plate(A,-50+k*8.3,0,-10,4.1,19,4,.65,1.2,gun,-16,'Vent rib')
  for h in [-1,1]:
   plate(A,81*h,0,-5,16,48,5,1,4,slate)
   for zz in [-15,15]:screw(A,81*h,-6,zz,3.6)
  U=tr(*sr(d,-20,-43),-29,slope,angle)
  plate(U,0,0,-3,171,24,15,1.7,5,slate)
  plate(U,0,0,-5,143,15,5,1.4,4,bk)
  plate(U,0,0,-7,119,9,4,1.3,4,gun)
  box('Latch telltale',U,(51,-8,0),(8,2,2.8),ice if j==4 else grey,.6)
  for q in [-1,1]:screw(U,q*78,-4,0,3.2)
  A=tr(*sr(d,-95,-342),0,0,-90*a)
  plate(A,0,0,0,183,252,37,5,22,gun,name='Lower armour')
  plate(A,0,0,-4,164,226,22,3,19,rub)
  if j%2==0:
   for k in range(5):
    box('Gills',A,(0,-9,21+k*16),(109,8,8),frame,1.6)
  else:
   plate(A,0,0,-7,123,139,15,4,21,bk)
   plate(A,0,0,-9,106,124,9,2,13,gun)
 for k in range(20):
  T=tr(*sr(-355+k*65,-6,-14),10,0,0)
  box('Sill insert',T,(0,0,0),(8,56,6),slate,1.6)
 # Solid nose return to close the gap behind the main display.
 sheet('Inboard riser',mirrored(a,[(161,321),(239,369),(291,394),(292,912),(139,912),(147,595)]),888,92,gun,I,9)
 sheet('Wing fillet',mirrored(a,[(175,328),(248,383),(270,436),(228,477)]),854,120,frame,I,4)
 sheet('Seal return',mirrored(a,[(219,349),(248,342),(280,368),(290,442),(242,437)]),894,67,bk,I,4)
C=seat
box('Keel',I,(0,279,-669),(694,1424,97),bk,26)
box('Fire wall',I,(0,986,-353),(695,186,757),rub,24)
box('Aft wall',I,(0,-427,-403),(711,109,731),gun,28)
box('Dash support',I,(0,887,-352),(414,92,261),bk,13)
for side in [-1,1]:
 a=side
 box('Foot rest',tr(93*a,752,-470,23),(0,0,0),(138,84,228),gun,18)
 for k in range(8):box('Pedal tread',tr(93*a,752,-470,23),(0,-41,-63+k*18),(116,11,9),slate,3)
# Bucket and head restraint
box('Seat pan',I,(0,-57,-579),(458,508,140),gun,46)
box('Seat cushion',I,(0,-25,-497),(423,473,130),rub,48)
S=tr(0,-263,-111,12,0,180)
solid('Seat spine',octo(479,927,88),31,122,gun,S,22)
solid('Back cushion',octo(403,794,54),-14,39,rub,S,18)
for i in range(6):box('Cushion rib',S,(0,-13,-269+i*78),(362,44,71),glove,15)
solid('Headrest',[(x,z+222) for x,z in octo(305,296,46)],-58,30,bk,S,22)
for i in range(5):box('Headrest pad',S,(0,-56,155+34*i),(256,20,30),rub,8)
for a in [-1,1]:
 T=S@tr(a*198,0,137)
 plate(T,0,0,-33,61,353,101,11,25,frame)
 for i in range(6):box('Safety band',T,(0,-34,95-i*32),(39,4,12),amber,1.2,23)
 ring('Belt',[S@Vector((a*x,y,z)) for x,y,z in [(151,-29,115),(144,-66,85),(127,-63,-41),(162,-56,-274),(109,-44,-347)]],19,bk)
badge(S,0,-69,252,12,'S . M . S     /     2 9',slate)

# Side-mounted controls. The right cyclic is placed outside the MFD's field.
def deck(T,ma):
 for w,l,z,h,m,b in [(143,224,-115,175,gun,14),(148,211,-58,96,rub,11),(143,195,-37,61,frame,10),(134,190,-18,29,ma,8)]:
  box('Armrest',T,(0,120,z),(w,l,h),m,b)
 for a in [-1,1]:
  box('Deck edge',T,(a*63,119,-5),(5,169,6),slate,2)
  for v in [45,185]:screw(T@tr(0,v,-3,-90),a*54,0,0,4.5)
 box('Control plinth',T,(0,125,-258),(141,203,245),rub,14)
 for v in [40,93,146,199]:box('Plinth reinforcement',T,(0,v,-251),(148,14,227),frame,4)
def button(T,x,y,z,r,col):
 for k,q,l,m in [(1.35,0,5,bk),(1.21,-2.5,6,slate),(.96,-5,5,gun),(.77,-7,5,col)]:disc('Control',T,x,y+q,z,r*k,l,m,16,.7)
C=right
R=tr(199,291,-212,4,0,-3)
deck(R,gun)
for z,w,h,ma in [(6,112,14,rub),(17,103,14,slate),(25,98,18,gun)]:
 box('Stick mount',R,(0,93,z-12),(w,135,h),ma,8)
for i in range(5):
 disc('Stick gaiter',tr(198,376,-174+i*6,-90),0,-3,0,45-i*5,8,gun if i%2 else bk,24,2)
Y=tr(196,383,-104,-10,0,-20)
capsule('Cyclic grip',Y,[(0,1,-76,18,17),(0,2,-61,23,21),(-4,2,-40,18,20),(-4,4,-13,18,21),(-3,1,5,23,24),(-5,0,15,24,24)],rub)
plate(Y,0,5,-18,66,60,57,5,14,frame,name='Cyclic crown')
plate(Y,0,4,-25,60,57,23,3,12,gun,name='Thumb cluster')
plate(Y,-9,8,-5,59,54,44,4,11,frame)
for rr,y,d,mat in [(24,-30,13,bk),(22,-32,10,slate),(19,-34,9,bk),(16.8,-35,6,paint),(14.8,-36,6,trim)]:
 disc('Weapon selector',Y,7,y,2,rr,d,mat,36,1)
box('Selector index',Y,(7,-36.5,2),(16,1.4,2.8),pale,.65)
button(Y,-20,-23,13,5.7,slate)
for x in [-8,3]:
 button(Y@tr(0,0,32,-90),x,0,5,4,gun)
box('Trigger lever',Y,(-6,33,-9),(25,13,40),trim,4)
ring('Trigger guard',[Y@Vector(v) for v in [(0,17,11),(0,45,5),(0,47,-21),(0,24,-39)]],4,gun)
for a in [-1,1]:
 disc('Pivot',Y@tr(31*a,0,0,0,0,90*a),0,-5,4,8,9,slate,16,1)
C=left
L=tr(-203,275,-230,5,0,4)
deck(L,gun)
for a in [-1,1]:
 for x,z,w,h,ma in [(42,10,35,12,bk),(42,17,25,9,slate),(42,22,15,7,gun),(42,24,7,6,rub)]:
  box('Throttle guide',L,(x*a,96,z-6),(w,154,h),ma,3)
 for j in range(9):box('Power mark',L,(a*56,156-j*16,12),(5,2,3),amber if j==1 else grey,.45)
box('Power bed',L,(0,96,8),(45,160,19),bk,6)
box('Lever',L,(0,73,37),(30,33,51),gun,6)
B=tr(-205,361,-189,14,0,5)
for x0 in [-24,24]:
 plate(B,x0,1,-13,47,43,72,5,8,gun,name='Split throttle')
 plate(B,x0,4,-19,44,36,44,4,6,frame)
 box('Power grip',B,(x0,18,21),(44,66,13),rub,4)
 for k in range(6):box('Grip rib',B,(x0,-8+k*10,28),(39,4,3),gun,.9)
 button(B,x0,-20,3,8,gun if x0<0 else trim)
plate(B,0,13,48,96,23,16,3,4,frame)
box('Afterburner gate',B,(0,47,14),(28,2,3),amber,.5)

C=pilot
def limb(n,sections,ma,sides=16):
 return loft(n,[[(x+w*cos(j*tau/sides),y,z+h*sin(j*tau/sides)) for j in range(sides)] for x,y,z,w,h in sections],ma,True)
# Pilot layers are isolated. Only the equipment in the cockpit is exported by default.
for a in [-1,1]:
 def leg(n,pts,ma):
  return limb(n,[(x*a,y,z,w,h) for x,y,z,w,h in pts],ma)
 leg('Flight suit',[(74,-174,-402,78,77),(71,-57,-383,83,78),(77,60,-362,82,75),(78,190,-348,61,64),(68,303,-316,53,58),(60,401,-277,45,51),(57,489,-254,42,42),(65,531,-272,39,41)],rub)
 for Y0,X0,Z0,w,h in [(217,76,-341,65,67),(283,70,-322,60,64),(316,67,-311,58,61)]:
  leg('Suit harness',[(X0,Y0-9,Z0-3,w,h),(X0,Y0+9,Z0+3,w,h)],bk)
 capsule('Boot',I,[(a*85,622,-541,51,106),(a*85,627,-506,53,117),(a*77,585,-456,46,73),(a*71,550,-380,48,51),(a*69,501,-304,46,60),(a*60,486,-258,36,53)],glove,16)
 K=tr(a*57,486,-239,-33,0,-a*4)
 plate(K,0,-11,-29,77,130,69,13,23,gun,name='Knee guard')
 plate(K,0,1,-36,70,98,41,10,23,rub,name='Impact pad')
 plate(K,0,-47,-37,62,13,15,3,5,bk)
# Right glove around the cyclic, with curled segmented fingers on the inboard edge.
limb('Right sleeve',[(168,-176,-94,61,58),(221,-143,-148,62,68),(239,-107,-280,58,85),(227,-82,-360,51,47),(207,40,-309,49,44),(205,152,-240,45,44),(209,222,-210,41,40),(214,288,-169,35,32),(214,306,-163,32,28)],suit)
U=tr(212,303,-165,33,0,7)
def cuff(T):
 for y,R,L,ma in [(-39,48,16,bk),(-25,50,15,gun),(-14,52,14,pale),(-4,49,23,grey),(11,45,11,rub)]:
  disc('Gauntlet cuff',T,0,y,0,R*.89,L,ma,24,3)
cuff(U)
limb('Right palm',[(211,296,-170,30,23),(212,325,-153,31,24),(218,341,-142,31,25),(223,366,-135,25,32),(220,387,-129,24,34),(207,403,-126,18,24)],glove)
for j in range(4):
 zz=-12-15*j
 path=[(21,15,zz+4),(9,31,zz+2),(-7,32,zz+3),(-20,26,zz+1),(-26,12,zz-1),(-24,1,zz-2)]
 if j==0:path=[(21,18,-7),(7,32,-5),(-11,38,-4),(-24,33,-2),(-31,22,2),(-30,11,6)]
 ring('Gloved fingers',[Y@Vector(p) for p in path],8.15 if j<3 else 7,glove,10)
 for k in [3,4]:box('Finger armour',Y@tr(*path[k],0,-6,22 if k==3 else -12),(0,0,0),(13,15,13),pad,4.5)
ring('Thumb',[Y@Vector(v) for v in [(26,2,-42),(32,-19,-34),(26,-26,-25),(21,-26,-23)]],10,glove,12)
# Left hand rests over the split throttle.
limb('Left sleeve',[(-168,-176,-100,60,58),(-219,-146,-183,62,72),(-234,-122,-327,58,84),(-227,-111,-408,54,50),(-215,71,-320,49,48),(-207,157,-256,45,40),(-207,246,-205,38,29),(-205,268,-199,36,27)],suit)
cuff(tr(-206,254,-202,27,0,-2))
limb('Left palm',[(-205,258,-203,30,23),(-207,285,-186,35,24),(-205,304,-170,36,21),(-204,333,-167,38,16)],glove)
for j in range(4):
 x=-236+20*j
 path=[(x,318,-164),(x,339,-154),(x+3,356,-152),(x+3,371,-153),(x+2,386,-156),(x+2,400,-166)]
 ring('Lever fingers',path,9.25 if j else 8.7,glove,12)
 for k in [1,2,3]:box('Glove pad',tr(*path[k],-2*k),(0,0,5),(16,13,11),pad,5)
ring('Left thumb',[(-177,317,-174),(-165,338,-176),(-157,353,-184),(-159,372,-190)],10,glove,12)

for j in [-1,1]:
 T=tr(208 if j>0 else -209,192,-224 if j>0 else -236,26 if j>0 else 31,0,0)
 box('Sleeve badge',T,(0,0,41),(38,55,12),gun,4)
 box('Cuff inset',T,(0,0,48),(27,31,3),frame,1.4)
 for u in [-10,10]:box('Stitch',T,(u,0,50),(1.8,20,1),grey,.4)
box('Glove pad',tr(-206,302,-150,24,0,0),(0,0,0),(48,40,9),pad,4)
for i in range(3):box('Flex groove',tr(-206,302,-150,24,0,0),(0,9*i-9,5),(38,3,2),rub,.8)

# Complete lap, shoulder and elbow transitions below the normal field of view.
capsule('Pilot torso',I,[(0,-62,-442,129,88),(0,-45,-345,146,103),(0,-68,-254,144,109),(0,-106,-149,183,98),(0,-137,-103,181,79),(0,-150,-83,125,56)],rub,32)
limb('Lap cushion',[(0,-112,-399,164,59),(0,21,-372,149,65),(0,82,-381,124,58)],glove,24)
for j in [-1,1]:
 ring('Harness piping',[(j*x,y,z) for x,y,z in [(115,-116,-124),(108,-44,-128),(93,12,-196),(55,46,-253),(31,69,-293)]],18,gun,14)
 ring('Seat belt',[(j*x,y,z) for x,y,z in [(185,-80,-339),(136,10,-306),(98,61,-292),(12,76,-305)]],17,bk,10)
 capsule('Elbow seam',I,[(230*j,-90,-417,32,31),(228*j,-91,-374,55,51),(228*j,-96,-319,52,51)],suit,18)
T=tr(0,70,-304,-90)
disc('Buckle',T,0,-4,0,45,17,gun,16,3)
disc('Buckle surround',T,0,-11,0,33,16,slate,16,2)
disc('Release',T,0,-14,0,26,11,paint,16,2)
box('Release index',T,(0,-15,0),(21,3,4),grey,1)

# Convert the construction coordinates into the fixed eye coordinate system.
units=.001095
tilt=-8
for col in [hull,front,left,right,seat,pilot]:
 for ob in col.objects:
  ob.matrix_world=Matrix.Rotation(rad(tilt),4,'X')@Matrix.Scale(units,4)@ob.matrix_world
bpy.context.view_layer.update()

C=studio
s.world=bpy.data.worlds.new('CP09 | Daylight')
s.world.use_nodes=True
nt=s.world.node_tree
amb=nt.nodes.get('Background')
amb.inputs[1].default_value=.51
sky=nt.nodes.new('ShaderNodeTexEnvironment');sky.image=bpy.data.images.load(str(root/'sky6144.jpg'))
sky.location=(-470,0)
texcoord=nt.nodes.new('ShaderNodeTexCoord');texcoord.location=(-1060,0)
mapping=nt.nodes.new('ShaderNodeMapping');mapping.location=(-800,0)
mapping.inputs['Rotation'].default_value=(rad(34),0,-pi/2+.63)
nt.links.new(texcoord.outputs['Generated'],mapping.inputs['Vector']);nt.links.new(mapping.outputs[0],sky.inputs['Vector']);tone=nt.nodes.new('ShaderNodeMixRGB');tone.location=(-237,0);tone.inputs[0].default_value=.32;tone.inputs[2].default_value=(.106,.19,.345,1);nt.links.new(sky.outputs[0],tone.inputs[1]);nt.links.new(tone.outputs[0],amb.inputs[0])
def light(name,at,aim,energy,color,size):
 data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.color=color;data.shape='DISK';data.size=size
 o=bpy.data.objects.new(name,data);studio.objects.link(o);o.location=at
 o.rotation_euler=(Vector(aim)-Vector(at)).to_track_quat('-Z','Y').to_euler()
light('Horizon',(-.952,.964,1.33),(0,.48,-.24),76,(1,.92,.85),1.16)
light('Fill',(.51,-.18,.531),(0,.41,-.23),20,(.84,.86,1.),.88)
light('Bounce',(-.22,-.35,.12),(0,.7,-.11),11,(1,.823,.749),.85)
light('Panel bleed',(0,.793,-.25),(0,.26,-.42),.56,(.21,.57,1),.41)
def camera(name,fov,pitch,yaw):
 data=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,data);studio.objects.link(o)
 data.clip_start=.018;data.clip_end=20000
 data.sensor_fit='HORIZONTAL';data.angle=rad(fov)
 o.rotation_euler=(rad(90+pitch),0,-rad(yaw))
 return o
cam=camera('01 | Pilot',math.degrees(2*math.atan(696/F)),tilt,0);s.camera=cam
camera('02 | Avionics',45,tilt-6.4,0)
camera('03 | Throttle',76,tilt-26,-48)
camera('04 | Stick',76,tilt-26,48)
camera('05 | Aft',95,-8,156)
camera('06 | Air combat',83,tilt+6,0)
pano=camera('07 | Panorama',100,0,0);pano.data.type='PANO';pano.data.panorama_type='EQUIRECTANGULAR'
sock=bpy.data.objects.new('SOC_Cam_Cockpit',None);studio.objects.link(sock);sock.empty_display_size=.03
s.name='YF-29 | Flight deck 09'
s.render.engine='CYCLES';s.cycles.samples=40;s.cycles.max_bounces=3;s.cycles.use_denoising=True
s.render.resolution_x=2560;s.render.resolution_y=1440;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.compression=22
s.render.filepath='//YF29_Pilot09.png'
s.view_settings.view_transform='Khronos PBR Neutral'
s['edition']='CP09'
s['camera']='Blender +Y forward, +Z up, eye at local origin, metres'
s['screen']='Original YF29 blue MFD artwork, 2400 x 1024'
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  sp=area.spaces.active;sp.overlay.show_overlays=False;sp.shading.light='FLAT';sp.shading.color_type='TEXTURE'
  sp.region_3d.view_perspective='CAMERA';sp.clip_start=.009
for im in bpy.data.images:
 if im.source=='FILE':
  im.pack();im.filepath_raw='//textures/'+im.name
  for pf in im.packed_files:pf.filepath=im.filepath_raw
note=bpy.data.texts.new('00 座舱使用说明')
note.from_string("""YF-29 / 09
主视角相机 01，主屏近景 02，油门 03，操纵杆 04，后舱 05，抬头瞄准 06，等距柱状全景 07。
F12 渲染当前相机。07 的输出尺寸比例设为 2∶1。相机均使用同一驾驶员眼点。
45 集合可独立隐藏驾驶员的手套和腿部。
主屏保留原始蓝色雷达、飞行数据和频谱。演示仪表为静态。外景用于预览，已从游戏模型导出中排除。
""")
bpy.ops.wm.save_as_mainfile(filepath=str(out/'YF29_Cockpit_09.blend'),compress=True,relative_remap=False)
