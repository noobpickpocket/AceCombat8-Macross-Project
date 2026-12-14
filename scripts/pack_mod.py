"""AC8 YF-29 Durandal Mod packaging pipeline with strict stub-asset isolation."""

from __future__ import annotations

import argparse
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

# Donor Skeleton stems that are strictly blocked from UE5 Cook output, and may ONLY
# be staged from staged_legacy/ when --allow-legacy-skeleton is explicitly enabled
# AND binary header verification confirms an unversioned donor clone with sockets.
LEGACY_CLONE_SKELETON_STEMS: tuple[str, ...] = (
    "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47",
    "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn",
)
UE_PACKAGE_FILE_TAG = 0x9E2A83C1

# Locked PP0026_su47 stub assets that MUST NEVER enter any _P IoStore package.
# Paths are relative to Live/Content/ without extension.
LOCKED_STUB_EXCLUDE_STEMS: tuple[str, ...] = (
    "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47",
    "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn",
    "Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47",
    "Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47_DAM",
    "Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47_DAM_MainBody",
    "Base/Material/M_Live_Vehicle_Base",
    "Base/Material/Vechicle/MP/MP_Live_Vehicle_Base_UDIM",
    "Base/Material/Vechicle/M_Live_Canopy_PNO_",
    "Base/Material/Vechicle/MP/MF_Canopy/T_Glass_Crack",
    "Base/Texture/Common/T_UDIM_Color",
    "Base/Texture/Common/T_UDIM_Mask",
    "Base/Texture/Common/T_UDIM_Normal",
    "Base/Texture/Common/T_SRGBcolor",
    "Base/Texture/Common/T_Livemap",
    "Base/Texture/Common/T_FlatNormal",
    "Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Decal",
    "Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Emissive",
    "Vehicles/Aircraft/Common/Material/MP/MP_Canopy_Outside",
    "Vehicles/Aircraft/Common/Material/MP/MP_Gear",
    "Vehicles/Aircraft/Common/Textures/EmissiveLightMap",
    "Vehicles/Aircraft/Common/Textures/TIlingTextures/T_Glass_Scratch",
    "Vehicles/Aircraft/Common/Emblem/Other/Default_000_D",
    "Vehicles/Aircraft/PP/PP0026_su47/Materials/Common/MP_PP0026_su47_Decal",
)

# UE Cook auxiliary/metadata files that must not be staged into the mod container.
COOK_SKIP_PREFIXES: tuple[str, ...] = (
    "Metadata/",
    "AssetRegistry",
    "DevelopmentAssetRegistry",
    "CookedAssetRegistry",
)
ALLOWED_ASSET_EXTS: frozenset[str] = frozenset({".uasset", ".uexp", ".ubulk", ".uptnl"})


def normalize_rel_path(rel_path: str) -> str:
    """Normalize a Content-relative path to forward slashes without leading/trailing slashes."""
    norm = rel_path.replace("\\", "/").strip("/")
    if norm.lower().startswith("live/content/"):
        norm = norm[len("live/content/") :]
    elif norm.lower().startswith("content/"):
        norm = norm[len("content/") :]
    return norm


def strip_asset_ext(rel_path: str) -> str:
    """Return normalized Content-relative path without UE asset sidecar extensions."""
    norm = normalize_rel_path(rel_path)
    lower = norm.lower()
    for ext in ALLOWED_ASSET_EXTS:
        if lower.endswith(ext):
            return norm[: -len(ext)]
    return norm


def build_exclude_set(extra_paths: list[str] | None) -> set[str]:
    """Build casefolded set of Content-relative asset stems that must be excluded."""
    stems = {strip_asset_ext(p).casefold() for p in LOCKED_STUB_EXCLUDE_STEMS}
    for item in extra_paths or []:
        cleaned = strip_asset_ext(item).casefold()
        if cleaned:
            stems.add(cleaned)
    return stems


def is_excluded_asset(rel_path: str, exclude_stems: set[str]) -> bool:
    """Return True if a Content-relative file belongs to stub exclusions or cook metadata."""
    norm = normalize_rel_path(rel_path)
    lower = norm.lower()
    if any(lower.startswith(prefix.lower()) for prefix in COOK_SKIP_PREFIXES):
        return True
    stem_cf = strip_asset_ext(norm).casefold()
    return stem_cf in exclude_stems


