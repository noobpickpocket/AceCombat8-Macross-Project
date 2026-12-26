from __future__ import annotations
import struct,csv,math,sys,bpy,numpy as np
from pathlib import Path
from mathutils import Quaternion,Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
src=Path(sys.argv[-1])
def unpack(x,i,fmt):return struct.unpack_from('>'+fmt,x,i)
def u(x,i):return unpack(x,i,'I')[0]
def build_material(raw,tex_name,prefix):
 m=bpy.data.materials.new(raw)
 m['source']=Path(tex_name).stem
 return m
def read_mdl_objects(mdl_path: Path, csv_rows: list[list[str]], prefix: str) -> tuple[list[bpy.types.Object], list[tuple[bpy.types.Object, str]]]:
    x = mdl_path.read_bytes()
    t = x.index(b" XET")
    textures = [x[k : k + 260].split(b"\x00")[0].decode() for k in range(t + 16, t + 16 + u(x, t + 4), 260)]

    mats: list[bpy.types.Material] = []
    i = 60
    for _ in range(u(x, 40)):
        raw_mname = x[i : i + 64].split(b"\x00")[0].decode(errors="replace")
        tex_idx = u(x, i + 424)
        tex_name = textures[tex_idx] if tex_idx < len(textures) else ""
        mats.append(build_material(raw_mname, tex_name, prefix))
        i += 16 + u(x, i - 12)

    a = x.index(b"HMTA")
    binds = {unpack(x, a + 36 + 32 * j, "H")[0]: unpack(x, a + 38 + 32 * j, "HH") for j in range(u(x, a + 8))}

    scene = bpy.context.scene
    nodes: list[bpy.types.Object] = []
    node_names: list[str] = []
    mdl_fname = mdl_path.name
    for row in csv_rows:
        if row[0] != mdl_fname:
            continue
        nname = row[2] or "root"
        o = bpy.data.objects.new(f"{prefix}_{nname}", None)
        scene.collection.objects.link(o)
        o.empty_display_size = 0.1
        o.rotation_mode = "QUATERNION"
        o.location = list(map(float, row[11:14]))
        o.rotation_quaternion = list(map(float, [row[10]] + row[7:10]))
        o.scale = list(map(float, row[14:17]))
        if int(row[3]) >= 0:
            o.parent = nodes[int(row[3])]
        nodes.append(o)
        node_names.append(nname)

    mesh_entries: list[tuple[bpy.types.Object, str]] = []
    i = x.index(b"2HMG")
    cnt = u(x, i + 8)
    i += 16
    for j in range(cnt):
        m_idx, b_idx = binds[j]
        p = i + 96
        part_name = x[i + 16 : i + 48].split(b"\x00")[0].decode(errors="replace")
        for _ in range(u(x, i + 8)):
            h = p + 16
            nv, nf = unpack(x, h + 6, "IH")
            f_off = h + unpack(x, h + 18, "H")[0]
            v_off = h + unpack(x, h + 26, "H")[0]
            indices = unpack(x, f_off, f"{nf}H")
            nv_actual = 1 + max(indices)
            verts = [unpack(x, v_off + l * 28, "3f") for l in range(nv_actual)]
            uv = [unpack(x, v_off + l * 28 + 24, "2e") for l in range(nv_actual)]
            faces = [indices[l : l + 3] for l in range(0, nf - 2, 3)]

            mesh = bpy.data.meshes.new(f"{prefix}_{part_name}")
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            normals = []
            for l in range(nv_actual):
                bits = u(x, v_off + l * 28 + 12)
                direction = Vector(
                    [(((bits >> shift) + sign) % (sign * 2) - sign) / (sign - 1) for shift, sign in [(0, 1024), (11, 1024), (22, 512)]]
                )
                normals.append(direction.normalized() if direction.length > 1e-6 else Vector((0, 0, 1)))
            for poly in mesh.polygons:
                poly.use_smooth = True
            mesh.normals_split_custom_set_from_vertices(normals)
            uv_layer = mesh.uv_layers.new()
            for loop in mesh.loops:
                u1, u2 = uv[loop.vertex_index]
                uv_layer.data[loop.index].uv = (u1, 1.0 - u2)

            ob = bpy.data.objects.new(mesh.name, mesh)
            scene.collection.objects.link(ob)
            ob.parent = nodes[b_idx]
            mesh.materials.append(mats[m_idx])
            mesh_entries.append((ob, node_names[b_idx]))
            p += 16 + u(x, p + 4)
        i += 16 + u(x, i + 4)

    return nodes, mesh_entries



rows=list(csv.reader((src/'05_索引/模型节点与骨架.csv').open(encoding='utf-8-sig')))[1:]
nodes,meshes=read_mdl_objects(src/'01_原始资源/data/ms/290/gf_290.mdl',rows,'gf290')
nodes[0].rotation_quaternion=Quaternion((1,0,0),math.pi/2)
bpy.context.view_layer.update()

p=[];uv=[];m=[]
for o,n in meshes:
 mat=o.data.materials[0]
 o['part']=n
 if mat.name.startswith('d0'):
  o.hide_render=True;o.hide_set(True)
 else:
  a=o.data;v=np.array([o.matrix_world@x.co for x in a.vertices]);v[:,2]-=4.04
  t=np.array([f.vertices[:] for f in a.polygons]);p.extend(v[t])
  q=np.array([x.vector[:] for x in a.uv_layers.active.uv]).reshape(-1,3,2);q[:,:,1]=1-q[:,:,1];uv.extend(q)
  m.extend([0 if mat.name.startswith('body1') else 1 if mat.name.startswith('body2') else 2]*len(t))
for ob in nodes:ob['part']=ob.name[6:]
np.savez('source.npz',p=p,uv=uv,m=m)
print('STATS',len(p),np.bincount(m),np.min(p,axis=(0,1)),np.max(p,axis=(0,1)),[o.name for o in nodes[:8]])
bpy.ops.wm.save_as_mainfile(filepath=str(Path('source.blend').resolve()),compress=True)
