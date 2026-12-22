"""Run in Blender 5.3 with the appropriate input file, -P model.py -- forms (etc.)."""
import bpy,sys,json,collections,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from curvature import *
OUT=Path('../../outputs/YF29_HD_15').resolve()
scene=bpy.context.scene
mode=sys.argv[-1]
labels={'forms':'YF29_HD_15','phase':'YF29_G_to_B_HD_15','fg':'YF29_F_to_G_HD_15','rig':'YF29_StageA_Rigged_HD_15','baked':'YF29_StageA_Baked_HD_15','gear':'YF29_StageA_Gear_HD_15','alto':'YF29_Stage3_HD_15','cp':'YF29_Cockpit_HD_15','modular':'YF29_StageA_Modular_HD_15'}
groups={'forms':'Forms','phase':'Forms','fg':'FG03','rig':'StageA','baked':'StageA','gear':'StageA','modular':'StageA','alto':'Stage3','cp':'Cockpit14'}
def read(collection,prop,width,typ='f'):
 a=np.empty(len(collection)*width,typ);collection.foreach_get(prop,a);return a.reshape(len(collection),width)
def put(seq,prop,a,typ='f'):
 seq.foreach_set(prop,np.ascontiguousarray(a,dtype=typ).ravel())
def remap():
 count=0
 for old in list(bpy.data.images):
  if old.source!='FILE' or 'sky6144' in old.name:continue
  name=old.name;fn=name.replace(' | ','_').replace(' ','_')
  f=OUT/'Textures'/groups[mode]/(fn if fn.endswith('.png') else fn+'.png')
  if not f.exists():
   print('NO MATCH',name,old.users);continue
  new=bpy.data.images.load(str(f),check_existing=False)
  new.colorspace_settings.name=old.colorspace_settings.name;new.alpha_mode=old.alpha_mode
  old.user_remap(new);bpy.data.images.remove(old);new.name=name;new.pack()
  loc='//'+f.relative_to(OUT).as_posix()
  new.filepath_raw=loc
  for pf in new.packed_files:pf.filepath=loc
  count+=1
 return count
def arrays(o):
 m=o.data;m.calc_loop_triangles()
 t=read(m.loop_triangles,'vertices',3,'i');l=read(m.loop_triangles,'loops',3,'i')
 p=read(m.vertices,'co',3).astype('d')
 mi=read(m.loop_triangles,'material_index',1,'i').ravel()
 no=read(m.corner_normals,'vector',3)[l]
 uv={k.name:read(k.uv,'vector',2)[l] for k in m.uv_layers}
 return p,t,l,mi,no,uv
def groups_data(o,m):
 if not len(o.vertex_groups):return None
 weights=np.zeros((len(m.vertices),len(o.vertex_groups)),'f')
 for v in m.vertices:
  for g in v.groups:weights[v.index,g.group]=g.weight
 return weights
