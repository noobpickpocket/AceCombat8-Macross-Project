"""Build the 06 turret demo in a fresh Blender 5.3 background session.

Open the saved 05 scene with -b and pass the local YF29 reference folder
and a new output path after --. The previous .blend is never overwritten.
"""
import csv, math, struct, sys
from pathlib import Path
import bpy
from mathutils import Vector, Quaternion
import numpy as np
if not bpy.app.background:
    raise RuntimeError('Run with blender -b using the saved 05 scene.')
args = sys.argv[sys.argv.index('--') + 1:]
if len(args) != 2:
    raise ValueError('Expected a YF29 source directory and a new .blend path')
root = Path(args[0]).resolve()
out = Path(args[1]).resolve()
if out.exists():
    raise FileExistsError(out)
s = bpy.context.scene
cam = s.camera
objs = s.objects
g = [o for o in objs if o.name.startswith('mg_290_') and o.type == 'EMPTY']
b = [o for o in objs if o.name.startswith('mb_290_') and o.type == 'EMPTY']
w = [o for o in objs if o.name.startswith('we_290_') and o.type == 'EMPTY']


def children(n):
    return [o for o in n.children if o.type == 'MESH']
assert (len(g), len(b), len(w)) == (136, 130, 8)

# Take independent snapshots of the two hand-held poses.
s.frame_set(1)
for n in g:
    n.animation_data_clear()
s.frame_set(200)
for n in b:
    n.animation_data_clear()
for o in [cam, cam.data, *w]:
    o.animation_data_clear()
w[0].constraints.clear()
s.timeline_markers.clear()
base = root / '01_原始资源/data'
ms = base / 'ms/290'
rows = list(csv.reader((root / '05_索引/模型节点与骨架.csv').open(encoding='utf-8-sig')))[1:]


def unpack(x, i, fmt):
    return struct.unpack_from('>' + fmt, x, i)


def u(x, i):
    return unpack(x, i, 'I')[0]


def read_mdl(name):
    x = ((ms if name.startswith('m') else base / 'weapon') / (name + '.mdl')).read_bytes()
    t = x.index(b' XET')
    textures = [x[k:k + 260].split(b'\x00')[0].decode() for k in range(t + 16, t + 16 + u(x, t + 4), 260)]
    mats = []
    i = 60
    for j in range(u(x, 40)):
        tex = textures[u(x, i + 424)]
        mat = bpy.data.materials.new(name + '_' + str(j))
        mat.use_nodes = True
        bs = mat.node_tree.nodes.get('Principled BSDF')
        node = mat.node_tree.nodes.new('ShaderNodeTexImage')
        png = next((root / '03_PNG').rglob(tex[:-4] + '.png'))
        node.image = bpy.data.images.load(str(png), check_existing=True)
        node.location = (-510, 210)
        link = mat.node_tree.links.new
        link(node.outputs[0], bs.inputs['Base Color'])
        bs.inputs['Metallic'].default_value = 0.31
        bs.inputs['Roughness'].default_value = 0.36
        if b'decal' in x[i:i + 64]:
            link(node.outputs[1], bs.inputs['Alpha'])
        if b'light' in x[i:i + 64]:
            link(node.outputs[0], bs.inputs['Emission Color'])
            bs.inputs['Emission Strength'].default_value = 1.3
        mats.append(mat)
        i += 16 + u(x, i - 12)
    a = x.index(b'HMTA')
    binds = {unpack(x, a + 36 + 32 * j, 'H')[0]: unpack(x, a + 38 + 32 * j, 'HH') for j in range(u(x, a + 8))}
    nodes = []
    for row in rows:
        if row[0] != name + '.mdl':
            continue
        o = bpy.data.objects.new(name + '_' + row[2], None)
        s.collection.objects.link(o)
        o.empty_display_size = 0.1
        o.rotation_mode = 'QUATERNION'
        o.location = list(map(float, row[11:14]))
        o.rotation_quaternion = list(map(float, [row[10]] + row[7:10]))
        o.scale = list(map(float, row[14:17]))
        if int(row[3]) >= 0:
            o.parent = nodes[int(row[3])]
        nodes.append(o)
    i = x.index(b'2HMG')
    cnt = u(x, i + 8)
    i += 16
    for j in range(cnt):
        m, b = binds[j]
        p = i + 96
        for k in range(u(x, i + 8)):
            h = p + 16
            nv, nf = unpack(x, h + 6, 'IH')
            f = h + unpack(x, h + 18, 'H')[0]
            v = h + unpack(x, h + 26, 'H')[0]
            assert x[h + 2:h + 4] == b'\x06\x06'
            nv = 1 + max(unpack(x, f, str(nf) + 'H'))
            verts = [unpack(x, v + l * 28, '3f') for l in range(nv)]
            uv = [unpack(x, v + l * 28 + 24, '2e') for l in range(nv)]
            indices = unpack(x, f, str(nf) + 'H')
            assert max(indices) < nv, (i, j, nv, nf, max(indices))
            faces = [indices[l:l + 3] for l in range(0, nf - 2, 3)]
            assert np.max(np.abs(verts)) < 30, (j, nv, verts[-1])
            mesh = bpy.data.meshes.new(x[i + 16:i + 48].split(b'\x00')[0].decode())
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            normals = []
            for l in range(nv):
                bits = u(x, v + l * 28 + 12)
                direction = Vector([(((bits >> shift) + sign) % (sign * 2) - sign) / (sign - 1) for shift, sign in [(0, 1024), (11, 1024), (22, 512)]])
                normals.append(direction.normalized())
            for polygon in mesh.polygons:
                polygon.use_smooth = True
            mesh.normals_split_custom_set_from_vertices(normals)
            layer = mesh.uv_layers.new()
            for loop in mesh.loops:
                a1, a2 = uv[loop.vertex_index]
                layer.data[loop.index].uv = (a1, 1 - a2)
            ob = bpy.data.objects.new(mesh.name, mesh)
            s.collection.objects.link(ob)
            ob.parent = nodes[b]
            mesh.materials.append(mats[m])
            p += 16 + u(x, p + 4)
        i += 16 + u(x, i + 4)
    return nodes

