"""Standalone ray marcher. Sky coordinates are heading 0 at the middle, horizon half-height."""
import numpy as np, math,sys,time
from numba import njit, prange, set_num_threads, get_num_threads
from math import sin,cos,exp,sqrt,pi,floor
set_num_threads(min(16,get_num_threads()))
rng=np.random.default_rng(43)
tile=rng.uniform(-1,1,(128,128,128)).astype('float32')
@njit(fastmath=True)
def noise(x,y,z):
 i=floor(x);j=floor(y);k=floor(z)
 u=x-i;v=y-j;w=z-k
 u=u*u*(3-2*u);v=v*v*(3-2*v);w=w*w*(3-2*w)
 x0=i&127;x1=(i+1)&127;y0=j&127;y1=(j+1)&127;z0=k&127;z1=(k+1)&127
 a=tile[z0,y0,x0]*(1-u)+tile[z0,y0,x1]*u
 b=tile[z0,y1,x0]*(1-u)+tile[z0,y1,x1]*u
 c=tile[z1,y0,x0]*(1-u)+tile[z1,y0,x1]*u
 d=tile[z1,y1,x0]*(1-u)+tile[z1,y1,x1]*u
 return (a*(1-v)+b*v)*(1-w)+(c*(1-v)+d*v)*w
@njit(fastmath=True)
def fb(x,y,z,n):
 a=1.;s=0.
 for i in range(n):
  s+=a*noise(x,y,z)
  x,y,z=1.67*x+1.19*y+12,1.67*y-1.19*x+2,2.05*z+3.14
  a*=.51
 return s
@njit(inline='always')
def sat(x):return max(0.,min(1.,x))
@njit(fastmath=True)
def height(x,y,n):
 X=x+.95*noise(.18*x,.21*y,12);Y=y+1.17*noise(.18*x,.21*y,16)
 chan=(abs(X-2.8*sin(Y*.23)-1.3)-4.3)*.34
 ridge=1.05-abs(noise(.155*X,.16*Y,3)+.39*noise(.4*Y,.42*X,14))
 cliff=fb(.072*X,.068*Y,10.,3)*1.6+min(.57,chan)-.19
 r=0.;a=.49;u=X*.39;v=Y*.3
 for i in range(n):
  r+=a*(.45-abs(noise(u,v,2.7)))
  u,v=1.75*u+1.08*v+21,1.75*v-1.08*u+6
  a*=.56
 return (cliff+.72*ridge+r)*.87
@njit(fastmath=True)
def dens(x,y,z,count):
 if z<1.32 or z>5.0:return -1.0
 base=noise(x*.18+12,y*.16+29,z*.35+7)
 env=.24+.69*base-abs(z-2.95)*.6
 if env<-.72:return env
 return env+.48*fb(x*.74,y*.77,z*.92,count)+.115*noise(x*7,y*7,z*9)-.17
