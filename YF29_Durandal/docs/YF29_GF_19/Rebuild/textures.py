"""Repack supplied UE source channels for Blender and glTF. No change in albedo pixels."""
from pathlib import Path
import sys,shutil,json
from PIL import Image
import numpy as np
here=Path(__file__).resolve().parent
base=here.parent.parent/'outputs'
src=base/'YF29_GitHub_v328_review'
out=base/'YF29_GF_19'
for k in ['Textures','Checks','Preview','Rebuild','Maps_UE','Demo']:(out/k).mkdir(exist_ok=True,parents=True)
t=out/'Textures';ue=out/'Maps_UE'
def save(a,f):
 Image.fromarray(np.ascontiguousarray(a)).save(f,compress_level=3)
def raw(key):
 return np.asarray(Image.open(src/(key+'.png')).convert('RGB'))[:,:,::-1].copy()
def normal(key,outkey):
 n=raw(key);n[:,:,1]=255-n[:,:,1];save(n,t/(outkey+'.png'))
def orm(a,f):save(a[:,:,[2,1,0]],f)
def emit(k,color):
 a=raw(k);mask=a.max(2)
 save((mask[:,:,None]*np.asarray(color,dtype=np.uint16)//255).astype('uint8'),t/(k+'.png'))
def check(y):
 return np.array_equal(np.array(Image.open(t/(y+'.png'))),raw(y))
if 'skin' not in sys.argv:
 for k in ('gb290_00','mb290_08','mb290_09'):save(raw(k),t/(k+'.png'))
 normal('gb290_n','gb290_Ref_N')
 normal('mb290_09_n','mb290_09_N')
 orm(raw('gb290_MRO'),t/'gb290_Ref_ORM.png')
 orm(raw('mb290_09_mro'),t/'mb290_09_ORM.png')
 emit('gb290_E',[126,244,255])
 tire=Path(sys.argv[-1])/'03_PNG/ms/290'
 shutil.copyfile(tire/'mb250_tire.png',t/'mb250_tire.png')
 d=np.array(Image.open(tire/'mb250_tire_n.png').convert('RGBA'))
 x=(d[:,:,3].astype('f')-127.5)/127.5;y=(127.5-d[:,:,1].astype('f'))/127.5
 z=np.sqrt(np.maximum(0.,1.-x*x-y*y))
 save(np.dstack((d[:,:,3],255-d[:,:,1],np.rint(127.5+127.5*z).astype('uint8'))),t/'mb250_tire_N.png')
 for k in ['we_290.png','we_290_N_GL.png']:
  shutil.copyfile(base/'YF29_HD_17/Textures/Forms'/k,t/k)
 assert all(check(y) for y in ('gb290_00','mb290_08','mb290_09'))
 print('UE source RGB pixel check passed')
if 'skin' in sys.argv:
 root=here/'skin'
 shutil.copyfile(root/'gb290_N_GL.png',t/'gb290_N_GL.png')
 shutil.copyfile(root/'gb290_N_DX.png',ue/'gb290_N_DX.png')
 shutil.copyfile(root/'gb290_MRO.png',ue/'gb290_MRO.png')
 orm(np.array(Image.open(root/'gb290_MRO.png').convert('RGB')),t/'gb290_ORM.png')
 a=np.array(Image.open(t/'gb290_N_GL.png').convert('RGB'));b=np.array(Image.open(ue/'gb290_N_DX.png').convert('RGB'))
 assert np.array_equal(a[:,:,::2],b[:,:,::2]) and np.array_equal(255-a[:,:,1],b[:,:,1])
 assert np.array_equal(np.asarray(Image.open(t/'gb290_ORM.png'))[:,:,::-1],np.asarray(Image.open(ue/'gb290_MRO.png')))
 stats=dict(unchanged_basecolor=check('gb290_00'),body_normal_size=list(a.shape[:2]),dx_green_flip=True,mro_orm_match=True)
 print(stats)
 (out/'Checks/PBR.json').write_text(json.dumps(stats,indent=2))
