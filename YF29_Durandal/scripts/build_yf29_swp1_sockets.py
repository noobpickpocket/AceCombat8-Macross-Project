"""Expand donor S_PP0026_su47_SWP1 Skeleton from 2 sockets to 20 fanned YF-29 micro-missile tubes.

Why this script exists:
  Vanilla Su-47 SPW1 (SAAM) only defines 2 sockets (`SOC_Swp_1001..1002`) in
  `S_PP0026_su47_SWP1`. For YF-29 Durandal's 20-target Air+Ground Macross micro-missile
  swarm (`MaxLoadedCount = 20`, `PotentialTargets = 20`), expanding `S_PP0026_su47_SWP1`
  to 20 symmetrically paired, radially fanned sockets (`SOC_Swp_1001..1020`, 10 per
  left/right lower-leg bay) provides 20 physical launch tubes completely concealed inside
  `YF29_LegLower_L/R` prior to launch while fanning outward in a 3D Itano Circus bloom.

Usage:
  python scripts/build_yf29_swp1_sockets.py ^
    --input raw_extracts/patch_check_26581806/Live/Content/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_SWP1.uasset ^
    --output-json data_tables/S_PP0026_su47_SWP1_YF29_20Sockets.json ^
    --compile-uasset data_tables/staged_legacy/Live/Content/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_SWP1.uasset ^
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
import tempfile
from pathlib import Path
from typing import Any

import pack_mod
import tune_skeleton_sockets as tss

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_UASSET = (
    REPO_ROOT
    / "raw_extracts"
    / "patch_check_26581806"
    / "Live"
    / "Content"
    / "Vehicles"
    / "Aircraft"
    / "PP"
    / "PP0026_su47"
    / "Skeleton"
    / "S_PP0026_su47_SWP1.uasset"
)
DEFAULT_OUTPUT_JSON = REPO_ROOT / "data_tables" / "S_PP0026_su47_SWP1_YF29_20Sockets.json"
DEFAULT_OUTPUT_UASSET = (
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
    / "S_PP0026_su47_SWP1.uasset"
)
DEFAULT_UASSETGUI = REPO_ROOT / "raw_extracts" / "tools" / "UAssetGUI.exe"
DEFAULT_MAPPING = "ace 5.4.3-0+UE5-Live"

# BN_Body quaternion in AC8 PP0026_su47 (-90 deg X roll):
# Component space (+X Forward, +Y Right, +Z Up) <-> BN_Body space (+X Forward, +Y Down, +Z Right)
BN_BODY_QUAT = (-math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5))


def ue_quat_to_axes(x: float, y: float, z: float, w: float) -> tuple[tuple[float, float, float], ...]:
    """Return 3x3 row-vector basis matrix for a UE5 FQuat."""
    x2, y2, z2 = x + x, y + y, z + z
    xx, xy, xz = x * x2, x * y2, x * z2
    yy, yz, zz = y * y2, y * z2, z * z2
    wx, wy, wz = w * x2, w * y2, w * z2
    return (
        (1.0 - (yy + zz), xy + wz, xz - wy),
        (xy - wz, 1.0 - (xx + zz), yz + wx),
        (xz + wy, yz - wx, 1.0 - (xx + yy)),
    )


def ue_rotator_to_quat(pitch_deg: float, yaw_deg: float, roll_deg: float) -> tuple[float, float, float, float]:
    """Exact UE5 FRotator::Quaternion()."""
    half_rad = math.pi / 360.0
    sp, cp = math.sin(pitch_deg * half_rad), math.cos(pitch_deg * half_rad)
    sy, cy = math.sin(yaw_deg * half_rad), math.cos(yaw_deg * half_rad)
    sr, cr = math.sin(roll_deg * half_rad), math.cos(roll_deg * half_rad)
    return (
        cr * sp * sy - sr * cp * cy,
        -cr * sp * cy - sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
        cr * cp * cy + sr * sp * sy,
    )


def ue_axes_to_quat(m: tuple[tuple[float, float, float], ...]) -> tuple[float, float, float, float]:
    """Exact UE5 FQuat(const FMatrix& M) conversion for orthonormal 3x3 row-axis matrix."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0.0:
        inv_s = 0.5 / math.sqrt(tr + 1.0)
        qw = 0.25 / inv_s
        qx = (m[1][2] - m[2][1]) * inv_s
        qy = (m[2][0] - m[0][2]) * inv_s
        qz = (m[0][1] - m[1][0]) * inv_s
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = 2.0 * math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2])
        inv_s = 1.0 / s
        qw = (m[1][2] - m[2][1]) * inv_s
        qx = 0.25 * s
        qy = (m[0][1] + m[1][0]) * inv_s
        qz = (m[2][0] + m[0][2]) * inv_s
    elif m[1][1] > m[2][2]:
        s = 2.0 * math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2])
        inv_s = 1.0 / s
        qw = (m[2][0] - m[0][2]) * inv_s
        qx = (m[0][1] + m[1][0]) * inv_s
        qy = 0.25 * s
        qz = (m[1][2] + m[2][1]) * inv_s
    else:
        s = 2.0 * math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1])
        inv_s = 1.0 / s
        qw = (m[0][1] - m[1][0]) * inv_s
        qx = (m[2][0] + m[0][2]) * inv_s
        qy = (m[1][2] + m[2][1]) * inv_s
        qz = 0.25 * s
    norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    return (qx / norm, qy / norm, qz / norm, qw / norm)


