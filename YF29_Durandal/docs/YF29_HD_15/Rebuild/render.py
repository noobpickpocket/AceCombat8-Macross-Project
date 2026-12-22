import sys,bpy,math
from mathutils import Vector
from pathlib import Path
s=bpy.context.scene
s.render.engine='CYCLES'
p=bpy.context.preferences.addons['cycles'].preferences
p.compute_device_type='OPTIX'
p.refresh_devices()
for d in p.devices:d.use=(d.type=='OPTIX')
s.cycles.device='GPU'
s.cycles.samples=20
s.cycles.use_denoising=True
s.cycles.denoiser='OPTIX'
s.render.use_persistent_data=True
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=20
s.render.use_overwrite=True;s.render.use_border=False
folder=Path('../../outputs/YF29_HD_15/Preview').resolve();folder.mkdir(exist_ok=True,parents=True)
label=sys.argv[-1]
review=bpy.data.objects.new("Studio review",bpy.data.cameras.new("Review lens"))
s.collection.objects.link(review)
def shot(f,a,e,pt,width,title,w=1440,h=900):
 s.frame_set(f)
 cam=review;s.camera=cam
 az=math.radians(a);el=math.radians(e)
 dr=Vector((-math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
 cam.location=Vector(pt)+dr*70
 cam.rotation_euler=(-dr).to_track_quat('-Z','Y').to_euler()
 cam.data.type='ORTHO';cam.data.ortho_scale=width;cam.data.dof.use_dof=False
 s.render.resolution_x=w;s.render.resolution_y=h
 s.render.filepath=str(folder/(title+'_'+label+'.png'))
 bpy.ops.render.render(write_still=True)
if label in ['Old','HD','test']:
 shot(1,-149,17,(10,7.3,.25),7.0,'Nozzle',1280,820)
 shot(1,-45,23,(10,4.85,.2),10.85,'Pod',1280,820)
 shot(1,-41,24,(0,.4,.46),33,'Fighter',1800,1125)
if label in ['HD','others']:
 shot(190,-44,13,(0,0,13),44,'Gerwalk',1600,1200)
 shot(275,24,6,(-1,1.7,14.2),39,'Battroid',1500,1440)
 shot(86,53,15,(0,3,4.4),23,'Turret',1600,1000)