# Add the original fighter hierarchy to the two poses.
air = read_mdl('mf_290')
air[0].rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
bpy.context.view_layer.update()


def shot(a, e, pt, width):
    az = math.radians(a)
    el = math.radians(e)
    dr = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = Vector(pt) + dr * 70
    cam.rotation_euler = (-dr).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = width
s.render.resolution_x = 1440
s.render.resolution_y = 900
s.render.resolution_percentage = 100
s.render.fps = 30
s.cycles.samples = 72
s.render.image_settings.color_mode = 'RGB'
s.render.filepath = '//YF29_06_frames/'
s.frame_start = 1
s.frame_end = 300
s.name = 'YF-29  |  06  •  Twin cannon'
batches = [air, g, b]
spans = [(1, 150), (151, 215), (216, 300)]


def stepped(obj):
    for curve in obj.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for k in curve.keyframe_points:
            k.interpolation = 'CONSTANT'

# Switch visibility and the shared gun mount on the same frame.
for i, rig in enumerate(batches):
    for n in rig:
        for obj in children(n):
            obj.animation_data_clear()
            for j, (a, z) in enumerate(spans):
                obj.hide_render = obj.hide_viewport = i != j
                obj.keyframe_insert(data_path='hide_render', frame=a)
                obj.keyframe_insert(data_path='hide_viewport', frame=a)
    mount = w[0].constraints.new('COPY_TRANSFORMS')
    mount.name = ['F | belly', 'G | right hand', 'B | right hand'][i]
    mount.target = next((n for n in rig if n.name.endswith('_r_buki_fix')))
    for j, (a, z) in enumerate(spans):
        mount.influence = float(i == j)
        mount.keyframe_insert(data_path='influence', frame=a)
stepped(w[0])
for o in list(s.objects):
    if o.type != 'LIGHT':
        continue
    z0 = o.location.z
    for f, dz in [(1, -13), (151, 2), (216, 5)]:
        o.location.z = z0 + dz
        o.keyframe_insert(data_path='location', frame=f)
    stepped(o)
