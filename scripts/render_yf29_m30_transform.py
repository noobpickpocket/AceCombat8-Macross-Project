"""Build and render YF-29 Durandal transformation test animations (F->G, G->B, F->B)
using the current in-game Macross 30 high-res g*_290 models (gg_290.mdl, gb_290.mdl, we_290.mdl)
and the v3.28 4K PBR texture suite (art_source/stageB_m30_model/textures).

Usage:
  blender -b --factory-startup -P scripts/render_yf29_m30_transform.py -- --mode check
  blender -b --factory-startup -P scripts/render_yf29_m30_transform.py -- --mode all
  blender -b --factory-startup -P scripts/render_yf29_m30_transform.py -- --mode f2g
"""

from __future__ import annotations

import argparse
import csv
import math
import struct
import sys
import time
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
from mathutils import Matrix, Quaternion, Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
RES_ROOT = REPO_ROOT / "YF29_Resources"
MS_DIR = RES_ROOT / "01_原始资源" / "data" / "ms" / "290"
WEP_DIR = RES_ROOT / "01_原始资源" / "data" / "weapon"
CSV_PATH = RES_ROOT / "05_索引" / "模型节点与骨架.csv"
STAGEB_TEX_DIR = REPO_ROOT / "art_source" / "stageB_m30_model" / "textures"
OUT_DIR = REPO_ROOT / "art_source" / "stageB_m30_model" / "transform_test"


def unpack(x: bytes, i: int, fmt: str):
    return struct.unpack_from(">" + fmt, x, i)


def u(x: bytes, i: int) -> int:
    return unpack(x, i, "I")[0]


def quat_from_6bytes(x: bytes, i: int) -> Quaternion:
    key = int.from_bytes(x[i : i + 6], "big")
    abc = [((key >> n & 32767) - 16383.5) / 23169.77 for n in (32, 17, 2)]
    abc.insert(key & 3, (-1 if key >> 47 else 1) * math.sqrt(max(0.0, 1.0 - sum(c * c for c in abc))))
    return Quaternion([abc[-1]] + abc[:3]).normalized()


def find_stageb_or_orig_png(stem: str) -> Path | None:
    """Prefer current in-game v3.28 textures in art_source/stageB_m30_model/textures/."""
    cand = STAGEB_TEX_DIR / f"T_YF29_M30_{stem}.png"
    if cand.exists():
        return cand
    low = f"t_yf29_m30_{stem.lower()}.png"
    for p in STAGEB_TEX_DIR.glob("*.png"):
        if p.name.lower() == low:
            return p
    for p in (RES_ROOT / "03_PNG").rglob(stem + ".png"):
        return p
    return None


def load_image(path: Path, colorspace: str = "sRGB") -> bpy.types.Image:
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def wire_directx_normal(nt: bpy.types.NodeTree, img_path: Path, bsdf_normal_in, strength: float = 0.72, loc=(-560, -240)):
    """Load DirectX tangent-space normal map (flip G for Blender OpenGL) into BSDF Normal."""
    link = nt.links.new
    n_tex = nt.nodes.new("ShaderNodeTexImage")
    n_tex.image = load_image(img_path, "Non-Color")
    n_tex.location = loc

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (loc[0] + 280, loc[1])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    inv.location = (loc[0] + 440, loc[1] - 60)
    comb = nt.nodes.new("ShaderNodeCombineColor")
    comb.location = (loc[0] + 600, loc[1])

    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = strength
    nmap.location = (loc[0] + 780, loc[1])

    link(n_tex.outputs["Color"], sep.inputs["Color"])
    link(sep.outputs["Red"], comb.inputs["Red"])
    link(sep.outputs["Green"], inv.inputs[1])
    link(inv.outputs["Value"], comb.inputs["Green"])
    link(sep.outputs["Blue"], comb.inputs["Blue"])
    link(comb.outputs["Color"], nmap.inputs["Color"])
    link(nmap.outputs["Normal"], bsdf_normal_in)


def wire_mro(nt: bpy.types.NodeTree, mro_path: Path, bsdf, base_tex_out=None, loc=(-560, 20)):
    """Wire R=Metallic, G=Roughness, B=AO (multiplied into Base Color if provided)."""
    link = nt.links.new
    mro = nt.nodes.new("ShaderNodeTexImage")
    mro.image = load_image(mro_path, "Non-Color")
    mro.location = loc

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (loc[0] + 280, loc[1])
    link(mro.outputs["Color"], sep.inputs["Color"])

    link(sep.outputs["Red"], bsdf.inputs["Metallic"])
    link(sep.outputs["Green"], bsdf.inputs["Roughness"])

    if base_tex_out is not None:
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.45
        mix_ao.location = (loc[0] + 520, loc[1] + 260)
        link(base_tex_out, mix_ao.inputs["A"])
        link(sep.outputs["Blue"], mix_ao.inputs["B"])
        link(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])


