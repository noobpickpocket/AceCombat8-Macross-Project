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
hull=group('10  |  Panoramic bow & ribs')
front=group('20  |  Flight deck')
left=group('30  |  Port console')
right=group('31  |  Starboard console')
seat=group('40  |  Seat & footwell')
glass=group('50  |  Panoramic panels • demo feed')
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
bk=mat('CP07 | carbon',(.004,.007,.012),.15,.57)
rub=mat('CP07 | elastomer',(.016,.019,.026),.06,.69)
gun=mat('CP07 | graphite',(.021,.029,.045),.52,.4)
frame=mat('CP07 | night blue alloy',(.056,.068,.089),.57,.37)
slate=mat('CP07 | brushed titanium',(.144,.175,.212),.71,.29)
pale=mat('CP07 | ceramic',(.49,.51,.5),.24,.45)
trim=mat('CP07 | oxide red',(.39,.034,.022),.43,.37)
umber=mat('CP07 | aramid',(.21,.125,.073),.16,.61)
yell=mat('CP07 | caution',(.86,.4,.025),.19,.4)
lime=mat('CP07 | ready',(.5,1.,.21),.17,.28,2.5)
ice=mat('CP07 | cyan',(.105,.64,1.),.18,.32,2.35)
dim=mat('CP07 | cold white',(.43,.75,1.),.16,.4,.88)
amber=mat('CP07 | amber', (1.,.24,.019),.1,.28,2.6)
red=mat('CP07 | guard light',(1.,.048,.026),.13,.38,1.85)
mfd=tex('CP07 | MFD','MFD.png',1.26)
eng=tex('CP07 | ENG','ENG.png',1.56)
ew=tex('CP07 | MDE','EW.png',1.56)
env=tex('CP07 | panorama preview','sky6144.jpg',1.0)
p=env.node_tree.nodes.get('Principled BSDF')
p.inputs['Base Color'].default_value=(0,0,0,1);p.inputs['Specular IOR Level'].default_value=0
# The panorama and the local coating use different UV sets on the same 14 curved displays.
nt=env.node_tree
def shader_node(t,x,y,label):
 node=nt.nodes.new(t)
 node.label=node.name=label
 node.location=(x,y)
 return node
world_tex=next(n for n in nt.nodes if n.type=='TEX_IMAGE')
world_tex.name='Panorama'
world_tex.location=(-1100,360)
panel_coords=shader_node('ShaderNodeUVMap',-1390,-120,'Per-panel coordinates')
panel_coords.uv_map='UVPanel'
panel_tex=shader_node('ShaderNodeTexImage',-1100,-100,'Border and coating')
panel_tex.image=bpy.data.images.load(str(root.parent/'Textures'/'T_CP07_Panel.png'))
panel_tex.extension='EXTEND'
nt.links.new(panel_coords.outputs[0],panel_tex.inputs[0])
power=shader_node('ShaderNodeValue',-1040,550,'Screen Power')
power.outputs[0].default_value=1.
power.use_custom_color=True;power.color=(.02,.37,.48)
display=shader_node('ShaderNodeMixRGB',-675,360,'Display')
display.inputs[1].default_value=(.002,.006,.016,1)
nt.links.new(power.outputs[0],display.inputs[0])
nt.links.new(world_tex.outputs[0],display.inputs[2])
coat=shader_node('ShaderNodeMixRGB',-380,180,'Surface')
nt.links.new(panel_tex.outputs[1],coat.inputs[0])
nt.links.new(display.outputs[0],coat.inputs[1]);nt.links.new(panel_tex.outputs[0],coat.inputs[2])
nt.links.new(coat.outputs[0],p.inputs['Emission Color'])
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
def screw(T,x,y,z,r=.006):
 disc('Recess',T,x,y,z,r,.0028,bk,12)
 disc('Ti fastener',T,x,y-.0007,z,r*.74,.002,slate,8)
 disc('Hex socket',T,x,y-.0012,z,r*.39,.001,bk,6)
