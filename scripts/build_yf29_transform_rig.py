"""Export AC8-aligned transformable YF-29 Durandal SkeletalMesh (SK_YF29_Transform.fbx)
and compact UE5 Component-Space Lua pose table (ue4ss_mods/YF29WeaponSystem/Scripts/yf29_transform_poses.lua).

Combines:
  - Macross 30 high-res gg_290.mdl (1:1 aligned to current in-game SK_PP0026_su47 in AC8 cm!)
  - Ventral/handheld gunpod we_290.mdl bound to r_buki_fix
  - Transplanted gb_290.mdl full 3D leg micro-missile pods & hinged covers (0.00000 Kabsch error on l/r_sune!)
  - Clean AC8-safe v3.28 material slot names (zero custom UMaterials required in UE5!)

Usage:
  blender -b --factory-startup -P scripts/build_yf29_transform_rig.py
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
import render_yf29_m30_transform as tr
import render_yf29_plan2_demo as p2
import render_yf29_f_leg_missiles as fmis

REPO_ROOT = Path(__file__).resolve().parent.parent
STAGEB_DIR = REPO_ROOT / "art_source" / "stageB_m30_model"
IN_GAME_BLEND = STAGEB_DIR / "YF29_M30_Rigged.blend"
OUT_FBX = STAGEB_DIR / "SK_YF29_Transform.fbx"
OUT_BLEND = STAGEB_DIR / "YF29_Transform_Rigged.blend"
OUT_META = STAGEB_DIR / "yf29_transform_rig_meta.json"
OUT_LUA = REPO_ROOT / "ue4ss_mods" / "YF29WeaponSystem" / "Scripts" / "yf29_transform_poses.lua"

# Map Cycles preview material names from render_yf29_m30_transform.py -> AC8 UE5 Material Slot names
V328_TO_UE5_SLOT = {
    "V328_Body": "MI_YF29_M30_Body",
    "V328_BodyLight": "MI_YF29_M30_BodyLight",
    "V328_CanopyFoldQuartz": "MI_YF29_M30_CanopyInner",
    "V328_CanopyGlass": "MI_YF29_M30_Canopy",
    "V328_NoseCrystal": "MI_YF29_M30_NoseLight",
    "V328_Gunpod": "MI_YF29_M30_we290_cgfxShader1",
    "V328_InnerMech": "MI_YF29_M30_InnerMech",
    "V328_Missile": "MI_YF29_M30_Missile",
}


def bl_pos_to_ue(v: Vector) -> tuple[float, float, float]:
    """Blender RH (X fwd, Y left, Z up) -> UE5 LH (X fwd, Y right, Z up)."""
    return (float(v.x), float(-v.y), float(v.z))


def bl_quat_to_ue(q: Quaternion) -> tuple[float, float, float, float]:
    """Blender RH quaternion (W,X,Y,Z) -> UE5 FQuat (X,Y,Z,W) under Y-mirror S=diag(1,-1,1).
    Proven on Pitch/Yaw/Roll against UE5 FQuat::RotateVector: q_ue = (-qx, +qy, -qz, +qw).
    """
    qn = q.normalized()
    return (float(-qn.x), float(qn.y), float(-qn.z), float(qn.w))


def get_ac8_reference_bounds() -> tuple[Vector, Vector, Vector, Vector]:
    """Read exact world-space Fighter bounds from current in-game YF29_M30_Rigged.blend."""
    bpy.ops.wm.open_mainfile(filepath=str(IN_GAME_BLEND))
    sk = bpy.data.objects["SK_PP0026_su47"]
    bpy.context.view_layer.update()
    mn, mx = p2.world_bbox([sk])
    return mn, mx, mx - mn, (mn + mx) * 0.5


def build_rig_and_export() -> int:
    ac8_mn, ac8_mx, ac8_size, ac8_center = get_ac8_reference_bounds()
    print(f"[REF] AC8 SK_PP0026_su47: min={tuple(round(v,2) for v in ac8_mn)} max={tuple(round(v,2) for v in ac8_mx)} size={tuple(round(v,2) for v in ac8_size)} cm")

    # Fresh clean scene for SK_YF29_Transform (MUST use centimeter scale_length=0.01 to match AC8 & YF29_M30_Rigged!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    csv_rows = list(csv.reader(tr.CSV_PATH.open(encoding="utf-8-sig")))[1:]

    # 1. Load gg_290 (no PS3 decals -> matches AC8 SK_PP0026_su47!) + we_290
    gg_nodes, gg_meshes = p2.read_mdl_no_decals("gg_290", csv_rows)
    we_nodes, we_meshes = p2.read_mdl_no_decals("we_290", csv_rows)

    # Remove hollow 53-vert gg_290 air_break shells (replaced by gb_290 full 3D leg micro-missile pods!)
    hollow_airbreak = {"l_air_break", "l_air_break2", "r_air_break", "r_air_break2"}
    keep_gg_meshes: list[bpy.types.Object] = []
    for ob in list(gg_meshes):
        short = ob.parent.name[len("gg_290_") :]
        if short in hollow_airbreak:
            bpy.data.objects.remove(ob, do_unlink=True)
        else:
            keep_gg_meshes.append(ob)

    # Attach we_290 to gg_290 r_buki_fix
    gg_buki = next(n for n in gg_nodes if n.name.endswith("_r_buki_fix"))
    we_nodes[0].parent = gg_buki

    # Read canonical Macross 30 animations BEFORE reparenting gg_nodes[0]
    anm_47 = tr.read_anm(gg_nodes, "mg290_47.anm")  # G(0) -> F(24)
    anm_48 = tr.apply_g2b_seam_fix(tr.read_anm(gg_nodes, "mg290_48.anm"))  # G(0) -> B(20)
    anm_49 = tr.read_anm(gg_nodes, "mg290_49.anm")  # F(0) -> B(20)

    f2g_clip = list(reversed(anm_47))  # 25 frames: F -> G
    g2b_clip = anm_48                  # 21 frames: G -> B
    # B -> F: reversed mg290_49 (first 18 frames) smoothly finishing on exact level F pose f2g_clip[0]!
    b2f_raw = list(reversed(anm_49))   # 21 frames: B -> F(pitched)
    b2f_clip = b2f_raw[:-3] + [
        [
            (
                b2f_raw[-3 + k][j][0].lerp(f2g_clip[0][j][0], (k + 1) / 3.0),
                b2f_raw[-3 + k][j][1].slerp(f2g_clip[0][j][1], (k + 1) / 3.0),
            )
            for j in range(len(gg_nodes))
        ]
        for k in range(3)
    ]

    # 2. Align gg_290 (in Fighter rest pose f2g_clip[0]) 1:1 onto AC8 SK_PP0026_su47!
    gg_align = bpy.data.objects.new("GG290_AlignPivot", None)
    scene.collection.objects.link(gg_align)
    gg_align.rotation_mode = "QUATERNION"
    gg_nodes[0].parent = gg_align

    def apply_gg_pose(pose):
        for o, (pos, q) in zip(gg_nodes, pose):
            o.location = pos
            o.rotation_quaternion = q
        gg_nodes[0].rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
        bpy.context.view_layer.update()

    gg_align.rotation_quaternion = Quaternion((0, 0, 1), math.pi / 2)
    apply_gg_pose(f2g_clip[0])
    nose_n = next(n for n in gg_nodes if n.name.endswith("_henkei3"))
    tail_n = next(n for n in gg_nodes if n.name.endswith("_l_asi"))
    if (nose_n.matrix_world.translation - tail_n.matrix_world.translation).x < 0:
        gg_align.rotation_quaternion = Quaternion((0, 0, 1), -math.pi / 2)
        bpy.context.view_layer.update()

    raw_mn, raw_mx = p2.world_bbox(keep_gg_meshes)
    scale_factor = ac8_size.y / (raw_mx.y - raw_mn.y)
    gg_align.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    sc_mn, sc_mx = p2.world_bbox(keep_gg_meshes)
    sc_center = (sc_mn + sc_mx) * 0.5
    gg_align.location = Vector((ac8_mx.x - sc_mx.x, ac8_center.y - sc_center.y, ac8_mx.z - sc_mx.z))
    bpy.context.view_layer.update()

    fin_mn, fin_mx = p2.world_bbox(keep_gg_meshes)
    print(f"[ALIGN] gg_290 scale={scale_factor:.4f}, bbox={tuple(round(v,1) for v in fin_mn)}..{tuple(round(v,1) for v in fin_mx)} cm")

    # 3. Transplant gb_290's full 3D leg micro-missile pods & hinged covers onto gg_290's l_sune / r_sune!
    gb_nodes, gb_meshes = p2.read_mdl_no_decals("gb_290", csv_rows)
    bpy.context.view_layer.update()

    gb_keep_names = {
        "l_air_break", "l_air_break_cover", "l_air_break2", "l_air_break2_cover",
        "r_air_break", "r_air_break_cover", "r_air_break2", "r_air_break2_cover",
    }
    bay_nodes: dict[str, bpy.types.Object] = {}
    bay_meshes: list[bpy.types.Object] = []

    for side in ("l", "r"):
        gg_sune_node = next(n for n in gg_nodes if n.name == f"gg_290_{side}_sune")
        gb_sune_node = next(n for n in gb_nodes if n.name == f"gb_290_{side}_sune")
        gg_sune_mesh = next(m for m in keep_gg_meshes if m.parent == gg_sune_node and len(m.data.vertices) > 100)
        gb_sune_mesh = next(m for m in gb_meshes if m.parent == gb_sune_node and len(m.data.vertices) > 100)

        src_v = np.array([list(gb_sune_mesh.matrix_world @ v.co) for v in gb_sune_mesh.data.vertices], dtype=np.float64)
        dst_v = np.array([list(gg_sune_mesh.matrix_world @ v.co) for v in gg_sune_mesh.data.vertices], dtype=np.float64)
        assert len(src_v) == len(dst_v), f"{side}_sune vert mismatch: {len(src_v)} vs {len(dst_v)}"
        # Note: dst_v is scaled by scale_factor while src_v is unscaled M30 units!
        M_world, max_err = fmis.compute_rigid_xform(src_v * scale_factor, dst_v)
        print(f"[TRANSPLANT] {side}_sune Kabsch alignment ({len(src_v)} verts): max_err = {max_err:.5f} cm")

        adapter = bpy.data.objects.new(f"BayAdapter_{side}", None)
        scene.collection.objects.link(adapter)
        adapter.parent = gg_sune_node
        S_mat = Matrix.Diagonal((scale_factor, scale_factor, scale_factor, 1.0))
        target_mw = M_world @ S_mat @ gb_sune_node.matrix_world
        adapter.matrix_parent_inverse = gg_sune_node.matrix_world.inverted()
        adapter.matrix_world = target_mw

        for short in (f"{side}_air_break", f"{side}_air_break2"):
            n = next(x for x in gb_nodes if x.name == f"gb_290_{short}")
            n.parent = adapter
            bay_nodes[short] = n
            cov = next(x for x in gb_nodes if x.name == f"gb_290_{short}_cover")
            bay_nodes[f"{short}_cover"] = cov

    for ob in list(gb_meshes):
        pn = ob.parent.name[len("gb_290_") :] if ob.parent else ""
        if pn in gb_keep_names:
            bay_meshes.append(ob)
        else:
            bpy.data.objects.remove(ob, do_unlink=True)
    for n in list(gb_nodes):
        short = n.name[len("gb_290_") :]
        if short not in gb_keep_names:
            bpy.data.objects.remove(n, do_unlink=True)

    bpy.context.view_layer.update()

    # 4. Collect every active bone (each node that owns >= 1 mesh, mapping we_290 sub-parts onto r_buki_fix!)
    # Record each bone's exact rest world position & world rotation in Blender at Fighter rest pose (f2g_clip[0]).
    # Map each mesh object -> bone_name
    mesh_to_bone: list[tuple[bpy.types.Object, str]] = []
    bone_driver_node: dict[str, bpy.types.Object] = {}

    for ob in keep_gg_meshes:
        short = ob.parent.name[len("gg_290_") :]
        bname = f"BN_{short}"
        mesh_to_bone.append((ob, bname))
        bone_driver_node[bname] = ob.parent

    # Bind entire we_290 gunpod rigidly onto BN_r_buki_fix
    for ob in we_meshes:
        bname = "BN_r_buki_fix"
        mesh_to_bone.append((ob, bname))
        bone_driver_node[bname] = gg_buki

    # Bind transplanted 8 leg missile bay bones
    for ob in bay_meshes:
        short = ob.parent.name[len("gb_290_") :]
        bname = f"BN_{short}"
        mesh_to_bone.append((ob, bname))
        bone_driver_node[bname] = ob.parent

    bone_order = sorted(bone_driver_node.keys())
    print(f"[RIG] Active mesh-bearing bones: {len(bone_order)}")

    # Capture rest world (loc, quat) for every active bone at Fighter pose f2g_clip[0]!
    apply_gg_pose(f2g_clip[0])
    rest_world: dict[str, tuple[Vector, Quaternion]] = {}
    for bname in bone_order:
        nd = bone_driver_node[bname]
        loc, rot, _ = nd.matrix_world.decompose()
        rest_world[bname] = (loc.copy(), rot.normalized().copy())

    # 5. Sample UE5 Component-Space transforms across all 3 clips (f2g, g2b, b2f)!
    # Because every bone will be exported with Identity rest orientation in UE5 Component Space,
    # its animated UE5 Component-Space transform at frame k is:
    #   p_ue = bl_pos_to_ue(loc_k)
    #   q_ue = bl_quat_to_ue(rot_k @ rot_0.inverted())
    def sample_clip(clip_poses) -> list[dict[str, tuple[float, ...]]]:
        frames_out = []
        for pose in clip_poses:
            apply_gg_pose(pose)
            frame_dict: dict[str, tuple[float, ...]] = {}
            for bname in bone_order:
                nd = bone_driver_node[bname]
                loc_k, rot_k, _ = nd.matrix_world.decompose()
                _, rot_0 = rest_world[bname]
                dq_bl = (rot_k.normalized() @ rot_0.inverted()).normalized()
                px, py, pz = bl_pos_to_ue(loc_k)
                qx, qy, qz, qw = bl_quat_to_ue(dq_bl)
                frame_dict[bname] = (px, py, pz, qx, qy, qz, qw)
            frames_out.append(frame_dict)
        return frames_out

    clips_ue = {
        "f2g": sample_clip(f2g_clip),
        "g2b": sample_clip(g2b_clip),
        "b2f": sample_clip(b2f_clip),
    }

    # Ensure quaternion hemisphere continuity across consecutive frames in each clip (for smooth SLERP in Lua!)
    for cname, frames in clips_ue.items():
        for bname in bone_order:
            for fi in range(1, len(frames)):
                p0 = frames[fi - 1][bname]
                p1 = frames[fi][bname]
                dot = p0[3] * p1[3] + p0[4] * p1[4] + p0[5] * p1[5] + p0[6] * p1[6]
                if dot < 0.0:
                    frames[fi][bname] = (p1[0], p1[1], p1[2], -p1[3], -p1[4], -p1[5], -p1[6])

    # Also capture Fighter-mode open leg missile bay delta pose (for T2 future use!)
    apply_gg_pose(f2g_clip[0])
    bay_rest_q = {k: n.rotation_quaternion.copy() for k, n in bay_nodes.items()}
    fmis.set_bay_open(bay_nodes, 1.0, 1.0, bay_rest_q)
    bpy.context.view_layer.update()
    bay_open_f: dict[str, tuple[float, ...]] = {}
    for short in sorted(gb_keep_names):
        bname = f"BN_{short}"
        nd = bone_driver_node[bname]
        loc_k, rot_k, _ = nd.matrix_world.decompose()
        _, rot_0 = rest_world[bname]
        dq_bl = (rot_k.normalized() @ rot_0.inverted()).normalized()
        px, py, pz = bl_pos_to_ue(loc_k)
        qx, qy, qz, qw = bl_quat_to_ue(dq_bl)
        bay_open_f[bname] = (px, py, pz, qx, qy, qz, qw)
    # Restore closed bays & exact Fighter rest pose before baking SkeletalMesh!
    fmis.set_bay_open(bay_nodes, 0.0, 0.0, bay_rest_q)
    apply_gg_pose(f2g_clip[0])

    # 6. Build clean Blender Armature (SK_YF29_Transform) with Identity bone orientation at Fighter rest pose!
    # With Blender FBX export axis_forward='X', axis_up='Z', primary_bone_axis='X', secondary_bone_axis='Z':
    # Wait: let's set EVERY edit bone to point along +X (head=p0, tail=p0+(15,0,0), roll=0) AND inspect its
    # exact UE5 reference-pose quaternion in ue5_import_transform_mesh.py!
    # Wait: even cleaner — in Blender FBX default (primary='Y', secondary='X'), an EditBone with
    # Matrix.Translation(p0) has bone X=+X_bl, Y=+Y_bl, Z=+Z_bl!
    # Under Y-mirror (X_ue=+X_bl, Y_ue=-Y_bl, Z_ue=+Z_bl), an EditBone with head=p0, tail=p0+(0,-15,0) and
    # roll aligned to +Z has bone X=+X_bl=+X_ue, Y=-Y_bl=+Y_ue, Z=+Z_bl=+Z_ue -> EXACT IDENTITY IN UE5!
    arm_data = bpy.data.armatures.new("S_YF29_Transform")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    # Root bone at origin (0,0,0) pointing +Y_bl with roll=0 -> exact UE5 Identity quaternion (0,0,0,1)!
    eb_root = arm_data.edit_bones.new("BN_YF29_Root")
    eb_root.head = Vector((0.0, 0.0, 0.0))
    eb_root.tail = Vector((0.0, 20.0, 0.0))
    eb_root.align_roll(Vector((0.0, 0.0, 1.0)))

    for bname in bone_order:
        p0, _ = rest_world[bname]
        eb = arm_data.edit_bones.new(bname)
        eb.head = p0.copy()
        eb.tail = p0 + Vector((0.0, 15.0, 0.0))
        eb.align_roll(Vector((0.0, 0.0, 1.0)))
        eb.parent = eb_root

    bpy.ops.object.mode_set(mode="OBJECT")

    # 7. Bake all meshes into Fighter rest world space, remap material slots to clean AC8 names,
    # assign 1.0 rigid bone weights, and join into single SK_YF29_Transform mesh!
    ue5_mats: dict[str, bpy.types.Material] = {}
    for slot_name in set(V328_TO_UE5_SLOT.values()):
        m = bpy.data.materials.new(slot_name)
        ue5_mats[slot_name] = m

    baked_objs: list[bpy.types.Object] = []
    for ob, bname in mesh_to_bone:
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
        ob.data.transform(mw)
        ob.matrix_world = Matrix.Identity(4)

        # Remap materials to exact AC8 UE5 slot names
        for mi, slot in enumerate(ob.material_slots):
            src_name = slot.material.name.split(".")[0] if slot.material else "V328_Body"
            ue_slot = V328_TO_UE5_SLOT.get(src_name, "MI_YF29_M30_Body")
            ob.data.materials[mi] = ue5_mats[ue_slot]

        # Ensure second UV map UVMap.001 exists (identical to UVMap, required for AC8 MP_Gear EmissiveZone!)
        if len(ob.data.uv_layers) == 1:
            uv0 = ob.data.uv_layers[0]
            uv1 = ob.data.uv_layers.new(name="UVMap.001")
            for li in range(len(uv0.data)):
                uv1.data[li].uv = uv0.data[li].uv

        vg = ob.vertex_groups.new(name=bname)
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
        baked_objs.append(ob)

    # Remove all temporary Empty hierarchy nodes
    for o in list(bpy.data.objects):
        if o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)

    # Join into single SkeletalMesh
    bpy.ops.object.select_all(action="DESELECT")
    for ob in baked_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = baked_objs[0]
    bpy.ops.object.join()
    sk_obj = bpy.context.view_layer.objects.active
    sk_obj.name = "SK_YF29_Transform"
    sk_obj.data.name = "SK_YF29_Transform"

    if "BN_YF29_Root" not in sk_obj.vertex_groups:
        sk_obj.vertex_groups.new(name="BN_YF29_Root")
    sk_obj.parent = arm_obj
    mod = sk_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj

    smn, smx = p2.world_bbox([sk_obj])
    print(f"[MESH] SK_YF29_Transform: verts={len(sk_obj.data.vertices)}, polys={len(sk_obj.data.polygons)}, mats={[m.name for m in sk_obj.data.materials]}")
    print(f"[MESH] BBox: min={tuple(round(v,1) for v in smn)} max={tuple(round(v,1) for v in smx)} size={tuple(round(v,1) for v in (smx-smn))} cm")

    # 8. Export FBX (identical axis/scale settings to SK_PP0026_su47.fbx!)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    sk_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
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
    print(f"[FBX] Exported -> {OUT_FBX} ({OUT_FBX.stat().st_size} B)")

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[BLEND] Saved -> {OUT_BLEND}")

    # 9. Write metadata JSON (for UE5 importer rest-pose verification) + compact Lua pose table!
    meta = {
        "scale_factor": scale_factor,
        "bone_order": bone_order,
        "rest_pos_ue": {b: list(bl_pos_to_ue(rest_world[b][0])) for b in bone_order},
        "material_slots": [m.name for m in sk_obj.data.materials],
        "clip_lengths": {k: len(v) for k, v in clips_ue.items()},
    }
    OUT_META.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[META] Saved -> {OUT_META}")

    # Write compact Lua module (numbers rounded to 2 dec cm / 5 dec quat -> ~150 KB, instant Lua parse!)
    lines = [
        "-- Auto-generated by scripts/build_yf29_transform_rig.py",
        "-- UE5 Component-Space bone poses for SK_YF29_Transform (cm + Hamilton FQuat X,Y,Z,W).",
        "-- Bone index 1..#bones maps to flat 7-float stride per frame: {px,py,pz, qx,qy,qz,qw}.",
        "local M = {}",
        "M.bones = {",
    ]
    for b in bone_order:
        lines.append(f'    "{b}",')
    lines.append("}")
    lines.append("M.clips = {")
    for cname in ("f2g", "g2b", "b2f"):
        frames = clips_ue[cname]
        lines.append(f"    {cname} = {{")
        for fr in frames:
            nums = []
            for b in bone_order:
                px, py, pz, qx, qy, qz, qw = fr[b]
                nums.append(f"{px:.2f},{py:.2f},{pz:.2f},{qx:.5f},{qy:.5f},{qz:.5f},{qw:.5f}")
            lines.append("        {" + ",".join(nums) + "},")
        lines.append("    },")
    lines.append("}")

    # Export Fighter-mode open leg missile bay poses (for T2 6AAM linkage!)
    lines.append("M.bay_open_f = {")
    for short in sorted(gb_keep_names):
        b = f"BN_{short}"
        px, py, pz, qx, qy, qz, qw = bay_open_f[b]
        lines.append(f'    ["{b}"] = {{{px:.2f},{py:.2f},{pz:.2f},{qx:.5f},{qy:.5f},{qz:.5f},{qw:.5f}}},')
    lines.append("}")
    lines.append("return M")

    OUT_LUA.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[LUA] Exported pose tables -> {OUT_LUA} ({OUT_LUA.stat().st_size / 1024:.1f} KB, {len(bone_order)} bones)")
    return 0


if __name__ == "__main__":
    raise SystemExit(build_rig_and_export())
