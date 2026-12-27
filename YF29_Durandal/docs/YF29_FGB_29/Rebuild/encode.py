import bpy
from pathlib import Path
root=Path(__file__).resolve().parent
s=bpy.context.scene
s.render.resolution_x=1440;s.render.resolution_y=976;s.render.resolution_percentage=100
s.view_settings.view_transform='Standard';s.render.fps=24;s.frame_start=1;s.frame_end=675
s.render.image_settings.media_type='VIDEO';s.render.image_settings.file_format='FFMPEG'
s.render.ffmpeg.format='MPEG4';s.render.ffmpeg.codec='H264';s.render.ffmpeg.constant_rate_factor='PERC_LOSSLESS'
s.render.ffmpeg.ffmpeg_preset='GOOD';s.render.ffmpeg.audio_codec='NONE'
s.render.filepath=str((root/'../../outputs/YF29_FGB_29/Demo/YF29_29.mp4').resolve());s.render.use_file_extension=False
seq=s.sequence_editor_create()
fonts=[bpy.data.fonts.load('C:/Windows/Fonts/'+f) for f in ('consola.ttf','consolab.ttf','seguisb.ttf')]
def label(text,ch,x,y,size,rgb,start,end,font=1,align='LEFT'):
 a=seq.strips.new_effect(text,type='TEXT',channel=ch,frame_start=start,length=end-start)
 a.blend_type='ALPHA_OVER';a.text=text;a.font=fonts[font];a.font_size=size
 a.anchor_x=align;a.location=(x,y);a.color=(*rgb,1);a.use_shadow=False
white=(.91,.95,.99);dim=(.55,.68,.77);red=(1.,.39,.34)
import json
frames=json.loads((root/'movie.json').read_text())
cuts=[(1,31,'F    /    FIGHTER'),(32,102,'F  >  G    /    DEPLOY'),(103,150,'G    /    GERWALK'),(151,209,'G  >  B    /    FOLD'),(210,264,'B    /    BATTROID'),
(265,337,'F    /    TWIN CANNON'),(338,434,'G    /    BANK'),(435,507,'G    /    LEG BAYS'),(508,604,'B    /    TRACK'),(605,677,'B    /    LEG BAYS'),(678,750,'B    /    HEAD TURN'),(751,823,'F    /    WING SWEEP'),(824,896,'B    /    ANKLE')]
files=[];titles=[]
for start,end,caption in cuts:
 group=[i for i in frames if start<=i<=end]
 if start in (265,435,605,751,824):
  group+=([end]*12+group[-3::-2]+[start]*4)
 titles.append((len(files)+1,len(files)+1+len(group),caption))
 files.extend(root/'finalmovie'/f'{i:04d}.png' for i in group)
n=len(files);s.frame_end=n
assert all(f.is_file() for f in files)
bg=seq.strips.new_effect('Backdrop',type='COLOR',channel=1,frame_start=1,length=n);bg.color=(.036,.067,.103)
a=seq.strips.new_image('TRANSFORM',str(files[0]),channel=2,frame_start=1)
for f in files[1:]:a.elements.append(f.name)
a.frame_final_duration=n;a.blend_type='ALPHA_OVER';a.transform.offset_y=38
label('YF-29',3,.027,.038,31,white,1,n+1,2)
label('DURANDAL',4,.108,.037,21,dim,1,n+1)
for idx,(start,end,text) in enumerate(titles):
 label(text,5,.5,.038,25,(.54,.92,.89),start,end,1,'CENTER')
 label('V29    /    %02d  OF  13'%(idx+1),6,.972,.037,20,dim,start,end,0,'RIGHT')
(root/'../../outputs/YF29_FGB_29/Checks/sequence.json').write_text(json.dumps(dict(frames=n,fps=24,cuts=titles),indent=1))
bpy.ops.render.render(animation=True)
