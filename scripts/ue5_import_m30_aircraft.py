"""Headless UE 5.4.4 importer for Macross 30 YF-29 (gf_290 + we_290) textures, materials, and SK_PP0026_su47.

Run via:
  UnrealEditor-Cmd.exe ue5_dummy_project/Live.uproject -run=pythonscript -script=scripts/ue5_import_m30_aircraft.py -unattended -nop4 -nosplash -NullRHI
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

REPO_ROOT = Path(__file__).resolve().parent.parent
TEX_SRC_DIR = REPO_ROOT / "art_source" / "stageB_m30_model" / "textures"
FBX_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "SK_PP0026_su47.fbx"
GEAR_FBX_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "SK_PP0026_su47_GearOn.fbx"
GEAR_OFF_FBX_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "SM_PP0026_su47_GearOff.fbx"
SWP2_FBX_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "SM_PP0026_su47_SWP2.fbx"
SWP2_BOOM_FBX_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "SM_PP0026_su47_SWP2_Boom.fbx"
SWP2_STOWED_FBX_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "SM_PP0026_su47_SWP2_Stowed.fbx"
SWP2_SOCKETS_PATH = REPO_ROOT / "art_source" / "stageB_m30_model" / "swp2_muzzle_sockets.json"

UE_TEX_DIR = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Textures/YF29_M30"
UE_MAT_DIR = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/YF29_M30"
UE_MODEL_DIR = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model"
SKELETON_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47"
GEAR_SKELETON_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn"
PHYSICS_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47"

MP_GEAR_PATH = "/Game/Vehicles/Aircraft/Common/Material/MP/MP_Gear"
CANOPY_MI_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/YF29_Alto/MI_YF29_Canopy"
DECAL_REF_MI_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/YF29_Alto/MI_YF29_Decal_SMS"
BODY_REF_MI_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/YF29_Alto/MI_YF29_Alto_Body"


def import_texture(png_path: Path, tex_kind: str = "color", clamp_uv: bool = False) -> unreal.Texture2D:
    dest_name = png_path.stem
    asset_path = f"{UE_TEX_DIR}/{dest_name}"
    eal.make_directory(UE_TEX_DIR)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(png_path).replace("\\", "/"))
    task.set_editor_property("destination_path", UE_TEX_DIR)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    asset_tools.import_asset_tasks([task])

    tex = eal.load_asset(asset_path)
    if not isinstance(tex, unreal.Texture2D):
        raise RuntimeError(f"Failed to import texture: {asset_path}")

    tex.set_editor_property("never_stream", True)
    # CRITICAL for 4096x4096 textures: UE5 AutoVirtualTexturingSize=4096 turns on VT streaming by default,
    # which produces .ubulk files and renders PITCH BLACK on AC8's non-virtual MP_Gear sampler!
    tex.set_editor_property("virtual_texture_streaming", False)
    if clamp_uv:
        tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    if tex_kind == "normal":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    elif tex_kind == "mask":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    else:
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
    eal.save_loaded_asset(tex, False)
    vt_flag = tex.get_editor_property("virtual_texture_streaming")
    unreal.log(f"[M30-UE5] Imported texture {asset_path} (kind={tex_kind}, vt={vt_flag}, clamp={clamp_uv})")
    return tex


def create_m30_decal_master() -> unreal.Material:
    """Create a self-contained, skin-immune BLEND_Masked master material for YF-29 M30 decals (zero AC8 skin override!)."""
    eal.make_directory(UE_MAT_DIR)
    mat_name = "M_YF29_M30_Decal"
    mat_path = f"{UE_MAT_DIR}/{mat_name}"
    if eal.does_asset_exist(mat_path):
        eal.delete_asset(mat_path)

    factory = unreal.MaterialFactoryNew()
    mat = asset_tools.create_asset(mat_name, UE_MAT_DIR, unreal.Material, factory)
    if not isinstance(mat, unreal.Material):
        raise RuntimeError(f"Failed to create master decal material: {mat_path}")

    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.35)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", False)

    tex_param = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSampleParameter2D, -450, 0)
    tex_param.set_editor_property("parameter_name", unreal.Name("DecalTex"))
    tex_param.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)

    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 180)
    rough.set_editor_property("r", 0.38)
    metal = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -220, 100)
    metal.set_editor_property("r", 0.15)

    mel.connect_material_property(tex_param, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(tex_param, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

    mel.recompile_material(mat)
    eal.save_loaded_asset(mat, False)
    unreal.log(f"[M30-UE5] Created skin-immune BLEND_Masked master decal material: {mat_path}")
    return mat


def create_or_update_mi(
    mi_name: str,
    parent_mat: unreal.MaterialInterface,
    tex_params: dict[str, unreal.Texture2D],
    scalar_params: dict[str, float] | None = None,
) -> unreal.MaterialInstanceConstant:
    eal.make_directory(UE_MAT_DIR)
    mi_path = f"{UE_MAT_DIR}/{mi_name}"
    if eal.does_asset_exist(mi_path):
        mi = eal.load_asset(mi_path)
    else:
        factory = unreal.MaterialInstanceConstantFactoryNew()
        mi = asset_tools.create_asset(mi_name, UE_MAT_DIR, unreal.MaterialInstanceConstant, factory)
    if not isinstance(mi, unreal.MaterialInstanceConstant):
        raise RuntimeError(f"Failed to create/load MaterialInstanceConstant: {mi_path}")

    mel.set_material_instance_parent(mi, parent_mat)
    for pname, tex_obj in tex_params.items():
        if tex_obj is not None:
            mel.set_material_instance_texture_parameter_value(mi, pname, tex_obj)
    for pname, sval in (scalar_params or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, pname, float(sval))

    mel.update_material_instance(mi)
    eal.save_loaded_asset(mi, False)
    unreal.log(f"[M30-UE5] Saved MI {mi_path} (parent={parent_mat.get_path_name()})")
    return mi


def main() -> int:
    if not FBX_PATH.exists():
        raise FileNotFoundError(f"Missing FBX: {FBX_PATH}")
    if not TEX_SRC_DIR.exists():
        raise FileNotFoundError(f"Missing textures dir: {TEX_SRC_DIR}")

    # 1. Inspect reference materials & create skin-immune BLEND_Masked decal master (never inherit MP_Aircraft_Decal!)
    mp_gear = eal.load_asset(MP_GEAR_PATH)
    canopy_mi = eal.load_asset(CANOPY_MI_PATH)
    body_ref = eal.load_asset(BODY_REF_MI_PATH)

    body_parent = body_ref.get_editor_property("parent") if body_ref else mp_gear
    # Never cook a custom UE 5.4.4 UMaterial (incompatible with AC8 5.4.3-0+UE5-Live GlobalShaderMap -> renders flat grey).
    # Delete stale custom M_YF29_M30_Decal if present, and keep all MIs on native AC8 MP_Gear (skin-immune).
    stale_decal_master = f"{UE_MAT_DIR}/M_YF29_M30_Decal"
    if eal.does_asset_exist(stale_decal_master):
        eal.delete_asset(stale_decal_master)
    unreal.log(f"[M30-UE5] Ref parent: body={body_parent.get_path_name()}")

    # 2. Import all exported M30 PNG textures
    tex_map: dict[str, unreal.Texture2D] = {}
    for png in sorted(TEX_SRC_DIR.glob("*.png")):
        sl = png.stem.lower()
        kind = "normal" if sl.endswith("_n") else ("mask" if (sl.endswith("_mro") or sl.endswith("_e")) else "color")
        clamp_uv = "mb290_08" in sl
        tex_map[png.stem] = import_texture(png, tex_kind=kind, clamp_uv=clamp_uv)

    def find_tex(substr: str, suffix: str = "") -> unreal.Texture2D | None:
        for k, v in tex_map.items():
            kl = k.lower()
            if substr.lower() in kl:
                if suffix:
                    if kl.endswith(suffix.lower()):
                        return v
                elif not kl.endswith("_n") and not kl.endswith("_mro") and not kl.endswith("_e"):
                    return v
        return None

    t_body = find_tex("gb290_00")
    t_body_n = find_tex("gb290_n", "_n")
    t_body_e = find_tex("gb290_e", "_e")
    t_white_mro = eal.load_asset("/Game/Vehicles/Aircraft/PP/PP0026_su47/Textures/YF29_Alto/T_YF29_Alto_White_MRO")
    t_body_mro = find_tex("gb290_mro", "_mro") or t_white_mro
    t_tire = find_tex("mb250_tire")
    t_tire_n = find_tex("mb250_tire_n", "_n")
    t_canopy_in = find_tex("mb290_09")
    t_canopy_in_n = find_tex("mb290_09_n", "_n")
    t_canopy_in_e = find_tex("mb290_09_e", "_e")
    t_canopy_in_mro = find_tex("mb290_09_mro", "_mro") or t_white_mro
    t_decal_wr = find_tex("mb290_06")
    t_decal_wl = find_tex("mb290_04")
    t_decal_leg = find_tex("mb290_05")
    t_decal_tail = find_tex("mb290_03")
    t_nose_light = find_tex("mb290_08")
    t_nose_light_e = find_tex("mb290_08_e", "_e")
    t_gun = find_tex("we_290") or t_body
    t_gun_n = find_tex("we_290", "_n")
    t_gear_tire_mro = eal.load_asset("/Game/Vehicles/Aircraft/PP/PP0026_su47/Textures/YF29_Alto/T_YF29_Gear_Tire_MRO") or t_body_mro
    t_gear_metal_mro = eal.load_asset("/Game/Vehicles/Aircraft/PP/PP0026_su47/Textures/YF29_Alto/T_YF29_Gear_Metal_MRO") or t_body_mro

    # 3. Create AC8-safe Material Instances (Body + Emissive Lights/Fold Quartz + Decals + Gunpod + Landing Gear)
    # EmissiveZone.G (binary >0.85 mask sampled on UV1!) drives AC8 MP_Gear Navigation_Emissive_Intensity * Basecolor.
    # Calibrated for MPC_NavInt=1.0 (Hangar) & dynamically scaled in flight by YF29WeaponSystem:
    #   BodyLight   = 45.0 (tail nav beacons ~45 nits; darker green/blue sensors ~10-16 nits),
    #   Body        = 32.0 (purple/magenta Fold Quartz pockets ~28-32 nits),
    #   CanopyInner = 28.0 (translucent cockpit Fold Quartz crystal with submerged emitter ring),
    #   NoseLight   = 26.0 (emerald honeycomb crystals linear 0.38 * 26 = ~10 nits subtle night glow),
    #   BodyStatic  =  0.0 (dedicated non-emissive body material for StaticMeshes SWP2/Refuel/GearOff
    #                       so UE5 Lightmap UV1 can NEVER trigger false glow on turret/gear armor!).
    mi_body_static = create_or_update_mi(
        "MI_YF29_M30_BodyStatic",
        body_parent,
        {"Basecolor": t_body, "Normalmap": t_body_n, "Livemap": t_body_mro},
        {
            "Ctrl_All_Emissive": 0.0,
            "Navigation_Emissive_Intensity": 0.0,
            "FresnelRoughnessValueAdjust": 0.14,
        },
    )
    slot_to_mi: dict[str, unreal.MaterialInterface] = {
        "MI_YF29_M30_Body": create_or_update_mi(
            "MI_YF29_M30_Body",
            body_parent,
            {"Basecolor": t_body, "Normalmap": t_body_n, "Livemap": t_body_mro, "EmissiveZone": t_body_e},
            {
                "Ctrl_All_Emissive": 1.0 if t_body_e else 0.0,
                "Navigation_Emissive_Intensity": 32.0 if t_body_e else 0.0,
                "FresnelRoughnessValueAdjust": 0.14,
            },
        ),
        "MI_YF29_M30_BodyStatic": mi_body_static,
        "MI_YF29_M30_BodyLight": create_or_update_mi(
            "MI_YF29_M30_BodyLight",
            body_parent,
            {"Basecolor": t_body, "Normalmap": t_body_n, "Livemap": t_body_mro, "EmissiveZone": t_body_e},
            {
                "Ctrl_All_Emissive": 1.0 if t_body_e else 0.0,
                "Navigation_Emissive_Intensity": 45.0 if t_body_e else 0.0,
                "FresnelRoughnessValueAdjust": 0.14,
            },
        ),
        "MI_YF29_M30_CanopyInner": create_or_update_mi(
            "MI_YF29_M30_CanopyInner",
            body_parent,
            {
                "Basecolor": t_canopy_in,
                "Normalmap": t_canopy_in_n,
                "Livemap": t_canopy_in_mro,
                "EmissiveZone": t_canopy_in_e,
            },
            {
                "Ctrl_All_Emissive": 1.0 if t_canopy_in_e else 0.0,
                # Low 8.0 nits in Hangar preserves deep smoked-sapphire 3D normal-mapped crystal reflections;
                # main.lua dynamically lifts to 22.0 nits during Night/Combat Flight!
                "Navigation_Emissive_Intensity": 8.0 if t_canopy_in_e else 0.0,
                "FresnelRoughnessValueAdjust": 0.04,
            },
        ),
        "MI_YF29_M30_Canopy": canopy_mi,
        "MI_YF29_M30_Decal_WingR": create_or_update_mi("MI_YF29_M30_Decal_WingR", body_parent, {"Basecolor": t_body, "Normalmap": t_body_n, "Livemap": t_body_mro}),
        "MI_YF29_M30_Decal_WingL": create_or_update_mi("MI_YF29_M30_Decal_WingL", body_parent, {"Basecolor": t_body, "Normalmap": t_body_n, "Livemap": t_body_mro}),
        "MI_YF29_M30_NoseLight": create_or_update_mi(
            "MI_YF29_M30_NoseLight",
            body_parent,
            {"Basecolor": t_nose_light, "Livemap": t_white_mro or t_body_mro, "EmissiveZone": t_nose_light_e},
            {
                "Ctrl_All_Emissive": 1.0 if t_nose_light_e else 0.0,
                "Navigation_Emissive_Intensity": 26.0 if t_nose_light_e else 0.0,
                "FresnelRoughnessValueAdjust": 0.14,
            },
        ),
        "MI_YF29_M30_Decal_Leg": create_or_update_mi("MI_YF29_M30_Decal_Leg", body_parent, {"Basecolor": t_body, "Normalmap": t_body_n, "Livemap": t_body_mro}),
        "MI_YF29_M30_Decal_Tail": create_or_update_mi("MI_YF29_M30_Decal_Tail", body_parent, {"Basecolor": t_body, "Normalmap": t_body_n, "Livemap": t_body_mro}),
        "MI_YF29_M30_we290_cgfxShader1": create_or_update_mi("MI_YF29_M30_we290_cgfxShader1", body_parent, {"Basecolor": t_gun, "Normalmap": t_gun_n, "Livemap": t_body_mro}),
        "MI_YF29_M30_we290_cgfxShader2": create_or_update_mi("MI_YF29_M30_we290_cgfxShader2", body_parent, {"Basecolor": t_gun, "Normalmap": t_gun_n, "Livemap": t_body_mro}),
        "MI_YF29_M30_GearTire": create_or_update_mi("MI_YF29_M30_GearTire", body_parent, {"Basecolor": t_tire, "Normalmap": t_tire_n, "Livemap": t_gear_tire_mro}),
        "MI_YF29_M30_GearStrut": create_or_update_mi("MI_YF29_M30_GearStrut", body_parent, {"Basecolor": t_tire, "Normalmap": t_tire_n, "Livemap": t_gear_metal_mro}),
    }

    # 4. Import SK_PP0026_su47.fbx onto locked stub Skeleton & PhysicsAsset
    skel_obj = eal.load_asset(SKELETON_PATH)
    pa_obj = eal.load_asset(PHYSICS_PATH)
    if not isinstance(skel_obj, unreal.Skeleton):
        raise RuntimeError(f"Skeleton not found: {SKELETON_PATH}")

    dest_asset = f"{UE_MODEL_DIR}/SK_PP0026_su47"
    if eal.does_asset_exist(dest_asset):
        eal.delete_asset(dest_asset)

    opts = unreal.FbxImportUI()
    opts.set_editor_property("automated_import_should_detect_type", False)
    opts.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("skeleton", skel_obj)
    opts.set_editor_property("create_physics_asset", False)
    if pa_obj is not None:
        opts.set_editor_property("physics_asset", pa_obj)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)

    sm_data = opts.get_editor_property("skeletal_mesh_import_data")
    if sm_data is not None:
        sm_data.set_editor_property("import_morph_targets", True)
        sm_data.set_editor_property("update_skeleton_reference_pose", True)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(FBX_PATH).replace("\\", "/"))
    task.set_editor_property("destination_path", UE_MODEL_DIR)
    task.set_editor_property("destination_name", "SK_PP0026_su47")
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    asset_tools.import_asset_tasks([task])

    mesh_obj = eal.load_asset(dest_asset)
    if not isinstance(mesh_obj, unreal.SkeletalMesh):
        raise RuntimeError(f"Failed to import SkeletalMesh: {dest_asset}")
    if pa_obj is not None:
        mesh_obj.set_editor_property("physics_asset", pa_obj)

    skeletal_materials = list(mesh_obj.get_editor_property("materials") or [])
    assigned = []
    for sm in skeletal_materials:
        sname = str(sm.get_editor_property("material_slot_name"))
        mi = slot_to_mi.get(sname)
        if mi is not None:
            sm.set_editor_property("material_interface", mi)
        assigned.append((sname, mi.get_path_name() if mi else "UNMAPPED"))

    mesh_obj.set_editor_property("materials", skeletal_materials)
    if not eal.save_loaded_asset(mesh_obj, False):
        raise RuntimeError(f"Failed to save {dest_asset}")

    unreal.log(f"[M30-UE5] SUCCESS imported {dest_asset} with {len(assigned)} slots: {assigned}")

    # 5. Import 3-piece native dorsal twin quantum beam cannon assembly (ZERO LoadAsset dependency!):
    #   - SM_PP0026_su47_SWP2      (SWP2):          Gimbal-centered rotating twin cannon turret head + muzzle sockets
    #   - SM_PP0026_su47_RefuelOn  (RefuelOnMesh):  Non-rotating vertical support boom (se2)
    #   - SM_PP0026_su47_RefuelOff (RefuelOffMesh): Canon Fighter-mode stowed twin cannon pods
    for swp2_fbx, swp2_name, swp2_label, add_sockets in [
        (SWP2_FBX_PATH, "SM_PP0026_su47_SWP2", "gimbal-centered dorsal twin cannon turret", True),
        (SWP2_BOOM_FBX_PATH, "SM_PP0026_su47_RefuelOn", "deployed vertical support boom (native RefuelOnMesh)", False),
        (SWP2_STOWED_FBX_PATH, "SM_PP0026_su47_RefuelOff", "stowed dorsal twin cannon (native RefuelOffMesh)", False),
        (GEAR_OFF_FBX_PATH, "SM_PP0026_su47_GearOff", "closed nose landing gear bay doors (native LandingGearOffMesh)", False),
    ]:
        if not swp2_fbx.exists():
            continue
        swp2_asset = f"{UE_MODEL_DIR}/{swp2_name}"
        if eal.does_asset_exist(swp2_asset):
            eal.delete_asset(swp2_asset)

        sm_opts = unreal.FbxImportUI()
        sm_opts.set_editor_property("automated_import_should_detect_type", False)
        sm_opts.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
        sm_opts.set_editor_property("import_mesh", True)
        sm_opts.set_editor_property("import_as_skeletal", False)
        sm_opts.set_editor_property("import_materials", False)
        sm_opts.set_editor_property("import_textures", False)
        sm_opts.set_editor_property("import_animations", False)
        sm_imp = sm_opts.get_editor_property("static_mesh_import_data")
        if sm_imp is not None:
            sm_imp.set_editor_property("combine_meshes", True)
            sm_imp.set_editor_property("auto_generate_collision", False)
            sm_imp.set_editor_property("generate_lightmap_u_vs", False)

        sm_task = unreal.AssetImportTask()
        sm_task.set_editor_property("filename", str(swp2_fbx).replace("\\", "/"))
        sm_task.set_editor_property("destination_path", UE_MODEL_DIR)
        sm_task.set_editor_property("destination_name", swp2_name)
        sm_task.set_editor_property("replace_existing", True)
        sm_task.set_editor_property("replace_existing_settings", True)
        sm_task.set_editor_property("automated", True)
        sm_task.set_editor_property("save", False)
        sm_task.set_editor_property("options", sm_opts)
        asset_tools.import_asset_tasks([sm_task])

        swp2_mesh = eal.load_asset(swp2_asset)
        if not isinstance(swp2_mesh, unreal.StaticMesh):
            raise RuntimeError(f"Failed to import StaticMesh: {swp2_asset}")

        # Assign non-emissive MI_YF29_M30_BodyStatic to all dorsal turret & gear-door StaticMesh slots
        # (prevents any Lightmap UV1 / EmissiveZone mismatch from ever causing glowing red/yellow patches!)
        sm_mats = list(swp2_mesh.get_editor_property("static_materials") or [])
        for sm_mat in sm_mats:
            sname = str(sm_mat.get_editor_property("material_slot_name"))
            if sname == "MI_YF29_M30_Body" or sname not in slot_to_mi:
                sm_mat.set_editor_property("material_interface", mi_body_static)
            else:
                sm_mat.set_editor_property("material_interface", slot_to_mi[sname])
        swp2_mesh.set_editor_property("static_materials", sm_mats)

        # Add twin muzzle sockets SOC_Swp_2001 (Left) & SOC_Swp_2002 (Right) at deployed barrel tips
        if add_sockets and SWP2_SOCKETS_PATH.exists():
            sock_spec = json.loads(SWP2_SOCKETS_PATH.read_text(encoding="utf-8"))
            for sname, sinfo in sock_spec.items():
                loc = sinfo["location_cm"]
                # Blender +Y (left) -> UE5 -Y (left)
                sock = unreal.StaticMeshSocket(swp2_mesh)
                sock.set_editor_property("socket_name", unreal.Name(sname))
                sock.set_editor_property("relative_location", unreal.Vector(float(loc[0]), -float(loc[1]), float(loc[2])))
                sock.set_editor_property("relative_rotation", unreal.Rotator(0.0, 0.0, 0.0))
                sock.set_editor_property("relative_scale", unreal.Vector(1.0, 1.0, 1.0))
                swp2_mesh.add_socket(sock)
                unreal.log(f"[M30-UE5] Added {swp2_name} muzzle socket {sname} at ({loc[0]}, {-loc[1]}, {loc[2]})")

        if not eal.save_loaded_asset(swp2_mesh, False):
            raise RuntimeError(f"Failed to save {swp2_asset}")
        unreal.log(f"[M30-UE5] SUCCESS imported {swp2_label} {swp2_asset}")

    # Remove unused SM_PP0026_su47_SWP2_Stowed if present (superseded by native SM_PP0026_su47_RefuelOff)
    stale_stowed = f"{UE_MODEL_DIR}/SM_PP0026_su47_SWP2_Stowed"
    if eal.does_asset_exist(stale_stowed):
        eal.delete_asset(stale_stowed)

    # 6. Import gf_290 native landing gear SK_PP0026_su47_GearOn onto S_PP0026_su47_GearOn
    if GEAR_FBX_PATH.exists():
        gear_skel = eal.load_asset(GEAR_SKELETON_PATH)
        if not isinstance(gear_skel, unreal.Skeleton):
            raise RuntimeError(f"GearOn skeleton not found: {GEAR_SKELETON_PATH}")
        gear_asset = f"{UE_MODEL_DIR}/SK_PP0026_su47_GearOn"
        if eal.does_asset_exist(gear_asset):
            eal.delete_asset(gear_asset)

        g_opts = unreal.FbxImportUI()
        g_opts.set_editor_property("automated_import_should_detect_type", False)
        g_opts.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
        g_opts.set_editor_property("import_mesh", True)
        g_opts.set_editor_property("import_as_skeletal", True)
        g_opts.set_editor_property("skeleton", gear_skel)
        g_opts.set_editor_property("create_physics_asset", False)
        g_opts.set_editor_property("import_materials", False)
        g_opts.set_editor_property("import_textures", False)
        g_opts.set_editor_property("import_animations", False)
        g_sm = g_opts.get_editor_property("skeletal_mesh_import_data")
        if g_sm is not None:
            g_sm.set_editor_property("update_skeleton_reference_pose", True)

        g_task = unreal.AssetImportTask()
        g_task.set_editor_property("filename", str(GEAR_FBX_PATH).replace("\\", "/"))
        g_task.set_editor_property("destination_path", UE_MODEL_DIR)
        g_task.set_editor_property("destination_name", "SK_PP0026_su47_GearOn")
        g_task.set_editor_property("replace_existing", True)
        g_task.set_editor_property("replace_existing_settings", True)
        g_task.set_editor_property("automated", True)
        g_task.set_editor_property("save", False)
        g_task.set_editor_property("options", g_opts)
        asset_tools.import_asset_tasks([g_task])

        gear_obj = eal.load_asset(gear_asset)
        if not isinstance(gear_obj, unreal.SkeletalMesh):
            raise RuntimeError(f"Failed to import GearOn SkeletalMesh: {gear_asset}")
        g_mats = list(gear_obj.get_editor_property("materials") or [])
        for gm in g_mats:
            gname = str(gm.get_editor_property("material_slot_name"))
            gm.set_editor_property("material_interface", slot_to_mi.get(gname, slot_to_mi["MI_YF29_M30_GearStrut"]))
        gear_obj.set_editor_property("materials", g_mats)
        if not eal.save_loaded_asset(gear_obj, False):
            raise RuntimeError(f"Failed to save {gear_asset}")
        unreal.log(f"[M30-UE5] SUCCESS imported gf_290 native landing gear {gear_asset}")

    # 7. Strict 1:1 centimeter bounds sanity check (guard against 100x unit-scale export bugs!)
    for check_path, max_radius in [
        (f"{UE_MODEL_DIR}/SK_PP0026_su47", 2500.0),
        (f"{UE_MODEL_DIR}/SK_PP0026_su47_GearOn", 1500.0),
        (f"{UE_MODEL_DIR}/SM_PP0026_su47_SWP2", 1200.0),
        (f"{UE_MODEL_DIR}/SM_PP0026_su47_RefuelOn", 1200.0),
        (f"{UE_MODEL_DIR}/SM_PP0026_su47_RefuelOff", 1200.0),
        (f"{UE_MODEL_DIR}/SM_PP0026_su47_GearOff", 1500.0),
    ]:
        asset = eal.load_asset(check_path)
        b = asset.get_bounds()
        e = b.box_extent
        unreal.log(
            f"[M30-BOUNDS] {check_path}: size=({e.x*2:.1f}, {e.y*2:.1f}, {e.z*2:.1f}) cm, radius={b.sphere_radius:.1f} cm"
        )
        if b.sphere_radius > max_radius:
            raise RuntimeError(
                f"CRITICAL SCALE ERROR on {check_path}: radius={b.sphere_radius:.1f} cm > {max_radius} cm!"
            )

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[M30-UE5] FAILED: {exc}")
        raise
