"""Reopen YF-29 06 and check mounts, framing, contact and manual controls."""
import bpy
from mathutils import Vector, Quaternion, Matrix
import numpy as np
s = bpy.context.scene
cam = s.camera
objs = s.objects
g = [o for o in objs if o.name.startswith('mg_290_') and o.type == 'EMPTY']
b = [o for o in objs if o.name.startswith('mb_290_') and o.type == 'EMPTY']
w = [o for o in objs if o.name.startswith('we_290_') and o.type == 'EMPTY']


def children(n):
    return [o for o in n.children if o.type == 'MESH']


def pts(o, inv=Matrix.Identity(4)):
    m = np.asarray(inv @ o.matrix_world)
    v = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
    o.data.vertices.foreach_get('co', v)
    return v.reshape((-1, 3)) @ m[:3, :3].T + m[:3, 3]
air = [o for o in objs if o.name.startswith('mf_290_') and o.type == 'EMPTY']
batches = [air, g, b]


def pack(fr):
    return air if fr <= 150 else g if fr <= 215 else b


def node(row, tail):
    return next((n for n in row if n.name.endswith('_' + tail)))
from mathutils.bvhtree import BVHTree


def wall(ob):
    return BVHTree.FromPolygons([ob.matrix_world @ v.co for v in ob.data.vertices], [tuple(poly.vertices) for poly in ob.data.polygons], all_triangles=True)


def intervals(seq):
    a = []
    for v in sorted(set(seq)):
        if a and v == a[-1][1] + 1:
            a[-1][1] = v
        else:
            a.append([v, v])
    return a
from collections import defaultdict
visible = {tuple((n.name for n in row[:1])): [o for n in row for o in children(n)] for row in batches}
assert len(bpy.data.images) == 12 and all((im.packed_file for im in bpy.data.images))
assert not bpy.utils.blend_paths(absolute=False, packed=False)
assert all((not o.hide_render for n in w for o in children(n)))
assert sum((len(v) for v in visible.values())) + sum((len(children(n)) for n in w)) == len([o for o in s.objects if o.type == 'MESH'])
upper = []

# Check every rendered frame. Contact is expected inside the folded housing.
for r, first, last in zip(batches, [1, 151, 216], [150, 215, 300]):
    s.frame_set(first)
    boom = node(r, 'se2')
    mov = [o for o in boom.children_recursive if o.type == 'MESH']
    body = [m for n in r for m in children(n) if m not in mov]
    walls = {o: wall(o) for o in body}
    wings = [o for i in (38, 47) for o in b[i].children_recursive if o.type == 'MESH']
    contact = defaultdict(list)
    edge = []
    for f in range(first, last + 1):
        s.frame_set(f)
        if r == b:
            for other in wings:
                walls[other] = wall(other)
        assert not any((not d.driver.is_valid for o in mov for d in (o.parent.animation_data.drivers if o.parent.animation_data else [])))
        assert np.max(abs(np.asarray(w[0].matrix_world) - np.asarray(node(r, 'r_buki_fix').matrix_world))) < 1e-05
        assert all((o.hide_render == o.hide_viewport == (r != rig) for rig in batches for o in visible[rig[0].name,]))
        for side, mu in [('r', 'sub_06_fix'), ('l', 'sub_05_fix')]:
            barrel = node(r, side + '_cannon')
            socket = node(r, mu)
            assert socket.parent == barrel
            assert (socket.matrix_world.translation - barrel.matrix_world @ socket.location).length < 0.0001
            axis = socket.matrix_world.to_3x3() @ Vector((0, 0, 1))
            assert abs(axis.length - 1) < 0.0001
        for o in mov:
            a = wall(o)
            for other, t in walls.items():
                overlap = a.overlap(t)
                if overlap:
                    contact[o.parent.name[7:], other.parent.name[7:]].append(f)
        if 61 <= f <= 150 or 216 <= f <= 263:
            chosen = mov
        else:
            chosen = body + mov + [o for n in w for o in children(n)]
        inv = cam.matrix_world.inverted()
        pts2 = np.vstack([pts(o, inv) for o in chosen])
        margins = 0.5 - np.max(abs(pts2[:, :2]), axis=0) / (cam.data.ortho_scale * np.array([1, 0.625]))
        edge.append(np.min(margins))
    assert min(edge) > 0.03
    print('first frame', first, 'minimum margin', round(min(edge), 4))
    for pair, frames in contact.items():
        if pair[0] == 'se2' and pair[1] in ('mune', 'se1'):
            continue
        assert all((f <= 18 or 138 <= f <= 162 or 216 <= f <= 234 for f in frames)), (pair, frames)
        assert pair[1] in ('se1', 'mune', 'l_sune', 'r_sune', 'l_kakato_cover', 'r_kakato_cover', 'se1_l_wing_body_decal'), pair
print('All 300 frames passed. Sockets and framing checked.')

# Check the full-travel controls against the surrounding stationary meshes.
for rig, f in zip(batches, [50, 200, 270]):
    s.frame_set(f)
    mov = [o for o in node(rig, 'se3').children_recursive if o.type == 'MESH'] + children(node(rig, 'se3'))
    body = [m for n in rig for m in children(n) if m not in mov and n != node(rig, 'se2')]
    walls = {o: wall(o) for o in body}

    def contacts():
        hits = set()
        for o in mov:
            tree = wall(o)
            for other, t in walls.items():
                if tree.overlap(t):
                    hits.add(other.parent.name[7:])
        return hits
    for pit in [5, 13, 19, 25]:
        bad = {}
        for a in range(-55, 56, 5):
            s['1 手动控制'] = True
            s['2 展开进度'] = 1.0
            s['3 水平转向'] = float(a)
            s['4 炮口仰角'] = float(pit)
            s.update_tag()
            s.frame_set(f)
            assert abs(cam.data['azimuth'] - a) < 0.01
            for part in contacts():
                bad.setdefault(part, []).append(a)
        assert not bad, (f, pit, bad)
    print('92 manual full-travel settings clear at frame', f)
