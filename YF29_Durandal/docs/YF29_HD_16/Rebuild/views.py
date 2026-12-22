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
s.cycles.samples=32
s.cycles.use_denoising=True
s.cycles.denoiser='OPTIX'
s.render.use_persistent_data=True
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=20
s.render.use_overwrite=True;s.render.use_border=False
folder=Path('../../outputs/YF29_HD_16/Preview').resolve();folder.mkdir(exist_ok=True,parents=True)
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
shot(1,-36,39,(4.99,7.99,.55),6.63,'Wing',1490,1060)
shot(1,-24,41,(5.34,9.82,.55),3.83,'Mark',1240,790)
shot(1,-138,62,(-4.97,6.08,.58),4.04,'Letters',1490,1060)
shot(1,-19,76,(0,0,.3),36,'Overhead',1480,1440)
shot(1,-41,24,(0,.4,.46),33,'Fighter',1920,1200)
shot(1,-89,16,(1,-6,0),22.3,'Nose',1440,650)
if label=='16':
 shot(190,-44,13,(0,0,13),44,'Gerwalk',1600,1200)
 shot(275,24,6,(-1,1.7,14.2),39,'Battroid',1500,1440)
 shot(86,53,15,(0,3,4.4),23,'Turret',1600,1000)