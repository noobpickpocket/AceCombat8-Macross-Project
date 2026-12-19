"""Build a standalone Fighter / GERWALK articulation study from a local GLB in Blender 5.3."""
import argparse
import contextlib
import io
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector, Quaternion


def open_model(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with contextlib.redirect_stdout(io.StringIO()):
        bpy.ops.import_scene.gltf(filepath=str(path))
    arm, = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    if not arm.animation_data or "ActionLandginONLY" not in arm.animation_data.action.name:
        raise ValueError("Expected the animated airframe from the cho3dman YF-29 collection.")
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_set(171)
    # Keep the articulated airframe, discard unrelated display models and helper geometry.
    keep = set(arm.children_recursive) | {arm}
    parent = arm.parent
    while parent:
        keep.add(parent)
        parent = parent.parent
    for obj in list(scene.objects):
        if obj not in keep or obj.name == "Object_7":
            bpy.data.objects.remove(obj, do_unlink=True)
    arm.animation_data_clear()
    bpy.data.orphans_purge(do_recursive=True)
    arm.name = "YF-29  |  F to G"
    arm.data.display_type = 'STICK'
    for ob in scene.objects:
        if ob.type == 'EMPTY':
            ob.empty_display_size = .05
    return scene, arm


def insert_rotation(bone, frame):
    bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=bone.name)


def turn_in_world(arm, bone, turn):
    # Blender's pose channels are expressed in the joint's local rest axes.
    orient = (arm.matrix_world @ bone.matrix).to_quaternion()
    local = orient.inverted() @ turn @ orient
    bone.rotation_quaternion = (bone.rotation_quaternion @ local).normalized()
    bpy.context.view_layer.update()


def animate(scene, arm):
    scene.frame_start = 1
    scene.frame_end = 144
    scene.sync_mode = "FRAME_DROP"
    timing = {
        'LEG_UPPER': (15, 62), 'LEG_LOWER': (23, 70),
        'ANKLE': (31, 71), 'FOOT_': (42, 73),
        'SHOULDER': (75, 111), 'ARM_UPPER': (77, 116),
        'ARM_LOWER': (90, 120), 'ARM_HAND': (103, 124),
    }
    joints = {}
    for bone in arm.pose.bones:
        span = next((t for key, t in timing.items() if bone.name.startswith('Bone.' + key)), None)
        if not span:
            continue
        a, b = span
        joints[bone.name.rsplit('_', 1)[0]] = bone
        bone.rotation_mode = 'QUATERNION'
        if bone.rotation_quaternion.w < 0:
            bone.rotation_quaternion.negate()
        folded = bone.location.copy()
        for frame in [a, b]:
            if frame == b:
                bone.matrix_basis = Matrix.Identity(4)
                if 'ANKLE' in bone.name:
                    bone.location = folded * .58
            for prop in ['location', 'rotation_quaternion', 'scale']:
                bone.keyframe_insert(data_path=prop, frame=frame, group=bone.name)

    for side, sign in [('L', -1), ('R', 1)]:
        shoulder = joints['Bone.SHOULDER.' + side]
        upper = joints['Bone.ARM_UPPER.' + side]
        forearm = joints['Bone.ARM_LOWER.' + side]
        ankle = joints['Bone.ANKLE.' + side]
        scene.frame_set(124)
        turn_in_world(arm, ankle, Quaternion((1, 0, 0), math.radians(-22)))
        insert_rotation(ankle, 71)
        turn_in_world(arm, forearm, Quaternion((1, 0, 0), math.radians(-33 if sign == 1 else -43)))
        insert_rotation(forearm, 120)
        # Slide the shoulders out of the bay before swinging the arms forward.
        scene.frame_set(92)
        shoulder.location *= .06
        shoulder.keyframe_insert(data_path="location", frame=92, group=shoulder.name)
        scene.frame_set(92)
        elbow = (arm.matrix_world.to_3x3() @ (forearm.head - upper.head)).normalized()
        target = Vector((sign * .86, -.92, -.84)).normalized()
        turn_in_world(arm, upper, elbow.rotation_difference(target))
        insert_rotation(upper, 92)
        scene.frame_set(101)
        elbow = (arm.matrix_world.to_3x3() @ (forearm.head - upper.head)).normalized()
        target = Vector((sign * 1.1, -.22, -1.28)).normalized()
        turn_in_world(arm, upper, elbow.rotation_difference(target))
        insert_rotation(upper, 101)
    # The source right forearm touches the shin in its stowed position.
    # Leave an 8 cm lateral clearance offset until the legs have swung away.
    scene.frame_set(1)
    forearm = joints['Bone.ARM_LOWER.R']
    parent = forearm.parent
    basis = arm.matrix_world @ parent.matrix @ parent.bone.matrix_local.inverted() @ forearm.bone.matrix_local
    rest = forearm.location.copy()
    forearm.location = rest + basis.to_3x3().inverted() @ Vector((-.08, 0, 0))
    forearm.keyframe_insert(data_path="location", frame=28, group=forearm.name)
    forearm.location = rest
    forearm.keyframe_insert(data_path="location", frame=62, group=forearm.name)
    arm.animation_data.action.name = "Fighter to GERWALK  |  Motion study 01"
    for frame, label in [(1,'FIGHTER'), (15,'Hips'), (42,'Nozzles'), (73,'G  /  legs'), (75,'Shoulders'), (103,'Hands'), (124,'GERWALK')]:
        scene.timeline_markers.new(label, frame=frame)
    scene.frame_set(124)


