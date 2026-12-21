"""Build a local YF-29 G to B animation in Blender 5.3.

Run in a new background Blender process, with the supplied YF29 directory
and a new output .blend path following --. See YF29_BATTROID_05.md.
"""
import bpy, math, sys, csv, struct
from pathlib import Path
from mathutils import Vector, Quaternion, Matrix
import numpy as np
root = Path(sys.argv[sys.argv.index('--') + 1])
out = Path(sys.argv[sys.argv.index('--') + 2]).absolute()
if out.exists():
    raise FileExistsError(out)
if not bpy.app.background:
    raise RuntimeError('Run this file in a fresh background session.')
base = root / '01_原始资源/data'
ms = base / 'ms/290'
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
rows = list(csv.reader((root / '05_索引/模型节点与骨架.csv').open(encoding='utf-8-sig')))[1:]


def unpack(x, i, fmt):
    return struct.unpack_from('>' + fmt, x, i)


def u(x, i):
    return unpack(x, i, 'I')[0]


def read_mdl(name):
    """Rebuild each draw group with its UVs and packed normals under the original transform hierarchy."""
    x = ((ms if name.startswith('m') else base / 'weapon') / (name + '.mdl')).read_bytes()
    # Resolve material texture references from the local PNG export.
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
    # Each group carries a material ID and a rigid node index.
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
        assert len(nodes) == int(row[1])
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
            nf = unpack(x, h + 10, 'H')[0]
            f = h + unpack(x, h + 18, 'H')[0]
            v = h + unpack(x, h + 26, 'H')[0]
            assert x[h + 2:h + 4] == b'\x06\x06'
            indices = unpack(x, f, str(nf) + 'H')
            assert nf % 3 == 0
            # Skip padding at the end of the vertex stream.
            nv = 1 + max(indices)
            verts = [unpack(x, v + l * 28, '3f') for l in range(nv)]
            uv = [unpack(x, v + l * 28 + 24, '2e') for l in range(nv)]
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


def quat(x, i):
    """Reconstruct the fourth quaternion component, then reorder XYZW to WXYZ."""
    key = int.from_bytes(x[i:i + 6], 'big')
    abc = [((key >> n & 32767) - 16383.5) / 23169.77 for n in (32, 17, 2)]
    abc.insert(key & 3, (-1 if key >> 47 else 1) * math.sqrt(max(0, 1 - sum((c * c for c in abc)))))
    return Quaternion([abc[-1]] + abc[:3]).normalized()


