import bpy,sys
from pathlib import Path
root=Path(__file__).resolve().parent;sys.path.insert(0,str(root))
from controls import SPEED,val
from fire import COLORS
s=bpy.context.scene
s.render.resolution_x=1280;s.render.resolution_y=720;s.render.resolution_percentage=100
s.view_settings.view_transform='Standard';s.render.fps=24;s.frame_start=1;s.frame_end=300
s.render.image_settings.media_type='VIDEO';s.render.image_settings.file_format='FFMPEG'
s.render.ffmpeg.format='MPEG4';s.render.ffmpeg.codec='H264';s.render.ffmpeg.constant_rate_factor='PERC_LOSSLESS'
s.render.ffmpeg.ffmpeg_preset='GOOD';s.render.ffmpeg.audio_codec='NONE'
s.render.filepath=str((root/'../../outputs/YF29_GF_19/Demo/YF29_Flight_19.mp4').resolve());s.render.use_file_extension=False
seq=s.sequence_editor_create();images=sorted((root/'frames').glob('*.png'))
assert len(images)==300 and all(im.name==f'{i:04d}.png' for i,im in enumerate(images,1))
strip=seq.strips.new_image('YF-29',str(images[0]),channel=1,frame_start=1)
for f in images[1:]:strip.elements.append(f.name)
strip.frame_final_duration=300
fonts=[bpy.data.fonts.load('C:/Windows/Fonts/'+f) for f in ('consola.ttf','consolab.ttf','seguisb.ttf')]
def label(text,ch,x,y,size,rgb,start=1,end=301,font=1,align='LEFT'):
 a=seq.strips.new_effect(text,type='TEXT',channel=ch,frame_start=start,length=end-start)
 a.blend_type='ALPHA_OVER';a.font=fonts[font];a.text=text;a.font_size=size
 a.anchor_x=align;a.location=(x,y);a.color=(*rgb,1);a.use_shadow=True
white=(.92,.97,1);dim=(.65,.76,.83);red=(1.,.36,.32)
label('YF-29',2,.032,.938,30,white,1,301,2)
label('/',3,.106,.933,23,red)
label('SIM',5,.829,.932,16,dim)
label('KM/H',6,.935,.932,16,dim)
for f,e,txt in [(1,37,'CANOPY'),(37,97,'GEAR RETRACTION'),(97,147,'THRUST VECTOR'),(147,193,'AFTERBURNER'),(193,241,'TWIN CANNON'),(241,256,'MAX POWER'),(256,301,'DECELERATION')]:
 label(txt,4,.126,.933,19,dim,f,e)
for f in range(1,301):
 sp=round(val(f,SPEED));rgb=tuple(.41+.59*val(sp,[(v,c[i]) for v,c in COLORS])**.45 for i in range(3))
 label(str(sp),7,.926,.935,30,rgb,f,f+1,1,'RIGHT')
bpy.ops.render.render(animation=True)
