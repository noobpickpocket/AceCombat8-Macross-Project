"""Blender 5.3. Extend the supplied 03 study with a grounded GERWALK to Battroid transition."""
import argparse
from collections import defaultdict
import math
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

s = bpy.context.scene
arm = s.objects['YF-29  |  F to G']
CX = .349
FIRST = 192
LAST = 335
s.frame_set(FIRST)


def meshes(b):
    return [o for o in arm.children_recursive if o.type == 'MESH' and o.parent.parent_bone == b.name]


def parts(seam=False):
    # Virtual connectivity only. Vertices, polygon loops and UVs stay in place.
    objs = sorted(meshes(arm.pose.bones['Bone.ROOT_127']),key=lambda o:o.name)
    pairs = []
    pts = []
    groups = {}
    edges = []
    for ob in objs:
        n = len(pts)
        for v in ob.data.vertices:
            p = ob.matrix_world @ v.co
            ix = len(pts)
            pairs.append((ob, v.index))
            pts.append(tuple(p))
            token = tuple(round(c,4) for c in p)
            if token in groups and not (seam and 10.84 < p.y < 11.02):
                edges.append((groups[token], ix))
            groups[token] = ix
        edges.extend((n + e.vertices[0], n + e.vertices[1]) for e in ob.data.edges)
    parents = list(range(len(pts)))
    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    for a, b in edges:
        parents[root(a)] = root(b)
    zones = {}
    for i in range(len(pts)):
        zones.setdefault(root(i), []).append(i)
    pts = np.asarray(pts)
    return [(pts[ids], [pairs[k] for k in ids]) for ids in sorted(zones.values(), key=len, reverse=True)]

# Articulation origins in the source scene at frame 192.
anchors = {
    'Pack': (CX,10.8,6.38), 'Bow': (CX,12.84,6.43),
    'Crest': (CX,10.806,7.306), 'Helmet': (CX,10.9,7.04), 'Bracer': (CX,10.63,6.25),
}
for side, sign in [('R',1),('L',-1)]:
    for part, x,y,z in [('Cap',.99,9.24,5.31),('Wing',2.45,7.05,6.3), ('Fin',1.34,5.1,6.76),
                        ('Chest',1.01,10.69,6.16), ('Pauldron',1.19,9.38,5.34),
                        ('Rail',.62,7.22,5.71), ('Cannon',.39,10.44,6.98)]:
        anchors[part+'.'+side] = (CX+sign*x,y,z)


def classify(i, mean):
    side = 'R' if mean[0] > CX else 'L'
    if i == 47:
        return 'Crest'
    if i == 2:
        return 'Helmet'
    if i in (9,10,22,23,24,25,29,31,44,45):
        return 'Cannon.'+side
    if i in (11,12,53,54):
        return 'Fin.'+side
    if i in (14,15,17,18):
        return 'Wing.'+side
    if i in (5,6,7,8,38,39,41,42,71,72) or (10.45 < mean[1] < 10.68 and mean[2] < 5.95):
        return 'Chest.'+side
    if i in (34,35):
        return 'Cap.'+side
    if i in (28,30):
        return 'Pauldron.'+side
    if i in (19,20,36,37):
        return 'Rail.'+side
    if i in (3,13,16,21,60,193):
        return 'Pack'
    if i == 1 or mean[1] > 11.8:
        return 'Bow'
    raise ValueError((i,mean))


