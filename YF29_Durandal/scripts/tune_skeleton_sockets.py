"""Inspect and safely adjust SkeletalMeshSocket transforms on cloned AC8 Skeleton JSONs.

Designed for Stage 2.2 / Stage 3 socket calibration (e.g. SOC_EF_Burner_01/02,
SOC_Gun_01, SOC_EF_Vapor_L/R, SOC_Msl_01/02) on UAssetGUI-exported donor
S_PP0026_su47 / S_PP0026_su47_GearOn JSON files WITHOUT touching any bone tree,
RefBonePose, AnimCurveMetaData, or package structure bytes.

Usage examples:
  # List all sockets (or filter by substring)
  python scripts/tune_skeleton_sockets.py raw_extracts/json_refs/S_su47.json --list --filter Burner

  # Override specific socket coordinates (cm, relative to attached bone) and write new JSON
  python scripts/tune_skeleton_sockets.py raw_extracts/json_refs/S_su47.json ^
    --set SOC_EF_Burner_01=-410.0,7.06,-76.0 ^
    --set SOC_EF_Burner_02=-410.0,7.06,76.0 ^
    --output data_tables/S_PP0026_su47_YF29_Sockets.json

  # Apply a JSON override file and directly compile to staged_legacy via UAssetGUI
  python scripts/tune_skeleton_sockets.py raw_extracts/json_refs/S_su47.json ^
    --spec my_sockets.json ^
    --output data_tables/S_PP0026_su47_YF29_Sockets.json ^
    --compile-uasset data_tables/staged_legacy/Live/Content/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47.uasset ^
    --uassetgui raw_extracts/tools/UAssetGUI.exe
"""

from __future__ import annotations

import argparse
import base64
import copy
import json
import math
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Unversioned UE 5.4 USkeletalMeshSocket RawExport binary layout:
#   [0:4]   uint32  zero_header (0x00000000)
#   [4:6]   bytes   unversioned property mask:
#                     0x00 0x09 -> SocketName, BoneName, RelativeLocation, RelativeRotation (total 74 B)
#                     0x00 0x0b -> + RelativeScale (total 98 B)
#   [6:14]  FName   SocketName (int32 NameMap index, int32 FName number)
#   [14:22] FName   BoneName   (int32 NameMap index, int32 FName number)
#   [22:46] 3*f64   RelativeLocation (X, Y, Z) in cm
#   [46:70] 3*f64   RelativeRotation (Pitch, Yaw, Roll) in degrees
#   [70:94] 3*f64   RelativeScale (X, Y, Z) [present iff mask == 0x000b]
#   [-4:]   uint32  trailing object terminator (0x00000000)
RAW_SOCKET_MASK_NO_SCALE = b"\x00\x09"
RAW_SOCKET_MASK_WITH_SCALE = b"\x00\x0b"


@dataclass
class SocketRecord:
    export_index: int
    export_name: str
    socket_name: str
    bone_name: str
    location_cm: tuple[float, float, float]
    rotation_deg: tuple[float, float, float]
    scale: tuple[float, float, float]
    has_explicit_scale: bool


def resolve_fname(name_map: list[str], index: int, number: int) -> str:
    """Resolve a UE FName (index, number) pair against NameMap."""
    if index < 0 or index >= len(name_map):
        raise ValueError(f"FName index {index} out of NameMap bounds (len={len(name_map)})")
    base = name_map[index]
    return base if number <= 0 else f"{base}_{number - 1}"


def _is_socket_export(exp: dict[str, Any]) -> bool:
    obj_name = str(exp.get("ObjectName", ""))
    return obj_name.startswith("SkeletalMeshSocket")


