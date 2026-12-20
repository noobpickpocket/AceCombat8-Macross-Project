"""Check the saved YF-29 05 scene in Blender 5.3, without modifying the file."""
import bpy
from mathutils.bvhtree import BVHTree
import numpy as np
s = bpy.context.scene
cam = s.camera
objs = s.objects
g = [o for o in objs if o.name.startswith('mg_290_') and o.type == 'EMPTY']
b = [o for o in objs if o.name.startswith('mb_290_') and o.type == 'EMPTY']
w = [o for o in objs if o.name.startswith('we_290_') and o.type == 'EMPTY']

def children(n):
    return [o for o in n.children if o.type == 'MESH']
assert s.frame_start == 1 and s.frame_end == 240 and (s.render.fps == 30)
assert (len(g), len(b), len(w)) == (136, 130, 8)
assert len([i for i in bpy.data.images if i.source == 'FILE']) == 12
assert all((i.packed_file for i in bpy.data.images if i.source == 'FILE'))
print('packed', len(bpy.data.images))
packs = [[m for node in ns for m in children(node)] for ns in (g, b, w)]
assert sum(map(len, packs)) == len([o for o in objs if o.type == 'MESH'])
print('mesh counts', list(map(len, packs)))
local = {}
for o in sum(packs, []):
    co = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
    o.data.vertices.foreach_get('co', co)
    local[o] = co.reshape(-1, 3)
margins = []
err = []
poses = []
cmp = []
holds = {}
for f in range(1, 241):
    s.frame_set(f)
    if f <= 15 or 35 <= f <= 56:
        state = np.array([o.matrix_world for o in g + w + [cam]])
        key = 15 if f <= 15 else 35
        holds.setdefault(key, state)
        assert np.max(abs(state - holds[key])) < 1e-05, f
    snap = g[75] if f <= 180 else b[66]
    assert snap.name.endswith('r_buki_fix') and snap.parent.name.endswith('r_te')
    err.append(np.max(abs(np.array(w[0].matrix_world) - np.array(snap.matrix_world))))
    mat = np.asarray(cam.matrix_world.inverted())
    coords = []
    for i, objects in enumerate(packs):
        hidden = i == (1 if f <= 180 else 0)
        for o in objects:
            assert o.hide_render == o.hide_viewport == hidden, (f, o.name)
            if hidden:
                continue
            m = mat @ np.array(o.matrix_world)
            coords.append(local[o] @ m[:3, :3].T + m[:3, 3])
    v = np.vstack(coords)
    assert np.min(-v[:, 2]) > cam.data.clip_start and np.max(-v[:, 2]) < cam.data.clip_end
    margins.append(0.5 - np.max(abs(v[:, :2]), axis=0) / (cam.data.ortho_scale * np.array([1, 0.75])))
    if 15 <= f <= 35:
        poses.append(np.array([o.matrix_world for o in g + w]))
    if 57 <= f <= 157 and (f - 57) % 5 == 0:
        cmp.append(np.max(abs(np.array([o.matrix_world for o in g + w]) - poses[(f - 57) // 5])))
print('grip max', max(err), 'repeat max', max(cmp), 'margin min', np.min(margins, axis=0), np.argmin(margins, axis=0) + 1)
assert len(cmp) == 21
assert max(err) < 1e-05 and max(cmp) < 1e-05 and (np.min(margins) > 0.025)

def tree(ids):
    """Build a small world-space surface tree for the selected rigid groups."""
    p = []
    fs = []
    for i in ids:
        for o in children(g[i]):
            n = len(p)
            p.extend((o.matrix_world @ v.co for v in o.data.vertices))
            fs.extend((tuple((n + l for l in f.vertices)) for f in o.data.polygons))
    return BVHTree.FromPolygons(p, fs, all_triangles=True)
for f in range(57, 158):
    s.frame_set(f)
    assert tree([10]).overlap(tree([15])), ('nose gap', f)
    assert tree([5, 100, 117]).overlap(tree([6, 7, 9, 10, 15])), ('torso gap', f)
print('Verified the two joints across 101 frames, all holds, grip and framing across 240 frames.')