def octo(w,h,cut,bottom=None):
 a=w/2;b=h/2;u=cut;k=bottom if bottom!=None else cut
 return [(-a+u,b),(-a,b-u),(-a,-b+k),(-a+k,-b),(a-k,-b),(a,-b+k),(a,b-u),(a-u,b)]
def screen(name,T,w,h,k,bt,m):
 pts=octo(w,h,k,bt)
 return mesh(name,[(x,0,z) for x,z in pts],[tuple(range(8))],m,T,uv=[(x/w+.5,z/h+.5) for x,z in pts])
def badge(T,x,y,z,sz,word,m):
 cv=bpy.data.curves.new('Placard','FONT');cv.body=word;cv.align_x='CENTER';cv.align_y='CENTER';cv.size=sz;cv.resolution_u=2;cv.extrude=.00012
 o=bpy.data.objects.new('Mark '+word,cv);C.objects.link(o);cv.materials.append(m);o.matrix_world=T@tr(x,y,z,90)
def knob(T,x,y,z,r,ang=20):
 disc('Socket',T,x,y,z,r*1.28,.014,bk,20,.0016)
 disc('Encoder rim',T,x,y-.008,z,r,.014,slate,24,.0014)
 disc('Encoder',T,x,y-.021,z,r*.92,.018,gun,16,.002)
 box('Index',T,(x+r*.55*sin(rad(ang)),y-.022,z+r*.55*cos(rad(ang))),(.0024,.001,r*.7),dim,.0003,ang)
 for j in range(11):
  a=-135+27*j
  box('Dial tick',T,(x+r*1.46*sin(rad(a)),y-.001,z+r*1.46*cos(rad(a))),(.0013,.002,.004),dim if j%5==0 else slate,0,a)
def key(T,x,y,z,w,h,led=None,ang=0):
 M=T@tr(x,y,z,0,ang)
 box('Rocker surround',M,(0,0,0),(w,.011,h),bk,.002)
 box('Rocker',M,(0,-.006,0),(w*.80,.011,h*.8),frame,.0025)
 if led:box('Status',M,(0,-.012,.18*h),(w*.32,.0017,.0026),led,.00045)
# Main octagonal console
C=front
M=tr(0,.727,-.426,-23)
for w,h,k,bt,y1,y2,m,be in [
 (1.012,.497,.128,.104,.034,.206,bk,.012),(.993,.475,.128,.10,.018,.085,frame,.007),
 (.973,.459,.126,.089,.002,.047,gun,.005),(.916,.409,.109,.077,-.006,.014,bk,.004),
 (.891,.388,.106,.071,-.01,.004,slate,.002),(.886,.383,.104,.07,-.012,.002,rub,.002)]:
 solid('Hood',octo(w,h,k,bt),y1,y2,m,M,be)
screen('MFD | Radar, flight, spectrum',M@tr(0,-.013,0),.861,.368,.101,.067,mfd)
for side in [-1,1]:
 a=side
 for j in range(5):
  x=a*(.347+j*.026);z=.203-j*.026
  key(M,x,-.009,z,.033,.034,red if j==0 else amber if j==4 else slate,45*a)
 for j in range(3):key(M,a*.465,-.008,.047-j*.045,.033,.035,ice if j==0 else None)
 for z in [-.118,.082]:screw(M,a*.459,-.009,z)
 for j in range(3):screw(M,a*(.12+j*.101),-.007,-.213)
 def wing(pts):return [(side*x,z) for x,z in pts]
 solid('Shield wing',wing([(.117,.212),(.155,.247),(.314,.242),(.362,.201),(.29,.194),(.17,.192)]),-.024,.026,bk,M,.005)
 solid('Status bezel',wing([(.125,.213),(.159,.24),(.308,.237),(.343,.208),(.287,.199),(.175,.198)]),-.029,-.022,frame,M,.004)
 solid('Status socket',wing([(.141,.216),(.175,.233),(.285,.229),(.316,.215),(.281,.207),(.179,.207)]),-.031,-.028,bk,M,.002)
 for j in range(2):box('Lock indication',M,(a*(.198+.054*j),-.032,.219),(.044,.003,.0045),lime,.001,a*(j*6-2))
 solid('Corner pad',wing([(.205,-.226),(.404,-.122),(.481,-.081),(.507,-.104),(.425,-.247),(.242,-.26)]),-.052,.015,gun,M,.009)
 solid('Pad inset',wing([(.278,-.214),(.42,-.144),(.46,-.127),(.402,-.229),(.281,-.239)]),-.055,-.045,bk,M,.002)
 knob(M,a*.383,-.057,-.192,.021,side*38)
 for j in range(2):key(M,a*(.307+j*.025),-.055,-.21+j*.012,.02,.024,dim if j==1 else None)
 for j in range(5):key(M,a*(.046+.04*j),-.017,-.21,.032,.022,ice if j==1 else None)
