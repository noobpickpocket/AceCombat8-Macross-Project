"""Render DX Chogokin / Anime-accurate GERWALK (G) & Battroid (B) leg micro-missile bay
lateral-swivel (around shin local Y pin!) + rear-hinged cover opening preview.

Matches the real DX Chogokin YF-29 mechanism:
  - Upper pod (BN_l/r_air_break) swivels +Y so its long body points horizontal-forward and its cover hinge swings to the REAR.
  - Lower pod (BN_l/r_air_break2) swivels -Y so its long body ALSO points horizontal-forward and its cover hinge swings to the REAR.
  - Both hinged covers flip cleanly open outward-backward (~105 deg), exposing the full staggered twin rows of red micro-missiles!
"""
from __future__ import annotations

import json
import math
import re
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

REPO_ROOT = Path(r"e:\新项目#·1")
STAGEB_DIR = REPO_ROOT / "art_source" / "stageB_m30_model"
BLEND_PATH = STAGEB_DIR / "YF29_Transform_Rigged.blend"
META_PATH = STAGEB_DIR / "yf29_transform_rig_meta.json"
POSES_LUA = REPO_ROOT / "ue4ss_mods" / "YF29WeaponSystem" / "Scripts" / "yf29_transform_poses.lua"
ART_DIR = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\7ad7f078-9da4-4293-8ade-28c17e3c3046")
OUT_DIR = STAGEB_DIR / "transform_test"
OUT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import render_yf29_m30_transform as tr
import render_yf29_gb_leg_missiles as base_ren


