"""Render YF-29 Durandal Fighter-mode (F形态) leg micro-missile bay deployment animation (GIF + stills).
Transplants gb_290.mdl's full 3D leg micro-missile pods & hinged covers (l/r_air_break + l/r_air_break2 + covers)
onto the current in-game Fighter model (gf_290.mdl + we_290.mdl with v3.28 4K PBR textures) via exact
rigid-body alignment of the identical 844-vertex l_sune / r_sune shin meshes.

Usage:
  blender -b --factory-startup -P scripts/render_yf29_f_leg_missiles.py -- --mode diag
  blender -b --factory-startup -P scripts/render_yf29_f_leg_missiles.py -- --mode render
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_yf29_m30_transform as tr
import render_yf29_plan2_demo as p2
import build_yf29_m30_aircraft as b_m30

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "art_source" / "stageB_m30_model" / "transform_test"


def compute_rigid_xform(src_pts: np.ndarray, dst_pts: np.ndarray) -> Matrix:
    """Compute exact 4x4 rigid transform M (M @ src == dst) via Kabsch SVD."""
    cs = src_pts.mean(axis=0)
    cd = dst_pts.mean(axis=0)
    P = src_pts - cs
    Q = dst_pts - cd
    H = P.T @ Q
    U, S, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1, :] *= -1
        R = Vt.T @ U.T
    t = cd - R @ cs
    err = np.linalg.norm((src_pts @ R.T + t) - dst_pts, axis=1).max()
    M = Matrix.Identity(4)
    for r in range(3):
        for c in range(3):
            M[r][c] = float(R[r, c])
        M[r][3] = float(t[r])
    return M, float(err)


def build_f_leg_missile_scene(res_x: int = 720, res_y: int = 404, samples: int = 32):
    """Build current in-game Fighter model (gf_290 + we_290, v3.28 4K PBR) with gb_290's full 3D leg missile bays."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    csv_rows = list(csv.reader(tr.CSV_PATH.open(encoding="utf-8-sig")))[1:]
    cam = tr.setup_studio_cycles(res_x=res_x, res_y=res_y, samples=samples)
    s = bpy.context.scene
    s.render.fps = 25

    # 1. Load gf_290 (current in-game F-mode geometry!) + we_290 gunpod (skip gear + PS3 decals to match AC8 v3.28)
    gf_nodes, gf_meshes = p2.read_mdl_no_decals("gf_290", csv_rows)
    we_nodes, we_meshes = p2.read_mdl_no_decals("we_290", csv_rows)

    buki = next(n for n in gf_nodes if n.name.endswith("_r_buki_fix"))
    we_nodes[0].parent = buki

    # Orient gf_290 to Z-up, nose toward +X (matching AC8!)
    gf_nodes[0].rotation_quaternion = Quaternion((0, 0, 1), math.pi / 2) @ Quaternion((1, 0, 0), math.pi / 2)
    bpy.context.view_layer.update()
    nose_n = next(n for n in gf_nodes if n.name.endswith("_nose_decal"))
    tail_n = next(n for n in gf_nodes if n.name.endswith("_l_asi"))
    if (nose_n.matrix_world.translation - tail_n.matrix_world.translation).x < 0:
        gf_nodes[0].rotation_quaternion = Quaternion((0, 0, 1), -math.pi / 2) @ Quaternion((1, 0, 0), math.pi / 2)
        bpy.context.view_layer.update()

    # Remove landing gear meshes AND hollow gf_290 air_break shells (to be replaced by gb_290 3D missile pods!)
    hollow_airbreak = {"l_air_break", "l_air_break2", "r_air_break", "r_air_break2"}
    keep_gf_meshes = []
    for ob in list(gf_meshes):
        pname = ob.parent.name[len("gf_290_") :]
        if pname in b_m30.GEAR_NODES or pname in hollow_airbreak:
            bpy.data.objects.remove(ob, do_unlink=True)
        else:
            keep_gf_meshes.append(ob)

    # 2. Load gb_290 ONLY to extract the 3D leg missile bays (l/r_air_break, l/r_air_break2 & their hinged covers!)
    gb_nodes, gb_meshes = p2.read_mdl_no_decals("gb_290", csv_rows)
    bpy.context.view_layer.update()

    gb_keep_names = {
        "l_air_break", "l_air_break_cover", "l_air_break2", "l_air_break2_cover",
        "r_air_break", "r_air_break_cover", "r_air_break2", "r_air_break2_cover",
    }

    # Exact Kabsch alignment of gb_290 l_sune -> gf_290 l_sune and gb_290 r_sune -> gf_290 r_sune
    bay_nodes: dict[str, bpy.types.Object] = {}
    bay_meshes: list[bpy.types.Object] = []

    for side in ("l", "r"):
        gf_sune_node = next(n for n in gf_nodes if n.name == f"gf_290_{side}_sune")
        gb_sune_node = next(n for n in gb_nodes if n.name == f"gb_290_{side}_sune")

        gf_sune_mesh = next(m for m in keep_gf_meshes if m.parent == gf_sune_node and len(m.data.vertices) > 100)
        gb_sune_mesh = next(m for m in gb_meshes if m.parent == gb_sune_node and len(m.data.vertices) > 100)

        src_v = np.array([list(gb_sune_mesh.matrix_world @ v.co) for v in gb_sune_mesh.data.vertices], dtype=np.float64)
        dst_v = np.array([list(gf_sune_mesh.matrix_world @ v.co) for v in gf_sune_mesh.data.vertices], dtype=np.float64)
        assert len(src_v) == len(dst_v), f"{side}_sune vert mismatch: {len(src_v)} vs {len(dst_v)}"
        M_world, max_err = compute_rigid_xform(src_v, dst_v)
        print(f"[TRANSPLANT] {side}_sune exact Kabsch alignment ({len(src_v)} verts): max_err = {max_err:.5f} units")

        # Create an adapter Empty under gf_sune_node that maps gb_sune_node's local frame into gf_sune_node!
        adapter = bpy.data.objects.new(f"BayAdapter_{side}", None)
        s.collection.objects.link(adapter)
        adapter.parent = gf_sune_node
        # M_world maps gb_sune world -> gf_sune world; we want adapter.matrix_world == M_world @ gb_sune_node.matrix_world
        target_mw = M_world @ gb_sune_node.matrix_world
        adapter.matrix_parent_inverse = gf_sune_node.matrix_world.inverted()
        adapter.matrix_world = target_mw

        for short in (f"{side}_air_break", f"{side}_air_break2"):
            n = next(x for x in gb_nodes if x.name == f"gb_290_{short}")
            n.parent = adapter
            bay_nodes[short] = n
            cov = next(x for x in gb_nodes if x.name == f"gb_290_{short}_cover")
            bay_nodes[f"{short}_cover"] = cov

    # Keep only the 8 transplanted bay nodes' meshes, remove all other gb_290 meshes & unused nodes
    for ob in list(gb_meshes):
        pn = ob.parent.name[len("gb_290_") :] if ob.parent else ""
        if pn in gb_keep_names:
            bay_meshes.append(ob)
        else:
            bpy.data.objects.remove(ob, do_unlink=True)
    for n in list(gb_nodes):
        short = n.name[len("gb_290_") :]
        if short not in gb_keep_names:
            bpy.data.objects.remove(n, do_unlink=True)

    # Enhance V328_Missile material so the red warhead tips & white missile bodies pop crisply under studio light!
    m_mis = bpy.data.materials.get("V328_Missile")
    if m_mis and m_mis.use_nodes:
        bsdf = m_mis.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Metallic"].default_value = 0.25
        bsdf.inputs["Roughness"].default_value = 0.26
        bsdf.inputs["Coat Weight"].default_value = 0.5

    bpy.context.view_layer.update()

    # Recenter lights around gf_290 Fighter bounding center
    all_meshes = keep_gf_meshes + we_meshes + bay_meshes
    mn, mx = p2.world_bbox(all_meshes)
    center = (mn + mx) * 0.5
    print(f"[F-MISSILE] Aircraft bbox min={tuple(round(v,2) for v in mn)} max={tuple(round(v,2) for v in mx)} center={tuple(round(v,2) for v in center)}")

    # Re-aim studio lights at aircraft center (scaled for ~35 unit M30 size)
    for o in list(bpy.data.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)

    def add_light(name: str, offset: Vector, energy: float, size: float, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.shape = "DISK"
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        s.collection.objects.link(lo)
        lo.location = center + offset
        lo.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()

    add_light("Key", Vector((24, -26, 26)), 28000, 16, (1.0, 0.96, 0.90))
    add_light("SideFill", Vector((-6, -34, 8)), 22000, 18, (0.92, 0.96, 1.0))  # Illuminates right-side open missile warheads!
    add_light("Fill", Vector((-22, 24, 18)), 16000, 18, (0.76, 0.88, 1.0))
    add_light("Rim", Vector((-28, -8, 22)), 30000, 14, (0.78, 0.90, 1.0))
    add_light("BottomFill", Vector((4, -14, -20)), 11000, 20, (0.85, 0.90, 1.0))

    cam.data.lens = 50.0
    return cam, all_meshes, bay_nodes, center


def set_bay_open(bay_nodes: dict[str, bpy.types.Object], pod_frac: float, cover_frac: float, rest_quats: dict[str, Quaternion]):
    """Open the 4 leg missile bays cleanly outward from the Fighter flanks:
    - Stage 1 (pod_frac 0..1): air_break / air_break2 pods tilt outward ~36 deg around local Z (canonical Macross 30 axis!)
    - Stage 2 (cover_frac 0..1): hinged armor covers swing wide open ~105 deg around local Z exposing all micro-missile warheads!
    """
    # Verify signs carefully:
    # Left side (+X outward in gb_sune local):
    #   l_air_break: +Z rotation tilts rear (-Y) outward to +X (canonical mb290_rfl32: +45 deg around +Z)
    #   l_air_break_cover (hinge at +X, -Y, extends toward +Y): rotating around -Z swings +Y tip outward toward +X!
    #   l_air_break2 (rear pod): -Z rotation tilts front (+Y) outward to +X (or +Z tilts rear -Y outward!)
    #   l_air_break2_cover (hinge at +X, +Y, extends toward -Y): rotating around +Z swings -Y tip outward toward +X!
    # Right side mirrors signs!
    # Verified outward swing signs (L outward=+X, R outward=-X):
    # - Front cover (hinged rear, extends +Y): L rotates -Z, R rotates +Z -> swings OUTWARD!
    # - Rear cover (hinged front, extends -Y): L rotates +Z, R rotates -Z -> swings OUTWARD!
    pod_ang = math.radians(8.0 * pod_frac)
    cov_ang = math.radians(100.0 * cover_frac)

    rot_specs = {
        "l_air_break":        (Vector((0, 0, 1)),  pod_ang),
        "r_air_break":        (Vector((0, 0, 1)), -pod_ang),
        "l_air_break2":       (Vector((0, 0, 1)), -pod_ang),
        "r_air_break2":       (Vector((0, 0, 1)),  pod_ang),
        "l_air_break_cover":  (Vector((0, 0, 1)), -cov_ang),
        "r_air_break_cover":  (Vector((0, 0, 1)),  cov_ang),
        "l_air_break2_cover": (Vector((0, 0, 1)),  cov_ang),
        "r_air_break2_cover": (Vector((0, 0, 1)), -cov_ang),
    }
    for k, (ax, ang) in rot_specs.items():
        n = bay_nodes[k]
        n.rotation_quaternion = rest_quats[k] @ Quaternion(ax, ang)


def aim_cam_ac8(cam, az_deg: float, el_deg: float, target: Vector, dist: float):
    # +X nose forward, -Y starboard (right), +Z up
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    dr = Vector((math.cos(az) * math.cos(el), -math.sin(az) * math.cos(el), math.sin(el))).normalized()
    cam.location = target + dr * dist
    cam.rotation_euler = (-dr).to_track_quat("-Z", "Y").to_euler()


def run_diag():
    """Render 2x2 close-up & 3/4 check of CLOSED vs OPEN leg missile bays in Fighter mode."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cam, all_meshes, bay_nodes, center = build_f_leg_missile_scene(res_x=800, res_y=450, samples=32)
    rest_quats = {k: n.rotation_quaternion.copy() for k, n in bay_nodes.items()}

    s = bpy.context.scene
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"

    # Low unobstructed angles looking cleanly under the wing nacelle at BOTH front & rear leg missile bays!
    r_bay_mid = (bay_nodes["r_air_break"].matrix_world.translation + bay_nodes["r_air_break2"].matrix_world.translation) * 0.5
    shots = [
        ("01_closed_34",    0.0, 0.0, center + Vector((-1.5, 0, -0.3)),  50, -6, 46),
        ("02_open_front34", 1.0, 1.0, center + Vector((-1.5, 0, -0.3)),  50, -6, 46),
        ("03_open_rear34",  1.0, 1.0, center + Vector((-3.5, 0, -0.5)), 128, -4, 42),
        ("04_open_closeup", 1.0, 1.0, r_bay_mid + Vector((0.5, 0, -0.5)), 118, -14, 24),
    ]
    tmps = []
    for tag, pf, cf, tgt, az, el, dist in shots:
        set_bay_open(bay_nodes, pf, cf, rest_quats)
        bpy.context.view_layer.update()
        aim_cam_ac8(cam, az, el, tgt, dist)
        p = OUT_DIR / f"_fmis_{tag}.png"
        s.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tmps.append(p)

    imgs = [bpy.data.images.load(str(p)) for p in tmps]
    w, h = imgs[0].size
    grid = bpy.data.images.new("FMissileDiag", width=w * 2, height=h * 2, alpha=False)
    arr = np.zeros((h * 2, w * 2, 4), dtype=np.float32)
    for idx, (r, c) in enumerate([(1, 0), (1, 1), (0, 0), (0, 1)]):
        px = np.array(imgs[idx].pixels[:], dtype=np.float32).reshape((h, w, 4))
        arr[r * h : (r + 1) * h, c * w : (c + 1) * w, :] = px
    arr[h - 1 : h + 1, :, :3] = 0.3
    arr[:, w - 1 : w + 1, :3] = 0.3
    grid.pixels.foreach_set(arr.ravel())
    out_p = OUT_DIR / "YF29_F_LegMissiles_diag.png"
    grid.filepath_raw = str(out_p)
    grid.file_format = "PNG"
    grid.save()
    for p in tmps:
        p.unlink(missing_ok=True)
    print(f"[DIAG] Saved -> {out_p}")


def run_render(samples: int = 32):
    """Render smooth 25fps looping GIF of Fighter-mode leg micro-missile bay opening + close-up orbit + closing."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cam, all_meshes, bay_nodes, center = build_f_leg_missile_scene(res_x=720, res_y=404, samples=samples)
    rest_quats = {k: n.rotation_quaternion.copy() for k, n in bay_nodes.items()}
    r_bay_mid = (bay_nodes["r_air_break"].matrix_world.translation + bay_nodes["r_air_break2"].matrix_world.translation) * 0.5

    s = bpy.context.scene
    s.frame_start = 1
    s.frame_end = 120  # 120 frames @ 25fps = 4.80s crisp seamless loop!

    # Keyframe missile bay opening/closing + smooth push-in & orbit camera
    for f in range(1, 121):
        # Bay schedule:
        #   1..15   : Closed F-mode cruise
        #   16..34  : Stage 1 pods tilt out (16..28) + Stage 2 covers flip wide open (20..36)
        #   37..92  : Fully open showcase (camera glides closer to right leg bays & arcs around rear-3/4!)
        #   93..108 : Covers close & pods retract flush back into Fighter flank
        #   109..120: Closed F-mode cruise (seamless loop!)
        if f <= 15 or f >= 109:
            pf, cf = 0.0, 0.0
        elif f <= 36:
            pf = tr.smooth_step((f - 15) / 14.0)
            cf = tr.smooth_step((f - 19) / 17.0)
        elif f <= 92:
            pf, cf = 1.0, 1.0
        else:
            cf = 1.0 - tr.smooth_step((f - 92) / 12.0)
            pf = 1.0 - tr.smooth_step((f - 96) / 12.0)

        set_bay_open(bay_nodes, pf, cf, rest_quats)
        for n in bay_nodes.values():
            n.keyframe_insert(data_path="rotation_quaternion", frame=f)

        # Smooth periodic unobstructed camera sweep:
        # Starts at front-right low 3/4 (az=48, el=-4, dist=46 -> full Fighter silhouette + bays),
        # glides in & around to rear-right low 3/4 close-up (az=122, el=-12, dist=26 -> crystal-clear view of all 20+ missiles & open hatches!),
        # then returns smoothly to front-right 3/4 for a seamless 25fps loop!
        u = (f - 1) / 120.0
        wave = 0.5 * (1.0 - math.cos(2.0 * math.pi * u))
        az = 48.0 + 72.0 * wave
        el = -4.0 - 8.0 * wave
        dist = 52.0 - 26.0 * wave
        tgt = (center + Vector((-0.5, 0.0, -0.2))).lerp(r_bay_mid + Vector((0.3, 0.5, -0.4)), 0.88 * wave)
        aim_cam_ac8(cam, az, el, tgt, dist)
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    # Render PNG frames and encode 25fps GIF
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"

    frame_dir = OUT_DIR / "_fmis_frames"
    frame_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    frames_rgb: list[np.ndarray] = []
    for f in range(1, 121):
        s.frame_set(f)
        p = frame_dir / f"f_{f:04d}.png"
        s.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(p), check_existing=False)
        w, h = im.size
        px = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
        bpy.data.images.remove(im)
        frames_rgb.append(np.clip(np.round(px[::-1, :, :3] * 255.0), 0, 255).astype(np.uint8))

    print(f"[F-MISSILE] Rendered 120 frames in {time.time()-t0:.1f}s ({(time.time()-t0)/120:.2f}s/f)")
    out_gif = OUT_DIR / "YF29_F_LegMissileBays.gif"
    p2.write_animated_gif(frames_rgb, out_gif, delay_cs=4)  # 40ms = 25 fps!

    for p in frame_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    try:
        frame_dir.rmdir()
    except OSError:
        pass


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["diag", "render"], default="diag")
    parser.add_argument("--samples", type=int, default=32)
    args = parser.parse_args(argv)
    if args.mode == "diag":
        run_diag()
    else:
        run_render(samples=args.samples)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