box('Deck latch',M,(0,-.012,.217),(.249,.051,.057),bk,.006)
box('Latch face',M,(0,-.04,.217),(.23,.008,.045),gun,.003)
for a in [-1,1]:screw(M,a*.101,-.045,.216);box('Louver',M,(a*.077,-.046,.216),(.019,.006,.015),rub,.002)
badge(M,0,-.045,.217,.014,'YF - 29   /   EX - 01',pale)
box('Central warning lamp',M,(0,-.048,.201),(.031,.005,.003),red,.001)
box('Centre pedestal',M,(0,.056,-.335),(.4,.252,.22),bk,.02)
for j in range(7):box('Cooling louvre',M,(0,-.074,-.275-j*.012),(.238-.006*j,.026,.006),gun,.002)
# Arm rests, independent multifunction displays and side rails
for side in [-1,1]:
 C=left if side<0 else right
 S=tr(.512*side,.305,-.402,-40,0,-side*55)
 for w,h,d,y,m in [(.56,.322,.15,.086,bk),(.539,.297,.042,.012,gun),(.49,.237,.024,-.008,frame),(.449,.196,.014,-.024,bk)]:
  solid('Aux console',octo(w,h,.028),y,y+d,m,S,.005)
 screen('Engine monitor' if side<0 else 'MDE monitor',S@tr(0,-.025,0),.428,.171,.009,.009,eng if side<0 else ew)
 for a in [-1,1]:
  for j in range(3):key(S,a*.242,-.015,.056-j*.052,.025,.036,ice if j==0 else None)
  for z in [-.106,.106]:screw(S,a*.226,-.019,z)
 for j in range(9):key(S,-.185+.046*j,-.015,-.125,.034,.03,amber if j==7 else dim if j in (2,4) else None)
 badge(S,0,-.013,.122,.015,'ENGINE   //   THRUST' if side<0 else 'ARMAMENT   //   MDE',pale)
 for a in [-1,1]:
  for j in range(3):box('Annunciator',S,(a*(.109+j*.029),-.012,.125),(.021,.008,.005),lime if j<2 else ice,.001)
 T=tr(side*.532,-.24,-.465,-62,0,-90*side)
 solid('Side console',octo(.63,.347,.042),0,.16,rub,T,.013)
 solid('Control deck',octo(.598,.321,.037),-.011,.02,gun,T,.006)
 for a in [-1,1]:
  for k in [-1,1]:screw(T,a*.262,-.012,k*.132)
 for j in range(7):
  x=-.191+j*.063
  box('Channel shell',T,(x,-.014,.024),(.056,.01,.241),bk,.003)
  for k in range(4):key(T,x,-.022,.111-k*.035,.041,.026,[amber,ice,None,red,lime,None,dim][(j+k)%7] if k==0 or k==3 else None)
  knob(T,x,-.02,-.057,.015,22*j-50)
 for i in range(8):box('CB status',T,(-.199+i*.054,-.016,-.128),(.039,.013,.009),amber if i==3 else dim if i in [0,1] else frame,.002)
 for a in [-1,1]:screw(T,a*.257,-.015,.016)
 # forward cheeks under the displays and throttle quadrant
 A=tr(side*.39,.214,-.695,-40,0,-47*side)
 solid('Knee panel',octo(.457,.392,.035),.0,.116,rub,A,.02)
 for j in range(3):
  box('Guard',A,(-.11+j*.108,-.01,.046),(.085,.036,.086),gun,.008)
  key(A,-.11+j*.108,-.029,.045,.061,.062,amber if j==1 else None)
  for k in range(4):box('Intake',A,(-.11+j*.108,-.01,-.039-k*.022),(.087,.025,.01),bk,.002)
 # recessed rail along the lower boundary of the panoramic lining
 rail=[Vector((side*x,y,z)) for x,y,z in [(.505,.793,-.344),(.662,.539,-.226),(.715,.12,-.186),(.689,-.27,-.201),(.58,-.49,-.157),(.374,-.57,-.093)]]
 for off,r,m in [(-.033,.032,bk),(0,.022,gun),(.008,.008,slate),(-.012,.005,frame)]:ring('Sill rail',[p+Vector((0,0,off)) for p in rail],r,m,12)
 for j in range(3):
  B=tr(side*.677,.36-.26*j,-.199,-25,0,-side*(83+4*j))
  box('Rail interlock',B,(0,0,0),(.16,.054,.056),rub,.008)
  box('Rail plate',B,(0,-.031,0),(.151,.016,.037),frame,.003)
  box('Light pipe',B,(0,-.04,0),(.077,.002,.004),ice if j==0 else dim,.0008)
  for a in [-1,1]:screw(B,a*.058,-.041,0,.005)
