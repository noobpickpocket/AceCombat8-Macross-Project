"""Bake Macross 30 pure aerial hover/flight & gun-aim animation poses into a compact Lua module
(ue4ss_mods/YF29WeaponSystem/Scripts/yf29_hover_poses.lua) for SK_YF29_Transform (v3.30-T2).

Uses the verified 4-byte-aligned Macross 30 sparse .anm decoder:
  - GERWALK (G, native gg_290 136-node skeleton, 0% retarget error):
      g_idle   = mg290_63.anm (101f aerial hover idle loop)
      g_fwd    = mg290_13.anm (101f forward hover cruise / boost)
      g_back   = mg290_14.anm (101f backward hover / airbrake)
      g_left   = mg290_15.anm (101f left lateral hover)
      g_right  = mg290_16.anm (101f right lateral hover)
      g_aim    = mg290_64.anm (frame 0..10 gunpod raised shooting pose)
  - Battroid (B, gb_290 -> gg_290 world-space delta retargeting locked on g2b[-1] seam-free base):
      b_idle   = mb290_63.anm (101f aerial hover idle loop)
      b_fwd    = mb290_36.anm (101f slow forward hover)
      b_boost  = mb290_46.anm (101f high-speed forward-lean flight)
      b_back   = mb290_37.anm (101f backward hover / airbrake)
      b_left   = mb290_38.anm (101f left lateral hover)
      b_right  = mb290_39.anm (101f right lateral hover)
      b_aim    = mb290_91.anm (aerial forward shooting pose)

Usage:
  blender -b --factory-startup -P scripts/bake_yf29_hover_poses.py
"""
from __future__ import annotations

import csv
import json
import math
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

REPO_ROOT = Path(r"e:\新项目#·1")
STAGEB_DIR = REPO_ROOT / "art_source" / "stageB_m30_model"
META_PATH = STAGEB_DIR / "yf29_transform_rig_meta.json"
OUT_LUA = REPO_ROOT / "ue4ss_mods" / "YF29WeaponSystem" / "Scripts" / "yf29_hover_poses.lua"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import render_yf29_m30_transform as tr
import render_yf29_plan2_demo as p2
import build_yf29_transform_rig as br


def unpack(x: bytes, i: int, fmt: str):
    return struct.unpack_from(">" + fmt, x, i)


def u(x: bytes, i: int) -> int:
    return unpack(x, i, "I")[0]


def quat_from_6bytes(x: bytes, i: int) -> Quaternion:
    key = int.from_bytes(x[i : i + 6], "big")
    abc = [((key >> n & 32767) - 16383.5) / 23169.77 for n in (32, 17, 2)]
    abc.insert(key & 3, (-1 if key >> 47 else 1) * math.sqrt(max(0.0, 1.0 - sum(c * c for c in abc))))
    return Quaternion([abc[-1]] + abc[:3]).normalized()


