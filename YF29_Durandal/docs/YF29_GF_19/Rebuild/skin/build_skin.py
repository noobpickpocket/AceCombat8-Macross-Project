"""Project original top/bottom SVG skin relief onto the supplied fighter's shared UV atlas."""
import sys, io, json, shutil
from pathlib import Path
import cv2, numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'hd15/vendor'))
import resvg_py
from design import art,S,W,H
from raster import raster
import argparse,hashlib
out=Path(__file__).resolve().parent
ap=argparse.ArgumentParser(description='Reproject the airframe relief and merge with the supplied UE BGRA texture set.')
ap.add_argument('--mesh',type=Path,default=out.parent/'source.npz')
ap.add_argument('--source',type=Path,default=out.parents[2]/'outputs/YF29_GitHub_v328_review')
opt=ap.parse_args()
def read_map(suffix):
 img=cv2.imread(str(opt.source/('gb290_'+suffix+'.png')))
 # cv2 converts physical BGR storage into logical RGB for these source files.
 assert img is not None and img.shape==(4096,4096,3)
 return img
def write_map(suffix,a):
 saved=cv2.imwrite(str(out/('gb290_'+suffix+'.png')),cv2.cvtColor(a,cv2.COLOR_RGB2BGR),[cv2.IMWRITE_PNG_COMPRESSION,3])
 if not saved:raise IOError(suffix)
data=np.load(opt.mesh)
select=data['m']==0
v=data['p'][select]
uv=data['uv'][select]
N=4096
edge=v[:,1:]-v[:,:1]
n=np.cross(edge[:,0],edge[:,1]);n/=np.maximum(1.e-11,np.linalg.norm(n,axis=1)[:,None])
p=v.mean(1)
duv=uv[:,1:]-uv[:,:1]
valid=(abs(np.linalg.det(duv))>1e-12)&(abs(n[:,2])>.115)
# Prefer the broadest exterior surface on mirrored UV islands. Only consider visible surfaces.
rank=(abs(n[:,2])+.03*(p[:,0]>=0)+.004*abs(p[:,2]))
rank[~valid]=-2.e6
_,ids=raster(np.concatenate((uv*N,np.broadcast_to(rank[:,None,None],(*uv.shape[:2],1))),axis=2),N,N)
del _
duv[~valid]=np.eye(2)
dvec=np.linalg.inv(duv)@edge
def unit(a):return a/np.maximum(1.e-12,np.linalg.norm(a,axis=1)[:,None])
t=unit(dvec[:,0]);b=unit(-dvec[:,1]+t*(t*dvec[:,1]).sum(1)[:,None])
K=100
delta=np.zeros((N,N,2),np.float32)
height=np.full((N,N),128,'uint8')
stats={}
for side,name in ((1,'Dorsal'),(-1,'Ventral')):
 svg=art(side>0)
 (out/(name+'.svg')).write_text(svg,encoding='utf8')
 field=np.array(Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=svg,skip_system_fonts=True))).convert('L'),dtype='f')
 assert field.shape==(H,W) and field.min()<60
 def blur(s):return cv2.GaussianBlur(field,(0,0),s)
 h=.77*blur(1.39)+.23*blur(3.42)
 scale=S*.015/(32*128)
 gx=cv2.Scharr(h,cv2.CV_32F,0,1,scale=scale)
 gy=cv2.Scharr(h,cv2.CV_32F,1,0,scale=scale)
 proj=np.stack([(v[:,:,1]+18)*K,v[:,:,0]*K,side*v[:,:,2]],2)
 depth,_=raster(proj[side*n[:,2]>.075],36*K,14*K)
 del _
 count=0
 for y0 in range(0,N,80):
  sub=ids[y0:y0+80]
  yi,xi=np.where((sub>=0)&(n[sub,2]*side>0))
  if not len(xi):continue
  yi+=y0
  i=ids[yi,xi]
  offset=(np.stack([xi,yi],1)+.5)/N-uv[i,0]
  xyz=v[i,0]+np.einsum('ni,nij->nj',offset,dvec[i])
  X,Y,Z=xyz.T
  front=depth[np.clip((abs(X)*K).astype('i'),0,K*14-1),np.clip(((Y+18)*K).astype('i'),0,K*36-1)]
  ok=(side*Z>=front-.13)&(front>-1e4)
  i,xi,yi,X,Y=i[ok],xi[ok],yi[ok],X[ok],Y[ok]
  if not len(i):continue
  xp=(abs(X)*S-.5).astype('f');yp=((Y+18)*S-.5).astype('f')
  def read(a):
   x=np.clip(xp.astype('i'),0,H-2);y=np.clip(yp.astype('i'),0,W-2)
   dx=np.clip(xp-x,0,1);dy=np.clip(yp-y,0,1)
   return (a[x,y]*(1-dy)+a[x,y+1]*dy)*(1-dx)+(a[x+1,y]*(1-dy)+a[x+1,y+1]*dy)*dx
  strength=np.clip((abs(n[i,2])-.12)/.39,0,1)
  u=read(gx)*np.sign(X)*strength;w=read(gy)*strength
  delta[yi,xi,0]=-t[i,0]*u-t[i,1]*w
  delta[yi,xi,1]=-b[i,0]*u-b[i,1]*w
  height[yi,xi]=np.rint(read(h)).astype('uint8')
  count+=int((np.abs(u)+np.abs(w)>.024).sum())
 stats[name]=count
 print(name,count,flush=True)
 assert count>10000
 del field,h,gx,gy,depth
