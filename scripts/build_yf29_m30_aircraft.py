"""Build AC8-rigged YF-29 Durandal (SK_PP0026_su47) from Macross 30 high-res gf_290.mdl + we_290.mdl
and render a 4-view studio preview sheet (Top / Oblique / Front / Side).

Usage:
  blender -b --factory-startup -P scripts/build_yf29_m30_aircraft.py
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
RES_ROOT = REPO_ROOT / "YF29_Resources"
STAGEA_BLEND = REPO_ROOT / "art_source" / "stageA_new_model" / "YF29_StageA_Rigged.blend"
OUT_DIR = REPO_ROOT / "art_source" / "stageB_m30_model"
TEX_OUT_DIR = OUT_DIR / "textures"
OUT_BLEND = OUT_DIR / "YF29_M30_Rigged.blend"
OUT_FBX = OUT_DIR / "SK_PP0026_su47.fbx"
OUT_SWP2_FBX = OUT_DIR / "SM_PP0026_su47_SWP2.fbx"
OUT_SWP2_BOOM_FBX = OUT_DIR / "SM_PP0026_su47_SWP2_Boom.fbx"
OUT_SWP2_STOWED_FBX = OUT_DIR / "SM_PP0026_su47_SWP2_Stowed.fbx"
OUT_SWP2_SOCKETS = OUT_DIR / "swp2_muzzle_sockets.json"
OUT_HINGES_JSON = OUT_DIR / "yf29_control_surface_hinges.json"
PREVIEW_OUT = REPO_ROOT / "yf29_m30_preview.png"
CANNON_PREVIEW_OUT = REPO_ROOT / "yf29_m30_twincannon_preview.png"

# Dorsal twin heavy quantum beam cannon nodes (moved to deployed SM_PP0026_su47_SWP2)
DORSAL_CANNON_NODES = {
    "se2",
    "se3",
    "se2_decal",
    "se3_decal",
    "l_can_huta",
    "r_can_huta",
    "l_can_huta2",
    "r_can_huta2",
    "l_can_naka",
    "r_can_naka",
    "l_cannon",
    "r_cannon",
}

# Landing gear nodes excluded from in-flight SK_PP0026_su47 (handled by GearOn mesh)
GEAR_NODES = {
    "f_gear_parts00",
    "f_gear_parts01",
    "f_gear_parts02",
    "f_gear_parts03",
    "f_gear_parts04",
    "f_gear_parts05",
    "f_shaft04",
    "f_tire",
    "l_r_gear",
    "l_r_shaft",
    "l_r_tire",
    "r_r_gear",
    "r_r_shaft",
    "r_r_tire",
    "l_gear_cover",
    "r_gear_cover",
}

# AC8 S_PP0026_su47 control surface bone binding by Macross 30 node name
# Note: r_tuno / l_tuno are Battroid head lasers (NOT canards!), so they stay rigidly on BN_Body!
NODE_TO_AC8_BONE = {
    "r_biyoku2": "BN_R_Rudder_01",
    "r_biyoku2_decal": "BN_R_Rudder_01",
    "l_biyoku2": "BN_L_Rudder_01",
    "l_biyoku2_decal": "BN_L_Rudder_01",
    "r_hane2": "BN_R_Flap_01",
    "l_hane2": "BN_L_Flap_01",
    "r_hane_02": "BN_R_Aileron_01",
    "r_hane_03": "BN_R_Aileron_01",
    "l_hane_02": "BN_L_Aileron_01",
    "l_hane_03": "BN_L_Aileron_01",
    "r_asi": "BN_R_Elevator_01",
    "r_kakato": "BN_R_Elevator_01",
    "r_kakato_cover": "BN_R_Elevator_01",
    "r_tsume": "BN_R_Elevator_01",
    "r_tsume_cover": "BN_R_Elevator_01",
    "l_asi": "BN_L_Elevator_01",
    "l_kakato": "BN_L_Elevator_01",
    "l_kakato_cover": "BN_L_Elevator_01",
    "l_tsume": "BN_L_Elevator_01",
    "l_tsume_cover": "BN_L_Elevator_01",
}

# Clean AC8-safe material slot names (avoids MI_su47_Decal dynamic livery override)
MAT_NAME_MAP = {
    "body1-fx": "MI_YF29_M30_Body",
    "body2_light-fx": "MI_YF29_M30_BodyLight",
    "tire01-fx": "MI_YF29_M30_GearTire",
    "tire02-fx": "MI_YF29_M30_GearStrut",
    "cgfxShader9-fx": "MI_YF29_M30_CanopyInner",
    "canopy-fx": "MI_YF29_M30_Canopy",
    "d03_hane_r-fx": "MI_YF29_M30_Decal_WingR",
    "d02_hane_l-fx": "MI_YF29_M30_Decal_WingL",
    "nose_light-fx": "MI_YF29_M30_NoseLight",
    "d04_sune-fx": "MI_YF29_M30_Decal_Leg",
    "d01_biyoku-fx": "MI_YF29_M30_Decal_Tail",
}


def unpack(x: bytes, i: int, fmt: str):
    return struct.unpack_from(">" + fmt, x, i)


def u(x: bytes, i: int) -> int:
    return unpack(x, i, "I")[0]


def find_png(tex_name: str) -> Path | None:
    stem = tex_name[:-4] if tex_name.lower().endswith(".dds") else tex_name
    for p in (RES_ROOT / "03_PNG").rglob(stem + ".png"):
        return p
    return None


def build_material(raw_mname: str, tex_name: str, prefix: str) -> bpy.types.Material:
    clean_name = MAT_NAME_MAP.get(raw_mname, f"MI_YF29_M30_{prefix}_{raw_mname.replace('-fx', '')}")
    if clean_name in bpy.data.materials:
        return bpy.data.materials[clean_name]

    mat = bpy.data.materials.new(clean_name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    link = nt.links.new

    png = find_png(tex_name)
    if png is not None:
        # Export texture copy for UE5 import
        TEX_OUT_DIR.mkdir(parents=True, exist_ok=True)
        dst_png = TEX_OUT_DIR / f"T_YF29_M30_{png.name}"
        if not dst_png.exists():
            shutil.copy2(png, dst_png)

        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = bpy.data.images.load(str(png), check_existing=True)
        tex_node.location = (-520, 260)
        link(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

        # Attach matching normal map if available (e.g. gb290_n.png for gb290_00.png)
        n_stem = png.stem.replace("_00", "_n")
        n_png = find_png(n_stem)
        if n_png is not None and n_png != png:
            dst_n = TEX_OUT_DIR / f"T_YF29_M30_{n_png.name}"
            if not dst_n.exists():
                shutil.copy2(n_png, dst_n)
            n_node = nt.nodes.new("ShaderNodeTexImage")
            n_img = bpy.data.images.load(str(n_png), check_existing=True)
            n_img.colorspace_settings.name = "Non-Color"
            n_node.image = n_img
            n_node.location = (-520, -60)
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 0.65
            nmap.location = (-220, -60)
            link(n_node.outputs["Color"], nmap.inputs["Color"])
            link(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        # Material-specific PBR tuning
        low = raw_mname.lower()
        if "decal" in low or low.startswith("d0") or "nose_light" in low:
            link(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
            mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "HASHED"
        if "light" in low:
            link(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 1.6
            bsdf.inputs["Metallic"].default_value = 0.15
            bsdf.inputs["Roughness"].default_value = 0.25
        elif "canopy" in low:
            bsdf.inputs["Metallic"].default_value = 0.12
            bsdf.inputs["Roughness"].default_value = 0.08
            bsdf.inputs["Coat Weight"].default_value = 1.0
            bsdf.inputs["Alpha"].default_value = 0.72
        else:
            bsdf.inputs["Metallic"].default_value = 0.28
            bsdf.inputs["Roughness"].default_value = 0.34
            bsdf.inputs["Coat Weight"].default_value = 0.25
            bsdf.inputs["Coat Roughness"].default_value = 0.18
    return mat


def read_mdl_objects(mdl_path: Path, csv_rows: list[list[str]], prefix: str) -> tuple[list[bpy.types.Object], list[tuple[bpy.types.Object, str]]]:
    x = mdl_path.read_bytes()
    t = x.index(b" XET")
    textures = [x[k : k + 260].split(b"\x00")[0].decode() for k in range(t + 16, t + 16 + u(x, t + 4), 260)]

    mats: list[bpy.types.Material] = []
    i = 60
    for _ in range(u(x, 40)):
        raw_mname = x[i : i + 64].split(b"\x00")[0].decode(errors="replace")
        tex_idx = u(x, i + 424)
        tex_name = textures[tex_idx] if tex_idx < len(textures) else ""
        mats.append(build_material(raw_mname, tex_name, prefix))
        i += 16 + u(x, i - 12)

    a = x.index(b"HMTA")
    binds = {unpack(x, a + 36 + 32 * j, "H")[0]: unpack(x, a + 38 + 32 * j, "HH") for j in range(u(x, a + 8))}

    scene = bpy.context.scene
    nodes: list[bpy.types.Object] = []
    node_names: list[str] = []
    mdl_fname = mdl_path.name
    for row in csv_rows:
        if row[0] != mdl_fname:
            continue
        nname = row[2] or "root"
        o = bpy.data.objects.new(f"{prefix}_{nname}", None)
        scene.collection.objects.link(o)
        o.empty_display_size = 0.1
        o.rotation_mode = "QUATERNION"
        o.location = list(map(float, row[11:14]))
        o.rotation_quaternion = list(map(float, [row[10]] + row[7:10]))
        o.scale = list(map(float, row[14:17]))
        if int(row[3]) >= 0:
            o.parent = nodes[int(row[3])]
        nodes.append(o)
        node_names.append(nname)

    mesh_entries: list[tuple[bpy.types.Object, str]] = []
    i = x.index(b"2HMG")
    cnt = u(x, i + 8)
    i += 16
    for j in range(cnt):
        m_idx, b_idx = binds[j]
        p = i + 96
        part_name = x[i + 16 : i + 48].split(b"\x00")[0].decode(errors="replace")
        for _ in range(u(x, i + 8)):
            h = p + 16
            nv, nf = unpack(x, h + 6, "IH")
            f_off = h + unpack(x, h + 18, "H")[0]
            v_off = h + unpack(x, h + 26, "H")[0]
            indices = unpack(x, f_off, f"{nf}H")
            nv_actual = 1 + max(indices)
            verts = [unpack(x, v_off + l * 28, "3f") for l in range(nv_actual)]
            uv = [unpack(x, v_off + l * 28 + 24, "2e") for l in range(nv_actual)]
            faces = [indices[l : l + 3] for l in range(0, nf - 2, 3)]

            mesh = bpy.data.meshes.new(f"{prefix}_{part_name}")
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            normals = []
            for l in range(nv_actual):
                bits = u(x, v_off + l * 28 + 12)
                direction = Vector(
                    [(((bits >> shift) + sign) % (sign * 2) - sign) / (sign - 1) for shift, sign in [(0, 1024), (11, 1024), (22, 512)]]
                )
                normals.append(direction.normalized() if direction.length > 1e-6 else Vector((0, 0, 1)))
            for poly in mesh.polygons:
                poly.use_smooth = True
            mesh.normals_split_custom_set_from_vertices(normals)
            uv_layer = mesh.uv_layers.new()
            for loop in mesh.loops:
                u1, u2 = uv[loop.vertex_index]
                uv_layer.data[loop.index].uv = (u1, 1.0 - u2)

            ob = bpy.data.objects.new(mesh.name, mesh)
            scene.collection.objects.link(ob)
            ob.parent = nodes[b_idx]
            mesh.materials.append(mats[m_idx])
            mesh_entries.append((ob, node_names[b_idx]))
            p += 16 + u(x, p + 4)
        i += 16 + u(x, i + 4)

    return nodes, mesh_entries


def world_bbox(objs: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    xs, ys, zs = [], [], []
    for o in objs:
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            xs.append(p.x)
            ys.append(p.y)
            zs.append(p.z)
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def render_four_view_preview(mesh_obj: bpy.types.Object, out_path: Path) -> None:
    """Render a crisp 2x2 studio preview (Top, Oblique Hero, Front, Side) using Cycles CPU."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    # Bright studio world
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.09, 0.11, 0.15, 1.0)
    bg.inputs["Strength"].default_value = 1.15

    # Studio 3-point lighting
    mn, mx = world_bbox([mesh_obj])
    center = (mn + mx) * 0.5
    extent = max(mx.x - mn.x, mx.y - mn.y, mx.z - mn.z)

    def add_area_light(name: str, loc: Vector, energy: float, size: float, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (center - loc).to_track_quat("-Z", "Y").to_euler()

    add_area_light("KeyLight", center + Vector((extent * 0.9, -extent * 0.8, extent * 1.1)), 2.6e7, extent * 0.9, (1.0, 0.98, 0.95))
    add_area_light("FillLight", center + Vector((-extent * 0.8, extent * 0.9, extent * 0.7)), 1.2e7, extent * 1.2, (0.88, 0.94, 1.0))
    add_area_light("RimLight", center + Vector((-extent * 1.1, -extent * 0.2, extent * 0.5)), 6.0e6, extent * 0.7, (0.95, 0.97, 1.0))
    add_area_light("BottomFill", center + Vector((0.0, 0.0, -extent * 0.9)), 4.0e6, extent * 1.2, (0.85, 0.88, 0.95))

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 10.0
    cam_data.clip_end = extent * 20.0
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    dist = extent * 2.5
    views = [
        ("top", Vector((0.0, 0.0, 1.0)), Vector((1.0, 0.0, 0.0)), extent * 1.72),
        ("oblique", Vector((0.72, -0.62, 0.42)).normalized(), Vector((0.0, 0.0, 1.0)), extent * 1.18),
        ("front", Vector((1.0, 0.0, 0.06)).normalized(), Vector((0.0, 0.0, 1.0)), extent * 0.98),
        ("side", Vector((0.0, -1.0, 0.03)).normalized(), Vector((0.0, 0.0, 1.0)), extent * 1.22),
    ]

    tmp_imgs = []
    for tag, dvec, up_vec, ortho in views:
        cam.location = center + dvec * dist
        forward = (center - cam.location).normalized()
        right = forward.cross(up_vec).normalized()
        true_up = right.cross(forward).normalized()
        rot_mat = Matrix((right, true_up, -forward)).transposed().to_4x4()
        cam.matrix_world = Matrix.Translation(cam.location) @ rot_mat
        cam_data.ortho_scale = ortho
        tmp_p = OUT_DIR / f"_preview_{tag}.png"
        scene.render.filepath = str(tmp_p)
        bpy.ops.render.render(write_still=True)
        tmp_imgs.append(tmp_p)

    # Stitch 2x2 grid natively using Blender Image pixels (no Pillow needed)
    loaded = [bpy.data.images.load(str(p)) for p in tmp_imgs]
    w, h = loaded[0].size
    grid = bpy.data.images.new("PreviewGrid", width=w * 2, height=h * 2, alpha=False)
    arr_out = np.zeros((h * 2, w * 2, 4), dtype=np.float32)

    # Blender images are bottom-up: row 1 (top) = top & oblique, row 0 (bottom) = front & side
    placements = [(0, 1, 0), (1, 1, 1), (2, 0, 0), (3, 0, 1)]
    for idx, row_i, col_i in placements:
        px = np.array(loaded[idx].pixels[:], dtype=np.float32).reshape((h, w, 4))
        arr_out[row_i * h : (row_i + 1) * h, col_i * w : (col_i + 1) * w, :] = px

    # Draw subtle 2px divider lines
    arr_out[h - 1 : h + 1, :, :3] = 0.25
    arr_out[:, w - 1 : w + 1, :3] = 0.25
    grid.pixels.foreach_set(arr_out.ravel())
    grid.filepath_raw = str(out_path)
    grid.file_format = "PNG"
    grid.save()

    for p in tmp_imgs:
        p.unlink(missing_ok=True)
    print(f"[PREVIEW] Saved 4-view render -> {out_path} ({w*2}x{h*2})")


def compute_leading_edge_hinges(
    flight_entries: list[tuple[bpy.types.Object, str]],
) -> dict[str, dict[str, object]]:
    """Compute exact leading-edge hinge pivots & UE5 rotation axes for YF-29 flaps & rudders."""

    def unique_world_verts(node_name: str) -> list[Vector]:
        pts: list[Vector] = []
        seen: set[tuple[int, int, int]] = set()
        for ob, nn in flight_entries:
            if nn != node_name:
                continue
            mat_names = [m.name for m in ob.data.materials if m is not None]
            if any("Decal_" in mn for mn in mat_names):
                continue
            mw = ob.matrix_world
            for v in ob.data.vertices:
                p = mw @ v.co
                key = (round(p.x * 100), round(p.y * 100), round(p.z * 100))
                if key not in seen:
                    seen.add(key)
                    pts.append(p)
        if not pts:
            raise RuntimeError(f"No vertices found for control surface node '{node_name}'")
        return pts

    def leading_midpoint(pts: list[Vector], tol_x: float = 2.5) -> Vector:
        max_x = max(p.x for p in pts)
        lead = [p for p in pts if p.x >= max_x - tol_x]
        return sum(lead, Vector((0.0, 0.0, 0.0))) / float(len(lead))

    hinges: dict[str, dict[str, object]] = {}

    # 1. Trailing-edge flaps (r_hane2 / l_hane2 -> BN_R_Flap_01 / BN_L_Flap_01)
    # Leading edge connects inboard wing seam to outboard wing seam along forward-swept wing.
    for node_name, bone_name, is_right in (
        ("r_hane2", "BN_R_Flap_01", True),
        ("l_hane2", "BN_L_Flap_01", False),
    ):
        pts = unique_world_verts(node_name)
        abs_ys = [abs(p.y) for p in pts]
        mid_abs_y = 0.5 * (min(abs_ys) + max(abs_ys))
        inboard_pts = [p for p in pts if abs(p.y) < mid_abs_y]
        outboard_pts = [p for p in pts if abs(p.y) >= mid_abs_y]
        p_in = leading_midpoint(inboard_pts)
        p_out = leading_midpoint(outboard_pts)
        pivot_bl = 0.5 * (p_in + p_out)
        # Direction along hinge so UE5 Hamilton +angle at frame 0 deflects trailing edge DOWN (-Z):
        # axis_ue x (-1, 0, 0) = (0, -az, +ay) -> requires ay_ue < 0!
        d_bl = (p_in - p_out) if is_right else (p_out - p_in)
        axis_ue = Vector((d_bl.x, -d_bl.y, d_bl.z)).normalized()
        assert axis_ue.y < -0.5, f"Unexpected flap hinge axis {axis_ue} for {bone_name}"
        pivot_ue = Vector((pivot_bl.x, -pivot_bl.y, pivot_bl.z))
        # BN_Body has -90 deg X world rotation -> local_in_body = (X_ue, -Z_ue, Y_ue)
        local_t_body = [round(float(pivot_ue.x), 4), round(float(-pivot_ue.z), 4), round(float(pivot_ue.y), 4)]
        hinges[bone_name] = {
            "source_node": node_name,
            "pivot_bl_cm": [round(float(pivot_bl.x), 4), round(float(pivot_bl.y), 4), round(float(pivot_bl.z), 4)],
            "pivot_ue_cm": [round(float(pivot_ue.x), 4), round(float(pivot_ue.y), 4), round(float(pivot_ue.z), 4)],
            "local_t_in_body_cm": local_t_body,
            "f0_axis_ue": [round(float(axis_ue.x), 6), round(float(axis_ue.y), 6), round(float(axis_ue.z), 6)],
            "edge_endpoints_bl_cm": [
                [round(float(p_in.x), 3), round(float(p_in.y), 3), round(float(p_in.z), 3)],
                [round(float(p_out.x), 3), round(float(p_out.y), 3), round(float(p_out.z), 3)],
            ],
        }

    # 2. Canted V-tail rudders (r_biyoku2 / l_biyoku2 -> BN_R_Rudder_01 / BN_L_Rudder_01)
    # Leading edge seam runs along the vertical stabilizer frame from bottom-front to top-front.
    for node_name, bone_name in (
        ("r_biyoku2", "BN_R_Rudder_01"),
        ("l_biyoku2", "BN_L_Rudder_01"),
    ):
        pts = unique_world_verts(node_name)
        min_z = min(p.z for p in pts)
        max_z = max(p.z for p in pts)
        top_pts = [p for p in pts if p.z >= max_z - 15.0]
        bot_pts = [p for p in pts if p.z <= min_z + 15.0]
        p_top = leading_midpoint(top_pts)
        p_bot = leading_midpoint(bot_pts)
        pivot_bl = 0.5 * (p_top + p_bot)
        # Direction top->bottom along seam so UE5 Hamilton +angle at frame 0 deflects trailing edge RIGHT (+Y_ue):
        # axis_ue x (-1, 0, 0) = (0, -az, +ay) -> requires az_ue < 0!
        d_bl = p_bot - p_top
        axis_ue = Vector((d_bl.x, -d_bl.y, d_bl.z)).normalized()
        assert axis_ue.z < -0.5, f"Unexpected rudder hinge axis {axis_ue} for {bone_name}"
        pivot_ue = Vector((pivot_bl.x, -pivot_bl.y, pivot_bl.z))
        local_t_body = [round(float(pivot_ue.x), 4), round(float(-pivot_ue.z), 4), round(float(pivot_ue.y), 4)]
        hinges[bone_name] = {
            "source_node": node_name,
            "pivot_bl_cm": [round(float(pivot_bl.x), 4), round(float(pivot_bl.y), 4), round(float(pivot_bl.z), 4)],
            "pivot_ue_cm": [round(float(pivot_ue.x), 4), round(float(pivot_ue.y), 4), round(float(pivot_ue.z), 4)],
            "local_t_in_body_cm": local_t_body,
            "f0_axis_ue": [round(float(axis_ue.x), 6), round(float(axis_ue.y), 6), round(float(axis_ue.z), 6)],
            "edge_endpoints_bl_cm": [
                [round(float(p_bot.x), 3), round(float(p_bot.y), 3), round(float(p_bot.z), 3)],
                [round(float(p_top.x), 3), round(float(p_top.y), 3), round(float(p_top.z), 3)],
            ],
        }

    return hinges


def relocate_armature_hinge_bones(arm: bpy.types.Object, hinges: dict[str, dict[str, object]]) -> None:
    """Move flap & rudder edit-bone pivots onto YF-29 leading-edge hinge seams (preserving bone orientations)."""
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        for bname, info in hinges.items():
            eb = arm.data.edit_bones.get(bname)
            if eb is None:
                raise KeyError(f"Bone '{bname}' not found in Armature")
            old_head = eb.head.copy()
            new_head = Vector(info["pivot_bl_cm"])
            m = eb.matrix.copy()
            m.translation = new_head
            eb.matrix = m
            print(
                f"[HINGE] Relocated {bname:16s}: {tuple(round(v, 2) for v in old_head)} -> "
                f"{tuple(round(v, 2) for v in new_head)} cm | f0_axis_ue={info['f0_axis_ue']}"
            )
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-preview", action="store_true", help="Skip 4-view Cycles preview render")
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TEX_OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Start from StageA rigged blend so we inherit the exact 55-bone AC8 S_PP0026_su47 Armature
    bpy.ops.wm.open_mainfile(filepath=str(STAGEA_BLEND))
    scene = bpy.context.scene

    arm = bpy.data.objects["Armature"]
    old_mesh = bpy.data.objects["SK_PP0026_su47"]
    ref_mn, ref_mx = world_bbox([old_mesh])
    ref_size = ref_mx - ref_mn
    ref_center = (ref_mn + ref_mx) * 0.5
    print(f"[REF] StageA SK_PP0026_su47: min={tuple(round(v,2) for v in ref_mn)} max={tuple(round(v,2) for v in ref_mx)} size={tuple(round(v,2) for v in ref_size)}")

    # Remove old StageA mesh (keep exact Armature!)
    bpy.data.objects.remove(old_mesh, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    # 2. Load Macross 30 high-res gf_290.mdl + ventral we_290.mdl gunpod
    csv_rows = list(csv.reader((RES_ROOT / "05_索引/模型节点与骨架.csv").open(encoding="utf-8-sig")))[1:]
    gf_nodes, gf_meshes = read_mdl_objects(RES_ROOT / "01_原始资源/data/ms/290/gf_290.mdl", csv_rows, "gf290")

    # Mount gunpod we_290.mdl onto r_buki_fix if present
    buki_node = next((n for n in gf_nodes if n.name.endswith("_r_buki_fix")), None)
    we_mdl = RES_ROOT / "01_原始资源/data/weapon/we_290.mdl"
    we_meshes: list[tuple[bpy.types.Object, str]] = []
    if buki_node is not None and we_mdl.exists():
        we_nodes, we_meshes = read_mdl_objects(we_mdl, csv_rows, "we290")
        we_nodes[0].parent = buki_node

    # 3. Orient gf_290 to Blender Z-up, then check nose direction (+X forward, ±Y wingspan, +Z up)
    gf_root = gf_nodes[0]
    gf_root.rotation_mode = "QUATERNION"
    gf_root.rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
    bpy.context.view_layer.update()

    # Check nose_decal vs l_asi (foot nozzle) to guarantee nose points to +X
    flight_entries = [(ob, nname) for (ob, nname) in gf_meshes if nname not in GEAR_NODES and nname not in DORSAL_CANNON_NODES] + [(ob, "mune") for (ob, _) in we_meshes]
    cannon_entries = [(ob, nname) for (ob, nname) in gf_meshes if nname in DORSAL_CANNON_NODES]
    gear_entries = [(ob, nname) for (ob, nname) in gf_meshes if nname in GEAR_NODES]

    nose_ob = next((ob for (ob, nn) in flight_entries if nn == "nose_decal"), None)
    tail_ob = next((ob for (ob, nn) in flight_entries if nn == "l_asi"), None)
    nose_pos = nose_ob.matrix_world.translation if nose_ob else Vector((0, 1, 0))
    tail_pos = tail_ob.matrix_world.translation if tail_ob else Vector((0, -1, 0))
    fwd = nose_pos - tail_pos
    # Snap strictly to exact 90-degree multiple so aircraft centerline is 0.0000 deg aligned to +X
    yaw_to_pos_x = round(-math.atan2(fwd.y, fwd.x) / (math.pi / 2.0)) * (math.pi / 2.0)
    gf_root.rotation_quaternion = Quaternion((0, 0, 1), yaw_to_pos_x) @ gf_root.rotation_quaternion
    bpy.context.view_layer.update()

    # Compute uniform scale & offset to match StageA / AC8 Su-47 donor fuselage length & center
    raw_mn, raw_mx = world_bbox([ob for (ob, _) in flight_entries])
    raw_size = raw_mx - raw_mn
    scale_factor = ref_size.x / raw_size.x
    gf_root.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    scaled_mn, scaled_mx = world_bbox([ob for (ob, _) in flight_entries])
    scaled_center = (scaled_mn + scaled_mx) * 0.5
    # Align X nose tip to ref_mx.x, Y center to 0, Z center to ref_center.z
    offset = Vector((ref_mx.x - scaled_mx.x, -scaled_center.y, ref_center.z - scaled_center.z))
    gf_root.location += offset
    bpy.context.view_layer.update()

    fin_mn, fin_mx = world_bbox([ob for (ob, _) in flight_entries])
    fin_size = fin_mx - fin_mn
    print(f"[ALIGN] gf_290 aligned: scale={scale_factor:.3f}, min={tuple(round(v,2) for v in fin_mn)} max={tuple(round(v,2) for v in fin_mx)} size={tuple(round(v,2) for v in fin_size)}")

    # 3A. Export NATIVE Fighter-mode STOWED dorsal twin cannon (SM_PP0026_su47_SWP2_Stowed.fbx)
    # BEFORE posing boom/rack/barrels upward, so the two red pods sit flush on the rear dorsal spine
    # exactly matching official YF-29 Durandal Fighter-mode artwork when EMLB is not selected.
    stowed_objs: list[bpy.types.Object] = []
    for ob, _ in cannon_entries:
        dup = ob.copy()
        dup.data = ob.data.copy()
        scene.collection.objects.link(dup)
        mw = ob.matrix_world.copy()
        dup.parent = None
        dup.matrix_world = mw
        dup.data.transform(mw)
        dup.matrix_world = Matrix.Identity(4)
        stowed_objs.append(dup)

    bpy.ops.object.select_all(action="DESELECT")
    for ob in stowed_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = stowed_objs[0]
    bpy.ops.object.join()
    swp2_stowed_obj = bpy.context.view_layer.objects.active
    swp2_stowed_obj.name = "SM_PP0026_su47_SWP2_Stowed"
    swp2_stowed_obj.data.name = "SM_PP0026_su47_SWP2_Stowed"
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_SWP2_STOWED_FBX),
        use_selection=True,
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        axis_forward="X",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
    )
    smn, smx = world_bbox([swp2_stowed_obj])
    print(
        f"[FBX] Exported stowed dorsal twin cannon -> {OUT_SWP2_STOWED_FBX} "
        f"({OUT_SWP2_STOWED_FBX.stat().st_size} B, verts={len(swp2_stowed_obj.data.vertices)}, "
        f"min={tuple(round(v,1) for v in smn)}, max={tuple(round(v,1) for v in smx)})"
    )
    bpy.data.objects.remove(swp2_stowed_obj, do_unlink=True)

    # 3B. Apply exact build_yf29_twin_cannon_06.py Fighter deployment pose (rise=78 deg, cowls slid, barrels extended +4.1, aimed dead-ahead)
    node_by_short = {n.name[len("gf290_"):]: n for n in gf_nodes if n.name.startswith("gf290_")}
    boom = node_by_short.get("se2")
    rack = node_by_short.get("se3")
    if boom is not None and rack is not None:
        boom.rotation_mode = "XYZ"
        rack.rotation_mode = "XYZ"
        boom.rotation_euler.x = boom.rotation_euler.x + math.radians(78.0)
        rack.delta_rotation_euler.x = -math.radians(78.0)
        for side in ("l", "r"):
            for part, dz in (("can_huta", -1.0), ("can_huta2", 0.38), ("cannon", 4.1)):
                pn = node_by_short.get(f"{side}_{part}")
                if pn is not None:
                    pn.location.z = pn.location.z + dz
        bpy.context.view_layer.update()

    # Record exact deployed gimbal pivot (se3 rack swivel joint on top of se2 boom) & twin muzzle offsets
    # relative to the gimbal pivot so SM_PP0026_su47_SWP2 rotates cleanly in 360-deg Yaw & Pitch!
    gimbal_pivot = rack.matrix_world.translation.copy() if rack is not None else Vector((219.499, 0.0, 360.312))
    muzzle_sockets = {}
    for sock_name, node_key in (("SOC_Swp_2001", "sub_05_fix"), ("SOC_Swp_2002", "sub_06_fix")):
        mn_node = node_by_short.get(node_key)
        if mn_node is not None:
            pos = mn_node.matrix_world.translation
            rel_pos = pos - gimbal_pivot
            muzzle_sockets[sock_name] = {
                "location_cm": [round(float(rel_pos.x), 3), round(float(rel_pos.y), 3), round(float(rel_pos.z), 3)],
                "world_location_cm": [round(float(pos.x), 3), round(float(pos.y), 3), round(float(pos.z), 3)],
                "gimbal_pivot_cm": [round(float(gimbal_pivot.x), 3), round(float(gimbal_pivot.y), 3), round(float(gimbal_pivot.z), 3)],
                "rotation_deg": [0.0, 0.0, 0.0],
                "source_node": node_key,
            }
    OUT_SWP2_SOCKETS.write_text(json.dumps(muzzle_sockets, indent=2), encoding="utf-8")
    print(f"[SWP2] Gimbal pivot={tuple(round(v, 3) for v in gimbal_pivot)} | muzzle sockets -> {OUT_SWP2_SOCKETS}: {muzzle_sockets}")

    # Split deployed dorsal twin cannon into:
    #   1. SM_PP0026_su47_SWP2_Boom.fbx (vertical support boom se2 ONLY, world-space origin -> mounted on RefuelOnMesh)
    #   2. SM_PP0026_su47_SWP2.fbx (swiveling turret head se3 + pods + barrels, centered at gimbal_pivot -> mounted on SWP2)
    boom_objs: list[bpy.types.Object] = []
    turret_objs: list[bpy.types.Object] = []
    pivot_shift = Matrix.Translation(-gimbal_pivot)
    for ob, nname in cannon_entries:
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
        if nname in ("se2", "se2_decal"):
            ob.data.transform(mw)
            ob.matrix_world = Matrix.Identity(4)
            boom_objs.append(ob)
        else:
            # Bake vertices into gimbal-pivot-centered local space for clean Yaw/Pitch turret tracking!
            ob.data.transform(pivot_shift @ mw)
            ob.matrix_world = Matrix.Translation(gimbal_pivot)
            turret_objs.append(ob)

    if boom_objs:
        bpy.ops.object.select_all(action="DESELECT")
        for ob in boom_objs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = boom_objs[0]
        if len(boom_objs) > 1:
            bpy.ops.object.join()
        boom_obj = bpy.context.view_layer.objects.active
        boom_obj.name = "SM_PP0026_su47_SWP2_Boom"
        boom_obj.data.name = "SM_PP0026_su47_SWP2_Boom"
        bpy.ops.export_scene.fbx(
            filepath=str(OUT_SWP2_BOOM_FBX),
            use_selection=True,
            object_types={"MESH"},
            mesh_smooth_type="FACE",
            axis_forward="X",
            axis_up="Z",
            global_scale=1.0,
            apply_unit_scale=True,
        )
        print(f"[FBX] Exported dorsal cannon vertical boom -> {OUT_SWP2_BOOM_FBX} ({OUT_SWP2_BOOM_FBX.stat().st_size} B, verts={len(boom_obj.data.vertices)})")

    bpy.ops.object.select_all(action="DESELECT")
    for ob in turret_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = turret_objs[0]
    bpy.ops.object.join()
    swp2_obj = bpy.context.view_layer.objects.active
    swp2_obj.name = "SM_PP0026_su47_SWP2"
    swp2_obj.data.name = "SM_PP0026_su47_SWP2"
    # Export turret head at local origin (0,0,0) == gimbal_pivot so UE5 rotation pivots around the swivel joint!
    saved_turret_loc = swp2_obj.location.copy()
    swp2_obj.location = Vector((0.0, 0.0, 0.0))
    bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_SWP2_FBX),
        use_selection=True,
        object_types={"MESH"},
        mesh_smooth_type="FACE",
        axis_forward="X",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
    )
    swp2_obj.location = saved_turret_loc
    bpy.context.view_layer.update()
    print(f"[FBX] Exported gimbal-centered dorsal twin cannon turret -> {OUT_SWP2_FBX} ({OUT_SWP2_FBX.stat().st_size} B, verts={len(swp2_obj.data.vertices)})")

    # 4. Compute exact YF-29 leading-edge flap & rudder hinges and relocate those 4 bones in Armature
    hinges = compute_leading_edge_hinges(flight_entries)
    relocate_armature_hinge_bones(arm, hinges)
    OUT_HINGES_JSON.write_text(json.dumps(hinges, indent=2), encoding="utf-8")
    print(f"[HINGE] Saved control surface hinge spec -> {OUT_HINGES_JSON}")

    # 4B. Bake world transforms and assign rigid AC8 bone vertex groups per part
    joined_objs: list[bpy.types.Object] = []
    bone_vert_counts: dict[str, int] = {}
    for ob, nname in flight_entries:
        # Skip PS3 alpha-overlay decal quads (Decal_WingL/R, Decal_Tail, Decal_Leg):
        # AC8's MP_Aircraft_Decal gets overwritten by the vanilla Su-47 emblem system,
        # while custom UE 5.4.4 UMaterials fall back to flat grey in AC8 5.4.3-0+UE5-Live.
        # Skipping these overlay quads reveals the crisp red/white/black gb290_00 PBR skin cleanly.
        mat_names = [m.name for m in ob.data.materials if m is not None]
        if any("Decal_" in mn for mn in mat_names):
            bpy.data.objects.remove(ob, do_unlink=True)
            continue

        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
        # Apply transform to mesh data so world space == object local space
        ob.data.transform(mw)
        ob.matrix_world = Matrix.Identity(4)

        bone_name = NODE_TO_AC8_BONE.get(nname, "BN_Body")
        vg = ob.vertex_groups.new(name=bone_name)
        all_v = list(range(len(ob.data.vertices)))
        vg.add(all_v, 1.0, "REPLACE")
        bone_vert_counts[bone_name] = bone_vert_counts.get(bone_name, 0) + len(all_v)
        joined_objs.append(ob)

    # Remove unused gear meshes & empty hierarchy nodes from in-flight scene
    for ob, _ in gear_entries:
        bpy.data.objects.remove(ob, do_unlink=True)
    for o in list(bpy.data.objects):
        if o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)

    # Join all flight parts into single SK_PP0026_su47 mesh
    bpy.ops.object.select_all(action="DESELECT")
    for ob in joined_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = joined_objs[0]
    bpy.ops.object.join()
    sk_obj = bpy.context.view_layer.objects.active
    sk_obj.name = "SK_PP0026_su47"
    sk_obj.data.name = "SK_PP0026_su47"

    # Ensure all 55 skeleton bones exist as vertex groups & bind Armature modifier
    for b in arm.data.bones:
        if b.name not in sk_obj.vertex_groups:
            sk_obj.vertex_groups.new(name=b.name)
    sk_obj.parent = arm
    mod = sk_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm

    print(f"[RIG] SK_PP0026_su47 joined: verts={len(sk_obj.data.vertices)}, polys={len(sk_obj.data.polygons)}, mats={len(sk_obj.data.materials)}")
    print(f"[RIG] Bone weights: {bone_vert_counts}")
    print(f"[RIG] Materials: {[m.name for m in sk_obj.data.materials]}")

    # 5. Export FBX (UE 5.4.4 compatible) & save packed .blend
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    sk_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        axis_forward="X",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
    )
    print(f"[FBX] Exported -> {OUT_FBX} ({OUT_FBX.stat().st_size} B)")

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[BLEND] Saved -> {OUT_BLEND} ({OUT_BLEND.stat().st_size} B)")

    # 6. Render 4-view studio preview (both SK_PP0026_su47 + deployed SM_PP0026_su47_SWP2 visible!)
    if not args.skip_preview:
        render_four_view_preview(sk_obj, CANNON_PREVIEW_OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
