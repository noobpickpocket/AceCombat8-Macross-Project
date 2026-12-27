"""Rasterise manually drawn paths as local material changes. Use native resolution UV masks."""
import sys,cv2,json,hashlib,shutil
import numpy as np
from pathlib import Path
sys.path.insert(0,str(Path('../hd15/vendor').resolve()))
import resvg_py
from draw import patches
root=Path('../../outputs');src=root/'YF29_FGB_28';out=root/'YF29_FGB_29'
for name in ['Textures','Maps_UE','Checks','Preview','SVG','Rebuild']: (out/name).mkdir(exist_ok=True,parents=True)
def tex(path):return cv2.imread(str(path),cv2.IMREAD_COLOR)[:,:,::-1].copy()
def write(path,m):
 assert cv2.imwrite(str(path),np.ascontiguousarray(m[:,:,::-1]),[cv2.IMWRITE_PNG_COMPRESSION,3])
def raster(p,c,s):
 svg=p.svg(c,s)
 (out/'SVG'/(p.name+'_'+c+'.svg')).write_text(svg,encoding='utf8')
 raw=resvg_py.svg_to_bytes(svg_string=svg,skip_system_fonts=True)
 return cv2.imdecode(np.frombuffer(raw,'u1'),-1)[:,:,[2,1,0,3]]
from draw import tiles
for folder in ['Textures','Maps_UE']:
 for f in (src/folder).glob('*.png'):shutil.copyfile(f,out/folder/f.name)
shutil.copyfile(src/'THREE-LICENSE.txt',out/'THREE-LICENSE.txt')
def detail(patches,tiles,k,prefix):
 parts=np.load('parts.npz')
 touched=np.zeros((1024*k,1024*k),'u1')
 regions={}
 def allocate(name):
  base=tex(out/'Textures'/('gb290_'+name+'.png'))
  m=np.empty((1024*k,1024*k,3),'u1')
  m[:]=dict(N_GL=[128,128,255],ORM=[255,74,21]).get(name,[36,42,50])
  for xx,yy,ww,hh,tx,ty in tiles:
   m[ty*k:(ty+hh)*k,tx*k:(tx+ww)*k]=cv2.resize(base[yy:yy+hh,xx:xx+ww],(ww*k,hh*k),interpolation=cv2.INTER_LINEAR)
  return m
 col=allocate('00');norm=allocate('N_GL');orm=allocate('ORM')
 for p,tile in zip(patches,tiles):
  xx,yy,_,_,tx,ty=tile
  x,y,w,h=p.rect
  s=8 if w*h<110000 else 4
  a=raster(p,'paint',s);m=raster(p,'surface',s)
  def down(q):return cv2.resize(q,(w*k,h*k),interpolation=cv2.INTER_AREA)
  def smooth(q,r):return cv2.GaussianBlur(q,(0,0),k*r)
  domain=np.zeros((h*k,w*k),'u1')
  for uv in parts[p.part+'_u']:
   if uv[:,0].max()<x-5 or uv[:,0].min()>x+w+5 or uv[:,1].max()<y-5 or uv[:,1].min()>y+h+5:continue
   cv2.fillConvexPoly(domain,np.int32(np.rint((uv-[x,y])*k*16-8)),1,shift=4)
  # Two texels of bleed for filtering into the unused gutter.
  domain=cv2.dilate(domain,np.ones((4*k+1,4*k+1),'u1'))
  px,py=tx*k,ty*k
  sel=np.s_[py:py+h*k,px:px+w*k]
  alpha=a[:,:,3].astype('f')/255
  frac=down(alpha)*domain
  def blend(dest,colors):
   cur=dest[sel]
   add=down(colors.astype('f')*alpha[:,:,None])*domain[:,:,None]
   cur[:]=np.rint(cur*(1-frac[:,:,None])+add).clip(0,255).astype('u1')
  blend(col,a[:,:,:3])
  if k>=2:
   # Keep ambient occlusion and replace only the material response of the edited pigment.
   blend(orm[:,:,1:],m[:,:,1:3])
  height=down((m[:,:,0].astype('f')-128)*alpha)*.043
  z=.62*smooth(height,.39)+.26*smooth(height,.86)+.12*smooth(height,1.85)
  dx=cv2.Scharr(z,5,1,0,scale=-k/32);dy=cv2.Scharr(z,5,0,1,scale=k/32)
  mag=np.hypot(dx,dy);gain=1.31/(1+(mag/1.08)**4)**.25
  grad=np.stack((dx*gain,dy*gain,np.ones_like(dx)),axis=2)
  old=norm[sel];n=old.astype('f')/127.5-1
  cover=np.maximum(frac,np.minimum(1,smooth(frac,.76)*1.9))*domain
  n=n*(1-cover[:,:,None])+grad*cover[:,:,None]
  n=n/np.linalg.norm(n,axis=2,keepdims=True)
  use=cover>.001
  changed=use&(mag>.049)
  new=np.rint(n*127.5+127.5).astype('u1')
  old[use]=new[use]
  assert np.all(old[use,2]>127)
  touched[sel][use]=1
  regions[p.name]=dict(part=p.part,pigment=int((frac>0).sum()),relief=int(changed.sum()),max_angle=round(float(np.rad2deg(np.arctan((mag*gain*use).max()))),2))
  print(p.name,regions[p.name],flush=True)

 # Linear resampling shortens tangent vectors. Restore unit length before encoding XY in either convention.
 for block in np.array_split(norm,16):
  raw=block.astype('f')-127.5
  mag=np.linalg.norm(raw,axis=2,keepdims=True)
  block[:]=np.rint(raw*(127.5/np.maximum(mag,1e-5))+127.5).clip(0,255).astype('u1')
 for suffix,m in [('00',col),('N_GL',norm),('ORM',orm)]:
  write(out/'Textures'/(prefix+'_'+suffix+'.png'),m)
  if suffix=='N_GL':
   m[:,:,1]=255-m[:,:,1];write(out/'Maps_UE'/(prefix+'_N_DX.png'),m)
 (out/'Checks'/(prefix+'.json')).write_text(json.dumps(regions,indent=2))
if __name__=='__main__':
 from draw import trim_patches,trim_tiles
 if 'trim' not in sys.argv:detail(patches,tiles,4,'Detail')
 detail(trim_patches,trim_tiles,2,'Trim')
