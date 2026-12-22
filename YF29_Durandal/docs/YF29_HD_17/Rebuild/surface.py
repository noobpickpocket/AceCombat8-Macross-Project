"""Construct tangent-space normal data from geometric SVG relief masters."""
from pathlib import Path
import numpy as np,cv2,sys,io,json,shutil,math
from xml.etree import ElementTree as ET
sys.path.insert(0,'../hd15/vendor')
import resvg_py
from PIL import Image
base=Path('../../outputs/YF29_HD_16')
out=Path('../../outputs/YF29_HD_17')
for f in ['Preview','Textures/Forms','Normals/DirectX','Normals/Height','Checks','SVG']:
 (out/f).mkdir(exist_ok=True,parents=True)
for p in (base/'Textures/Forms').glob('*.png'):shutil.copyfile(p,out/'Textures/Forms'/p.name)
def part(file):
 root=ET.parse(file).getroot()
 for e in root.iter():e.tag=e.tag.split('}')[-1]
 return root
def path(d,gray,width=0):
 if width:return f'<path d="{d}" stroke="#{gray*3}" stroke-width="{width}" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
 return f'<path d="{d}" fill="#{gray*3}"/>'
def screw(x,y,r):
 return f'<g transform="translate({x} {y})"><circle r="{r*1.18}" fill="#454545"/><circle r="{r*.79}" fill="#bdbdbd"/><circle r="{r*.4}" fill="#d5d5d5"/></g>'
def skin():
 plane=part(base/'Wing_and_trim.svg')
 spec=['<g id="flush-skin">']
 # Extract only the recessed mechanical seams. The dark pigment of the motifs
 # and their specular highlights have no elevation.
 for e in plane.iter('path'):
  if e.get('stroke') in ['#370d14','#393c44']:
   spec.append(path(e.get('d'),'24',float(e.get('stroke-width'))+.07))
 for e in plane.iter('circle'):
  if e.get('fill')=='#181822':spec.append(screw(e.get('cx'),e.get('cy'),float(e.get('r'))))
 spec.append('</g><g id="vent-throats">')
 for e in plane.iter('g'):
  if e.get('id')=='slotted-intake':
   for slot in e.iter('path'):spec.append(path(slot.get('d'),'08'))
 for e in plane.iter('path'):
  if e.get('fill')=='#150f15':spec.append(path(e.get('d'),'13'))
 spec.append(path('M275.24 24.64H284.2L282.2 33H274.91Z','42',.31))
 spec.append('</g><g id="variable-geometry-pods">')
 for y in (304,340):
  spec.append(f'<g transform="translate(0 {y})">')
  spec.append(path('M93-16V-10L91-8V8L93 10V16M115-14V14M46-13L53-10H79L83-12L88-12M46 13L53 10H79L83 12H88','25',.37))
  spec.append(path('M117.8-12.8V13.6','2c',.45))
  spec.append('<rect x="103" y="-1.85" width="6" height="3.7" rx=".8" fill="#aaaaaa" stroke="#464646" stroke-width=".24"/><rect x="103.65" y="-1.23" width="4.7" height="2.46" rx=".48" fill="#181818"/>')
  for x in (56,57.1,58.2,59.3,60.4,61.5):spec.append(path(f'M{x} -8.5l-.64 2.1M{x} 8.5l-.64-2.1','0b',.57))
  for x in (50,76,87,93,112):
   for k in [-9,9]:spec.append(screw(x,k,.31))
  if y==304:
   spec+=[path('M14 0L25-2.8H32L35 0L32 2.8H25Z','ac'),path('M16 0L26-2.05H31.7L34 0L31.7 2.05H26Z','25'),path('M58-2.5H82L85 0L82 2.5H58L54 0Z','42',.27)]
  else:
   spec+=[path('M9 0Q17-6.9 40-8L45-6V6L40 8Q17 6.9 9 0Z','25'),path('M43-8L46-6V6L43 8','af',.52),path('M52 0L58-2H85L90 0L85 2H58Z','5a',.22)]
  spec.append('</g>')
 spec.append(path('M36 302l14-4h33l6-5 M38 306l12 4h33l6 5 M50 333l34-3 5 4 M50 349l34 2 5-5','26',.36))
 spec.extend(screw(x,y,.38) for x,y in [(36,304),(87,299),(87,309),(56,332),(84,349)])
 spec.append(path('M16 359h33M16 371h33M18 357v16M47 357v16','17',.52))
 spec.append(path('M18 360L44 361.2L48 365L44 368.8L18 370Z','9f'))
 spec.append('</g><g id="structure">')
 spec.append(path('M142 94H186M148 113H181M151 44L155 67L163 74L173 68L176 44 M30 89V120L40 139M89 80V118L81 137 M61 20L62 31M202 104H230M205 114H229M245 28V71 M245 97V119M270 96V119 M294 231V257 M197 305V335 M225 302L229 349 M175 352L192 352M203 354H220M233 356H244M218 164L223 185 M178 190L184 196 M263 197V246 M270 197V246 M339 230L347 237 M403 228V242M402 261V283 M440 114L441 120 M449 115L450 121 M282 163H311L341 181L332 187M299 213L355 195 M377 202L417 196 M449 308V334 M457 307V334 M467 308V333 M476 306V333 M493 295V335L498 342','3c',.31))
 for x,y in [(142,97),(184,99),(161,83),(166,83),(182,358),(214,359),(240,360),(266,191),(266,252),(184,103),(312,167),(402,230),(245,31),(245,68),(453,303),(465,303),(345,137)]:
  spec.append(screw(x,y,.37))
 spec.append('</g>')
 return ''.join(spec)
