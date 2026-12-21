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
studio=group('90  |  Preview rig')
def mat(name,color,metal=.27,rough=.46,glow=0):
 m=bpy.data.materials.new(name)
 m.use_nodes=True
 p=m.node_tree.nodes.get('Principled BSDF')
 m.diffuse_color=(*color,1)
 p.inputs['Base Color'].default_value=(*color,1)
 p.inputs['Roughness'].default_value=rough;p.inputs['Specular IOR Level'].default_value=.20
 p.inputs['Metallic'].default_value=metal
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
def alloy(n,c,m=.38,r=.43,e=0):return mat('CP10 | '+n,c,m,r,e)
bk=alloy('Seals',(.007,.009,.018),.16,.58)
rub=alloy('Elastomer',(.019,.022,.039),.09,.69)
gun=alloy('Shadow alloy',(.044,.046,.063),.24,.57)
frame=alloy('Frame',(.079,.083,.111),.32,.59)
slate=alloy('Titanium',(.143,.151,.178),.34,.58)
pale=alloy('Ceramic',(.334,.32,.375),.16,.56)
dark=alloy('Panel bed',(.003,.007,.016),.1,.52)
grey=alloy('Steel',(.211,.208,.254),.15,.56)
trim=alloy('Signal red',(.54,.069,.041),.17,.52,.28)
paint=alloy('Red enamel',(.35,.019,.025),.39,.33)
lime=alloy('Status',(.51,.89,.059),.2,.4,1.05)
dim=alloy('Legend',(.61,.729,.885),.08,.44,.37)
amber=alloy('Amber',(.96,.574,.039),.1,.4,.78)
ice=alloy('Ice',(.09,.568,.778),.09,.44,.86)
wall=alloy('Charcoal',(.031,.032,.037),.15,.63)
lip=alloy('Sill graphite',(.036,.04,.044),.15,.56)
line=alloy('Dark reveal',(.005,.0055,.007),.13,.67)
reveal=alloy('Grey edge',(.095,.098,.112),.18,.57)
insert=alloy('Latch aluminium',(.102,.107,.121),.19,.57)
recess=alloy('Sunken panel',(.013,.014,.021),.16,.67)
under=alloy('Lower wall',(.019,.020,.023),.09,.68)
wine=alloy('Outer skin',(.17,.025,.027),.07,.68)
mfd=tex('CP10 | MFD','MFD.png',1.29)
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
 plate2('Raked keypad bezel',[(154,353),(179,342),(233,455),(210,465)],-13,32,gun,2.5)
 plate2('Raised switch rail',[(169,333),(177,328),(247,470),(239,475)],-22,31,wall,2)
 plate2('Rail bevel',[(171,333),(175,331),(245,470),(241,472)],-23,11,frame,.7)
 for j in range(6):
  T=D@tr(a*(174+j*8.48),-13,392-(363+j*17.75),0,-a*25.6)
  for w,h,d,y,k,m in [(21,15.8,4,-2,3.6,bk),(17.8,13.1,4,-3.7,3,slate),(15.6,11,4,-5.4,2.4,grey)]:
   plate(T,0,0,y,w,h,d,.95,k,m,name='MFD rocker')
  plate(T,0,0,-6.6,8.1,6.5,2,.5,1.6,gun)
  plate(T,0,0,-7.5,4,2.6,1,.33,1,lime)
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
split_shape('Hood cap',[(37,301),(47,314),(45,341),(20,351)],-16,41,bk,2)
split_shape('Hood cap face',[(35,305),(45,317),(42,338),(20,347)],-19,12,grey,2)
plate(D,0,63,-23,28,13,7,1.8,5,bk);plate(D,0,63,-24,21,8,4,1,3,gun)
box('Centre lamp',D,(-5,-27,63),(4,2,4),lime,.4)
for a in [-1,1]:
 screw(D,35*a,-20,68,3.3);plate(D,17*a,79,-21,14,6,4,.7,2,slate)