def ue_quat_to_rotator(x: float, y: float, z: float, w: float) -> tuple[float, float, float]:
    """Exact UE5 FQuat::Rotator()."""
    singularity_test = z * x - w * y
    yaw_y = 2.0 * (w * z + x * y)
    yaw_x = 1.0 - 2.0 * (y * y + z * z)
    singularity_threshold = 0.4999995
    rad_to_deg = 180.0 / math.pi
    if singularity_test < -singularity_threshold:
        pitch = -90.0
        yaw = math.atan2(yaw_y, yaw_x) * rad_to_deg
        roll = -yaw - (2.0 * math.atan2(x, w) * rad_to_deg)
    elif singularity_test > singularity_threshold:
        pitch = 90.0
        yaw = math.atan2(yaw_y, yaw_x) * rad_to_deg
        roll = yaw - (2.0 * math.atan2(x, w) * rad_to_deg)
    else:
        pitch = math.asin(max(-1.0, min(1.0, 2.0 * singularity_test))) * rad_to_deg
        yaw = math.atan2(yaw_y, yaw_x) * rad_to_deg
        roll = math.atan2(-2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y)) * rad_to_deg
    return (pitch, yaw, roll)


def mat_mul(a: tuple[tuple[float, float, float], ...], b: tuple[tuple[float, float, float], ...]) -> tuple[tuple[float, float, float], ...]:
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def mat_transpose(a: tuple[tuple[float, float, float], ...]) -> tuple[tuple[float, float, float], ...]:
    return tuple(tuple(a[j][i] for j in range(3)) for i in range(3))


def aircraft_angles_to_bn_body_rotator(
    aircraft_pitch_up_deg: float,
    aircraft_yaw_right_deg: float,
    aircraft_roll_deg: float = 0.0,
) -> tuple[float, float, float]:
    """Convert Aircraft Component FRotator(PitchUp, YawRight, Roll) into BN_Body local FRotator."""
    m_bone = ue_quat_to_axes(*BN_BODY_QUAT)
    m_comp_desired = ue_quat_to_axes(*ue_rotator_to_quat(aircraft_pitch_up_deg, aircraft_yaw_right_deg, aircraft_roll_deg))
    m_local = mat_mul(m_comp_desired, mat_transpose(m_bone))
    rot = ue_quat_to_rotator(*ue_axes_to_quat(m_local))

    # Verify round-trip forward direction matches desired component forward vector within 1e-5
    m_check = mat_mul(ue_quat_to_axes(*ue_rotator_to_quat(*rot)), m_bone)
    err = math.sqrt(sum((m_check[0][k] - m_comp_desired[0][k]) ** 2 for k in range(3)))
    if err > 1e-4:
        raise AssertionError(f"BN_Body rotator round-trip forward error {err} > 1e-4 for ({aircraft_pitch_up_deg}, {aircraft_yaw_right_deg})")
    return tuple(round(v, 6) for v in rot)