# Horseshoe canopy bow with milled inner rib and segmented trims
C=hull
def bow(phi,rear=False):
 a=rad(phi)
 if rear:return Vector((.617*sin(a),-.377-.078*cos(a),-.165+.725*cos(a)))
 return Vector((.691*sin(a),.64+.115*cos(a),-.172+.536*cos(a)))
for rear in [False,True]:
 for off,d,r,m in [(0,0,.016 if not rear else .024,bk),(-.008,.004,.006,frame),(.009,.005,.005,gun),(-.007,.013,.0023,slate),(.0025,.014,.0015,gun)]:
  pts=[bow(i,rear)+Vector((off*sin(rad(i)),(1 if rear else -1)*d,off*cos(rad(i)))) for i in range(-100,101,2)]
  ring('Aft roll hoop' if rear else 'Canopy bow',pts,r,m,12)
 for a in range(-90,91,10):
  p=bow(a,rear);T=tr(*p,0,a)
  side=1 if rear else -1
  if a%30:
   screw(T,0,-.017,0,.0039)
   continue
  box('Splice',T,(0,side*.003,0),(.042,.032,.032),gun,.004)
  box('Insert',T,(0,side*.02,0),(.03,.003,.013),bk,.001)
  if a%45==0:box('Signal strip',T,(0,side*.022,.001),(.024,.002,.0027),dim,.0004)
  if not rear:
   for h in [-1,1]:screw(T,h*.017,-.021,0,.0033)
for side in [-1,1]:
 foot=tr(side*.647,.596,-.166,-23,0,-side*41)
 solid('Canopy lock',octo(.14,.165,.029),0,.08,bk,foot,.007)
 solid('Lock face',octo(.117,.138,.018),-.009,.008,gun,foot,.005)
 for j in range(4):box('Lock notch',foot,(0,-.009,.05-.012*j),(.078,.008,.006),rub,.001)
 box('Emergency latch',foot,(0,-.018,-.025),(.075,.021,.039),trim,.005)
 for j in range(4):box('Grip',foot,(-.023+.015*j,-.029,-.025),(.003,.002,.024),gun,.0004)
 badge(foot,0,-.018,.001,.008,'CANOPY',pale)
 for a in [-1,1]:
  for b0 in [-1,1]:screw(foot,a*.042,-.01,b0*.054,.004)