def decode_raw_socket_bytes(raw: bytes, name_map: list[str], export_index: int, export_name: str) -> SocketRecord:
    """Decode a 74-byte or 98-byte Unversioned USkeletalMeshSocket RawExport payload."""
    if len(raw) not in (74, 98):
        raise ValueError(f"{export_name}: unexpected RawExport byte length {len(raw)} (expected 74 or 98)")
    if raw[:4] != b"\x00\x00\x00\x00" or raw[-4:] != b"\x00\x00\x00\x00":
        raise ValueError(f"{export_name}: unexpected header/footer framing bytes")

    mask = raw[4:6]
    if mask == RAW_SOCKET_MASK_NO_SCALE and len(raw) == 74:
        has_scale = False
    elif mask == RAW_SOCKET_MASK_WITH_SCALE and len(raw) == 98:
        has_scale = True
    else:
        raise ValueError(f"{export_name}: unsupported unversioned mask {mask.hex()} for length {len(raw)}")

    sock_idx, sock_num, bone_idx, bone_num = struct.unpack_from("<iiii", raw, 6)
    loc = struct.unpack_from("<3d", raw, 22)
    rot = struct.unpack_from("<3d", raw, 46)
    scale = struct.unpack_from("<3d", raw, 70) if has_scale else (1.0, 1.0, 1.0)

    return SocketRecord(
        export_index=export_index,
        export_name=export_name,
        socket_name=resolve_fname(name_map, sock_idx, sock_num),
        bone_name=resolve_fname(name_map, bone_idx, bone_num),
        location_cm=(float(loc[0]), float(loc[1]), float(loc[2])),
        rotation_deg=(float(rot[0]), float(rot[1]), float(rot[2])),
        scale=(float(scale[0]), float(scale[1]), float(scale[2])),
        has_explicit_scale=has_scale,
    )


def patch_raw_socket_bytes(
    raw: bytes,
    new_location_cm: tuple[float, float, float] | None = None,
    new_rotation_deg: tuple[float, float, float] | None = None,
) -> bytes:
    """Splice new RelativeLocation / RelativeRotation f64 triples into a socket RawExport payload."""
    if len(raw) not in (74, 98):
        raise ValueError(f"Cannot patch RawExport of unexpected length {len(raw)}")

    buf = bytearray(raw)
    if new_location_cm is not None:
        if len(new_location_cm) != 3 or not all(math.isfinite(float(v)) for v in new_location_cm):
            raise ValueError(f"Invalid non-finite socket location: {new_location_cm}")
        struct.pack_into("<3d", buf, 22, float(new_location_cm[0]), float(new_location_cm[1]), float(new_location_cm[2]))

    if new_rotation_deg is not None:
        if len(new_rotation_deg) != 3 or not all(math.isfinite(float(v)) for v in new_rotation_deg):
            raise ValueError(f"Invalid non-finite socket rotation: {new_rotation_deg}")
        struct.pack_into("<3d", buf, 46, float(new_rotation_deg[0]), float(new_rotation_deg[1]), float(new_rotation_deg[2]))

    # Strictly assert every byte outside [22:70] is untouched
    assert bytes(buf[:22]) == raw[:22]
    assert bytes(buf[70:]) == raw[70:]
    return bytes(buf)


def list_sockets(uasset_json: dict[str, Any]) -> list[SocketRecord]:
    """Extract all SkeletalMeshSocket records from a UAssetGUI Skeleton JSON."""
    name_map = uasset_json.get("NameMap", [])
    exports = uasset_json.get("Exports", [])
    records: list[SocketRecord] = []
    for idx, exp in enumerate(exports):
        if not isinstance(exp, dict) or not _is_socket_export(exp):
            continue
        exp_type = str(exp.get("$type", ""))
        if "RawExport" not in exp_type or not isinstance(exp.get("Data"), str):
            raise ValueError(f"Export[{idx}] ({exp.get('ObjectName')}) is not a RawExport string payload")
        raw = base64.b64decode(exp["Data"])
        records.append(decode_raw_socket_bytes(raw, name_map, idx, str(exp.get("ObjectName", ""))))
    return records