def apply_pose_dx_chogokin_bays(
    arm: bpy.types.Object,
    base_pose: dict[str, tuple[Vector, Quaternion]],
    rest_pos_bl: dict[str, Vector],
    swivel_alpha: float,
    cover_alpha: float,
    is_battroid: bool,
    outward_pop_cm: float = 14.0,
    cover_deg: float = 122.0,
):
    """Apply Component-Space pose + DX Chogokin lateral-Y-pin swivel with automatic horizon leveling
    so BOTH pods turn 100% horizontal parallel to the aircraft fuselage, with BOTH cover hinges
    at the rear opening outward-backward!"""
    for pb in arm.pose.bones:
        bname = pb.name
        if bname not in base_pose:
            continue
        p_bl, q_bl = base_pose[bname]
        pb.matrix = Matrix.Translation(p_bl) @ q_bl.to_matrix().to_4x4()

    pod_specs = [
        # (sune, pod, cover, side_sign [+1 left (+Y_bl), -1 right (-Y_bl)], is_lower, cover_open_sign)
        ("BN_l_sune", "BN_l_air_break",  "BN_l_air_break_cover",  +1.0, False, +1.0),
        ("BN_l_sune", "BN_l_air_break2", "BN_l_air_break2_cover", +1.0, True,  -1.0),
        ("BN_r_sune", "BN_r_air_break",  "BN_r_air_break_cover",  -1.0, False, -1.0),
        ("BN_r_sune", "BN_r_air_break2", "BN_r_air_break2_cover", -1.0, True,  +1.0),
    ]

    for sune_name, pod_name, cov_name, side, is_lower, cov_sign in pod_specs:
        s_p, s_q = base_pose[sune_name]
        M_sune_pose = Matrix.Translation(s_p) @ s_q.to_matrix().to_4x4()

        # Automatic horizon-leveling swivel angle around shin local +Y!
        # Aligns upper pod (+X) and lower pod (-X) dead-horizontal with aircraft +X forward!
        sune_up = s_q @ Vector((1.0, 0.0, 0.0))
        sune_fwd = s_q @ Vector((0.0, 0.0, -1.0))
        theta_upper = math.degrees(math.atan2(sune_fwd.x, sune_up.x))
        pod_y_deg = (theta_upper - 180.0) if is_lower else theta_upper

        pod_rel_pos = rest_pos_bl[pod_name] - rest_pos_bl[sune_name]
        cov_rel_pos = rest_pos_bl[cov_name] - rest_pos_bl[pod_name]

        # Subtle outward clearance along shin local +/-Y pin so pods clear calf panels smoothly while spinning
        pop_vec = Vector((0.0, side * outward_pop_cm * swivel_alpha, 0.0))

        # Swivel around lateral side pin (shin local +Y!) -> pod rotates into exact horizontal rack!
        q_swivel = Quaternion((0.0, 1.0, 0.0), math.radians(pod_y_deg * swivel_alpha))
        M_pod_local = Matrix.Translation(pod_rel_pos + pop_vec) @ q_swivel.to_matrix().to_4x4()
        M_pod_pose = M_sune_pose @ M_pod_local

        # Hinged cover swings outward-backward around pod local +Z (hinge is cleanly at the rear!)
        q_cov = Quaternion((0.0, 0.0, 1.0), math.radians(cov_sign * cover_deg * cover_alpha))
        M_cov_local = Matrix.Translation(cov_rel_pos) @ q_cov.to_matrix().to_4x4()
        M_cov_pose = M_pod_pose @ M_cov_local

        arm.pose.bones[pod_name].matrix = M_pod_pose
        arm.pose.bones[cov_name].matrix = M_cov_pose

    bpy.context.view_layer.update()


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    rest_pos_bl = {k: Vector((v[0], -v[1], v[2])) for k, v in meta["rest_pos_ue"].items()}

    _, pose_g = base_ren.load_lua_clip_frame("f2g", -1)
    _, pose_b = base_ren.load_lua_clip_frame("g2b", -1)

    cam = base_ren.setup_scene_and_materials(mesh_obj)
    scene = bpy.context.scene

    # Add a dedicated side-fill light on the left flank (+Y) so the red micro-missile grid pops cleanly!
    ld = bpy.data.lights.new("SideFlankLight", type="AREA")
    ld.energy = 3.5e6
    ld.size = 800.0
    ld.color = (1.0, 0.98, 0.95)
    lo = bpy.data.objects.new("SideFlankLight", ld)
    scene.collection.objects.link(lo)
    lo.location = (250.0, 1600.0, -100.0)
    lo.rotation_euler = (Vector((200.0, 150.0, -250.0)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    # 1. Render 2x2 high-res comparison sheet (640x480 each -> 1280x960):
    #    Top-Left:  GERWALK side-profile close-up (matching user's DX Chogokin photo angle!)
    #    Top-Right: GERWALK 3/4 full-body view
    #    Bot-Left:  Battroid side-profile close-up
    #    Bot-Right: Battroid 3/4 full-body view
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    scene.cycles.samples = 36

    g_side = ((220.0, 1450.0, -220.0), (240.0, 180.0, -260.0))
    g_34   = ((1650.0, 2100.0, 120.0), (220.0, 0.0, -220.0))
    b_side = ((420.0, 1550.0, -300.0), (420.0, 150.0, -340.0))
    b_34   = ((1750.0, 2200.0, 120.0), (350.0, 0.0, -260.0))

    panels = []
    for label, pose, cspec, is_b in [
        ("g_side_open", pose_g, g_side, False),
        ("g_34_open",   pose_g, g_34,   False),
        ("b_side_open", pose_b, b_side, True),
        ("b_34_open",   pose_b, b_34,   True),
    ]:
        base_ren.aim_camera(cam, cspec[0], cspec[1])
        apply_pose_dx_chogokin_bays(arm, pose, rest_pos_bl, 1.0, 1.0, is_b)
        rgb = base_ren.render_to_rgb(OUT_DIR / f"_tmp_dx_{label}.png")
        panels.append(rgb)

    grid = np.concatenate([
        np.concatenate([panels[0], panels[1]], axis=1),
        np.concatenate([panels[2], panels[3]], axis=1),
    ], axis=0)
    sheet_path = OUT_DIR / "YF29_DX_LegMissileBays_v2_Check.png"
    base_ren.save_rgb_png(grid, sheet_path)
    base_ren.save_rgb_png(grid, ART_DIR / "YF29_DX_LegMissileBays_v2_Check.png")
    print("[OK] Saved DX v2 2x2 sheet:", sheet_path)

    # 2. Render 25fps smooth animated GIF (side-by-side G side-3/4 + B side-3/4, 360x320 each -> 720x320, 48 frames)
    scene.render.resolution_x = 360
    scene.render.resolution_y = 320
    scene.cycles.samples = 14

    g_gif_cam = ((650.0, 1650.0, -140.0), (240.0, 120.0, -240.0))
    b_gif_cam = ((850.0, 1750.0, -200.0), (400.0, 80.0, -300.0))

    gif_frames = []
    for fi in range(48):
        if fi <= 5 or fi >= 45:
            sw, cv = 0.0, 0.0
        elif fi <= 19:
            t = (fi - 5) / 14.0
            sw = base_ren.smoothstep(min(1.0, t / 0.65))
            cv = base_ren.smoothstep(max(0.0, min(1.0, (t - 0.35) / 0.65)))
        elif fi <= 33:
            sw, cv = 1.0, 1.0
        else:
            t = 1.0 - (fi - 33) / 12.0
            sw = base_ren.smoothstep(min(1.0, t / 0.65))
            cv = base_ren.smoothstep(max(0.0, min(1.0, (t - 0.35) / 0.65)))

        base_ren.aim_camera(cam, g_gif_cam[0], g_gif_cam[1])
        apply_pose_dx_chogokin_bays(arm, pose_g, rest_pos_bl, sw, cv, False)
        img_g = base_ren.render_to_rgb(OUT_DIR / "_tmp_dx_gif_g.png")

        base_ren.aim_camera(cam, b_gif_cam[0], b_gif_cam[1])
        apply_pose_dx_chogokin_bays(arm, pose_b, rest_pos_bl, sw, cv, True)
        img_b = base_ren.render_to_rgb(OUT_DIR / "_tmp_dx_gif_b.png")

        gif_frames.append(np.concatenate([img_g, img_b], axis=1))

    gif_out = OUT_DIR / "YF29_DX_LegMissileBays_v2.gif"
    base_ren.encode_gif_from_frames(gif_frames, gif_out, delay_cs=4)
    base_ren.encode_gif_from_frames(gif_frames, ART_DIR / "YF29_DX_LegMissileBays_v2.gif", delay_cs=4)
    print(f"[OK] Saved DX v2 25fps GIF ({len(gif_frames)} frames): {gif_out}")


if __name__ == "__main__":
    main()
