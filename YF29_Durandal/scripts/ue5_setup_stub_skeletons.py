"""UE 5.4.4 Editor Python script to build stub Skeletons & PhysicsAsset for PP0026_su47.

Requires running scripts/blender_build_donor_ref.py first so art_source/su47_refs/*.fbx exist.

Run headlessly via:
  "D:/Epic Games/UE_5.4/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    "D:/ac8 mod/ue5_dummy_project/Live.uproject" ^
    -run=pythonscript -script="D:/ac8 mod/scripts/ue5_setup_stub_skeletons.py" ^
    -ddc=InstalledNoZenLocalFallback -unattended -nopause -NullRHI

WARNING: S_PP0026_su47, S_PP0026_su47_GearOn, and PA_PP0026_su47 are compile-time STUBS ONLY
and are explicitly blocked by scripts/pack_mod.py from entering any _P IoStore bundle.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import unreal

eal = unreal.EditorAssetLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

REPO_ROOT = Path(__file__).resolve().parent.parent
FBX_DIR = REPO_ROOT / "art_source" / "su47_refs"
DONOR_BONES_JSON = REPO_ROOT / "docs" / "donor_bones.json"


def clear_preview_mesh(asset: unreal.Object) -> None:
    for prop in ("preview_skeletal_mesh", "preview_mesh"):
        try:
            asset.set_editor_property(prop, None)
        except Exception:
            pass


def add_preview_sockets(skel: unreal.Skeleton, sockets_spec: list[dict]) -> int:
    """Attach donor sockets onto stub Skeleton for UE5 Editor viewport visual reference."""
    try:
        existing = list(skel.get_editor_property("sockets") or [])
    except Exception:
        unreal.log("[YF29-SKEL] Skeleton.sockets property not exposed in Python; skipping viewport socket preview.")
        return 0

    new_sockets = []
    for item in sockets_spec:
        sock = unreal.SkeletalMeshSocket(outer=skel)
        sock.set_editor_property("socket_name", item["name"])
        sock.set_editor_property("bone_name", item["bone"])
        loc = item["location_cm"]
        rot = item["rotation_deg"]
        sock.set_editor_property("relative_location", unreal.Vector(loc[0], loc[1], loc[2]))
        sock.set_editor_property("relative_rotation", unreal.Rotator(rot[2], rot[0], rot[1]))
        new_sockets.append(sock)

    try:
        skel.set_editor_property("sockets", new_sockets)
        return len(new_sockets)
    except Exception as exc:
        unreal.log_warning(f"[YF29-SKEL] Could not write Skeleton.sockets ({exc}); keeping {len(existing)} sockets.")
        return 0


def import_stub_from_fbx(
    fbx_path: Path,
    temp_dir: str,
    target_skel_path: str,
    target_pa_path: str | None,
    sockets_spec: list[dict],
) -> None:
    if not fbx_path.exists():
        raise FileNotFoundError(f"Missing reference FBX: {fbx_path}. Run scripts/blender_build_donor_ref.py first.")

    for old_path in [target_skel_path, target_pa_path]:
        if old_path and eal.does_asset_exist(old_path):
            eal.delete_asset(old_path)
    if eal.does_directory_exist(temp_dir):
        eal.delete_directory(temp_dir)

    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path).replace("\\", "/"))
    task.set_editor_property("destination_path", temp_dir)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)

    opts = unreal.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", target_pa_path is not None)
    task.set_editor_property("options", opts)

    asset_tools.import_asset_tasks([task])

    imported = eal.list_assets(temp_dir, recursive=True)
    unreal.log(f"[YF29-SKEL] Imported temp assets for {fbx_path.name}: {imported}")

    skel_src = None
    pa_src = None
    for ap in imported:
        pkg = ap.split(".")[0]
        obj = eal.load_asset(pkg)
        if isinstance(obj, unreal.Skeleton):
            skel_src = pkg
        elif isinstance(obj, unreal.PhysicsAsset):
            pa_src = pkg

    if not skel_src:
        raise RuntimeError(f"No Skeleton produced when importing {fbx_path}")

    # Move Skeleton to exact locked AC8 virtual path
    target_skel_dir = target_skel_path.rsplit("/", 1)[0]
    eal.make_directory(target_skel_dir)
    if not eal.rename_asset(skel_src, target_skel_path):
        raise RuntimeError(f"Failed to move {skel_src} -> {target_skel_path}")

    skel_obj = eal.load_asset(target_skel_path)
    clear_preview_mesh(skel_obj)
    added_socks = add_preview_sockets(skel_obj, sockets_spec)
    eal.save_loaded_asset(skel_obj, False)
    unreal.log(f"[YF29-SKEL] Saved stub Skeleton: {target_skel_path} (preview sockets={added_socks})")

    if target_pa_path:
        if not pa_src:
            raise RuntimeError(f"No PhysicsAsset produced when importing {fbx_path}")
        target_pa_dir = target_pa_path.rsplit("/", 1)[0]
        eal.make_directory(target_pa_dir)
        if not eal.rename_asset(pa_src, target_pa_path):
            raise RuntimeError(f"Failed to move {pa_src} -> {target_pa_path}")
        pa_obj = eal.load_asset(target_pa_path)
        clear_preview_mesh(pa_obj)
        eal.save_loaded_asset(pa_obj, False)
        unreal.log(f"[YF29-SKEL] Saved stub PhysicsAsset: {target_pa_path}")

    # Delete temporary reference SkeletalMesh & any residual redirectors
    eal.delete_directory(temp_dir)


def main() -> int:
    # Clean up any prior probe directory
    if eal.does_directory_exist("/Game/TempProbe"):
        eal.delete_directory("/Game/TempProbe")
    if eal.does_directory_exist("/Game/TempSkelBuild"):
        eal.delete_directory("/Game/TempSkelBuild")

    donor = json.loads(DONOR_BONES_JSON.read_text(encoding="utf-8"))

    import_stub_from_fbx(
        fbx_path=FBX_DIR / "SK_PP0026_su47_ref.fbx",
        temp_dir="/Game/TempSkelBuild/Body",
        target_skel_path="/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47",
        target_pa_path="/Game/Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47",
        sockets_spec=donor["body_skeleton"]["sockets"],
    )
    import_stub_from_fbx(
        fbx_path=FBX_DIR / "SK_PP0026_su47_GearOn_ref.fbx",
        temp_dir="/Game/TempSkelBuild/Gear",
        target_skel_path="/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn",
        target_pa_path=None,
        sockets_spec=donor["gear_skeleton"]["sockets"],
    )

    if eal.does_directory_exist("/Game/TempSkelBuild"):
        eal.delete_directory("/Game/TempSkelBuild")

    unreal.log("[YF29-SKEL] SUCCESS: Stub Skeletons & PhysicsAsset created cleanly.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        unreal.log_error(f"[YF29-SKEL] FAILED: {exc}")
        raise
