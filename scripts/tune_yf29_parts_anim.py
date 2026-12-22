"""Tune high-speed control surface, thrust-vectoring nozzle, flap, and wingtip auxiliary engine
animation amplitude for YF-29 Durandal (PP0026_su47).

Builds & round-trip verifies two staged legacy assets:
  1. DT_FlightEnginePartsAnimationConfig_PP0026_su47.{uasset,uexp}
     - Raises high-speed attenuation floor MoveRate: 0.20 -> 0.80 across MoveMin=1200..MoveMax=6800
     - Enables OptionsAlr = ANIM_ALR_ELV so wingtip secondary engines (BN_L/R_Aileron_01)
       pitch-vector on BOTH Pitch/High-G and Roll (official AC8 elevon mixing)
     - Extends TefMin/Max, LefMin/Max (800..2800), VctMin/Max (2500..6800), RmpMin/Max (1200..5930)
  2. A_PP0026_su47.{uasset,uexp} (idempotently from data_tables/A_PP0026_su47_baseline.{uasset,uexp})
     - Amplifies deflection angles around neutral f50 while preserving exact hinge axes:
       * BN_L/R_Elevator_01 (main thrust-vectoring nozzles): +/-20 deg -> +/-30 deg (x1.50)
       * BN_L/R_Aileron_01  (wingtip secondary engines):     +/-25 deg -> +/-34 deg (x1.36)
       * BN_L/R_Flap_01     (wing trailing flaps):           0..25 deg -> 0..36 deg (x1.44)
       * BN_L/R_Rudder_01   (vertical tail rudders):         +/-30 deg -> +/-34.5 deg (x1.15)

Usage:
  python scripts/tune_yf29_parts_anim.py
"""

from __future__ import annotations

import argparse
import base64
import copy
import json
import math
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
UASSETGUI = REPO_ROOT / "raw_extracts" / "tools" / "UAssetGUI.exe"
MAPPING_NAME = "ace 5.4.3-0+UE5-Live"

VANILLA_PARTS_CFG_JSON = REPO_ROOT / "raw_extracts" / "sync_to_member_b" / "json_refs" / "DT_AnimCfg_su47.json"
OUT_PARTS_CFG_JSON = REPO_ROOT / "data_tables" / "DT_FlightEnginePartsAnimationConfig_PP0026_su47_YF29.json"
STAGED_PARTS_CFG = (
    REPO_ROOT
    / "data_tables"
    / "staged_legacy"
    / "Live"
    / "Content"
    / "Datatables"
    / "Player"
    / "Parts"
    / "DT_FlightEnginePartsAnimationConfig_PP0026_su47.uasset"
)

STAGED_BODY_ANIM = (
    REPO_ROOT
    / "data_tables"
    / "staged_legacy"
    / "Live"
    / "Content"
    / "Vehicles"
    / "Aircraft"
    / "PP"
    / "PP0026_su47"
    / "Animation"
    / "A_PP0026_su47.uasset"
)
STAGED_BODY_SKEL = (
    REPO_ROOT
    / "data_tables"
    / "staged_legacy"
    / "Live"
    / "Content"
    / "Vehicles"
    / "Aircraft"
    / "PP"
    / "PP0026_su47"
    / "Skeleton"
    / "S_PP0026_su47.uasset"
)
BASELINE_BODY_ANIM = REPO_ROOT / "data_tables" / "A_PP0026_su47_baseline.uasset"
DONOR_BONES_JSON = REPO_ROOT / "docs" / "donor_bones.json"
HINGES_JSON = REPO_ROOT / "art_source" / "stageB_m30_model" / "yf29_control_surface_hinges.json"
Q_BODY_WORLD = (-math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5))

# Target config overrides for DT_FlightEnginePartsAnimationConfig_PP0026_su47
PARTS_CFG_OVERRIDES: dict[str, object] = {
    "OptionsElv": "ANIM_ELV_ALR",   # Main vectoring nozzles: Pitch + Roll
    "OptionsAlr": "ANIM_ALR_ELV",   # Wingtip secondary engines + outer ailerons: Pitch + Roll!
    "OptionsRud": "ANIM_RUD_ABK",   # Rudders: Yaw + Airbrake
    "MoveMin": 1200.0,              # Keep 100% deflection up to 1200 km/h (vanilla: 250)
    "MoveMax": 6800.0,              # Scale gently across full 6800 km/h envelope (vanilla: 1600)
    "MoveRate": 0.80,               # Retain 80% full travel even at 6800 km/h! (vanilla: 0.20)
    "TefMin": 800.0,                # Trailing-edge flaps active up to 2800 km/h (vanilla: 350..500)
    "TefMax": 2800.0,
    "LefMin": 800.0,                # Leading-edge flaps active up to 2800 km/h
    "LefMax": 2800.0,
    "VctMin": 2500.0,               # Thrust-vectoring speed band matched to 6800 km/h envelope
    "VctMax": 6800.0,
    "RmpMin": 1200.0,               # Intake ramps modulate cleanly up to 5930 km/h knee
    "RmpMax": 5930.0,
}

