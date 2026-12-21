"""Blender 5.3 | Build the third YF-29 study from the unmodified 02 scene."""
import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector, Matrix, Quaternion


scene = bpy.context.scene
arm = scene.objects['YF-29  |  F to G']
floor_z = -.25
sole_z = 2.41
gun = arm.pose.bones['Bone.GUN-Rifle_66']
grip = Vector((.318, 8.066, 8.62))


def joint(name, side):
    prefix = f'Bone.{name}.{side}_'
    return next(b for b in arm.pose.bones if b.name.startswith(prefix))


def meshes(bone):
    return [o for o in arm.children_recursive if o.type == 'MESH'
            and o.parent and o.parent.parent_bone == bone.name]


def world(bone):
    return arm.matrix_world @ bone.matrix


def turn(bone, rotation):
    basis = world(bone).to_quaternion()
    bone.rotation_quaternion = (bone.rotation_quaternion @ basis.inverted() @ rotation @ basis).normalized()
    bpy.context.view_layer.update()


def move(bone, delta):
    basis = arm.matrix_world @ bone.parent.matrix @ bone.parent.bone.matrix_local.inverted() @ bone.bone.matrix_local
    bone.location += basis.to_3x3().inverted() @ Vector(delta)
    bpy.context.view_layer.update()


def key(bone, frame, *channels):
    for prop in channels:
        bone.keyframe_insert(data_path=prop, frame=frame, group=bone.name)


def rot(axis, angle):
    return Quaternion(axis, math.radians(angle))


def solid(name, rgb, metal=.5, rough=.35):
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    node = mat.node_tree.nodes.get("Principled BSDF")
    node.inputs['Base Color'].default_value = mat.diffuse_color
    node.inputs['Metallic'].default_value = metal
    node.inputs['Roughness'].default_value = rough
    return mat


def plant_feet():
    # The GLB's four articulated nozzle halves already have planar bearing faces.
    # Recover their supporting planes on temporary convex hulls, never on the asset.
    import bmesh
    scene.frame_set(100)
    down = Vector((0, 0, -1))
    for side, sign in [('R', 1), ('L', -1)]:
        for half, pitch in [('FOOT_FRONT', 14 if side == 'R' else 16), ('FOOT_BACK', -23)]:
            bone = joint(half, side)
            turn(bone, rot((1,0,0),pitch) @ rot((0,1,0),sign * 7))
            hull = bmesh.new()
            objects = meshes(bone)
            for obj in objects:
                for vertex in obj.data.vertices:
                    hull.verts.new(obj.matrix_world @ vertex.co)
            bmesh.ops.remove_doubles(hull,verts=hull.verts[:],dist=.0005)
            bmesh.ops.convex_hull(hull,input=hull.verts[:])
            hull.normal_update()
            candidates = [p for p in hull.faces if p.normal.dot(down) > .95]
            normal = max(candidates,key=lambda p:p.calc_area()).normal.copy()
            hull.free()
            turn(bone,normal.rotation_difference(down))
            low = min((obj.matrix_world @ v.co).z for obj in objects for v in obj.data.vertices)
            move(bone,(0,0,sole_z-low))
            key(bone,73,'location','rotation_quaternion')


# Center and direction measured through the curled fingers of the original hand.
bore = Vector((-.266, 0, -1.261))
bore_axis = Vector((.1865, 1, -.1664)).normalized()


def build_grasp(held):
    # Author a non-deforming child socket with the gun's full transform offset.
    hand = joint('ARM_HAND','R')
    parent_name = hand.name
    rest = hand.bone.matrix_local @ world(hand).inverted() @ held
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bones = arm.data.edit_bones
    socket = bones.new('YF29_Grip.R')
    socket.parent = bones[parent_name]
    socket.use_deform = False
    socket.head = rest.translation
    socket.tail = socket.head + rest.to_3x3().col[1].normalized() * .25
    socket.align_roll(rest.to_3x3().col[2])
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    rifle = arm.pose.bones['Bone.GUN-Rifle_66']
    follow = rifle.constraints.new('COPY_TRANSFORMS')
    follow.name = 'Grip lock | right hand'
    follow.target = arm
    follow.subtarget = 'YF29_Grip.R'
    follow.owner_space = 'POSE'
    follow.target_space = 'POSE'
    for f, value in [(123,0),(124,1)]:
        follow.influence = value
        follow.keyframe_insert(data_path='influence',frame=f)