# Matched top and bottom ledges keep the original screen clear of the slanted key columns.
plate(D,0,20,-10,271,11,7,1.6,4,wall)
plate(D,0,-207,-11,256,31,13,2,8,gun)
for j in range(8):
 x=-101.5+29*j
 plate(D,x,-207,-15,26.6,18,6,1.5,3,bk)
 plate(D,x,-207,-17,23,15.4,4,1,2.5,frame)
 box('Softkey line',D,(x,-19,-203),(9,2,1.4),ice if j==2 else slate,.35)
# Deep cowling visible beyond the instrument pack, rising into a forward crest.
for ang in [0]:
 paths=[]
 for d,w,z,b in [(865,181,124,-14),(940,253,145,-49),(1020,290,169,-21),(1160,237,154,-60),(1370,178,99,-49)]:
  paths.append([(w*cos(tau*i/40),d,b+(z-b)*sin(tau*i/40)) for i in range(40)])
 loft('Instrument dome',paths,frame,True)
for v,r0,ma in [(0,14,bk),(-8,5,gun),(-12,2.5,slate)]:
 ring('Cowl lip',[(x,1030+v,174-47*(x/180)**2+v*.2) for x in range(-180,181,6)],r0,ma,12)

C=hull
# Two smooth half-loops. Stations travel from the rear crown to the forward crown.
def bez(p,t):
 a,b,c,d=p;return a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3
def section(d):
 # Draw the low point of the sill well below the canopy roots.
 u=(d-90)/810
 x=356-.061*(d+102)-.000036*(d-85)**2
 z=-142+.095*(d-90)+.000081*(d-90)**2
 if d<10:z+=130*((10-d)/340)**3
 if d>628:z+=53*((d-628)/270)**2
 return Vector((x,d,z))
def deriv(d):return (section(d+.01)-section(d-.01)).normalized()
def crown(t,back):
 a=rad(t)
 if back:return Vector((354*sin(a),-387-22*cos(a),-62+445*cos(a)))
 return Vector((285*sin(a),931+69*cos(a),22+390*cos(a)))
def rootJoin(back):
 a,b=(-233,773)
 def tc(i):return (crown(i+.1,back)-crown(i-.1,back)).normalized()
 if back:return [crown(76,True),crown(76,True)+tc(76)*133,section(a)-deriv(a)*88,section(a)]
 return [section(b),section(b)+deriv(b)*102,crown(74,False)+tc(74)*75,crown(74,False)]
aft=rootJoin(True);fore=rootJoin(False)
mid=[section(y) for y in range(-233,773,12)]+[section(773)]
arc=[crown(i,True) for i in range(0,76,2)]
arc+=[bez(aft,i/32) for i in range(32)]+mid
arc+=[bez(fore,i/32) for i in range(1,33)]
arc+=[crown(i,False) for i in range(72,-1,-2)]
path=arc+[Vector((-v.x,v.y,v.z)) for v in arc[-2:0:-1]]
# Form a continuous, pressed arch with a recessed gasket between its two narrow lips.
axes=[]
for i,v in enumerate(path):
 t=(path[(i+1)%len(path)]-path[i-1]).normalized()
 u0=Vector((v.x,.18*(v.y-245),v.z+125))
 u=(u0-u0.dot(t)*t).normalized()
 w=u.cross(t).normalized()
 axes.append((u,w))
def railstrip(name,profile,ma):
 vs=[];fs=[];k=len(profile)
 for i,(u,w) in enumerate(axes):
  for x,z in profile:vs.append(path[i]+u*x+w*z)
  for j in range(k):
   a=i*k+j;b=i*k+(j+1)%k
   fs.append((a,b,(b+k)%(k*len(path)),(a+k)%(k*len(path))))
 o=mesh(name,vs,fs,ma)
 import bmesh
 bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(o.data);bm.free()
