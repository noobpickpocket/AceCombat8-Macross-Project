"""Build editable SVG UV guides directly from evaluated UV layers, no screenshot tracing."""
import sys,bpy,collections,re,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import OUT,mode,groups,read
import numpy as np
out=OUT/'UV'/mode;out.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
def num(n):return ('%.3f'%n).rstrip('0').rstrip('.')
def paths(f,name,color,width,edges):
 f.write(f'<g id="{name}" stroke="{color}" stroke-width="{width}" fill="none" stroke-linecap="round">\n')
 for i in range(0,len(edges),4000):
  d=''.join('M'+num(x)+' '+num(y)+'L'+num(u)+' '+num(v) for x,y,u,v in edges[i:i+4000])
  f.write(f'<path d="{d}"/>\n')
 f.write('</g>\n')
def save(key,arrays):
 size=4096
 aspect=2 if any(i in key for i in ['mb290_03','mb290_05','mb290_07','we_290']) else (4 if 'mb290_08' in key else (4096/1536 if 'Gunpod' in key else 1))
 if 'MFD' in key:aspect=2400/1024
 if 'NUNS' in key:aspect=.607
 w,h=size,round(size/aspect)
 uv=np.concatenate(arrays,axis=0)
 assert np.all(np.isfinite(uv))
 xy=uv*np.array([w,-h])+[0,h]
 pts,idx=np.unique(xy.round(3).reshape(-1,2),axis=0,return_inverse=True)
 idx=np.unique(np.sort(idx.reshape(-1,3),1),axis=0)
 e,c=np.unique(np.sort(np.stack((idx,np.roll(idx,-1,1)),axis=2).reshape(-1,2),axis=1),axis=0,return_counts=True)
 coords=pts[e].reshape(-1,4);valid=e[:,0]!=e[:,1]
 with (out/(key+'.svg')).open('w',encoding='utf8') as f:
  f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n<title>YF-29 / {mode} / {key}</title>\n')
  f.write(f'<g id="background" style="display:none"><rect width="{w}" height="{h}" fill="#101826"/></g>\n')
  paths(f,'topology','#35879b',.68,coords[valid&(c!=1)])
  paths(f,'island_borders','#ff714c',1.3,coords[valid&(c==1)])
  # Keep degenerate UV point samples discoverable for constant materials.
  if not valid.any():
   f.write('<g fill="#ff714c" id="samples">'+''.join(f'<circle cx="{x}" cy="{y}" r="3"/>' for x,y in pts)+'</g>')
  f.write('</svg>')
 return [key,len(uv),int(valid.sum()),int(((uv<-.0001)|(uv>1.0001)).any(-1).any(-1).sum()),[w,h]]
sets=collections.defaultdict(list)
for obj in s.objects:
 if obj.type!='MESH' or not obj.data.uv_layers or not obj.data.polygons:continue
 m=obj.data;m.calc_loop_triangles();loops=read(m.loop_triangles,'loops',3,'i')
 mid=read(m.loop_triangles,'material_index',1,'i').ravel()
 for layer in m.uv_layers:
  data=read(layer.uv,'vector',2)[loops]
  for i in np.unique(mid):
   mat=m.materials[i] if len(m.materials)>i else None
   imgs=[j.image.name for j in mat.node_tree.nodes if j.type=='TEX_IMAGE' and j.image] if mat and mat.node_tree else []
   uv=data[mid==i]
   key=layer.name
   if mode in ['forms','phase']:
    key=(mat.name[:2].upper() if mat else 'misc')+'_'+(imgs[0] if imgs else 'solid').replace('.png','')
    if mode=='forms' and 'hane_02' in obj.parent.name and obj.parent.name.startswith('mf') and len(m.vertices)>400 and obj.name.startswith('l_'):np.save('pod_uv.npy',uv)
   elif mode in ['rig','modular']:
    key+='_'+(mat.name if mat else 'base')
   elif mode=='cp':
    group='shell'
    if any('MFD' in x for x in imgs):group='MFD'
    elif any('CP14' in x or '0038' in x for x in imgs):group='stick'
    elif not imgs:group='untextured'
    key=group+'_'+key
   key=re.sub(r'[^a-zA-Z0-9_.-]','_',key)
   sets[key].append(uv)
report=[save(key,arrays) for key,arrays in sorted(sets.items())]
(OUT/'Checks'/(mode+'_uv.json')).write_text(json.dumps(report,indent=1))
print(mode,len(report),'UV FILES',sum(row[1] for row in report),flush=True)