def draw_weapon():
    hand = joint('ARM_HAND','R')
    forearm = joint('ARM_LOWER','R')
    # Sweep the right hand in front of the intake; the elbow remains attached.
    scene.frame_set(120)
    elbow = forearm.rotation_quaternion.copy()
    for f, angle in [(102,0),(112,25),(120,52),(124,52),(136,18),(148,0)]:
        scene.frame_set(f)
        if f >= 120:
            forearm.rotation_quaternion = elbow
            bpy.context.view_layer.update()
        turn(forearm, rot((0,0,1),angle))
        key(forearm,f,'rotation_quaternion')
    # Fold the elbow back, then sight along the airframe. Preserve the wrist seat.
    upper = joint('ARM_UPPER', 'R')
    scene.frame_set(124)
    key(upper,124,'rotation_quaternion')
    scene.frame_set(148)
    turn(upper, rot((1,0,0),-20))
    key(upper,148,'rotation_quaternion')
    sleeve = max(meshes(forearm), key=lambda o:len(o.data.vertices))
    axis = sleeve.matrix_world.to_3x3().col[0].normalized()
    desired = Vector((.135,.98,-.155)).normalized()
    turn(forearm,axis.rotation_difference(desired))
    key(forearm,148,'rotation_quaternion')
    scene.frame_set(148)
    base = world(gun)
    fist, = meshes(hand)
    # Roll around the forearm without bending the aligned wrist.
    turn(hand, rot(sleeve.matrix_world.to_3x3().col[0].normalized(), 48))
    aim = rot((0,0,1),3) @ rot((1,0,0),-3) @ rot((0,1,0),-162)
    axis = (fist.matrix_world.to_3x3() @ bore_axis).normalized()
    grip_axis = aim @ Vector((-.05,.455,-.889)).normalized()
    turn(hand, axis.rotation_difference(grip_axis))
    # Seat the hand toward the outer rim of its existing cuff to clear the stock.
    move(hand, (.07,0,.066))
    key(hand,124,'rotation_quaternion','location')
    scene.frame_set(148)
    palm = fist.matrix_world @ bore
    held = Matrix.Translation(palm) @ aim.to_matrix().to_4x4() @ Matrix.Translation(-grip) @ base
    offset = world(hand).inverted() @ held
    pivot = base.inverted() @ grip
    scene.frame_set(124)
    pickup = world(hand) @ offset
    pickup_point = pickup @ pivot
    scene.frame_set(108)
    previous = gun.rotation_quaternion.copy()
    for f in range(108,125):
        scene.frame_set(f)
        if f < 124:
            t = (f-108)/16
            u = t*t*(3-2*t)
            p = grip.lerp(pickup_point,u)
            p.x = grip.x + (pickup_point.x-grip.x)*u**3 - .39*math.sin(math.pi*u) + .17*math.sin(math.pi*u)**.5*u**6
            p.z -= .62*math.sin(math.pi*u)
            # Arc the stock over the cuff before the grip settles into the palm.
            if f > 117:
                p += Vector((0, .44, .46)) * math.sin(math.pi * (f - 117) / 7)**2
            mid = rot((0,1,0),-110) @ base.to_quaternion()
            if t < .5:
                q = base.to_quaternion().slerp(mid,1-math.cos(math.pi*t))
            else:
                q = mid.slerp(pickup.to_quaternion(), 1-(2-2*t)**3)
            target = Matrix.LocRotScale(p,q,base.to_scale()) @ Matrix.Translation(-pivot)
        else:
            target = world(hand) @ offset
        gun.matrix = arm.matrix_world.inverted() @ target
        bpy.context.view_layer.update()
        if previous.dot(gun.rotation_quaternion) < 0:
            gun.rotation_quaternion.negate()
        previous = gun.rotation_quaternion.copy()
        key(gun,f,'location','rotation_quaternion')

    scene.frame_set(148)
    build_grasp(held)


def land():
    # A small damped stroke after touchdown. Counter the chassis displacement
    # in each telescopic leg so the soles stay planted throughout the rebound.
    root = arm.pose.bones['Bone.ROOT_127']
    scene.frame_set(1)
    start = root.location.copy()
    for frame, dz in [(1,0),(108,0),(139,-.53),(156,-1.76)]:
        root.location = start
        move(root, (0,0,dz))
        key(root,frame,'location')
    scene.frame_set(164)
    shins = [joint('LEG_LOWER', side) for side in 'LR']
    saved = [b.location.copy() for b in shins]
    for f in range(164,193):
        t = (f-164)/24
        stroke = .09*(1-math.exp(-6*t)) + .185*math.exp(-5*t)*math.sin(10*t)
        root.location = start
        move(root, (0,0,floor_z-sole_z-stroke))
        key(root,f,'location')
        for b, loc in zip(shins, saved):
            b.location = loc
            move(b,(0,0,stroke))
            key(b,f,'location')


