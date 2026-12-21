import bpy,json
from pathlib import Path
mats={}
for m in sorted([m for m in bpy.data.materials if m.name.startswith('CP10 |')],key=lambda m:m.name):
 p=m.node_tree.nodes.get('Principled BSDF').inputs
 mats[m.name.split(' | ')[1]]=[len(mats),list(p['Base Color'].default_value)[:3],p['Roughness'].default_value,p['Metallic'].default_value,list(p['Emission Color'].default_value)[:3],p['Emission Strength'].default_value]
print(list(mats));assert 10<len(mats)<=27
(Path(__file__).resolve().parent/'materials.json').write_text(json.dumps(mats,indent=2))