def visor(islands):
    # Paint the existing helmet shell. Nothing is placed in front of the face.
    h, w = 1024, 640
    x = abs(np.linspace(-.5,.5,w,dtype='f')[None,:])
    y = np.linspace(11.68,10.08,h,dtype='f')[:,None]
    rgba = np.zeros((h,w,4),dtype='f')
    glow = np.zeros((h,w,4),dtype='f')
    glow[:,:,3] = 1
    d = y + x*.49
    frame = (x < .293) & (d > 10.79) & (d < 11.132) & (y < 11.13-1.17*x + .1)
    rgba[frame] = (.055,.085,.122,1)
    glass = frame & (d > 10.814) & (d < 11.106) & (x < .279)
    rgba[glass] = (.004,.015,.026,1)
    eye = glass & (d > 10.887+.065*x) & (d < 11.022-.22*x) & (x < .258) & (x > .017)
    rgba[eye] = (.016,.46,.53,1)
    glow[eye] = (.016,.62,.78,1)
    glow[eye & (d < 10.927)] = (.45,1,1,1)
    jaw = (y>11.13+.94*x) & (y<11.54) & (x<.086)
    rgba[jaw] = (.54,.012,.015,1)
    for z in (11.16,11.21,11.26):
        rgba[(y+.58*x > z) & (y+.58*x < z+.018) & (x>.08) & (x<.145)] = (.026,.037,.052,1)
    images=[]
    for name,data in [('Visor',rgba), ('Visor light',glow)]:
        image = bpy.data.images.new('YF-29 | '+name,w,h,alpha=True)
        image.colorspace_settings.name = 'Non-Color'
        image.pixels.foreach_set(data.ravel())
        image.update()
        image.pack()
        images.append(image)
    objects = {}
    pos, pairs = islands[2]
    for (x,y,z),(obj,j) in zip(pos,pairs):
        if obj.name.rsplit('_',1)[-1] not in ('32','34','38','39','35'):
            continue
        if obj not in objects:
            objects[obj] = np.full((len(obj.data.vertices),3),-2,dtype='f')
        if z > 6.925:
            objects[obj][j] = (x-CX+.5, (11.68-y)/1.6, 0)
    seen=set()
    for obj,coords in objects.items():
        attr = obj.data.attributes.new('Helmet paint', 'FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',coords.ravel())
        mat=obj.data.materials[0]
        if mat in seen:
            continue
        seen.add(mat)
        nodes=mat.node_tree.nodes
        wire=mat.node_tree.links.new
        bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
        uv=nodes.new('ShaderNodeAttribute')
        uv.attribute_name='Helmet paint'
        uv.location=(-1190,-625)
        tex=[]
        for i,image in enumerate(images):
            n=nodes.new('ShaderNodeTexImage')
            n.location=(-945,-625-335*i)
            n.image=image
            n.extension='CLIP'
            wire(uv.outputs['Vector'],n.inputs['Vector'])
            tex.append(n)
        reveal=nodes.new('ShaderNodeMath')
        reveal.location=(-645,-650)
        reveal.operation='MULTIPLY'
        wire(tex[0].outputs['Alpha'],reveal.inputs[0])
        mix=nodes.new('ShaderNodeMixRGB')
        mix.location=(-205,300)
        base=bs.inputs['Base Color']
        if base.is_linked:
            wire(base.links[0].from_socket,mix.inputs[1])
        else:
            mix.inputs[1].default_value=base.default_value
        wire(reveal.outputs[0],mix.inputs[0])
        wire(tex[0].outputs['Color'],mix.inputs[2])
        wire(mix.outputs[0],base)
        wire(tex[1].outputs['Color'],bs.inputs['Emission Color'])
        for f,amount in [(257,0),(284,1),(290,1),(335,1)]:
            for socket,value in [(reveal.inputs[1],amount),(bs.inputs['Emission Strength'],amount*3.2)]:
                socket.default_value=value
                socket.keyframe_insert(data_path='default_value',frame=f)


