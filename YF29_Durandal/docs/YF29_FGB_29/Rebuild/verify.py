"""Numerical checks for the red release. Run in CPython after export and viewer tests."""
from pathlib import Path
import cv2,numpy as np,json,hashlib,sys,struct,base64
dest=Path('../../outputs/YF29_FGB_29')
ck=dest/'Checks'
def read(k):return json.loads((ck/(k+'.json')).read_text())
a=np.load('../hd28/motion.npz')
b=np.load('motion.npz')
names=b['names'].tolist()
assert names==a['names'].tolist()
m=b['matrices'];assert np.isfinite(m).all() and m.shape==(896,428,4,4)
err=float(abs(a['matrices']-m[:264]).max());assert err<1e-5
det=np.linalg.det(m[:,:,:3,:3]);assert det.min()>.01
def obj(k):return m[:,names.index(k)]
def rel(p,k):return np.linalg.inv(obj(p))@obj(k)
def amplitude(a):return float(abs(a-a[0]).max())
q=rel('mg_290_r_buki_fix','we_290_')
ranges=((50,264),(338,750),(824,896))
grip=[amplitude(q[s-1:e]) for s,e in ranges]
print('weapon sockets',grip)
assert max(grip)<.0001
for side in ['l_','r_']:
 a0='mg_290_'+side
 for a1 in ['air_break','air_break2']:
  q=rel(a0+a1,a0+a1+'_cover')
  for f in (435,605):
   assert amplitude(q[f-1:f+72])>1.0
   assert amplitude(obj(a0+a1)[f-1:f+72])>1.0
  assert amplitude(q[:264])<.0001
for k,l,h in [('l_hane1',751,823),('l_asi',824,896),('atama',678,750),('program',508,604),('ido',338,434),('se2',265,337)]:
 assert amplitude(obj('mg_290_'+k)[l-1:h])>.1
assert len([n for n in names if 'salvo' in n])==66
g=read('glb')
assert g['triangles']==194598 and g['frames']==len(m)
assert all(not x['hits'] for x in read('Mechanical').values() if isinstance(x,dict) and 'hits' in x)
sha=lambda data:hashlib.sha256(data).hexdigest()
for img,checksum in read('Textures').items():
 assert checksum==sha((dest/'Textures'/img).read_bytes())
 old=dest.parent/'YF29_FGB_28/Textures'/img
 if old.exists():assert sha(old.read_bytes())==checksum
assert len(read('Textures'))==28
normalstats={}
for pre in ['Detail','Trim']:
 gl=cv2.imread(str(dest/'Textures'/(pre+'_N_GL.png')))
 dx=cv2.imread(str(dest/'Maps_UE'/(pre+'_N_DX.png')))
 assert np.array_equal(gl[:,:,[0,2]],dx[:,:,[0,2]]) and np.array_equal(gl[:,:,1],255-dx[:,:,1])
 mag=0
 for row in np.array_split(gl,16):
  assert row[:,:,0].min()>=127
  mag=max(mag,abs(np.linalg.norm(row.astype('f')/127.5-1,axis=2)-1).max())
 normalstats[pre]=float(mag)
 assert mag<.007
 for n,reg in read(pre).items():
  assert reg['relief']>0 and reg['pigment']>0
  assert read('UV1_'+pre)[n]>0
  for suffix in ['_paint','_surface']:assert (dest/'SVG'/(n+suffix+'.svg')).is_file()
binary=(dest/'YF29_FGB_29.glb').read_bytes()
html=(dest/'Explore.html').read_bytes()
raw=html.split(b'id="src">')[1].split(b'</script>',1)[0]
assert sha(binary)==sha(base64.b64decode(raw))
viewer=read('viewer');assert len(viewer['clips'])==8 and not (viewer['browser_errors'] or viewer['external_http_requests'])
report=dict(frames=len(m),objects=len(names),minimum_determinant=float(det.min()),base_motion_max_error=err,grip_ranges=ranges,gun_socket_local_max_difference=grip,
 mapped_faces=sum(sum(read('UV1_'+x).values()) for x in ['Detail','Trim']),normal_length_max_error=normalstats,glb_in_html_verified=True,release=sha(binary),salvo_meshes=66)
print(report)
(ck/'Verified.json').write_text(json.dumps(report,indent=2))
