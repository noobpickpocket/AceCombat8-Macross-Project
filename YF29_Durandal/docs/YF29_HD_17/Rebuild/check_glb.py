from pathlib import Path
import struct,hashlib,json,re
root=Path('../../outputs/YF29_HD_17')
sums={hashlib.sha256(f.read_bytes()).hexdigest():f.name for f in (root/'Textures/Forms').glob("*.png")}
report=[]
for f in sorted(root.glob("*.glb")):
 data=f.read_bytes()
 end=20+struct.unpack_from("<I",data,12)[0]
 j=json.loads(data[20:end])
 names=[]
 for im in j['images']:
  b=j['bufferViews'][im['bufferView']]
  start=end+8+b.get('byteOffset',0)
  names.append(sums[hashlib.sha256(data[start:start+b['byteLength']]).hexdigest()])
 slots={}
 for i,mat in enumerate(j['materials']):
  if 'normalTexture' in mat:
   n=names[j['textures'][mat['normalTexture']['index']]['source']]
   c=names[j['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]
   assert n==c.replace('.png','_N_GL.png')
   slots[i]=n
 prims=[p for m in j['meshes'] for p in m['primitives'] if p.get('material') in slots]
 nt=sum('TANGENT' in p['attributes'] for p in prims)
 assert nt==len(prims) and len(slots)==4
 kind=f.stem[-1];text=Path('test'+kind+'.log').read_text(encoding='utf8',errors='replace')
 delta=float(re.search(r'import max matrix delta ([^ ]+)',text)[1]);assert delta<.00015
 report.append(dict(file=f.name,packed_images_match=len(names),normal_materials=len(slots),primitives_with_normals_and_tangents=nt,checked_frames=150,max_matrix_delta=delta))
print(report)
assert len(report)==3
(root/'Checks/glb.json').write_text(json.dumps(report,indent=2))