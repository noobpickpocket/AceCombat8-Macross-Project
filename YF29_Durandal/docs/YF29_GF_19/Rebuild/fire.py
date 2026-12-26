"""Procedural jet exhaust for the four original gf_290 outlets. Length units refer to the model."""
from pathlib import Path
import bpy,math,sys
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from controls import val,SPEED
s=bpy.context.scene
# Linear scene colours. Independent keys let the hot core remain incandescent.
COLORS=[(0,(1,.085,.014)),(460,(.12,.28,1)),(1050,(.025,.275,1)),(2300,(.009,.67,1)),(3900,(.106,.055,1)),(5200,(.44,.039,1)),(6500,(.69,.016,1))]
def construct(main):
 m=bpy.data.materials.new('VFX / Core' if main else 'VFX / Outboard');m.use_nodes=True;m.cycles.emission_sampling="NONE"
 t=m.node_tree;t.nodes.clear()
 def node(name):
  a=t.nodes.new('ShaderNode'+name);return a
 def put(v,d):
  if isinstance(v,(int,float,list,tuple)):d.default_value=v
  else:t.links.new(v,d)
 def fn(op,x,y=0,z=None):
  a=node('Math');a.operation=op;put(x,a.inputs[0]);put(y,a.inputs[1])
  if z is not None:put(z,a.inputs[2])
  return a.outputs[0]
 mul=lambda x,y:fn('MULTIPLY',x,y)
 add=lambda x,y:fn('ADD',x,y)
 mad=lambda x,y,z:fn('MULTIPLY_ADD',x,y,z)
 sub=lambda x,y:fn('SUBTRACT',x,y)
 sq=lambda x:mul(x,x)
 def ramp(x,a,b):
  nd=node('MapRange');nd.interpolation_type='SMOOTHERSTEP';nd.clamp=True
  put(x,nd.inputs[0]);put(a,nd.inputs[1]);put(b,nd.inputs[2])
  return nd.outputs[0]
 def color(x,y,mix):
  a=node('VectorMath');a.operation='SUBTRACT';put(y[:3],a.inputs[0]);put(x,a.inputs[1])
  b=node('VectorMath');b.operation='SCALE';put(a.outputs[0],b.inputs[0]);put(mix,b.inputs['Scale'])
  c=node('VectorMath');c.operation='ADD';put(b.outputs[0],c.inputs[0]);put(x,c.inputs[1]);return c.outputs[0]
 def value(label,expression):
  a=node('Value');a.label=label
  d=a.outputs[0].driver_add('default_value').driver;d.type='SCRIPTED';d.expression=expression
  if 'spd' in expression:
   var=d.variables.new();var.name='spd';var.type='SINGLE_PROP';var.targets[0].id_type='SCENE';var.targets[0].id=s;var.targets[0].data_path='["speed_kmh"]'
  return a.outputs[0]
 speed=value('Speed  /  km/h','min(6500,max(0,spd))')
 clock=value('Gas advection','frame * 0.143')
 power=mul(speed,1/6500)
 ignite=ramp(speed,20,980)
 a=node('TexCoord');xyz=node('SeparateXYZ');put(a.outputs['Object'],xyz.inputs[0]);x,y,z=xyz.outputs[:3]
 L=mad(power,12.85 if main else 5.65,mad(ignite,2.8 if main else 1.38,1.57 if main else .47))
 # Core and shear layer move together. Coordinates are evaluated in each nozzle's local space.
 u=fn('DIVIDE',z,L)
 phase=mad(z,2.36 if main else 3.86,mad(power,-1.41,mul(clock,-.095)))
 wave=fn('COSINE',phase)
 def noise(scale,speed):
  vec=node('CombineXYZ')
  put(mul(x,scale),vec.inputs[0]);put(mul(y,scale),vec.inputs[1])
  put(mad(z,scale*.34,mul(clock,-speed)),vec.inputs[2])
  n=node('TexNoise');n.noise_dimensions='4D';put(vec.outputs[0],n.inputs[0]);put(mul(clock,.23),n.inputs['W'])
  n.inputs['Scale'].default_value=1;n.inputs['Detail'].default_value=2.3;n.inputs['Roughness'].default_value=.57
  return sub(n.outputs['Fac'],.5)
 turbulence=add(mul(noise(3.88,2.21),.78),mul(noise(9.12,3.96),.46))
 radius=fn('SQRT',add(sq(x),sq(y)))
 taper=sub(1,mul(.8,sq(u)))
 rim=mad(wave,mul(.202,sub(1,u)),1)
 size=mul(mul(taper,rim),.679 if main else .517)
 r=fn('DIVIDE',radius,fn('MAXIMUM',.032,size))
 q=mad(turbulence,mad(u,.78,.055),r)
 shell=sub(1,ramp(q,.49,1.19))
 cone=sub(1,ramp(u,.25,1.01))
 diamonds=sq(fn('MAXIMUM',0,sub(1,add(mul(1.14,r),mul(.61,fn('ABSOLUTE',add(wave,1)))))))
 core=mul(sub(1,ramp(q,.09,.69)),sub(1,ramp(u,.09,.71)))
 shock=mul(diamonds,sub(1,ramp(u,.36,.88)))
 fringe=fn('EXPONENT',mul(-1.34,sq(r)))
 powerlevel=mad(ignite,.78,mad(power,1.25,.12))
 fuel=mul(mad(turbulence,.67,1),mul(cone,powerlevel))
 strength=mul(mad(shell,.84,mad(fringe,.22,mad(core,1.85,mul(shock,10.8)))),fuel)
 grad=node('ValToRGB');c=grad.color_ramp;c.interpolation='EASE'
 for i,(v,rgb) in enumerate(COLORS):
  el=c.elements[i] if i<2 else c.elements.new(v/6500)
  el.position=v/6500;el.color=(*rgb,1)
 put(power,grad.inputs[0])
 shade=color(grad.outputs[0],(.79,.88,1.,1.),fn('MINIMUM',.965,mad(core,.19,mul(shock,1.53))))
 vol=node('VolumePrincipled');vol.inputs['Density'].default_value=0
 put(shade,vol.inputs['Emission Color']);put(strength,vol.inputs['Emission Strength'])
 out=node('OutputMaterial');put(vol.outputs[0],out.inputs['Volume'])
 layers={}
 def place(n):
  if n in layers:return layers[n]
  v=max([place(x.from_node)+1 for i in n.inputs for x in i.links] or [0]);layers[n]=v;return v
 place(out)
 for k in set(layers.values()):
  ns=[n for n,v in layers.items() if v==k]
  for i,n in enumerate(ns):n.location=((k-layers[out])*285,500*(.5*len(ns)-i))
 return m
