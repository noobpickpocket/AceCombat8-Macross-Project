"""AC8 YF-29 Blender 5.3.0 rigid-skinning & skeleton pre-export validator.

Validates a Blender scene, .blend file, or .fbx file against the locked
PP0026_su47 donor skeleton contract (docs/donor_bones.json) and material/scale
rules before exporting to UE 5.4.4.

Usage (CLI with Blender 5.3.0):
  blender --background --factory-startup --python scripts/blender_rig_check.py -- ^
      --input path/to/model.fbx --skeleton body

  # Check an open scene inside Blender GUI (Text Editor -> Run Script):
  # Automatically inspects the active scene when no --input is passed.

  # Optional exact bone-pose diff against AC8 ReferenceSkeleton JSON:
  blender --background --factory-startup --python scripts/blender_rig_check.py -- ^
      --input path/to/model.fbx --skeleton body ^
      --ref-json raw_extracts/json_refs/S_su47.json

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

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DONOR_JSON = REPO_ROOT / "docs" / "donor_bones.json"
DEFAULT_REF_JSONS = {
    "body": REPO_ROOT / "raw_extracts" / "json_refs" / "S_su47.json",
    "gear": REPO_ROOT / "raw_extracts" / "json_refs" / "S_su47_GearOn.json",
}

# Expected BN_Body Blender-space local quaternion for UE5 -90 deg X root bone:
# UE5 RefBonePose q=(qx=-0.70710678, qy=0, qz=0, qw=0.70710678)
# -> Blender bl_q=(w=qw, x=-qx, y=qy, z=-qz) = (0.70710678, 0.70710678, 0, 0)
EXPECTED_BODY_ROOT_BLENDER_QUAT = (math.sqrt(0.5), math.sqrt(0.5), 0.0, 0.0)

# Material slot contracts from docs/material_spec.md
# Scheme A (recommended V1.0 anti-override): slot[0] = "MI_YF29_Body"
# Scheme B (vanilla skin-01 override slot):  slot[0] = "MI_su47_Decal"
EXPECTED_FIRST_MATERIAL_SLOT = {
    "body": "MI_YF29_Body",
    "gear": "MI_su47_Gear",
}
ACCEPTED_FIRST_MATERIAL_SLOTS = {
    "body": ("MI_YF29_Body", "MI_su47_Decal"),
    "gear": ("MI_su47_Gear", "MI_YF29_Gear", "MI_YF29_Body"),
}
KNOWN_VALID_MATERIAL_SLOTS = {
    "body": {
        "MI_YF29_Body",
        "MI_YF29_Glass",
        "MI_YF29_WingtipBurner",
        "MI_su47_Decal",
        "MI_su47_Glass",
        "MI_su47_Canopy1",
        "MI_su47_Canopy2",
        "MI_su47_Emissive",
    },
    "gear": {
        "MI_su47_Gear",
        "MI_YF29_Gear",
        "MI_YF29_Body",
        "MI_su47_Glass",
        "MI_YF29_Glass",
        "MI_su47_Decal",
    },
}

# Runway ground plane from donor GearOn tires (cm)
RUNWAY_TIRE_Z_CM = -297.80


@dataclass
class Issue:
    severity: str  # "ERROR" | "WARNING" | "INFO"
    code: str
    message: str


@dataclass
class CheckReport:
    target: str
    skeleton_kind: str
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
            "skeleton_kind": self.skeleton_kind,
            "passed": self.passed,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "errors": [asdict(i) for i in self.errors],
            "warnings": [asdict(i) for i in self.warnings],
            "infos": [asdict(i) for i in self.infos],
            "metrics": self.metrics,
        }


def quat_angle_deg(q1: tuple[float, float, float, float], q2: tuple[float, float, float, float]) -> float:
    """Return smallest rotation angle in degrees between two (w, x, y, z) quaternions."""
    n1 = math.sqrt(sum(c * c for c in q1)) or 1.0
    n2 = math.sqrt(sum(c * c for c in q2)) or 1.0
    dot = sum((a / n1) * (b / n2) for a, b in zip(q1, q2))
    dot = min(1.0, max(-1.0, abs(dot)))
    return math.degrees(2.0 * math.acos(dot))


def vec_dist(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def is_close_vec(
    actual: tuple[float, float, float],
    expected: tuple[float, float, float],
    tol: float = 1e-3,
) -> bool:
    return all(abs(a - b) <= tol for a, b in zip(actual, expected))


def load_donor_contract(donor_json_path: Path, skeleton_kind: str) -> dict[str, Any]:
    data = json.loads(donor_json_path.read_text(encoding="utf-8"))
    key = "body_skeleton" if skeleton_kind == "body" else "gear_skeleton"
    if key not in data:
        raise KeyError(f"Missing '{key}' in {donor_json_path}")
    return data[key]


def load_ground_truth_blender_bones(
    ref_json_path: Path, expected_count: int
) -> dict[str, tuple[str | None, tuple[float, float, float], tuple[float, float, float, float]]]:
    """Decode UE5 binary ReferenceSkeleton into Blender-space (parent, world_pos_cm, world_quat_wxyz)."""
    data = json.loads(ref_json_path.read_text(encoding="utf-8"))
    nmap = data["NameMap"]
    skel_exp = next(e for e in data["Exports"] if e["ObjectName"].startswith("S_PP0026_su47"))
    blob_b64 = skel_exp["Data"] if isinstance(skel_exp.get("Data"), str) else skel_exp["Extras"]
    raw = base64.b64decode(blob_b64)

    bones: list[tuple[str, int]] | None = None
    poses: list[tuple[float, ...]] | None = None
    for pos in range(len(raw) - 16):
        if struct.unpack_from("<i", raw, pos)[0] == expected_count:
            off = pos + 4
            if off + expected_count * 12 + 4 > len(raw):
                continue
            cand: list[tuple[str, int]] = []
            ok = True
            for bi in range(expected_count):
                n_idx, n_num, p_idx = struct.unpack_from("<iii", raw, off + bi * 12)
                if not (0 <= n_idx < len(nmap)) or not (-1 <= p_idx < expected_count):
                    ok = False
                    break
                bname = nmap[n_idx] if n_num == 0 else f"{nmap[n_idx]}_{n_num - 1}"
                cand.append((bname, p_idx))
            if ok and cand[0][0] == "BN_Body":
                pose_off = off + expected_count * 12 + 4
                poses = [struct.unpack_from("<4d3d3d", raw, pose_off + bi * 80) for bi in range(expected_count)]
                bones = cand
                break

    if bones is None or poses is None:
        raise RuntimeError(f"Could not decode {expected_count}-bone ReferenceSkeleton from {ref_json_path}")

    def q_mul(
        a: tuple[float, float, float, float], b: tuple[float, float, float, float]
    ) -> tuple[float, float, float, float]:
        aw, ax, ay, az = a
        bw, bx, by, bz = b
        return (
            aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
        )

    def q_rot_vec(
        q: tuple[float, float, float, float], v: tuple[float, float, float]
    ) -> tuple[float, float, float]:
        qw, qx, qy, qz = q
        vx, vy, vz = v
        tx = 2.0 * (qy * vz - qz * vy)
        ty = 2.0 * (qz * vx - qx * vz)
        tz = 2.0 * (qx * vy - qy * vx)
        return (
            vx + qw * tx + (qy * tz - qz * ty),
            vy + qw * ty + (qz * tx - qx * tz),
            vz + qw * tz + (qx * ty - qy * tx),
        )

    world_pos: list[tuple[float, float, float]] = []
    world_quat: list[tuple[float, float, float, float]] = []
    result: dict[str, tuple[str | None, tuple[float, float, float], tuple[float, float, float, float]]] = {}

    for idx, ((bname, pidx), pose) in enumerate(zip(bones, poses)):
        qx, qy, qz, qw, tx, ty, tz, *_ = pose
        bl_t = (tx, -ty, tz)
        bl_q = (qw, -qx, qy, -qz)
        qn = math.sqrt(sum(c * c for c in bl_q)) or 1.0
        bl_q = tuple(c / qn for c in bl_q)  # type: ignore[assignment]
        if pidx < 0:
            wp = bl_t
            wq = bl_q
            pname = None
        else:
            ppos = world_pos[pidx]
            pq = world_quat[pidx]
            rt = q_rot_vec(pq, bl_t)
            wp = (ppos[0] + rt[0], ppos[1] + rt[1], ppos[2] + rt[2])
            wq = q_mul(pq, bl_q)
            pname = bones[pidx][0]
        world_pos.append(wp)
        world_quat.append(wq)
        result[bname] = (pname, wp, wq)
    return result


def validate_rig_snapshot(
    snapshot: dict[str, Any],
    donor_contract: dict[str, Any],
    skeleton_kind: str,
    target_label: str,
    gt_bones: dict[str, tuple[str | None, tuple[float, float, float], tuple[float, float, float, float]]] | None = None,
    allow_soft_weights: bool = False,
    strict_material_slots: bool = False,
    pos_tol_cm: float = 0.05,
    ang_tol_deg: float = 0.15,
) -> CheckReport:
    """Pure-Python validation core (unit-testable without Blender)."""
    report = CheckReport(target=target_label, skeleton_kind=skeleton_kind)

    # 1. Scene units
    unit_scale = snapshot.get("unit_scale")
    if unit_scale is not None and abs(unit_scale - 0.01) > 1e-4:
        report.add(
            "WARNING",
            "SCENE_UNIT_SCALE",
            f"Scene unit scale_length is {unit_scale} (expected 0.01 cm for UE 5.4.4).",
        )

    # 2. Armature existence, naming & transform
    armatures = snapshot.get("armatures", [])
    if len(armatures) == 0:
        report.add("ERROR", "NO_ARMATURE", "No Armature object found in scene/file.")
        return report
    if len(armatures) > 1:
        report.add(
            "ERROR",
            "MULTIPLE_ARMATURES",
            f"Found {len(armatures)} Armatures ({[a['name'] for a in armatures]}); expected exactly 1.",
        )

    arm = armatures[0]
    if arm["name"] != "Armature":
        report.add(
            "ERROR",
            "ARMATURE_NAME",
            f"Armature object is named '{arm['name']}' (must be 'Armature' so UE5 strips container without extra root bone).",
        )
    if not is_close_vec(tuple(arm["location"]), (0.0, 0.0, 0.0)):
        report.add("ERROR", "ARMATURE_LOCATION", f"Armature location not zeroed: {arm['location']}")
    if not is_close_vec(tuple(arm["rotation_euler"]), (0.0, 0.0, 0.0)):
        report.add("ERROR", "ARMATURE_ROTATION", f"Armature rotation not zeroed: {arm['rotation_euler']}")
    if not is_close_vec(tuple(arm["scale"]), (1.0, 1.0, 1.0)):
        report.add(
            "ERROR",
            "ARMATURE_SCALE",
            f"Armature scale is {arm['scale']} (must be (1, 1, 1); e.g. 100.0 indicates meter/cm mismatch).",
        )

    # 3. Bone contract validation
    expected_bones = donor_contract["bones"]
    expected_by_name = {b["name"]: b["parent_name"] for b in expected_bones}
    expected_count = donor_contract["bone_count"]

    actual_bones = arm.get("bones", [])
    actual_by_name: dict[str, dict[str, Any]] = {}
    dup_bones: list[str] = []
    leaf_bones: list[str] = []
    for b in actual_bones:
        bn = b["name"]
        if bn in actual_by_name:
            dup_bones.append(bn)
        actual_by_name[bn] = b
        if bn.endswith("_end") or bn.endswith("_End") or ".00" in bn:
            leaf_bones.append(bn)

    report.metrics["bone_count"] = len(actual_bones)
    report.metrics["expected_bone_count"] = expected_count

    if dup_bones:
        report.add("ERROR", "DUPLICATE_BONES", f"Duplicate bone names: {dup_bones}")
    if leaf_bones:
        report.add(
            "ERROR",
            "LEAF_OR_SUFFIX_BONES",
            f"Found forbidden leaf/duplicate-suffix bones (export with add_leaf_bones=False): {leaf_bones[:10]}",
        )
    if len(actual_bones) != expected_count:
        report.add(
            "ERROR",
            "BONE_COUNT_MISMATCH",
            f"Armature has {len(actual_bones)} bones; expected exactly {expected_count} for '{skeleton_kind}'.",
        )

    if actual_bones:
        root_bones = [b for b in actual_bones if b.get("parent_name") is None]
        if len(root_bones) != 1 or root_bones[0]["name"] != "BN_Body":
            report.add(
                "ERROR",
                "ROOT_BONE_INVALID",
                f"Expected single root bone 'BN_Body', found roots: {[b['name'] for b in root_bones]}",
            )
        else:
            root_q = tuple(root_bones[0]["quat_wxyz"])
            root_ang = quat_angle_deg(root_q, EXPECTED_BODY_ROOT_BLENDER_QUAT)
            report.metrics["root_bone_angle_err_deg"] = round(root_ang, 5)
            if root_ang > ang_tol_deg:
                report.add(
                    "ERROR",
                    "ROOT_BONE_ORIENTATION",
                    f"BN_Body orientation error is {root_ang:.3f} deg (q={tuple(round(x,5) for x in root_q)} vs expected {tuple(round(x,5) for x in EXPECTED_BODY_ROOT_BLENDER_QUAT)}). "
                    "Likely unfixed FModel glTF armature (causes 90 deg roll/flip in AC8) — re-rig onto art_source/su47_refs/SK_PP0026_su47*_ref.blend!",
                )

    missing_bones = sorted(set(expected_by_name) - set(actual_by_name))
    extra_bones = sorted(set(actual_by_name) - set(expected_by_name))
    if missing_bones:
        report.add("ERROR", "MISSING_BONES", f"Missing {len(missing_bones)} donor bone(s): {missing_bones[:15]}")
    if extra_bones:
        report.add("ERROR", "EXTRA_BONES", f"Found {len(extra_bones)} non-donor bone(s): {extra_bones[:15]}")

    parent_mismatches: list[str] = []
    for bn, exp_parent in expected_by_name.items():
        if bn in actual_by_name:
            act_parent = actual_by_name[bn].get("parent_name")
            if act_parent != exp_parent:
                parent_mismatches.append(f"{bn}: actual={act_parent!r} vs expected={exp_parent!r}")
    if parent_mismatches:
        report.add(
            "ERROR",
            "BONE_PARENT_MISMATCH",
            f"Found {len(parent_mismatches)} parent hierarchy mismatch(es): {parent_mismatches[:10]}",
        )

    # Optional full 55/46-bone pose diff against AC8 ground-truth ReferenceSkeleton
    if gt_bones:
        max_pos_err = 0.0
        max_ang_err = 0.0
        worst_pos_b = ""
        worst_ang_b = ""
        pose_bad: list[str] = []
        for bn, (_, gt_t, gt_q) in gt_bones.items():
            if bn not in actual_by_name:
                continue
            ab = actual_by_name[bn]
            pe = vec_dist(tuple(ab["head_local"]), gt_t)
            ae = quat_angle_deg(tuple(ab["quat_wxyz"]), gt_q)
            if pe > max_pos_err:
                max_pos_err, worst_pos_b = pe, bn
            if ae > max_ang_err:
                max_ang_err, worst_ang_b = ae, bn
            if pe > pos_tol_cm or ae > ang_tol_deg:
                pose_bad.append(f"{bn}(pos={pe:.3f}cm,ang={ae:.3f}deg)")
        report.metrics["gt_max_pos_err_cm"] = round(max_pos_err, 5)
        report.metrics["gt_max_ang_err_deg"] = round(max_ang_err, 5)
        report.metrics["gt_worst_pos_bone"] = worst_pos_b
        report.metrics["gt_worst_ang_bone"] = worst_ang_b
        if pose_bad:
            report.add(
                "ERROR",
                "BONE_POSE_DRIFT",
                f"{len(pose_bad)} bone(s) exceed ground-truth tolerance ({pos_tol_cm}cm/{ang_tol_deg}deg): {pose_bad[:8]}",
            )
        else:
            report.add(
                "INFO",
                "BONE_POSE_EXACT",
                f"All matched bones align with AC8 ReferenceSkeleton (max_pos={max_pos_err:.5f}cm, max_ang={max_ang_err:.5f}deg).",
            )

    # 4. Mesh checks
    meshes = snapshot.get("meshes", [])
    if not meshes:
        report.add("ERROR", "NO_MESH", "No Mesh object found in scene/file.")
        return report

    total_verts = 0
    total_polys = 0
    all_min = [math.inf, math.inf, math.inf]
    all_max = [-math.inf, -math.inf, -math.inf]
    bone_vert_totals: dict[str, int] = {}

    for m in meshes:
        mname = m["name"]
        vcount = m["vertex_count"]
        pcount = m["poly_count"]
        total_verts += vcount
        total_polys += pcount

        if not is_close_vec(tuple(m["location"]), (0.0, 0.0, 0.0)):
            report.add("ERROR", "MESH_LOCATION", f"Mesh '{mname}' location not zeroed: {m['location']}")
        if not is_close_vec(tuple(m["rotation_euler"]), (0.0, 0.0, 0.0)):
            report.add("ERROR", "MESH_ROTATION", f"Mesh '{mname}' rotation not zeroed: {m['rotation_euler']}")
        if not is_close_vec(tuple(m["scale"]), (1.0, 1.0, 1.0)):
            report.add("ERROR", "MESH_SCALE", f"Mesh '{mname}' scale not (1,1,1): {m['scale']}")

        if m.get("parent_name") != arm["name"]:
            report.add(
                "WARNING",
                "MESH_PARENT",
                f"Mesh '{mname}' parent is {m.get('parent_name')!r} (expected {arm['name']!r}).",
            )
        if arm["name"] not in m.get("armature_modifiers", []):
            report.add(
                "ERROR",
                "MISSING_ARMATURE_MODIFIER",
                f"Mesh '{mname}' lacks an ARMATURE modifier targeting '{arm['name']}'.",
            )

        if m.get("nan_vertices", 0) > 0:
            report.add("ERROR", "NAN_VERTICES", f"Mesh '{mname}' contains {m['nan_vertices']} NaN/Inf vertices.")

        # Vertex groups & rigid 1.0 weights
        vgs = m.get("vertex_groups", [])
        invalid_vgs = sorted(set(vgs) - set(expected_by_name))
        if invalid_vgs:
            # Check case-only mistakes for helpful feedback
            lower_map = {k.lower(): k for k in expected_by_name}
            hints = [f"{g} (did you mean {lower_map[g.lower()]}?)" if g.lower() in lower_map else g for g in invalid_vgs[:10]]
            report.add(
                "ERROR",
                "INVALID_VERTEX_GROUPS",
                f"Mesh '{mname}' has {len(invalid_vgs)} vertex group(s) not in donor skeleton: {hints}",
            )

        unweighted = m.get("unweighted_verts", 0)
        if unweighted > 0:
            report.add(
                "ERROR",
                "UNWEIGHTED_VERTICES",
                f"Mesh '{mname}' has {unweighted}/{vcount} vertex/vertices with zero skin weight.",
            )

        multi_bone = m.get("multi_bone_verts", 0)
        non_unit = m.get("non_unit_weight_verts", 0)
        if multi_bone > 0 or non_unit > 0:
            sev = "WARNING" if allow_soft_weights else "ERROR"
            report.add(
                sev,
                "NON_RIGID_WEIGHTS",
                f"Mesh '{mname}' violates 100% rigid 1.0 weight contract: multi_bone_verts={multi_bone}, non_unit_weight_verts={non_unit}.",
            )

        zero_entries = m.get("zero_weight_entries", 0)
        if zero_entries > 0:
            report.add(
                "WARNING",
                "ZERO_WEIGHT_ENTRIES",
                f"Mesh '{mname}' has {zero_entries} zero-weight vertex group assignments (run Clean Vertex Groups).",
            )

        for bn, cnt in m.get("bone_vert_counts", {}).items():
            bone_vert_totals[bn] = bone_vert_totals.get(bn, 0) + cnt

        # Material slots
        slots = m.get("material_slots", [])
        if not slots:
            report.add("ERROR", "NO_MATERIAL_SLOTS", f"Mesh '{mname}' has 0 material slots.")
        else:
            accepted_first = ACCEPTED_FIRST_MATERIAL_SLOTS[skeleton_kind]
            if slots[0] not in accepted_first:
                sev = "ERROR" if strict_material_slots else "WARNING"
                report.add(
                    sev,
                    "MATERIAL_SLOT0_NAME",
                    f"Mesh '{mname}' slot[0] is '{slots[0]}' (accepted contract: {list(accepted_first)}).",
                )
            elif skeleton_kind == "body" and slots[0] == "MI_su47_Decal":
                report.add(
                    "INFO",
                    "SKIN_SLOT_OVERRIDE_NOTE",
                    f"Mesh '{mname}' slot[0] uses vanilla 'MI_su47_Decal' (Scheme B: dynamically overridden by AC8 skin system to MI_PP0026_su47_001_Decal; prefer 'MI_YF29_Body' for Scheme A single-skin lock).",
                )
            unknown_slots = [s for s in slots if s not in KNOWN_VALID_MATERIAL_SLOTS[skeleton_kind]]
            if unknown_slots:
                sev = "ERROR" if strict_material_slots else "INFO"
                report.add(
                    sev,
                    "NON_CONTRACT_MATERIAL_SLOTS",
                    f"Mesh '{mname}' has non-contract material slot name(s): {unknown_slots}",
                )

        # UVs
        uv_layers = m.get("uv_layers", [])
        if not uv_layers:
            report.add("ERROR", "NO_UV_LAYER", f"Mesh '{mname}' has no UV layer.")
        elif m.get("nan_uvs", 0) > 0:
            report.add("ERROR", "NAN_UVS", f"Mesh '{mname}' has {m['nan_uvs']} NaN/Inf UV coordinates.")

        # Morph targets (body nozzle info)
        if skeleton_kind == "body":
            skeys = set(m.get("shape_keys", []))
            missing_morphs = [k for k in donor_contract.get("morph_targets", []) if k not in skeys]
            if missing_morphs:
                report.add(
                    "INFO",
                    "MISSING_MORPH_TARGETS",
                    f"Mesh '{mname}' does not define optional nozzle morph targets {missing_morphs} (OK for M1/static nozzle; needed in M3+ if animating nozzle petals).",
                )

        # Bounding box accumulation
        bmin = m.get("bbox_min")
        bmax = m.get("bbox_max")
        if bmin and bmax:
            for i in range(3):
                all_min[i] = min(all_min[i], bmin[i])
                all_max[i] = max(all_max[i], bmax[i])

    report.metrics["mesh_count"] = len(meshes)
    report.metrics["total_vertices"] = total_verts
    report.metrics["total_polygons"] = total_polys
    report.metrics["active_bound_bones"] = len(bone_vert_totals)
    report.metrics["top_bound_bones"] = sorted(bone_vert_totals.items(), key=lambda kv: -kv[1])[:12]

    if all(math.isfinite(x) for x in all_min + all_max):
        size = [all_max[i] - all_min[i] for i in range(3)]
        report.metrics["bbox_min_cm"] = [round(x, 2) for x in all_min]
        report.metrics["bbox_max_cm"] = [round(x, 2) for x in all_max]
        report.metrics["bbox_size_cm"] = [round(x, 2) for x in size]

        if skeleton_kind == "body":
            # Sanity-check approximate jet fighter scale in cm (prevents 100x too small/large imports)
            if size[0] < 500.0 or size[0] > 4000.0 or size[1] < 400.0 or size[1] > 3500.0:
                report.add(
                    "ERROR",
                    "BBOX_SCALE_OUT_OF_RANGE",
                    f"Body bounding box size {report.metrics['bbox_size_cm']} cm looks out of fighter-jet scale (expected ~2000x1670x450 cm).",
                )
            if all_min[2] < RUNWAY_TIRE_Z_CM - 5.0:
                report.add(
                    "WARNING",
                    "BELLY_BELOW_RUNWAY",
                    f"Body lowest Z ({all_min[2]:.2f} cm) extends below donor GearOn tire contact ({RUNWAY_TIRE_Z_CM:.2f} cm) — may clip runway!",
                )
            if all_max[0] <= abs(all_min[0]) * 0.5:
                report.add(
                    "WARNING",
                    "NOSE_DIRECTION_SUSPECT",
                    f"Body X extent [{all_min[0]:.1f}, {all_max[0]:.1f}] cm does not look nose-forward (+X).",
                )

    return report


def extract_blender_snapshot(input_path: Path | None, armature_name: str | None = None) -> dict[str, Any]:
    """Extract normalized scene geometry/armature/weight snapshot inside Blender."""
    import bpy  # type: ignore[import-not-found]
    from mathutils import Vector  # type: ignore[import-not-found]

    if input_path is not None:
        ext = input_path.suffix.lower()
        if ext == ".blend":
            bpy.ops.wm.open_mainfile(filepath=str(input_path))
        elif ext == ".fbx":
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.scene.unit_settings.system = "METRIC"
            bpy.context.scene.unit_settings.scale_length = 0.01
            bpy.ops.import_scene.fbx(filepath=str(input_path))
        elif ext in (".glb", ".gltf"):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.scene.unit_settings.system = "METRIC"
            bpy.context.scene.unit_settings.scale_length = 0.01
            bpy.ops.import_scene.gltf(filepath=str(input_path))
        else:
            raise ValueError(f"Unsupported input format: {input_path}")

    arm_objs = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if armature_name:
        arm_objs = [o for o in arm_objs if o.name == armature_name]

    armatures_out = []
    for arm in arm_objs:
        bones_out = []
        for b in arm.data.bones:
            q = b.matrix_local.to_quaternion()
            t = b.matrix_local.translation
            bones_out.append(
                {
                    "name": b.name,
                    "parent_name": b.parent.name if b.parent else None,
                    "head_local": [float(t.x), float(t.y), float(t.z)],
                    "quat_wxyz": [float(q.w), float(q.x), float(q.y), float(q.z)],
                }
            )
        armatures_out.append(
            {
                "name": arm.name,
                "location": [float(x) for x in arm.location],
                "rotation_euler": [float(x) for x in arm.rotation_euler],
                "scale": [float(x) for x in arm.scale],
                "bones": bones_out,
            }
        )

    meshes_out = []
    for m in [o for o in bpy.data.objects if o.type == "MESH"]:
        vg_names = [vg.name for vg in m.vertex_groups]
        vg_by_idx = {vg.index: vg.name for vg in m.vertex_groups}

        unweighted = 0
        multi_bone = 0
        non_unit = 0
        zero_entries = 0
        nan_verts = 0
        bone_vert_counts: dict[str, int] = {}

        bmin = [math.inf, math.inf, math.inf]
        bmax = [-math.inf, -math.inf, -math.inf]
        mw = m.matrix_world

        for v in m.data.vertices:
            wp = mw @ v.co
            if not (math.isfinite(wp.x) and math.isfinite(wp.y) and math.isfinite(wp.z)):
                nan_verts += 1
            else:
                bmin[0] = min(bmin[0], wp.x)
                bmin[1] = min(bmin[1], wp.y)
                bmin[2] = min(bmin[2], wp.z)
                bmax[0] = max(bmax[0], wp.x)
                bmax[1] = max(bmax[1], wp.y)
                bmax[2] = max(bmax[2], wp.z)

            active: list[tuple[int, float]] = []
            for g in v.groups:
                if g.weight <= 1e-6:
                    zero_entries += 1
                else:
                    active.append((g.group, float(g.weight)))

            if not active:
                unweighted += 1
            else:
                if len(active) > 1:
                    multi_bone += 1
                if any(abs(w - 1.0) > 1e-4 for _, w in active):
                    non_unit += 1
                # Count primary bone
                top_gid = max(active, key=lambda item: item[1])[0]
                bname = vg_by_idx.get(top_gid, f"<idx:{top_gid}>")
                bone_vert_counts[bname] = bone_vert_counts.get(bname, 0) + 1

        nan_uvs = 0
        if m.data.uv_layers:
            for uv_layer in m.data.uv_layers:
                for loop_uv in uv_layer.data:
                    if not (math.isfinite(loop_uv.uv.x) and math.isfinite(loop_uv.uv.y)):
                        nan_uvs += 1

        arm_mods = [mod.object.name for mod in m.modifiers if mod.type == "ARMATURE" and mod.object is not None]
        shape_keys = [kb.name for kb in m.data.shape_keys.key_blocks if kb.name != "Basis"] if m.data.shape_keys else []

        meshes_out.append(
            {
                "name": m.name,
                "parent_name": m.parent.name if m.parent else None,
                "location": [float(x) for x in m.location],
                "rotation_euler": [float(x) for x in m.rotation_euler],
                "scale": [float(x) for x in m.scale],
                "vertex_count": len(m.data.vertices),
                "poly_count": len(m.data.polygons),
                "vertex_groups": vg_names,
                "unweighted_verts": unweighted,
                "multi_bone_verts": multi_bone,
                "non_unit_weight_verts": non_unit,
                "zero_weight_entries": zero_entries,
                "nan_vertices": nan_verts,
                "bone_vert_counts": bone_vert_counts,
                "material_slots": [s.name for s in m.material_slots],
                "uv_layers": [u.name for u in m.data.uv_layers],
                "nan_uvs": nan_uvs,
                "armature_modifiers": arm_mods,
                "shape_keys": shape_keys,
                "bbox_min": bmin if all(math.isfinite(x) for x in bmin) else None,
                "bbox_max": bmax if all(math.isfinite(x) for x in bmax) else None,
            }
        )

    return {
        "unit_scale": float(bpy.context.scene.unit_settings.scale_length),
        "armatures": armatures_out,
        "meshes": meshes_out,
    }


def print_report(report: CheckReport) -> None:
    status = "PASS" if report.passed else "FAIL"
    print("=" * 72)
    print(f"[BLENDER RIG CHECK] {status} | target={report.target} | skeleton={report.skeleton_kind}")
    print(f"  Errors: {len(report.errors)} | Warnings: {len(report.warnings)} | Infos: {len(report.infos)}")
    for k, v in report.metrics.items():
        if k == "top_bound_bones":
            summary = ", ".join(f"{bn}:{cnt}" for bn, cnt in v)
            print(f"  - {k}: {summary}")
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


def parse_cli_args(argv: list[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Validate AC8 PP0026_su47 Blender rig before UE 5.4.4 export.")
    parser.add_argument("--input", help="Path to .fbx, .blend, or .glb file (omit to check open Blender scene)")
    parser.add_argument("--skeleton", choices=("body", "gear"), default="body", help="Target donor skeleton contract")
    parser.add_argument("--donor-json", default=str(DEFAULT_DONOR_JSON), help="Path to docs/donor_bones.json")
    parser.add_argument(
        "--ref-json",
        help="Optional path to S_su47.json / S_su47_GearOn.json for full 55/46-bone ReferenceSkeleton pose verification",
    )
    parser.add_argument("--armature", help="Specific Armature object name to check")
    parser.add_argument("--allow-soft-weights", action="store_true", help="Downgrade non-1.0/multi-bone weights to WARNING")
    parser.add_argument("--strict-slots", action="store_true", help="Treat material slot name deviations as ERROR")
    parser.add_argument("--strict-warnings", action="store_true", help="Return exit code 1 if any WARNING is emitted")
    parser.add_argument("--pos-tol", type=float, default=0.05, help="Ground-truth bone position tolerance in cm")
    parser.add_argument("--ang-tol", type=float, default=0.15, help="Ground-truth bone rotation tolerance in deg")
    parser.add_argument("--json-out", help="Optional path to write machine-readable JSON report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_cli_args(sys.argv if argv is None else argv)
    donor_path = Path(args.donor_json)
    contract = load_donor_contract(donor_path, args.skeleton)

    ref_json_path: Path | None = None
    if args.ref_json:
        ref_json_path = Path(args.ref_json)
    else:
        default_ref = DEFAULT_REF_JSONS[args.skeleton]
        if default_ref.exists():
            ref_json_path = default_ref

    gt_bones = None
    if ref_json_path is not None and ref_json_path.exists():
        gt_bones = load_ground_truth_blender_bones(ref_json_path, contract["bone_count"])

    input_path = Path(args.input) if args.input else None
    snapshot = extract_blender_snapshot(input_path, armature_name=args.armature)
    report = validate_rig_snapshot(
        snapshot=snapshot,
        donor_contract=contract,
        skeleton_kind=args.skeleton,
        target_label=str(input_path) if input_path else "<active_blender_scene>",
        gt_bones=gt_bones,
        allow_soft_weights=args.allow_soft_weights,
        strict_material_slots=args.strict_slots,
        pos_tol_cm=args.pos_tol,
        ang_tol_deg=args.ang_tol,
    )
    print_report(report)

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    if not report.passed:
        return 1
    if args.strict_warnings and report.warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
