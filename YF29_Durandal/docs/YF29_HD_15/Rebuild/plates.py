"""Vector plate builder for dense packed masks. Keep exact UV borders on packed maps.
Run with Python, Pillow, numpy and resvg-py. No embedded raster in SVG output."""
import sys,io,json,time,hashlib
from pathlib import Path
sys.path.insert(0,'vendor')
from PIL import Image
import numpy as np,resvg_py
OUT=Path('../../outputs/YF29_HD_15')
def targets(group,name):
 a=OUT/'SVG'/group/(name+'.svg');b=OUT/'Textures'/group/(name+'.png')
 for p in [a,b]:p.parent.mkdir(exist_ok=True,parents=True)
 return a,b
def emit(group,key,w,h,body,scale,tag):
 a,b=targets(group,key)
 s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w*scale}" height="{h*scale}" viewBox="0 0 {w} {h}">\n<title>{key} / {group} / {tag}</title>\n'+body+'\n</svg>'
 a.write_text(s,encoding='utf8')
 data=resvg_py.svg_to_bytes(svg_string=s,skip_system_fonts=True)
 b.write_bytes(data)
 assert Image.open(b).size==(w*scale,h*scale)
 print(group,key,w,h,'x',scale,len(s),len(data),flush=True)
def plate(f,group):
 # Run-length vector paths in bands. Group like inks, keep the mean of each colour bin.
 # Antialiasing disabled on data plates to avoid blending separate atlas islands.
 dst,png=targets(group,f.stem)
 if png.exists():return
 im=Image.open(f);w,h=im.size
 a=np.array(im.convert('RGBA'))
 assert np.all(a[:,:,3]==255),f
 q=4 if f.stem.endswith(('_N','Normal')) else 8
 if 'Gunpod' in f.stem or 'panel' in f.stem: q=3
 if 'Emission' in f.stem:q=4
 if w<=512:q=1
 out=[]; error=0; total=0
 for top in range(0,h,64):
  z=a[top:top+64,:,:3].astype('i')
  k=(z+q//2)//q
  code=k[:,:,0]*65536+k[:,:,1]*256+k[:,:,2]
  # Reconstruct paint swatches from the actual values to avoid cumulative tinting.
  col,lid=np.unique(code,return_inverse=True)
  lid=lid.ravel();sizes=np.bincount(lid)
  palette=np.rint(np.stack([np.bincount(lid,weights=v.ravel())/sizes for v in z.transpose(2,0,1)],1)).astype('i')
  error+=abs(palette[lid]-z.reshape((-1,3))).sum()
  rows=lid.reshape(code.shape)
  y,x=np.where(np.column_stack([np.ones(len(code),bool),np.diff(rows,axis=1)!=0]))
  run=np.diff(np.r_[y*w+x,len(lid)])
  buckets=[[] for _ in palette]
  for i,j,n,ix in zip(x.tolist(),(y+top).tolist(),run.tolist(),rows[y,x].tolist()):
   buckets[ix].append(f'M{i} {j}h{n}v1H{i}Z')
  total+=len(y)
  out.append(f'<g id="band_{top}">')
  for (r,g,b),lines in zip(palette.tolist(),buckets):
   for idx in range(0,len(lines),6000):
    out.append('<path fill="#%02x%02x%02x" d="'%(r,g,b)+''.join(lines[idx:idx+6000])+'"/>')
  out.append('</g>')
 print(f.stem,'runs',total,'channel MAE',round(error/(w*h*3),3),flush=True)
 emit(group,f.stem,w,h,'<g shape-rendering="crispEdges" id="atlas_swatches">\n'+'\n'.join(out)+'\n</g>',2,'UV-locked channel plate')
if __name__=='__main__':
 root=Path(sys.argv[1])
 for group,src in [('StageA',root/'stageA_new_model/textures'),('Stage3',root/'stage3_alto/textures'),('Cockpit14',root/'YF29_Cockpit_14/Textures'),('FG03',Path('input/fg'))]:
  for f in sorted(src.glob('*.png')):
   if len(sys.argv)>2 and group not in sys.argv[2:]:continue
   if max(Image.open(f).size)>=1500:plate(f,group)