def rig():
    islands = parts()
    assert [len(v) for v,pairs in islands[:5]] == [15093,9107,9102,8380,4942]
    # Split on an existing unwelded ring behind the canards. No face crosses groups.
    spine, = [pairs for v,pairs in parts(True) if len(v)==1150 and v[:,1].min()<5.3]
    spine = set(spine)
    visor(islands)
    ids = defaultdict(lambda: defaultdict(list))
    for i,(v,pairs) in enumerate(islands):
        label = classify(i, v.mean(0))
        for obj, j in pairs:
            key = 'Bracer' if (obj, j) in spine else label
            ids[obj][key].append(j)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bones = arm.data.edit_bones
    for name, anchor in anchors.items():
        bone = bones.new('B.'+name)
        bone.head = arm.matrix_world.inverted() @ Vector(anchor)
        bone.tail = bone.head + Vector((0, .25, 0))
        bone.parent = bones['GLTF_created_0_rootJoint']
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    for obj, labels in ids.items():
        assert sum(map(len, labels.values())) == len(obj.data.vertices)
        for label, indices in labels.items():
            obj.vertex_groups.new(name='B.'+label).add(indices, 1., 'REPLACE')
        modifier = obj.modifiers.new('Original rigid panels', 'ARMATURE')
        modifier.object = arm
        modifier.use_vertex_groups = True
        modifier.use_bone_envelopes = False
    bpy.context.view_layer.update()


def R(axis, degrees):
    return Matrix.Rotation(math.radians(degrees), 4, axis)


def X(degrees):
    return R('X',degrees)


def Y(degrees):
    return R('Y',degrees)


def Z(degrees):
    return R('Z',degrees)


def T(point):
    return Matrix.Translation(Vector(point))


def around(point, rotation):
    return T(point) @ rotation @ T(-Vector(point))


def locate(label, dest, rotation):
    return T(dest) @ rotation @ T(-Vector(anchors[label]))


def ease(t, start, end):
    u = min(1,max(0,(t-start)/(end-start)))
    return u*u*(3-2*u)


def arc(t, start, end):
    return math.sin(math.pi*ease(t,start,end))


def interp(start, end, mix):
    return Vector(start).lerp(Vector(end), mix)


