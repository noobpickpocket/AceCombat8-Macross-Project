"""Check the Blender 5.3 study built from the supplied 03 scene. No file is saved."""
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


def rifle_contacts(arm, rifle):
    """Intersect the animated rifle against the evaluated surface of each part."""
    deps = bpy.context.evaluated_depsgraph_get()

    def points(obj):
        evaluated = obj.evaluated_get(deps)
        m = np.asarray(evaluated.matrix_world)
        return coordinates(evaluated) @ m[:3,:3].T + m[:3,3]

    def tree(objects):
        vertices, faces = [], []
        for o in objects:
            base = len(vertices)
            vertices.extend(points(o).tolist())
            faces.extend(tuple(base+j for j in f.vertices) for f in o.data.polygons)
        return BVHTree.FromPolygons(vertices,faces)

    cloud = np.concatenate([points(o) for o in rifle])
    low, high = cloud.min(0), cloud.max(0)
    gun_tree = None
    touching = set()
    for o in arm.children_recursive:
        if o.type != 'MESH' or o in rifle:
            continue
        b = o.evaluated_get(deps)
        m = np.asarray(b.matrix_world)
        box = np.asarray(b.bound_box) @ m[:3,:3].T + m[:3,3]
        if (box.min(0)>high).any() or (box.max(0)<low).any():
            continue
        v = points(o)
        if (v.min(0)>high).any() or (v.max(0)<low).any():
            continue
        if gun_tree is None:
            gun_tree = tree(rifle)
        if gun_tree.overlap(tree([o])):
            touching.add(o.name)
    return touching


def camera_margin(scene, arm):
    cam = scene.camera
    proj = cam.matrix_world.inverted()
    half = .5*cam.data.ortho_scale
    ext = np.array([half, half*scene.render.resolution_y/scene.render.resolution_x])
    deps = bpy.context.evaluated_depsgraph_get()
    margin = 1.
    for obj in arm.children_recursive:
        if obj.type != 'MESH':
            continue
        evaluated = obj.evaluated_get(deps)
        mat = np.array(proj @ evaluated.matrix_world)[:2]
        corners = np.array(evaluated.bound_box)
        candidate = 1-np.abs((corners @ mat[:,:3].T + mat[:,3])/ext).max()
        if candidate < .15:
            coords = coordinates(evaluated)
            candidate = 1-np.abs((coords @ mat[:,:3].T + mat[:,3])/ext).max()
        margin = min(margin,candidate)
    return margin


def main():
    scene = bpy.context.scene
    arm = scene.objects['YF-29  |  F to G']
    digest = fingerprint()
    print('Mesh digest', digest)
    assert digest == '65e6e895218a35603e86d9c4d501030ea943c6fbef48bd6b9c792e3ef1c85c22'
    assert (scene.frame_start, scene.frame_end, scene.render.fps) == (192, 335, 24)
    assert len(scene.objects) == 206 and len(arm.data.bones) == 77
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
    margin = 1.
    offset = 0
    for f in range(192,336):
        scene.frame_set(f)
        margin = min(margin, camera_margin(scene,arm))
        contacts = rifle_contacts(arm,parts['GUN-Rifle'])
        assert contacts == {fist.name}, (f, contacts)
        relative = (arm.matrix_world @ arm.pose.bones['Bone.ARM_HAND.R_39'].matrix).inverted() @ (arm.matrix_world @ gun.matrix)
        if f == 192:
            base = relative.copy()
        offset = max(offset, np.max(np.abs(np.asarray(relative)-np.asarray(base))))
        assert gun.constraints['Grip lock | right hand'].influence == 1
        slip = max(slip,grip_error())
        for name, pieces in soles.items():
            gap = min(low(o, v) for o,v in pieces) + .25
            clearance = min(clearance, gap)
            height_error = max(height_error, abs(gap))
            for o,v in pieces:
                m = np.asarray(o.matrix_world).copy()
                delta = m - reference.setdefault(o.name, m)
                shift = v @ delta[:3,:3].T + delta[:3,3]
                drift = max(drift, np.linalg.norm(shift,axis=1).max())


    print('Sole minimum clearance, height error and vertex drift:',clearance,height_error,drift)
    print('Maximum grip offset:',slip)
    assert clearance >= -1e-4 and height_error < 1e-4 and drift < 1e-4
    print('Grip relative matrix deviation and camera margin:', offset, margin)
    assert slip < 1e-4 and offset < 1e-4 and margin > 0
    for name in ('ARM_HAND.R','ARM_LOWER.R'):
        scene.frame_set(335)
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