def palette():
    for mat in bpy.data.materials:
        name = mat.name
        color = mat.diffuse_color[:3]
        if name.startswith(('RED-Shell.026','RED-Shell.009','OffWhite_trimx')):
            color = (.66,.016,.024)
        elif name.startswith(('White.', 'RED-Shell.006')):
            color = (.79,.84,.9)
        elif name.startswith('6_Window'):
            color = (.026,.135,.22)
        elif name.startswith('8.'):
            color = (.01,.76,.82)
        elif name.startswith('12.'):
            color = (.87,.4,.044)
        elif name.startswith('SMS.006'):
            color = (.05,.075,.1)
        elif name.startswith('GrayGears.012'):
            color = (.13,.16,.21)
        mat.diffuse_color = (*color,1)
        mat.metallic = .36
        mat.roughness = .32
        if mat.node_tree:
            bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf:
                bsdf.inputs['Base Color'].default_value = (*color,1)
                if name.startswith('6_Window'):
                    bsdf.inputs['Alpha'].default_value = .86
                    bsdf.inputs['Coat Weight'].default_value = .82
                bsdf.inputs['Metallic'].default_value = .36
                bsdf.inputs['Roughness'].default_value = .32


def studio(scene):
    scene.render.engine = 'BLENDER_WORKBENCH'
    if not scene.world:
        scene.world = bpy.data.worlds.new('Studio')
    scene.world.color = (.033,.046,.066)
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    sh = scene.display.shading
    sh.light = 'STUDIO'
    sh.studio_light = 'paint.sl'
    sh.color_type = 'MATERIAL'
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    sh.curvature_ridge_factor = 1.2
    sh.curvature_valley_factor = 1.35
    sh.cavity_ridge_factor = .5
    sh.cavity_valley_factor = 1.4
    sh.show_specular_highlight = True
    scene.display.render_aa = '8'
    data = bpy.data.cameras.new('Review')
    cam = bpy.data.objects.new('Review', data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    data.type = 'ORTHO'
    data.ortho_scale = 22
    target = Vector((.34,10,6.25))
    cam.location = target + Vector((23,23,7))
    cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.type = 'SOLID'
            space.shading.color_type = 'MATERIAL'
            space.shading.studio_light = 'paint.sl'
            space.shading.show_cavity = True
            view = space.region_3d
            view.view_rotation = cam.rotation_euler.to_quaternion()
            view.view_distance = 19
            view.view_location = target
            view.view_perspective = 'ORTHO'


def lights(scene):
    if not scene.world.node_tree:
        scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get('Background')
    background.inputs[0].default_value = (.27, .36, .53, 1)
    background.inputs[1].default_value = .48
    center = Vector((.34,10,6.2))
    for name, offset, watts, size, tint in [
        ('Key', (10, 10, 16), 5600, 10, (1, .92, .85)),
        ('Rim', (-7, -10, 10), 8200, 8, (.65, .84, 1)),
        ('Fill', (-9, 11, 4), 3200, 9, (.78, .88, 1)),
        ('Bounce', (7, 2, -8), 1200, 7, (.67, .83, 1)),
    ]:
        data = bpy.data.lights.new(name, type='AREA')
        data.energy = watts * .72
        data.color = tint
        data.shape = 'DISK'
        data.size = size
        light = bpy.data.objects.new(name, data)
        scene.collection.objects.link(light)
        light.location = center + Vector(offset)
        light.rotation_euler = (-Vector(offset)).to_track_quat('-Z','Y').to_euler()
    scene.cycles.samples = 24
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True

def fix_mirrored_normals(arm):
    corrected = 0
    for obj in arm.children_recursive:
        if obj.type != 'MESH' or obj.matrix_world.determinant() >= 0:
            continue
        mesh = obj.data
        if not mesh.has_custom_normals or not mesh.polygons:
            continue
        inverted = sum(face.normal.dot(mesh.corner_normals[face.loop_start].vector) < 0
                       for face in mesh.polygons)
        if inverted > .95 * len(mesh.polygons):
            mesh.normals_split_custom_set([-n.vector for n in mesh.corner_normals])
            mesh.update()
            corrected += 1
    print("Corrected mirrored normal sets:", corrected)


def landing_deck(scene):
    deck = bpy.data.collections.new("Studio  |  hover datum")
    scene.collection.children.link(deck)
    def finish(obj, name, color, roughness):
        for col in list(obj.users_collection):
            col.objects.unlink(obj)
        deck.objects.link(obj)
        obj.name = name
        mat = bpy.data.materials.new(name)
        if not mat.node_tree:
            mat.use_nodes = True
        mat.diffuse_color = (*color, 1)
        shader = mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = (*color, 1)
        shader.inputs['Roughness'].default_value = roughness
        obj.data.materials.append(mat)
        obj.hide_select = True

    bpy.ops.mesh.primitive_plane_add(size=600, location=(.34, 10, -.25))
    finish(bpy.context.object, 'Slate', (.037, .056, .083), .64)
    verts, faces = [], []
    def markings(radius, width, count, fraction):
        for i in range(count):
            start = math.tau * i / count
            end = start + math.tau * fraction / count
            segments = max(1, 384 // count)
            for j in range(segments + 1):
                angle = start + (end - start) * j / segments
                for r in (radius, radius + width):
                    verts.append((.34 + r * math.cos(angle), 10 + r * math.sin(angle), -.245))
                if j:
                    k = len(verts)
                    faces.append((k-4, k-3, k-1, k-2))
    markings(6.3, .035, 8, .95)
    markings(6.42, .14, 120, .08)
    markings(6.42, .32, 12, .018)
    markings(4.7, .025, 4, .88)
    mesh = bpy.data.meshes.new('Deck markings')
    mesh.from_pydata(verts, [], faces)
    marks = bpy.data.objects.new('Landing circle', mesh)
    deck.objects.link(marks)
    finish(marks, 'Alignment markers', (.13, .2, .26), .7)


def camera_motion(scene):
    cam = scene.camera
    for frame, azimuth, elevation, height, width in [
        (1, 53, 28, 8.85, 21), (25, 41, 21, 8.2, 21.5),
        (54, 18, 9, 6.15, 22), (73, 14, 7, 6.05, 22),
        (108, 40, 10, 6.15, 22.5), (144, 70, 12, 6.1, 22.5),
    ]:
        a, e = map(math.radians, (azimuth, elevation))
        offset = Vector((math.cos(a)*math.cos(e), math.sin(a)*math.cos(e), math.sin(e)))
        cam.location = Vector((.34,10,height)) + offset * 34
        cam.rotation_euler = (-offset).to_track_quat('-Z','Y').to_euler()
        cam.data.ortho_scale = width
        cam.keyframe_insert(data_path='location', frame=frame)
        cam.keyframe_insert(data_path='rotation_euler', frame=frame)
        cam.data.keyframe_insert(data_path='ortho_scale', frame=frame)
    scene.frame_set(124)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    src = args.source.absolute()
    out = args.out.resolve()
    if src.suffix.lower() != '.glb' or out.exists() or out.suffix.lower() != '.blend':
        raise ValueError('Choose the source GLB and an unused .blend output path')
    scene, arm = open_model(src)
    animate(scene, arm)
    palette()
    studio(scene)
    fix_mirrored_normals(arm)
    lights(scene)
    landing_deck(scene)
    camera_motion(scene)
    scene.render.engine = "CYCLES"
    scene.frame_set(144)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    for obj in arm.children_recursive:
        if obj.type == 'MESH' and obj.parent.parent_bone:
            obj.name = obj.parent.parent_bone + '  /  ' + obj.name
    note = bpy.data.texts.new("START HERE  |  使用说明与署名")
    note.write("""YF-29 DURANDAL     /     FIGHTER → GERWALK     /     01
Blender 5.3    •    24 fps    •    1–144

空格播放，数字小键盘 0 进入相机。时间轴标记可用于检查各阶段。
01    飞行形态  /  FIGHTER
73    双腿展开  /  GERWALK, ARMS STOWED
124   双臂展开  /  GERWALK
144   悬停定姿  /  HOLD

在大纲中选择 YF-29  |  F to G，切到姿态模式并打开叠加层可编辑关节。
手腕和前臂收纳含缩放。此文件用于研究运动路径，未适配游戏骨架。
B 形态的胸腰折叠、头部与背包机构仍需单独设计。

Source model    Macross YF-29 Bandai 30th anniversary collection
Author          cho3dman    https://sketchfab.com/cho3dman
Source          https://sketchfab.com/3d-models/macross-yf-29-bandai-30th-anniversary-collection-64600797bb544bc3bb0bb10854f9397e
License         CC BY 4.0    https://creativecommons.org/licenses/by/4.0/
Credit and license from the supplied GLB metadata.
Changes         Selected articulated variant, adjusted normals and materials,
                animated joints and camera, added lighting and landing deck.
Macross and YF-29 design rights belong to their respective owners.""")
    scene['Source'] = 'cho3dman / Sketchfab 64600797bb544bc3bb0bb10854f9397e / CC BY 4.0'
    scene.render.filepath = "//frames/YF29_"
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)


if __name__ == '__main__':
    main()
