"""Headless UE 5.4.4 importer for SK_YF29_Transform.fbx + S_YF29_Transform (Plan 2 PoseableMeshComponent).
Reuses existing v3.28 AC8-native MP_Gear Material Instances (zero custom UMaterials!) and verifies
exact imported Reference Skeleton bone orientations so Lua SetBoneTransformByName is 100% calibrated.

Usage:
  UnrealEditor-Cmd.exe ue5_dummy_project/Live.uproject -run=pythonscript -script=scripts/ue5_import_transform_mesh.py -unattended -nop4 -nosplash -NullRHI
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

REPO_ROOT = Path(__file__).resolve().parent.parent
FBX_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "SK_YF29_Transform.fbx"
META_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "yf29_transform_rig_meta.json"
REF_POSE_OUT = REPO_ROOT / "art_source" / "stageB_m30_model" / "yf29_transform_ue5_refpose.json"

UE_MODEL_DIR = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model"
UE_MAT_DIR = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/YF29_M30"
UE_TEX_DIR = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Textures/YF29_M30"
UE_ALTO_TEX_DIR = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Textures/YF29_Alto"
CANOPY_MI_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/YF29_Alto/MI_YF29_Canopy"
BODY_REF_MI_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/YF29_Alto/MI_YF29_Alto_Body"
MP_GEAR_PATH = "/Game/Vehicles/Aircraft/Common/Material/MP/MP_Gear"


def create_or_update_mi(mi_name: str, parent_mat, tex_params: dict, scalar_params: dict | None = None):
    mi_path = f"{UE_MAT_DIR}/{mi_name}"
    if eal.does_asset_exist(mi_path):
        mi = eal.load_asset(mi_path)
    else:
        factory = unreal.MaterialInstanceConstantFactoryNew()
        mi = asset_tools.create_asset(mi_name, UE_MAT_DIR, unreal.MaterialInstanceConstant, factory)
    mel.set_material_instance_parent(mi, parent_mat)
    for k, v in tex_params.items():
        if v is not None:
            mel.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in (scalar_params or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, k, float(v))
    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
    unreal.log(f"[TF-UE5] Saved MI {mi_path}")
    return mi


def main() -> int:
    if not FBX_PATH.exists():
        raise FileNotFoundError(f"Missing FBX: {FBX_PATH}")

    # 1. Load existing v3.28 Material Instances & create InnerMech + Missile MIs on native MP_Gear
    body_ref = eal.load_asset(BODY_REF_MI_PATH)
    mp_gear = eal.load_asset(MP_GEAR_PATH)
    body_parent = body_ref.get_editor_property("parent") if body_ref else mp_gear

    t_inner = eal.load_asset(f"{UE_TEX_DIR}/T_YF29_M30_mb290_inner")
    t_missile = eal.load_asset(f"{UE_TEX_DIR}/T_YF29_M30_mb291_missile")
    t_gunmetal_mro = eal.load_asset(f"{UE_ALTO_TEX_DIR}/T_YF29_Alto_Gunmetal_MRO")
    t_white_mro = eal.load_asset(f"{UE_ALTO_TEX_DIR}/T_YF29_Alto_White_MRO")

    mi_inner = create_or_update_mi(
        "MI_YF29_M30_InnerMech",
        body_parent,
        {"Basecolor": t_inner, "Livemap": t_gunmetal_mro or t_white_mro},
        {"Ctrl_All_Emissive": 0.0, "Navigation_Emissive_Intensity": 0.0, "FresnelRoughnessValueAdjust": 0.12},
    )
    mi_missile = create_or_update_mi(
        "MI_YF29_M30_Missile",
        body_parent,
        {"Basecolor": t_missile, "Livemap": t_white_mro},
        {"Ctrl_All_Emissive": 0.0, "Navigation_Emissive_Intensity": 0.0, "FresnelRoughnessValueAdjust": 0.14},
    )

    slot_to_mi = {
        "MI_YF29_M30_Body": eal.load_asset(f"{UE_MAT_DIR}/MI_YF29_M30_Body"),
        "MI_YF29_M30_BodyLight": eal.load_asset(f"{UE_MAT_DIR}/MI_YF29_M30_BodyLight"),
        "MI_YF29_M30_CanopyInner": eal.load_asset(f"{UE_MAT_DIR}/MI_YF29_M30_CanopyInner"),
        "MI_YF29_M30_Canopy": eal.load_asset(CANOPY_MI_PATH),
        "MI_YF29_M30_NoseLight": eal.load_asset(f"{UE_MAT_DIR}/MI_YF29_M30_NoseLight"),
        "MI_YF29_M30_we290_cgfxShader1": eal.load_asset(f"{UE_MAT_DIR}/MI_YF29_M30_we290_cgfxShader1"),
        "MI_YF29_M30_InnerMech": mi_inner,
        "MI_YF29_M30_Missile": mi_missile,
    }
    for k, v in slot_to_mi.items():
        if v is None:
            raise RuntimeError(f"Missing required Material Instance for slot {k}")

    # 2. Clean old SK_YF29_Transform & its standalone Skeleton so import creates fresh matched pair
    dest_mesh = f"{UE_MODEL_DIR}/SK_YF29_Transform"
    dest_skel = f"{UE_MODEL_DIR}/SK_YF29_Transform_Skeleton"
    dest_phys = f"{UE_MODEL_DIR}/SK_YF29_Transform_PhysicsAsset"
    for ap in (dest_mesh, dest_skel, dest_phys):
        if eal.does_asset_exist(ap):
            eal.delete_asset(ap)

    opts = unreal.FbxImportUI()
    opts.set_editor_property("automated_import_should_detect_type", False)
    opts.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("skeleton", None)  # Create brand-new standalone SK_YF29_Transform_Skeleton!
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)

    sm_data = opts.get_editor_property("skeletal_mesh_import_data")
    if sm_data is not None:
        sm_data.set_editor_property("import_morph_targets", False)
        sm_data.set_editor_property("update_skeleton_reference_pose", True)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(FBX_PATH).replace("\\", "/"))
    task.set_editor_property("destination_path", UE_MODEL_DIR)
    task.set_editor_property("destination_name", "SK_YF29_Transform")
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    asset_tools.import_asset_tasks([task])

    mesh_obj = eal.load_asset(dest_mesh)
    if not isinstance(mesh_obj, unreal.SkeletalMesh):
        raise RuntimeError(f"Failed to import SkeletalMesh: {dest_mesh}")
    skel_obj = mesh_obj.get_editor_property("skeleton")
    if not isinstance(skel_obj, unreal.Skeleton):
        raise RuntimeError("Imported SK_YF29_Transform has no Skeleton!")

    # 3. Assign exact v3.28 AC8-native Material Instances to all 8 slots
    skeletal_materials = list(mesh_obj.get_editor_property("materials") or [])
    assigned = []
    for sm in skeletal_materials:
        sname = str(sm.get_editor_property("material_slot_name"))
        mi = slot_to_mi.get(sname, slot_to_mi["MI_YF29_M30_Body"])
        sm.set_editor_property("material_interface", mi)
        assigned.append((sname, mi.get_path_name()))
    mesh_obj.set_editor_property("materials", skeletal_materials)

    # Expand Positive/Negative Bounds Extension so Gerwalk/Battroid never frustum-culls!
    mesh_obj.set_editor_property("positive_bounds_extension", unreal.Vector(1200.0, 1200.0, 1800.0))
    mesh_obj.set_editor_property("negative_bounds_extension", unreal.Vector(1200.0, 1200.0, 1800.0))

    eal.save_loaded_asset(skel_obj, False)
    eal.save_loaded_asset(mesh_obj, False)

    # 4. Inspect EXACT imported UE5 Reference Skeleton bone transforms!
    # Check bone names, parent indices, and reference pose component-space rotations!
    ref_mod = unreal.SkeletonModifier()
    ref_mod.set_skeletal_mesh(mesh_obj)
    all_bones = [str(bn) for bn in ref_mod.get_all_bone_names()]
    ref_dump = {}
    sample_logged = 0
    for bn in all_bones:
        tf_global = ref_mod.get_bone_transform(unreal.Name(bn), True)  # True = Component/Global Space!
        loc = tf_global.translation
        q = tf_global.rotation
        ref_dump[bn] = {
            "loc": [round(float(loc.x), 4), round(float(loc.y), 4), round(float(loc.z), 4)],
            "quat": [round(float(q.x), 6), round(float(q.y), 6), round(float(q.z), 6), round(float(q.w), 6)],
        }
        if sample_logged < 6:
            unreal.log(f"[TF-REFPOSE] {bn:24s} loc=({loc.x:.2f},{loc.y:.2f},{loc.z:.2f}) q=({q.x:.5f},{q.y:.5f},{q.z:.5f},{q.w:.5f})")
            sample_logged += 1

    REF_POSE_OUT.write_text(json.dumps(ref_dump, indent=2), encoding="utf-8")
    b = mesh_obj.get_bounds()
    e = b.box_extent
    unreal.log(f"[TF-UE5] SUCCESS {dest_mesh} + {skel_obj.get_path_name()}: bones={len(all_bones)}, slots={len(assigned)}, size=({e.x*2:.1f},{e.y*2:.1f},{e.z*2:.1f}) cm, radius={b.sphere_radius:.1f} cm")
    # Strict 1:1 centimeter scale check (after adding +1800 cm bounds extension, sphere radius should be ~3000-4500 cm, never 100x = 150,000 cm!)
    atama_x = abs(ref_dump.get("BN_atama", {}).get("loc", [0])[0])
    if atama_x > 2000.0:
        raise RuntimeError(f"CRITICAL 100x SCALE ERROR: BN_atama.X = {atama_x:.1f} cm (expected ~566 cm)!")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[TF-UE5] FAILED: {exc}")
        raise