def clips(nodes, filename):
    """Read the constant and sampled rotation and translation tracks for these two EA01 clips."""
    x = (ms / filename).read_bytes()[40:]
    start, n, frames, segments = unpack(x, 12, '4H')
    cr, ct, cs, user, nr, nt, ns = unpack(x, 22, '7H')
    p = 80
    ids = []
    for count, pad in zip([cr, ct, cs, nr, nt, ns], [8, 4, 4, 4, 4, 4]):
        ids.append(unpack(x, p, str(count) + 'H'))
        p += 2 * ((count + pad - 1) // pad * pad)
    assert len(nodes) == n and cs == ns == user == 0
    for j, idx in enumerate(ids[0]):
        nodes[idx].rotation_quaternion = quat(x, 60 + u(x, 60) + 6 * j)
    for j, idx in enumerate(ids[1]):
        nodes[idx].location = unpack(x, 64 + u(x, 64) + 12 * j, '3f')
    result = []
    for a in range(segments):
        off = u(x, 52 + u(x, 52) + 8 * a + 4)
        ff, num = unpack(x, 56 + u(x, 56) + 4 * a, 'HH')
        t = off + nr * 6
        mid = t + nt * 12 + 10 + ((nr + nt) * num + 7) // 8
        assert ff == len(result)
        for k in range(num + 1):
            for j, idx in enumerate(ids[3]):
                nodes[idx].rotation_quaternion = quat(x, off + 6 * j if not k else mid + 6 * (num * j + k - 1))
            for j, idx in enumerate(ids[4]):
                nodes[idx].location = unpack(x, t + 12 * j if not k else mid + 6 * num * nr + 12 * (num * j + k - 1), '3f')
            result.append([(o.location.copy(), o.rotation_quaternion.copy()) for o in nodes])
    assert len(result) == frames
    return result

# Light the meshes separately from the camera background.
s.world = bpy.data.worlds.new('Studio blue')
s.world.use_nodes = True
nodes = s.world.node_tree.nodes
wire = s.world.node_tree.links.new
ambient = nodes.get('Background')
ambient.inputs[0].default_value = (0.52, 0.65, 0.89, 1)
ambient.inputs[1].default_value = 0.68
window = nodes.new('ShaderNodeTexCoord')
dist = nodes.new('ShaderNodeVectorMath')
dist.operation = 'DISTANCE'
wire(window.outputs['Window'], dist.inputs[0])
dist.inputs[1].default_value = (0.49, 0.5, 0)
ramp = nodes.new('ShaderNodeValToRGB')
wire(dist.outputs['Value'], ramp.inputs[0])
ramp.color_ramp.elements[0].color = (0.095, 0.16, 0.23, 1)
ramp.color_ramp.elements[1].position = 0.67
ramp.color_ramp.elements[1].color = (0.005, 0.011, 0.025, 1)
bg = nodes.new('ShaderNodeBackground')
wire(ramp.outputs[0], bg.inputs[0])
mix = nodes.new('ShaderNodeMixShader')
wire(nodes.new('ShaderNodeLightPath').outputs[0], mix.inputs[0])
wire(ambient.outputs[0], mix.inputs[1])
wire(bg.outputs[0], mix.inputs[2])
wire(mix.outputs[0], nodes.get('World Output').inputs[0])


def light(name, p, power, size, color):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy = power
    data.shape = 'DISK'
    data.size = size
    data.color = color
    ob = bpy.data.objects.new(name, data)
    s.collection.objects.link(ob)
    ob.location = p
    ob.rotation_euler = (Vector((0, 0, 14)) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
light('Key', (-21, -24, 43), 29000, 17, (1, 0.92, 0.84))
light('Fill', (19, -18, 20), 16200, 15, (0.7, 0.85, 1))
light('Rim', (2, 18, 36), 38000, 12, (0.68, 0.86, 1))
light('Bounce', (-10, -9, -4), 5500, 19, (0.8, 0.9, 1))
s.render.engine = 'CYCLES'
s.cycles.samples = 96
s.cycles.use_adaptive_sampling = False
s.cycles.max_bounces = 3
s.cycles.sample_clamp_indirect = 1.5
s.cycles.use_denoising = True
s.render.resolution_x = 1440
s.render.resolution_y = 1080
s.render.resolution_percentage = 100
s.render.fps = 30
s.render.image_settings.file_format = 'PNG'
s.render.image_settings.color_mode = 'RGB'
s.view_settings.view_transform = 'AgX'
s.view_settings.look = 'AgX - Medium High Contrast'
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
s.collection.objects.link(cam)
s.camera = cam
cam.data.type = 'ORTHO'


def shot(a, e, pt, width):
    az = math.radians(a)
    el = math.radians(e)
    dr = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = Vector(pt) + dr * 70
    cam.rotation_euler = (-dr).to_track_quat('-Z', 'Y').to_euler()
    cam.data.ortho_scale = width

# The weapon is a single shared model across all three shots.
g = read_mdl('mg_290')
b = read_mdl('mb_290')
w = read_mdl('we_290')
for obj in [g[0], b[0]]:
    obj.rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
motion = clips(g, 'mg290_48.anm')

# Seat the original tip against the folding nose. Coordinates are parent-local.
nose_y = [0, 0.02, 0.12, 0.31, 0.56, 0.75, 0.85, 0.83, 0.74, 0.64, 0.54, 0.51, 0.57, 0.72, 0.89, 1.06, 1.01, 0.86, 0.63, 0.33, 0]
nose_z = [0, 0, 0, 0, 0.02, 0.06, 0.09, 0.06, 0.02, 0.02, 0.03, 0.06, 0.1, 0.13, 0.11, 0.03, 0, 0.02, 0.05, 0.06, 0]
for tick, (pose, dy, dz) in enumerate(zip(motion, nose_y, nose_z)):
    pose[15][0].y += dy * 1.19 + 0.065 + max(0, 1 - abs(dy - 0.54) * 4) * 0.18
    pose[15][0].z += dz + 0.025 - max(0, 1 - abs(tick - 1) / 2) * 0.085
    # Reseat the connector and compensate its child to preserve the arm motion.
    delta = pose[6][0].normalized() * 0.35
    delta -= Vector((0, 0.075, -0.017)) * max(0, 1 - abs(tick - 16) / 3)
    pose[6] = (pose[6][0] - delta, pose[6][1])
    pose[7] = (pose[7][0] + pose[6][1].inverted() @ delta, pose[7][1])
post = clips(b, 'mb290_47.anm')
assert len(motion) == 21 and len(post) == 101
assert g[75].name.endswith('r_buki_fix') and b[66].name.endswith('r_buki_fix')

# Switch the socket and mesh visibility together at the cut to the B shot.
for o in [*g, *b]:
    if o.name.endswith('r_buki_fix'):
        c = w[0].constraints.new('COPY_TRANSFORMS')
        c.target = o
        for frame, mix in [(1, 0), (180, 0), (181, 1)]:
            c.influence = mix if o == b[66] else 1 - mix
            c.keyframe_insert(data_path='influence', frame=frame)
for batch in [g, b]:
    for obj in batch[0].children_recursive:
        if obj.type != 'MESH':
            continue
        for frame, mix in [(1, 0), (180, 0), (181, 1)]:
            obj.hide_render = obj.hide_viewport = bool(mix) if batch is g else not bool(mix)
            for prop in ('hide_render', 'hide_viewport'):
                obj.keyframe_insert(data_path=prop, frame=frame)


def apply(batch, takes):
    for j, o in enumerate(batch):
        prev = None
        for f, pose in takes:
            pos, q = pose[j]
            q = q.copy()
            if prev and q.dot(prev) < 0:
                q.negate()
            prev = q
            o.rotation_quaternion = q
            o.location = pos
            for prop in ['rotation_quaternion', 'location']:
                o.keyframe_insert(data_path=prop, frame=f)

# Sample each source pose again on the slow timeline, five frames apart.
apply(g, [(15 + i, p) for i, p in enumerate(motion)] + [(56, motion[-1])] + [(57 + 5 * i, p) for i, p in enumerate(motion)])
apply(b, [(181 + i, p) for i, p in enumerate(post)])
camera_keys = [
    (1, 49, 10, 0, 13.1, 48),
    (19, 49, 10, 0, 13.1, 48),
    (26, 49, 10, 1, 14, 48),
    (35, 49, 10, 2.7, 12.16, 48),
    (56, 49, 10, 2.7, 12.16, 48),
    (57, 61, -9, 0, 12.5, 48),
    (82, 64, -5, 0, 13, 48),
    (112, 54, 8, 1.35, 14.3, 48),
    (144, 39, 7, 2.6, 13.8, 48),
    (157, 32, 7, 2.9, 12.1, 48),
    (180, 23, 7, 3, 12.1, 48),
    (181, 46, 5, 2.5, 13.4, 45),
    (241, 7, 7, 1.1, 13.3, 45),
]
for f, a, e, y, z, width in camera_keys:
    shot(a, e, (0, y, z), width)
    for prop in ('location', 'rotation_euler'):
        cam.keyframe_insert(data_path=prop, frame=f)
    cam.data.keyframe_insert(data_path='ortho_scale', frame=f)
s.frame_start = 1
s.frame_end = 240
for f, name in [(1, 'GERWALK'), (15, '30 fps'), (35, 'BATTROID'), (57, '1/5 speed'), (157, 'End of fold'), (181, 'B | mb290_47')]:
    s.timeline_markers.new(name, frame=f)
s.sync_mode = 'FRAME_DROP'

# Hard cuts must stay atomic even when evaluating between frames.
for obj in [w[0], cam, cam.data, *g]:
    for curve in obj.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for key in curve.keyframe_points:
            if key.co.x in (56, 180):
                key.interpolation = 'CONSTANT'

# Show the camera framing with textures when the project opens.
for ar in bpy.context.screen.areas:
    if ar.type == 'VIEW_3D':
        sp = ar.spaces.active
        sp.overlay.show_overlays = False
        sp.region_3d.view_perspective = 'CAMERA'
        sp.shading.color_type = 'TEXTURE'
        sp.shading.light = 'FLAT'
s.frame_set(1)
s.render.filepath = '//YF29_05_frames/'
note = bpy.data.texts.new('说明 05 | G to B')
note.from_string('YF-29 05  /  GERWALK → BATTROID\n1–56 原速，动作在 15–35。57–180 五倍慢放。181–240 独立 B 姿势镜头。\n原始模型 mg_290、mb_290 和 we_290。动作 mg290_48、mb290_47。\n右手 r_buki_fix 驱动枪。节点用 Blender 空物体保留。局部调整机鼻与胸腰连接件位置。\n空格播放，左右方向键逐帧检查。原贴图已打包。\n空中动作，末镜头独立切换。源文件未修改。')
bpy.ops.file.pack_all()
assert len(g) == 136 and len(b) == 130 and (len(w) == 8)
assert not out.exists()
bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