s['1 手动控制'] = False
s.id_properties_ui('1 手动控制').update(description='启用后，直接使用下面三项参数控制当前形态的双炮。关闭则跟随演示。')
params = [('2 展开进度', 1.0, 0.0, 1.0, '从折叠到完全升起，包含伸管与复位'), ('3 水平转向', 0.0, -55.0, 55.0, '单位为度。F、G 形态左右各 55°，B 形态左右各 10°'), ('4 炮口仰角', 10.0, 5.0, 25.0, '单位为度。F 为 5–25°，G 为 5–18°，B 为 13–25°')]
for p, default, lo, hi, tip in params:
    s[p] = default
    s.id_properties_ui(p).update(default=default, min=lo, max=hi, description=tip)


def drv(o, key, idx, expr, bindings):
    fc = o.driver_add(key, idx) if idx is not None else o.driver_add(key)
    d = fc.driver
    d.type = 'SCRIPTED'
    for name, (owner, prop) in bindings.items():
        v = d.variables.new()
        v.name = name
        v.type = 'SINGLE_PROP'
        t = v.targets[0]
        t.id_type = 'SCENE' if owner == s else 'CAMERA' if owner == cam.data else 'OBJECT'
        t.id = owner
        t.data_path = '["' + prop + '"]'
    d.expression = expr

# Key only the demonstration. Scene properties remain editable at every frame.
auto = ['travel', 'azimuth', 'pitch']
performance = [
    (1, 0, 0, 7),
    (10, 0, 0, 7),
    (29, 0.46, 0, 7),
    (50, 1, 0, 7),
    (60, 1, 0, 7),
    (79, 1, 31, 14),
    (87, 1, 31, 14),
    (104, 1, -20, 8),
    (114, 1, 0, 7),
    (119, 1, 0, 7),
    (143, 0, 0, 7),
    (150, 0, 0, 7),
    (151, 0, 0, 9),
    (157, 0, 0, 9),
    (187, 1, 0, 9),
    (202, 1, 20, 15),
    (215, 1, 0, 10),
    (216, 0, 0, 12),
    (225, 0, 0, 12),
    (260, 1, 0, 12),
    (268, 1, 0, 12),
    (285, 1, 10, 18),
    (300, 1, 0, 12),
]
for f, dep, yaw, pit in performance:
    for name, val in zip(auto, [dep, yaw, pit]):
        cam[name] = float(val)
        cam.keyframe_insert(data_path='["' + name + '"]', frame=f)
for name, (manual, *_) in zip(auto, params):
    cam.data[name] = 0.0
    drv(cam.data, '["' + name + '"]', None, 'slider if m else action', dict(m=(s, '1 手动控制'), slider=(s, manual), action=(cam, name)))


# Keep the turret level as the boom rises. Rotate the carriage and slide original covers.

def rig_cannons(rig, idx, rise, rest):
    boom, rack = (rig[idx], rig[idx + 1])
    assert boom.name.endswith('_se2') and rack.name.endswith('_se3')
    boom.rotation_mode = 'XYZ'
    rack.rotation_mode = 'XYZ'
    init = boom.rotation_euler.x
    bind = {'d': (cam.data, 'travel'), 'h': (cam.data, 'azimuth'), 'v': (cam.data, 'pitch')}
    lift = 'min(1,d/0.86)'
    slide = 'max(0,(d-0.42)/0.58)'
    turn = 'max(0,(d-0.82)/0.18)'
    pitch = lift
    if rig is b:
        lift = 'min(1,max(0,(d-0.13)/0.73))'
        pitch = lift
        for i, side in [(38, -1), (47, 1)]:
            rig[i].rotation_mode = 'XYZ'
            drv(rig[i], 'delta_rotation_euler', 2, f'radians({side * 4.5})*max(0,min(1,d/0.10,(0.58-d)/0.22))', bind)
    for_curve = lambda u: f'(0.5-0.5*cos(pi*({u})))'
    lift, slide, turn, pitch = map(for_curve, [lift, slide, turn, pitch])
    limit = 'max(-10,min(h,10))' if rig is b else 'h'
    aim = 'max(13,v)' if rig is b else 'min(18,v)' if rig is g else 'v'
    drv(boom, 'rotation_euler', 0, f'{init}+radians({rise})*{lift}', bind)
    drv(rack, 'delta_rotation_euler', 0, f'-radians({rise + rest})*{lift}', bind)
    drv(rack, 'rotation_euler', 0, f'-radians({aim})*{pitch}', bind)
    drv(rack, 'rotation_euler', 1, f'radians({limit})*{turn}', bind)
    for side in ['l', 'r']:
        for part, offset in [('can_huta', -1.0), ('can_huta2', 0.38), ('cannon', 4.1)]:
            n = next((n for n in rig if n.name.endswith('_' + side + '_' + part)))
            drv(n, 'location', 2, f'{n.location.z}+({offset})*{slide}', bind)