def camera():
    cam = scene.camera
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    for f, a, e, y, z, width in [
        (1,53,28,10,8.85,21),(25,41,21,10,8.2,21.5),
        (54,18,9,10,6.15,22),(73,14,7,10,6.05,22),
        (105,26,11,10,6.2,22),(120,37,13,10,6.25,22),
        (145,42,11,10.3,5.25,22.5),(164,45,9,10.4,3.65,22.4),
        (192,57,11,10.45,3.6,22.2)]:
        a,e = map(math.radians,(a,e))
        offset = Vector((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e)))
        cam.location = Vector((.34,y,z)) + offset*34
        cam.rotation_euler = (-offset).to_track_quat('-Z','Y').to_euler()
        cam.data.ortho_scale = width
        cam.keyframe_insert(data_path='location',frame=f)
        cam.keyframe_insert(data_path='rotation_euler',frame=f)
        cam.data.keyframe_insert(data_path='ortho_scale',frame=f)


def texture(name, data):
    # Self-contained linear color data. No paths to the original workstation.
    import numpy as np
    height, width = data.shape[:2]
    image = bpy.data.images.new(name, width, height, alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    pixels = np.ones((height,width,4), dtype=np.float32)
    pixels[:,:,:3] = np.clip(data,0,1)
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.pack()
    return image


def gun_livery():
    import numpy as np
    # Work in units along the barrel and above its sloping centerline.
    h, w = 768, 4096
    y = np.linspace(5.65,13.85,w,dtype=np.float32)[None,:]
    z = np.linspace(-.769,.769,h,dtype=np.float32)[:,None]
    paint = np.full((h,w,3), (.069,.096,.132),dtype=np.float32)
    dark = (.012,.018,.029)
    steel = (.24,.296,.36)
    white = (.76,.81,.86)
    red = (.66,.014,.02)
    brass = (.92,.46,.044)
    def stripe(start,end,color,angle=0):
        c = y + z*angle
        paint[np.broadcast_to((c>=start)&(c<end),(h,w))] = color
    def rect(x0,x1,z0,z1,color):
        paint[(y>=x0)&(y<=x1)&(z>=z0)&(z<=z1)] = color
    stripe(5.65,6.02,steel)
    stripe(6.08,6.21,dark)
    stripe(6.21,6.36,red,-.2)
    stripe(6.40,6.44,white,-.2)
    stripe(7.42,7.79,(.105,.14,.17),.24)
    stripe(8.06,8.82,(.031,.043,.059))
    stripe(8.86,9.43,(.122,.157,.195))
    stripe(9.42,10.11,(.033,.047,.065))
    stripe(10.14,11.22,(.12,.155,.19))
    stripe(11.38,11.65,red,.46)
    stripe(11.7,11.76,white,.46)
    stripe(12.32,12.45,steel)
    stripe(12.56,13.25,(.029,.042,.057))
    stripe(13.2,13.30,steel)
    stripe(13.31,13.34,brass)
    stripe(13.35,13.85,dark)
    stripe(13.55,13.61,steel)
    for station in [6.03,6.13,6.57,7.49,7.91,8.75,9.03,9.42,10.18,10.37,11.03,11.98,12.22,12.49,13.17,13.43]:
        stripe(station,station+.016,dark)
        stripe(station+.016,station+.022,steel)
    for station in [6.62,7.41,7.85,9.06,10.44,11.08,11.94,12.13,12.53,13.15]:
        for level in [-.119,.119]:
            d = (y-station)**2 + (z-level)**2
            paint[d<.023**2] = dark
            paint[d<.014**2] = steel
            paint[d<.007**2] = dark
    for level in [-.176,.171]:
        for a,b in [(6.53,7.86),(10.17,11.35),(11.72,12.25)]:
            rect(a,b,level,level+.012,dark)
            rect(a,b,level+.012,level+.018,steel)
    for j in range(6):
        x0 = 10.52+j*.064
        mask = (abs(y-x0-z*.4)<.016) & (abs(z)<.074)
        paint[mask] = dark
    # Airframe number and service bands.
    for k,digit in enumerate([('111','001','111','100','111'),('111','101','111','001','111')]):
        for row,line in enumerate(digit):
            for col,bit in enumerate(line):
                if bit=='1':
                    a = 6.829+k*.18+col*.043
                    b = .109-row*.043
                    rect(a,a+.044,b-.044,b,white)
    for a in (7.23,9.11,11.91):
        rect(a,a+.117,.014,.058,brass)
        for k in range(3):
            rect(a,a+.129-.014*k,-.012-k*.023,-.001-k*.023,white)
    rng = np.random.default_rng(29)
    paint *= 1 + rng.normal(0,.032,(h,w,1)).astype(np.float32)
    # Keep the two flanks in separate UV strips. Mirror only the stencil.
    inside = paint.copy()
    mask = (y[0] >= 6.79) & (y[0] < 7.175)
    inside[:,mask] = paint[:,mask][:,::-1]
    return texture('YF-29 | Gunpod 4096 | armor and markings',np.vstack((paint,inside)))


def skin_sheet():
    import numpy as np
    n = 2048
    rng = np.random.default_rng(725)
    plate = np.ones((n,n),np.float32)*.962
    for row,(a,b) in enumerate([(0,502),(502,1170),(1170,1613),(1613,2048)]):
        cuts = [[0,863,1693,n],[0,414,1261,n],[0,932,1450,n],[0,302,1120,1872,n]][row]
        for x,end in zip(cuts,cuts[1:]):
            plate[a:b,x:end] *= rng.uniform(.93,1.02)
            plate[a:a+3,x:end] = .41
            plate[a+3:a+5,x:end] = 1
            plate[a:b,x:x+3] = .41
            plate[a:b,x+3:x+6] = 1
            for k in range(x+32,end-12,102):
                plate[a+14:a+19,k:k+5] = .49
            for k in range(a+24,b-22,110):
                plate[k:k+5,x+15:x+20] = .54
            if end-x>500:
                j = end-173
                i = b-107
                plate[i:i+50,j:j+119] = .49
                plate[i+3:i+47,j+3:j+116] = .89
                plate[i+20:i+30,j+22:j+93] = .66
    plate += rng.normal(0,.009,(n,n)).astype(np.float32)
    return texture('YF-29 | panel joints and access plates 2048',plate[:,:,None])


def finish(mat, image, gun_map=False, metallic=.37, rough=.35):
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    bsdf = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Coat Weight'].default_value = .16
    bsdf.inputs['Coat Roughness'].default_value = .24
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-950,150)
    if gun_map:
        uv = nodes.new('ShaderNodeUVMap')
        uv.uv_map = 'Gunpod'
        uv.location = (-1190,150)
        link(uv.outputs['UV'],tex.inputs['Vector'])
        link(tex.outputs['Color'],bsdf.inputs['Base Color'])
    else:
        coords = nodes.new('ShaderNodeAttribute')
        coords.attribute_name = 'Plate space'
        coords.location = (-1180,150)
        tex.projection = 'BOX'
        tex.projection_blend = .18
        link(coords.outputs['Vector'],tex.inputs['Vector'])
        blend = nodes.new('ShaderNodeMixRGB')
        blend.location = (-555,260)
        blend.blend_type = 'MULTIPLY'
        blend.inputs[0].default_value = .84
        blend.inputs[1].default_value = mat.diffuse_color
        link(tex.outputs['Color'],blend.inputs[2])
        link(blend.outputs[0],bsdf.inputs['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.location = (-405,-200)
    bump.inputs['Strength'].default_value = .28 if gun_map else .31
    bump.inputs['Distance'].default_value = .0035 if gun_map else .005
    link(tex.outputs['Color'],bump.inputs['Height'])
    link(bump.outputs[0],bsdf.inputs['Normal'])
    roughness = nodes.new('ShaderNodeMapRange')
    roughness.location = (-685,-245)
    roughness.inputs['To Min'].default_value = rough+.115
    roughness.inputs['To Max'].default_value = rough-.035
    link(tex.outputs['Color'],roughness.inputs['Value'])
    link(roughness.outputs[0],bsdf.inputs['Roughness'])


def paint():
    import numpy as np
    scene.frame_set(1)
    shell, = [o for o in meshes(gun) if o.name.endswith('Object_171')]
    mesh = shell.data
    uv = mesh.uv_layers.new(name='Gunpod')
    for face in mesh.polygons:
        strip = 1 if (shell.matrix_world @ face.center).x > .281 else 0
        for index in face.loop_indices:
            vertex = mesh.vertices[mesh.loops[index].vertex_index]
            x,y,z = shell.matrix_world @ vertex.co
            height = 8.025+.045*(y-9.5)-z
            uv.data[index].uv = ((y-5.65)/8.20, (strip+.5+height/1.538)*.5)
    lacquer = solid('Gunpod | graphite and vermilion',(.096,.127,.163))
    mesh.materials[0] = lacquer
    finish(lacquer,gun_livery(),True,.62,.27)
    for obj in meshes(gun):
        if obj.name.endswith('Object_172'):
            obj.data.materials[0] = solid('Gunpod | brushed barrel',(.268,.322,.386),.86,.235)
        if obj.name.endswith('Object_169'):
            mat = solid('Gunpod | optics',(.015,.63,.8))
            node = mat.node_tree.nodes.get('Principled BSDF')
            node.inputs['Emission Color'].default_value = (.015,.7,1,1)
            node.inputs['Emission Strength'].default_value = 2.5
            obj.data.materials[0] = mat

    sheet = skin_sheet()
    done = set()
    for obj in arm.children_recursive:
        if obj.type != 'MESH' or not obj.name.startswith('Bone.') or 'GUN-Rifle' in obj.name:
            continue
        mat = obj.data.materials[0]
        color = mat.name
        if color.startswith(('Aircraft','Pilot','SMS','2_','6_','8_','12.')):
            continue
        scale = np.abs(np.array(obj.matrix_world.to_scale()))
        data = np.array([v.co[:] for v in obj.data.vertices]) * scale / 3.65
        attr = obj.data.attributes.new('Plate space','FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',data.astype('f').ravel())
        if mat in done:
            continue
        done.add(mat)
        if color.startswith('RED-Shell') and color!='RED-Shell.006':
            mat.diffuse_color = (.65,.012,.021,1)
            finish(mat,sheet,False,.29,.333)
        elif color in ('White.001','RED-Shell.006'):
            mat.diffuse_color = (.76,.815,.879,1)
            finish(mat,sheet,False,.26,.35)
        else:
            if color in ('Black_.008','Gray-Darker.012','Light-BLACK.002'):
                mat.diffuse_color = (.036,.052,.074,1)
            finish(mat,sheet,False,.63,.34)
    window = bpy.data.materials['6_Window.004'].node_tree.nodes.get('Principled BSDF')
    window.inputs['Base Color'].default_value = (.012,.081,.127,1)
    window.inputs['Coat Weight'].default_value = .91
    window.inputs['Roughness'].default_value = .154
    window.inputs['Alpha'].default_value = .92


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    out = args.out.absolute()
    if out.exists() or out.suffix.lower() != '.blend':
        raise ValueError('Choose an unused .blend output filename')
    if not arm.animation_data.action.name.endswith('study 02'):
        raise ValueError('Open the 02 study before running this script.')
    scene.frame_end = 192
    plant_feet()
    paint()
    draw_weapon()
    land()
    camera()
    for mark in scene.timeline_markers:
        if mark.frame == 73:
            mark.name = 'Legs and soles open'
        elif mark.frame == 124:
            mark.name = 'GERWALK | Grip'
    for f, name in [(108, 'Release'), (148, 'Ready'), (164, 'Contact')]:
        scene.timeline_markers.new(name,frame=f)
    scene.frame_set(192)
    arm.animation_data.action.name = 'Fighter to GERWALK  |  Motion study 03'
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_location = (.34, 10.45, 3.7)
    note = bpy.data.texts['START HERE  |  使用说明与署名']
    credits = note.as_string().split('Source model', 1)[1]
    note.from_string("""YF-29 DURANDAL     /     FIGHTER → GERWALK     /     03
Blender 5.3    •    24 fps    •    1–192

空格播放，数字小键盘 0 进入相机。时间轴标记可用于检查各阶段。
01    飞行形态
73    双腿与原有的前后脚掌展开
108   机腹释放枪舱
124   原右手接枪
148   举枪
164   双脚着地
192   落稳

在大纲中选择 YF-29  |  F to G，切到姿态模式并打开叠加层。
第 124 帧起旋转 Bone.ARM_HAND.R_39 或右前臂即可带动枪。
YF29_Grip.R 只控制持枪偏移，不参与蒙皮。原拳头为整件，手指保持原状。
手腕和前臂收纳沿用 02 的缩放。此文件用于运动研究，未适配游戏骨架。

Source model""" + credits + """
03    保留 02 机体、双手与枪的网格。增加握枪约束、落地动作和内嵌贴图。
""")
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)


if __name__ == '__main__':
    main()
