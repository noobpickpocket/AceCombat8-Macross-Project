from pathlib import Path
import bpy
s=bpy.context.scene
assert s['screens']==14 and len([o for o in s.objects if o.type=='CAMERA'])==7
images=[i for i in bpy.data.images if i.source=='FILE']
print('packed textures',[(i.name,i.size[:],bool(i.packed_file)) for i in images])
assert len(images)==5 and all(i.packed_file and i.has_data for i in images)
faces=[o for o in s.objects if o.name.startswith('Feed_')]
assert len(faces)==14
for o in faces:
 assert o.data.uv_layers.active.name=='ScreenUV' and o.data.uv_layers[1].name=='UVPanel'
 assert all(poly.normal.dot(poly.center)<0. for poly in o.data.polygons if poly.area>1.e-8)
for cam in [o for o in s.objects if o.type=='CAMERA']:
 assert cam.location.length<1e-6
power=bpy.data.materials['CP07 | panorama preview'].node_tree.nodes['Screen Power']
assert power.outputs[0].default_value==1.
print('CP07 VERIFIED')