def verify_genuine_legacy_skeleton_uasset(uasset_path: Path) -> None:
    """Verify a staged_legacy Skeleton .uasset is an unversioned AC8 donor clone (never a UE Editor cooked stub)."""
    if not uasset_path.exists():
        raise FileNotFoundError(f"Missing companion .uasset for staged_legacy Skeleton: {uasset_path}")
    data = uasset_path.read_bytes()
    if len(data) < 24:
        raise RuntimeError(f"CRITICAL: Skeleton .uasset too small ({len(data)} B): {uasset_path}")
    magic = struct.unpack_from("<I", data, 0)[0]
    if magic != UE_PACKAGE_FILE_TAG:
        raise RuntimeError(f"CRITICAL: Invalid UE package magic 0x{magic:08X} in {uasset_path}")
    ver_ue3, ver_ue4, ver_ue5 = struct.unpack_from("<3i", data, 8)
    if (ver_ue3, ver_ue4, ver_ue5) != (0, 0, 0):
        raise RuntimeError(
            f"CRITICAL: Refusing to stage versioned/Editor-cooked stub Skeleton ({ver_ue3}, {ver_ue4}, {ver_ue5}) "
            f"from {uasset_path}; only unversioned donor clones edited via UAssetGUI are permitted."
        )
    if b"SkeletalMeshSocket" not in data:
        raise RuntimeError(
            f"CRITICAL: Refusing to stage Skeleton without SkeletalMeshSocket entries ({uasset_path}); "
            "appears to be a dummy project stub rather than the original donor Skeleton."
        )


def stage_directory(
    src_root: Path,
    staging_content_dir: Path,
    exclude_stems: set[str],
    source_label: str,
    allow_asset_overwrite: bool = False,
    allowed_legacy_skeleton_stems: set[str] | None = None,
) -> tuple[list[Path], list[str]]:
    """Copy valid UE asset files from src_root into staging_content_dir, skipping stubs."""
    staged: list[Path] = []
    excluded: list[str] = []
    if not src_root.exists():
        return staged, excluded

    # Support staged_legacy/Live/Content/..., staged_legacy/Content/..., or direct Content-relative layout.
    effective_root = src_root
    if (src_root / "Live" / "Content").is_dir():
        effective_root = src_root / "Live" / "Content"
    elif (src_root / "Content").is_dir():
        effective_root = src_root / "Content"

    for file_path in sorted(effective_root.rglob("*")):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in ALLOWED_ASSET_EXTS:
            continue
        rel = file_path.relative_to(effective_root).as_posix()
        stem_cf = strip_asset_ext(rel).casefold()
        if is_excluded_asset(rel, exclude_stems):
            if allowed_legacy_skeleton_stems and stem_cf in allowed_legacy_skeleton_stems:
                uasset_companion = file_path.with_suffix(".uasset")
                verify_genuine_legacy_skeleton_uasset(uasset_companion)
            else:
                excluded.append(f"[{source_label}] {rel}")
                continue
        dst = staging_content_dir / rel
        if dst.exists() and not allow_asset_overwrite:
            raise FileExistsError(f"Duplicate staged asset collision at {dst}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file_path, dst)
        staged.append(dst)
    return staged, excluded


def verify_utoc_manifest(retoc_exe: Path, utoc_path: Path, exclude_stems: set[str]) -> list[str]:
    """Run `retoc manifest` in an isolated temp dir and verify zero stub packages exist."""
    with tempfile.TemporaryDirectory(prefix="retoc_manifest_") as tmpdir:
        proc = subprocess.run(
            [str(retoc_exe), "manifest", str(utoc_path.resolve())],
            cwd=tmpdir,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"retoc manifest failed ({proc.returncode}): {proc.stderr or proc.stdout}")
        manifest_file = Path(tmpdir) / "pakstore.json"
        if not manifest_file.exists():
            raise RuntimeError("retoc manifest did not produce pakstore.json")
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))

    entries = manifest.get("oplog", {}).get("entries", [])
    packages: list[str] = []
    violations: list[str] = []
    for entry in entries:
        pkg_name = entry.get("packagestoreentry", {}).get("packagename", "")
        packages.append(pkg_name)
        if pkg_name.startswith("/Game/"):
            rel = pkg_name[len("/Game/") :]
            if rel.casefold() in exclude_stems:
                violations.append(pkg_name)
    if violations:
        raise RuntimeError(f"CRITICAL: Stub assets leaked into {utoc_path.name}: {violations}")
    return packages


