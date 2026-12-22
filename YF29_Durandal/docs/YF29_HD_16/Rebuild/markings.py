"""Editable, geometric paint for the wing and tail markings."""
import numpy as np
from pathlib import Path
def program_letter(c):
    # 10 x 14 unit glyphs. Individual paths leave real transparent counters.
    return {
      'S':'M10 0H2L0 2V4.85L2.45 6.42H8.1L3.82 3.37V3H10Z M0 14H8L10 12V9.12L7.55 7.58H1.9L6.18 10.63V11H0Z',
      'M':'M0 6.42V0H3.68L5 3.72L6.32 0H10V6.42H6.96V5.54L6.56 6.42H3.44L3.04 5.54V6.42Z M0 7.58H3.04V14H0Z M3.85 7.58H6.15V12.82H3.85Z M6.96 7.58H10V14H6.96Z',
      '0':'M0 6.42V3.2Q0 0 3.2 0H6.8Q10 0 10 3.2V6.42H6.48V3.8Q6.48 3 5.65 3H4.35Q3.52 3 3.52 3.8V6.42Z M0 7.58V10.8Q0 14 3.2 14H6.8Q10 14 10 10.8V7.58H6.48V10.2Q6.48 11 5.65 11H4.35Q3.52 11 3.52 10.2V7.58Z',
      '7':'M0 0H10V3.15L8.92 6.42H5.1L6.26 3H3.1V4.69H0Z M4.69 7.58H8.51L6.2 14H2.38Z'
    }[c]
def code(word):
    return ''.join(f'<path transform="translate({i*11.68} 0)" d="{program_letter(c)}"/>'for i,c in enumerate(word))
def stencil(sheet):
    if sheet=='06':
        # The original wing text reads from the tip towards the root.
        trans='translate(114.85 218.85) rotate(206.5) scale(.981 .94) skewX(-11)'
        groups=[('SMS',-35.15),('007',2.0)]
    if sheet=='05':
        trans='translate(134.8 65) rotate(-5.03) scale(2.19 2.185) skewX(-12.6)'
        groups=[('SMS',-35.55),('007',2.15)]
    if sheet=='07':
        trans='translate(127.5 61.4) scale(2.18 3.57) skewX(-6)'
        groups=[('007',-41.7),('SMS',8.2)]
    ink='#fafafa' if sheet=='06' else '#07080c'
    return f'<g id="flight-code" fill="{ink}" transform="{trans}">'+''.join(f'<g id="group-{k}" transform="translate({x} -7)">{code(k)}</g>'for k,x in groups)+'</g>'
def badge(sheet):
    # Regular hexagonal tiling with one shared outer outline.
    if sheet=='03':
        outer='M166.8 30L180 37.62L193.2 30L206.4 37.62V52.86L193.2 60.48V75.72L180 83.34L166.8 75.72V60.48L153.6 52.86V37.62Z'
        stripe='M-10.55 -6.03L0 -12.12L3.6 -10.04L-10.55 -1.83Z M-10.55 .66L7.04 -8.1L10.55 -6.03V-1.64L-7.02 8.1L-10.55 6.03Z M-3.62 10.03L10.55 1.83V6.03L0 12.12Z'
        inner=''.join(f'<path transform="translate({x} 45.24)" d="{stripe}"/>'for x in [166.8,193.2])
        inner+='<path d="M169.45 62.08L180 55.99L183.42 57.96L173.4 63.76V76.51L169.45 74.22Z M176.22 65.48L186.15 59.74L190.55 62.08L186.94 64.15L186 63.66L182.1 65.91V78.99L180 80.2L177.88 78.99V66.42Z M186.6 67.44L190.55 65.16V74.22L186.6 76.51Z"/>'
    else:
        # Handed emblem on the opposite wing.
        outer='M122.85 184.7H135.02L141.105 195.24H153.275L159.36 205.78L153.275 216.32H141.105L135.02 226.86H122.85L116.765 216.32L122.85 205.78L116.765 195.24Z'
        stripe='M-9.52 0L-4.76 -8.25H-1.24L-7.76 3.04Z M-6.08 5.92L2.24 -8.25H4.76L6.08 -5.92L-2.24 8.25H-4.76Z M1.24 8.25L7.76 -3.04L9.52 0L4.76 8.25Z'
        inner=''.join(f'<path transform="translate({x} {y})" d="{stripe}"/>'for x,y in [(128.935,216.32),(147.19,205.78)])
        inner+='<path d="M119.41 195.24L121.17 192.2L125.52 199.74L123.76 202.79Z M123.64 187.97L124.18 186.99H126.89L132.44 196.61L128.49 203.49H124.97L128.92 196.61Z M130.43 186.99H133.69L138.46 195.24L133.69 203.49H130.19L134.94 195.24Z"/>'
    return f'<g id="squadron"><path fill="#111320" stroke="#111320" stroke-width=".36" stroke-linejoin="round" d="{outer}"/><g fill="#ffcf12">{inner}</g></g>'