def gun():
 atlas=part(base/'SVG/Forms/we_290.svg')
 pieces=[]
 for layer in atlas:
  label=layer.get('id')
  if label=='rails':
   pieces.append('<g id="rails">')
   for k in layer.iter('path'):
    pieces.append(path(k.get('d'),'a6'));pieces.append(path(k.get('d'),'45',.77))
   pieces.append('</g>')
  elif label=='thermal_fins':
   pieces.append('<g id="cooling">')
   for k in layer.iter('rect'):
    k.set('fill','#161616');pieces.append(ET.tostring(k,encoding='unicode'))
   pieces.append('</g>')
  elif label=='oxide_panels':
   pieces.append(path(layer.get('d'),'8d'));pieces.append(path(layer.get('d'),'41',.87))
  elif label=='gunpod_skin':
   pieces.append(path(layer.findall('path')[-1].get('d'),'21',1.03))
  elif label=='ports':
   pieces.append('<g id="recesses"><ellipse cx="508" cy="177" rx="28" ry="20" fill="#bfbfbf" stroke="#252525" stroke-width="1.2"/><ellipse cx="508" cy="177" rx="20" ry="13" fill="#282828"/><ellipse cx="322" cy="128" rx="9" ry="6" fill="#101010"/><rect x="368" y="182" width="81" height="17" rx="8.5" fill="#121212"/>')
   for k in layer.iter('path'):pieces.append(path(k.get('d'),'0f',float(k.get('stroke-width',0))))
   pieces.append('</g>')
  elif label=='emitter':
   pieces.append('<ellipse cx="26" cy="200" rx="14" ry="7" fill="#5a5a5a" stroke="#a6a6a6" stroke-width="1.35"/>')
   pieces.append(path(layer.find('path').get('d'),'ad',1.6))
  elif label=='fasteners':
   for z in layer.findall('g'):
    pieces.append(f'<g transform="{z.get("transform")}">'+screw(0,0,1.8)+path('M-.9 0H.9','47',.56)+'</g>')
 return ''.join(pieces)
def build(name,body,W,H,mag,power):
 width,height=W*mag,H*mag
 s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {W} {H}"><title>{name} / relief</title><rect width="{W}" height="{H}" fill="#808080"/>{body}</svg>'
 fn=out/'SVG'/(name+'_Height.svg');fn.write_text(s,encoding='utf8')
 plate=resvg_py.svg_to_bytes(svg_string=s,skip_system_fonts=True)
 (out/'Normals/Height'/(name+'_Height.png')).write_bytes(plate)
 data=np.asarray(Image.open(io.BytesIO(plate)),dtype=np.float32)[:,:,0].copy()
 # Two bevel radii. Image row index points down while tangent +V points up.
 h=(.76*cv2.GaussianBlur(data,(0,0),.93)+.24*cv2.GaussianBlur(data,(0,0),2.0))*(power/255.)
 dx=cv2.Scharr(h,cv2.CV_32F,1,0,scale=-1/32.)
 dy=cv2.Scharr(h,cv2.CV_32F,0,1,scale=1/32.)
 z=1./np.sqrt(1+dx*dx+dy*dy)
 enc=np.empty((height,width,3),'uint8')
 enc[:,:,0]=np.rint(127.5+127.5*dx*z)
 enc[:,:,1]=np.rint(127.5+127.5*dy*z)
 enc[:,:,2]=np.rint(127.5+127.5*z)
 assert np.isfinite(z).all() and enc[:,:,2].min()>200
 def save(file):
  Image.fromarray(enc).save(file,compress_level=6)
 gl=out/'Textures/Forms'/(name+'_N_GL.png')
 dxfile=out/'Normals/DirectX'/(name+'_N_DX.png')
 save(gl)
 # DirectX y-down variant. An exact byte complement handles the neutral midpoint too.
 enc[:,:,1]=255-enc[:,:,1]
 save(dxfile)
 a=np.array(Image.open(gl));b=np.array(Image.open(dxfile))
 assert np.array_equal(a[:,:,0],b[:,:,0]) and np.array_equal(a[:,:,2],b[:,:,2]) and np.all(a[:,:,1]==255-b[:,:,1])
 errs=[]
 for i in range(0,height,128):
  vals=(a[i:i+128].astype('f')-127.5)/127.5
  errs.append(float(np.abs(np.linalg.norm(vals,axis=2)-1.).max()))
 assert max(errs)<.007
 # Check slopes across a vertical and a horizontal recessed seam.
 if name.startswith('mb'):
  x=115*8;y=304*8
  assert a[y,x-2,0]>135 and a[y,x+1,0]<120
  assert a[359*8-2,31*8,1]<120 and a[359*8+1,31*8,1]>135
  # Neither the marking nor the paint stripe is a recess.
  assert np.all(a[443*8:458*8,86*8:103*8,2]==255)
 print(name,width,height,'Zmin',float(z.min()),'error',max(errs),flush=True)
 return {'name':name,'size':[width,height],'max_norm_error':max(errs),'min_tangent_z':float(z.min()),'green_complement':True}
if __name__=='__main__':
 result=[build('mb290_00',skin(),512,512,8,3.25),build('we_290',gun(),1024,512,4,4.0)]
 (out/'Checks/normals.json').write_text(json.dumps(result,indent=2))