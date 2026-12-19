"""Blender validation for the local YF-29 articulation study. Run on the generated .blend."""
from collections import defaultdict
import math

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def geometry(arm):
    by_joint = defaultdict(list)
    for obj in arm.children_recursive:
        if obj.type == 'MESH' and obj.parent and obj.parent.parent_type == 'BONE':
            joint = obj.parent.parent_bone.rsplit('_', 1)[0].removeprefix('Bone.')
            by_joint[joint].append(obj)
    return by_joint


def build_tree(objects):
    points, faces = [], []
    for obj in objects:
        matrix = obj.matrix_world
        first = len(points)
        points.extend(matrix @ v.co for v in obj.data.vertices)
        faces.extend(tuple(first + i for i in poly.vertices) for poly in obj.data.polygons)
    return BVHTree.FromPolygons(points, faces)


def ranges(frames):
    groups = []
    for f in frames:
        if groups and groups[-1][1] == f - 1:
            groups[-1][1] = f
        else:
            groups.append([f, f])
    return ', '.join(str(a) if a == b else f'{a}-{b}' for a,b in groups) or 'none'


def run():
    scene = bpy.context.scene
    arm, = [o for o in scene.objects if o.type == 'ARMATURE']
    parts = geometry(arm)
    pairs = [(a + '.' + side, b + '.' + side) for side in 'LR' for a,b in [
        ('ARM_LOWER','LEG_LOWER'), ('ARM_HAND','LEG_LOWER'),
        ('ARM_LOWER','LEG_UPPER'), ('ANKLE','LEG_LOWER')]]
    pairs.extend([('ARM_LOWER.R', 'GUN-Rifle'), ('ARM_LOWER.L', 'GUN-Rifle'),
                  ('ARM_LOWER.R', 'ARM_LOWER.L')])
    keys = {name for pair in pairs for name in pair}
    if not all(parts[key] for key in keys):
        raise ValueError('Expected the bone-parented YF-29 study mesh groups.')
    print('Frame range:', scene.frame_start, scene.frame_end)
    overlaps = defaultdict(list)
    angles = []
    outside = []
    previous = {}
    start = scene.frame_current
    gun = build_tree(parts["GUN-Rifle"])
    for frame in range(scene.frame_start, scene.frame_end + 1):
        scene.frame_set(frame)
        camera = scene.camera
        projection = camera.matrix_world.inverted()
        half_width = camera.data.ortho_scale * .5
        half_height = half_width * scene.render.resolution_y / scene.render.resolution_x
        for obj in arm.children_recursive:
            if obj.type != 'MESH':
                continue
            local = projection @ obj.matrix_world
            if any(abs(p.x) > half_width or abs(p.y) > half_height
                   for p in (local @ Vector(c) for c in obj.bound_box)):
                if any(abs(p.x) > half_width or abs(p.y) > half_height
                       for p in (local @ v.co for v in obj.data.vertices)):
                    outside.append(frame)
                    break
        for b in arm.pose.bones:
            q = b.matrix.to_quaternion()
            if b.name in previous:
                dot = abs(q.dot(previous[b.name]))
                angles.append((math.degrees(2 * math.acos(min(1., dot))), frame, b.name))
            previous[b.name] = q
        trees = {key: gun if key == "GUN-Rifle" else build_tree(parts[key]) for key in keys}
        for a,b in pairs:
            if trees[a].overlap(trees[b]):
                overlaps[(a,b)].append(frame)
    scene.frame_set(start)
    print('Outside camera:', ranges(outside))
    print('Largest angular step (deg, frame, joint):', max(angles))
    for pair in pairs:
        print(*pair, 'triangle contact frames:', ranges(overlaps[pair]))
    if outside:
        raise ValueError('Camera crops the airframe.')


if __name__ == '__main__':
    run()