@njit(fastmath=True)
def ray(dx,dy,dz,seed):
 sunA=-.56;E=.232
 sx=sin(sunA)*cos(E);sy=cos(sunA)*cos(E);sz=sin(E)
 mu=min(1.,sx*dx+sy*dy+sz*dz)
 el=max(.0,dz)
 haze=exp(-el*5.2)
 glow=exp(-8*(1-mu))
 glint=exp(-140*(1-mu))
 core=exp(-1600*(1-mu))
 hot=exp(-21000*(1-mu))
 R=.084+.62*haze+.45*glow+.49*glint+core+hot*4
 G=.21+.585*haze+.27*glow+.37*glint+core+hot*3
 B=.43+.47*haze+.04*glow+.21*glint+core+hot*2
 if dz>0.004:
  k=1./(dz+.035)
  X=k*dx;Y=k*dy
  cirrus=sat(.13+.43*fb(X*.93,Y*1.82,18,6)+.06*fb(X*6,Y*31,4,4))*sat(1.25*dz)
  R+=cirrus*(1.-R);G+=cirrus*(1.-G);B+=cirrus*(1.-B)
 # flight above a mountain strait
 H=3.72
 tmax=92.
 if dz<0.:
  seaT=-H/dz
  tmax=min(seaT,92.)
  t=0.23/(-dz)
  for j in range(420):
   z=H+dz*t
   if z<3.53:
    q=z-height(dx*t,dy*t,3)
    if q<.12:
     q=z-height(dx*t,dy*t,7)
     if q<.002:break
    t+=max(.004,q*.28)
   else:t+=max(.04,(z-3.19)*.27)
   if t>=tmax:break
  if j==419:t=tmax
  if tmax<91.99 or t<tmax:
   t=min(t,tmax);tmax=t;x=t*dx;y=t*dy;z=H+dz*t
   shadow=sat(.53-.68*fb(x*.2-1.6,y*.21+.38,1.34,4))
   vis=exp(-pow(t*.042,1.26))
   if z<.002:
    gl=exp(-38*(1-(dx*sx+dy*sy-dz*sz)))*(.68+.32*fb(x*7,y*33,17,3))
    shore=exp(min(0.,height(x,y,6)*5.))
    n=fb(x*4,y*14,6,4)*.009+fb(x*.35,y*.48,16,3)*.03
    r=.042+gl*.94+n+.065*shore
    g=.214+.16*shadow+.21*shore+gl*.84+n
    b=.334+.18*shadow+.12*shore+gl*.68+n
   else:
    e=.004+.00036*t
    h=height(x,y,7)
    nx=(h-height(x+e,y,7))/e;ny=(h-height(x,y+e,7))/e
    nz=1./sqrt(1+nx*nx+ny*ny)
    dif=sat((nx*sx+ny*sy+sz)*nz)*(.24+.76*shadow)
    snow=sat((z-1.18)*1.5+nz*.65+fb(x*3,y*3,3,3)*.25)
    edge=exp(-z*46.)
    l=.27+dif
    r=l*(.18+.26*(1-nz)+snow*.54)+edge*.36
    g=l*(.28+.19*(1-nz)+snow*.54)+edge*.35+.026
    b=l*(.30+.21*(1-nz)+snow*.45)+edge*.32+.064
   R=R+(r-R)*vis;G=G+(g-G)*vis;B=B+(b-B)*vis
 # broken layers of clouds, integrated optical depth with directional self-shadow
 t=1.6+seed*.065
 if dz<-.01:t=max(t,(H-4.95)/(-dz))
 T=1.;cr=0.;cg=0.;cb=0.
 for i in range(420):
  if t>=min(61.,tmax) or T<.008:break
  x=t*dx;y=t*dy;z=H+dz*t
  if z>5. or z<1.32:break
  v=dens(x,y,z,6)
  if v<.0:t+=max(.045+t*.005,-.43*v);continue
  dt=.015+t*.0034
  shadow=0.
  for d,w in [(.085,.35),(.23,.51),(.52,.66),(1.1,.84),(1.95,1.23)]:
   shadow+=w*max(0.,dens(x+d*sx,y+d*sy,z+d*sz,4))
  sun=exp(-shadow*3.3)
  amb=sat((z-1.32)/2.65)
  rim=glow*.25+glint*.58
  r=.36+.36*amb+sun*(.50+rim)
  g=.47+.30*amb+sun*(.42+rim*.83)
  b=.63+.22*amb+sun*(.28+rim*.56)
  f=exp(-t*.025)
  a=1-exp(-dt*v*14)
  cr+=T*a*(f*r+(1-f)*(.77+.23*glow))
  cg+=T*a*(f*g+(1-f)*(.85+.14*glow))
  cb+=T*a*(f*b+(1-f)*.95)
  T*=1.-a
  t+=dt
 return (cr+R*T,cg+G*T,cb+B*T)
@njit(parallel=True,fastmath=True)
def render(width):
 out=np.empty((width//2,width,3),dtype=np.uint8)
 for y in prange(width//2):
  el=pi*.5-(y+.5)*2*pi/width
  for x in range(width):
   az=(x+.5)*2*pi/width-pi
   seed=((x*15731+y*789221)*(x*13+y*213+3)%17137)/17137.
   rgb=ray(sin(az)*cos(el),cos(az)*cos(el),sin(el),seed)
   for c in range(3):
    val=rgb[c]
    if val>.86:val=.86+.14*(1-exp(-7*(val-.86)))
    out[y,x,c]=int(255*sat((val-.47)*1.085+.45+.003*(seed-.5)))
 return out
if __name__=='__main__':
 t=time.time();w=int(sys.argv[1]);img=render(w)
 img.tofile('sky%d.rgb'%w);print(time.time()-t)
