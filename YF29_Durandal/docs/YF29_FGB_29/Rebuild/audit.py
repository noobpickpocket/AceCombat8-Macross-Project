"""Offline material, texel density, and mechanism audit. Samples are diagnostic, not a collision certificate."""
import sys,os,json,numpy as np,bpy
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from bench import geo,hits,s
import math
out=Path(bpy.data.filepath).parent/'Checks'
s.frame_set(16)
density={}
report={}
def uvs(m,k):
 a=np.empty(2*len(m.loops),'f')
 m.uv_layers[k].uv.foreach_get('vector',a)
 return a.reshape((-1,3,2))
def surface(a):
 d=a[:,1]-a[:,0];e=a[:,2]-a[:,0]
 if d.shape[1]==3:return np.linalg.norm(np.cross(d,e),axis=1)*.5
 return abs(d[:,0]*e[:,1]-d[:,1]*e[:,0])*.5
obs=[o for o in s.objects if o.type=='MESH' and not o.hide_render]
texdims={}
for mat in bpy.data.materials:
 if not mat.node_tree:continue
 for n in mat.node_tree.nodes:
  if n.type=='BSDF_PRINCIPLED':
   c=n.inputs['Base Color']
   if c.links:
    tex=c.links[0].from_node
    if tex.type=='TEX_IMAGE':texdims[mat.name]=tuple(tex.image.size)
tot=0
for o in obs:
 m=o.data;v,t=geo(o)
 assert np.isfinite(v).all()
 tot+=len(t)
 mat=np.empty(len(t),'i');m.polygons.foreach_get('material_index',mat)
 world=np.asarray(o.matrix_world)
 ar=surface(v[t]@world[:3,:3].T)
 for j in set(mat):
  name=m.materials[j].name;idx=mat==j
  if name not in texdims:continue
  uv=uvs(m,int(name.startswith(('Crown |','Trim |','Detail |','Fin |'))))[idx]
  assert np.isfinite(uv).all()
  mapping=next((x for x in m.materials[j].node_tree.nodes if x.type=='MAPPING'),None)
  scale=np.array(mapping.inputs['Scale'].default_value[:2]) if mapping else np.ones(2)
  a=ar[idx];q=surface(uv*texdims[name]*scale)
  px=np.sqrt(q/np.maximum(a,1e-10))
  order=np.argsort(px)
  med=np.searchsorted(np.cumsum(a[order]),a.sum()*.5)
  if a.sum()<1e-6 or med>=len(order):continue
  density[o.name+'/'+name]=[round(float(px[order[med]]),1),round(float(a.sum()),3),round(float(a[px<20].sum()/a.sum()),5)]
  if name.startswith(('Detail |','Trim |','Crown |')):assert uv.min()>=0 and uv.max()<=1
assert tot==194598
report['geometry']={'visible_meshes':len(obs),'triangles':tot,'material_dimensions':texdims}
(out/'Density.json').write_text(json.dumps(density,indent=1))
print('texel watch',sorted((v,k) for k,v in density.items() if v[1]>2)[:8],flush=True)
print('new atlas',[(k,v[0]) for k,v in density.items() if ('/Trim' in k or '/Detail' in k)and not k.startswith('r_')],flush=True)
def branch(name):
 o=s.objects['mg_290_'+name]
 return [x for x in o.children_recursive if x.type=='MESH']
def combine(*names):
 return [k for n in names for k in branch(n)]
def measure(a,b,frames):
 found={}
 for f in frames:
  s.frame_set(f)
  hh=hits(a,b)
  if hh:found[f]=hh
 return found
def check(tag,a,b,frames):
 bad=measure(a,b,frames)
 print(tag,len(bad),next(iter(bad),None),list(next(iter(bad.values()),{}))[:3],flush=True)
 report[tag]={'frames':list(frames),'hits':bad}
for key,start in [('gbay',435),('bbay',605)]:
 for side in ('l_','r_'):
  top=branch(side+'air_break');bottom=branch(side+'air_break2')
  # Inter-panel and cover-to-other-panel interference, independent of the shin attachment.
  check(key+side+'split',top,bottom,range(start,start+73))
  arm=branch(side+'ude')
  check(key+side+'arm',top+bottom,arm,range(start,start+73))
  s.frame_set(start+72)
  a=branch(side+'air_break_cover')
  print(key,side,'mounts',len(top),len(bottom),'cover meshes',len(a),flush=True)
check('wing',combine('l_hane1','r_hane1'),combine('l_biyoku','r_biyoku'),range(751,824))
check('cannon',branch('se3'),combine('l_biyoku','r_biyoku'),range(265,338))
check('head',branch('atama'),combine('l_kata','r_kata'),range(678,751))
check('toe',branch('l_tsume'),branch('l_kakato'),range(824,897))
report['note']='BVH intersection samples only. Hinges and sliding joints can include intentional overlap.'
(out/'Mechanical.json').write_text(json.dumps(report,indent=1))
