"""AC8 YF-29 UAssetGUI / FModel JSON structural, DataTable & cooked-asset validator.

Validates UAssetGUI JSON exports (before `fromjson` or after Cook `tojson`) and
FModel JSON exports to prevent array out-of-bounds, broken Import/Export links,
Unknown properties, NaN/Inf values, wrong Material parent classes, VT/BC7
mismatches, or SkeletalMesh RefBonePose drift.

Usage:
  # Validate a single DataTable / MaterialInstance / Texture / SkeletalMesh JSON:
  python scripts/uasset_json_check.py path/to/asset.json

  # Validate an edited DataTable against its vanilla baseline JSON (shows diff):
  python scripts/uasset_json_check.py edited.json --baseline raw_extracts/json_refs/DT_Param_su47.json

  # Validate a cooked SkeletalMesh JSON against AC8 ground-truth Skeleton JSON:
  python scripts/uasset_json_check.py SK_PP0026_su47.json --gt-skeleton raw_extracts/json_refs/S_su47.json

  # Validate a directory of UAssetGUI JSONs in batch:
  python scripts/uasset_json_check.py path/to/json_dir/ --udim-strict

Exit codes:
  0 = PASS (0 errors; warnings allowed unless --strict-warnings)
  1 = FAIL (1+ errors found)
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import struct
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

# AC8 verified Material vs MaterialInstanceConstant parent class contract
AC8_ROOT_MATERIALS: frozenset[str] = frozenset(
    {
        "MP_Live_Vehicle_Base_UDIM",
        "M_Live_Canopy_PNO_",
        "M_Live_Vehicle_Base",
    }
)
AC8_PARENT_MATERIAL_INSTANCES: frozenset[str] = frozenset(
    {
        "MP_Aircraft_Decal",
        "MP_Aircraft_Emissive",
        "MP_Canopy_Outside",
        "MP_Gear",
        "MP_PP0026_su47_Decal",
    }
)

EXPECTED_PLAYER_PARAM_LEVELS = 31


@dataclass
class Issue:
    severity: str  # "ERROR" | "WARNING" | "INFO"
    code: str
    message: str


@dataclass
class ValidationReport:
    target: str
    asset_format: str  # "uassetgui" | "fmodel" | "unknown"
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)
    infos: list[Issue] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    def add(self, severity: str, code: str, message: str) -> None:
        item = Issue(severity=severity, code=code, message=message)
        if severity == "ERROR":
            self.errors.append(item)
        elif severity == "WARNING":
            self.warnings.append(item)
        else:
            self.infos.append(item)

    @property
    def passed(self) -> bool:
        return len(self.errors) == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "asset_format": self.asset_format,
            "passed": self.passed,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": [asdict(i) for i in self.errors],
            "warnings": [asdict(i) for i in self.warnings],
            "infos": [asdict(i) for i in self.infos],
            "metrics": self.metrics,
        }


def get_prop_item(props: list[Any], name: str) -> dict[str, Any] | None:
    for item in props:
        if isinstance(item, dict) and item.get("Name") == name:
            return item
    return None


def get_prop_val(props: list[Any], name: str) -> Any:
    item = get_prop_item(props, name)
    return item.get("Value") if item is not None else None


def check_fpackage_index(
    idx: Any,
    num_imports: int,
    num_exports: int,
    context: str,
    report: ValidationReport,
) -> None:
    if not isinstance(idx, int):
        return
    if idx < 0:
        if -idx > num_imports:
            report.add(
                "ERROR",
                "IMPORT_INDEX_OOB",
                f"{context}: FPackageIndex {idx} out of bounds (Imports count = {num_imports}).",
            )
    elif idx > 0:
        if idx > num_exports:
            report.add(
                "ERROR",
                "EXPORT_INDEX_OOB",
                f"{context}: FPackageIndex {idx} out of bounds (Exports count = {num_exports}).",
            )


def detect_outer_cycles(items: list[dict[str, Any]], is_import: bool, report: ValidationReport) -> None:
    """Detect cycles in OuterIndex chains for Imports (negative) or Exports (positive)."""
    n = len(items)
    for start in range(1, n + 1):
        seen: set[int] = set()
        cur = -start if is_import else start
        while cur != 0:
            if cur in seen:
                kind = "Import" if is_import else "Export"
                report.add("ERROR", "OUTER_INDEX_CYCLE", f"{kind} OuterIndex cycle detected involving index {cur}.")
                break
            seen.add(cur)
            if cur < 0:
                if not is_import or -cur > n:
                    break
                nxt = items[-cur - 1].get("OuterIndex", 0)
            else:
                if is_import or cur > n:
                    break
                nxt = items[cur - 1].get("OuterIndex", 0)
            if not isinstance(nxt, int):
                break
            if (is_import and nxt > 0) or (not is_import and nxt < 0):
                break
            cur = nxt


def scan_properties_recursive(
    node: Any,
    path: str,
    num_imports: int,
    num_exports: int,
    report: ValidationReport,
    counters: dict[str, int],
) -> None:
    """Recursively validate properties for UnknownPropertyData, NaN/Inf, and OOB ObjectProperty indices."""
    if isinstance(node, list):
        for i, elem in enumerate(node):
            scan_properties_recursive(elem, f"{path}[{i}]", num_imports, num_exports, report, counters)
        return

    if not isinstance(node, dict):
        if isinstance(node, float) and (math.isnan(node) or math.isinf(node)):
            counters["nan_inf"] += 1
            if counters["nan_inf"] <= 10:
                report.add("ERROR", "NAN_OR_INF", f"Non-finite float {node!r} at {path}.")
        elif isinstance(node, str) and node in ("NaN", "Infinity", "-Infinity", "+Infinity"):
            counters["nan_inf"] += 1
            if counters["nan_inf"] <= 10:
                report.add("ERROR", "NAN_OR_INF", f"Non-finite numeric string {node!r} at {path}.")
        return

    ptype = str(node.get("$type", ""))
    pname = node.get("Name")
    child_path = f"{path}.{pname}" if pname else path

    if "UnknownPropertyData" in ptype:
        counters["unknown_props"] += 1
        if counters["unknown_props"] <= 10:
            report.add(
                "ERROR",
                "UNKNOWN_PROPERTY",
                f"Found UnknownPropertyData at {child_path} (missing or mismatched .usmap!).",
            )

    if "ObjectPropertyData" in ptype:
        val = node.get("Value")
        if isinstance(val, int):
            check_fpackage_index(val, num_imports, num_exports, f"ObjectProperty {child_path}", report)

    if "FloatPropertyData" in ptype or "DoublePropertyData" in ptype:
        val = node.get("Value")
        if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
            counters["nan_inf"] += 1
            if counters["nan_inf"] <= 10:
                report.add("ERROR", "NAN_OR_INF", f"Non-finite value {val!r} at {child_path}.")
        elif isinstance(val, str) and val in ("NaN", "Infinity", "-Infinity", "+Infinity"):
            counters["nan_inf"] += 1
            if counters["nan_inf"] <= 10:
                report.add("ERROR", "NAN_OR_INF", f"Non-finite string {val!r} at {child_path}.")

    if "Value" in node:
        scan_properties_recursive(node["Value"], child_path, num_imports, num_exports, report, counters)


def validate_player_parameter_row(row_name: str, row_fields: list[Any], report: ValidationReport) -> None:
    """Deep physical & array-bounds validation for AC8 LivePlayerParameterDataTable."""
    lp = get_prop_val(row_fields, "LevelParameter")
    if not isinstance(lp, list):
        report.add("ERROR", "MISSING_LEVEL_PARAMETER", f"Row '{row_name}' is missing LevelParameter array.")
        return

    report.metrics[f"row.{row_name}.level_count"] = len(lp)
    if len(lp) != EXPECTED_PLAYER_PARAM_LEVELS:
        report.add(
            "ERROR",
            "LEVEL_PARAMETER_LENGTH",
            f"Row '{row_name}' LevelParameter length is {len(lp)} (must be exactly {EXPECTED_PLAYER_PARAM_LEVELS} for levels 0..30).",
        )

    speed_order_errors = 0
    neg_or_zero_errors = 0
    for idx, lv in enumerate(lp):
        if not isinstance(lv, dict) or not isinstance(lv.get("Value"), list):
            report.add("ERROR", "LEVEL_ENTRY_INVALID", f"Row '{row_name}' LevelParameter[{idx}] is not a struct list.")
            continue
        lv_fields = lv["Value"]

        for req_field in ("FlightEnginePlayerParameter", "MaxHealth", "GunLoadCount", "MainWeaponLoadCount"):
            if get_prop_item(lv_fields, req_field) is None:
                report.add("ERROR", "LEVEL_MISSING_FIELD", f"Row '{row_name}' LevelParameter[{idx}] missing '{req_field}'.")

        mh = get_prop_val(lv_fields, "MaxHealth")
        if isinstance(mh, (int, float)) and mh <= 0:
            neg_or_zero_errors += 1
            if neg_or_zero_errors <= 5:
                report.add("ERROR", "INVALID_MAX_HEALTH", f"Row '{row_name}' Lv[{idx}].MaxHealth={mh} must be > 0.")

        for ammo_field in ("GunLoadCount", "MainWeaponLoadCount"):
            av = get_prop_val(lv_fields, ammo_field)
            if isinstance(av, (int, float)) and av < 0:
                neg_or_zero_errors += 1
                if neg_or_zero_errors <= 5:
                    report.add("ERROR", "NEGATIVE_AMMO", f"Row '{row_name}' Lv[{idx}].{ammo_field}={av} must be >= 0.")

        fep = get_prop_val(lv_fields, "FlightEnginePlayerParameter")
        if not isinstance(fep, list):
            continue

        s_min = get_prop_val(fep, "SpeedMin")
        s_stall = get_prop_val(fep, "SpeedStall")
        s_buffet = get_prop_val(fep, "SpeedBuffet")
        s_cruise = get_prop_val(fep, "SpeedCruise")
        s_max = get_prop_val(fep, "SpeedMax")
        s_break = get_prop_val(fep, "SpeedBreak")
        acc = get_prop_val(fep, "AcceleR")
        dec = get_prop_val(fep, "DeceleR")

        for k, v in (
            ("SpeedMin", s_min),
            ("SpeedStall", s_stall),
            ("SpeedBuffet", s_buffet),
            ("SpeedCruise", s_cruise),
            ("SpeedMax", s_max),
            ("SpeedBreak", s_break),
            ("AcceleR", acc),
            ("DeceleR", dec),
        ):
            if isinstance(v, (int, float)) and v <= 0:
                neg_or_zero_errors += 1
                if neg_or_zero_errors <= 5:
                    report.add("ERROR", "NON_POSITIVE_FLIGHT_PARAM", f"Row '{row_name}' Lv[{idx}].{k}={v} must be > 0.")

        if all(isinstance(x, (int, float)) for x in (s_min, s_stall, s_buffet, s_cruise, s_max, s_break)):
            if s_max > s_break:
                speed_order_errors += 1
                if speed_order_errors <= 5:
                    report.add(
                        "ERROR",
                        "SPEED_MAX_GT_BREAK",
                        f"Row '{row_name}' Lv[{idx}]: SpeedMax ({s_max}) > SpeedBreak ({s_break}) — breaks afterburner cap!",
                    )
            if not (s_min <= s_stall <= s_buffet <= s_cruise <= s_max):
                speed_order_errors += 1
                if speed_order_errors <= 5:
                    report.add(
                        "WARNING",
                        "SPEED_ENVELOPE_ORDER",
                        f"Row '{row_name}' Lv[{idx}]: non-monotonic speed envelope (Min={s_min}, Stall={s_stall}, Buffet={s_buffet}, Cruise={s_cruise}, Max={s_max}).",
                    )


def validate_datatable_export(exp: dict[str, Any], report: ValidationReport) -> None:
    tbl = exp.get("Table")
    if not isinstance(tbl, dict) or not isinstance(tbl.get("Data"), list):
        report.add("ERROR", "DATATABLE_NO_DATA", f"DataTableExport '{exp.get('ObjectName')}' has missing/invalid Table.Data.")
        return

    rows = tbl["Data"]
    report.metrics["datatable_rows"] = len(rows)
    if len(rows) == 0:
        report.add("ERROR", "DATATABLE_EMPTY", f"DataTableExport '{exp.get('ObjectName')}' has 0 rows.")
        return

    seen_rows: set[str] = set()
    struct_types: set[str] = set()
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            report.add("ERROR", "DATATABLE_ROW_INVALID", f"Row[{i}] is not a dict.")
            continue
        rname = row.get("Name")
        stype = row.get("StructType")
        rvals = row.get("Value")
        if not rname or not isinstance(rname, str):
            report.add("ERROR", "DATATABLE_ROW_NAME_EMPTY", f"Row[{i}] has empty/invalid Name.")
        elif rname in seen_rows:
            report.add("ERROR", "DATATABLE_DUPLICATE_ROW", f"Duplicate DataTable row name: '{rname}'.")
        else:
            seen_rows.add(rname)

        if stype:
            struct_types.add(str(stype))

        if not isinstance(rvals, list):
            report.add("ERROR", "DATATABLE_ROW_VALUE_INVALID", f"Row '{rname}' Value is not a field list.")
            continue

        if stype == "LivePlayerParameterDataTable":
            validate_player_parameter_row(str(rname), rvals, report)

    if len(struct_types) > 1:
        report.add("ERROR", "DATATABLE_MIXED_STRUCT_TYPES", f"Mixed StructTypes in single DataTable: {sorted(struct_types)}")
    elif struct_types:
        report.metrics["datatable_struct_type"] = next(iter(struct_types))


def validate_material_instance_export(
    exp: dict[str, Any], imports: list[dict[str, Any]], report: ValidationReport
) -> None:
    data = exp.get("Data")
    if not isinstance(data, list):
        return
    parent_idx = get_prop_val(data, "Parent")
    if isinstance(parent_idx, int) and parent_idx < 0 and -parent_idx <= len(imports):
        p_imp = imports[-parent_idx - 1]
        p_name = p_imp.get("ObjectName", "")
        p_cls = p_imp.get("ClassName", "")
        report.metrics["mi_parent"] = f"{p_cls}:{p_name}"
        if p_name in AC8_ROOT_MATERIALS and p_cls != "Material":
            report.add(
                "ERROR",
                "MI_PARENT_CLASS_MISMATCH",
                f"MaterialInstance '{exp.get('ObjectName')}' Parent '{p_name}' has ClassName='{p_cls}' (AC8 requires 'Material').",
            )
        elif p_name in AC8_PARENT_MATERIAL_INSTANCES and p_cls != "MaterialInstanceConstant":
            report.add(
                "ERROR",
                "MI_PARENT_CLASS_MISMATCH",
                f"MaterialInstance '{exp.get('ObjectName')}' Parent '{p_name}' has ClassName='{p_cls}' (AC8 requires 'MaterialInstanceConstant').",
            )

    tpv = get_prop_val(data, "TextureParameterValues")
    if isinstance(tpv, list):
        bound: dict[str, str] = {}
        for entry in tpv:
            if not isinstance(entry, dict) or not isinstance(entry.get("Value"), list):
                continue
            vals = entry["Value"]
            pinfo = get_prop_val(vals, "ParameterInfo")
            pname = get_prop_val(pinfo, "Name") if isinstance(pinfo, list) else None
            pval = get_prop_val(vals, "ParameterValue")
            if isinstance(pval, int) and pval < 0 and -pval <= len(imports):
                timp = imports[-pval - 1]
                bound[str(pname)] = timp.get("ObjectName", "")
                if timp.get("ClassName") not in ("Texture2D", "Texture", "TextureCube"):
                    report.add(
                        "ERROR",
                        "MI_TEXTURE_PARAM_CLASS",
                        f"TextureParameter '{pname}' points to non-texture class '{timp.get('ClassName')}' ({timp.get('ObjectName')}).",
                    )
        report.metrics["mi_texture_params"] = bound


def validate_texture2d_export(
    exp: dict[str, Any], name_map: list[str], udim_strict: bool, report: ValidationReport
) -> None:
    data = exp.get("Data")
    if not isinstance(data, list):
        return
    tname = str(exp.get("ObjectName", ""))
    srgb = get_prop_val(data, "SRGB")
    effective_srgb = True if srgb is None else bool(srgb)
    vt = bool(get_prop_val(data, "VirtualTextureStreaming"))
    pfs = [n for n in name_map if isinstance(n, str) and n.startswith("PF_")]

    report.metrics["texture_name"] = tname
    report.metrics["texture_srgb"] = effective_srgb
    report.metrics["texture_vt"] = vt
    report.metrics["texture_pixel_formats"] = pfs

    if udim_strict or vt:
        # Check AC8 aircraft UDIM naming & channel conventions (_C, _MRX, _NO, _DirtMask)
        if tname.endswith("_C"):
            if not vt:
                report.add("ERROR", "UDIM_VT_DISABLED", f"UDIM BaseColor texture '{tname}' must have VirtualTextureStreaming=True.")
            if not effective_srgb:
                report.add("ERROR", "UDIM_C_SRGB", f"BaseColor texture '{tname}' should have SRGB=True.")
            if pfs and "PF_DXT1" not in pfs and "PF_BC7" not in pfs:
                report.add("WARNING", "UDIM_C_FORMAT", f"BaseColor texture '{tname}' has unexpected pixel format {pfs} (expected PF_DXT1).")
        elif tname.endswith("_MRX") or tname.endswith("_DirtMask"):
            if not vt:
                report.add("ERROR", "UDIM_VT_DISABLED", f"UDIM Mask texture '{tname}' must have VirtualTextureStreaming=True.")
            if effective_srgb:
                report.add("ERROR", "UDIM_MASK_SRGB", f"Linear mask texture '{tname}' must have SRGB=False.")
            if pfs and "PF_DXT1" not in pfs:
                report.add("WARNING", "UDIM_MASK_FORMAT", f"Mask texture '{tname}' has unexpected pixel format {pfs} (expected PF_DXT1).")
        elif tname.endswith("_NO"):
            if not vt:
                report.add("ERROR", "UDIM_VT_DISABLED", f"UDIM Normal+AO texture '{tname}' must have VirtualTextureStreaming=True.")
            if effective_srgb:
                report.add("ERROR", "UDIM_NO_SRGB", f"Normal+AO texture '{tname}' must have SRGB=False.")
            if pfs and "PF_BC7" not in pfs:
                report.add(
                    "ERROR",
                    "UDIM_NO_FORMAT",
                    f"Normal+AO texture '{tname}' pixel format is {pfs} (AC8 requires PF_BC7 / TC_BC7 Linear, NOT BC5!).",
                )


def decode_ref_skeleton(raw: bytes, name_map: list[str], expected_count: int) -> tuple[list[tuple[str, int]], list[tuple[float, ...]]] | None:
    for pos in range(len(raw) - 16):
        if struct.unpack_from("<i", raw, pos)[0] == expected_count:
            off = pos + 4
            if off + expected_count * 12 + 4 > len(raw):
                continue
            bones: list[tuple[str, int]] = []
            ok = True
            for bi in range(expected_count):
                n_idx, n_num, p_idx = struct.unpack_from("<iii", raw, off + bi * 12)
                if not (0 <= n_idx < len(name_map)) or not (-1 <= p_idx < expected_count):
                    ok = False
                    break
                bname = name_map[n_idx] if n_num == 0 else f"{name_map[n_idx]}_{n_num - 1}"
                bones.append((bname, p_idx))
            if ok and bones[0][0] == "BN_Body":
                pose_off = off + expected_count * 12 + 4
                if pose_off + expected_count * 80 <= len(raw):
                    poses = [struct.unpack_from("<4d3d3d", raw, pose_off + bi * 80) for bi in range(expected_count)]
                    return bones, poses
    return None


def validate_skeletal_mesh_export(
    exp: dict[str, Any],
    imports: list[dict[str, Any]],
    name_map: list[str],
    gt_skeleton_path: Path | None,
    report: ValidationReport,
) -> None:
    data = exp.get("Data")
    if not isinstance(data, list):
        return

    skel_idx = get_prop_val(data, "Skeleton")
    if isinstance(skel_idx, int) and skel_idx < 0 and -skel_idx <= len(imports):
        simp = imports[-skel_idx - 1]
        report.metrics["sk_skeleton"] = f"{simp.get('ClassName')}:{simp.get('ObjectName')}"
        if simp.get("ClassName") != "Skeleton":
            report.add("ERROR", "SK_SKELETON_CLASS", f"Skeleton property points to class '{simp.get('ClassName')}' (expected 'Skeleton').")
    else:
        report.add("ERROR", "SK_MISSING_SKELETON", f"SkeletalMesh '{exp.get('ObjectName')}' has missing Skeleton import.")

    pa_idx = get_prop_val(data, "PhysicsAsset")
    if isinstance(pa_idx, int) and pa_idx < 0 and -pa_idx <= len(imports):
        pimp = imports[-pa_idx - 1]
        report.metrics["sk_physics_asset"] = f"{pimp.get('ClassName')}:{pimp.get('ObjectName')}"
        if pimp.get("ClassName") != "PhysicsAsset":
            report.add("ERROR", "SK_PA_CLASS", f"PhysicsAsset property points to class '{pimp.get('ClassName')}' (expected 'PhysicsAsset').")
    else:
        report.add("WARNING", "SK_MISSING_PA", f"SkeletalMesh '{exp.get('ObjectName')}' has no PhysicsAsset bound.")

    if gt_skeleton_path is not None:
        gt = json.loads(gt_skeleton_path.read_text(encoding="utf-8"))
        gt_exp = next((e for e in gt.get("Exports", []) if str(e.get("ObjectName", "")).startswith("S_PP0026_su47")), None)
        gt_b64 = None
        if gt_exp is not None:
            if isinstance(gt_exp.get("Data"), str):
                gt_b64 = gt_exp["Data"]
            elif isinstance(gt_exp.get("Extras"), str):
                gt_b64 = gt_exp["Extras"]
        if gt_b64 is None:
            report.add("ERROR", "GT_SKELETON_INVALID", f"Could not find RawExport/Extras Skeleton data in {gt_skeleton_path}.")
            return
        gt_raw = base64.b64decode(gt_b64)
        expected_count = 46 if "GearOn" in str(gt_exp.get("ObjectName", "")) else 55
        gt_decoded = decode_ref_skeleton(gt_raw, gt.get("NameMap", []), expected_count)
        if gt_decoded is None:
            report.add("ERROR", "GT_SKELETON_DECODE", f"Failed to decode {expected_count}-bone ReferenceSkeleton from {gt_skeleton_path}.")
            return
        gt_bones, gt_poses = gt_decoded

        sk_extras = exp.get("Extras")
        sk_raw = base64.b64decode(sk_extras) if isinstance(sk_extras, str) else b""
        sk_decoded = decode_ref_skeleton(sk_raw, name_map, expected_count)
        if sk_decoded is None:
            report.add("ERROR", "SK_REFSKEL_DECODE", f"Could not decode {expected_count}-bone ReferenceSkeleton from SkeletalMesh Extras.")
            return
        sk_bones, sk_poses = sk_decoded

        max_pos_err = 0.0
        max_ang_err = 0.0
        worst_pos = ""
        worst_ang = ""
        for i, ((bn1, p1), pose1, (bn2, p2), pose2) in enumerate(zip(gt_bones, gt_poses, sk_bones, sk_poses)):
            if bn1 != bn2 or p1 != p2:
                report.add("ERROR", "SK_BONE_MISMATCH", f"Bone[{i}] mismatch: {(bn2, p2)} vs ground truth {(bn1, p1)}.")
                return
            qx1, qy1, qz1, qw1, tx1, ty1, tz1, *_ = pose1
            qx2, qy2, qz2, qw2, tx2, ty2, tz2, *_ = pose2
            pe = math.sqrt((tx1 - tx2) ** 2 + (ty1 - ty2) ** 2 + (tz1 - tz2) ** 2)
            dot = min(1.0, max(-1.0, abs(qx1 * qx2 + qy1 * qy2 + qz1 * qz2 + qw1 * qw2)))
            ae = math.degrees(2.0 * math.acos(dot))
            if pe > max_pos_err:
                max_pos_err, worst_pos = pe, bn1
            if ae > max_ang_err:
                max_ang_err, worst_ang = ae, bn1
            if i == 0:
                report.metrics["bn_body_pos_err_cm"] = round(pe, 6)
                report.metrics["bn_body_ang_err_deg"] = round(ae, 6)

        report.metrics["refskel_max_pos_err_cm"] = round(max_pos_err, 6)
        report.metrics["refskel_max_ang_err_deg"] = round(max_ang_err, 6)
        report.metrics["refskel_worst_pos_bone"] = worst_pos
        report.metrics["refskel_worst_ang_bone"] = worst_ang
        if max_pos_err >= 0.01 or max_ang_err >= 0.01:
            report.add(
                "ERROR",
                "SK_REFPOSE_ERROR",
                f"ReferenceSkeleton drift exceeds 0.01 threshold: max_pos={max_pos_err:.6f}cm ({worst_pos}), max_ang={max_ang_err:.6f}deg ({worst_ang}).",
            )
        else:
            report.add(
                "INFO",
                "SK_REFPOSE_EXACT",
                f"All {expected_count} RefBonePoses match AC8 ground truth (max_pos={max_pos_err:.6f}cm, max_ang={max_ang_err:.6f}deg).",
            )


def _flatten_props(props: list[Any], prefix: str = "") -> dict[str, Any]:
    """Flatten UAssetGUI property lists into dotted paths -> leaf scalar/string values for baseline diffing."""
    out: dict[str, Any] = {}
    for idx, item in enumerate(props):
        if not isinstance(item, dict):
            out[f"{prefix}[{idx}]"] = item
            continue
        name = item.get("Name") or f"[{idx}]"
        key = f"{prefix}.{name}" if prefix else str(name)
        val = item.get("Value")
        if isinstance(val, list):
            if val and all(isinstance(x, dict) and "Value" in x for x in val):
                # Array of structs or struct fields
                if any(x.get("Name") is None or x.get("Name") == "" or str(x.get("Name")).isdigit() for x in val):
                    for ai, elem in enumerate(val):
                        elem_val = elem.get("Value")
                        if isinstance(elem_val, list):
                            out.update(_flatten_props(elem_val, f"{key}[{ai}]"))
                        else:
                            out[f"{key}[{ai}]"] = elem_val
                else:
                    out.update(_flatten_props(val, key))
            else:
                out[key] = val
        else:
            out[key] = val
    return out


def compare_with_baseline(
    edited: dict[str, Any], baseline: dict[str, Any], report: ValidationReport
) -> None:
    """Compare edited UAssetGUI JSON against vanilla baseline to ensure structural preservation & audit edits."""
    ed_exps = edited.get("Exports", [])
    bl_exps = baseline.get("Exports", [])
    if len(ed_exps) != len(bl_exps):
        report.add(
            "ERROR",
            "BASELINE_EXPORT_COUNT_CHANGED",
            f"Export count changed from {len(bl_exps)} (baseline) to {len(ed_exps)} (edited).",
        )
        return

    diffs: list[str] = []
    for ei, (e_ed, e_bl) in enumerate(zip(ed_exps, bl_exps)):
        if e_ed.get("ObjectName") != e_bl.get("ObjectName"):
            report.add(
                "ERROR",
                "BASELINE_EXPORT_NAME_CHANGED",
                f"Export[{ei}] name changed: {e_bl.get('ObjectName')!r} -> {e_ed.get('ObjectName')!r}.",
            )
        if isinstance(e_bl.get("Table"), dict) and isinstance(e_ed.get("Table"), dict):
            bl_rows = {r["Name"]: r for r in e_bl["Table"].get("Data", []) if isinstance(r, dict) and "Name" in r}
            ed_rows = {r["Name"]: r for r in e_ed["Table"].get("Data", []) if isinstance(r, dict) and "Name" in r}
            missing_rows = sorted(set(bl_rows) - set(ed_rows))
            added_rows = sorted(set(ed_rows) - set(bl_rows))
            if missing_rows:
                report.add("ERROR", "BASELINE_ROWS_DELETED", f"Deleted baseline DataTable rows: {missing_rows[:10]}")
            if added_rows:
                report.add("WARNING", "BASELINE_ROWS_ADDED", f"Added new DataTable rows: {added_rows[:10]}")
            for rname in sorted(set(bl_rows) & set(ed_rows)):
                bl_flat = _flatten_props(bl_rows[rname].get("Value", []), rname)
                ed_flat = _flatten_props(ed_rows[rname].get("Value", []), rname)
                missing_keys = sorted(set(bl_flat) - set(ed_flat))
                added_keys = sorted(set(ed_flat) - set(bl_flat))
                if missing_keys:
                    report.add(
                        "ERROR",
                        "BASELINE_FIELDS_REMOVED",
                        f"Row '{rname}' lost {len(missing_keys)} field/array element(s): {missing_keys[:8]}",
                    )
                if added_keys:
                    report.add(
                        "ERROR",
                        "BASELINE_FIELDS_ADDED",
                        f"Row '{rname}' gained {len(added_keys)} unexpected field/array element(s): {added_keys[:8]}",
                    )
                for k in sorted(set(bl_flat) & set(ed_flat)):
                    if bl_flat[k] != ed_flat[k]:
                        diffs.append(f"{k}: {bl_flat[k]!r} -> {ed_flat[k]!r}")

    report.metrics["baseline_diff_count"] = len(diffs)
    report.metrics["baseline_diff_sample"] = diffs[:25]
    report.add(
        "INFO",
        "BASELINE_DIFF_SUMMARY",
        f"Compared against baseline: {len(diffs)} value change(s) detected with 0 structural breakages."
        if report.passed
        else f"Compared against baseline: {len(diffs)} value change(s) detected (see errors above).",
    )


def validate_uasset_json_data(
    data: Any,
    target_label: str,
    baseline_data: Any | None = None,
    gt_skeleton_path: Path | None = None,
    forbid_raw_exports: bool = False,
    udim_strict: bool = False,
) -> ValidationReport:
    """Validate parsed UAssetGUI or FModel JSON object."""
    # FModel JSON format: top-level list of export objects
    if isinstance(data, list):
        report = ValidationReport(target=target_label, asset_format="fmodel")
        report.metrics["export_count"] = len(data)
        if not data:
            report.add("ERROR", "FMODEL_EMPTY", "FModel JSON export list is empty.")
            return report
        counters = {"unknown_props": 0, "nan_inf": 0}
        scan_properties_recursive(data, "$", 0, len(data), report, counters)
        report.add("INFO", "FMODEL_PARSED", f"Validated FModel JSON with {len(data)} top-level object(s).")
        return report

    if not isinstance(data, dict):
        report = ValidationReport(target=target_label, asset_format="unknown")
        report.add("ERROR", "INVALID_JSON_ROOT", f"Expected JSON dict or list, got {type(data).__name__}.")
        return report

    report = ValidationReport(target=target_label, asset_format="uassetgui")

    for req_key in ("NameMap", "Imports", "Exports"):
        if req_key not in data or not isinstance(data[req_key], list):
            report.add("ERROR", "MISSING_TOP_LEVEL_KEY", f"Missing or non-list top-level key '{req_key}'.")
    if not report.passed:
        return report

    name_map: list[str] = data["NameMap"]
    imports: list[dict[str, Any]] = data["Imports"]
    exports: list[dict[str, Any]] = data["Exports"]

    report.metrics["namemap_count"] = len(name_map)
    report.metrics["import_count"] = len(imports)
    report.metrics["export_count"] = len(exports)

    if len(exports) == 0:
        report.add("ERROR", "NO_EXPORTS", "UAsset has 0 Exports.")

    # NameMap sanity
    if len(set(name_map)) != len(name_map):
        report.add("WARNING", "NAMEMAP_DUPLICATES", f"NameMap contains {len(name_map) - len(set(name_map))} duplicate string(s).")

    # ImportMap bounds & cycles
    for i, imp in enumerate(imports, 1):
        if not isinstance(imp, dict):
            report.add("ERROR", "IMPORT_INVALID", f"Import[-{i}] is not an object.")
            continue
        check_fpackage_index(imp.get("OuterIndex", 0), len(imports), len(exports), f"Import[-{i}].OuterIndex", report)
        if not imp.get("ObjectName"):
            report.add("ERROR", "IMPORT_EMPTY_NAME", f"Import[-{i}] has empty ObjectName.")
        if not imp.get("ClassName"):
            report.add("ERROR", "IMPORT_EMPTY_CLASS", f"Import[-{i}] has empty ClassName.")
    detect_outer_cycles(imports, is_import=True, report=report)

    # ExportMap bounds, cycles & recursive property validation
    counters = {"unknown_props": 0, "nan_inf": 0}
    raw_exports = 0
    for i, exp in enumerate(exports, 1):
        if not isinstance(exp, dict):
            report.add("ERROR", "EXPORT_INVALID", f"Export[{i}] is not an object.")
            continue
        ename = str(exp.get("ObjectName", f"<export_{i}>"))
        etype = str(exp.get("$type", ""))

        for idx_field in ("ClassIndex", "SuperIndex", "TemplateIndex", "OuterIndex"):
            check_fpackage_index(exp.get(idx_field, 0), len(imports), len(exports), f"Export[{i}]({ename}).{idx_field}", report)

        if "RawExport" in etype:
            raw_exports += 1
            if forbid_raw_exports:
                report.add("ERROR", "RAW_EXPORT_FOUND", f"Export[{i}] '{ename}' is a RawExport (deserialization failed or unsupported class).")
            else:
                # Skeleton/Socket RawExports are expected in AC8 S_PP0026_su47*.json
                is_known_skel_raw = ename.startswith(("S_PP0026", "SkeletalMeshSocket", "AnimCurveMetaData"))
                sev = "INFO" if is_known_skel_raw else "WARNING"
                report.add(sev, "RAW_EXPORT_FOUND", f"Export[{i}] '{ename}' is a RawExport.")
            continue

        # Scan Export Data & Table
        if isinstance(exp.get("Data"), list):
            scan_properties_recursive(exp["Data"], f"Export[{i}]({ename}).Data", len(imports), len(exports), report, counters)
        if isinstance(exp.get("Table"), dict):
            scan_properties_recursive(exp["Table"].get("Data", []), f"Export[{i}]({ename}).Table", len(imports), len(exports), report, counters)

        # Class-specific checks
        class_idx = exp.get("ClassIndex", 0)
        class_name = ""
        if isinstance(class_idx, int) and class_idx < 0 and -class_idx <= len(imports):
            class_name = str(imports[-class_idx - 1].get("ObjectName", ""))

        if "DataTableExport" in etype or class_name == "DataTable":
            validate_datatable_export(exp, report)
        elif class_name == "MaterialInstanceConstant":
            validate_material_instance_export(exp, imports, report)
        elif class_name == "Texture2D":
            validate_texture2d_export(exp, name_map, udim_strict=udim_strict, report=report)
        elif class_name == "SkeletalMesh":
            validate_skeletal_mesh_export(exp, imports, name_map, gt_skeleton_path=gt_skeleton_path, report=report)

    detect_outer_cycles(exports, is_import=False, report=report)
    report.metrics["unknown_properties"] = counters["unknown_props"]
    report.metrics["nan_inf_values"] = counters["nan_inf"]
    report.metrics["raw_exports"] = raw_exports

    if baseline_data is not None:
        if isinstance(baseline_data, dict):
            compare_with_baseline(data, baseline_data, report)
        else:
            report.add("ERROR", "BASELINE_INVALID", "Baseline JSON must be a UAssetGUI JSON object.")

    return report


def print_report(report: ValidationReport) -> None:
    status = "PASS" if report.passed else "FAIL"
    print("=" * 72)
    print(f"[UASSET JSON CHECK] {status} | target={report.target} | format={report.asset_format}")
    print(f"  Errors: {len(report.errors)} | Warnings: {len(report.warnings)} | Infos: {len(report.infos)}")
    for k, v in report.metrics.items():
        if k == "baseline_diff_sample":
            if v:
                print(f"  - {k} (showing {len(v)}):")
                for line in v:
                    print(f"      * {line}")
        else:
            print(f"  - {k}: {v}")
    if report.errors:
        print("\n[ERRORS]")
        for item in report.errors:
            print(f"  [X] ({item.code}) {item.message}")
    if report.warnings:
        print("\n[WARNINGS]")
        for item in report.warnings:
            print(f"  [!] ({item.code}) {item.message}")
    if report.infos:
        print("\n[INFO]")
        for item in report.infos:
            print(f"  [i] ({item.code}) {item.message}")
    print("=" * 72)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate UAssetGUI/FModel JSONs (DataTables, MaterialInstances, Textures, SkeletalMeshes)."
    )
    parser.add_argument("target", help="Path to a .json file or a directory of .json files")
    parser.add_argument("--baseline", help="Optional vanilla baseline UAssetGUI JSON to diff against")
    parser.add_argument(
        "--gt-skeleton",
        help="Optional AC8 ground-truth Skeleton JSON (S_su47.json / S_su47_GearOn.json) for SkeletalMesh RefBonePose audit",
    )
    parser.add_argument("--forbid-raw-exports", action="store_true", help="Treat any RawExport as ERROR")
    parser.add_argument("--udim-strict", action="store_true", help="Strictly enforce AC8 UDIM VT & BC7 rules on Texture2D")
    parser.add_argument("--strict-warnings", action="store_true", help="Return exit code 1 if any WARNING is emitted")
    parser.add_argument("--json-out", help="Optional path to save machine-readable report JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    target_path = Path(args.target)
    if not target_path.exists():
        print(f"Error: target not found: {target_path}", file=sys.stderr)
        return 1

    baseline_data = None
    if args.baseline:
        baseline_data = json.loads(Path(args.baseline).read_text(encoding="utf-8"))

    gt_skel_path = Path(args.gt_skeleton) if args.gt_skeleton else None
    files = sorted(target_path.glob("*.json")) if target_path.is_dir() else [target_path]
    if not files:
        print(f"Error: no .json files found under {target_path}", file=sys.stderr)
        return 1

    all_reports: list[ValidationReport] = []
    exit_code = 0
    for fpath in files:
        try:
            parsed = json.loads(fpath.read_text(encoding="utf-8"))
        except Exception as exc:
            rep = ValidationReport(target=str(fpath), asset_format="unknown")
            rep.add("ERROR", "JSON_PARSE_ERROR", f"Failed to parse JSON: {exc}")
        else:
            rep = validate_uasset_json_data(
                data=parsed,
                target_label=str(fpath),
                baseline_data=baseline_data,
                gt_skeleton_path=gt_skel_path,
                forbid_raw_exports=args.forbid_raw_exports,
                udim_strict=args.udim_strict,
            )
        all_reports.append(rep)
        print_report(rep)
        if not rep.passed or (args.strict_warnings and rep.warnings):
            exit_code = 1

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        payload = all_reports[0].to_dict() if len(all_reports) == 1 else [r.to_dict() for r in all_reports]
        out_p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
