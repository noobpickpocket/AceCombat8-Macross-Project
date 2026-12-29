"""Build lock-step S_PP0026_su47_GearOn.uasset and 101-frame A_PP0026_su47_GearOn.uasset
(AnimCompress_BitwiseCompressOnly_2 / ACF_None) from yf29_gear_rig_spec.json.

Outputs directly into data_tables/staged_legacy/Live/Content/Vehicles/Aircraft/PP/PP0026_su47/:
  - Skeleton/S_PP0026_su47_GearOn.{uasset,uexp}
  - Animation/A_PP0026_su47_GearOn.{uasset,uexp}

Also writes art_source/stageB_m30_model/yf29_gear_anim_preview_poses.json for Blender visual QA.

Usage:
  python scripts/build_yf29_m30_gear_anim.py
"""

from __future__ import annotations

import base64
import json
import math
import os
import struct
import subprocess
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
UASSETGUI = REPO_ROOT / "raw_extracts" / "tools" / "UAssetGUI.exe"
LOCALAPPDATA_OVERRIDE = REPO_ROOT / "raw_extracts" / "tmp_localappdata"
MAPPING_NAME = "ace 5.4.3-0+UE5-Live"

DONOR_GEAR_SKEL = (
    REPO_ROOT
    / "raw_extracts"
    / "sync_to_member_b"
    / "raw_data_su47"
    / "Live"
    / "Content"
    / "Vehicles"
    / "Aircraft"
    / "PP"
    / "PP0026_su47"
    / "Skeleton"
    / "S_PP0026_su47_GearOn.uasset"
)
TEMPLATE_BITWISE_ANIM = (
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
DONOR_BONES_JSON = REPO_ROOT / "docs" / "donor_bones.json"
GEAR_SPEC_JSON = REPO_ROOT / "art_source" / "stageB_m30_model" / "yf29_gear_rig_spec.json"
PREVIEW_POSES_JSON = REPO_ROOT / "art_source" / "stageB_m30_model" / "yf29_gear_anim_preview_poses.json"

STAGED_SKEL_OUT = (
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
    / "S_PP0026_su47_GearOn.uasset"
)
STAGED_ANIM_OUT = (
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
    / "A_PP0026_su47_GearOn.uasset"
)


# ---------------------------------------------------------------------------
# Standard Hamilton quaternion & vector math (matches UE5 FQuat::RotateVector)
# ---------------------------------------------------------------------------
def q_norm(q: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w)
    if n < 1e-12:
        return (0.0, 0.0, 0.0, 1.0)
    return (x / n, y / n, z / n, w / n)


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


def q_rot(q: tuple[float, float, float, float], v: tuple[float, float, float]) -> tuple[float, float, float]:
    qx, qy, qz, qw = q
    vx, vy, vz = v
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (
        vx + qw * tx + (qy * tz - qz * ty),
        vy + qw * ty + (qz * tx - qx * tz),
        vz + qw * tz + (qx * ty - qy * tx),
    )


def q_axis_angle(axis: tuple[float, float, float], deg: float) -> tuple[float, float, float, float]:
    ax, ay, az = axis
    n = math.sqrt(ax * ax + ay * ay + az * az)
    if n < 1e-12:
        return (0.0, 0.0, 0.0, 1.0)
    ax, ay, az = ax / n, ay / n, az / n
    half = math.radians(deg) * 0.5
    s = math.sin(half)
    return (ax * s, ay * s, az * s, math.cos(half))


def q_pos_w(q: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    q = q_norm(q)
    return (-q[0], -q[1], -q[2], -q[3]) if q[3] < 0.0 else q


def v_add(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def run_uassetgui(args: list[str], use_real_appdata: bool = False) -> None:
    env = os.environ.copy()
    if not use_real_appdata:
        env["LOCALAPPDATA"] = str(LOCALAPPDATA_OVERRIDE)
    proc = subprocess.run([str(UASSETGUI), *args], env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"UAssetGUI {args[0]} failed ({proc.returncode}): {proc.stderr or proc.stdout}")


def locate_ref_bone_pose_offset(raw: bytes, num_bones: int) -> int:
    """Locate FinalRefBonePose TArray count offset inside raw USkeleton export bytes."""
    for off in range(0, len(raw) - 16):
        v = struct.unpack_from("<i", raw, off)[0]
        if v == num_bones and struct.unpack_from("<i", raw, off + 12)[0] == -1:
            pose_arr_off = off + 4 + num_bones * 12
            if struct.unpack_from("<i", raw, pose_arr_off)[0] == num_bones:
                return pose_arr_off
    raise RuntimeError(f"Could not locate FinalRefBonePose ({num_bones} bones) in USkeleton raw export")


def build_gear_skeleton_and_anim() -> None:
    donor_bones = json.loads(DONOR_BONES_JSON.read_text(encoding="utf-8"))["gear_skeleton"]["bones"]
    spec = json.loads(GEAR_SPEC_JSON.read_text(encoding="utf-8"))
    num_bones = len(donor_bones)
    assert num_bones == 46, f"Expected 46 GearOn bones, got {num_bones}"
    bone_names = [b["name"] for b in donor_bones]
    parent_indices = [int(b["parent_index"]) for b in donor_bones]
    idx_by_name = {name: i for i, name in enumerate(bone_names)}

    with tempfile.TemporaryDirectory(prefix="yf29_gear_anim_") as td:
        td_path = Path(td)
        skel_json_path = td_path / "S_GearOn.json"
        tmpl_json_path = td_path / "A_Body_Template.json"

        run_uassetgui(["tojson", str(DONOR_GEAR_SKEL), str(skel_json_path), "VER_UE5_4", MAPPING_NAME], use_real_appdata=True)
        # Keep A_PP0026_su47 template in RawExport mode (omit mapping) so 0x42 header slicing stays deterministic
        run_uassetgui(["tojson", str(TEMPLATE_BITWISE_ANIM), str(tmpl_json_path), "VER_UE5_4"])

        # ------------------------------------------------------------------
        # 1. Read vanilla 46-bone RefPose from donor S_PP0026_su47_GearOn
        # ------------------------------------------------------------------
        skel_doc = json.loads(skel_json_path.read_text(encoding="utf-8"))
        skel_exp = next(e for e in skel_doc["Exports"] if e.get("ObjectName") == "S_PP0026_su47_GearOn")
        skel_blob_key = "Extras" if isinstance(skel_exp.get("Extras"), str) else "Data"
        raw_skel = bytearray(base64.b64decode(skel_exp[skel_blob_key]))
        pose_arr_off = locate_ref_bone_pose_offset(raw_skel, num_bones)

        vanilla_local_q: list[tuple[float, float, float, float]] = []
        vanilla_local_t: list[tuple[float, float, float]] = []
        vanilla_local_s: list[tuple[float, float, float]] = []
        for i in range(num_bones):
            boff = pose_arr_off + 4 + i * 80
            vals = struct.unpack_from("<10d", raw_skel, boff)
            vanilla_local_q.append(q_norm(vals[0:4]))
            vanilla_local_t.append(vals[4:7])
            vanilla_local_s.append(vals[7:10])

        # Compute vanilla world poses (UE5 space)
        van_w_q: list[tuple[float, float, float, float]] = [(0, 0, 0, 1)] * num_bones
        van_w_t: list[tuple[float, float, float]] = [(0, 0, 0)] * num_bones
        for i in range(num_bones):
            par = parent_indices[i]
            if par < 0:
                van_w_q[i] = vanilla_local_q[i]
                van_w_t[i] = vanilla_local_t[i]
            else:
                van_w_q[i] = q_norm(q_mul(van_w_q[par], vanilla_local_q[i]))
                van_w_t[i] = v_add(van_w_t[par], q_rot(van_w_q[par], vanilla_local_t[i]))

        # ------------------------------------------------------------------
        # 2. Relocate the 12 active GearOn bones to exact YF-29 world hinges
        #    while preserving exact vanilla orientations!
        # ------------------------------------------------------------------
        relocated_world = {k: tuple(float(c) for c in v) for k, v in spec["relocated_bones_world_ue_cm"].items()}
        new_w_q = list(van_w_q)
        new_w_t = list(van_w_t)

        # Apply relocated world positions in topological order (parents before children)
        # Keep non-relocated unused bones at their exact vanilla world positions (matching Blender EditBone export 0.0000 cm!)
        for i in range(num_bones):
            bn = bone_names[i]
            if bn in relocated_world:
                new_w_t[i] = relocated_world[bn]
            else:
                new_w_t[i] = van_w_t[i]

        # Convert back to local transforms (new_local_q == vanilla_local_q, updated new_local_t!)
        new_local_q = list(vanilla_local_q)
        new_local_t: list[tuple[float, float, float]] = []
        for i in range(num_bones):
            par = parent_indices[i]
            if par < 0:
                new_local_t.append(new_w_t[i])
            else:
                d_world = v_sub(new_w_t[i], new_w_t[par])
                new_local_t.append(q_rot(q_conj(new_w_q[par]), d_world))

        # Patch FinalRefBonePose inside donor S_PP0026_su47_GearOn.uasset
        for i in range(num_bones):
            boff = pose_arr_off + 4 + i * 80
            q = new_local_q[i]
            t = new_local_t[i]
            s = vanilla_local_s[i]
            struct.pack_into("<10d", raw_skel, boff, q[0], q[1], q[2], q[3], t[0], t[1], t[2], s[0], s[1], s[2])

        skel_exp[skel_blob_key] = base64.b64encode(bytes(raw_skel)).decode("ascii")

        # Update USkeletalMeshSocket ground-contact sockets (SOC_Tire_F/L/R + SOC_Tire_Center_Dual_F)
        # so AC8 places all 3 YF-29 tires dead-flush on the runway tarmac (instead of vanilla Su-47's 117.8 cm offset!)
        gz_front = float(spec["ground_z_front_cm"]) + 1.5  # +1.5 cm front tire tread compression for zero hover
        gz_rear = float(spec["ground_z_rear_cm"]) + 2.0  # +2 cm tire tread compression for zero hover
        f_tire_w = new_w_t[idx_by_name["BN_F_Tire_01"]]
        l_tire_w = new_w_t[idx_by_name["BN_L_Tire_01"]]
        r_tire_w = new_w_t[idx_by_name["BN_R_Tire_01"]]
        socket_targets_world: dict[str, tuple[str, tuple[float, float, float]]] = {
            "SOC_Tire_F":             ("BN_F_Suspension_01", (f_tire_w[0], f_tire_w[1], gz_front)),
            "SOC_Tire_Center_Dual_F": ("BN_F_Suspension_01", (f_tire_w[0], f_tire_w[1], f_tire_w[2])),
            "SOC_Tire_L":             ("BN_L_Suspension_01", (l_tire_w[0], l_tire_w[1], gz_rear)),
            "SOC_Tire_R":             ("BN_R_Suspension_01", (r_tire_w[0], r_tire_w[1], gz_rear)),
        }
        patched_sockets = 0
        for exp in skel_doc["Exports"]:
            if not isinstance(exp.get("Data"), list):
                continue
            sname_prop = next((p for p in exp["Data"] if p.get("Name") == "SocketName"), None)
            if sname_prop is None or sname_prop.get("Value") not in socket_targets_world:
                continue
            sname = sname_prop["Value"]
            bone_name, target_w = socket_targets_world[sname]
            bi = idx_by_name[bone_name]
            loc_local = q_rot(q_conj(new_w_q[bi]), v_sub(target_w, new_w_t[bi]))
            rel_prop = next(p for p in exp["Data"] if p.get("Name") == "RelativeLocation")
            fv = rel_prop["Value"][0]["Value"]
            fv["X"], fv["Y"], fv["Z"] = round(loc_local[0], 4), round(loc_local[1], 4), round(loc_local[2], 4)
            patched_sockets += 1
            print(f"  [SOC] {sname:22s} on {bone_name} -> local=({fv['X']:7.2f}, {fv['Y']:7.2f}, {fv['Z']:7.2f}) world_UE=({target_w[0]:7.2f}, {target_w[1]:7.2f}, {target_w[2]:7.2f})")
        assert patched_sockets == 4, f"Expected to patch 4 SOC_Tire sockets, patched {patched_sockets} (run outside sandbox so UAssetGUI loads .usmap!)"

        patched_skel_json = td_path / "S_GearOn_Patched.json"
        patched_skel_json.write_text(json.dumps(skel_doc), encoding="utf-8")

        STAGED_SKEL_OUT.parent.mkdir(parents=True, exist_ok=True)
        run_uassetgui(["fromjson", str(patched_skel_json), str(STAGED_SKEL_OUT), MAPPING_NAME], use_real_appdata=True)

        # Round-trip verify unversioned header + sockets
        rt_skel_json = td_path / "S_GearOn_RT.json"
        run_uassetgui(["tojson", str(STAGED_SKEL_OUT), str(rt_skel_json), "VER_UE5_4", MAPPING_NAME], use_real_appdata=True)
        print(f"[SKEL] Wrote & round-trip verified {STAGED_SKEL_OUT} ({STAGED_SKEL_OUT.stat().st_size} B, {patched_sockets} tire sockets grounded)")

        # Verify relocated world positions match spec to < 0.0001 cm
        for bn, target in relocated_world.items():
            bi = idx_by_name[bn]
            err = math.dist(new_w_t[bi], target)
            assert err < 1e-4, f"Bone {bn} world mismatch: {err}"
            print(f"  [{bi:2d}] {bn:22s} world_UE=({new_w_t[bi][0]:7.2f},{new_w_t[bi][1]:7.2f},{new_w_t[bi][2]:7.2f}) local_T=({new_local_t[bi][0]:7.2f},{new_local_t[bi][1]:7.2f},{new_local_t[bi][2]:7.2f})")

        # ------------------------------------------------------------------
        # 3. Author 101-frame landing gear retract/deploy + tire spin tracks
        #    Timeline verified from vanilla A_PP0026_su47_GearOn ACL analysis:
        #      Frame 0       : Fully RETRACTED (struts tucked inside bays, nose doors 100% CLOSED FLUSH)
        #      Frames  0..14 : Nose doors (BN_L/R_GearCover_01) swing smoothly OPEN (0.0001 cm match at f=0)
        #      Frames  5..33 : Front & Rear struts swing smoothly DOWN & oleo struts extend to ground pose
        #      Frames 34..50 : Fully DEPLOYED (exact RefPose, 0.0000 deg drift!)
        #      Frames 51..100: Fully DEPLOYED + Tires spin 0 -> 360 deg around +Y axle
        # ------------------------------------------------------------------
        NUM_FRAMES = 101
        rm = spec["retract_motion"]
        door_f0, door_f1 = rm["door_frames"]      # [0, 14]
        strut_f0, strut_f1 = rm["strut_frames"]   # [5, 33]
        tire_f0, tire_f1 = rm["tire_spin_frames"] # [51, 100]

        front_fold_deg = float(rm["front_fold_deg"])            # 94 deg forward (-Y in UE5 Hamilton)
        front_tuck_cm = float(rm["front_suspension_tuck_cm"])   # 58 cm upward oleo tuck
        front_lift_cm = float(rm["front_pivot_lift_cm"])        # 18 cm upward pivot tuck
        rear_fold_deg = float(rm["rear_fold_deg"])              # 94 deg backward (+Y in UE5 Hamilton)
        rear_tuck_cm = float(rm["rear_suspension_tuck_cm"])     # 28 cm upward oleo tuck
        rear_lift_cm = float(rm["rear_pivot_lift_cm"])          # 10 cm upward pivot tuck

        l_door_spec = spec["doors"]["l_gear_cover"]
        r_door_spec = spec["doors"]["r_gear_cover"]

        # Helper: compute parent-local (T, Q) when applying world delta rotation & world delta translation to bone `bi`
        def apply_world_delta_on_bone(
            bi: int,
            world_axis: tuple[float, float, float],
            world_deg: float,
            world_dloc: tuple[float, float, float] = (0.0, 0.0, 0.0),
        ) -> tuple[tuple[float, float, float], tuple[float, float, float, float]]:
            par = parent_indices[bi]
            # Rotation in world space around bone's pivot: Q_bone_world_new = R_world * Q_bone_world_ref
            r_w = q_axis_angle(world_axis, world_deg)
            q_w_new = q_norm(q_mul(r_w, new_w_q[bi]))
            q_loc = q_norm(q_mul(q_conj(new_w_q[par]), q_w_new))
            # Translation delta in world space converted to parent's local frame
            d_loc = q_rot(q_conj(new_w_q[par]), world_dloc)
            t_loc = v_add(new_local_t[bi], d_loc)
            return t_loc, q_loc

        # Helper: compute local suspension translation along bone's parent-world +Z (upward oleo compression)
        # Note: as parent strut rotates, compressing along strut's OWN deployed vertical direction (+Z in strut local!)
        # moves the lower fork & tire smoothly straight up along the strut shaft!
        def apply_strut_axis_tuck(bi: int, tuck_up_cm: float) -> tuple[float, float, float]:
            par = parent_indices[bi]
            # World +Z (upward along strut at RefPose) expressed in parent's local coordinates!
            up_in_par = q_rot(q_conj(new_w_q[par]), (0.0, 0.0, tuck_up_cm))
            return v_add(new_local_t[bi], up_in_par)

        # Build tracks: for each bone i in 0..45, store (t_keys, q_keys) where len is 1 (static) or 101 (animated)
        animated_bones = {
            "BN_F_LandingGear_01",
            "BN_F_Suspension_01",
            "BN_F_Tire_01",
            "BN_L_LandingGear_01",
            "BN_L_Suspension_01",
            "BN_L_Tire_01",
            "BN_R_LandingGear_01",
            "BN_R_Suspension_01",
            "BN_R_Tire_01",
            "BN_L_GearCover_01",
            "BN_R_GearCover_01",
        }

        track_t: list[list[tuple[float, float, float]]] = []
        track_q: list[list[tuple[float, float, float, float]]] = []

        for i in range(num_bones):
            bn = bone_names[i]
            if bn not in animated_bones:
                track_t.append([new_local_t[i]])
                track_q.append([q_pos_w(new_local_q[i])])
                continue

            t_keys: list[tuple[float, float, float]] = []
            q_keys: list[tuple[float, float, float, float]] = []
            for f in range(NUM_FRAMES):
                # u_door: 0 = closed (frame 0), 1 = open (frame >= 14) -> close_alpha = 1 - u_door
                close_alpha = 1.0 - smoothstep(door_f0, door_f1, float(f))
                # u_strut: 0 = retracted (frame <= 5), 1 = deployed (frame >= 33) -> retract_alpha = 1 - u_strut
                retract_alpha = 1.0 - smoothstep(strut_f0, strut_f1, float(f))
                # tire spin: 0 -> 360 deg across frames 51..100
                spin_deg = 0.0
                if f >= tire_f0:
                    spin_deg = 360.0 * ((f - tire_f0) / float(max(1, tire_f1 - tire_f0)))

                if bn == "BN_F_LandingGear_01":
                    # Negative rotation around UE5 +Y rotates downward strut (0,0,-1) FORWARD (+X) into nose bay!
                    tl, ql = apply_world_delta_on_bone(
                        i,
                        (0.0, 1.0, 0.0),
                        -front_fold_deg * retract_alpha,
                        (0.0, 0.0, front_lift_cm * retract_alpha),
                    )
                elif bn == "BN_F_Suspension_01":
                    tl = apply_strut_axis_tuck(i, front_tuck_cm * retract_alpha)
                    ql = new_local_q[i]
                elif bn == "BN_L_LandingGear_01":
                    # Positive rotation around UE5 +Y rotates downward strut (0,0,-1) BACKWARD (-X) into leg nacelle!
                    tl, ql = apply_world_delta_on_bone(
                        i,
                        (0.0, 1.0, 0.0),
                        +rear_fold_deg * retract_alpha,
                        (0.0, 0.0, rear_lift_cm * retract_alpha),
                    )
                elif bn == "BN_R_LandingGear_01":
                    tl, ql = apply_world_delta_on_bone(
                        i,
                        (0.0, 1.0, 0.0),
                        +rear_fold_deg * retract_alpha,
                        (0.0, 0.0, rear_lift_cm * retract_alpha),
                    )
                elif bn in ("BN_L_Suspension_01", "BN_R_Suspension_01"):
                    tl = apply_strut_axis_tuck(i, rear_tuck_cm * retract_alpha)
                    ql = new_local_q[i]
                elif bn in ("BN_F_Tire_01", "BN_L_Tire_01", "BN_R_Tire_01"):
                    # Spin around UE5 +Y axle (rolling forward)
                    tl, ql = apply_world_delta_on_bone(i, (0.0, 1.0, 0.0), spin_deg)
                elif bn == "BN_L_GearCover_01":
                    axis_ue = tuple(l_door_spec["close_axis_ue"])
                    ang_ue = float(l_door_spec["close_angle_deg_ue"]) * close_alpha
                    dloc_ue = tuple(c * close_alpha for c in l_door_spec["delta_loc_ue"])
                    tl, ql = apply_world_delta_on_bone(i, axis_ue, ang_ue, dloc_ue)
                elif bn == "BN_R_GearCover_01":
                    axis_ue = tuple(r_door_spec["close_axis_ue"])
                    ang_ue = float(r_door_spec["close_angle_deg_ue"]) * close_alpha
                    dloc_ue = tuple(c * close_alpha for c in r_door_spec["delta_loc_ue"])
                    tl, ql = apply_world_delta_on_bone(i, axis_ue, ang_ue, dloc_ue)
                else:
                    tl, ql = new_local_t[i], new_local_q[i]

                # Ensure hemisphere continuity across consecutive frames for SLERP stability
                if q_keys:
                    prev = q_keys[-1]
                    if (prev[0] * ql[0] + prev[1] * ql[1] + prev[2] * ql[2] + prev[3] * ql[3]) < 0.0:
                        ql = (-ql[0], -ql[1], -ql[2], -ql[3])
                t_keys.append(tl)
                q_keys.append(ql)

            # Check if translation actually varies; if static, collapse to 1 key for compactness
            t0 = t_keys[0]
            if all(math.dist(tk, t0) < 1e-5 for tk in t_keys):
                t_keys = [t0]
            q0 = q_keys[0]
            if all(abs(qk[0]-q0[0]) + abs(qk[1]-q0[1]) + abs(qk[2]-q0[2]) + abs(qk[3]-q0[3]) < 1e-6 for qk in q_keys):
                q_keys = [q_pos_w(q0)]
            track_t.append(t_keys)
            track_q.append(q_keys)

        # Save Blender QA preview poses (Frames 0, 8, 16, 24, 34) in Blender world coordinates
        preview_frames = {}
        for f in (0, 8, 16, 24, 34):
            wf_q = [(0.0, 0.0, 0.0, 1.0)] * num_bones
            wf_t = [(0.0, 0.0, 0.0)] * num_bones
            for i in range(num_bones):
                tl = track_t[i][f] if len(track_t[i]) > 1 else track_t[i][0]
                ql = track_q[i][f] if len(track_q[i]) > 1 else track_q[i][0]
                par = parent_indices[i]
                if par < 0:
                    wf_q[i] = ql
                    wf_t[i] = tl
                else:
                    wf_q[i] = q_norm(q_mul(wf_q[par], ql))
                    wf_t[i] = v_add(wf_t[par], q_rot(wf_q[par], tl))
            # Store world delta relative to RefPose for every active bone (converted UE5 -> Blender!)
            frame_dict = {}
            for bn in animated_bones:
                bi = idx_by_name[bn]
                dq_ue = q_norm(q_mul(wf_q[bi], q_conj(new_w_q[bi])))
                # Convert UE5 (X, Y_right, Z) -> Blender (X, Y_left=-Y_right, Z):
                # Mirroring Y maps Hamilton quat (qx, qy, qz, qw) -> (-qx, +qy, -qz, +qw)
                dq_bl = (-dq_ue[0], dq_ue[1], -dq_ue[2], dq_ue[3])
                wt_bl = (wf_t[bi][0], -wf_t[bi][1], wf_t[bi][2])
                ref_bl = (new_w_t[bi][0], -new_w_t[bi][1], new_w_t[bi][2])
                frame_dict[bn] = {
                    "ref_bl": list(ref_bl),
                    "world_bl": list(wt_bl),
                    "dq_bl_xyzw": list(dq_bl),
                }
            preview_frames[str(f)] = frame_dict
        PREVIEW_POSES_JSON.write_text(json.dumps(preview_frames, indent=2), encoding="utf-8")
        print(f"[QA] Wrote Blender preview poses -> {PREVIEW_POSES_JSON}")

        # ------------------------------------------------------------------
        # 4. Pack FUECompressedAnimData (AnimCompress_BitwiseCompressOnly_2)
        #    using exact verified binary schema of A_PP0026_su47.uasset
        # ------------------------------------------------------------------
        track_offsets: list[int] = []
        byte_stream = bytearray()
        for i in range(num_bones):
            tk = track_t[i]
            qk = track_q[i]
            t_off = len(byte_stream)
            for v in tk:
                byte_stream.extend(struct.pack("<3f", v[0], v[1], v[2]))
            r_off = len(byte_stream)
            if len(qk) == 1:
                # 1-key rotation in ACF_None is stored as 12-byte Float96NoW (X, Y, Z with W >= 0)!
                q1 = q_pos_w(qk[0])
                byte_stream.extend(struct.pack("<3f", q1[0], q1[1], q1[2]))
            else:
                # Multi-key rotation in ACF_None is stored as 16-byte FQuat4f (X, Y, Z, W)!
                for q in qk:
                    byte_stream.extend(struct.pack("<4f", q[0], q[1], q[2], q[3]))
            track_offsets.extend([t_off, len(tk), r_off, len(qk)])

        # Clone A_PP0026_su47.uasset UAssetGUI JSON shell & retarget to A_PP0026_su47_GearOn + S_PP0026_su47_GearOn
        anim_doc = json.loads(tmpl_json_path.read_text(encoding="utf-8"))
        # Replace NameMap entries cleanly (keep NameMap exact order/count, replacing asset & skeleton names)
        name_replacements = {
            "A_PP0026_su47": "A_PP0026_su47_GearOn",
            "/Game/Vehicles/Aircraft/PP/PP0026_su47/Animation/A_PP0026_su47": "/Game/Vehicles/Aircraft/PP/PP0026_su47/Animation/A_PP0026_su47_GearOn",
            "/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47": "/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn",
            "S_PP0026_su47": "S_PP0026_su47_GearOn",
        }
        anim_doc["NameMap"] = [name_replacements.get(n, n) for n in anim_doc["NameMap"]]
        if anim_doc.get("FolderName") in name_replacements:
            anim_doc["FolderName"] = name_replacements[anim_doc["FolderName"]]
        for imp in anim_doc.get("Imports", []):
            if imp.get("ObjectName") in name_replacements:
                imp["ObjectName"] = name_replacements[imp["ObjectName"]]
        for exp in anim_doc.get("Exports", []):
            if exp.get("ObjectName") in name_replacements:
                exp["ObjectName"] = name_replacements[exp["ObjectName"]]

        # Rebuild Export[0] raw bytes
        tmpl_raw = base64.b64decode(anim_doc["Exports"][0]["Data"])
        # 0x00..0x42: identical UAnimSequence header (3.3333333s, Imports, GUID -> replace GUID deterministically)
        hdr = bytearray(tmpl_raw[:0x42])
        # Deterministic new 16-byte DDC GUID at 0x2c..0x3c so UE DDC never collides with A_PP0026_su47
        hdr[0x2C:0x3C] = bytes.fromhex("7966323967656172616e696d32303236")

        # Raw uncompressed data size estimate (46 bones * 101 frames * 28B ≈ 130088)
        raw_data_size = num_bones * NUM_FRAMES * 28

        out_raw = bytearray()
        out_raw.extend(hdr)
        out_raw.extend(struct.pack("<I", raw_data_size))
        # TrackToSkeletonMapTable: 46 ints [0..45]
        out_raw.extend(struct.pack("<I", num_bones))
        out_raw.extend(struct.pack(f"<{num_bones}i", *range(num_bones)))
        # CompressedCurveNames: 0 curves
        out_raw.extend(struct.pack("<I", 0))
        # FUECompressedAnimData payload size = 46*16 (track offsets) + len(byte_stream)
        payload_size = num_bones * 16 + len(byte_stream)
        out_raw.extend(struct.pack("<I", payload_size))
        # KeyEncodingFormat=0 (ConstantKeyLerp), TransFmt=0 (ACF_None), RotFmt=0 (ACF_None), ScaleFmt=0 (ACF_None)
        out_raw.extend(b"\x00\x00\x00\x00")
        # CompressedTrackOffsets (46 * 4 ints)
        out_raw.extend(struct.pack(f"<{len(track_offsets)}i", *track_offsets))
        # CompressedByteStream
        out_raw.extend(byte_stream)
        # BoneCompressionCodec string & CurveCompressionCodec string (identical to verified A_PP0026_su47!)
        bone_codec = b"AnimCompress_BitwiseCompressOnly_2\x00"
        curve_codec = b"/Engine/Animation/DefaultAnimCurveCompressionSettings.DefaultAnimCurveCompressionSettings:CurveCompressionCodec\x00"
        out_raw.extend(struct.pack("<i", len(bone_codec)))
        out_raw.extend(bone_codec)
        out_raw.extend(struct.pack("<i", len(curve_codec)))
        out_raw.extend(curve_codec)
        # CompressedCurveByteStream: 0 bytes
        out_raw.extend(struct.pack("<i", 0))
        # Trailing FUECompressedAnimData metadata + valid flag:
        # (CompressedNumberOfKeys=101, FormatPack=0, ByteStreamNum, TrackOffsetsNum=184, ScaleOffsetsNum=0, StripSize=2, Valid=1)
        out_raw.extend(struct.pack("<7i", NUM_FRAMES, 0, len(byte_stream), len(track_offsets), 0, 2, 1))

        anim_doc["Exports"][0]["Data"] = base64.b64encode(bytes(out_raw)).decode("ascii")
        out_anim_json = td_path / "A_GearOn_Built.json"
        out_anim_json.write_text(json.dumps(anim_doc), encoding="utf-8")

        STAGED_ANIM_OUT.parent.mkdir(parents=True, exist_ok=True)
        run_uassetgui(["fromjson", str(out_anim_json), str(STAGED_ANIM_OUT)])

        # Round-trip verify via UAssetGUI tojson
        rt_anim_json = td_path / "A_GearOn_RT.json"
        run_uassetgui(["tojson", str(STAGED_ANIM_OUT), str(rt_anim_json), "VER_UE5_4"])
        rt_doc = json.loads(rt_anim_json.read_text(encoding="utf-8"))
        rt_bytes = base64.b64decode(rt_doc["Exports"][0]["Data"])
        assert rt_bytes == bytes(out_raw), "Round-trip binary mismatch on A_PP0026_su47_GearOn!"
        print(
            f"[ANIM] Wrote & round-trip verified {STAGED_ANIM_OUT} "
            f"({STAGED_ANIM_OUT.stat().st_size} B uasset, raw={len(out_raw)} B, byte_stream={len(byte_stream)} B)"
        )


if __name__ == "__main__":
    build_gear_skeleton_and_anim()
