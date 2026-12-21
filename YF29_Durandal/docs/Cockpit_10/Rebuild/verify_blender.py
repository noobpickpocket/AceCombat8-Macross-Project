import bpy,hashlib,re
from pathlib import Path
from mathutils import Vector
s=bpy.context.scene
assert s['edition']=='CP10' and len([o for o in s.objects if o.type=='CAMERA'])==11
assert all(o.location.length<.000001 for o in s.objects if o.type=='CAMERA')
ims=[i for i in bpy.data.images if i.source=='FILE']
assert len(ims)==2 and all(i.packed_file for i in ims)
src=(Path(__file__).resolve().parent/'MFD.png').read_bytes()
im=bpy.data.images['MFD.png']
assert im.packed_file.data==src and tuple(im.size)==(2400,1024)
print('MFD digest',hashlib.sha256(src).hexdigest())
m=bpy.data.objects['MFD | Radar, flight, spectrum']
v=[v.co for v in m.data.vertices]
assert abs(max(p.x for p in v)/max(p.z for p in v)-2400/1024)<.00001
assert not [o for o in s.objects if o.name.startswith(('Feed_','Screen seam','Control deck','Knee panel','Encoder'))]
assert hashlib.sha256(src).hexdigest()=='d7ce96e1b5da2ca8ef48874bcf65d44e9fdaca3f901a0cce35e8184056932208'
assert not any(any(re.search(r'(?<![a-z])'+w,item.name.lower()) for w in ('pilot','crew','glove','sleeve','knuckle','thigh','forearm','helmet','knee','fingertip')) for seq in (bpy.data.collections,bpy.data.objects,bpy.data.meshes) for item in seq)
for part,n in [('Air passage',32),('Latch loop',4),('Folded sill guard',2)]:
 count=sum(o.name.startswith(part) for o in s.objects)
 print(part,count)
 assert count==n
dg=bpy.context.evaluated_depsgraph_get()
for x,z in [(0,-89),(-126,-113),(126,-113),(0,235)]:
 d=s.camera.matrix_world.to_quaternion()@Vector((x,z,-820)).normalized()
 hit,_,_,_,obj,_=s.ray_cast(dg,Vector(),d)
 print('ray',x,z,obj.name if hit else 'open sky')
 assert (z==235 and not hit) or (z<0 and obj==m)
print('CP10 source verified')