railstrip('Canopy pressed rim',[(-15,-11),(-11,-14),(8,-14),(12,-11),(12,7),(9,11),(-12,11),(-15,7)],lip)
railstrip('Bow inset',[(-10,11),(-8,11),(-8,14),(-10,14)],reveal)
railstrip('Glass seat',[(-8,10),(10,10),(8,15),(-7,15),(-8,12)],line)
railstrip('Inner shadow',[(-16,4),(-16,-9),(-14,-11),(-13,5)],line)
railstrip('Track keeper',[(-17,-5),(-16.6,-11),(-14,-12),(-14,-5)],reveal)
railstrip('Inner blade',[(-16,1),(-17,2),(-17,6),(-15,7),(-14,3)],wall)
railstrip('Edge on glass',[(-15,6),(-17,7),(-16,10),(-11,11),(-11,7)],reveal)
for i,(u,w) in enumerate(axes):
 v=path[i]
 if (i%7==0 and v.z>35) or (i%19==0 and v.z<0):
  # Flush countersunk fixings and one fine highlight facing into the cockpit.
  T=Matrix((w,u,-u.cross(w))).transposed().to_4x4()
  T.translation=v-u*16-w*2
  disc('Rim fastening',T,0,-.5,0,2.8,1.4,lip,10,.25)
  disc('Rim centre',T,0,-.8,0,1.42,1,line,8)
  if v.z>35:
   B=Matrix((u,-w,u.cross(-w))).transposed().to_4x4();B.translation=v+w*15.1
   disc('Cap seat',B,0,-.15,0,2.6,2,wall,12)
   disc('Cap screw',B,0,-.32,0,1.48,1,slate,8)
