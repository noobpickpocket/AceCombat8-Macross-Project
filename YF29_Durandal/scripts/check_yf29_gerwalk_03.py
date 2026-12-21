"""Check the Blender 5.3 study built from the supplied 02 scene. No file is saved."""
import hashlib

import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree


def fingerprint():
    h = hashlib.sha256()
    objects = sorted((o for o in bpy.context.scene.objects if o.type == 'MESH'),key=lambda o:o.name)
    for obj in objects:
        h.update(obj.name.encode())
        mesh = obj.data
        for collection, prop, dtype, width in [(mesh.vertices,'co','<f4',3),
                                                 (mesh.edges,'vertices','<i4',2),
                                                 (mesh.loops,'vertex_index','<i4',1),
                                                 (mesh.polygons,'loop_total','<i4',1)]:
            data = np.empty(len(collection)*width,dtype=dtype)
            collection.foreach_get(prop,data)
            h.update(len(data).to_bytes(8,'little'))
            h.update(data.tobytes())
    print('Meshes',len(objects),'vertices',sum(len(o.data.vertices) for o in objects),'faces',sum(len(o.data.polygons) for o in objects))
    return h.hexdigest()


def coordinates(obj):
    a = np.empty(len(obj.data.vertices)*3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(float)


def bounds(objects):
    pts = np.array([o.matrix_world @ Vector(p) for o in objects for p in o.bound_box])
    return pts.min(axis=0), pts.max(axis=0)


def surfaces(objects):
    points, faces = [], []
    for obj in objects:
        base = len(points)
        points.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        faces.extend(tuple(base + i for i in p.vertices) for p in obj.data.polygons)
    return BVHTree.FromPolygons(points, faces)


def check_clearance(parts, frame):
    # Include the animated rifle's current transform on every frame.
    weapon = parts['GUN-Rifle']
    low, high = bounds(weapon)
    rifle = None
    for side in 'LR':
        for limb in ('ARM_LOWER.', 'LEG_UPPER.', 'LEG_LOWER.'):
            name = limb + side
            objects = parts[name]
            a, b = bounds(objects)
            if (a > high).any() or (b < low).any():
                continue
            if rifle is None:
                rifle = surfaces(weapon)
            assert not rifle.overlap(surfaces(objects)), (frame, name)


def main():
    scene = bpy.context.scene
    arm = scene.objects['YF-29  |  F to G']
    digest = fingerprint()
    print('Mesh digest', digest)
    assert digest == '65e6e895218a35603e86d9c4d501030ea943c6fbef48bd6b9c792e3ef1c85c22'
    assert (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 192, 24)
    assert len(scene.objects) == 206 and len(arm.data.bones) == 58
    for name, size in [('Gunpod 4096 | armor and markings', (4096, 1536)),
                       ('panel joints and access plates 2048', (2048, 2048))]:
        image = bpy.data.images['YF-29 | ' + name]
        assert image.packed_file and tuple(image.size) == size
    parts = {}
    for obj in arm.children_recursive:
        if obj.type == 'MESH' and obj.parent and obj.parent.parent_type == 'BONE':
            label = obj.parent.parent_bone.rsplit('_',1)[0].removeprefix('Bone.')
            parts.setdefault(label, []).append(obj)
    fist, = parts['ARM_HAND.R']
    assert len(fist.data.vertices) == 5012
    soles = {label: [(o, coordinates(o)) for o in parts[label]]
             for side in 'LR' for label in ('FOOT_FRONT.'+side,'FOOT_BACK.'+side)}
    gun = arm.pose.bones['Bone.GUN-Rifle_66']
    scene.frame_set(1)
    handle = (arm.matrix_world @ gun.matrix).inverted() @ Vector((.318, 8.066, 8.62))

    def grip_error():
        palm = fist.matrix_world @ Vector((-.266, 0, -1.261))
        return (arm.matrix_world @ gun.matrix @ handle - palm).length

    def low(obj, points):
        z = np.asarray(obj.matrix_world)[2]
        return np.min(points @ z[:3]) + z[3]

    height_error = drift = slip = 0
    clearance = 1e9
    reference = {}
    for f in range(1,193):
        scene.frame_set(f)
        check_clearance(parts, f)
        for name, pieces in soles.items():
            gap = min(low(o, v) for o,v in pieces) + .25
            clearance = min(clearance, gap)
            if f < 164:
                continue
            height_error = max(height_error, abs(gap))
            for o,v in pieces:
                m = np.asarray(o.matrix_world).copy()
                delta = m - reference.setdefault(o.name, m)
                shift = v @ delta[:3,:3].T + delta[:3,3]
                drift = max(drift, np.linalg.norm(shift,axis=1).max())
        if f >= 124:
            slip = max(slip, grip_error())

    print('Sole minimum clearance, height error and vertex drift:',clearance,height_error,drift)
    print('Maximum grip offset:',slip)
    assert clearance >= -1e-4 and height_error < 1e-4 and drift < 1e-4
    assert slip < 1e-4
    for name in ('ARM_HAND.R','ARM_LOWER.R'):
        scene.frame_set(192)
        joint = arm.pose.bones[parts[name][0].parent.parent_bone]
        start = gun.head.copy()
        saved = joint.rotation_quaternion.copy()
        joint.rotation_quaternion = saved @ Quaternion((1,0,0), .36)
        bpy.context.view_layer.update()
        motion = (gun.head - start).length
        print(name, 'test motion:', motion, 'grip offset:',grip_error())
        assert motion > .001 and grip_error() < 1e-4
        joint.rotation_quaternion = saved
        bpy.context.view_layer.update()
    print('PASS')


if __name__ == '__main__':
    main()