def read_anm_exact(nodes: list[bpy.types.Object], fn: str) -> list[list[tuple[Vector, Quaternion]]]:
    """Exact 4-byte-aligned sparse-bitmask decoder for all Macross 30 .anm files."""
    x = (tr.MS_DIR / fn).read_bytes()[40:]
    _, n, frames, segments = unpack(x, 12, "4H")
    cr, ct, cs, user, nr, nt, ns = unpack(x, 22, "7H")
    p = 80
    ids = []
    for count, pad in zip([cr, ct, cs, nr, nt, ns], [8, 4, 4, 4, 4, 4]):
        ids.append(unpack(x, p, f"{count}H"))
        p += 2 * ((count + pad - 1) // pad * pad)
    assert len(nodes) == n and cs == ns == user == 0, f"{fn}: n={n} vs {len(nodes)}"

    base_p = [o.location.copy() for o in nodes]
    base_q = [o.rotation_quaternion.copy() for o in nodes]
    for j, idx in enumerate(ids[0]):
        base_q[idx] = quat_from_6bytes(x, 60 + u(x, 60) + 6 * j)
    for j, idx in enumerate(ids[1]):
        base_p[idx] = Vector(unpack(x, 64 + u(x, 64) + 12 * j, "3f"))

    rot_tracks = {idx: {} for idx in ids[3]}
    pos_tracks = {idx: {} for idx in ids[4]}

    for a in range(segments):
        seg_size, off = unpack(x, 52 + u(x, 52) + 8 * a, "II")
        ff, num = unpack(x, 56 + u(x, 56) + 4 * a, "HH")
        t = off + nr * 6
        for j, idx in enumerate(ids[3]):
            rot_tracks[idx][ff] = quat_from_6bytes(x, off + 6 * j)
        for j, idx in enumerate(ids[4]):
            pos_tracks[idx][ff] = Vector(unpack(x, t + 12 * j, "3f"))
        if num == 0:
            continue
        hdr = (t + nt * 12 + 3) & ~3
        cnt_r, cnt_t, _, _ = unpack(x, hdr, "4H")
        mask_off = hdr + 8
        mask_len = ((nr + nt) * num + 7) // 8
        data_off = mask_off + mask_len

        def get_bit(bi: int) -> int:
            return (x[mask_off + (bi >> 3)] >> (7 - (bi & 7))) & 1

        rp = data_off
        for j, idx in enumerate(ids[3]):
            for k in range(num):
                if get_bit(j * num + k):
                    rot_tracks[idx][ff + 1 + k] = quat_from_6bytes(x, rp)
                    rp += 6
        tp = data_off + cnt_r * 6
        for j, idx in enumerate(ids[4]):
            for k in range(num):
                if get_bit(nr * num + j * num + k):
                    pos_tracks[idx][ff + 1 + k] = Vector(unpack(x, tp, "3f"))
                    tp += 12

    def sample_track(mp: dict[int, Vector | Quaternion], f: int, is_quat: bool):
        if f in mp:
            return mp[f]
        ks = sorted(mp.keys())
        if f <= ks[0]:
            return mp[ks[0]]
        if f >= ks[-1]:
            return mp[ks[-1]]
        for i in range(len(ks) - 1):
            if ks[i] <= f <= ks[i + 1]:
                u0 = (f - ks[i]) / (ks[i + 1] - ks[i])
                return mp[ks[i]].slerp(mp[ks[i + 1]], u0) if is_quat else mp[ks[i]].lerp(mp[ks[i + 1]], u0)
        return mp[ks[-1]]

    out = []
    for f in range(frames):
        fr = []
        for idx in range(n):
            pv = sample_track(pos_tracks[idx], f, False) if idx in pos_tracks else base_p[idx]
            qv = sample_track(rot_tracks[idx], f, True) if idx in rot_tracks else base_q[idx]
            fr.append((pv.copy(), qv.copy()))
        out.append(fr)
    return out


def main() -> int:
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    bone_order: list[str] = meta["bone_order"]
    rest_pos_bl = {b: Vector((v[0], -v[1], v[2])) for b, v in meta["rest_pos_ue"].items()}

    # 1. Read exact AC8 alignment from build_yf29_transform_rig
    ac8_mn, ac8_mx, ac8_size, ac8_center = br.get_ac8_reference_bounds()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    csv_rows = list(csv.reader(tr.CSV_PATH.open(encoding="utf-8-sig")))[1:]

    gg_nodes, gg_meshes = p2.read_mdl_no_decals("gg_290", csv_rows)
    hollow_airbreak = {"l_air_break", "l_air_break2", "r_air_break", "r_air_break2"}
    keep_gg_meshes = [ob for ob in gg_meshes if ob.parent.name[len("gg_290_") :] not in hollow_airbreak]

    # Exact transformation clips for rest & Battroid reference
    f2g_0 = list(reversed(read_anm_exact(gg_nodes, "mg290_47.anm")))[0]
    f2g_end = list(reversed(read_anm_exact(gg_nodes, "mg290_47.anm")))[-1]
    g2b_end = tr.apply_g2b_seam_fix(read_anm_exact(gg_nodes, "mg290_48.anm"))[-1]

    # Read GERWALK hover clips BEFORE reparenting
    g_clips_raw = {
        "g_idle":  read_anm_exact(gg_nodes, "mg290_63.anm"),
        "g_fwd":   read_anm_exact(gg_nodes, "mg290_13.anm"),
        "g_back":  read_anm_exact(gg_nodes, "mg290_14.anm"),
        "g_left":  read_anm_exact(gg_nodes, "mg290_15.anm"),
        "g_right": read_anm_exact(gg_nodes, "mg290_16.anm"),
        "g_aim":   read_anm_exact(gg_nodes, "mg290_64.anm"),
    }

    # Align gg_290 identically to build_yf29_transform_rig.py
    gg_align = bpy.data.objects.new("GG290_AlignPivot", None)
    scene.collection.objects.link(gg_align)
    gg_align.rotation_mode = "QUATERNION"
    gg_nodes[0].parent = gg_align

    def apply_gg_pose(pose):
        for o, (pos, q) in zip(gg_nodes, pose):
            o.location = pos
            o.rotation_quaternion = q
        gg_nodes[0].rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
        bpy.context.view_layer.update()

    gg_align.rotation_quaternion = Quaternion((0, 0, 1), math.pi / 2)
    apply_gg_pose(f2g_0)
    nose_n = next(n for n in gg_nodes if n.name.endswith("_henkei3"))
    tail_n = next(n for n in gg_nodes if n.name.endswith("_l_asi"))
    if (nose_n.matrix_world.translation - tail_n.matrix_world.translation).x < 0:
        gg_align.rotation_quaternion = Quaternion((0, 0, 1), -math.pi / 2)
        bpy.context.view_layer.update()

    raw_mn, raw_mx = p2.world_bbox(keep_gg_meshes)
    scale_factor = ac8_size.y / (raw_mx.y - raw_mn.y)
    gg_align.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()
    sc_mn, sc_mx = p2.world_bbox(keep_gg_meshes)
    sc_center = (sc_mn + sc_mx) * 0.5
    gg_align.location = Vector((ac8_mx.x - sc_mx.x, ac8_center.y - sc_center.y, ac8_mx.z - sc_mx.z))
    bpy.context.view_layer.update()

    # Record exact rest_world_q in Fighter f2g_0 for each bone in bone_order!
    gg_by_short = {n.name[len("gg_290_") :]: n for n in gg_nodes}
    rest_world_q: dict[str, Quaternion] = {}
    for b in bone_order:
        short = b[3:]
        if short in gg_by_short:
            rest_world_q[b] = gg_by_short[short].matrix_world.to_quaternion().normalized()
        else:
            # Transplanted gb_290 air_break / cover -> inherit l_sune / r_sune rest orientation
            side = "l" if short.startswith("l_") else "r"
            rest_world_q[b] = gg_by_short[f"{side}_sune"].matrix_world.to_quaternion().normalized()

    # Exact sune-local rest offsets for transplanted bay bones (for closed state during hover)
    bay_sune_rel = {}
    for side in ("l", "r"):
        s_b = f"BN_{side}_sune"
        for short in (f"{side}_air_break", f"{side}_air_break_cover", f"{side}_air_break2", f"{side}_air_break2_cover"):
            b = f"BN_{short}"
            bay_sune_rel[b] = (s_b, rest_pos_bl[b] - rest_pos_bl[s_b])

    def capture_current_gg_ue() -> dict[str, tuple[float, ...]]:
        """Capture all 102 bones in UE5 Component-Space from current gg_nodes world matrices."""
        out: dict[str, tuple[float, ...]] = {}
        for b in bone_order:
            short = b[3:]
            if short in gg_by_short and b not in bay_sune_rel:
                mw = gg_by_short[short].matrix_world
                pos_bl = mw.translation
                q_delta_bl = (mw.to_quaternion().normalized() @ rest_world_q[b].inverted()).normalized()
                px, py, pz = br.bl_pos_to_ue(pos_bl)
                qx, qy, qz, qw = br.bl_quat_to_ue(q_delta_bl)
                out[b] = (px, py, pz, qx, qy, qz, qw)
        # Closed leg missile bays follow BN_l/r_sune rigidly
        for b, (s_b, rel_bl) in bay_sune_rel.items():
            s_mw = gg_by_short[s_b[3:]].matrix_world
            s_q_delta = (s_mw.to_quaternion().normalized() @ rest_world_q[s_b].inverted()).normalized()
            pos_bl = s_mw.translation + (s_q_delta @ rel_bl)
            px, py, pz = br.bl_pos_to_ue(pos_bl)
            qx, qy, qz, qw = br.bl_quat_to_ue(s_q_delta)
            out[b] = (px, py, pz, qx, qy, qz, qw)
        return out

    # Align GERWALK hover clip root offset smoothly to f2g_end so there is ZERO position pop on blend!
    apply_gg_pose(f2g_end)
    g_anchor_kosi = gg_by_short["kosi"].matrix_world.translation.copy()

    def sample_indices(n_total: int, target_count: int) -> list[int]:
        if n_total <= target_count:
            return list(range(n_total))
        return [round(i * (n_total - 1) / (target_count - 1)) for i in range(target_count)]

    baked_clips: dict[str, list[dict[str, tuple[float, ...]]]] = {}

    # Bake GERWALK clips (subsample 101f -> 17f smooth loop; g_aim -> 5f crisp aiming frames)
    for cname, raw_frames in g_clips_raw.items():
        idxs = sample_indices(len(raw_frames), 5 if cname == "g_aim" else 17)
        # Measure kosi shift at frame 0 relative to f2g_end so GERWALK stays anchored to aircraft center
        apply_gg_pose(raw_frames[0])
        kosi_shift_bl = g_anchor_kosi - gg_by_short["kosi"].matrix_world.translation
        frames_ue = []
        for fi in idxs:
            apply_gg_pose(raw_frames[fi])
            # Shift align pivot slightly so kosi matches f2g_end center while preserving vertical hover bob
            saved_loc = gg_align.location.copy()
            gg_align.location = saved_loc + Vector((kosi_shift_bl.x, kosi_shift_bl.y, kosi_shift_bl.z))
            bpy.context.view_layer.update()
            frames_ue.append(capture_current_gg_ue())
            gg_align.location = saved_loc
            bpy.context.view_layer.update()
        baked_clips[cname] = frames_ue
        print(f"[BAKE-G] {cname:8s}: {len(frames_ue)} frames (from {len(raw_frames)}f)")

    # 2. Load gb_290 for Battroid pure-aerial hover clips & retarget cleanly onto gg_290 locked at g2b_end!
    gb_nodes, _ = p2.read_mdl_no_decals("gb_290", csv_rows)
    gb_by_short = {n.name[len("gb_290_") :]: n for n in gb_nodes}
    b_clips_raw = {
        "b_idle":  read_anm_exact(gb_nodes, "mb290_63.anm"),
        "b_fwd":   read_anm_exact(gb_nodes, "mb290_36.anm"),
        "b_boost": read_anm_exact(gb_nodes, "mb290_46.anm"),
        "b_back":  read_anm_exact(gb_nodes, "mb290_37.anm"),
        "b_left":  read_anm_exact(gb_nodes, "mb290_38.anm"),
        "b_right": read_anm_exact(gb_nodes, "mb290_39.anm"),
        "b_aim":   read_anm_exact(gb_nodes, "mb290_91.anm"),
    }
    # CRITICAL: Use mb290_63[0] (b_idle) as the retarget reference, NOT mb290_47[0]!
    # mb290_63[0] matches g2b_end (mg290_48[-1]) within ~1-2 deg on every leg/arm joint,
    # whereas mb290_47[0] had a +24 deg outward left-leg twist that caused a -24 deg inward leg cross!
    gb_ref_pose = b_clips_raw["b_idle"][0]

    # Align gb_290 world axes identically to gg_290 (Z-up, facing +X forward!)
    gb_align = bpy.data.objects.new("GB290_AlignPivot", None)
    scene.collection.objects.link(gb_align)
    gb_align.rotation_mode = "QUATERNION"
    gb_nodes[0].parent = gb_align
    gb_align.rotation_quaternion = gg_align.rotation_quaternion.copy()

    def apply_gb_pose(pose):
        for o, (pos, q) in zip(gb_nodes, pose):
            o.location = pos
            o.rotation_quaternion = q
        gb_nodes[0].rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
        bpy.context.view_layer.update()

    # Check forward facing of gb_290 vs gg_290 in Battroid base pose
    apply_gb_pose(gb_ref_pose)
    gb_nose_dir = (gb_by_short["r_buki_fix"].matrix_world.translation - gb_by_short["se1"].matrix_world.translation).x
    if gb_nose_dir < 0:
        gb_align.rotation_quaternion = Quaternion((0, 0, 1), math.pi) @ gb_align.rotation_quaternion
        bpy.context.view_layer.update()

    # Capture reference world orientations on gb_290 at mb290_63[0]
    apply_gb_pose(gb_ref_pose)
    gb_ref_world_q = {s: n.matrix_world.to_quaternion().normalized() for s, n in gb_by_short.items()}
    gb_ref_kosi_pos = gb_by_short["kosi"].matrix_world.translation.copy()

    # Capture reference world orientations & exact waist-to-hip vector on gg_290 at g2b_end (seam-free locked Battroid!)
    apply_gg_pose(g2b_end)
    gg_bref_local = {n.name[len("gg_290_") :]: (n.location.copy(), n.rotation_quaternion.copy()) for n in gg_nodes}
    gg_bref_world_q = {s: n.matrix_world.to_quaternion().normalized() for s, n in gg_by_short.items()}
    gg_ref_mune_pos = gg_by_short["mune"].matrix_world.translation.copy()
    gg_ref_mid_hip_offset = (
        (gg_by_short["l_momo"].matrix_world.translation + gg_by_short["r_momo"].matrix_world.translation) * 0.5
        - gg_ref_mune_pos
    )

    # Hierarchical order of the 29 animated combat joints in gg_290 (parents before children!)
    combat_joints = [
        "kosi", "mune", "mune2", "kubi", "atama",
        "r_kata", "r_nino", "r_nino_02", "r_nino_03", "r_ude", "r_te", "r_te_02",
        "l_kata", "l_nino", "l_nino_02", "l_nino_03", "l_ude", "l_te", "l_te_02",
        "l_momo", "l_sune", "l_asi", "l_kakato", "l_tsume",
        "r_momo", "r_sune", "r_asi", "r_kakato", "r_tsume",
    ]
    # Map each joint to its parent in gb_290 (for computing pure joint-hinge world delta!)
    gb_joint_parent = {
        s: (gb_by_short[s].parent.name[len("gb_290_") :] if gb_by_short[s].parent else None)
        for s in combat_joints
        if s in gb_by_short
    }

    def apply_retargeted_b_frame(gb_frame):
        # 1. Start gg_290 from exact seam-free g2b_end
        apply_gg_pose(g2b_end)
        # 2. Evaluate gb_290 at gb_frame
        apply_gb_pose(gb_frame)
        gb_cur_world_q = {s: n.matrix_world.to_quaternion().normalized() for s, n in gb_by_short.items()}
        # 3. For each combat joint in parent-to-child order, apply world-space hinge delta cleanly!
        kosi_delta_w = (gb_cur_world_q["kosi"] @ gb_ref_world_q["kosi"].inverted()).normalized()
        for j in combat_joints:
            if j not in gg_by_short or j not in gb_cur_world_q:
                continue
            par_gb = gb_joint_parent.get(j)
            # Local hinge delta in world space (invariant to gg vs gb local bone axes!):
            if j == "kosi" or j == "mune" or not par_gb or par_gb not in gb_cur_world_q:
                q_delta_w = (gb_cur_world_q[j] @ gb_ref_world_q[j].inverted()).normalized()
            else:
                q_cur_rel = (gb_cur_world_q[par_gb].inverted() @ gb_cur_world_q[j]).normalized()
                q_ref_rel = (gb_ref_world_q[par_gb].inverted() @ gb_ref_world_q[j]).normalized()
                # Convert parent-relative delta into world frame of parent's reference orientation
                q_delta_w = (gb_ref_world_q[par_gb] @ q_cur_rel @ q_ref_rel.inverted() @ gb_ref_world_q[par_gb].inverted()).normalized()
            # Apply q_delta_w around gg_290 joint's reference orientation in current gg parent's frame
            gg_node = gg_by_short[j]
            par_gg_q = gg_node.parent.matrix_world.to_quaternion().normalized()
            # Parent has already rotated by R_par_delta = par_gg_q @ gg_bref_par_q^-1
            par_gg_short = gg_node.parent.name[len("gg_290_") :]
            if par_gg_short in gg_bref_world_q:
                r_par_delta = (par_gg_q @ gg_bref_world_q[par_gg_short].inverted()).normalized()
            else:
                r_par_delta = Quaternion((1, 0, 0, 0))
            target_w = (r_par_delta @ q_delta_w @ gg_bref_world_q[j]).normalized()
            gg_node.rotation_quaternion = (par_gg_q.inverted() @ target_w).normalized()
            bpy.context.view_layer.update()

            # CRITICAL WAIST-PIVOT LOCK: In gb_290, kosi & mune share the exact same waist pivot,
            # whereas in gg_290 kosi's transform origin is offset ~150 cm from mune.
            # After rotating kosi, translate kosi so the hip midpoint (l_momo + r_momo)/2 stays rigidly
            # anchored at mune + (kosi_delta_w @ gg_ref_mid_hip_offset) -> 0.00 mm hip-to-crotch separation!
            if j == "kosi":
                cur_mune_w = gg_by_short["mune"].matrix_world.translation
                cur_mid_hip_w = (
                    gg_by_short["l_momo"].matrix_world.translation + gg_by_short["r_momo"].matrix_world.translation
                ) * 0.5
                desired_mid_hip_w = cur_mune_w + (kosi_delta_w @ gg_ref_mid_hip_offset)
                delta_w = desired_mid_hip_w - cur_mid_hip_w
                if delta_w.length > 1e-6:
                    k_par_inv = gg_node.parent.matrix_world.inverted()
                    local_shift = k_par_inv.to_3x3() @ delta_w
                    gg_node.location = gg_node.location + local_shift
                    bpy.context.view_layer.update()

        # Subtle vertical hover bob from gb_290 kosi translation
        dk = (gb_by_short["kosi"].matrix_world.translation - gb_ref_kosi_pos) * scale_factor
        # Clamp hover bob to clean +/-25 cm vertical
        bob_z = max(-25.0, min(25.0, dk.z))
        return Vector((0.0, 0.0, bob_z))

    for cname, raw_frames in b_clips_raw.items():
        idxs = sample_indices(len(raw_frames), 5 if cname == "b_aim" else 17)
        frames_ue = []
        for fi in idxs:
            bob = apply_retargeted_b_frame(raw_frames[fi])
            saved_loc = gg_align.location.copy()
            gg_align.location = saved_loc + bob
            bpy.context.view_layer.update()
            frames_ue.append(capture_current_gg_ue())
            gg_align.location = saved_loc
            bpy.context.view_layer.update()
        baked_clips[cname] = frames_ue
        print(f"[BAKE-B] {cname:8s}: {len(frames_ue)} frames (from {len(raw_frames)}f)")

    # Write compact Lua module
    lines = [
        "-- Auto-generated by scripts/bake_yf29_hover_poses.py",
        "-- Macross 30 pure aerial hover/flight & gun-aim poses for SK_YF29_Transform (UE5 Component-Space).",
        "local M = {}",
        "M.rest_pos_ue = {",
    ]
    for b in bone_order:
        p = meta["rest_pos_ue"][b]
        lines.append(f'    ["{b}"] = {{{p[0]:.2f},{p[1]:.2f},{p[2]:.2f}}},')
    lines.append("}")
    # Virtual -X rear hinges for lower leg missile bay covers in UE5 cm (exact DX Chogokin mechanism!)
    lines.append("M.lower_cover_hinge_ue = {")
    lines.append('    ["BN_l_air_break2_cover"] = {-275.70,-240.10,2.50},')
    lines.append('    ["BN_r_air_break2_cover"] = {-275.70,239.70,2.50},')
    lines.append("}")
    lines.append("M.clips = {")
    for cname, frames in baked_clips.items():
        lines.append(f"    {cname} = {{")
        for fr in frames:
            nums = []
            for b in bone_order:
                px, py, pz, qx, qy, qz, qw = fr[b]
                nums.append(f"{px:.2f},{py:.2f},{pz:.2f},{qx:.5f},{qy:.5f},{qz:.5f},{qw:.5f}")
            lines.append("        {" + ",".join(nums) + "},")
        lines.append("    },")
    lines.append("}")
    lines.append("return M")

    OUT_LUA.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[LUA] Saved {OUT_LUA} ({OUT_LUA.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
