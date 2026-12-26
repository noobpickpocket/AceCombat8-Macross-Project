import bpy, json, math, pathlib, sys
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, r"e:\新项目#·1\scripts")
import render_yf29_gb_leg_missiles as base_ren

bpy.ops.wm.open_mainfile(filepath=r"e:\新项目#·1\art_source\stageB_m30_model\YF29_Transform_Rigged.blend")
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
meta = json.loads(pathlib.Path(r"e:\新项目#·1\art_source\stageB_m30_model\yf29_transform_rig_meta.json").read_text(encoding="utf-8"))
rest_pos_bl = {k: Vector((v[0], -v[1], v[2])) for k, v in meta["rest_pos_ue"].items()}

_, pose_g = base_ren.load_lua_clip_frame("f2g", -1)
_, pose_b = base_ren.load_lua_clip_frame("g2b", -1)

# Find exact -X rear hinge point of BN_l_air_break2_cover and BN_r_air_break2_cover in rest pose!
mesh = mesh_obj.data
vgroups = {vg.index: vg.name for vg in mesh_obj.vertex_groups}
lower_rear_hinge_bl = {}
for side, cov_n in [("l", "BN_l_air_break2_cover"), ("r", "BN_r_air_break2_cover")]:
    pts = [mesh_obj.matrix_world @ v.co for v in mesh.vertices if v.groups and vgroups[max(v.groups, key=lambda g: g.weight).group] == cov_n]
    xmin = min(p.x for p in pts)
    # Rear-outer edge at xmin (outermost Y = max Y on left, min Y on right)
    rear_pts = [p for p in pts if p.x <= xmin + 15.0]
    hx = sum(p.x for p in rear_pts) / len(rear_pts)
    hy = max(p.y for p in rear_pts) if side == "l" else min(p.y for p in rear_pts)
    hz = sum(p.z for p in rear_pts) / len(rear_pts)
    lower_rear_hinge_bl[cov_n] = Vector((hx, hy, hz))
    print(f"Virtual rear hinge for {cov_n}: BL=({hx:.1f}, {hy:.1f}, {hz:.1f})")

cam = base_ren.setup_scene_and_materials(mesh_obj)
scene = bpy.context.scene
ld = bpy.data.lights.new("SideFlankLight", type="AREA")
ld.energy = 3.5e6; ld.size = 800.0; ld.color = (1.0, 0.98, 0.95)
lo = bpy.data.objects.new("SideFlankLight", ld)
scene.collection.objects.link(lo)
lo.location = (250.0, 1600.0, -100.0)
lo.rotation_euler = (Vector((200.0, 150.0, -250.0)) - lo.location).to_track_quat("-Z", "Y").to_euler()

def apply_unified_dx_bays(base_pose, swivel_alpha, cover_alpha, cover_deg=100.0, pop_cm=14.0):
    for pb in arm.pose.bones:
        if pb.name in base_pose:
            p, q = base_pose[pb.name]
            pb.matrix = Matrix.Translation(p) @ q.to_matrix().to_4x4()

    # BOTH upper AND lower pods rotate in the EXACT SAME direction (+theta around shin local +Y)!
    # AND BOTH covers hinge at their -X (rear!) end, flipping cleanly open outward-backward (~88 deg),
    # so BOTH red covers stand on the right/rear with their black openings facing LEFT toward the red missiles!
    specs = [
        ("BN_l_sune", "BN_l_air_break",  "BN_l_air_break_cover",  +1.0, False),
        ("BN_l_sune", "BN_l_air_break2", "BN_l_air_break2_cover", +1.0, True),
        ("BN_r_sune", "BN_r_air_break",  "BN_r_air_break_cover",  -1.0, False),
        ("BN_r_sune", "BN_r_air_break2", "BN_r_air_break2_cover", -1.0, True),
    ]
    for sune_n, pod_n, cov_n, side, is_lower in specs:
        s_p, s_q = base_pose[sune_n]
        M_sune = Matrix.Translation(s_p) @ s_q.to_matrix().to_4x4()

        # Automatic horizon-leveling swivel angle: SAME +theta for BOTH upper and lower pods!
        sune_up = s_q @ Vector((1.0, 0.0, 0.0))
        sune_fwd = s_q @ Vector((0.0, 0.0, -1.0))
        theta_deg = math.degrees(math.atan2(sune_fwd.x, sune_up.x))

        pod_rel = rest_pos_bl[pod_n] - rest_pos_bl[sune_n]
        pop_vec = Vector((0.0, side * pop_cm * swivel_alpha, 0.0))
        M_pod = M_sune @ Matrix.Translation(pod_rel + pop_vec) @ Quaternion((0, 1, 0), math.radians(theta_deg * swivel_alpha)).to_matrix().to_4x4()

        # Cover opening around -X (rear!) hinge:
        #   Upper cover bone pivot IS already at -X!
        #   Lower cover bone pivot is at +X, so we rotate around its virtual -X rear hinge!
        q_cov = Quaternion((0, 0, 1), math.radians(side * cover_deg * cover_alpha))
        if not is_lower:
            cov_rel = rest_pos_bl[cov_n] - rest_pos_bl[pod_n]
            M_cov = M_pod @ Matrix.Translation(cov_rel) @ q_cov.to_matrix().to_4x4()
        else:
            # Virtual hinge H in pod local coords:
            h_in_pod = lower_rear_hinge_bl[cov_n] - rest_pos_bl[pod_n]
            cov_from_h = rest_pos_bl[cov_n] - lower_rear_hinge_bl[cov_n]
            M_cov_local = Matrix.Translation(h_in_pod) @ q_cov.to_matrix().to_4x4() @ Matrix.Translation(cov_from_h)
            M_cov = M_pod @ M_cov_local

        arm.pose.bones[pod_n].matrix = M_pod
        arm.pose.bones[cov_n].matrix = M_cov

    bpy.context.view_layer.update()