# All side trim is built relative to a single continuous shoulder line.
for side in [-1,1]:
 C=left if side<0 else right
 def sidept(v):
  return Vector((side*v[0],v[1],v[2]))
 curve=[bez(aft,i/28) for i in range(6,28)]+mid+[bez(fore,i/28) for i in range(1,15)]
 def cross(path,x,h,drop=.0):
  # The lower tub remains continuous even at the rising shoulder and bow roots.
  inset=max(0,(path.y-787)*.212,(-path.y-249)*.19)
  return sidept((path.x+x - inset*.17,path.y,path.z*(1-drop)-140*drop+h-inset))
 def rail(name,pattern,ma,cs=curve,smooth=False):
  return loft(name,[[cross(v,*u) for u in pattern] for v in cs],ma,smooth)
 rail('Side shell',[(6,-5),(31,-9),(47,-529,1),(-45,-537,1),(-55,-285,.93),(-42,-120,.77),(-23,-74,.21),(-9,-39,.05)],under)
 flange=rail('Upper flange',[(7,1),(17,-7),(14,-55),(-17,-79),(-25,-74),(-29,-59),(-29,-34),(-17,-17),(-11,-5)],wall)
 rail('Upper shadow',[(5,0),(-12,1),(-17,-4),(-19,-12),(-12,-14),(4,-8)],line)
 rail('Sill bevel',[(-10,-4),(-15,-3),(-18,-6),(-19,-9),(-16,-11),(-9,-11)],lip)
 rail('Trim line',[(-14,-5),(-18.2,-5.3),(-19.1,-7),(-17,-7.6)],reveal)
 rail('Flange break',[(-25,-67),(-28,-65),(-27,-69),(-26,-72)],recess)
 # Taper the exposed red fuselage return into the shoulder, stopping before the dash.
 deck=[]
 for i,v in enumerate(curve):
  w=min(1.,max(.01,(510-v.y)/430),max(.01,(v.y+365)/103))
  deck.append([cross(v,u*w+9,h*w-4) for u,h in [(0,2),(62,2),(63,-16),(0,-25)]])
 loft('Outer lip',deck,wine)
 # The grid appears only once on each side, next to the shoulder.
 def tangent(d,x,z):
  t=deriv(d)
  rz=-side*(90+math.degrees(math.atan2(t.x,t.y)))
  ry=side*math.degrees(math.asin(t.z))
  return tr(*cross(section(d),x,z),0,ry,rz)
 def cut(shape,T,w,h,k):
  # Recess the grille and the latch pockets into the long flange.
  cutter=solid('Form tool',octo(w,h,k),-18,9,line,T)
  bpy.context.view_layer.objects.active=shape
  mod=shape.modifiers.new('Pocket','BOOLEAN');mod.operation='DIFFERENCE'
  mod.solver='EXACT';mod.object=cutter
  bpy.ops.object.modifier_apply(modifier=mod.name)
  bpy.data.objects.remove(cutter,do_unlink=True)
 G=tangent(-131,-29,-44)
 cut(flange,G,93,35,3.5)
 plate(G,0,0,6,91,34,4,.7,3,line,name='Vent well')
 plate(G,0,0,5.3,83,28,4,.3,1.6,lip,name='Grille lining')
 for k in [-1,1]:
  for j in range(8):
   col=(j-3.5)*10.45
   box('Air passage',G,(col,4,k*6.85),(8.7,2,11.6),reveal,.55)
 for j in range(9):box('Grille divider',G,((j-4)*10.45,1,0),(2.4,5,29),under,.38)
 for k in [-1,0,1]:box('Grille lip',G,(0,1,k*14.1),(85,5,2.45),under,.37)
 for d in [-52,122,283]:
  T=tangent(d,-28.85,-46)
  box('Panel joint',T,(0,0,0),(1.5,1.65,36),recess,.35)
 for d,w in [(28,68),(200,72)]:
  T=tangent(d,-28.8,-38)
  cut(flange,T,w,23,4)
  plate(T,0,0,6,w-1,22,6,.55,3.25,recess,name='Flush recess')
  plate(T,0,-3,2,w-10,12,5,.4,2,wall,name='Recess floor')
  box('Pocket ledge',T,(0,2.1,-8),(w-13,2,1.75),lip,.25)
 T=tangent(103,-29,-65)
 solid('Triangular slot',[(-14,-7),(1,11),(14,-7)],-3,6,recess,T,1.8)
 solid('Inside wedge',[(-11,-5),(1,8),(10,-5)],-3.25,4,wall,T,1.4)
 # Single angular inner fairing with a long run-out at the base.
 def sideplate(n,pairs,offset,depth,mat,be=0):
  def pos(y,z,u):
   x=349-.068*(y+130)
   return Vector((side*(x+u),y,z))
  pts=[pos(y,z,offset) for y,z in pairs];count=len(pts)
  vs=pts+[pos(y,z,offset+depth) for y,z in pairs]
  faces=[tuple(range(count)),tuple(reversed(range(count,2*count)))]+[(j,j+count,(j+1)%count+count,(j+1)%count) for j in range(count)]
  if (vs[1]-vs[0]).cross(vs[2]-vs[0]).x*side>0:faces=[tuple(reversed(f)) for f in faces]
  return mesh(n,vs,faces,mat,I,be)
 edges=[(-343,-285),(-263,-210),(-174,-232),(-123,-328),(185,-416),(264,-492),(285,-575),(-344,-583)]
 sideplate('Folded sill guard',edges,-88,48,wall,5)
 for pts in [[(-341,-286),(-262,-217),(-310,-349),(-343,-372)],[(-259,-217),(-177,-239),(-182,-380),(-306,-349)],[(-172,-238),(-127,-330),(-180,-379)],[(-124,-334),(180,-420),(218,-497),(-177,-386)]]:
  sideplate('Guard facet',pts,-90,7,lip,1.6)
 for u in [[(-334,-278),(-262,-211),(-175,-232),(-123,-327),(183,-416),(266,-493)],[(-176,-236),(-181,-382),(-126,-330)]]:
  ring('Guard crease',[(side*(349-.068*(q+130)-90),q,z) for q,z in u],2.1,line,6)
 # Narrow padded arm ledge with a single sunken oval handle.
 A=tr(side*224,129,-366,-13,0,side*4)
 box('Elbow rest',A,(0,0,-8),(116,288,64),rub,20)
 box('Elbow edge',A,(0,0,21),(113,268,22),wall,10)
 T=A@tr(0,0,30,-90)
 for depth,w,h,ma in [(0,34,84,lip),(-1,30,80,recess),(-2,21,67,line)]:
  solid('Oval well',[(w*cos(i*tau/36),h*sin(i*tau/36)) for i in range(36)],depth,7,ma,T,1)

 # At the dashboard end, two short folded latches sit below the sill.
 for d0,d1 in [(439,534),(566,609),(631,690)]:
  path2=[section(d0+(d1-d0)*j/12) for j in range(13)]
  rail('Inlay', [(-21,-17),(-24,-17),(-28,-24),(-29,-31),(-25,-31),(-22,-22)],insert,path2)
 for d in [553,607]:
  L=tangent(d,-30,-43)
  plate(L,0,0,-2,17,37,9,1.7,4,recess,name='Catch seat')
  plate(L,0,8,-5,12,29,9,1.3,2,slate,name='Folded latch')
  disc('Latch pin',L,0,-9,-7,5,6,wall,12,.8)
  ring('Latch loop',[L@Vector((10*sin(k*tau/24),-10,-19+15*cos(k*tau/24))) for k in range(24)],2.4,bk,8,True)
 # Small triangular opening and slim strut under the rising bow.
 def fp(x,y,z):return Vector((side*x,y,z))
 T=tr(side*235,806,22,0,0,-side*11)
 ring('Brace', [fp(229,818,-27),fp(244,858,24),fp(277,893,41)],5.2,wall,10)
 ring('Dash brow',[fp(170,812,43),fp(203,824,41),fp(248,858,27)],5.1,wall,10)
 sideplate('Forward return',[(681,-156),(767,-87),(896,-22),(935,-95),(951,-594),(594,-583),(594,-326)],-43,45,under,5)
 sheet('Deck seal',mirrored(side,[(195,404),(242,397),(303,416),(347,900),(139,900),(144,595)]),873,100,rub,I,4)
 sheet('Glareshield fillet',mirrored(side,[(173,347),(200,356),(235,413),(221,453)]),829,73,wall,I,3)