def pose(t, original):
    change = {}
    def set_bone(name, delta):
        change[name] = delta

    def center(name):
        return original[name].translation

    def part(label, delta):
        set_bone('B.'+label, delta)

    def bone(label):
        return next(n for n in original if n.startswith('Bone.'+label+'_'))

    def place(label, delta):
        set_bone(bone(label), delta)

    # Keep both ankle transforms fixed. Solve back from the planted feet.
    stand = ease(t,14,75)
    lift = ease(t,5,72)
    height = 4.10*lift - .23*arc(t,0,18) + .17*arc(t,56,95)
    body = Vector((0,.36*lift,height))
    hips = []
    for side, sign in [('R',1),('L',-1)]:
        hip, knee, ankle = [bone(n+'.'+side) for n in ('LEG_UPPER','LEG_LOWER','ANKLE')]
        shin = around(center(ankle), X(-50*stand))
        thigh = T((0,.42*stand,-.29*stand)) @ T(shin @ center(knee)) @ X(52*stand) @ T(-center(knee))
        hips.append(thigh @ center(hip)-center(hip))
        set_bone(hip,thigh)
        set_bone(knee,shin)
        set_bone(ankle,Matrix.Identity(4))

    # Open the shoulder line, then roll the backpack clear of the hands.
    hip_delta = (hips[0]+hips[1])*.5
    body = hip_delta.lerp(body,ease(t,32,59))
    roll = ease(t,21,84)
    joint = Vector((CX,7.6,6.38))
    pack = T(body+Vector((0,.43*roll,-1.65*roll))) @ around(joint, X(-89*roll))
    part('Pack',pack)
    place('gearRear',pack)
    place('Turret',T(body + Vector((0,1.95*roll,1.48*roll))) @ around((CX,6.,6.45), X(89*roll)))
    bow = ease(t,26,89)
    # Pass the full length of the nose under the helmet while the collar is open.
    dip = ease(t,43,68)*(1-ease(t,75,93))
    collar = ease(t,38,65)*(1-ease(t,76,95))
    cockpit = locate('Bow', Vector(anchors['Bow'])+body+Vector((0,-3.09*bow,-2.92*bow-1.75*dip)),
                     X(113*bow))
    part('Bow',cockpit)
    for n in ['Canopy','gearFRONT','gearDOOR.R','gearDOOR.L','gearDOOR.FRONT']:
        place(n,cockpit)
    part('Bracer',locate('Bracer',Vector(anchors['Bracer'])+body+Vector((0,-.67*roll,1.74*roll+.70*collar)), X(89*roll)))
    head = ease(t,68,106)
    helmet = locate('Helmet',Vector(anchors['Helmet'])+body+Vector((0,-1.105*head-.44*collar-.145*arc(t,75,100),1.26*head+1.14*collar)), X(-93*head))
    look = -12*arc(t,87,123)+8*ease(t,110,136)
    helmet = around(helmet @ Vector(anchors['Helmet']),Z(look)) @ helmet
    part('Helmet',helmet)
    part('Crest', helmet @ T((0,-.295*head,-.478*head)) @ around(anchors['Crest'], X(92*head)))

    for side,sign in [('R',1),('L',-1)]:
        def label(group):
            return group+'.'+side
        def pivot(group):
            return Vector(anchors[label(group)])
        part(label('Cannon'),helmet @ around(pivot('Cannon'), Z(11*sign*ease(t,85,116))))
        fold = ease(t,10,69)
        wing = T(body+Vector((-sign*.64*fold,.95*fold,-.33*fold))) @ around(pivot('Wing'),Y(14*sign*fold) @ X(92*fold))
        part(label('Wing'),wing)
        pod = wing
        if sign==-1:
            pod = wing @ T((-.68*fold,-.92*fold,-.15*fold))
        place('Aileron.R' if sign==1 else 'Aeiloron.L', pod)
        place(label('Gear.Flaps'),wing)
        fin = pack @ around(pivot('Fin'),Y(-sign*66*fold) @ X(25*fold))
        part(label('Fin'),fin)
        place(label('Rudder'),fin)
        chest = ease(t,30,85)
        breast = locate(label('Chest'),pivot('Chest')+body+Vector((sign*.31*chest,-.24*chest,.49*chest+.24*collar)),
                        Y(-sign*19*chest) @ X(-68*chest))
        part(label('Chest'),breast)
        rails = locate(label('Rail'),pivot('Rail')+body+Vector((.06*sign*roll,2.40*roll,-1.48*roll+.66*collar)),
                       X(87*roll))
        part(label('Rail'),rails)
        open_arm = arc(t,0,100)
        ready = ease(t,74,124)
        shoulder = bone('SHOULDER.'+side)
        upper = bone('ARM_UPPER.'+side)
        lower = bone('ARM_LOWER.'+side)
        reach = Vector((sign*(.12*lift),.17*lift,0))
        shoulder_xf = T(body+reach)
        set_bone(shoulder,shoulder_xf)
        cap = shoulder_xf @ around(center(upper),X(-57*lift))
        place('ShoulderCap_'+side, cap)
        pauldron = locate(label('Pauldron'),pivot('Pauldron')+body+reach+Vector((sign*.13*lift,.2*lift+.38*dip,1.28*lift-.24*dip)), Y(-sign*2*lift) @ X(79*lift+6*dip))
        part(label('Pauldron'),pauldron)
        pauldron_cap = locate(label('Cap'),pivot('Cap')+body+reach+Vector((1.19*sign*lift,.48*lift,1.29*lift)), Y(-sign*6*lift) @ X(4*lift))
        part(label('Cap'),pauldron_cap)
        sweep = -6 if sign==1 else -12
        upper_xf = shoulder_xf @ around(center(upper), Y(sign*(6*lift-19*open_arm)) @ X(sweep*lift+7*arc(t,86,134)))
        set_bone(upper,upper_xf)
        if sign == 1:
            pitch = -17*open_arm-8*ready+3*arc(t,85,132)
            yaw = -11*open_arm+27*ready
            fore = Z(yaw) @ X(pitch)
        else:
            fore = X(-34*lift) @ Z(-14*lift)
        lower_xf = T(upper_xf @ center(lower)) @ fore @ T(-center(lower))
        set_bone(lower,lower_xf)
    place('Arm-Shield',pack)
    return change