rig_cannons(air, 16, 78, 0)
rig_cannons(g, 22, 66, 15.06)
rig_cannons(b, 24, 134, -31.9)

# The camera cuts at 61, 151, 216 and 264.
camera_keys = [
    (1, 132, 32, 0, 0.3, 42),
    (15, 128, 30, 0, 0.3, 42),
    (49, 109, 18, 1, 2.3, 42),
    (60, 104, 18, 1, 2.3, 42),
    (61, 69, 16, 3.4, 4.3, 24),
    (86, 53, 15, 3, 4.4, 24),
    (110, 43, 22, 3, 4.2, 24),
    (118, 46, 24, 3.6, 4, 24),
    (143, 62, 38, 8.6, 1, 24),
    (150, 63, 38, 8.6, 1, 24),
    (151, 77, 15, 0, 13, 51),
    (180, 60, 11, 0, 13, 51),
    (215, 37, 10, 0, 13, 51),
    (216, 137, 25, 4, 20.5, 37),
    (230, 131, 22, 4, 20.5, 37),
    (259, 97, 8, 3.2, 21, 37),
    (263, 96, 8, 3.2, 21, 37),
    (264, 46, 8, 1.7, 14.2, 55),
    (280, 24, 6, 1.7, 14.2, 55),
    (300, 16, 6, 1.7, 14.2, 55),
]
for f, a, e, y, z, width in camera_keys:
    shot(a, e, (-1 if f >= 216 else 0, y, z), width)
    for prop in ('location', 'rotation_euler'):
        cam.keyframe_insert(data_path=prop, frame=f)
    cam.data.keyframe_insert(data_path='ortho_scale', frame=f)
for obj in [cam, cam.data]:
    for curve in obj.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for k in curve.keyframe_points:
            if k.co.x in (60, 150, 215, 263):
                k.interpolation = 'CONSTANT'
for frame, name in [(1, 'F   /   STOWED'), (10, 'UP'), (50, 'DEPLOYED'), (61, 'TRAVERSE'), (119, 'DOWN'), (151, 'G   /   GERWALK'), (216, 'B   /   BATTROID')]:
    s.timeline_markers.new(name, frame=frame)
for a in bpy.context.screen.areas:
    if a.type == 'PROPERTIES':
        a.spaces.active.context = 'SCENE'
    if a.type == 'VIEW_3D':
        sp = a.spaces.active
        sp.overlay.show_overlays = False
        sp.region_3d.view_perspective = 'CAMERA'
        sp.shading.color_type = 'TEXTURE'
        sp.shading.light = 'STUDIO'
for txt in bpy.data.texts:
    if '说明 05' in txt.name:
        bpy.data.texts.remove(txt)
notes = bpy.data.texts.new('使用说明 | 背部双炮 06')
notes.from_string('YF-29  •  06     背部双炮\n空格播放。时间线 1–150 为 F 形态完整升降，151–215 为 G 形态，216–300 为 B 形态。\n演示使用三个独立定姿。G、B 沿用 05 版，其中的手持枪仍跟随原挂点。\n在右侧场景属性底部展开「自定义属性」，勾选「1 手动控制」，即可拖动另外三项。\n展开进度从 0 到 1。支架先抬升，前后壳错开，炮管向前伸出。只有升到末段才允许转向。\n左右转角上限 F、G 各 55°，B 形态各 10°。仰角 F 5–25°、G 5–18°、B 13–25°。\nB 形态翼根先小幅让位。收回时倒序复位。取消手动控制可恢复演示。\n原有左、右炮口挂点为 sub_05_fix 与 sub_06_fix，局部 +Z 沿炮口方向。\n原有节点 se2、se3 分别用于抬升与回转。镜头上的三条演示曲线通过驱动器控制这些原件。\n这是 Blender 动作预演。自制运动曲线，未接入游戏。')
s.frame_set(1)
bpy.ops.file.pack_all()
assert not out.exists()
bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