def build_20_tube_layout() -> list[dict[str, Any]]:
    """Design 20 alternating L/R micro-missile tubes concealed inside YF29_LegLower_L/R.

    YF29_LegLower_L/R interior envelope in BN_Body local coordinates (cm):
      X_bone in [-254.7, +426.4] (fore-aft)
      Y_bone in [-33.0, +157.9]  (+Y is down)
      Z_bone in [-235.1, -66.4] (Left) and [+66.4, +235.1] (Right)
    """
    x_stations = (140.0, 70.0, 0.0, -70.0, -140.0)
    tiers = (
        # Upper tier: outward + upward fan
        {"y_bone": 40.0, "out_yaws": (20.0, 26.0, 32.0, 38.0, 44.0), "pitches": (24.0, 20.0, 16.0, 12.0, 18.0)},
        # Lower tier: wider outward + level/slightly-dipped fan
        {"y_bone": 72.0, "out_yaws": (24.0, 30.0, 36.0, 42.0, 48.0), "pitches": (6.0, 2.0, -2.0, -6.0, 4.0)},
    )

    tubes: list[dict[str, Any]] = []
    tube_num = 1001
    for tier in tiers:
        for s_idx, x_val in enumerate(x_stations):
            out_yaw = tier["out_yaws"][s_idx]
            pitch_up = tier["pitches"][s_idx]
            # Odd = Left leg (-Z_bone, -Yaw), Even = Right leg (+Z_bone, +Yaw)
            for side_sign in (-1.0, +1.0):
                z_bone = side_sign * 156.0
                yaw_right = side_sign * out_yaw
                rot_bone = aircraft_angles_to_bn_body_rotator(pitch_up, yaw_right, 0.0)
                tubes.append(
                    {
                        "socket_number": tube_num,
                        "socket_name": f"SOC_Swp_{tube_num}",
                        "bone_name": "BN_Body",
                        "location_cm": (float(x_val), float(tier["y_bone"]), float(z_bone)),
                        "rotation_deg": rot_bone,
                        "aircraft_pitch_deg": pitch_up,
                        "aircraft_yaw_deg": yaw_right,
                    }
                )
                tube_num += 1
    assert len(tubes) == 20
    return tubes