# Deflection angle multipliers around neutral frame 50 in A_PP0026_su47.uasset
BONE_ANGLE_MULTS: dict[str, float] = {
    "BN_R_Elevator_01": 1.50,  # +/-20 deg -> +/-30 deg (main thrust-vectoring nozzles)
    "BN_L_Elevator_01": 1.50,
    "BN_R_Aileron_01":  1.36,  # +/-25 deg -> +/-34 deg (wingtip secondary engines)
    "BN_L_Aileron_01":  1.36,
    "BN_R_Flap_01":     1.44,  # 0..25 deg -> 0..36 deg (wing trailing flaps)
    "BN_L_Flap_01":     1.44,
    "BN_R_Rudder_01":   1.15,  # +/-30 deg -> +/-34.5 deg (vertical tail rudders)
    "BN_L_Rudder_01":   1.15,
}


def q_norm(q: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    n = math.sqrt(sum(c * c for c in q))
    return (q[0] / n, q[1] / n, q[2] / n, q[3] / n) if n > 1e-12 else (0.0, 0.0, 0.0, 1.0)


def q_conj(q: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    return (-q[0], -q[1], -q[2], q[3])


def q_mul(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def q_scale_delta(q_ref: tuple[float, float, float, float], q_cur: tuple[float, float, float, float], mult: float) -> tuple[float, float, float, float]:
    dq = q_norm(q_mul(q_conj(q_ref), q_cur))
    if dq[3] < 0.0:
        dq = (-dq[0], -dq[1], -dq[2], -dq[3])
    s = math.sqrt(dq[0] * dq[0] + dq[1] * dq[1] + dq[2] * dq[2])
    if s < 1e-7:
        return q_cur
    ang = 2.0 * math.atan2(s, dq[3])
    new_half = 0.5 * ang * mult
    ax, ay, az = dq[0] / s, dq[1] / s, dq[2] / s
    sh, ch = math.sin(new_half), math.cos(new_half)
    dq_scaled = (ax * sh, ay * sh, az * sh, ch)
    out = q_norm(q_mul(q_ref, dq_scaled))
    # Preserve hemisphere continuity with original keyframe
    if sum(a * b for a, b in zip(out, q_cur)) < 0.0:
        out = (-out[0], -out[1], -out[2], -out[3])
    return out


def q_ang_deg(q1: tuple[float, float, float, float], q2: tuple[float, float, float, float]) -> float:
    d = q_mul(q_conj(q1), q2)
    return math.degrees(2.0 * math.acos(min(1.0, max(-1.0, abs(d[3])))))


def q_axis_angle(axis: tuple[float, float, float], deg: float) -> tuple[float, float, float, float]:
    ax, ay, az = axis
    n = math.sqrt(ax * ax + ay * ay + az * az)
    if n < 1e-12:
        return (0.0, 0.0, 0.0, 1.0)
    half = math.radians(deg) * 0.5
    s = math.sin(half)
    return (ax / n * s, ay / n * s, az / n * s, math.cos(half))


def q_to_axis_angle_deg(q: tuple[float, float, float, float]) -> tuple[tuple[float, float, float], float]:
    q = q_norm(q)
    if q[3] < 0.0:
        q = (-q[0], -q[1], -q[2], -q[3])
    s = math.sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2])
    if s < 1e-7:
        return (0.0, 0.0, 0.0), 0.0
    return (q[0] / s, q[1] / s, q[2] / s), math.degrees(2.0 * math.atan2(s, q[3]))


def locate_ref_bone_pose_offset(raw: bytes | bytearray, num_bones: int) -> int:
    for off in range(0, len(raw) - 16):
        if struct.unpack_from("<i", raw, off)[0] == num_bones and struct.unpack_from("<i", raw, off + 12)[0] == -1:
            pose_arr_off = off + 4 + num_bones * 12
            if struct.unpack_from("<i", raw, pose_arr_off)[0] == num_bones:
                return pose_arr_off
    raise RuntimeError(f"Could not locate FinalRefBonePose ({num_bones} bones) in USkeleton raw export")


def patch_body_skeleton_hinges(hinges: dict[str, dict[str, object]]) -> None:
    """Relocate flap & rudder bone RefPose translations in staged S_PP0026_su47 (preserving all sockets & other bones)."""
    bones = json.loads(DONOR_BONES_JSON.read_text(encoding="utf-8"))["body_skeleton"]["bones"]
    idx_by_name = {b["name"]: i for i, b in enumerate(bones)}
    num_bones = len(bones)

    with tempfile.TemporaryDirectory(prefix="yf29_body_skel_") as td:
        td_path = Path(td)
        in_json = td_path / "skel_in.json"
        out_json = td_path / "skel_out.json"
        rt_json = td_path / "skel_rt.json"

        run_uassetgui(["tojson", str(STAGED_BODY_SKEL), str(in_json), "VER_UE5_4"])
        sdoc = json.loads(in_json.read_text(encoding="utf-8"))
        sexp = next(e for e in sdoc["Exports"] if e.get("ObjectName") == "S_PP0026_su47")
        orig_raw = base64.b64decode(sexp["Data"])
        raw = bytearray(orig_raw)
        pose_arr_off = locate_ref_bone_pose_offset(raw, num_bones)

        print("=== PATCHED S_PP0026_su47 CONTROL SURFACE HINGE PIVOTS ===")
        allowed_ranges: list[tuple[int, int]] = []
        for bname, info in hinges.items():
            bi = idx_by_name[bname]
            t_new = tuple(float(c) for c in info["local_t_in_body_cm"])
            t_off = pose_arr_off + 4 + bi * 80 + 32  # skip 4 doubles (FQuat4d) -> FVector3d Translation
            t_old = struct.unpack_from("<3d", raw, t_off)
            struct.pack_into("<3d", raw, t_off, t_new[0], t_new[1], t_new[2])
            allowed_ranges.append((t_off, t_off + 24))
            print(
                f"  [{bi:2d}] {bname:16s} local_T: ({t_old[0]:7.2f},{t_old[1]:7.2f},{t_old[2]:7.2f}) -> "
                f"({t_new[0]:7.2f},{t_new[1]:7.2f},{t_new[2]:7.2f}) cm"
            )

        # Strictly verify ONLY the targeted 24-byte translation slices changed
        for pos in range(len(orig_raw)):
            if orig_raw[pos] != raw[pos]:
                if not any(lo <= pos < hi for lo, hi in allowed_ranges):
                    raise AssertionError(f"Unexpected Skeleton byte change at offset {pos}")

        sexp["Data"] = base64.b64encode(bytes(raw)).decode("ascii")
        out_json.write_text(json.dumps(sdoc), encoding="utf-8")
        run_uassetgui(["fromjson", str(out_json), str(STAGED_BODY_SKEL)])

        # Round-trip verify exact bytes
        run_uassetgui(["tojson", str(STAGED_BODY_SKEL), str(rt_json), "VER_UE5_4"])
        rt_doc = json.loads(rt_json.read_text(encoding="utf-8"))
        rt_exp = next(e for e in rt_doc["Exports"] if e.get("ObjectName") == "S_PP0026_su47")
        assert base64.b64decode(rt_exp["Data"]) == bytes(raw), "Round-trip mismatch on S_PP0026_su47!"
        print(f"[VERIFIED] {STAGED_BODY_SKEL} ({STAGED_BODY_SKEL.stat().st_size} B uasset, sockets & 51 other bones untouched)")


def run_uassetgui(args: list[str]) -> None:
    proc = subprocess.run([str(UASSETGUI), *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"UAssetGUI {args[0]} failed ({proc.returncode}): {proc.stderr or proc.stdout}")


def build_parts_anim_config() -> None:
    doc = copy.deepcopy(json.loads(VANILLA_PARTS_CFG_JSON.read_text(encoding="utf-8")))
    row = doc["Exports"][0]["Table"]["Data"][0]["Value"]
    prop_by_name = {p["Name"]: p for p in row}

    for k, v in PARTS_CFG_OVERRIDES.items():
        if k not in prop_by_name:
            raise KeyError(f"Missing property '{k}' in DT_AnimCfg_su47.json")
        prop_by_name[k]["Value"] = v
        # Ensure UAssetAPI writes non-zero enum/float values cleanly
        if v not in (0, 0.0, False, "ANIM_ALR_NONE"):
            prop_by_name[k]["IsZero"] = False

    # Ensure NameMap contains new enum string(s) like ANIM_ALR_ELV
    nm = doc["NameMap"]
    for v in PARTS_CFG_OVERRIDES.values():
        if isinstance(v, str) and v not in nm:
            nm.append(v)

    OUT_PARTS_CFG_JSON.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    STAGED_PARTS_CFG.parent.mkdir(parents=True, exist_ok=True)
    run_uassetgui(["fromjson", str(OUT_PARTS_CFG_JSON), str(STAGED_PARTS_CFG), MAPPING_NAME])

    # Round-trip verify via UAssetGUI tojson
    with tempfile.TemporaryDirectory(prefix="yf29_parts_rt_") as td:
        rt_json = Path(td) / "rt_parts.json"
        run_uassetgui(["tojson", str(STAGED_PARTS_CFG), str(rt_json), "VER_UE5_4", MAPPING_NAME])
        rt_doc = json.loads(rt_json.read_text(encoding="utf-8"))
        exp = rt_doc["Exports"][0]
        assert "Table" in exp, f"Expected DataTableExport on round-trip, got {exp.get('$type')}"
        rt_map = {p["Name"]: p["Value"] for p in exp["Table"]["Data"][0]["Value"]}
        print("=== VERIFIED DT_FlightEnginePartsAnimationConfig_PP0026_su47 ===")
        for k, expected in PARTS_CFG_OVERRIDES.items():
            got = rt_map[k]
            if isinstance(expected, float):
                assert abs(float(got) - expected) < 0.01, f"{k} mismatch: got={got}, expected={expected}"
            else:
                assert got == expected, f"{k} mismatch: got={got}, expected={expected}"
            print(f"  [PASS] {k:14s} = {got}")


def build_amplified_body_anim(hinges: dict[str, dict[str, object]] | None = None) -> None:
    # Preserve immutable baseline copy once so repeated runs stay idempotent
    if not BASELINE_BODY_ANIM.exists():
        shutil.copy2(STAGED_BODY_ANIM, BASELINE_BODY_ANIM)
        shutil.copy2(STAGED_BODY_ANIM.with_suffix(".uexp"), BASELINE_BODY_ANIM.with_suffix(".uexp"))
        print(f"[BACKUP] Saved baseline body anim -> {BASELINE_BODY_ANIM}")

    hinges = hinges or {}
    bones = json.loads(DONOR_BONES_JSON.read_text(encoding="utf-8"))["body_skeleton"]["bones"]
    idx_by_name = {b["name"]: i for i, b in enumerate(bones)}

    with tempfile.TemporaryDirectory(prefix="yf29_body_anim_") as td:
        td_path = Path(td)
        base_json = td_path / "base.json"
        out_json = td_path / "out.json"
        rt_json = td_path / "rt.json"

        # Omit mapping so A_PP0026_su47 parses deterministically as RawExport
        run_uassetgui(["tojson", str(BASELINE_BODY_ANIM), str(base_json), "VER_UE5_4"])
        adoc = json.loads(base_json.read_text(encoding="utf-8"))
        raw = bytearray(base64.b64decode(adoc["Exports"][0]["Data"]))

        n_keys, fmt_pack, bs_num, to_num, so_num, strip_sz, valid = struct.unpack_from("<7i", raw, len(raw) - 28)
        assert n_keys == 101 and to_num == len(bones) * 4
        codec_pos = raw.find(b"AnimCompress_BitwiseCompressOnly")
        assert codec_pos > 0
        bs_end = codec_pos - 4
        bs_start = bs_end - bs_num
        to_start = bs_start - to_num * 4
        offsets = struct.unpack_from(f"<{to_num}i", raw, to_start)

        print("=== AMPLIFIED A_PP0026_su47 CONTROL SURFACE ANGLES & HINGES ===")
        for bname, mult in BONE_ANGLE_MULTS.items():
            bi = idx_by_name[bname]
            t_off, t_num, r_off, r_num = offsets[bi * 4 : (bi + 1) * 4]
            assert r_num == 101, f"Expected 101 rot keys on {bname}, got {r_num}"
            qs = [struct.unpack_from("<4f", raw, bs_start + r_off + k * 16) for k in range(r_num)]
            q_neutral = q_norm(qs[50])
            old_lo = q_ang_deg(q_neutral, qs[0])
            old_hi = q_ang_deg(q_neutral, qs[100])

            if bname in hinges:
                info = hinges[bname]
                assert t_num == 1, f"Expected 1 static translation key on {bname}, got {t_num}"
                t_new = tuple(float(c) for c in info["local_t_in_body_cm"])
                struct.pack_into("<3f", raw, bs_start + t_off, t_new[0], t_new[1], t_new[2])

                axis_ue = tuple(float(c) for c in info["f0_axis_ue"])
                q50_w = q_norm(q_mul(Q_BODY_WORLD, q_neutral))
                q0_w = q_norm(q_mul(Q_BODY_WORLD, q_norm(qs[0])))
                base_f0_axis, _ = q_to_axis_angle_deg(q_mul(q0_w, q_conj(q50_w)))

                new_qs: list[tuple[float, float, float, float]] = []
                for k, qk in enumerate(qs):
                    qk_w = q_norm(q_mul(Q_BODY_WORLD, q_norm(qk)))
                    ax_k, ang_k = q_to_axis_angle_deg(q_mul(qk_w, q_conj(q50_w)))
                    if ang_k < 1e-5:
                        signed_ang = 0.0
                    else:
                        sign = 1.0 if sum(a * b for a, b in zip(ax_k, base_f0_axis)) >= 0.0 else -1.0
                        signed_ang = sign * ang_k
                    r_w = q_axis_angle(axis_ue, signed_ang * mult)
                    qf_w = q_norm(q_mul(r_w, q50_w))
                    nq = q_norm(q_mul(q_conj(Q_BODY_WORLD), qf_w))
                    # Preserve hemisphere continuity with original keyframe
                    if sum(a * b for a, b in zip(nq, qk)) < 0.0:
                        nq = (-nq[0], -nq[1], -nq[2], -nq[3])
                    if new_qs and sum(a * b for a, b in zip(nq, new_qs[-1])) < 0.0:
                        nq = (-nq[0], -nq[1], -nq[2], -nq[3])
                    new_qs.append(nq)
                tag = f"REHINGED axis_ue={tuple(round(v, 3) for v in axis_ue)}"
            else:
                new_qs = [q_scale_delta(q_neutral, q_norm(q), mult) for q in qs]
                tag = "scaled"

            for k, nq in enumerate(new_qs):
                struct.pack_into("<4f", raw, bs_start + r_off + k * 16, nq[0], nq[1], nq[2], nq[3])
            new_lo = q_ang_deg(q_neutral, new_qs[0])
            new_hi = q_ang_deg(q_neutral, new_qs[100])
            print(f"  [{bi:2d}] {bname:18s} x{mult:.2f}: f0 {old_lo:4.1f}->{new_lo:4.1f} deg | f100 {old_hi:4.1f}->{new_hi:4.1f} deg  [{tag}]")

        adoc["Exports"][0]["Data"] = base64.b64encode(bytes(raw)).decode("ascii")
        out_json.write_text(json.dumps(adoc), encoding="utf-8")
        run_uassetgui(["fromjson", str(out_json), str(STAGED_BODY_ANIM)])

        # Round-trip verify exact bytes
        run_uassetgui(["tojson", str(STAGED_BODY_ANIM), str(rt_json), "VER_UE5_4"])
        rt_raw = base64.b64decode(json.loads(rt_json.read_text(encoding="utf-8"))["Exports"][0]["Data"])
        assert rt_raw == bytes(raw), "Round-trip binary mismatch on A_PP0026_su47!"
        print(f"[VERIFIED] {STAGED_BODY_ANIM} ({STAGED_BODY_ANIM.stat().st_size} B uasset, raw={len(raw)} B)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Tune YF-29 parts animation config, hinge pivots, and A_PP0026_su47 curves.")
    parser.add_argument("--skip-config", action="store_true", help="Skip DT_FlightEnginePartsAnimationConfig rebuild")
    args = parser.parse_args()

    if not args.skip_config:
        build_parts_anim_config()
    hinges = json.loads(HINGES_JSON.read_text(encoding="utf-8")) if HINGES_JSON.exists() else {}
    if hinges:
        patch_body_skeleton_hinges(hinges)
    build_amplified_body_anim(hinges)


if __name__ == "__main__":
    main()