def animate(frames):
    rest = {b.name:b.matrix_local.copy() for b in arm.data.bones}
    initial = {b.name:arm.matrix_world @ b.matrix for b in arm.pose.bones}
    history = {}
    for f in frames:
        deltas = pose(f-FIRST,initial)
        target = {name:arm.matrix_world.inverted() @ d @ initial[name] for name,d in deltas.items()}
        for name, mat in target.items():
            b = arm.pose.bones[name]
            parent = b.parent.name
            p = target.get(parent,arm.matrix_world.inverted() @ initial[parent])
            local = rest[name].inverted() @ rest[parent] @ p.inverted() @ mat
            loc, q, scale = local.decompose()
            if name in history and q.dot(history[name]) < 0:
                q.negate()
            history[name] = q.copy()
            b.rotation_mode = 'QUATERNION'
            b.rotation_quaternion = q
            b.location = loc
            for prop in ('location','rotation_quaternion'):
                b.keyframe_insert(data_path=prop, frame=f, group=name)



def camera():
    # The opening camera pose is shared with the original 03 shot.
    cam = s.camera
    for frame, azimuth, elevation, cy, cz, width in [
        (192,57,11,10.45,3.6,22.2),
        (212,48,11,10.3,3.93,22.4),
        (234,34,10,10.15,5.87,24.6),
        (252,42,8,10.,7.03,28.6),
        (272,67,6,9.94,7.17,28.1),
        (297,86,4,10,7.08,26.9),
        (335,61,6,10,7.04,26.45),
    ]:
        a,e = map(math.radians,(azimuth,elevation))
        d = Vector((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e)))
        cam.location = Vector((.34,cy,cz))+d*34
        cam.rotation_euler = (-d).to_track_quat('-Z','Y').to_euler()
        cam.data.ortho_scale=width
        for key in ('location','rotation_euler'):
            cam.keyframe_insert(data_path=key,frame=frame)
        cam.data.keyframe_insert(data_path='ortho_scale',frame=frame)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out',required=True,type=Path)
    args = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    path = args.out.absolute()
    if path.exists() or path.suffix.lower() != '.blend':
        raise ValueError('Choose an unused .blend filename')
    if not arm.animation_data.action.name.endswith('study 03'):
        raise ValueError('Open the 03 study first')
    rig()
    s.frame_end = LAST
    animate(range(FIRST,LAST+1))
    camera()
    s.frame_start = FIRST
    s.frame_set(LAST)
    for f, name in [(192,'GERWALK | Grip locked'), (206,'Extend legs'),
                    (213,'Back hinge'), (235,'Cockpit fold'), (260,'Head rise'),
                    (284,'Visor'), (308,'Sight'), (328,'BATTROID')]:
        s.timeline_markers.new(name,frame=f)
    arm.animation_data.action.name = 'Fighter to GERWALK to Battroid  |  Motion study 04'
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            view = area.spaces.active.region_3d
            view.view_location = (CX,10,7.1)
            view.view_distance = 22
            view.view_rotation = s.camera.rotation_euler.to_quaternion()
    note = bpy.data.texts['START HERE  |  使用说明与署名']
    previous = note.as_string()
    note.from_string("""YF-29 DURANDAL    /    GERWALK → BATTROID    /    04
Blender 5.3    •    24 fps    •    192–335（6 秒）

空格播放，数字小键盘 0 切入摄影机。第 192 帧为 03 版落稳的 G 姿态。
将起始帧改为 1 可连看飞行、G、B 三段。使用渲染预览查看目镜及机身材质。
原网格按已有接缝重新分组。B.Pack 控制背包，B.Bow 控制机鼻，B.Helmet 控制头盔。
调整头部时一并选择 B.Crest 和 B.Cannon.L/R。控制骨使用独立的姿态关键帧。
右手原握枪约束全程开启。右腕、右前臂转动时，枪跟随右拳。
这是姿态研究。胸腹和背包折叠处允许原件内部相交，未适配游戏骨架。
本版改动包括原件刚性绑定、关节动画、目镜材质与摄影。原工程署名见下方。

""" + previous.replace('B 形态的胸腰折叠、头部与背包机构仍需单独设计。',''))
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)


if __name__ == '__main__':
    main()