scene.render.resolution_x = 640
scene.render.resolution_y = 480
scene.cycles.samples = 28

g_side = ((220.0, 1550.0, -220.0), (220.0, 150.0, -260.0))
g_34   = ((1650.0, 2100.0, 120.0), (220.0, 0.0, -220.0))
b_side = ((420.0, 1650.0, -300.0), (400.0, 150.0, -340.0))
b_34   = ((1750.0, 2200.0, 120.0), (350.0, 0.0, -260.0))

out_dir = pathlib.Path(r"e:\新项目#·1\art_source\stageB_m30_model\transform_test")
art_dir = pathlib.Path(r"C:\Users\Administrator\.gemini\antigravity\brain\7ad7f078-9da4-4293-8ade-28c17e3c3046")

panels = []
for lbl, pose, cspec in [
    ("g_side", pose_g, g_side),
    ("g_34",   pose_g, g_34),
    ("b_side", pose_b, b_side),
    ("b_34",   pose_b, b_34),
]:
    base_ren.aim_camera(cam, cspec[0], cspec[1])
    apply_unified_dx_bays(pose, 1.0, 1.0)
    panels.append(base_ren.render_to_rgb(out_dir / f"_tmp_v3_{lbl}.png"))

grid = np.concatenate([
    np.concatenate([panels[0], panels[1]], axis=1),
    np.concatenate([panels[2], panels[3]], axis=1),
], axis=0)
base_ren.save_rgb_png(grid, out_dir / "YF29_DX_LegMissileBays_v3_Check.png")
base_ren.save_rgb_png(grid, art_dir / "YF29_DX_LegMissileBays_v3_Check.png")
print("[OK] Saved YF29_DX_LegMissileBays_v3_Check.png")

# Render 25fps smooth animated GIF (side-by-side G + B, 360x320 each -> 720x320, 48 frames)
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
    apply_unified_dx_bays(pose_g, sw, cv)
    img_g = base_ren.render_to_rgb(out_dir / "_tmp_v3_gif_g.png")

    base_ren.aim_camera(cam, b_gif_cam[0], b_gif_cam[1])
    apply_unified_dx_bays(pose_b, sw, cv)
    img_b = base_ren.render_to_rgb(out_dir / "_tmp_v3_gif_b.png")

    gif_frames.append(np.concatenate([img_g, img_b], axis=1))

gif_out = out_dir / "YF29_DX_LegMissileBays_v3.gif"
base_ren.encode_gif_from_frames(gif_frames, gif_out, delay_cs=4)
base_ren.encode_gif_from_frames(gif_frames, art_dir / "YF29_DX_LegMissileBays_v3.gif", delay_cs=4)
print(f"[OK] Saved YF29_DX_LegMissileBays_v3.gif ({len(gif_frames)} frames)")