def encode_raw_socket_98b(
    sock_name_idx: int,
    sock_fname_number: int,
    bone_name_idx: int,
    bone_fname_number: int,
    location_cm: tuple[float, float, float],
    rotation_deg: tuple[float, float, float],
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> bytes:
    """Encode an exact 98-byte Unversioned UE 5.4 USkeletalMeshSocket RawExport payload."""
    buf = bytearray(98)
    buf[0:4] = b"\x00\x00\x00\x00"
    buf[4:6] = tss.RAW_SOCKET_MASK_WITH_SCALE
    struct.pack_into("<iiii", buf, 6, sock_name_idx, sock_fname_number, bone_name_idx, bone_fname_number)
    struct.pack_into("<3d", buf, 22, *location_cm)
    struct.pack_into("<3d", buf, 46, *rotation_deg)
    struct.pack_into("<3d", buf, 70, *scale)
    buf[94:98] = b"\x00\x00\x00\x00"
    return bytes(buf)


def expand_swp1_skeleton_json(vanilla_json: dict[str, Any], tubes: list[dict[str, Any]]) -> dict[str, Any]:
    """Expand a 2-socket S_PP0026_su47_SWP1 UAssetGUI JSON into an N-socket USkeleton JSON."""
    out = copy.deepcopy(vanilla_json)
    nmap: list[str] = out["NameMap"]
    sock_name_idx = nmap.index("SOC_Swp")
    bone_name_idx = nmap.index("BN_Body")

    exps = out["Exports"]
    if len(exps) != 4 or exps[0]["ObjectName"] != "AnimCurveMetaData_0" or exps[3]["ObjectName"] != "S_PP0026_su47_SWP1":
        raise ValueError(f"Unexpected baseline SWP1 exports: {[e.get('ObjectName') for e in exps]}")

    anim_exp = copy.deepcopy(exps[0])
    sock_template = copy.deepcopy(exps[1])
    skel_exp = copy.deepcopy(exps[3])

    n_socks = len(tubes)
    skel_1based_idx = 1 + n_socks + 1  # AnimCurveMetaData_0 (1) + N sockets (2..N+1) + Skeleton (N+2)

    anim_exp["OuterIndex"] = skel_1based_idx
    anim_exp["CreateBeforeCreateDependencies"] = [skel_1based_idx]

    new_socket_exports: list[dict[str, Any]] = []
    for k, tube in enumerate(tubes):
        # UE FName internal Number = displayed_suffix + 1 (e.g. SOC_Swp_1001 -> Number = 1002)
        fname_number = int(tube["socket_number"]) + 1
        raw_sock = encode_raw_socket_98b(
            sock_name_idx=sock_name_idx,
            sock_fname_number=fname_number,
            bone_name_idx=bone_name_idx,
            bone_fname_number=0,
            location_cm=tube["location_cm"],
            rotation_deg=tube["rotation_deg"],
        )
        sexp = copy.deepcopy(sock_template)
        sexp["ObjectName"] = f"SkeletalMeshSocket_{k}"
        sexp["OuterIndex"] = skel_1based_idx
        sexp["CreateBeforeCreateDependencies"] = [skel_1based_idx]
        sexp["Data"] = base64.b64encode(raw_sock).decode("ascii")
        new_socket_exports.append(sexp)

    # Splice USkeleton.Sockets TArray (at byte offset [89:101] in 25-bone SWP1 RawExport)
    orig_skel_raw = base64.b64decode(skel_exp["Data"])
    expected_old_sockets = struct.pack("<iii", 2, 2, 3)
    expected_asset_userdata = struct.pack("<ii", 1, 1)
    if orig_skel_raw[89:101] != expected_old_sockets or orig_skel_raw[101:109] != expected_asset_userdata:
        raise ValueError(
            f"Unexpected SWP1 USkeleton property bytes at [89:109]: {orig_skel_raw[89:109].hex()}"
        )

    sock_export_indices = list(range(2, 2 + n_socks))
    new_sockets_bytes = struct.pack(f"<i{n_socks}i", n_socks, *sock_export_indices)
    new_skel_raw = orig_skel_raw[:89] + new_sockets_bytes + orig_skel_raw[101:]

    # Assert 100% bit-identity on header/BoneTree [0:89] and AssetUserData + native ReferenceSkeleton [101:]
    assert new_skel_raw[:89] == orig_skel_raw[:89]
    assert new_skel_raw[89 + len(new_sockets_bytes) :] == orig_skel_raw[101:]

    skel_exp["Data"] = base64.b64encode(new_skel_raw).decode("ascii")
    skel_exp["CreateBeforeSerializationDependencies"] = sock_export_indices + [1]

    out["Exports"] = [anim_exp] + new_socket_exports + [skel_exp]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 20-socket YF-29 S_PP0026_su47_SWP1 Skeleton asset.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT_UASSET), help="Baseline donor S_PP0026_su47_SWP1.uasset or .json")
    parser.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON), help="Output UAssetGUI JSON path")
    parser.add_argument("--compile-uasset", default=str(DEFAULT_OUTPUT_UASSET), help="Compiled .uasset destination")
    parser.add_argument("--uassetgui", default=str(DEFAULT_UASSETGUI), help="Path to UAssetGUI.exe")
    parser.add_argument("--mapping", default=DEFAULT_MAPPING, help="UAssetGUI mapping name")
    args = parser.parse_args()

    in_path = Path(args.input)
    ug_exe = Path(args.uassetgui)
    out_json_path = Path(args.output_json)
    out_uasset_path = Path(args.compile_uasset)

    if in_path.suffix.lower() == ".uasset":
        with tempfile.TemporaryDirectory(prefix="swp1_tojson_") as td:
            tmp_json = Path(td) / "swp1_in.json"
            subprocess.run(
                [str(ug_exe), "tojson", str(in_path), str(tmp_json), "VER_UE5_4", args.mapping],
                check=True,
                capture_output=True,
                text=True,
            )
            vanilla_json = json.loads(tmp_json.read_text(encoding="utf-8"))
    else:
        vanilla_json = json.loads(in_path.read_text(encoding="utf-8"))

    tubes = build_20_tube_layout()
    expanded_json = expand_swp1_skeleton_json(vanilla_json, tubes)

    out_json_path.parent.mkdir(parents=True, exist_ok=True)
    out_json_path.write_text(json.dumps(expanded_json, indent=2, ensure_ascii=False), encoding="utf-8")

    out_uasset_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [str(ug_exe), "fromjson", str(out_json_path), str(out_uasset_path), args.mapping],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not out_uasset_path.exists():
        raise RuntimeError(f"UAssetGUI fromjson failed ({proc.returncode}): {proc.stderr or proc.stdout}")

    # Round-trip binary audit: verify unversioned header + re-parse all 20 sockets via UAssetGUI tojson
    pack_mod.verify_genuine_legacy_skeleton_uasset(out_uasset_path)
    with tempfile.TemporaryDirectory(prefix="swp1_verify_") as td:
        rt_json = Path(td) / "swp1_rt.json"
        subprocess.run(
            [str(ug_exe), "tojson", str(out_uasset_path), str(rt_json), "VER_UE5_4", args.mapping],
            check=True,
            capture_output=True,
            text=True,
        )
        rt_data = json.loads(rt_json.read_text(encoding="utf-8"))
        records = tss.list_sockets(rt_data)
        if len(records) != 20:
            raise RuntimeError(f"Expected 20 round-trip sockets, got {len(records)}")
        for rec, tube in zip(records, tubes):
            assert rec.socket_name == tube["socket_name"], f"{rec.socket_name} != {tube['socket_name']}"
            assert rec.bone_name == "BN_Body"

    print(f"[DONE] Compiled 20-socket SWP1 -> {out_uasset_path} ({out_uasset_path.stat().st_size} B .uasset)")
    for tube in tubes[:4]:
        print(
            f"  {tube['socket_name']}: loc={tube['location_cm']} "
            f"aircraft(P={tube['aircraft_pitch_deg']:+.1f}, Y={tube['aircraft_yaw_deg']:+.1f}) -> bone_rot={tube['rotation_deg']}"
        )
    print(f"  ... ({len(tubes)} sockets verified round-trip: SOC_Swp_1001 .. SOC_Swp_1020)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
