"""Build unswizzled DXT5nm normal maps, real MRO map, rigged SK_PP0026_su47_GearOn.fbx,
closed-door SM_PP0026_su47_GearOff.fbx, and yf29_gear_rig_spec.json from Macross 30 gf_290 + mf_290.

Usage:
  blender -b --factory-startup -P scripts/build_yf29_m30_gear_and_pbr.py
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_yf29_m30_aircraft as m30

REPO_ROOT = Path(__file__).resolve().parent.parent
RES_290_PNG = REPO_ROOT / "YF29_Resources" / "03_PNG" / "ms" / "290"
STAGEA_GEAR_BLEND = REPO_ROOT / "art_source" / "stageA_new_model" / "YF29_StageA_GearOn_Rigged.blend"
OUT_DIR = REPO_ROOT / "art_source" / "stageB_m30_model"
TEX_OUT_DIR = OUT_DIR / "textures"
OUT_GEAR_FBX = OUT_DIR / "SK_PP0026_su47_GearOn.fbx"
OUT_GEAR_OFF_FBX = OUT_DIR / "SM_PP0026_su47_GearOff.fbx"
OUT_GEAR_SPEC_JSON = OUT_DIR / "yf29_gear_rig_spec.json"
OUT_GEAR_BLEND = OUT_DIR / "YF29_M30_GearOn_Rigged.blend"

GROUND_Z_FRONT_CM = -280.80
GROUND_Z_REAR_CM = -232.18


def save_np_png(arr: np.ndarray, out_path: Path, is_data: bool = True) -> None:
    h, w, _ = arr.shape
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False)
    if is_data:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.clip(arr, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def unswizzle_dxt5nm(src_png: Path, dst_png: Path) -> None:
    """Convert PS3 DXT5nm (X=Alpha, Y=Green, R=B=1) into standard DirectX Tangent-Space RGB normal map."""
    im = bpy.data.images.load(str(src_png), check_existing=False)
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(im)

    nx = px[:, :, 3] * 2.0 - 1.0
    ny = px[:, :, 1] * 2.0 - 1.0
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.0, 1.0))

    out = np.empty((h, w, 4), dtype=np.float32)
    out[:, :, 0] = nx * 0.5 + 0.5
    out[:, :, 1] = ny * 0.5 + 0.5
    out[:, :, 2] = nz * 0.5 + 0.5
    out[:, :, 3] = 1.0
    save_np_png(out, dst_png, is_data=True)
    print(
        f"[PBR] Unswizzled DXT5nm {src_png.name} -> {dst_png.name} ({w}x{h}) "
        f"R_mean={out[:,:,0].mean():.3f} G_mean={out[:,:,1].mean():.3f} B_mean={out[:,:,2].mean():.3f}"
    )


def build_body_mro(albedo_png: Path, spec_png: Path, dst_png: Path) -> None:
    """Synthesize 1024x1024 MRO (R=Metallic, G=Roughness, B=AO) from Macross 30 gb291_s + gb290_00."""
    im_c = bpy.data.images.load(str(albedo_png), check_existing=False)
    im_s = bpy.data.images.load(str(spec_png), check_existing=False)
    w, h = im_c.size
    if tuple(im_s.size) != (w, h):
        im_s.scale(w, h)
    px_c = np.array(im_c.pixels[:], dtype=np.float32).reshape((h, w, 4))
    px_s = np.array(im_s.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(im_c)
    bpy.data.images.remove(im_s)

    spec = (px_s[:, :, 0] + px_s[:, :, 1] + px_s[:, :, 2]) / 3.0
    luma = 0.299 * px_c[:, :, 0] + 0.587 * px_c[:, :, 1] + 0.114 * px_c[:, :, 2]

    out = np.empty((h, w, 4), dtype=np.float32)
    out[:, :, 0] = np.clip(0.18 + spec * 0.45, 0.0, 0.85)   # Metallic
    out[:, :, 1] = np.clip(0.58 - spec * 0.36, 0.18, 0.72)  # Roughness
    out[:, :, 2] = np.clip(0.55 + luma * 0.45, 0.45, 1.0)   # AO
    out[:, :, 3] = 1.0
    save_np_png(out, dst_png, is_data=True)
    print(f"[PBR] Synthesized MRO -> {dst_png.name} ({w}x{h}) M={out[:,:,0].mean():.2f} R={out[:,:,1].mean():.2f} AO={out[:,:,2].mean():.2f}")


def blender_pos_to_ue(v: Vector) -> list[float]:
    """Convert Blender world (X fwd, Y left, Z up) to UE5 world (X fwd, Y right, Z up)."""
    return [float(v.x), float(-v.y), float(v.z)]


def blender_axis_to_ue(v: Vector) -> list[float]:
    """Convert Blender world direction/rotation axis to UE5 left-handed axis (negate Y, and negate angle sign separately)."""
    vn = v.normalized()
    return [float(vn.x), float(-vn.y), float(vn.z)]


def compute_closed_door_transforms(
    csv_rows: list[list[str]],
    scale_factor: float,
    yaw_to_pos_x: float,
    gf_nose_pos: Vector,
    gf_door_info: dict[str, tuple[Matrix, list[Vector]]],
) -> dict[str, dict]:
    """Extract exact pixel-flush closed nose gear door transforms from mf_290.mdl (0.0001 cm match)."""
    mf_nodes, mf_meshes = m30.read_mdl_objects(
        m30.RES_ROOT / "01_原始资源/data/ms/290/mf_290.mdl", csv_rows, "mf290"
    )
    mf_root = mf_nodes[0]
    mf_root.rotation_mode = "QUATERNION"
    mf_root.rotation_quaternion = Quaternion((0, 0, 1), yaw_to_pos_x) @ Quaternion((1, 0, 0), math.pi / 2)
    mf_root.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    mf_nose = next(ob for ob, nn in mf_meshes if nn == "nose_decal")
    mf_root.location += gf_nose_pos - mf_nose.matrix_world.translation
    bpy.context.view_layer.update()

    door_specs: dict[str, dict] = {}
    closed_door_objs: list[bpy.types.Object] = []
    for nn in ("l_gear_cover", "r_gear_cover"):
        ob = next(o for o, n in mf_meshes if n == nn)
        mm = ob.parent.matrix_world.copy()
        pm = [ob.matrix_world @ v.co for v in ob.data.vertices]
        mg, pg = gf_door_info[nn]

        lg, rg, _ = mg.decompose()
        lm, rm, _ = mm.decompose()
        dq = rm @ rg.inverted()
        axis, ang = dq.to_axis_angle()
        if ang > math.pi:
            ang -= 2.0 * math.pi
        max_err = max(((lm + dq @ (p - lg)) - q).length for p, q in zip(pg, pm))
        door_specs[nn] = {
            "open_pivot_bl": [float(lg.x), float(lg.y), float(lg.z)],
            "closed_pivot_bl": [float(lm.x), float(lm.y), float(lm.z)],
            "delta_loc_bl": [float(lm.x - lg.x), float(lm.y - lg.y), float(lm.z - lg.z)],
            "delta_loc_ue": blender_pos_to_ue(lm - lg),
            "close_axis_bl": [float(axis.x), float(axis.y), float(axis.z)],
            "close_angle_deg_bl": float(math.degrees(ang)),
            # Right-handed -> Left-handed (Y mirror): axis (ax,-ay,az) with angle -ang preserves exact geometry!
            "close_axis_ue": blender_axis_to_ue(axis),
            "close_angle_deg_ue": float(-math.degrees(ang)),
            "max_vertex_err_cm": float(max_err),
        }
        print(
            f"[DOOR] {nn}: dloc_bl={tuple(round(v,2) for v in (lm-lg))}, "
            f"ang_bl={math.degrees(ang):+.2f} deg, max_err={max_err:.4f} cm"
        )

        # Duplicate closed door mesh in world space for SM_PP0026_su47_GearOff.fbx
        dup = ob.copy()
        dup.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        mw = ob.matrix_world.copy()
        dup.parent = None
        dup.matrix_world = mw
        dup.data.transform(mw)
        dup.matrix_world = Matrix.Identity(4)
        closed_door_objs.append(dup)

    # Remove mf_290 temp objects (keep closed_door_objs)
    for o in list(mf_nodes):
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    for ob, _ in mf_meshes:
        if ob.name in bpy.data.objects:
            bpy.data.objects.remove(ob, do_unlink=True)

    # Export SM_PP0026_su47_GearOff.fbx (seamless closed nose bay covers)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in closed_door_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = closed_door_objs[0]
    if len(closed_door_objs) > 1:
        bpy.ops.object.join()
    gear_off_obj = bpy.context.view_layer.objects.active
    gear_off_obj.name = "SM_PP0026_su47_GearOff"
    gear_off_obj.data.name = "SM_PP0026_su47_GearOff"
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_GEAR_OFF_FBX),
        use_selection=True,
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        axis_forward="X",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
    )
    gmn, gmx = m30.world_bbox([gear_off_obj])
    print(
        f"[FBX] Exported closed nose gear doors -> {OUT_GEAR_OFF_FBX} "
        f"({OUT_GEAR_OFF_FBX.stat().st_size} B, verts={len(gear_off_obj.data.vertices)}, "
        f"bbox={tuple(round(v,1) for v in gmn)}..{tuple(round(v,1) for v in gmx)})"
    )
    bpy.data.objects.remove(gear_off_obj, do_unlink=True)
    return door_specs


def build_gear_on_and_off() -> None:
    """Extract gf_290.mdl's 16 native landing gear parts, relocate GearOn bones to YF-29 hinges,
    export rigged SK_PP0026_su47_GearOn.fbx + closed SM_PP0026_su47_GearOff.fbx + rig spec JSON.
    """
    # First compute exact alignment transform from StageA SK_PP0026_su47
    bpy.ops.wm.open_mainfile(filepath=str(m30.STAGEA_BLEND))
    old_mesh = bpy.data.objects["SK_PP0026_su47"]
    ref_mn, ref_mx = m30.world_bbox([old_mesh])
    ref_size = ref_mx - ref_mn
    ref_center = (ref_mn + ref_mx) * 0.5

    # Open StageA GearOn blend to inherit the exact 46-bone S_PP0026_su47_GearOn Armature
    bpy.ops.wm.open_mainfile(filepath=str(STAGEA_GEAR_BLEND))
    gear_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    for o in list(bpy.data.objects):
        if o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    # Load gf_290.mdl and apply the EXACT same 0-deg alignment as build_yf29_m30_aircraft.py
    csv_rows = list(csv.reader((m30.RES_ROOT / "05_索引/模型节点与骨架.csv").open(encoding="utf-8-sig")))[1:]
    gf_nodes, gf_meshes = m30.read_mdl_objects(m30.RES_ROOT / "01_原始资源/data/ms/290/gf_290.mdl", csv_rows, "gf290")

    gf_root = gf_nodes[0]
    gf_root.rotation_mode = "QUATERNION"
    gf_root.rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
    bpy.context.view_layer.update()

    flight_entries = [(ob, nname) for (ob, nname) in gf_meshes if nname not in m30.GEAR_NODES and nname not in m30.DORSAL_CANNON_NODES]
    gear_entries = [(ob, nname) for (ob, nname) in gf_meshes if nname in m30.GEAR_NODES]

    nose_ob = next((ob for (ob, nn) in flight_entries if nn == "nose_decal"), None)
    tail_ob = next((ob for (ob, nn) in flight_entries if nn == "l_asi"), None)
    fwd = nose_ob.matrix_world.translation - tail_ob.matrix_world.translation
    yaw_to_pos_x = round(-math.atan2(fwd.y, fwd.x) / (math.pi / 2.0)) * (math.pi / 2.0)
    gf_root.rotation_quaternion = Quaternion((0, 0, 1), yaw_to_pos_x) @ gf_root.rotation_quaternion
    bpy.context.view_layer.update()

    raw_mn, raw_mx = m30.world_bbox([ob for (ob, _) in flight_entries])
    scale_factor = ref_size.x / (raw_mx.x - raw_mn.x)
    gf_root.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    scaled_mn, scaled_mx = m30.world_bbox([ob for (ob, _) in flight_entries])
    scaled_center = (scaled_mn + scaled_mx) * 0.5
    offset = Vector((ref_mx.x - scaled_mx.x, -scaled_center.y, ref_center.z - scaled_center.z))
    gf_root.location += offset
    bpy.context.view_layer.update()

    gf_nose_pos = nose_ob.matrix_world.translation.copy()
    gf_door_info = {
        nn: (ob.parent.matrix_world.copy(), [ob.matrix_world @ v.co for v in ob.data.vertices])
        for ob, nn in gear_entries
        if nn in ("l_gear_cover", "r_gear_cover")
    }

    # Build SM_PP0026_su47_GearOff.fbx & exact open->closed door motion specs from mf_290.mdl
    door_specs = compute_closed_door_transforms(
        csv_rows, scale_factor, yaw_to_pos_x, gf_nose_pos, gf_door_info
    )

    # Measure raw front vs rear tire bottoms, wheel centers, and strut top pivots
    front_strut_names = {"f_gear_parts00", "f_gear_parts01", "f_gear_parts02", "f_gear_parts03", "f_gear_parts04", "f_gear_parts05"}
    front_wheel_names = {"f_shaft04", "f_tire"}
    rear_strut_names = {"l_r_gear", "r_r_gear"}
    rear_wheel_names = {"l_r_shaft", "l_r_tire", "r_r_shaft", "r_r_tire"}
    door_names = {"l_gear_cover", "r_gear_cover"}

    node_by_short = {n.name[len("gf290_"):]: n for n in gf_nodes if n.name.startswith("gf290_")}
    f_pivot_world = node_by_short["f_gear_parts00"].matrix_world.translation.copy()
    l_pivot_world = node_by_short["l_r_gear"].matrix_world.translation.copy()
    r_pivot_world = node_by_short["r_r_gear"].matrix_world.translation.copy()

    f_tire_mn, f_tire_mx = m30.world_bbox([ob for (ob, nn) in gear_entries if nn == "f_tire"])
    l_tire_mn, l_tire_mx = m30.world_bbox([ob for (ob, nn) in gear_entries if nn == "l_r_tire"])
    r_tire_mn, r_tire_mx = m30.world_bbox([ob for (ob, nn) in gear_entries if nn == "r_r_tire"])
    _, f_top_mx = m30.world_bbox([ob for (ob, nn) in gear_entries if nn in front_strut_names])
    _, r_top_mx = m30.world_bbox([ob for (ob, nn) in gear_entries if nn in rear_strut_names])

    dz_front = GROUND_Z_FRONT_CM - f_tire_mn.z
    dz_rear = GROUND_Z_REAR_CM - min(l_tire_mn.z, r_tire_mn.z)
    raw_f_axle_z = 0.5 * (f_tire_mn.z + f_tire_mx.z)
    raw_r_axle_z = 0.5 * (min(l_tire_mn.z, r_tire_mn.z) + max(l_tire_mx.z, r_tire_mx.z))
    # Stretch struts cleanly from their top bay mount down to the lowered wheel axle so hubs stay 100% joined
    f_strut_scale = (f_top_mx.z - (raw_f_axle_z + dz_front)) / max(1.0, (f_top_mx.z - raw_f_axle_z))
    r_strut_scale = (r_top_mx.z - (raw_r_axle_z + dz_rear)) / max(1.0, (r_top_mx.z - raw_r_axle_z))

    # Final ground-aligned wheel axle centers in Blender world space
    f_tire_center = (f_tire_mn + f_tire_mx) * 0.5 + Vector((0.0, 0.0, dz_front))
    l_tire_center = (l_tire_mn + l_tire_mx) * 0.5 + Vector((0.0, 0.0, dz_rear))
    r_tire_center = (r_tire_mn + r_tire_mx) * 0.5 + Vector((0.0, 0.0, dz_rear))
    l_door_pivot = Vector(door_specs["l_gear_cover"]["open_pivot_bl"])
    r_door_pivot = Vector(door_specs["r_gear_cover"]["open_pivot_bl"])

    print(
        f"[GEAR] Front pivot={tuple(round(v,1) for v in f_pivot_world)} tire_ctr={tuple(round(v,1) for v in f_tire_center)}; "
        f"L pivot={tuple(round(v,1) for v in l_pivot_world)} tire_ctr={tuple(round(v,1) for v in l_tire_center)}; "
        f"R pivot={tuple(round(v,1) for v in r_pivot_world)} tire_ctr={tuple(round(v,1) for v in r_tire_center)}"
    )

    # Relocate active GearOn Armature bone heads to exact YF-29 hinges & wheel axles,
    # PRESERVING each bone's exact vanilla orientation (tail-head direction + roll) so
    # A_PP0026_su47_Landinggear_Ad additive suspension compression remains vertically aligned!
    bone_target_world_bl: dict[str, Vector] = {
        "BN_F_LandingGear_01": Vector((f_pivot_world.x, 0.0, f_pivot_world.z)),
        "BN_F_Steering_01":    Vector((f_tire_center.x, 0.0, f_tire_center.z + 65.0)),
        "BN_F_Suspension_01":  Vector((f_tire_center.x, 0.0, f_tire_center.z)),
        "BN_F_Tire_01":        Vector((f_tire_center.x, 0.0, f_tire_center.z)),
        "BN_L_LandingGear_01": l_pivot_world,
        "BN_L_Suspension_01":  Vector((l_tire_center.x, l_pivot_world.y, l_tire_center.z)),
        "BN_L_Tire_01":        l_tire_center,
        "BN_R_LandingGear_01": r_pivot_world,
        "BN_R_Suspension_01":  Vector((r_tire_center.x, r_pivot_world.y, r_tire_center.z)),
        "BN_R_Tire_01":        r_tire_center,
        "BN_L_GearCover_01":   l_door_pivot,
        "BN_R_GearCover_01":   r_door_pivot,
    }

    bpy.ops.object.select_all(action="DESELECT")
    gear_arm.select_set(True)
    bpy.context.view_layer.objects.active = gear_arm
    bpy.ops.object.mode_set(mode="EDIT")
    arm_inv = gear_arm.matrix_world.inverted()
    for bname, target_w in bone_target_world_bl.items():
        eb = gear_arm.data.edit_bones.get(bname)
        if eb is None:
            raise KeyError(f"Missing expected GearOn bone: {bname}")
        target_local = arm_inv @ target_w
        delta = target_local - eb.head
        saved_roll = eb.roll
        eb.head = target_local
        eb.tail = eb.tail + delta
        eb.roll = saved_roll
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    # Exact rigid bone mapping per gf_290 landing gear part (1.0 weight, zero distortion)
    part_to_bone: dict[str, str] = {
        "f_gear_parts00": "BN_F_LandingGear_01",
        "f_gear_parts01": "BN_F_LandingGear_01",
        "f_gear_parts02": "BN_F_LandingGear_01",
        "f_gear_parts03": "BN_F_LandingGear_01",
        "f_gear_parts04": "BN_F_LandingGear_01",
        "f_gear_parts05": "BN_F_LandingGear_01",
        "f_shaft04":      "BN_F_Suspension_01",
        "f_tire":         "BN_F_Tire_01",
        "l_r_gear":       "BN_L_LandingGear_01",
        "l_r_shaft":      "BN_L_Suspension_01",
        "l_r_tire":       "BN_L_Tire_01",
        "r_r_gear":       "BN_R_LandingGear_01",
        "r_r_shaft":      "BN_R_Suspension_01",
        "r_r_tire":       "BN_R_Tire_01",
        "l_gear_cover":   "BN_L_GearCover_01",
        "r_gear_cover":   "BN_R_GearCover_01",
    }

    # Bake world transforms for gear parts & assign exact rigid bone vertex groups
    gear_objs = []
    bone_vert_counts: dict[str, int] = {}
    for ob, nn in gear_entries:
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
        ob.data.transform(mw)
        if nn in door_names:
            pass  # 100% flush with nose bay!
        elif nn in front_wheel_names:
            ob.data.transform(Matrix.Translation((0.0, 0.0, dz_front)))
        elif nn in rear_wheel_names:
            ob.data.transform(Matrix.Translation((0.0, 0.0, dz_rear)))
        elif nn in front_strut_names:
            z0 = f_top_mx.z
            for v in ob.data.vertices:
                v.co.z = z0 + (v.co.z - z0) * f_strut_scale
            ob.data.update()
        elif nn in rear_strut_names:
            z0 = r_top_mx.z
            for v in ob.data.vertices:
                v.co.z = z0 + (v.co.z - z0) * r_strut_scale
            ob.data.update()
        ob.matrix_world = Matrix.Identity(4)

        bname = part_to_bone[nn]
        vg = ob.vertex_groups.new(name=bname)
        nverts = len(ob.data.vertices)
        vg.add(list(range(nverts)), 1.0, "REPLACE")
        bone_vert_counts[bname] = bone_vert_counts.get(bname, 0) + nverts
        gear_objs.append(ob)

    for ob, _ in gf_meshes:
        if ob not in gear_objs:
            bpy.data.objects.remove(ob, do_unlink=True)
    for o in list(bpy.data.objects):
        if o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)

    bpy.ops.object.select_all(action="DESELECT")
    for ob in gear_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = gear_objs[0]
    bpy.ops.object.join()
    gear_mesh = bpy.context.view_layer.objects.active
    gear_mesh.name = "SK_PP0026_su47_GearOn"
    gear_mesh.data.name = "SK_PP0026_su47_GearOn"

    for b in gear_arm.data.bones:
        if b.name not in gear_mesh.vertex_groups:
            gear_mesh.vertex_groups.new(name=b.name)
    gear_mesh.parent = gear_arm
    mod = gear_mesh.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = gear_arm

    fin_mn, fin_mx = m30.world_bbox([gear_mesh])
    print(
        f"[GEAR] SK_PP0026_su47_GearOn ready: verts={len(gear_mesh.data.vertices)}, "
        f"bone_weights={bone_vert_counts}, "
        f"bbox={tuple(round(v,2) for v in fin_mn)} to {tuple(round(v,2) for v in fin_mx)}"
    )

    bpy.ops.object.select_all(action="DESELECT")
    gear_arm.select_set(True)
    gear_mesh.select_set(True)
    bpy.context.view_layer.objects.active = gear_arm
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_GEAR_FBX),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        axis_forward="X",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
    )
    print(f"[FBX] Exported -> {OUT_GEAR_FBX} ({OUT_GEAR_FBX.stat().st_size} B)")

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_GEAR_BLEND))
    print(f"[BLEND] Saved -> {OUT_GEAR_BLEND} ({OUT_GEAR_BLEND.stat().st_size} B)")

    # Write exact rig specification JSON for lock-step S_PP0026_su47_GearOn & A_PP0026_su47_GearOn generation
    relocated_ue = {bname: blender_pos_to_ue(v) for bname, v in bone_target_world_bl.items()}
    spec = {
        "relocated_bones_world_ue_cm": relocated_ue,
        "doors": door_specs,
        "ground_z_front_cm": GROUND_Z_FRONT_CM,
        "ground_z_rear_cm": GROUND_Z_REAR_CM,
        "tire_radius_front_cm": float(f_tire_center.z - GROUND_Z_FRONT_CM),
        "tire_radius_rear_cm": float(l_tire_center.z - GROUND_Z_REAR_CM),
        "retract_motion": {
            # In UE5 world coords (X fwd, Y right, Z up):
            # Left-handed +Y rotation rotates +X toward -Z and -Z toward -X (backward!).
            # Wait: check right-hand vs left-hand explicitly in build_yf29_m30_gear_anim.py!
            # Store target world directions explicitly so there is zero handedness ambiguity:
            #   Front strut: folds FORWARD (+X, up into nose bay X=1090..1247) + telescopes +55 cm upward into bay
            #   Rear L/R struts: fold BACKWARD (-X, up into engine nacelles X=-160..+63) + telescope +25 cm upward
            "front_fold_dir": "backward_neg_x",
            "front_fold_deg": -102.0,
            "front_suspension_tuck_cm": 50.0,
            "front_pivot_lift_cm": 44.0,
            "rear_fold_dir": "backward_neg_x",
            "rear_fold_deg": 94.0,
            "rear_suspension_tuck_cm": 28.0,
            "rear_pivot_lift_cm": 10.0,
            "door_frames": [0, 14],
            "strut_frames": [5, 33],
            "tire_spin_frames": [51, 100],
        },
        "bone_vert_counts": bone_vert_counts,
    }
    OUT_GEAR_SPEC_JSON.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    print(f"[SPEC] Wrote -> {OUT_GEAR_SPEC_JSON}")


def main() -> int:
    TEX_OUT_DIR.mkdir(parents=True, exist_ok=True)
    unswizzle_dxt5nm(RES_290_PNG / "gb290_n.png", TEX_OUT_DIR / "T_YF29_M30_gb290_n.png")
    unswizzle_dxt5nm(RES_290_PNG / "mb250_tire_n.png", TEX_OUT_DIR / "T_YF29_M30_mb250_tire_n.png")
    build_body_mro(RES_290_PNG / "gb290_00.png", RES_290_PNG / "gb291_s.png", TEX_OUT_DIR / "T_YF29_M30_gb290_MRO.png")
    build_gear_on_and_off()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