def wire_emissive_mask(nt: bpy.types.NodeTree, base_tex_out, em_path: Path, bsdf, strength: float, loc=(-560, -520)):
    """Wire green-channel EmissiveZone mask * Base Color -> BSDF Emission."""
    link = nt.links.new
    em_tex = nt.nodes.new("ShaderNodeTexImage")
    em_tex.image = load_image(em_path, "Non-Color")
    em_tex.location = loc

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (loc[0] + 280, loc[1])
    link(em_tex.outputs["Color"], sep.inputs["Color"])

    mul_s = nt.nodes.new("ShaderNodeMath")
    mul_s.operation = "MULTIPLY"
    mul_s.inputs[1].default_value = strength
    mul_s.location = (loc[0] + 460, loc[1])
    link(sep.outputs["Green"], mul_s.inputs[0])

    link(base_tex_out, bsdf.inputs["Emission Color"])
    link(mul_s.outputs["Value"], bsdf.inputs["Emission Strength"])


def build_v328_material(raw_mname: str, tex_name: str, prefix: str) -> bpy.types.Material:
    """Build Cycles PBR material faithfully matching the current in-game v3.28 AC8 appearance."""
    stem = tex_name[:-4] if tex_name.lower().endswith(".dds") else tex_name
    low_m = raw_mname.lower()
    low_s = stem.lower()

    if "canopy" in low_m and "cgfx" not in low_m:
        key = "V328_CanopyGlass"
    elif low_s == "mb290_09" or "cgfxshader9" in low_m:
        key = "V328_CanopyFoldQuartz"
    elif low_s == "mb290_08" or "nose_light" in low_m:
        key = "V328_NoseCrystal"
    elif "decal" in low_m or low_s in {"mb290_03", "mb290_04", "mb290_05", "mb290_06", "mb290_07"}:
        key = f"V328_Decal_{low_s}"
    elif "light" in low_m and low_s in {"gb290_00", "mb290_00"}:
        key = "V328_BodyLight"
    elif low_s in {"gb290_00", "mb290_00"}:
        key = "V328_Body"
    elif low_s == "mb290_inner" or "inner" in low_m or "kuro" in low_m:
        key = "V328_InnerMech"
    elif low_s == "mb291_missile" or "missile" in low_m:
        key = "V328_Missile"
    elif low_s == "we_290" or prefix.startswith("we"):
        key = "V328_Gunpod"
    else:
        key = f"V328_{prefix}_{raw_mname}"

    if key in bpy.data.materials:
        return bpy.data.materials[key]

    mat = bpy.data.materials.new(key)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    link = nt.links.new

    if key in ("V328_Body", "V328_BodyLight"):
        p_c = find_stageb_or_orig_png("gb290_00")
        p_n = find_stageb_or_orig_png("gb290_n")
        p_mro = find_stageb_or_orig_png("gb290_MRO")
        p_e = find_stageb_or_orig_png("gb290_E")

        c_tex = nt.nodes.new("ShaderNodeTexImage")
        c_tex.image = load_image(p_c, "sRGB")
        c_tex.location = (-560, 320)

        if p_mro:
            wire_mro(nt, p_mro, bsdf, base_tex_out=c_tex.outputs["Color"])
        else:
            link(c_tex.outputs["Color"], bsdf.inputs["Base Color"])
            bsdf.inputs["Metallic"].default_value = 0.28
            bsdf.inputs["Roughness"].default_value = 0.34

        if p_n:
            wire_directx_normal(nt, p_n, bsdf.inputs["Normal"], strength=0.72)
        if p_e:
            em_str = 8.5 if key == "V328_BodyLight" else 6.0
            wire_emissive_mask(nt, c_tex.outputs["Color"], p_e, bsdf, strength=em_str)

        bsdf.inputs["Coat Weight"].default_value = 0.32
        bsdf.inputs["Coat Roughness"].default_value = 0.14

    elif key == "V328_CanopyFoldQuartz":
        p_c = find_stageb_or_orig_png("mb290_09")
        p_n = find_stageb_or_orig_png("mb290_09_n")
        p_mro = find_stageb_or_orig_png("mb290_09_mro")
        p_e = find_stageb_or_orig_png("mb290_09_E")

        c_tex = nt.nodes.new("ShaderNodeTexImage")
        c_tex.image = load_image(p_c, "sRGB")
        c_tex.location = (-560, 320)
        if p_mro:
            wire_mro(nt, p_mro, bsdf, base_tex_out=c_tex.outputs["Color"])
        else:
            link(c_tex.outputs["Color"], bsdf.inputs["Base Color"])
        if p_n:
            wire_directx_normal(nt, p_n, bsdf.inputs["Normal"], strength=0.85)
        if p_e:
            wire_emissive_mask(nt, c_tex.outputs["Color"], p_e, bsdf, strength=5.0)
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.04

    elif key == "V328_CanopyGlass":
        bsdf.inputs["Base Color"].default_value = (0.04, 0.08, 0.16, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.05
        bsdf.inputs["Roughness"].default_value = 0.06
        bsdf.inputs["IOR"].default_value = 1.52
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.03
        bsdf.inputs["Alpha"].default_value = 0.58

    elif key == "V328_NoseCrystal":
        p_c = find_stageb_or_orig_png("mb290_08")
        p_e = find_stageb_or_orig_png("mb290_08_E")
        c_tex = nt.nodes.new("ShaderNodeTexImage")
        c_tex.image = load_image(p_c, "sRGB")
        c_tex.extension = "EXTEND"
        c_tex.location = (-560, 320)
        link(c_tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.25
        bsdf.inputs["Roughness"].default_value = 0.18
        bsdf.inputs["Coat Weight"].default_value = 0.85
        if p_e:
            wire_emissive_mask(nt, c_tex.outputs["Color"], p_e, bsdf, strength=4.2)

    elif key.startswith("V328_Decal_"):
        p_c = find_stageb_or_orig_png(low_s)
        if p_c:
            c_tex = nt.nodes.new("ShaderNodeTexImage")
            c_tex.image = load_image(p_c, "sRGB")
            c_tex.location = (-560, 260)
            link(c_tex.outputs["Color"], bsdf.inputs["Base Color"])
            link(c_tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        bsdf.inputs["Metallic"].default_value = 0.15
        bsdf.inputs["Roughness"].default_value = 0.38

    elif key == "V328_InnerMech":
        bsdf.inputs["Base Color"].default_value = (0.045, 0.048, 0.055, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.78
        bsdf.inputs["Roughness"].default_value = 0.36

    elif key == "V328_Missile":
        p_c = find_stageb_or_orig_png("mb291_missile")
        if p_c:
            c_tex = nt.nodes.new("ShaderNodeTexImage")
            c_tex.image = load_image(p_c, "sRGB")
            link(c_tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.35
        bsdf.inputs["Roughness"].default_value = 0.32

    elif key == "V328_Gunpod":
        p_c = find_stageb_or_orig_png("we_290")
        p_n = find_stageb_or_orig_png("we_290_n")
        if p_c:
            c_tex = nt.nodes.new("ShaderNodeTexImage")
            c_tex.image = load_image(p_c, "sRGB")
            c_tex.location = (-560, 260)
            link(c_tex.outputs["Color"], bsdf.inputs["Base Color"])
        if p_n:
            wire_directx_normal(nt, p_n, bsdf.inputs["Normal"], strength=0.65)
        bsdf.inputs["Metallic"].default_value = 0.45
        bsdf.inputs["Roughness"].default_value = 0.32
        bsdf.inputs["Coat Weight"].default_value = 0.25

    else:
        p_c = find_stageb_or_orig_png(stem)
        if p_c:
            c_tex = nt.nodes.new("ShaderNodeTexImage")
            c_tex.image = load_image(p_c, "sRGB")
            link(c_tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.3
        bsdf.inputs["Roughness"].default_value = 0.35

    return mat


def read_mdl(mdl_name: str, csv_rows: list[list[str]]) -> tuple[list[bpy.types.Object], list[bpy.types.Object]]:
    mdl_path = (MS_DIR if not mdl_name.startswith("we") else WEP_DIR) / f"{mdl_name}.mdl"
    x = mdl_path.read_bytes()
    t = x.index(b" XET")
    textures = [x[k : k + 260].split(b"\x00")[0].decode() for k in range(t + 16, t + 16 + u(x, t + 4), 260)]

    mats: list[bpy.types.Material] = []
    i = 60
    for _ in range(u(x, 40)):
        raw_mname = x[i : i + 64].split(b"\x00")[0].decode(errors="replace")
        tex_idx = u(x, i + 424)
        tex_name = textures[tex_idx] if tex_idx < len(textures) else ""
        mats.append(build_v328_material(raw_mname, tex_name, mdl_name))
        i += 16 + u(x, i - 12)

    a = x.index(b"HMTA")
    binds = {unpack(x, a + 36 + 32 * j, "H")[0]: unpack(x, a + 38 + 32 * j, "HH") for j in range(u(x, a + 8))}

    scene = bpy.context.scene
    nodes: list[bpy.types.Object] = []
    for row in csv_rows:
        if row[0] != f"{mdl_name}.mdl":
            continue
        o = bpy.data.objects.new(f"{mdl_name}_{row[2] or 'root'}", None)
        scene.collection.objects.link(o)
        o.empty_display_size = 0.1
        o.rotation_mode = "QUATERNION"
        o.location = list(map(float, row[11:14]))
        o.rotation_quaternion = list(map(float, [row[10]] + row[7:10]))
        o.scale = list(map(float, row[14:17]))
        if int(row[3]) >= 0:
            o.parent = nodes[int(row[3])]
        nodes.append(o)

    meshes: list[bpy.types.Object] = []
    i = x.index(b"2HMG")
    cnt = u(x, i + 8)
    i += 16
    for j in range(cnt):
        m_idx, b_idx = binds[j]
        part_name = x[i + 16 : i + 48].split(b"\x00")[0].decode(errors="replace")
        p = i + 96
        for _ in range(u(x, i + 8)):
            h = p + 16
            nf = unpack(x, h + 10, "H")[0]
            f_off = h + unpack(x, h + 18, "H")[0]
            v_off = h + unpack(x, h + 26, "H")[0]
            indices = unpack(x, f_off, f"{nf}H")
            nv = 1 + max(indices)
            verts = [unpack(x, v_off + l * 28, "3f") for l in range(nv)]
            uv = [unpack(x, v_off + l * 28 + 24, "2e") for l in range(nv)]
            faces = [indices[l : l + 3] for l in range(0, nf - 2, 3)]

            mesh = bpy.data.meshes.new(f"{mdl_name}_{part_name}")
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            normals = []
            for l in range(nv):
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
                a1, a2 = uv[loop.vertex_index]
                uv_layer.data[loop.index].uv = (a1, 1.0 - a2)

            ob = bpy.data.objects.new(mesh.name, mesh)
            scene.collection.objects.link(ob)
            ob.parent = nodes[b_idx]
            mesh.materials.append(mats[m_idx])
            meshes.append(ob)
            p += 16 + u(x, p + 4)
        i += 16 + u(x, i + 4)

    return nodes, meshes


def read_anm(nodes: list[bpy.types.Object], filename: str) -> list[list[tuple[Vector, Quaternion]]]:
    x = (MS_DIR / filename).read_bytes()[40:]
    start, n, frames, segments = unpack(x, 12, "4H")
    cr, ct, cs, user, nr, nt, ns = unpack(x, 22, "7H")
    p = 80
    ids = []
    for count, pad in zip([cr, ct, cs, nr, nt, ns], [8, 4, 4, 4, 4, 4]):
        ids.append(unpack(x, p, f"{count}H"))
        p += 2 * ((count + pad - 1) // pad * pad)
    assert len(nodes) == n and cs == ns == user == 0, f"{filename}: mismatch n={n} vs {len(nodes)}"

    saved = [(o.location.copy(), o.rotation_quaternion.copy()) for o in nodes]
    for j, idx in enumerate(ids[0]):
        nodes[idx].rotation_quaternion = quat_from_6bytes(x, 60 + u(x, 60) + 6 * j)
    for j, idx in enumerate(ids[1]):
        nodes[idx].location = unpack(x, 64 + u(x, 64) + 12 * j, "3f")

    result = []
    for a in range(segments):
        off = u(x, 52 + u(x, 52) + 8 * a + 4)
        ff, num = unpack(x, 56 + u(x, 56) + 4 * a, "HH")
        t = off + nr * 6
        mid = t + nt * 12 + 10 + ((nr + nt) * num + 7) // 8
        assert ff == len(result), f"{filename} seg {a}: ff={ff} != {len(result)}"
        for k in range(num + 1):
            for j, idx in enumerate(ids[3]):
                nodes[idx].rotation_quaternion = quat_from_6bytes(
                    x, off + 6 * j if not k else mid + 6 * (num * j + k - 1)
                )
            for j, idx in enumerate(ids[4]):
                nodes[idx].location = unpack(
                    x, t + 12 * j if not k else mid + 6 * num * nr + 12 * (num * j + k - 1), "3f"
                )
            result.append([(o.location.copy(), o.rotation_quaternion.copy()) for o in nodes])

    for o, (pos, q) in zip(nodes, saved):
        o.location = pos
        o.rotation_quaternion = q

    assert len(result) == frames
    return result


def apply_g2b_seam_fix(motion: list[list[tuple[Vector, Quaternion]]]) -> list[list[tuple[Vector, Quaternion]]]:
    """Apply YF29_BATTROID_05 nose-tip (henkei3=15) and chest-connector (mune2=6, mune3=7) seam seating."""
    out = [[(p.copy(), q.copy()) for (p, q) in frame] for frame in motion]
    nose_y = [0, 0.02, 0.12, 0.31, 0.56, 0.75, 0.85, 0.83, 0.74, 0.64, 0.54, 0.51, 0.57, 0.72, 0.89, 1.06, 1.01, 0.86, 0.63, 0.33, 0]
    nose_z = [0, 0, 0, 0, 0.02, 0.06, 0.09, 0.06, 0.02, 0.02, 0.03, 0.06, 0.10, 0.13, 0.11, 0.03, 0, 0.02, 0.05, 0.06, 0]
    for tick, (pose, dy, dz) in enumerate(zip(out, nose_y, nose_z)):
        pose[15][0].y += dy * 1.19 + 0.065 + max(0.0, 1.0 - abs(dy - 0.54) * 4.0) * 0.18
        pose[15][0].z += dz + 0.025 - max(0.0, 1.0 - abs(tick - 1) / 2.0) * 0.085
        delta = pose[6][0].normalized() * 0.35
        delta -= Vector((0.0, 0.075, -0.017)) * max(0.0, 1.0 - abs(tick - 16) / 3.0)
        pose[6] = (pose[6][0] - delta, pose[6][1])
        pose[7] = (pose[7][0] + pose[6][1].inverted() @ delta, pose[7][1])
    return out


def setup_studio_cycles(res_x: int = 1280, res_y: int = 720, samples: int = 36):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    use_gpu = False
    for d in prefs.devices:
        if d.type == "OPTIX":
            d.use = True
            use_gpu = True
        else:
            d.use = False
    s.cycles.device = "GPU" if use_gpu else "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.025
    s.cycles.max_bounces = 4
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 3
    s.cycles.transmission_bounces = 4
    s.cycles.transparent_max_bounces = 8
    s.cycles.sample_clamp_indirect = 2.0
    s.cycles.use_denoising = True
    if use_gpu:
        s.cycles.denoiser = "OPTIX"
    s.render.use_persistent_data = True

    s.render.resolution_x = res_x
    s.render.resolution_y = res_y
    s.render.resolution_percentage = 100
    s.render.fps = 30
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"

    s.world = bpy.data.worlds.new("YF29_Studio")
    nt = s.world.node_tree
    nodes = nt.nodes
    wire = nt.links.new
    ambient = nodes.get("Background")
    ambient.inputs[0].default_value = (0.58, 0.70, 0.92, 1.0)
    ambient.inputs[1].default_value = 0.78

    win = nodes.new("ShaderNodeTexCoord")
    dist = nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    wire(win.outputs["Window"], dist.inputs[0])
    dist.inputs[1].default_value = (0.50, 0.50, 0.0)
    ramp = nodes.new("ShaderNodeValToRGB")
    wire(dist.outputs["Value"], ramp.inputs[0])
    ramp.color_ramp.elements[0].color = (0.11, 0.17, 0.26, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.012, 0.022, 0.045, 1.0)

    bg = nodes.new("ShaderNodeBackground")
    wire(ramp.outputs[0], bg.inputs[0])
    mix = nodes.new("ShaderNodeMixShader")
    wire(nodes.new("ShaderNodeLightPath").outputs[0], mix.inputs[0])
    wire(ambient.outputs[0], mix.inputs[1])
    wire(bg.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], nodes.get("World Output").inputs[0])

    def add_light(name: str, loc, energy: float, size: float, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.shape = "DISK"
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        s.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 14)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    add_light("Key", (-26, -28, 46), 36000, 18, (1.0, 0.95, 0.88))
    add_light("Fill", (24, -22, 22), 20000, 16, (0.76, 0.88, 1.0))
    add_light("Rim", (4, 26, 38), 42000, 14, (0.74, 0.88, 1.0))
    add_light("Bounce", (-8, -10, -10), 8000, 22, (0.82, 0.90, 1.0))

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.type = "PERSP"
    cam.data.lens = 45.0
    cam.data.clip_start = 0.5
    cam.data.clip_end = 600.0
    return cam


def keyframe_batch(nodes: list[bpy.types.Object], takes: list[tuple[int, list[tuple[Vector, Quaternion]]]], root_z_up: bool = True):
    """Keyframe all child nodes (skipping root index 0 rotation so root stays Z-up)."""
    root_q = Quaternion((1, 0, 0), math.pi / 2)
    for j, o in enumerate(nodes):
        prev = None
        for f, pose in takes:
            pos, q = pose[j]
            q = root_q.copy() if (j == 0 and root_z_up) else q.copy()
            if prev is not None and q.dot(prev) < 0.0:
                q.negate()
            prev = q
            o.location = pos
            o.rotation_quaternion = q
            o.keyframe_insert(data_path="location", frame=f)
            o.keyframe_insert(data_path="rotation_quaternion", frame=f)


def set_batch_visibility(meshes: list[bpy.types.Object], frame_flags: list[tuple[int, bool]]):
    for ob in meshes:
        for f, hidden in frame_flags:
            ob.hide_render = hidden
            ob.hide_viewport = hidden
            ob.keyframe_insert(data_path="hide_render", frame=f)
            ob.keyframe_insert(data_path="hide_viewport", frame=f)


def smooth_step(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def keyframe_camera_track(
    cam: bpy.types.Object,
    all_meshes: list[bpy.types.Object],
    frame_start: int,
    frame_end: int,
    az_el_fn,
    margin: float = 0.11,
):
    """Compute exact per-frame camera position/rotation along az_el_fn(frame) while guaranteeing
    every visible mesh vertex stays comfortably inside the 16:9 viewport with `margin` breathing room.
    """
    s = bpy.context.scene
    # Pass 1: measure visible world bounding center & required camera distance on every frame
    centers: list[Vector] = []
    req_dists: list[float] = []
    azs: list[float] = []
    els: list[float] = []

    lens = cam.data.lens
    sw = cam.data.sensor_width
    sh = sw * (s.render.resolution_y / s.render.resolution_x)
    tan_hx = (sw * 0.5) / lens
    tan_hy = (sh * 0.5) / lens
    avail = 1.0 - 2.0 * margin

    for f in range(frame_start, frame_end + 1):
        s.frame_set(f)
        bpy.context.view_layer.update()
        az_deg, el_deg = az_el_fn(f)
        azs.append(az_deg)
        els.append(el_deg)

        # Gather all visible bounding-box corners (fast & conservative!)
        pts: list[Vector] = []
        for ob in all_meshes:
            if ob.hide_render:
                continue
            mw = ob.matrix_world
            for c in ob.bound_box:
                pts.append(mw @ Vector(c))
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        zs = [p.z for p in pts]
        center = Vector(((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, (min(zs) + max(zs)) * 0.5))
        centers.append(center)

        az = math.radians(az_deg)
        el = math.radians(el_deg)
        dr = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
        fwd = -dr
        world_up = Vector((0.0, 0.0, 1.0))
        right = fwd.cross(world_up).normalized()
        up = right.cross(fwd).normalized()

        d_need = 45.0
        for p in pts:
            rel = p - center
            z_cam = rel.dot(fwd)
            x_cam = abs(rel.dot(right))
            y_cam = abs(rel.dot(up))
            # Projective half-width at depth (d + z_cam) is (d + z_cam) * tan_h; need x_cam <= avail * half_width
            dx = x_cam / (avail * tan_hx) - z_cam
            dy = y_cam / (avail * tan_hy) - z_cam
            if dx > d_need:
                d_need = dx
            if dy > d_need:
                d_need = dy
        req_dists.append(d_need)

    # Pass 2: smooth centers (moving average) and take smooth upper envelope of distance so camera glides cinematically
    n = len(centers)
    win_c = 11
    smooth_centers = []
    for i in range(n):
        a = max(0, i - win_c)
        b = min(n, i + win_c + 1)
        avg = sum(centers[a:b], Vector((0.0, 0.0, 0.0))) / float(b - a)
        smooth_centers.append(avg)

    # Smooth distance with generous ceiling so camera never jerks
    max_d = max(req_dists)
    smooth_dists = []
    win_d = 15
    for i in range(n):
        a = max(0, i - win_d)
        b = min(n, i + win_d + 1)
        local_max = max(req_dists[a:b])
        smooth_dists.append(0.30 * max_d + 0.70 * local_max + 0.8)

    # Keyframe camera per frame
    cam.rotation_mode = "QUATERNION"
    prev_q = None
    for idx, f in enumerate(range(frame_start, frame_end + 1)):
        az = math.radians(azs[idx])
        el = math.radians(els[idx])
        dr = Vector((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))).normalized()
        cam.location = smooth_centers[idx] + dr * smooth_dists[idx]
        q = (-dr).to_track_quat("-Z", "Y")
        if prev_q is not None and q.dot(prev_q) < 0.0:
            q.negate()
        prev_q = q
        cam.rotation_quaternion = q
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # Pass 3: strict screen-space verification across sampled frames
    min_u, max_u, min_v, max_v = 1.0, 0.0, 1.0, 0.0
    for f in range(frame_start, frame_end + 1, 5):
        s.frame_set(f)
        bpy.context.view_layer.update()
        for ob in all_meshes:
            if ob.hide_render:
                continue
            mw = ob.matrix_world
            for c in ob.bound_box:
                co = world_to_camera_view(s, cam, mw @ Vector(c))
                min_u = min(min_u, co.x)
                max_u = max(max_u, co.x)
                min_v = min(min_v, co.y)
                max_v = max(max_v, co.y)
    print(f"[FRAME-CHECK] Viewport bounds U=[{min_u:.3f},{max_u:.3f}] V=[{min_v:.3f},{max_v:.3f}] (dist max={max(smooth_dists):.1f})")


def build_sequence_scene(seq_name: str, res_x: int = 1280, res_y: int = 720, samples: int = 36):
    """Build a fresh Blender scene for one of: 'f2g', 'g2b', 'f2b'."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    csv_rows = list(csv.reader(CSV_PATH.open(encoding="utf-8-sig")))[1:]
    cam = setup_studio_cycles(res_x=res_x, res_y=res_y, samples=samples)
    s = bpy.context.scene

    gg_nodes, gg_meshes = read_mdl("gg_290", csv_rows)
    we_nodes, we_meshes = read_mdl("we_290", csv_rows)
    gg_buki = next(n for n in gg_nodes if n.name.endswith("_r_buki_fix"))

    all_meshes = list(gg_meshes) + list(we_meshes)

    if seq_name == "f2g":
        # Fighter -> GERWALK: mg290_47.anm reversed (frame 24 -> 0)
        anm_47 = read_anm(gg_nodes, "mg290_47.anm")
        f2g_motion = list(reversed(anm_47))  # 25 frames: index 0 = Fighter, index 24 = GERWALK

        c_gg = we_nodes[0].constraints.new("COPY_TRANSFORMS")
        c_gg.target = gg_buki

        # Timeline: 210 frames (7.0s @ 30fps)
        #   1..24   : Fighter hold
        #   25..97  : F -> G transform (25 poses spaced 3 frames apart = 2.4s slow-mo)
        #   98..210 : GERWALK hover showcase with gentle vertical breathing
        takes = [(1, f2g_motion[0]), (25, f2g_motion[0])]
        for i, p in enumerate(f2g_motion[1:], start=1):
            takes.append((25 + 3 * i, p))
        # Subtle Gerwalk hover bob on frames 98..210
        g_base = f2g_motion[-1]
        for f in range(105, 211, 10):
            bob = 0.45 * math.sin((f - 97) * 2.0 * math.pi / 60.0)
            pose_bob = [(pos.copy(), q.copy()) for (pos, q) in g_base]
            pose_bob[0] = (Vector((pose_bob[0][0].x, pose_bob[0][0].y, pose_bob[0][0].z + bob)), pose_bob[0][1])
            takes.append((f, pose_bob))
        keyframe_batch(gg_nodes, takes)

        s.frame_start = 1
        s.frame_end = 210

        def cam_fn(f: int):
            if f <= 25:
                u = smooth_step((f - 1) / 24.0)
                return (44.0 - 4.0 * u, 16.0 - 1.0 * u)
            elif f <= 97:
                u = smooth_step((f - 25) / 72.0)
                return (40.0 - 6.0 * u, 15.0 - 4.0 * u)
            else:
                u = smooth_step((f - 97) / 113.0)
                # Orbit smoothly from front-right (+34°) across front (0°) to front-left (-42°)
                return (34.0 - 76.0 * u, 11.0 + 5.0 * math.sin(u * math.pi))

        keyframe_camera_track(cam, all_meshes, 1, 210, cam_fn, margin=0.075)
        key_frames = [1, 43, 61, 82, 145]

    elif seq_name == "g2b":
        # GERWALK -> Battroid: mg290_48.anm (21 poses) + gb_290 mb290_47.anm aerial showcase
        gb_nodes, gb_meshes = read_mdl("gb_290", csv_rows)
        all_meshes.extend(gb_meshes)
        gb_buki = next(n for n in gb_nodes if n.name.endswith("_r_buki_fix"))

        anm_48 = apply_g2b_seam_fix(read_anm(gg_nodes, "mg290_48.anm"))
        anm_b47 = read_anm(gb_nodes, "mb290_47.anm")

        c_gg = we_nodes[0].constraints.new("COPY_TRANSFORMS")
        c_gg.target = gg_buki
        c_gb = we_nodes[0].constraints.new("COPY_TRANSFORMS")
        c_gb.target = gb_buki

        switch_f = 121
        for f, w_gb in [(1, 0.0), (switch_f - 1, 0.0), (switch_f, 1.0)]:
            c_gg.influence = 1.0 - w_gb
            c_gb.influence = w_gb
            c_gg.keyframe_insert(data_path="influence", frame=f)
            c_gb.keyframe_insert(data_path="influence", frame=f)

        set_batch_visibility(gg_meshes, [(1, False), (switch_f - 1, False), (switch_f, True)])
        set_batch_visibility(gb_meshes, [(1, True), (switch_f - 1, True), (switch_f, False)])

        # Timeline: 210 frames (7.0s @ 30fps)
        #   1..24    : GERWALK hold
        #   25..105  : G -> B transform (21 poses spaced 4 frames apart = 2.67s slow-mo)
        #   106..120 : Battroid lock-in hold (gg_290)
        #   121..210 : Battroid aerial hover & orbit showcase (gb_290 + mb290_47.anm)
        gg_takes = [(1, anm_48[0]), (25, anm_48[0])]
        for i, p in enumerate(anm_48[1:], start=1):
            gg_takes.append((25 + 4 * i, p))
        gg_takes.append((120, anm_48[-1]))
        keyframe_batch(gg_nodes, gg_takes)

        gb_takes = [(switch_f + i, anm_b47[i]) for i in range(min(len(anm_b47), 210 - switch_f + 1))]
        keyframe_batch(gb_nodes, gb_takes)

        s.frame_start = 1
        s.frame_end = 210

        def cam_fn(f: int):
            if f <= 25:
                u = smooth_step((f - 1) / 24.0)
                return (46.0 - 2.0 * u, 11.0)
            elif f <= 120:
                u = smooth_step((f - 25) / 95.0)
                return (44.0 - 20.0 * u, 11.0 - 3.0 * u)
            else:
                # Deliberate clean hero angle cut on switch to gb_290, then smooth orbit across front
                u = smooth_step((f - 121) / 89.0)
                return (38.0 - 74.0 * u, 9.0 + 4.0 * math.sin(u * math.pi))

        keyframe_camera_track(cam, all_meshes, 1, 210, cam_fn, margin=0.075)
        key_frames = [1, 45, 65, 89, 155]

    elif seq_name == "f2b":
        # Direct Fighter -> Battroid: mg290_49.anm (21 poses) + gb_290 mb290_47.anm aerial showcase
        gb_nodes, gb_meshes = read_mdl("gb_290", csv_rows)
        all_meshes.extend(gb_meshes)
        gb_buki = next(n for n in gb_nodes if n.name.endswith("_r_buki_fix"))

        anm_49 = read_anm(gg_nodes, "mg290_49.anm")
        anm_b47 = read_anm(gb_nodes, "mb290_47.anm")

        c_gg = we_nodes[0].constraints.new("COPY_TRANSFORMS")
        c_gg.target = gg_buki
        c_gb = we_nodes[0].constraints.new("COPY_TRANSFORMS")
        c_gb.target = gb_buki

        switch_f = 121
        for f, w_gb in [(1, 0.0), (switch_f - 1, 0.0), (switch_f, 1.0)]:
            c_gg.influence = 1.0 - w_gb
            c_gb.influence = w_gb
            c_gg.keyframe_insert(data_path="influence", frame=f)
            c_gb.keyframe_insert(data_path="influence", frame=f)

        set_batch_visibility(gg_meshes, [(1, False), (switch_f - 1, False), (switch_f, True)])
        set_batch_visibility(gb_meshes, [(1, True), (switch_f - 1, True), (switch_f, False)])

        # Timeline: 210 frames (7.0s @ 30fps)
        #   1..24    : Fighter hold
        #   25..105  : Direct F -> B transform (21 poses spaced 4 frames apart = 2.67s slow-mo)
        #   106..120 : Battroid lock-in hold (gg_290)
        #   121..210 : Battroid aerial hover & orbit showcase (gb_290 + mb290_47.anm)
        gg_takes = [(1, anm_49[0]), (25, anm_49[0])]
        for i, p in enumerate(anm_49[1:], start=1):
            gg_takes.append((25 + 4 * i, p))
        gg_takes.append((120, anm_49[-1]))
        keyframe_batch(gg_nodes, gg_takes)

        gb_takes = [(switch_f + i, anm_b47[i]) for i in range(min(len(anm_b47), 210 - switch_f + 1))]
        keyframe_batch(gb_nodes, gb_takes)

        s.frame_start = 1
        s.frame_end = 210

        def cam_fn(f: int):
            if f <= 25:
                u = smooth_step((f - 1) / 24.0)
                return (46.0 - 2.0 * u, 16.0 - 1.0 * u)
            elif f <= 120:
                u = smooth_step((f - 25) / 95.0)
                return (44.0 - 20.0 * u, 15.0 - 6.0 * u)
            else:
                u = smooth_step((f - 121) / 89.0)
                return (38.0 - 74.0 * u, 9.0 + 4.0 * math.sin(u * math.pi))

        keyframe_camera_track(cam, all_meshes, 1, 210, cam_fn, margin=0.075)
        key_frames = [1, 45, 65, 89, 155]
    else:
        raise ValueError(f"Unknown sequence: {seq_name}")

    return key_frames


def render_contact_strip(seq_name: str, key_frames: list[int], out_png: Path):
    """Render 5 keyframe stills and stitch into a horizontal progression strip."""
    s = bpy.context.scene
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"

    old_x, old_y = s.render.resolution_x, s.render.resolution_y
    s.render.resolution_x = 640
    s.render.resolution_y = 360

    tmp_paths = []
    for idx, f in enumerate(key_frames):
        s.frame_set(f)
        p = OUT_DIR / f"_strip_{seq_name}_{idx}.png"
        s.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tmp_paths.append(p)

    imgs = [bpy.data.images.load(str(p)) for p in tmp_paths]
    w, h = imgs[0].size
    n = len(imgs)
    strip = bpy.data.images.new(f"Strip_{seq_name}", width=w * n, height=h, alpha=False)
    arr = np.zeros((h, w * n, 4), dtype=np.float32)
    for idx, im in enumerate(imgs):
        px = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
        arr[:, idx * w : (idx + 1) * w, :] = px
        if idx > 0:
            arr[:, idx * w - 1 : idx * w + 1, :3] = 0.28
    strip.pixels.foreach_set(arr.ravel())
    strip.filepath_raw = str(out_png)
    strip.file_format = "PNG"
    strip.save()

    for p in tmp_paths:
        p.unlink(missing_ok=True)
    s.render.resolution_x = old_x
    s.render.resolution_y = old_y
    print(f"[STRIP] Saved {n}-frame strip -> {out_png} ({w*n}x{h})")


def render_mp4(seq_name: str, out_mp4: Path, save_blend: Path | None = None):
    """Render full 210-frame 1280x720 30fps H.264 MP4 animation."""
    s = bpy.context.scene
    if save_blend is not None:
        bpy.ops.wm.save_as_mainfile(filepath=str(save_blend))
        print(f"[BLEND] Saved -> {save_blend}")

    s.render.image_settings.media_type = "VIDEO"
    s.render.ffmpeg.format = "MPEG4"
    s.render.ffmpeg.codec = "H264"
    s.render.ffmpeg.constant_rate_factor = "HIGH"
    s.render.ffmpeg.ffmpeg_preset = "GOOD"
    s.render.ffmpeg.gopsize = 15
    s.render.filepath = str(out_mp4)

    t0 = time.time()
    bpy.ops.render.render(animation=True)
    dt = time.time() - t0
    sz_mb = out_mp4.stat().st_size / (1024 * 1024) if out_mp4.exists() else 0.0
    print(f"[MP4] Rendered {seq_name} -> {out_mp4} ({sz_mb:.2f} MB in {dt:.1f}s, {dt / (s.frame_end - s.frame_start + 1):.2f}s/f)")


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["check", "f2g", "g2b", "f2b", "all"], default="check")
    parser.add_argument("--samples", type=int, default=32)
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    seq_labels = {
        "f2g": "YF29_M30_Transform_F_to_G",
        "g2b": "YF29_M30_Transform_G_to_B",
        "f2b": "YF29_M30_Transform_F_to_B",
    }

    if args.mode == "check":
        for seq in ("f2g", "g2b", "f2b"):
            kf = build_sequence_scene(seq, res_x=1280, res_y=720, samples=24)
            render_contact_strip(seq, kf, OUT_DIR / f"{seq_labels[seq]}_strip.png")
        return 0

    targets = ["f2g", "g2b", "f2b"] if args.mode == "all" else [args.mode]
    for seq in targets:
        kf = build_sequence_scene(seq, res_x=1280, res_y=720, samples=args.samples)
        render_contact_strip(seq, kf, OUT_DIR / f"{seq_labels[seq]}_strip.png")
        render_mp4(
            seq,
            OUT_DIR / f"{seq_labels[seq]}.mp4",
            save_blend=OUT_DIR / f"{seq_labels[seq]}.blend",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
