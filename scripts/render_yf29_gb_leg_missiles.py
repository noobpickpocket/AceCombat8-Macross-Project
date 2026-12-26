"""Render GERWALK (G) & Battroid (B) leg micro-missile bay rotation + cover opening preview.
Produces:
  - YF29_GB_LegMissileBays_Check.png (2x2 high-res static comparison: G closed/open, B closed/open)
  - YF29_GB_LegMissileBays.gif (25fps smooth animated mechanical preview for chat review)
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
from mathutils import Euler, Matrix, Quaternion, Vector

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


def load_lua_clip_frame(clip_name: str, frame_idx: int) -> tuple[list[str], dict[str, tuple[Vector, Quaternion]]]:
    txt = POSES_LUA.read_text(encoding="utf-8")
    bones = re.findall(r'"([^"]+)"', re.search(r"bones\s*=\s*\{(.*?)\}", txt, re.S).group(1))
    start = txt.index(f"{clip_name} = {{") + len(f"{clip_name} = {{")
    frames, depth, fs = [], 0, None
    for i in range(start, len(txt)):
        c = txt[i]
        if c == "{":
            if depth == 0:
                fs = i + 1
            depth += 1
        elif c == "}":
            if depth == 0:
                break
            depth -= 1
            if depth == 0:
                frames.append(txt[fs:i])
    nums = [float(x) for x in frames[frame_idx].split(",") if x.strip()]
    out = {}
    for bi, bname in enumerate(bones):
        base = bi * 7
        px, py, pz, qx, qy, qz, qw = nums[base : base + 7]
        # UE5 (X, Y_right, Z_up) -> Blender (X, -Y_left, Z_up)
        # UE5 FQuat (qx, qy, qz, qw) -> Blender (w=qw, x=-qx, y=+qy, z=-qz)
        p_bl = Vector((px, -py, pz))
        q_bl = Quaternion((qw, -qx, qy, -qz)).normalized()
        out[bname] = (p_bl, q_bl)
    return bones, out


def apply_pose_with_leg_bays(
    arm: bpy.types.Object,
    base_pose: dict[str, tuple[Vector, Quaternion]],
    rest_pos_bl: dict[str, Vector],
    slide_alpha: float,
    rot_alpha: float,
    cover_alpha: float,
    rot_deg: float = 62.0,
    slide_cm: float = 30.0,
    cover_deg: float = 78.0,
    sep_cm: float = 8.0,
):
    """Apply Component-Space pose to flat-hierarchy Armature + anime leg-bay slide/rotate/cover opening."""
    # First set all bones to exact base_pose
    for pb in arm.pose.bones:
        bname = pb.name
        if bname not in base_pose:
            continue
        p_bl, q_bl = base_pose[bname]
        # Rest bone head in armature space is rest_pos_bl[bname], rest orientation is Identity (+Y_bl axis, so bone matrix = Identity)
        M_target = Matrix.Translation(p_bl) @ q_bl.to_matrix().to_4x4()
        pb.matrix = M_target

    # Now compute animated pod & cover transforms in shin local space!
    # Hierarchy: sune -> pod (air_break / air_break2) -> cover (air_break_cover / air_break2_cover)
    pod_specs = [
        # (sune, pod, cover, side_sign [+1 left (+Y_bl), -1 right (-Y_bl)], cover_open_sign)
        ("BN_l_sune", "BN_l_air_break",  "BN_l_air_break_cover",  +1.0, +1.0),
        ("BN_l_sune", "BN_l_air_break2", "BN_l_air_break2_cover", +1.0, -1.0),
        ("BN_r_sune", "BN_r_air_break",  "BN_r_air_break_cover",  -1.0, -1.0),
        ("BN_r_sune", "BN_r_air_break2", "BN_r_air_break2_cover", -1.0, +1.0),
    ]
    for sune_name, pod_name, cov_name, side, cov_sign in pod_specs:
        s_p, s_q = base_pose[sune_name]
        M_sune_pose = Matrix.Translation(s_p) @ s_q.to_matrix().to_4x4()
        M_sune_rest = Matrix.Translation(rest_pos_bl[sune_name])

        # Local offset of pod relative to sune in Fighter rest pose (where all bones have Identity rot!)
        pod_rel_pos = rest_pos_bl[pod_name] - rest_pos_bl[sune_name]
        cov_rel_pos = rest_pos_bl[cov_name] - rest_pos_bl[pod_name]

        # 1. Hydraulic slide outward along shin local +/-Y + slight forward clearance + crisp upper/lower separation
        sep_x = (sep_cm if cov_sign * side > 0 else -sep_cm) * slide_alpha
        slide_vec = Vector((sep_x, side * slide_cm * slide_alpha, -12.0 * slide_alpha))
        # 2. Swivel pod around shin vertical axis (local +X):
        #    Left (+Y_bl warheads) rotates -rot_deg around +X -> warheads point toward -Z_bl (FORWARD!)
        #    Right (-Y_bl warheads) rotates +rot_deg around +X -> warheads point toward -Z_bl (FORWARD!)
        q_pod_swivel = Quaternion((1.0, 0.0, 0.0), math.radians(-side * rot_deg * rot_alpha))
        # Also slight outward/upward tilt around local Z so upper & lower pods fan crisply
        M_pod_local = Matrix.Translation(pod_rel_pos + slide_vec) @ q_pod_swivel.to_matrix().to_4x4()
        M_pod_pose = M_sune_pose @ M_pod_local

        # 3. Hinged clamshell cover rotates outward around pod local Z
        q_cov_open = Quaternion((0.0, 0.0, 1.0), math.radians(cov_sign * cover_deg * cover_alpha))
        M_cov_local = Matrix.Translation(cov_rel_pos) @ q_cov_open.to_matrix().to_4x4()
        M_cov_pose = M_pod_pose @ M_cov_local

        arm.pose.bones[pod_name].matrix = M_pod_pose
        arm.pose.bones[cov_name].matrix = M_cov_pose

    bpy.context.view_layer.update()


def setup_scene_and_materials(mesh_obj: bpy.types.Object):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    scene.cycles.device = "GPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4

    # Rebuild crisp v3.28 Cycles PBR shaders for all 8 material slots if needed
    slot_specs = {
        "MI_YF29_M30_Body": ("body", "gb290_00.dds", "gg"),
        "MI_YF29_M30_BodyLight": ("body_light", "gb290_00.dds", "gg"),
        "MI_YF29_M30_CanopyInner": ("cgfxShader9", "mb290_09.dds", "gg"),
        "MI_YF29_M30_Canopy": ("canopy", "gb290_00.dds", "gg"),
        "MI_YF29_M30_NoseLight": ("nose_light", "mb290_08.dds", "gg"),
        "MI_YF29_M30_we290_cgfxShader1": ("we290", "we_290.dds", "we"),
        "MI_YF29_M30_InnerMech": ("inner", "mb290_inner.dds", "gg"),
        "MI_YF29_M30_Missile": ("missile", "mb291_missile.dds", "gg"),
    }
    for i, slot in enumerate(mesh_obj.material_slots):
        sname = slot.material.name if slot.material else ""
        # Keep existing Cycles node tree if already wired with image textures
        has_tex = bool(slot.material and slot.material.use_nodes and any(n.type == "TEX_IMAGE" for n in slot.material.node_tree.nodes))
        if has_tex:
            continue
        for k, (rm, tx, pref) in slot_specs.items():
            if sname.startswith(k):
                mesh_obj.data.materials[i] = tr.build_v328_material(rm, tx, pref)
                break

    # Bright studio sky + crisp key/rim/fill lighting so dark calf interiors and red missile warheads pop!
    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Color"].default_value = (0.14, 0.20, 0.30, 1.0)
    bg.inputs["Strength"].default_value = 1.15

    for name, loc, energy, size, color in [
        ("KeySun",  (1400, 1200, 1100), 4.5, 0.08, (1.0, 0.97, 0.93)),
        ("FillArea",(1200, -1400, 300), 3.0e6, 900.0, (0.78, 0.88, 1.0)),
        ("RimArea", (-1400, 600, 900),  2.6e6, 700.0, (0.85, 0.90, 1.0)),
    ]:
        if name == "KeySun":
            ld = bpy.data.lights.new(name, type="SUN")
            ld.energy = energy
            ld.angle = size
            ld.color = color
        else:
            ld = bpy.data.lights.new(name, type="AREA")
            ld.energy = energy
            ld.size = size
            ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((150, 0, -250)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 48.0
    cam_d.clip_start = 5.0
    cam_d.clip_end = 50000.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def aim_camera(cam: bpy.types.Object, eye: tuple[float, float, float], target: tuple[float, float, float]):
    cam.location = Vector(eye)
    d = Vector(target) - Vector(eye)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def smoothstep(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def render_to_rgb(path: Path) -> np.ndarray:
    scene = bpy.context.scene
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(img)
    # Flip vertical (Blender bottom-up -> top-down) and convert to uint8 RGB
    rgb = np.clip(arr[::-1, :, :3] * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return rgb


def save_rgb_png(rgb: np.ndarray, path: Path):
    h, w, _ = rgb.shape
    img = bpy.data.images.new("_tmp_save", width=w, height=h, alpha=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = rgb[::-1, :, :].astype(np.float32) / 255.0
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def encode_gif_from_frames(frames_rgb: list[np.ndarray], out_path: Path, delay_cs: int = 4):
    """Fast uniform 6x6x6 RGB palette + LZW GIF89a encoder with exact 40ms (25fps) frame timing."""
    h, w, _ = frames_rgb[0].shape
    # Build 216-color RGB cube + 40 grayscale ramp = 256 colors
    palette = []
    for r in range(6):
        for g in range(6):
            for b in range(6):
                palette.extend([int(r * 51), int(g * 51), int(b * 51)])
    for i in range(40):
        v = int(i * 255 / 39)
        palette.extend([v, v, v])
    pal_bytes = bytes(palette)

    def quantize(rgb: np.ndarray) -> bytes:
        r = (rgb[:, :, 0].astype(np.int32) * 5 + 127) // 255
        g = (rgb[:, :, 1].astype(np.int32) * 5 + 127) // 255
        b = (rgb[:, :, 2].astype(np.int32) * 5 + 127) // 255
        return (r * 36 + g * 6 + b).astype(np.uint8).tobytes()

    def lzw_compress(indices: bytes, min_code_size: int = 8) -> bytes:
        clear_code = 1 << min_code_size
        eoi_code = clear_code + 1
        code_size = min_code_size + 1
        next_code = eoi_code + 1
        table = {bytes([i]): i for i in range(clear_code)}
        out = bytearray()
        bit_buf = 0
        bit_cnt = 0

        def emit(c: int):
            nonlocal bit_buf, bit_cnt
            bit_buf |= c << bit_cnt
            bit_cnt += code_size
            while bit_cnt >= 8:
                out.append(bit_buf & 0xFF)
                bit_buf >>= 8
                bit_cnt -= 8

        emit(clear_code)
        w_buf = indices[0:1]
        for idx in range(1, len(indices)):
            k = indices[idx : idx + 1]
            wk = w_buf + k
            if wk in table:
                w_buf = wk
            else:
                emit(table[w_buf])
                if next_code < 4096:
                    table[wk] = next_code
                    next_code += 1
                    if next_code > (1 << code_size) and code_size < 12:
                        code_size += 1
                else:
                    emit(clear_code)
                    table = {bytes([i]): i for i in range(clear_code)}
                    code_size = min_code_size + 1
                    next_code = eoi_code + 1
                w_buf = k
        emit(table[w_buf])
        emit(eoi_code)
        if bit_cnt > 0:
            out.append(bit_buf & 0xFF)

        blocks = bytearray([min_code_size])
        pos = 0
        n = len(out)
        while pos < n:
            chunk = min(255, n - pos)
            blocks.append(chunk)
            blocks.extend(out[pos : pos + chunk])
            pos += chunk
        blocks.append(0)
        return bytes(blocks)

    buf = bytearray()
    buf.extend(b"GIF89a")
    buf.extend(struct.pack("<HHBBB", w, h, 0xF7, 0, 0))
    buf.extend(pal_bytes)
    # NETSCAPE2.0 infinite loop
    buf.extend(b"\x21\xFF\x0BNETSCAPE2.0\x03\x01\x00\x00\x00")

    for rgb in frames_rgb:
        # Graphic Control Extension: <BBBBHBB (exact delay_cs at bytes 4..5!)
        buf.extend(struct.pack("<BBBBHBB", 0x21, 0xF9, 0x04, 0x00, delay_cs, 0x00, 0x00))
        buf.extend(struct.pack("<BHHHHB", 0x2C, 0, 0, w, h, 0x00))
        buf.extend(lzw_compress(quantize(rgb), 8))
    buf.append(0x3B)
    out_path.write_bytes(bytes(buf))


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    rest_pos_bl = {k: Vector((v[0], -v[1], v[2])) for k, v in meta["rest_pos_ue"].items()}

    _, pose_g = load_lua_clip_frame("f2g", -1)
    _, pose_b = load_lua_clip_frame("g2b", -1)

    cam = setup_scene_and_materials(mesh_obj)
    scene = bpy.context.scene

    # 1. Render 2x2 high-res static comparison sheet (640x480 each -> 1280x960)
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    scene.cycles.samples = 36

    # Camera angles: clean 3/4 front-above full-body framing showing BOTH legs & all 4 rotating missile bays!
    g_cam = ((2350.0, 1450.0, 320.0), (200.0, 0.0, -180.0))
    b_cam = ((2450.0, 1550.0, 260.0), (320.0, 0.0, -240.0))

    panels = []
    for label, pose, cspec, is_open in [
        ("g_closed", pose_g, g_cam, False),
        ("g_open",   pose_g, g_cam, True),
        ("b_closed", pose_b, b_cam, False),
        ("b_open",   pose_b, b_cam, True),
    ]:
        aim_camera(cam, cspec[0], cspec[1])
        a = 1.0 if is_open else 0.0
        apply_pose_with_leg_bays(arm, pose, rest_pos_bl, a, a, a)
        rgb = render_to_rgb(OUT_DIR / f"_tmp_{label}.png")
        panels.append(rgb)

    top = np.concatenate([panels[0], panels[1]], axis=1)
    bot = np.concatenate([panels[2], panels[3]], axis=1)
    grid = np.concatenate([top, bot], axis=0)
    sheet_path = OUT_DIR / "YF29_GB_LegMissileBays_Check.png"
    save_rgb_png(grid, sheet_path)
    save_rgb_png(grid, ART_DIR / "YF29_GB_LegMissileBays_Check.png")
    print("[OK] Saved 2x2 sheet:", sheet_path)

    # 2. Render 25fps smooth animated GIF (side-by-side G + B, 360x320 each -> 720x320, 48 frames = 1.92s loop!)
    scene.render.resolution_x = 360
    scene.render.resolution_y = 320
    scene.cycles.samples = 20

    # Timeline (48 frames @ 25fps = 1.92s):
    #   0..5   : closed hold (0.24s)
    #   6..18  : slide out + rotate 68deg forward + clamshell covers open 98deg (0.52s)
    #   19..33 : open hold showing forward-aimed missile bays (0.60s)
    #   34..44 : close covers + rotate back + retract flush (0.44s)
    #   45..47 : closed settle
    n_frames = 48
    gif_frames = []
    for fi in range(n_frames):
        if fi <= 5 or fi >= 45:
            sl, rt, cv = 0.0, 0.0, 0.0
        elif fi <= 18:
            t = (fi - 5) / 13.0
            sl = smoothstep(min(1.0, t / 0.45))
            rt = smoothstep(max(0.0, min(1.0, (t - 0.12) / 0.65)))
            cv = smoothstep(max(0.0, min(1.0, (t - 0.35) / 0.65)))
        elif fi <= 33:
            sl, rt, cv = 1.0, 1.0, 1.0
        else:
            t = 1.0 - (fi - 33) / 12.0
            sl = smoothstep(min(1.0, t / 0.45))
            rt = smoothstep(max(0.0, min(1.0, (t - 0.12) / 0.65)))
            cv = smoothstep(max(0.0, min(1.0, (t - 0.35) / 0.65)))

        aim_camera(cam, g_cam[0], g_cam[1])
        apply_pose_with_leg_bays(arm, pose_g, rest_pos_bl, sl, rt, cv)
        img_g = render_to_rgb(OUT_DIR / "_tmp_gif_g.png")

        aim_camera(cam, b_cam[0], b_cam[1])
        apply_pose_with_leg_bays(arm, pose_b, rest_pos_bl, sl, rt, cv)
        img_b = render_to_rgb(OUT_DIR / "_tmp_gif_b.png")

        gif_frames.append(np.concatenate([img_g, img_b], axis=1))

    gif_out = OUT_DIR / "YF29_GB_LegMissileBays_v2.gif"
    encode_gif_from_frames(gif_frames, gif_out, delay_cs=4)
    encode_gif_from_frames(gif_frames, ART_DIR / "YF29_GB_LegMissileBays_v2.gif", delay_cs=4)
    print(f"[OK] Saved 25fps GIF ({len(gif_frames)} frames): {gif_out}")


if __name__ == "__main__":
    main()
