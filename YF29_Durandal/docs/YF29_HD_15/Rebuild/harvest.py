import bpy,sys,hashlib
from pathlib import Path
tag=sys.argv[-1]
for i in bpy.data.images:
 if not i.packed_file:continue
 fn=i.name.replace(' | ','_').replace(' ','_')
 p=Path('input')/tag/(fn if fn.endswith('.png') else fn+'.png')
 p.parent.mkdir(exist_ok=True,parents=True);b=i.packed_file.data;p.write_bytes(b)
 print(i.name,i.size[:],i.colorspace_settings.name,hashlib.md5(b).hexdigest(),b[:12])
print([(x.name,len(x.data.vertices),len(x.data.uv_layers),x.data.shape_keys is not None) for x in bpy.context.scene.objects if x.type=='MESH'][:5])