def apply_socket_overrides(
    uasset_json: dict[str, Any],
    overrides: dict[str, dict[str, tuple[float, float, float]]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Apply socket transform overrides on a deep copy and assert non-socket byte invariance.

    Each entry in `overrides` maps socket_name -> {
        "location_cm": (x, y, z),        # optional absolute location override
        "delta_location_cm": (dx, dy, dz), # optional additive offset
        "rotation_deg": (p, y, r),       # optional absolute rotation override
    }
    """
    out = copy.deepcopy(uasset_json)
    records = list_sockets(out)
    by_name = {r.socket_name: r for r in records}

    unknown = sorted(set(overrides.keys()) - set(by_name.keys()))
    if unknown:
        raise KeyError(f"Socket name(s) not found in Skeleton: {unknown}")

    changelog: list[dict[str, Any]] = []
    modified_export_indices: set[int] = set()

    for sock_name, spec in overrides.items():
        rec = by_name[sock_name]
        new_loc: tuple[float, float, float] | None = None
        new_rot: tuple[float, float, float] | None = None

        if "location_cm" in spec and spec["location_cm"] is not None:
            loc_in = spec["location_cm"]
            new_loc = (float(loc_in[0]), float(loc_in[1]), float(loc_in[2]))
        if "delta_location_cm" in spec and spec["delta_location_cm"] is not None:
            d = spec["delta_location_cm"]
            base_loc = new_loc if new_loc is not None else rec.location_cm
            new_loc = (base_loc[0] + float(d[0]), base_loc[1] + float(d[1]), base_loc[2] + float(d[2]))
        if "rotation_deg" in spec and spec["rotation_deg"] is not None:
            rot_in = spec["rotation_deg"]
            new_rot = (float(rot_in[0]), float(rot_in[1]), float(rot_in[2]))

        exp = out["Exports"][rec.export_index]
        orig_raw = base64.b64decode(exp["Data"])
        patched_raw = patch_raw_socket_bytes(orig_raw, new_location_cm=new_loc, new_rotation_deg=new_rot)
        exp["Data"] = base64.b64encode(patched_raw).decode("ascii")
        modified_export_indices.add(rec.export_index)

        updated_rec = decode_raw_socket_bytes(patched_raw, out["NameMap"], rec.export_index, rec.export_name)
        changelog.append(
            {
                "socket_name": sock_name,
                "export_name": rec.export_name,
                "bone_name": rec.bone_name,
                "old_location_cm": list(rec.location_cm),
                "new_location_cm": list(updated_rec.location_cm),
                "old_rotation_deg": list(rec.rotation_deg),
                "new_rotation_deg": list(updated_rec.rotation_deg),
            }
        )

    verify_skeleton_socket_only_diff(uasset_json, out, allowed_export_indices=modified_export_indices)
    return out, changelog


def verify_skeleton_socket_only_diff(
    baseline_json: dict[str, Any],
    candidate_json: dict[str, Any],
    allowed_export_indices: set[int] | None = None,
) -> list[str]:
    """Assert candidate Skeleton JSON differs from baseline ONLY in SkeletalMeshSocket [22:70] bytes."""
    for top_key in ("NameMap", "Imports", "CustomVersionContainer", "IsUnversioned", "ObjectVersionUE5"):
        if baseline_json.get(top_key) != candidate_json.get(top_key):
            raise ValueError(f"Skeleton top-level '{top_key}' was mutated (strictly forbidden)!")

    b_exps = baseline_json.get("Exports", [])
    c_exps = candidate_json.get("Exports", [])
    if len(b_exps) != len(c_exps):
        raise ValueError(f"Skeleton Export count changed ({len(b_exps)} -> {len(c_exps)})!")

    changed_sockets: list[str] = []
    name_map = candidate_json.get("NameMap", [])

    for idx, (b_exp, c_exp) in enumerate(zip(b_exps, c_exps)):
        if b_exp == c_exp:
            continue
        if not _is_socket_export(b_exp):
            raise ValueError(
                f"CRITICAL: Non-socket export Export[{idx}] ('{b_exp.get('ObjectName')}') was modified!"
            )
        if allowed_export_indices is not None and idx not in allowed_export_indices:
            raise ValueError(f"Unexpected modification in socket Export[{idx}] ('{b_exp.get('ObjectName')}')")

        # Every metadata field outside Data must match identically
        for k in set(b_exp.keys()) | set(c_exp.keys()):
            if k == "Data":
                continue
            if b_exp.get(k) != c_exp.get(k):
                raise ValueError(f"Socket Export[{idx}] metadata field '{k}' was mutated!")

        b_raw = base64.b64decode(b_exp["Data"])
        c_raw = base64.b64decode(c_exp["Data"])
        if len(b_raw) != len(c_raw) or b_raw[:22] != c_raw[:22] or b_raw[70:] != c_raw[70:]:
            raise ValueError(
                f"Socket Export[{idx}] FName/mask/scale framing bytes outside [22:70] were mutated!"
            )
        rec = decode_raw_socket_bytes(c_raw, name_map, idx, str(c_exp.get("ObjectName", "")))
        if not all(math.isfinite(v) for v in (*rec.location_cm, *rec.rotation_deg, *rec.scale)):
            raise ValueError(f"Socket '{rec.socket_name}' contains NaN/Infinity!")
        changed_sockets.append(rec.socket_name)

    return changed_sockets


def _parse_vec3_assignment(expr: str) -> tuple[str, tuple[float, float, float]]:
    if "=" not in expr:
        raise ValueError(f"Expected SOCKET_NAME=X,Y,Z assignment, got '{expr}'")
    name, rhs = expr.split("=", 1)
    parts = [p.strip() for p in rhs.split(",")]
    if len(parts) != 3:
        raise ValueError(f"Expected 3 comma-separated floats in '{expr}'")
    vals = (float(parts[0]), float(parts[1]), float(parts[2]))
    if not all(math.isfinite(v) for v in vals):
        raise ValueError(f"Non-finite float in '{expr}'")
    return name.strip(), vals


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Inspect and safely tune SkeletalMeshSocket transforms in AC8 Skeleton JSON.")
    p.add_argument("input_json", help="Path to UAssetGUI-exported Skeleton JSON (e.g. raw_extracts/json_refs/S_su47.json)")
    p.add_argument("--list", action="store_true", help="List sockets with bone, location (cm), and rotation (deg)")
    p.add_argument("--filter", default="", help="Case-insensitive substring filter for --list")
    p.add_argument("--set", dest="set_locs", action="append", default=[], help="Set absolute location: SOC_NAME=X,Y,Z")
    p.add_argument("--delta", dest="delta_locs", action="append", default=[], help="Add offset: SOC_NAME=dX,dY,dZ")
    p.add_argument("--set-rot", dest="set_rots", action="append", default=[], help="Set rotation (deg): SOC_NAME=Pitch,Yaw,Roll")
    p.add_argument("--spec", help="Optional JSON file mapping socket_name -> {location_cm, delta_location_cm, rotation_deg}")
    p.add_argument("--output", help="Output path for modified UAssetGUI Skeleton JSON")
    p.add_argument("--compile-uasset", help="Optional output .uasset path to compile immediately via UAssetGUI fromjson")
    p.add_argument("--uassetgui", help="Path to UAssetGUI.exe (required when --compile-uasset is set)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    in_path = Path(args.input_json)
    data = json.loads(in_path.read_text(encoding="utf-8"))

    if args.list:
        sockets = list_sockets(data)
        flt = args.filter.casefold()
        shown = [s for s in sockets if not flt or flt in s.socket_name.casefold() or flt in s.bone_name.casefold()]
        print(f"Sockets in {in_path.name} ({len(shown)}/{len(sockets)} shown):")
        for s in sorted(shown, key=lambda r: r.socket_name):
            lx, ly, lz = s.location_cm
            rx, ry, rz = s.rotation_deg
            print(
                f"  {s.socket_name:<26} bone={s.bone_name:<20} "
                f"loc=({lx:9.3f}, {ly:9.3f}, {lz:9.3f}) cm  "
                f"rot=({rx:7.2f}, {ry:7.2f}, {rz:7.2f}) deg  [{s.export_name}]"
            )

    overrides: dict[str, dict[str, Any]] = {}
    if args.spec:
        spec_data = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        for k, v in spec_data.items():
            overrides.setdefault(k, {}).update(v)
    for expr in args.set_locs:
        name, vec = _parse_vec3_assignment(expr)
        overrides.setdefault(name, {})["location_cm"] = vec
    for expr in args.delta_locs:
        name, vec = _parse_vec3_assignment(expr)
        overrides.setdefault(name, {})["delta_location_cm"] = vec
    for expr in args.set_rots:
        name, vec = _parse_vec3_assignment(expr)
        overrides.setdefault(name, {})["rotation_deg"] = vec

    if not overrides:
        if not args.list:
            print("No --list or socket overrides specified; nothing to do.")
        return 0

    if not args.output:
        raise ValueError("--output is required when applying socket overrides.")

    updated, changelog = apply_socket_overrides(data, overrides)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Applied {len(changelog)} socket override(s) -> {out_path} (bone tree & metadata 100% untouched):")
    for c in changelog:
        print(
            f"  * {c['socket_name']} ({c['bone_name']}): "
            f"loc {c['old_location_cm']} -> {c['new_location_cm']} | "
            f"rot {c['old_rotation_deg']} -> {c['new_rotation_deg']}"
        )

    if args.compile_uasset:
        if not args.uassetgui:
            raise ValueError("--uassetgui <path/to/UAssetGUI.exe> is required with --compile-uasset")
        uasset_out = Path(args.compile_uasset)
        uasset_out.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [str(Path(args.uassetgui)), "fromjson", str(out_path), str(uasset_out)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0 or not uasset_out.exists():
            raise RuntimeError(f"UAssetGUI fromjson failed ({proc.returncode}): {proc.stderr or proc.stdout}")
        print(f"Compiled binary Skeleton -> {uasset_out} (+ .uexp)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