C=seat
box('Keel',I,(0,279,-669),(694,1424,97),bk,26)
box('Fire wall',I,(0,986,-386),(617,148,720),rub,24)
box('Aft wall',I,(0,-427,-403),(711,109,950),gun,28)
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
for i in range(6):box('Cushion rib',S,(0,-13,-269+i*78),(362,44,71),rub,15)
solid('Headrest',[(x,z+222) for x,z in octo(305,296,46)],-58,30,bk,S,22)
for i in range(5):box('Headrest pad',S,(0,-56,155+34*i),(256,20,30),rub,8)
for a in [-1,1]:
 T=S@tr(a*198,0,137)
 plate(T,0,0,-33,61,353,101,11,25,frame)
 ring('Belt',[S@Vector((a*x,y,z)) for x,y,z in [(151,-29,115),(144,-66,85),(127,-63,-41),(162,-56,-274),(109,-44,-347)]],19,bk)


# Side-mounted controls. The right cyclic is placed outside the MFD's field.
def deck(T,ma):
 for w,l,z,h,m,b in [(143,224,-115,175,gun,14),(148,211,-58,96,rub,11),(143,195,-37,61,frame,10),(134,190,-18,29,ma,8)]:
  box('Armrest',T,(0,120,z),(w,l,h),m,b)
 for a in [-1,1]:
  box('Deck edge',T,(a*63,119,-5),(5,169,6),slate,2)
  for v in [45,185]:screw(T@tr(0,v,-3,-90),a*54,0,0,4.5)
 box('Control plinth',T,(0,125,-258),(141,203,245),rub,14)
 box('Console heel',T,(0,23,-198),(135,46,320),wall,15)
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

# Convert the construction coordinates into the fixed eye coordinate system.
units=.001095
tilt=-8
for col in [hull,front,left,right,seat]:
 for ob in col.objects:
  ob.matrix_world=Matrix.Rotation(rad(tilt),4,'X')@Matrix.Scale(units,4)@ob.matrix_world
bpy.context.view_layer.update()