def rebuild(o):
 m=o.data
 if not m.polygons:return None
 if m.shape_keys:raise ValueError(('Shape keys',o.name))
 parent=o.parent.name if o.parent else ''
 tag=parent[:2] if ('hane_02' in parent and len(m.vertices)>400 and mode in ('forms','phase')) else (mode if mode in ('rig','baked','alto') else '')
 p,t,li,mi,n,uv=arrays(o)
 if mode=='modular' and 'WingtipPod' in o.name:
  print('pod bounds',p.min(0),p.max(0));tag='rig' if abs(p[:,1]).max()>500 else ''
 base=(len(p),len(t));stats=[]
 oldnorm=n.copy();olduv={k:x.copy() for k,x in uv.items()}
 attr={}
 for x in m.attributes:
  if x.name.startswith('.') or x.name in [*uv,'position','custom_normal','material_index','sharp_face','sharp_edge']:continue
  if x.data_type=='STRING':
   raw=np.array([k.value for k in x.data],dtype=object)[:,None]
   if x.domain=='FACE':raw=raw[read(m.loop_triangles,'polygon_index',1,'i').ravel()]
   if x.domain=='CORNER':raw=raw[li]
   attr[x.name]=['STRING',x.domain,'value','s',raw];continue
  prop,width,typ={'FLOAT_VECTOR':('vector',3,'f'),'FLOAT2':('vector',2,'f'),'INT':('value',1,'i'),'FLOAT':('value',1,'f'),'FLOAT_COLOR':('color',4,'f'),'BYTE_COLOR':('color',4,'f'),'BOOLEAN':('value',1,'?')}[x.data_type]
  data=read(x.data,prop,width,typ)
  if x.domain=='CORNER':data=data[li]
  elif x.domain=='FACE':data=data[read(m.loop_triangles,'polygon_index',1,'i').ravel()]
  elif x.domain!='POINT':raise ValueError(x.name)
  attr[x.name]=[x.data_type,x.domain,prop,typ,data]
 a,b,c=p[t].transpose(1,0,2)
 good=norm(np.cross(b-a,c-a))>0
 if not good.all():
  print('Omitted zero-area source triangles',o.name,(~good).sum())
  t=t[good];mi=mi[good];n=n[good]
  for key in uv:uv[key]=uv[key][good]
  for fields in attr.values():
   if fields[1] in ('FACE','CORNER'):fields[-1]=fields[-1][good]
 w=groups_data(o,m);active=m.uv_layers.active_index
 times=2 if tag in ('mf','mg','mb') else 1
 amount=.66 if tag else (.25 if mode in ['forms','fg','phase'] else .22)
 for it in range(times):
  prev=t
  p,t,n,e,stat,src,ids=refine(p,t,n,tag,amount)
  stats.append(stat)
  if w is not None:
   w=np.vstack([w,(w[e[:,0]]+w[e[:,1]])*.5])
  for k in uv:
   prior=uv[k];uv[k]=interpolate(prior,src,ids)
   for j in range(3):
    rows,cols=np.where(ids==j)
    assert len(np.unique(src[rows]))==len(prev) and np.array_equal(uv[k][rows,cols],prior[src[rows],j])
  for fields in attr.values():
   dtype,domain,prop,typ,old=fields
   if domain=='POINT':
    mid=(old[e[:,0]]+old[e[:,1]])*.5 if typ=='f' else old[e[:,0]]
    fields[-1]=np.vstack([old,mid])
   elif domain=='CORNER':fields[-1]=interpolate(old,src,ids,typ!='f')
   else:fields[-1]=old[src]
  mi=mi[src]
 assert np.all(np.isfinite(p)) and np.all(np.isfinite(n))
 dst=bpy.data.meshes.new(m.name+'_refined')
 dst.vertices.add(len(p));put(dst.vertices,'co',p)
 dst.loops.add(t.size);dst.polygons.add(len(t))
 put(dst.loops,'vertex_index',t,'i');put(dst.polygons,'loop_start',np.arange(0,t.size,3),'i')
 for mat in m.materials:dst.materials.append(mat)
 put(dst.polygons,'material_index',mi,'i')
 dst.update(calc_edges=True)
 for k,data in uv.items():
  layer=dst.uv_layers.new(name=k,do_init=False)
  put(layer.uv,'vector',data)
  layer.active_render=m.uv_layers[k].active_render
  assert np.array_equal(read(layer.uv,'vector',2),data.reshape(-1,2))
 if uv:dst.uv_layers.active_index=active
 for k,(dtype,domain,prop,typ,data) in attr.items():
  layer=dst.attributes.new(k,dtype,domain)
  if typ=='s':
   for field,val in zip(layer.data,data.ravel()):field.value=val
  else:put(layer.data,prop,data,typ)
 dst.polygons.foreach_set('use_smooth',np.ones(len(t),'?'))
 dst.normals_split_custom_set(n.reshape(-1,3).tolist())
 name=m.name
 vg=[(g.name,g.lock_weight) for g in o.vertex_groups]
 o.data=dst
 if vg and len(o.vertex_groups)==0:
  for key,locked in vg:o.vertex_groups.new(name=key).lock_weight=locked
 assert [g.name for g in o.vertex_groups]==[x[0] for x in vg]
 if w is not None:
  for g in o.vertex_groups:
   ids=np.where(w[:,g.index]>0)[0]
   for v in np.unique(w[ids,g.index]):
    batch=ids[w[ids,g.index]==v].tolist()
    g.add(batch,float(v),'REPLACE')
  err=abs(groups_data(o,dst)-w).max()
  assert err<.00001
 if m.users==0:bpy.data.meshes.remove(m)
 dst.name=name;dst.update()
 if tag:print('POD',o.name,base,len(t),stats,flush=True)
 return [o.name,parent,base[0],base[1],len(p),len(t),len(uv),tag,stats]
def run():
 log=[];seen=set()
 for o in list(scene.objects):
  if o.type!='MESH' or o.data in seen:continue
  if mode=='cp':continue
  item=rebuild(o);seen.add(o.data)
  if item:log.append(item)
 count=remap()
 audit=OUT/'Checks';audit.mkdir(exist_ok=True)
 (audit/(mode+'.json')).write_text(json.dumps(log,ensure_ascii=False),encoding='utf8')
 print('REPORT',mode,len(log),sum(r[3] for r in log),sum(r[5] for r in log),sum(v[2] for r in log for v in r[8]),'maps',count,flush=True)
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(labels[mode]+'.blend')),compress=True,relative_remap=True)
if __name__=='__main__':run()