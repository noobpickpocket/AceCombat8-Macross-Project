"""Mechanical landing gear tracks for gf_290. Angles are in the original Y-up hierarchy."""
import math
from mathutils import Quaternion, Vector
import bpy

GEAR_NODES = (
    "f_gear_parts00", "f_gear_parts01", "f_gear_parts02", "f_gear_parts03",
    "f_gear_parts04", "f_gear_parts05", "l_gear_cover", "r_gear_cover",
    "l_r_gear", "r_r_gear",
)


def _step(f, a, b):
    t = min(1., max(0., (f - a) / (b - a)))
    return t*t*(3 - 2*t)


def _qx(angle):
    return Quaternion((1, 0, 0), angle)


def _scissor(h):
    """Angles of two rigid torque links as the oleo shortens."""
    y1, z1 = .4647598, -.4870159
    y2, z2 = -.505, -.460
    y, z = y1+y2, z1+z2+h
    a, b, c = math.hypot(y1,z1), math.hypot(y2,z2), math.hypot(y,z)
    theta = math.atan2(z,y) + math.acos((c*c+a*a-b*b)/(2*a*c))
    phi = math.atan2(z-a*math.sin(theta), y-a*math.cos(theta))
    return theta-math.atan2(z1,y1), phi-math.atan2(z2,y2)


def apply(nodes):
    """Key original objects only. Wheels and axles inherit rigid transforms."""
    base = {name: (nodes[name].location.copy(), nodes[name].rotation_quaternion.copy())
            for name in GEAR_NODES}
    for name in GEAR_NODES:
        nodes[name].rotation_mode = "QUATERNION"
    def key(name, q=None, delta=None):
        o=nodes[name]
        if q is not None:
            o.rotation_quaternion = q
            o.keyframe_insert("rotation_quaternion",frame=f,group="Gear")
        if delta is not None:
            o.location = base[name][0]+delta
            o.keyframe_insert("location",frame=f,group="Gear")

    # Convert deployed vertical and aft displacements into each mount's parent frame.
    rad = math.radians
    mount=base["f_gear_parts00"][1]
    hinge=Vector((0, .2926, .3895))
    for f in [1,*range(36,97),300]:
        nose = _step(f,42,79)
        rear = _step(f,36,80)
        doors = _step(f,78,96)
        stroke = .35*_step(f,37,68)
        key("f_gear_parts00", mount @ _qx(rad(-86)*nose),
            mount @ Vector((0,-.0123868, -.55*_step(f,39,69))))
        key("f_gear_parts05", delta=Vector((0,stroke,0)))
        a,b=_scissor(stroke)
        key("f_gear_parts01",_qx(a))
        key("f_gear_parts02",_qx(b-a))
        # Fold the forward launch bar against the upper strut before retracting.
        key("f_gear_parts03",base["f_gear_parts03"][1] @ _qx(rad(-59)*_step(f,36,55)))
        # The mesh's drag brace pin is offset from its exported object origin.
        # Keep the lower pin seated while counter-rotating this brace.
        brace=_qx(rad(101)*nose)
        key("f_gear_parts04",brace,hinge-brace@hinge)
        for side in ("l","r"):
            main = side+"_r_gear"
            mq = base[main][1]
            key(main, mq @ _qx(rad(78)*rear),
                mq @ Vector((0,.0115068-.09*rear,.55*rear)))
            door=side+"_gear_cover"
            # The local bind pose from mf_290 is the identity on each door.
            key(door,base[door][1].slerp(Quaternion(),doors))
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    return GEAR_NODES