# Pilot seat, ejection rails and centre stick
C=seat
box('Floor',I,(0,.098,-.912),(1.49,1.67,.07),bk,.05)
box('Seat base',I,(0,-.1,-.64),(.67,.72,.22),gun,.046)
box('Seat cushion',I,(0,-.08,-.522),(.55,.54,.099),rub,.032)
S=tr(0,-.414,-.237,13,0,180)
solid('Seat back',octo(.598,1.19,.09),.06,.21,gun,S,.026)
solid('Crash pad',octo(.525,1.08,.063),.01,.094,bk,S,.026)
for i in range(6):box('Cushion rib',S,(0,.012,-.375+i*.102),(.44,.077,.093),rub,.017)
solid('Head restraint',[(x,z+.316) for x,z in octo(.4,.32,.068)],-.052,.038,rub,S,.029)
for a in [-1,1]:
 box('Head rail',S,(a*.25,.022,.282),(.051,.131,.386),frame,.01)
 box('Ejection guide',S,(a*.219,.041,.438),(.033,.062,.256),slate,.005)
 box('Reel',S,(a*.183,-.044,.135),(.083,.062,.17),gun,.012)
 ring('Shoulder strap',[S@Vector((a*x,y,z)) for x,y,z in [(.18,-.074,.169),(.18,-.111,.08),(.204,-.093,-.08),(.191,-.09,-.3),(.14,-.118,-.4)]],.027,umber)
 for j in range(7):box('Escape markings',S,(a*.25,-.045,.144+j*.041),(.035,.004,.016),yell,.001,23)
for i in range(10):box('Boot',I,(0,.313,-.777+i*.024),(.189-.009*i,.156-.006*i,.021),rub if i%2 else gun,.007)
T=tr(.006,.285,-.555,-20)
solid('Control grip',octo(.092,.247,.02),0,.11,bk,T,.016)
box('Grip head',T,(0,.02,.105),(.137,.099,.102),gun,.02)
for x,z,r,m in [(-.041,.119,.022,trim),(.025,.096,.027,bk),(.042,.133,.009,amber)]:
 disc('Hat switch',T,x,-.046,z,r,.03,m,12,.004)
box('Trigger',T,(0,.108,.046),(.061,.059,.077),trim,.012)
for side in [-1,1]:
 box('Rudder pedal',tr(side*.161,.617,-.742,-23),(0,0,0),(.18,.088,.256),gun,.02)
 for j in range(5):box('Pedal tread',tr(side*.161,.617,-.742,-23),(0,-.049,.083-j*.041),(.152,.012,.013),rub,.003)

# Backing plates close the three display wells. Separate parts leave room for a live exterior.
C=seat
solid('Forward bulkhead',[(-.81,-.495),(-.384,-.342),(.384,-.342),(.81,-.495),(.81,-1.),(-.81,-1.)],.893,.935,bk)
for a in [-1,1]:
 for y,up in [(-.31,-.225),(.25,-.242)]:
  box('Sill backing',I,(a*.734,y,(up-.91)*.5),(.068,.61,.91+up),rub,.016)
 box('Brow return',tr(.631*a,.606,-.589,0,0,-a*40),(0,0,0),(.515,.059,.552),bk,.023)
 box('Restraint plate',I,(a*.443,-.505,-.406),(.363,.075,.455),bk,.012)
 for i in range(4):box('Breather',I,(a*.454,-.447,-.313-i*.037),(.154,.035,.023),gun,.003)
for j in range(5):
 box('Padded neck support',S,(0,-.053,.234+j*.038),(.278,.013,.033),rub,.005)
badge(S,0,-.062,.389,.015,'S . M . S     /     2 9',slate)

C=seat
box('Under dash',I,(0,.611,-.8),(1.045,.144,.38),bk,.032)
for side in [-1,1]:
 X=tr(.57*side,.499,-.401,-33,0,-side*53)
 box('Underglare',X,(0,.145,-.059),(.516,.061,.5),rub,.019)
 box('Shoulder',I,(.723*side,.434,-.303),(.046,.32,.128),rub,.015)
 box('Side latch',tr(.681*side,.431,-.232,-34,0,-side*72),(0,0,0),(.124,.052,.038),gun,.006)
# The fourteen individual curved display surfaces share the same eye-centred panorama.
angles=[-180,-132,-82,-35,35,82,132,180]
def heading(a,t):
 return a+(1 if a>=0 else -1)*({35:6.4,82:-6.7,132:4.6}.get(abs(a),0))*sin(rad(1.8*t))
def level(a,j):
 return [-89.999,-23-3*cos(rad(a*2)),35+6*cos(rad(2*a)),89.999][j]
