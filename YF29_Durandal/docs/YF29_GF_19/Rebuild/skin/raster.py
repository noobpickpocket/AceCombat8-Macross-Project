"""Survey the supplied fighter in fitted plan coordinates, for panel layout."""
import numpy as np
from pathlib import Path
from PIL import Image
def raster(a,w,h):
 depth=np.full((h,w),-1.e6,'f');ids=np.full((h,w),-1,np.int32)
 for i,t in enumerate(a):
  x,y=np.maximum(t[:,:2].min(0).astype(int),0);X,Y=np.minimum(t[:,:2].max(0).astype(int)+1,(w,h))
  if X<=x or Y<=y:continue
  b,c=t[1:]-t[0];d=b[0]*c[1]-c[0]*b[1]
  if abs(d)<1.e-6:continue
  sx=np.arange(x,X)[None,:]+.5-t[0,0];sy=np.arange(y,Y)[:,None]+.5-t[0,1]
  u=(sx*c[1]-sy*c[0])/d;v=(sy*b[0]-sx*b[1])/d
  z=t[0,2]+u*b[2]+v*c[2]
  active=(u>=0)&(v>=0)&(u+v<=1)&(z>depth[y:Y,x:X])
  depth[y:Y,x:X][active]=z[active]
  ids[y:Y,x:X][active]=i
 return depth,ids