def clip(poly,tri):
    """Clip a convex paint polygon against one actual wing triangle."""
    tri=np.asarray(tri)
    sign=np.sign(np.linalg.det(tri[1:]-tri[:1]))
    for r,s in zip(tri,np.roll(tri,-1,axis=0)):
        if not len(poly):return []
        a=np.array(poly);b=np.roll(a,-1,axis=0)
        side=sign*np.array([r[1]-s[1],s[0]-r[0]])
        l=(a-r)@side;h=(b-r)@side
        poly=[]
        for p,q,u,v in zip(a,b,l,h):
            if u>=0:poly.append(p)
            if (u>=0)!=(v>=0):poly.append(p+(q-p)*(u/(u-v)))
    return poly

def straight_mark():
    # Keep the stem and all three bars straight in aircraft coordinates.
    # The triangles here have different UV derivatives. Intersect each stroke in
    # the wing plane and send the cut points back through the local UV transform.
    data=np.load('source.npz'); t=data['p'][:,:,:2];uv=data['uv']*512
    sel=(data['m']==0)&(t[:,:,0].mean(1)>0)&(uv[:,:,0].mean(1)>39)&(uv[:,:,0].mean(1)<164)&(uv[:,:,1].mean(1)>429)&(uv[:,:,1].mean(1)<496)
    pairs=[]
    for a,b in zip(t[sel],uv[sel]):
        if abs(np.linalg.det(a[1:]-a[0]))<1e-5:continue
        pairs.append((a,np.linalg.solve(np.c_[a,np.ones(3)],b)))
    shapes=[]
    def polygon(name,pts):
        sub=[]
        for a,x in pairs:
            region=clip(pts,a)
            if len(region)<3:continue
            pix=np.c_[region,np.ones(len(region))]@x
            if np.linalg.det(x[:2])<0:pix=pix[::-1]
            sub.append('M'+' '.join(f'{u:.4f},{v:.4f}' for u,v in pix)+'Z')
        assert sub,name
        shapes.append(f'<path id="{name}" d="{"".join(sub)}"/>')
    def bar(label,a,b,w,end=None):
        a,b=np.array(a),np.array(b)
        n=(b-a)/np.linalg.norm(b-a);n=np.array([-n[1],n[0]])*.5
        end=w if end is None else end
        polygon(label,[a+w*n,b+end*n,b-end*n,a-w*n])
    orig=np.array([5.635,10.455]);end=np.array([4.533,9.302])
    axis=(end-orig)/np.linalg.norm(end-orig)
    bars=np.array([.543,-.858]);bars/=np.linalg.norm(bars)
    # Mitre the outer corner instead of overlapping two square stroke caps.
    na=np.array([-axis[1],axis[0]]);nb=np.array([-bars[1],bars[0]])
    def joint(s):
        a=orig+na*(s*.0465)
        e=end+na*(s*.0335)
        b=orig-nb*(s*.0885)
        k=np.linalg.solve(np.column_stack((e-a,-bars)),b-a)[0]
        return a+(e-a)*k
    edge=orig+1.042*bars
    polygon('stem',[joint(-1),end-na*.0335,end+na*.0335,joint(1)])
    polygon('slat0',[joint(-1),edge+nb*.0885,edge-nb*.0885,joint(1)])
    for n,(off,length,width) in enumerate([(.362,.785,.122),(.68,.692,.122)],1):
        q=orig+axis*off
        bar('slat'+str(n),q-.018*bars,q+length*bars,width)
    polygon('tip',[[6.116,9.475],[6.262,9.483],[6.208,8.964]])
    bar('pair-A',[3.88,7.153],[3.88,6.345],.11)
    bar('pair-B',[3.668,7.392],[3.668,6.345],.11)
    return '<g id="wing-ink" fill="#0b0d14">' + ''.join(shapes) + '</g>'