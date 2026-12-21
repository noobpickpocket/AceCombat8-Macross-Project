"""Update the local YF-29 F-to-G 01 Blender study with a wider stance and straight wrists."""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector


def joint(arm, part, side):
    prefix = f"Bone.{part}.{side}_"
    bone, = [b for b in arm.pose.bones if b.name.startswith(prefix)]
    return bone


def turn(bone, arm, rotation):
    basis = (arm.matrix_world @ bone.matrix).to_quaternion()
    local_turn = basis.inverted() @ rotation @ basis
    bone.rotation_quaternion = (bone.rotation_quaternion @ local_turn).normalized()
    bpy.context.view_layer.update()


def mesh_for_bone(arm, bone):
    meshes = [obj for obj in arm.children_recursive
              if obj.type == 'MESH' and obj.parent.parent_bone == bone.name]
    # The red outer sleeve is the largest mesh attached to each forearm.
    return max(meshes, key=lambda obj: len(obj.data.vertices))


def end_center(obj, at_tip):
    # Identify the cuff and wrist by their end sections in mesh coordinates.
    coords = [v.co for v in obj.data.vertices]
    limit = (max if at_tip else min)(v.x for v in coords)
    section = [v for v in coords if abs(v.x - limit) < (3 if at_tip else 1.5)]
    center = Vector((max(v[i] for v in section) + min(v[i] for v in section)) / 2
                    for i in range(3))
    return obj.matrix_world @ center


def straighten_wrist(arm, side):
    hand = joint(arm, 'ARM_HAND', side)
    sleeve = mesh_for_bone(arm, joint(arm, 'ARM_LOWER', side))
    fist = mesh_for_bone(arm, hand)
    # Both meshes have X along the limb and Z toward the back plate.
    # Form the relative rotation before conversion to preserve left-hand mirroring.
    sleeve_axes = sleeve.matrix_world.to_3x3().normalized()
    fist_axes = fist.matrix_world.to_3x3().normalized()
    rotation = sleeve_axes @ fist_axes.inverted()
    if rotation.determinant() < 0:
        raise ValueError("Hand and forearm use incompatible coordinate systems")
    turn(hand, arm, rotation.to_quaternion())
    # Seat the wrist inside the opening instead of rotating about the offset GLB origin.
    socket = end_center(sleeve, True) - sleeve_axes.col[0] * .10
    shift = socket - end_center(fist, False)
    parent = hand.parent
    basis = arm.matrix_world @ parent.matrix @ parent.bone.matrix_local.inverted() @ hand.bone.matrix_local
    hand.location += basis.to_3x3().inverted() @ shift
    hand.keyframe_insert(data_path='location', frame=124, group=hand.name)
    hand.keyframe_insert(data_path='rotation_quaternion', frame=124, group=hand.name)


def revise(scene, arm):
    scene.frame_set(144)
    for side, sign in [('L', -1), ('R', 1)]:
        hip = joint(arm, 'LEG_UPPER', side)
        ankle = joint(arm, 'ANKLE', side)
        angle = math.radians(-sign * 8)
        turn(hip, arm, Quaternion((0, 1, 0), angle))
        hip.keyframe_insert(data_path='rotation_quaternion', frame=62, group=hip.name)
        turn(ankle, arm, Quaternion((0, 1, 0), -angle))
        ankle.keyframe_insert(data_path='rotation_quaternion', frame=71, group=ankle.name)
        # Level the two forearms before aligning their wrists. Study 01 used
        # unequal elbow pitches, which left the fists at different heights.
        forearm = joint(arm, 'ARM_LOWER', side)
        turn(forearm, arm, Quaternion((1, 0, 0), math.radians(-sign * 5)))
        forearm.keyframe_insert(data_path='rotation_quaternion', frame=120, group=forearm.name)
        straighten_wrist(arm, side)
    arm.animation_data.action.name = "Fighter to GERWALK  |  Motion study 02"
    note = bpy.data.texts.get("START HERE  |  使用说明与署名")
    if note:
        note.from_string(note.as_string().replace("GERWALK     /     01", "GERWALK     /     02")
                         + "\n\n02    髋部向外展开，足部反向补偿。双拳沿前臂轴线重新定位。")
    scene.frame_set(144)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    out = args.out.absolute()
    if out.exists() or out.suffix.lower() != ".blend":
        raise ValueError("Choose an unused .blend output path")
    scene = bpy.context.scene
    arm = scene.objects.get('YF-29  |  F to G')
    if not arm or not arm.animation_data or not arm.animation_data.action.name.endswith('study 01'):
        raise ValueError("Open the Fighter to GERWALK 01 study before running this script")
    revise(scene, arm)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)


if __name__ == '__main__':
    main()