def direction(a,t):
 x=sin(rad(a))*cos(rad(t)); y=cos(rad(a))*cos(rad(t)); z=sin(rad(t))
 r=1./sqrt((x/.846)**2+(y/(1.42 if y>=0 else .921))**2+(z/(.804 if z>0 else 1.1))**2)
 return Vector((r*x,r*y,r*z))
def point(i,j,u,v):
 a=angles[i]*(1-u)+angles[i+1]*u
 z=level(a,j)*(1-v)+level(a,j+1)*v
 a=heading(angles[i],z)*(1-u)+heading(angles[i+1],z)*u
 return direction(a,z),(a/360+.5,z/180+.5)
C=glass
for i in range(len(angles)-1):
 for j in range(3):
  n=28;vs=[];uv=[];fs=[]
  for y in range(n+1):
   for x in range(n+1):
    vec,texc=point(i,j,x/n,y/n);vs.append(vec);uv.append(texc)
    if y and x:
     k=y*(n+1)+x;fs.append((k-n-2,k-n-1,k,k-1))
  if j==0:
   C=seat
   mesh('Footwell liner',vs,fs,rub,uv=uv,smooth=True)
   C=glass
   continue
  o=mesh('Feed_%02d_%02d'%(i,j),vs,fs,env,uv=uv,smooth=True)
  local_uv=o.data.uv_layers.new(name='UVPanel',do_init=False)
  for loop in o.data.loops:
   vid=loop.vertex_index
   local_uv.data[loop.index].uv=((vid%(n+1))/n,(vid//(n+1))/n)
  o.data.uv_layers.active_index=0
  o.data.uv_layers[0].active_render=True
  o.visible_shadow=False;o.visible_glossy=False;o.visible_diffuse=False;o.visible_transmission=False;o.visible_volume_scatter=False
C=hull
for i,a in enumerate(angles[:-1]):
 for j in range(3):
  if j!=0:
   pts=[point(i,j,k/48,0)[0]*.991 for k in range(49)]
   ring('Screen seam H',pts,.00225 if j==1 else .003,gun)
   ring('Silver seam H',[p*.998+Vector((0,0,.002)) for p in pts],.00068,slate,6)
  pts=[point(i,j,0,k/48)[0]*.991 for k in range(49)]
  ring('Screen seam V',pts,.0034 if j==1 else .0045,bk)
  ring('Screen edge V',[point(i,j,.004,k/48)[0]*.99 for k in range(49)],.0011,slate)
  if j==1:
   for q in [.07,.87]:
    ring('Panel reference',[point(i,j,0,q+t*.002)[0]*.985 for t in range(8)],.00125,dim)
    ring('Panel reference',[point(i,j,t*.003,q)[0]*.985 for t in range(7)],.00112,dim)
# lights and world
C=studio
s.world=bpy.data.worlds.new('CP07 | Daylight')
s.world.use_nodes=True
nt=s.world.node_tree
amb=nt.nodes.get('Background')
amb.inputs[1].default_value=.68
sky=nt.nodes.new('ShaderNodeTexEnvironment');sky.image=bpy.data.images.get('sky6144.jpg')
sky.location=(-470,0)
texcoord=nt.nodes.new('ShaderNodeTexCoord');texcoord.location=(-1060,0)
mapping=nt.nodes.new('ShaderNodeMapping');mapping.location=(-800,0)
mapping.inputs['Rotation'].default_value[2]=-pi/2
nt.links.new(texcoord.outputs['Generated'],mapping.inputs['Vector']);nt.links.new(mapping.outputs[0],sky.inputs['Vector']);nt.links.new(sky.outputs[0],amb.inputs[0])
def light(name,at,aim,energy,color,size):
 data=bpy.data.lights.new(name,'AREA');data.energy=energy;data.color=color;data.shape='DISK';data.size=size
 o=bpy.data.objects.new(name,data);studio.objects.link(o);o.location=at
 o.rotation_euler=(Vector(aim)-Vector(at)).to_track_quat('-Z','Y').to_euler()
light('Glint',(-1.1,1.74,1.3),(0,0,-.25),58,(1,.83,.65),.56)
light('Blue bounce',(.24,.07,.29),(0,.58,-.43),2.15,(.38,.62,1.),.73)
light('Rim',(0,-.8,.78),(0,-.13,.05),42,(.65,.79,1),.84)
def camera(name,fov,pitch,yaw):
 data=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,data);studio.objects.link(o)
 data.clip_start=.018;data.clip_end=20000
 data.sensor_fit='HORIZONTAL';data.angle=rad(fov)
 o.rotation_euler=(rad(90+pitch),0,-rad(yaw))
 return o
cam=camera('01 | Pilot • centre',102,-4.5,0);s.camera=cam
camera('02 | Avionics',82,-26,0)
camera('03 | Port',92,-11,-66)
camera('04 | Starboard',96,-7,65)
camera('05 | Aft',96,-4,161)
camera('06 | Zenith',95,51,14)
pano=camera('07 | Panorama',100,0,0);pano.data.type='PANO';pano.data.panorama_type='EQUIRECTANGULAR'
sock=bpy.data.objects.new('SOC_Cam_Cockpit',None);studio.objects.link(sock);sock.empty_display_size=.04;sock['anchor']='BN_Body / PP0026 reference';sock['donor_relative_cm']=[985.3535,-76.0969,0.]
s.name='YF-29 | Panoramic cockpit 07'
s.render.engine='CYCLES';s.cycles.samples=40;s.cycles.max_bounces=3;s.cycles.use_denoising=True
s.cycles.sample_clamp_indirect=2.
s.render.resolution_x=2560;s.render.resolution_y=1440
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.filepath='//CP07_Pilot.png'
s.view_settings.view_transform='Khronos PBR Neutral'
for a in bpy.context.screen.areas:
 if a.type=='VIEW_3D':
  sp=a.spaces.active;sp.overlay.show_overlays=False;sp.shading.light='FLAT';sp.shading.color_type='TEXTURE'
  sp.region_3d.view_perspective='CAMERA';sp.clip_start=.01
s['coordinate_system']='Eye at origin | Blender +Y forward, +X right, +Z up | metres'
s['feed']='Panoramic preview texture. Disable collection 50 for transparent apertures.'
s['screens']=len(glass.objects)
print('scene meshes',len([o for o in s.objects if o.type=='MESH']))

s.render.image_settings.compression=24
note=bpy.data.texts.new('00 使用说明 • 环幕 07')
note.from_string("""YF-29 | 第 07 版全景座舱
主相机在原点，朝 +Y，水平视场角 102°，初始略向下看。按小键盘 0 进入相机，F12 渲染。
01–06 相机位于同一眼点，分别查看正前、主仪表、左右舷、座椅和顶部。07 是 360° 全景。
集合 50 是 14 块分区显示面，使用统一的球面 UV 显示预览海景。在材质 CP07 | panorama preview 的 Screen Power 节点将数值调至 0 可关闭环幕，调至 1 可打开。
隐藏该集合时，世界环境仍会向相机显示海景。需要透明背景时同时开启 Film / Transparent。
主仪表和左右屏幕均为自制示例画面，未读取 AC8 游戏数据。
游戏用 FBX 单独导出，按 PP0026 座舱骨架的 BN_CP 刚性绑定，不含示例海景。
Blender 主工程以驾驶员眼点为局部原点、米为单位，游戏用 FBX 以厘米对齐机体坐标。
""")
for ob in s.objects:
 if ob.type=='MESH':
  for mat in ob.data.materials:
   if mat==env:mat.node_tree.nodes.active=world_tex
   else:
    for nd in mat.node_tree.nodes:
     if nd.type=='TEX_IMAGE':mat.node_tree.nodes.active=nd
for im in bpy.data.images:
 if im.source=='FILE':
  im.pack();im.filepath_raw='//textures/'+im.name
  for pf in im.packed_files:pf.filepath=im.filepath_raw
bpy.ops.wm.save_as_mainfile(filepath=str(out/'YF29_Cockpit_07.blend'),compress=True,relative_remap=False)