C=studio
s.world=bpy.data.worlds.new('CP10 | Daylight')
s.world.use_nodes=True
nt=s.world.node_tree
amb=nt.nodes.get('Background')
amb.inputs[1].default_value=.51
sky=nt.nodes.new('ShaderNodeTexEnvironment');sky.image=bpy.data.images.load(str(root/'sky6144.jpg'))
sky.location=(-470,0)
texcoord=nt.nodes.new('ShaderNodeTexCoord');texcoord.location=(-1060,0)
mapping=nt.nodes.new('ShaderNodeMapping');mapping.location=(-800,0)
mapping.inputs['Rotation'].default_value=(rad(60),0,-pi/2+.63)
nt.links.new(texcoord.outputs['Generated'],mapping.inputs['Vector']);nt.links.new(mapping.outputs[0],sky.inputs['Vector']);tone=nt.nodes.new('ShaderNodeMixRGB');tone.location=(-237,0);tone.inputs[0].default_value=.32;tone.inputs[2].default_value=(.106,.19,.345,1);nt.links.new(sky.outputs[0],tone.inputs[1]);nt.links.new(tone.outputs[0],amb.inputs[0])
def light(name,at,aim,energy,color,size):
 data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.color=color;data.shape='DISK';data.size=size
 o=bpy.data.objects.new(name,data);studio.objects.link(o);o.location=at
 o.rotation_euler=(Vector(aim)-Vector(at)).to_track_quat('-Z','Y').to_euler()
light('Horizon',(-.952,.964,1.33),(0,.48,-.24),61,(1,.89,.86),1.16)
light('Fill',(.51,-.18,.531),(0,.41,-.23),17,(.93,.88,1.),.88)
light('Bounce',(-.22,-.35,.12),(0,.7,-.11),11,(1,.823,.749),.85)
light('Panel bleed',(0,.793,-.25),(0,.26,-.42),.56,(.21,.57,1),.41)
for k in [-1,1]:
 light('Reflected sill light',(-.14*k,.01,-.06),(.35*k,-.096,-.25),4.3,(1.,.93,.84),.84)
def camera(name,fov,pitch,yaw):
 data=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,data);studio.objects.link(o)
 data.clip_start=.018;data.clip_end=20000
 data.sensor_fit='HORIZONTAL';data.angle=rad(fov)
 o.rotation_euler=(rad(90+pitch),0,-rad(yaw))
 return o
cam=camera('01 | Forward',math.degrees(2*math.atan(696/F)),tilt,0);s.camera=cam
camera('02 | Avionics',45,tilt-6.4,0)
camera('03 | Throttle',76,tilt-26,-48)
camera('04 | Stick',76,tilt-26,48)
camera('05 | Aft',95,-8,156)
camera('06 | Air combat',83,tilt+6,0)
camera('08 | Port sill',85 ,-30,-83)
camera('09 | Starboard sill',85,-30,83)
join_cam=camera('10 | Sill and bow',45,-13.5,-18)
join_cam.rotation_euler=(join_cam.rotation_euler.to_matrix()@Matrix.Rotation(rad(34),3,'Z')).to_euler()
shoulder=camera('11 | Shoulder',99,-29,113)
shoulder.rotation_euler=(shoulder.rotation_euler.to_matrix()@Matrix.Rotation(rad(-12),3,'Z')).to_euler()
pano=camera('07 | Panorama',100,0,0);pano.data.type='PANO';pano.data.panorama_type='EQUIRECTANGULAR'
sock=bpy.data.objects.new('SOC_Cam_Cockpit',None);studio.objects.link(sock);sock.empty_display_size=.03
s.name='YF-29 | Flight deck 10'
s.render.engine='CYCLES';s.cycles.samples=40;s.cycles.max_bounces=3;s.cycles.use_denoising=True
s.render.resolution_x=2560;s.render.resolution_y=1440;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.compression=22
s.render.filepath='//YF29_Forward10.png'
s.view_settings.view_transform='Khronos PBR Neutral'
s['edition']='CP10'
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
note.from_string("""YF-29 / 10
主视角相机 01，主屏近景 02，油门 03，操纵杆 04，后舱 05，抬头瞄准 06，等距柱状全景 07。
F12 渲染当前相机。07 的输出尺寸比例设为 2∶1。相机均使用同一驾驶员眼点。
08、09 为左右舱壁，10 为前框连接处，11 为靠近后框的细节视角。
主屏保留原始蓝色雷达、飞行数据和频谱。演示仪表为静态。外景用于预览，已从游戏模型导出中排除。
""")
bpy.ops.wm.save_as_mainfile(filepath=str(out/'YF29_Cockpit_10.blend'),compress=True,relative_remap=False)
