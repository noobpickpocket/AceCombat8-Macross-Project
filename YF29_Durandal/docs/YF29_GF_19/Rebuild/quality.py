"""Check the packed VFX scene, landing contact, gear occlusion and movement."""
from pathlib import Path
import bpy,math,numpy as np,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
s=bpy.context.scene;dest=Path(bpy.data.filepath).parent/'Checks'
meshes=[o for o in s.objects if o.type=='MESH' and not o.name.startswith('FX_')]
assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
def points(o):return [o.matrix_world@v.co for v in o.data.vertices]
def tree(objs):
 vs=[];fs=[]
 for o in objs:
  k=len(vs);vs.extend(points(o))
  fs.extend(tuple(k+i for i in t.vertices) for t in o.data.polygons)
 return BVHTree.FromPolygons(vs,fs,all_triangles=True)
def isgear(o):return o['part'].startswith('f_gear') or o['part'].endswith(('tire','r_gear','r_shaft','shaft04'))
wheels=[o for o in meshes if isgear(o)]
doors=[o for o in meshes if o['part'].endswith('gear_cover')]
assert len(doors)==2
s.frame_set(1)
z={o.name:min(v.z for v in points(o)) for o in wheels if o['part'].endswith('tire')}
print(z,flush=True)
assert len(z)>=3 and max(abs(x) for x in z.values())<.003
jets=[o for o in s.objects if o.name.startswith('FX_')]
assert len(jets)==4
v=[];over=[];errs=[]
for f in range(1,301):
 s.frame_set(f);v.append(s['speed_kmh'])
 for o in jets:
  a=next(n for n in o.data.materials[0].node_tree.nodes if n.label=='Speed  /  km/h').outputs[0].default_value
  errs.append(abs(a-v[-1]))
 if 36<=f<=96:
  over.append(len(tree([o for o in wheels if o['part'].startswith('f_')]).overlap(tree(doors))))
print('gear',max(over),'drivers',max(errs),flush=True)
assert max(errs)<.02 and max(over)==0 and max(v)==6500 and v[-1]==1250
s.frame_set(96)
skin=tree([o for o in meshes if not isgear(o)])
dirs=[Vector((x,y,z)).normalized() for x in [-1,0,1] for y in [-1,0,1] for z in [-1,0,1] if z or x or y]
leak={o.name:sum(1 for p in points(o) if any(skin.ray_cast(p,d)[0] is None for d in dirs)) for o in wheels}
print('leak',leak)
report=dict(packed=True,frames=len(v),outlets=len(jets),outlet_nodes=[o.parent.name for o in jets],max_speed_driver_deviation=max(errs),kmh=[(f,v[f-1]) for f in [1,36,96,132,168,204,240,255,300]],tire_floor_z=z,front_door_intersection_count=max(over),gear_vertices_exposed_after_closure=leak,occlusion_ray_directions=len(dirs))
(dest/'mechanisms.json').write_text(json.dumps(report,indent=2))