def run_pack(args: argparse.Namespace) -> int:
    """Execute staging, exclusion validation, retoc packing, manifest audit, and optional sync."""
    script_dir = Path(__file__).resolve().parent
    config_path = Path(args.config) if args.config else script_dir / "config.local.json"
    cfg: dict = {}
    if config_path.exists():
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
    elif args.config:
        raise FileNotFoundError(f"Config file not found: {config_path}")

    def resolve_path(cli_val: str | None, key: str, default: str = "") -> Path | None:
        if cli_val is not None:
            if not cli_val:
                return None
            p = Path(cli_val)
            return p if p.is_absolute() else p.resolve()
        raw = cfg.get(key, default)
        if not raw:
            return None
        p = Path(raw)
        base = config_path.parent if config_path.exists() else script_dir
        return p if p.is_absolute() else (base / p).resolve()

    retoc_exe = resolve_path(args.retoc, "retoc_exe")
    cook_dir = None if args.no_cook else resolve_path(args.cook_dir, "cook_content_dir")
    staged_legacy_dir = None if args.no_legacy else resolve_path(args.staged_legacy_dir, "staged_legacy_dir")
    output_dir = resolve_path(args.out_dir, "output_dir", "../dist")
    sync_dir = resolve_path(args.sync_dir, "sync_dir")
    mod_name = args.mod_name or cfg.get("mod_name") or "99_YF29_Durandal_P"
    ue_version = args.ue_version or cfg.get("ue_version") or "UE5_4"
    allow_legacy_skeleton = bool(args.allow_legacy_skeleton or cfg.get("allow_legacy_skeleton", False))
    exclude_stems = build_exclude_set(cfg.get("extra_stub_exclude_paths", []))
    legacy_skel_whitelist = (
        {strip_asset_ext(p).casefold() for p in LEGACY_CLONE_SKELETON_STEMS} if allow_legacy_skeleton else None
    )

    if not mod_name.endswith("_P"):
        raise ValueError(f"mod_name '{mod_name}' must end with '_P' for IoStoreLoaderMod/UE5 mounting")

    with tempfile.TemporaryDirectory(prefix="yf29_stage_") as tmp_stage:
        stage_root = Path(tmp_stage)
        stage_content = stage_root / "Live" / "Content"
        stage_content.mkdir(parents=True, exist_ok=True)

        all_staged: list[Path] = []
        all_excluded: list[str] = []
        approved_legacy_skeleton_stems: set[str] = set()

        if cook_dir is not None:
            # NEVER allow Skeletons from cook_dir (dummy project stubs).
            s_cook, e_cook = stage_directory(cook_dir, stage_content, exclude_stems, "cook")
            all_staged.extend(s_cook)
            all_excluded.extend(e_cook)

        if staged_legacy_dir is not None:
            s_leg, e_leg = stage_directory(
                staged_legacy_dir,
                stage_content,
                exclude_stems,
                "staged_legacy",
                allow_asset_overwrite=True,
                allowed_legacy_skeleton_stems=legacy_skel_whitelist,
            )
            all_staged.extend(s_leg)
            all_excluded.extend(e_leg)
            if legacy_skel_whitelist:
                for p in s_leg:
                    rel_staged = p.relative_to(stage_content).as_posix()
                    st_cf = strip_asset_ext(rel_staged).casefold()
                    if st_cf in legacy_skel_whitelist:
                        approved_legacy_skeleton_stems.add(st_cf)

        uasset_count = sum(1 for p in all_staged if p.suffix.lower() == ".uasset")
        print(f"Staged files: {len(all_staged)} ({uasset_count} .uasset packages)")
        if all_excluded:
            print(f"Blocked {len(all_excluded)} stub/metadata files:")
            for item in all_excluded:
                print(f"  - {item}")

        if uasset_count == 0:
            raise RuntimeError("No .uasset files staged; check cook_content_dir / staged_legacy_dir paths.")

        if args.dry_run:
            print("Dry-run complete; skipping retoc to-zen.")
            return 0

        if retoc_exe is None or not retoc_exe.exists():
            raise FileNotFoundError(f"retoc.exe not found: {retoc_exe}. Set retoc_exe in config.local.json or --retoc.")

        assert output_dir is not None
        output_dir.mkdir(parents=True, exist_ok=True)
        utoc_out = output_dir / f"{mod_name}.utoc"
        pak_out = output_dir / f"{mod_name}.pak"
        ucas_out = output_dir / f"{mod_name}.ucas"

        # Remove stale 3-piece bundle beforehand so `retoc to-zen` recreates .pak/.utoc/.ucas
        # with synchronized timestamps (never touches .stfolder or .md checklists).
        for stale in (pak_out, utoc_out, ucas_out):
            stale.unlink(missing_ok=True)

        cmd = [str(retoc_exe), "to-zen", "--version", ue_version, str(stage_root), str(utoc_out)]
        print("Running:", " ".join(cmd))
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.stdout:
            print(proc.stdout.strip())
        if proc.stderr:
            print(proc.stderr.strip(), file=sys.stderr)
        if proc.returncode != 0:
            raise RuntimeError(f"retoc to-zen failed with code {proc.returncode}")

        for artifact in (pak_out, utoc_out, ucas_out):
            if not artifact.exists():
                raise RuntimeError(f"Missing expected output artifact: {artifact}")

        manifest_excludes = exclude_stems - approved_legacy_skeleton_stems
        try:
            packages = verify_utoc_manifest(retoc_exe, utoc_out, manifest_excludes)
        except Exception:
            # Never leave a potentially poisoned package on disk.
            for artifact in (pak_out, utoc_out, ucas_out):
                artifact.unlink(missing_ok=True)
            raise

        print(f"Verified {len(packages)} package(s) in {utoc_out.name} (0 stub violations):")
        for pkg in packages:
            print(f"  + {pkg}")

        if sync_dir is not None:
            sync_dir.mkdir(parents=True, exist_ok=True)
            for artifact in (pak_out, utoc_out, ucas_out):
                shutil.copy2(artifact, sync_dir / artifact.name)
            print(f"Synced 3-piece bundle to {sync_dir}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Cleanly package AC8 YF-29 Mod into _P.pak/.utoc/.ucas via retoc.")
    parser.add_argument("--config", help="Path to local JSON config (default: scripts/config.local.json)")
    parser.add_argument("--retoc", help="Path to retoc.exe")
    parser.add_argument("--cook-dir", help="Path to UE 5.4.4 Cooked Content directory (Live/Content)")
    parser.add_argument("--staged-legacy-dir", help="Path to UAssetGUI-edited legacy assets (data_tables/staged_legacy)")
    parser.add_argument("--out-dir", help="Output directory for _P bundle (default: dist/)")
    parser.add_argument("--sync-dir", help="Optional Syncthing shared folder to copy final 3-piece bundle")
    parser.add_argument("--mod-name", help="Output base name ending with _P (default: 99_YF29_Durandal_P)")
    parser.add_argument("--ue-version", help="retoc UE version flag (default: UE5_4)")
    parser.add_argument("--no-cook", action="store_true", help="Skip cook_content_dir (useful for M0 data-only pack)")
    parser.add_argument("--no-legacy", action="store_true", help="Skip staged_legacy_dir")
    parser.add_argument(
        "--allow-legacy-skeleton",
        action="store_true",
        help="Permit unversioned donor Skeleton clones with calibrated sockets from staged_legacy/ (Cooked stubs remain blocked)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Stage and audit exclusions without running retoc")
    return parser


if __name__ == "__main__":
    raise SystemExit(run_pack(build_parser().parse_args()))