def install():
 s['speed_kmh']=0.;s.id_properties_ui('speed_kmh').update(min=0.,max=6500.,description='Simulated indicated speed / km/h')
 for f in range(1,301):
  s['speed_kmh']=val(f,SPEED);s.keyframe_insert(data_path='["speed_kmh"]',frame=f)
 collection=bpy.data.collections.new('FX  /  SPEED   ·   0–6500 km/h');s.collection.children.link(collection)
 for main in (True,False):
  mat=construct(main);D=18.1 if main else 7.94;R=1.48 if main else 1.24
  for k,sign in [('l_',1),('r_',-1)]:
   mount=s.objects['gf290_'+k+('asi' if main else 'hane_02')]
   origin=(sign*.019,-.399,-1.60) if main else (sign*1.1017,.0157,-4.47)
   bpy.ops.mesh.primitive_cube_add(size=2)
   jet=bpy.context.object;jet.name='FX_'+k+('Main' if main else 'Wingtip')
   for v in jet.data.vertices:v.co=(v.co.x*R,v.co.y*R,(v.co.z+1)*D/2)
   for c in list(jet.users_collection):c.objects.unlink(jet)
   collection.objects.link(jet)
   jet.data.materials.append(mat);jet.parent=mount;jet.location=origin;jet.rotation_euler.x=math.pi;jet.display_type='WIRE'
   jet.visible_shadow=False;jet.visible_diffuse=False;jet.visible_glossy=False
   light=bpy.data.lights.new('BurnerLight_'+k+str(main),'POINT');light.shadow_soft_size=.56
   o=bpy.data.objects.new(light.name,light);collection.objects.link(o);o.parent=mount;o.location=Vector(origin)+Vector((0,0,-(2.1 if main else .36)))
   for f,sp in SPEED:
    rgb=tuple(val(sp,[(v,c[i]) for v,c in COLORS]) for i in range(3))
    light.color=rgb;light.energy=(12 if main else 5)+(sp/6500)*(205 if main else 64)
    for p in ('color','energy'):light.keyframe_insert(p,frame=f)
 s.frame_set(243)
 s.cycles.volume_step_rate=.76;s.cycles.volume_max_steps=230
 s.cycles.max_bounces=4
if __name__=='__main__':
 install()
 import studio
 studio.engine(8);studio.look(-118,17,(0,8.6,4.1),47.5,84)
 s.render.resolution_x=1280;s.render.resolution_y=720
 bpy.context.preferences.filepaths.save_version=0
 print("preparing",flush=True)
 loc=str(Path('fire.blend').resolve())
 bpy.ops.wm.save_as_mainfile(filepath=loc,compress=True)
 bpy.ops.wm.open_mainfile(filepath=loc,load_ui=False)
 s=bpy.context.scene
 for f in [248,197,132,86]:
  s.frame_set(f);s.render.filepath=str(Path('jet'+str(f)+'.png').resolve());bpy.ops.render.render(write_still=True)