# Short padding outside UV borders. Keep the large painted insignia untouched.
pad=ids<0
del ids
for j in (0,1):
 a=delta[:,:,j].copy()
 hi=cv2.dilate(a,np.ones((3,3),'uint8'));lo=cv2.erode(a,np.ones((3,3),'uint8'))
 a[pad]=np.where(abs(hi[pad])>abs(lo[pad]),hi[pad],lo[pad])
 delta[:,:,j]=cv2.GaussianBlur(a,(0,0),.49)
del a,hi,lo
old=read_map('n')
assert old[0,0,2]>195
mro=read_map('MRO')
col=read_map('00')
# Hard masks for paint codes, wing logo, triangular stencils, wing leading bands and lights.
protected=np.zeros((N,N),np.uint8)
for l,t0,r,b0 in [(167,870,224,943),(395,754,503,890),(546,748,663,867),(853,800,896,825),(738,823,762,850),(812,785,843,809),(283,858,331,880),(181,576,205,713),(255,953,286,979),(317,914,469,1012)]:
 protected[4*t0:4*b0,4*l:4*r]=1
R,G,B=cv2.split(col)
protected[(B>R)&(B>G)&(B>95)&(G<110)]=1
protected[(R>115)&(G>72)&(B<51)]=1
protected[(B>122)&(G<80)]=1
protected[read_map('E').max(2)>0]=1
protected=cv2.dilate(protected,np.ones((9,9),'u1'))
del R,G,B
# Fade the additional relief back at the edges of pre-existing normals.
edge=cv2.absdiff(old,(128,128,255,0))
peaks=cv2.max(edge[:,:,0],edge[:,:,1])
guard=cv2.dilate((peaks>3).astype('u1'),np.ones((7,7),'u1'))
guard|=protected
weight=1-cv2.GaussianBlur(guard.astype('f'),(0,0),2.1)
weight[guard>0]=0
delta*=weight[:,:,None]
height=np.rint(128+(height.astype('f')-128)*weight).astype('u1')
cv2.imwrite(str(out/'Projected_panels.png'),height)
del edge,guard,weight
res=old.copy()
res[:,:,1]=255-res[:,:,1]
err=0.
for y0 in range(0,N,160):
 a=res[y0:y0+160];g=delta[y0:y0+160]
 ok=np.abs(g).sum(2)>.002
 pts=a[ok].astype('f')-127.5
 slope=pts[:,:2]/np.maximum(1,pts[:,2:])+g[ok]
 slope/=np.maximum(1,np.linalg.norm(slope,axis=1)[:,None]/.91)
 normals=unit(np.column_stack((slope,np.ones(len(slope),dtype='f'))))
 a[ok]=np.rint(127.5+127.5*normals).astype('uint8')
 if len(pts):err=max(err,float(np.abs(np.linalg.norm(a[ok].astype('f')/127.5-1,axis=1)-1).max()))
