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
s.cycles.samples=22
s.cycles.use_denoising=True
s.cycles.denoiser='OPTIX'
s.render.use_persistent_data=True
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=20
s.render.use_overwrite=True;s.render.use_border=False
folder=Path('../../outputs/YF29_HD_17/Preview').resolve();folder.mkdir(exist_ok=True,parents=True)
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
if label=='17':
 shot(1,-41,24,(0,.4,.46),33,'Fighter',1800,1125)
 shot(190,-44,13,(0,0,13),44,'Gerwalk',1600,1200)
 shot(275,24,6,(-1,1.7,14.2),39,'Battroid',1460,1400)
shot(1,-24,41,(5.34,9.82,.55),3.83,'Mark',1240,790)
shot(1,-45,23,(10,4.85,.2),10.85,'Pod',1440,920)
shot(1,-112,21,(9.94,6.52,.48),5.3,'Collar',1400,920)
shot(1,-79,17,(1,-9,.17),9.48,'Nose',1400,880)
# Review-only isolation. No change to visibility is saved in the model.
for o in s.objects:
 if o.type=='MESH':
  o.animation_data_clear()
  o.hide_render=not (o.parent and o.parent.name.startswith('we_'))
shot(1,-84,17,(0,3.32,-2.26),20.35,'Gun',1552,572)
shot(1,-101,18,(0,5.9,-2.12),8.0,'GunDetail',1480,770)