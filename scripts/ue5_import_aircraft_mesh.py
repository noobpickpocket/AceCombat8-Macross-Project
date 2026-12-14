"""UE 5.4.4 headless Python importer for AC8 YF-29 SkeletalMesh assets (Body & GearOn).

Imports a rig-checked .fbx onto an existing locked stub Skeleton & optional PhysicsAsset,
preserves Morph Targets (afterburn / close), maps Material Slot Names to Material Instances,
and saves the resulting SkeletalMesh package cleanly.

Configuration is passed via JSON spec file path in environment variable `YF29_UE5_IMPORT_SPEC`
(or `--spec <path>` after script arguments) so zero machine-specific paths are hardcoded.

JSON spec format:
{
  "jobs": [
    {
      "fbx_path": "art_source/m1_whitebox_fixed/YF29_M1_Whitebox_FIXED.fbx",
      "destination_path": "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model",
      "destination_name": "SK_PP0026_su47",
      "skeleton_path": "/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47",
      "physics_asset_path": "/Game/Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47",
      "clean_reimport": true,
      "material_slot_map": {
        "MI_YF29_Body": "/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/001/MI_YF29_Whitebox"
      }
    }
  ]
}
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import unreal

eal = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
REPO_ROOT = Path(__file__).resolve().parent.parent


def _resolve_spec_path() -> Path:
    for idx, arg in enumerate(sys.argv):
        if arg == "--spec" and idx + 1 < len(sys.argv):
            return Path(sys.argv[idx + 1]).resolve()
    cmdline = unreal.SystemLibrary.get_command_line()
    m = re.search(r'-yf29spec=(?:"([^"]+)"|(\S+))', cmdline)
    if m:
        return Path(m.group(1) or m.group(2)).resolve()
    env_val = os.environ.get("YF29_UE5_IMPORT_SPEC", "").strip()
    if env_val:
        return Path(env_val).resolve()
    raise RuntimeError("Missing import spec: pass -yf29spec=\"<file.json>\", --spec <file.json>, or YF29_UE5_IMPORT_SPEC")


def import_skeletal_mesh_job(job: dict) -> None:
    raw_fbx = Path(job["fbx_path"])
    fbx_path = raw_fbx if raw_fbx.is_absolute() else (REPO_ROOT / raw_fbx).resolve()
    if not fbx_path.exists():
        raise FileNotFoundError(f"FBX file not found: {fbx_path}")

    dest_dir: str = job["destination_path"].rstrip("/")
    dest_name: str = job["destination_name"]
    dest_asset_path = f"{dest_dir}/{dest_name}"
    skel_path: str = job["skeleton_path"]
    pa_path: str | None = job.get("physics_asset_path")
    clean_reimport: bool = bool(job.get("clean_reimport", True))
    slot_map: dict[str, str] = dict(job.get("material_slot_map") or {})

    skel_obj = eal.load_asset(skel_path)
    if not isinstance(skel_obj, unreal.Skeleton):
        raise RuntimeError(f"Stub Skeleton not found or wrong class at {skel_path}")

    pa_obj = None
    if pa_path:
        pa_obj = eal.load_asset(pa_path)
        if not isinstance(pa_obj, unreal.PhysicsAsset):
            raise RuntimeError(f"Stub PhysicsAsset not found or wrong class at {pa_path}")

    if clean_reimport and eal.does_asset_exist(dest_asset_path):
        unreal.log(f"[YF29-IMPORT] Deleting existing {dest_asset_path} for clean slot rebuild...")
        if not eal.delete_asset(dest_asset_path):
            raise RuntimeError(f"Failed to delete old asset {dest_asset_path}")

    eal.make_directory(dest_dir)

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

    sm_import_data = opts.get_editor_property("skeletal_mesh_import_data")
    if sm_import_data is not None:
        sm_import_data.set_editor_property("import_morph_targets", True)
        sm_import_data.set_editor_property("update_skeleton_reference_pose", False)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path).replace("\\", "/"))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)

    asset_tools.import_asset_tasks([task])

    mesh_obj = eal.load_asset(dest_asset_path)
    if not isinstance(mesh_obj, unreal.SkeletalMesh):
        raise RuntimeError(f"Failed to import SkeletalMesh at {dest_asset_path}")

    if pa_obj is not None:
        mesh_obj.set_editor_property("physics_asset", pa_obj)

    skeletal_materials = list(mesh_obj.get_editor_property("materials") or [])
    final_slot_summary = []
    for sm in skeletal_materials:
        slot_name = str(sm.get_editor_property("material_slot_name"))
        mi_target_path = slot_map.get(slot_name)
        if mi_target_path:
            mi_obj = eal.load_asset(mi_target_path)
            if mi_obj is None:
                raise RuntimeError(f"Target MaterialInstance not found for slot '{slot_name}': {mi_target_path}")
            sm.set_editor_property("material_interface", mi_obj)
        mat_assigned = sm.get_editor_property("material_interface")
        final_slot_summary.append((slot_name, mat_assigned.get_path_name() if mat_assigned else None))

    mesh_obj.set_editor_property("materials", skeletal_materials)
    if not eal.save_loaded_asset(mesh_obj, False):
        raise RuntimeError(f"Failed to save imported SkeletalMesh: {dest_asset_path}")

    unreal.log(f"[YF29-IMPORT] SUCCESS: {dest_asset_path} | slots={final_slot_summary}")


def main() -> int:
    spec_path = _resolve_spec_path()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    jobs = spec.get("jobs", [])
    if not jobs:
        raise RuntimeError(f"No jobs found in {spec_path}")
    for job in jobs:
        import_skeletal_mesh_job(job)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[YF29-IMPORT] FAILED: {exc}")
        raise