write_map('N_GL',res)
res[:,:,1]=255-res[:,:,1]
write_map('N_DX',res)
changed=np.any(old!=res,axis=2)
assert not changed[protected>0].any() and err<.0075 and not changed[peaks>3].any()
stats.update(changed_normals=int(changed.sum()),max_modified_normal_length_error=err,protected_pixels=int(protected.sum()))
print(stats,flush=True)
del old,res,changed,delta
# Panel clearcoat, metal, and dark internal components each have their own finish.
# Surface bands split by source roughness and metalness maintain all existing material boundaries.
rng=np.random.default_rng(29019)
def noise(sx,sy):
 return cv2.resize(rng.standard_normal((N//sy,N//sx),dtype='f'),(N,N),interpolation=cv2.INTER_CUBIC)
variation=noise(90,90)*2.8+noise(24,24)*1.65+noise(5,5)*1.28+noise(2,2)*.94
brushed=noise(18,2)
finish=mro.copy()
# Fade roughness outwards from protected markings to avoid rectangular highlights.
blend=np.clip(cv2.distanceTransform(1-protected,cv2.DIST_L2,3)/58,0,1)
blend=blend*blend*(3-2*blend)
for y0 in range(0,N,160):
 s=np.s_[y0:y0+160]
 metal,rough,ao=[a.astype('f') for a in cv2.split(mro[s])]
 paint=np.clip((95-rough)/43,0,1)*np.clip((78-metal)/50,0,1)
 alloy=np.clip((metal-42)/90,0,1)
 red=np.clip((col[s][:,:,0].astype('f')-col[s][:,:,1]-17)/58,0,1)
 groove=np.clip((128-height[s].astype('f'))/78,0,1)
 lip=np.clip((height[s].astype('f')-128)/17,0,1)
 old_groove=np.clip(peaks[s].astype('f')/44,0,1)
 coat=variation[s]*(.61+.4*paint+.55*alloy)
 # Keep paint predominantly dielectric. Emphasize exposed alloy and recessed couplings.
 metal+=alloy*29+paint*(8-3*red)+groove*26+lip*6
 rough+=coat+paint*(27-6*red)+alloy*(5+brushed[s]*3.5)+groove*19-lip*6+old_groove*7
 ao*=1-.123*groove-.029*old_groove
 f=np.clip(np.rint(np.stack((metal,rough,ao),2)),0,255).astype('u1')
 finish[s]=np.rint(mro[s]+blend[s][:,:,None]*(f.astype("f")-mro[s])).astype("u1")
write_map('MRO',finish)
assert np.array_equal(finish[protected>0],mro[protected>0])
stats['MRO_changed_pixels']=int(np.any(finish!=mro,axis=2).sum())
stats['mean_MRO_before']=mro.mean((0,1)).round(3).tolist()
stats['mean_MRO_after']=finish.mean((0,1)).round(3).tolist()
stats['wing_logo_preserved']=True
stats['source_seam_normals_preserved']=True
stats['BRDF_channels']=['metallic','roughness','occlusion']
stats['resolution']=[N,N]
stats['source_SHA256']={k:hashlib.sha256((opt.source/('gb290_'+k+'.png')).read_bytes()).hexdigest() for k in ['00','n','MRO','E']}
stats['mesh_SHA256']=hashlib.sha256(opt.mesh.read_bytes()).hexdigest()
stats['output_SHA256']={k:hashlib.sha256((out/('gb290_'+k+'.png')).read_bytes()).hexdigest() for k in ['N_GL','N_DX','MRO']}
dx=cv2.imread(str(out/'gb290_N_DX.png'))
gl=cv2.imread(str(out/'gb290_N_GL.png'))
gl[:,:,1]=255-gl[:,:,1]
assert np.array_equal(dx,gl) and np.array_equal(cv2.imread(str(out/'gb290_MRO.png'))[:,:,::-1],finish)
stats['DX_GL_green_flip_verified']=True
print(stats,flush=True)
(out/'skin_report.json').write_text(json.dumps(stats,indent=2),'utf8')
