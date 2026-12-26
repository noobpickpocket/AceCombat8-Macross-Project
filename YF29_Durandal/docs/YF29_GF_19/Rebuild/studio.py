import math,bpy
from mathutils import Vector
s=bpy.context.scene
def look(a,e,pt,width,d=70,cam=None):
 cam=cam or s.camera
 az=math.radians(a);el=math.radians(e)
 direction=Vector((-math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
 cam.location=Vector(pt)+direction*d
 cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
 cam.data.type='PERSP';cam.data.lens=36*d/width;cam.data.dof.use_dof=False;cam.data.clip_end=400;cam.data.clip_start=.12
def engine(samples=12):
 s.render.engine='CYCLES'
 try:
  p=bpy.context.preferences.addons['cycles'].preferences
  p.compute_device_type='OPTIX';p.refresh_devices()
  if any(d.type=='OPTIX' for d in p.devices):
   for d in p.devices:d.use=(d.type=='OPTIX')
   s.cycles.device='GPU';s.cycles.denoiser='OPTIX'
 except Exception:pass
 s.cycles.samples=samples;s.cycles.use_denoising=True;s.cycles.max_bounces=4;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=2
 s.render.use_persistent_data=True;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.compression=12
 s.render.resolution_x=1728;s.render.resolution_y=972;s.render.use_overwrite=True;s.render.use_border=False
 s.view_settings.view_transform='AgX'
 s.view_settings.look='AgX - Medium High Contrast'
def setup():
 engine()
 world=s.world=bpy.data.worlds.new('Dusk / gradient');world.use_nodes=True
 t=world.node_tree;t.nodes.clear();add=t.nodes.new;link=t.links.new
 a=add('ShaderNodeTexCoord');sep=add('ShaderNodeSeparateXYZ');link(a.outputs['Window'],sep.inputs[0])
 r=add('ShaderNodeValToRGB');r.color_ramp.elements[0].color=(.004,.009,.02,1);r.color_ramp.elements[1].color=(.019,.038,.08,1);r.color_ramp.elements.new(.54).color=(.057,.096,.137,1)
 link(sep.outputs[1],r.inputs[0])
 mix=add('ShaderNodeMixRGB');mix.inputs[1].default_value=(.33,.435,.61,1)
 link(add('ShaderNodeLightPath').outputs[0],mix.inputs[0]);link(r.outputs[0],mix.inputs[2])
 bg=add('ShaderNodeBackground');link(mix.outputs[0],bg.inputs[0]);link(bg.outputs[0],add('ShaderNodeOutputWorld').inputs[0])
 def light(name,loc,p,w,h,col):
  d=bpy.data.lights.new(name,'AREA');d.energy=p;d.shape='RECTANGLE';d.size=w;d.size_y=h;d.color=col
  o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector((0,0,3.7))-o.location).to_track_quat('-Z','Y').to_euler()
 light('01  Overhead',(-4,-8,23),4250,19,6,(1,.94,.9))
 light('02  Port ribbon',(20,-4,12),3850,16,3,(.83,.92,1))
 light('03  Back rim',(-11,18,10),6600,13,4,(.73,.85,1))
 light('04  Soft return',(3,-18,-6),1600,14,7,(.86,.79,.74))
 light('05  Starboard rim',(-23,-6,6),3400,15,2,(1,.72,.55))
 cam=bpy.data.objects.new('YF-29 | Review',bpy.data.cameras.new('Review lens'))
 s.collection.objects.link(cam);s.camera=cam;look(-44,29,(0,.3,4),36)
