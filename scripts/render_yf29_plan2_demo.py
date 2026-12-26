"""Plan 2 (方案2) Seamless Model-Swap Transformation Demo:
  In-Game AC8 SK_PP0026_su47 (+ Stowed SWP2 + GearOff)
    -> [1-frame seamless swap] ->
  gg_290 + we_290 (F -> G -> B -> F continuous transformation on ONE rig!)
    -> [1-frame seamless swap back] ->
  In-Game AC8 SK_PP0026_su47

Outputs:
  - Animated GIF (640x360 @ 20 fps, looping, palette-optimized)
  - High-res MP4 (1280x720 @ 30 fps, H.264)
  - Swap A/B comparison PNG (exact frame before vs exact frame after Plan 2 swap)

Usage:
  blender -b --factory-startup -P scripts/render_yf29_plan2_demo.py -- --mode align
  blender -b --factory-startup -P scripts/render_yf29_plan2_demo.py -- --mode render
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_yf29_m30_transform as tr

REPO_ROOT = Path(__file__).resolve().parent.parent
STAGEB_DIR = REPO_ROOT / "art_source" / "stageB_m30_model"
IN_GAME_BLEND = STAGEB_DIR / "YF29_M30_Rigged.blend"
STOWED_SWP2_FBX = STAGEB_DIR / "SM_PP0026_su47_SWP2_Stowed.fbx"
GEAR_OFF_FBX = STAGEB_DIR / "SM_PP0026_su47_GearOff.fbx"
OUT_DIR = STAGEB_DIR / "transform_test"


def world_bbox(objs: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    xs, ys, zs = [], [], []
    for ob in objs:
        if ob.type != "MESH":
            continue
        mw = ob.matrix_world
        for c in ob.bound_box:
            p = mw @ Vector(c)
            xs.append(p.x)
            ys.append(p.y)
            zs.append(p.z)
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def upgrade_ac8_mesh_materials(objs: list[bpy.types.Object]) -> None:
    """Replace Blender preview materials on SK_PP0026_su47 / Stowed SWP2 / GearOff with exact v3.28 4K PBR shaders."""
    slot_map = {
        "MI_YF29_M30_Body": tr.build_v328_material("body1-fx", "gb290_00.dds", "ac8"),
        "MI_YF29_M30_BodyStatic": tr.build_v328_material("body1-fx", "gb290_00.dds", "ac8"),
        "MI_YF29_M30_BodyLight": tr.build_v328_material("body2_light-fx", "gb290_00.dds", "ac8"),
        "MI_YF29_M30_CanopyInner": tr.build_v328_material("cgfxShader9-fx", "mb290_09.dds", "ac8"),
        "MI_YF29_M30_Canopy": tr.build_v328_material("canopy-fx", "mb290_02.dds", "ac8"),
        "MI_YF29_M30_NoseLight": tr.build_v328_material("nose_light-fx", "mb290_08.dds", "ac8"),
        "MI_YF29_M30_we290_cgfxShader1": tr.build_v328_material("we_290", "we_290.dds", "we290"),
        "MI_YF29_M30_we290_cgfxShader2": tr.build_v328_material("we_290", "we_290.dds", "we290"),
    }
    for ob in objs:
        if ob.type != "MESH":
            continue
        for i, slot in enumerate(ob.material_slots):
            if slot.material is None:
                continue
            base_name = slot.material.name.split(".")[0]
            if base_name in slot_map:
                ob.data.materials[i] = slot_map[base_name]
            else:
                ob.data.materials[i] = slot_map["MI_YF29_M30_Body"]


def read_mdl_no_decals(mdl_name: str, csv_rows: list[list[str]]) -> tuple[list[bpy.types.Object], list[bpy.types.Object]]:
    """Load M30 mdl skipping PS3 alpha decal quads so appearance matches AC8 UE5 SK_PP0026_su47 1:1."""
    mdl_path = (tr.MS_DIR if not mdl_name.startswith("we") else tr.WEP_DIR) / f"{mdl_name}.mdl"
    x = mdl_path.read_bytes()
    t = x.index(b" XET")
    textures = [x[k : k + 260].split(b"\x00")[0].decode() for k in range(t + 16, t + 16 + tr.u(x, t + 4), 260)]

    mats: list[bpy.types.Material] = []
    mat_is_decal: list[bool] = []
    i = 60
    for _ in range(tr.u(x, 40)):
        raw_mname = x[i : i + 64].split(b"\x00")[0].decode(errors="replace")
        tex_idx = tr.u(x, i + 424)
        tex_name = textures[tex_idx] if tex_idx < len(textures) else ""
        is_dec = ("decal" in raw_mname.lower()) or any(tex_name.lower().startswith(f"mb290_0{d}") for d in "34567")
        mat_is_decal.append(is_dec)
        mats.append(tr.build_v328_material(raw_mname, tex_name, mdl_name))
        i += 16 + tr.u(x, i - 12)

    a = x.index(b"HMTA")
    binds = {tr.unpack(x, a + 36 + 32 * j, "H")[0]: tr.unpack(x, a + 38 + 32 * j, "HH") for j in range(tr.u(x, a + 8))}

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
    cnt = tr.u(x, i + 8)
    i += 16
    for j in range(cnt):
        m_idx, b_idx = binds[j]
        part_name = x[i + 16 : i + 48].split(b"\x00")[0].decode(errors="replace")
        p = i + 96
        for _ in range(tr.u(x, i + 8)):
            h = p + 16
            nf = tr.unpack(x, h + 10, "H")[0]
            f_off = h + tr.unpack(x, h + 18, "H")[0]
            v_off = h + tr.unpack(x, h + 26, "H")[0]
            if not mat_is_decal[m_idx]:
                indices = tr.unpack(x, f_off, f"{nf}H")
                nv = 1 + max(indices)
                verts = [tr.unpack(x, v_off + l * 28, "3f") for l in range(nv)]
                uv = [tr.unpack(x, v_off + l * 28 + 24, "2e") for l in range(nv)]
                faces = [indices[l : l + 3] for l in range(0, nf - 2, 3)]

                mesh = bpy.data.meshes.new(f"{mdl_name}_{part_name}")
                mesh.from_pydata(verts, [], faces)
                mesh.update()
                normals = []
                for l in range(nv):
                    bits = tr.u(x, v_off + l * 28 + 12)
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
            p += 16 + tr.u(x, p + 4)
        i += 16 + tr.u(x, i + 4)

    return nodes, meshes


def build_plan2_scene(res_x: int = 640, res_y: int = 360, samples: int = 28):
    """Build Plan 2 scene in AC8 centimeter coordinates:
    - AC8 in-game SK_PP0026_su47 + SM_PP0026_su47_SWP2_Stowed + SM_PP0026_su47_GearOff
    - Aligned gg_290 + we_290 rig (matched 1:1 to SK_PP0026_su47 in Fighter pose!)
    """
    # 1. Start from actual in-game YF29_M30_Rigged.blend so we load the EXACT AC8 mesh!
    bpy.ops.wm.open_mainfile(filepath=str(IN_GAME_BLEND))
    s = bpy.context.scene

    # Remove deployed SWP2 turret/boom, old lights/cameras
    for o in list(bpy.data.objects):
        if o.name in ("SM_PP0026_su47_SWP2", "SM_PP0026_su47_SWP2_Boom") or o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)

    ac8_sk = bpy.data.objects["SK_PP0026_su47"]
    ac8_arm = bpy.data.objects["Armature"]

    # Import actual stowed dorsal cannon + closed nose gear doors (exact in-game Fighter cruise state!)
    ac8_meshes = [ac8_sk]
    for fbx_p in (STOWED_SWP2_FBX, GEAR_OFF_FBX):
        if fbx_p.exists():
            before = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=str(fbx_p))
            for o in bpy.data.objects:
                if o not in before and o.type == "MESH":
                    ac8_meshes.append(o)

    # Upgrade all AC8 Fighter meshes to identical v3.28 4K PBR Cycles shaders
    upgrade_ac8_mesh_materials(ac8_meshes)
    bpy.context.view_layer.update()
    ac8_mn, ac8_mx = world_bbox(ac8_meshes)
    ac8_size = ac8_mx - ac8_mn
    ac8_center = (ac8_mn + ac8_mx) * 0.5
    print(f"[AC8-F] bbox min={tuple(round(v,1) for v in ac8_mn)} max={tuple(round(v,1) for v in ac8_mx)} size={tuple(round(v,1) for v in ac8_size)} cm")

    # 2. Load gg_290 (no PS3 decal quads -> matches AC8 SK_PP0026_su47!) + we_290
    csv_rows = list(csv.reader(tr.CSV_PATH.open(encoding="utf-8-sig")))[1:]
    gg_nodes, gg_meshes = read_mdl_no_decals("gg_290", csv_rows)
    we_nodes, we_meshes = read_mdl_no_decals("we_290", csv_rows)
    gg_buki = next(n for n in gg_nodes if n.name.endswith("_r_buki_fix"))
    c_we = we_nodes[0].constraints.new("COPY_TRANSFORMS")
    c_we.target = gg_buki

    anm_47 = tr.read_anm(gg_nodes, "mg290_47.anm")  # G(0) -> F(24)
    anm_48 = tr.apply_g2b_seam_fix(tr.read_anm(gg_nodes, "mg290_48.anm"))  # G(0) -> B(20)
    anm_49 = tr.read_anm(gg_nodes, "mg290_49.anm")  # F(0) -> B(20)

    # Create a parent alignment pivot for gg_290 so child animation keyframes stay in native M30 space!
    gg_align = bpy.data.objects.new("GG290_AlignPivot", None)
    s.collection.objects.link(gg_align)
    gg_align.rotation_mode = "QUATERNION"
    gg_nodes[0].parent = gg_align

    # Apply Fighter pose (anm_47[-1]) to measure exact alignment to AC8 SK_PP0026_su47 (+X nose forward, Z up)
    def set_raw_pose(pose):
        for o, (pos, q) in zip(gg_nodes, pose):
            o.location = pos
            o.rotation_quaternion = q
        gg_nodes[0].rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
        bpy.context.view_layer.update()

    # In M30 Z-up, nose points to -Y -> rotate +90 deg around Z so nose points to +X (matching AC8!)
    gg_align.rotation_quaternion = Quaternion((0, 0, 1), math.pi / 2)
    set_raw_pose(anm_47[-1])

    # Check direction of nose (henkei3) vs tail (l_asi)
    nose_node = next(n for n in gg_nodes if n.name.endswith("_henkei3"))
    tail_node = next(n for n in gg_nodes if n.name.endswith("_l_asi"))
    fwd = nose_node.matrix_world.translation - tail_node.matrix_world.translation
    if fwd.x < 0:
        gg_align.rotation_quaternion = Quaternion((0, 0, 1), -math.pi / 2)
        bpy.context.view_layer.update()

    # Exclude we_290 when measuring exact airframe wingspan & nose/fuselage alignment!
    raw_mn, raw_mx = world_bbox(gg_meshes)
    raw_size = raw_mx - raw_mn
    # Match exact rigid wingspan (gf_290 Y=27.9293 vs gg_290 Y=27.9331 -> 0.01% exact 1:1 scale!)
    scale_factor = ac8_size.y / raw_size.y
    gg_align.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    # Align X nose tip, Y centerline (0), and Z top-of-canopy/fuselage to AC8 SK_PP0026_su47
    sc_mn, sc_mx = world_bbox(gg_meshes)
    sc_center = (sc_mn + sc_mx) * 0.5
    # Align Z by matching top of dorsal/vertical fins (mx.z) where both models are rigid!
    align_loc_47 = Vector((ac8_mx.x - sc_mx.x, ac8_center.y - sc_center.y, ac8_mx.z - sc_mx.z))
    gg_align.location = align_loc_47
    bpy.context.view_layer.update()

    fin_mn, fin_mx = world_bbox(gg_meshes)
    fin_size = fin_mx - fin_mn
    print(f"[GG290-F47] scale={scale_factor:.4f}, min={tuple(round(v,1) for v in fin_mn)} max={tuple(round(v,1) for v in fin_mx)} size={tuple(round(v,1) for v in fin_size)} cm")
    print(f"[ALIGN-ERR F47] dMin={tuple(round(a-b,1) for a,b in zip(fin_mn, ac8_mn))} dMax={tuple(round(a-b,1) for a,b in zip(fin_mx, ac8_mx))} cm")

    # 3. Studio Cycles OPTIX setup scaled to AC8 centimeters (aircraft length ~1950 cm!)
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
    s.cycles.adaptive_threshold = 0.03
    s.cycles.max_bounces = 4
    s.cycles.diffuse_bounces = 2
    s.cycles.glossy_bounces = 3
    s.cycles.transmission_bounces = 4
    s.cycles.transparent_max_bounces = 6
    s.cycles.sample_clamp_indirect = 2.0
    s.cycles.use_denoising = True
    if use_gpu:
        s.cycles.denoiser = "OPTIX"
    s.render.use_persistent_data = True

    s.render.resolution_x = res_x
    s.render.resolution_y = res_y
    s.render.resolution_percentage = 100
    s.render.fps = 20
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"

    # Studio blue radial backdrop
    s.world = bpy.data.worlds.new("YF29_Plan2_Studio")
    nt = s.world.node_tree
    wn = nt.nodes
    wire = nt.links.new
    ambient = wn.get("Background")
    ambient.inputs[0].default_value = (0.58, 0.70, 0.92, 1.0)
    ambient.inputs[1].default_value = 0.78
    win = wn.new("ShaderNodeTexCoord")
    dist_n = wn.new("ShaderNodeVectorMath")
    dist_n.operation = "DISTANCE"
    wire(win.outputs["Window"], dist_n.inputs[0])
    dist_n.inputs[1].default_value = (0.50, 0.50, 0.0)
    ramp = wn.new("ShaderNodeValToRGB")
    wire(dist_n.outputs["Value"], ramp.inputs[0])
    ramp.color_ramp.elements[0].color = (0.11, 0.17, 0.26, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.012, 0.022, 0.045, 1.0)
    bg = wn.new("ShaderNodeBackground")
    wire(ramp.outputs[0], bg.inputs[0])
    mix = wn.new("ShaderNodeMixShader")
    wire(wn.new("ShaderNodeLightPath").outputs[0], mix.inputs[0])
    wire(ambient.outputs[0], mix.inputs[1])
    wire(bg.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], wn.get("World Output").inputs[0])

    # Lights scaled for ~2000 cm aircraft (energy scales with distance^2!)
    def add_light(name: str, loc: Vector, energy: float, size: float, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.shape = "DISK"
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        s.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (ac8_center - loc).to_track_quat("-Z", "Y").to_euler()

    add_light("Key", ac8_center + Vector((1800, -1600, 2200)), 1.4e8, 1200, (1.0, 0.95, 0.88))
    add_light("Fill", ac8_center + Vector((-1600, 1800, 1200)), 7.5e7, 1400, (0.76, 0.88, 1.0))
    add_light("Rim", ac8_center + Vector((-2000, -600, 1600)), 1.3e8, 1000, (0.74, 0.88, 1.0))
    add_light("Bounce", ac8_center + Vector((0, 0, -1800)), 3.2e7, 1600, (0.82, 0.90, 1.0))

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.type = "PERSP"
    cam.data.lens = 45.0
    cam.data.clip_start = 10.0
    cam.data.clip_end = 50000.0

    # 4. Build full Plan 2 timeline (140 frames @ 20 fps = 7.0 seconds seamless loop!):
    #   Frames   1..16  : AC8 SK_PP0026_su47 (In-Game F-Mode cruise)
    #   Frame   17      : 1-FRAME PLAN 2 SWAP (AC8 F OFF -> gg_290 F ON)
    #   Frames  17..41  : F -> G transform (25 poses, 1.25s)
    #   Frames  42..56  : G-Mode hold (0.75s)
    #   Frames  57..77  : G -> B transform (21 poses, 1.05s, SAME gg_290 rig!)
    #   Frames  78..98  : B-Mode hold (1.05s, SAME gg_290 rig!)
    #   Frames  99..119 : B -> F reverse transform (21 poses of mg290_49 reversed, 1.05s)
    #   Frame  120      : 1-FRAME PLAN 2 SWAP BACK (gg_290 F OFF -> AC8 F ON)
    #   Frames 120..140 : AC8 SK_PP0026_su47 cruise lock-in (seamless loop back to frame 1!)
    swap_in = 17
    swap_out = 120
    s.frame_start = 1
    s.frame_end = 140

    f2g = list(reversed(anm_47))  # 25 frames: F -> G
    g2b = anm_48                  # 21 frames: G -> B
    b2f = list(reversed(anm_49))  # 21 frames: B -> F

    gg_takes = [(1, f2g[0]), (swap_in, f2g[0])]
    for i, p in enumerate(f2g[1:], start=1):
        gg_takes.append((swap_in + i, p))  # ends at frame 41
    gg_takes.append((56, f2g[-1]))
    for i, p in enumerate(g2b):
        gg_takes.append((57 + i, p))       # frames 57..77
    gg_takes.append((98, g2b[-1]))
    # Reverse B -> F using mg290_49 reversed (frames 99..115), then lock smoothly into exact level F47 pose at frame 119!
    for i, p in enumerate(b2f[:-3]):
        gg_takes.append((99 + i, p))       # frames 99..116
    gg_takes.append((119, f2g[0]))         # exact level Fighter pose matching AC8 SK_PP0026_su47!
    gg_takes.append((140, f2g[0]))
    tr.keyframe_batch(gg_nodes, gg_takes, root_z_up=True)

    # Constant 1:1 AC8 alignment pivot throughout the entire sequence (zero root drift!)
    gg_align.location = align_loc_47

    # Exact 1-frame Plan 2 visibility swap (zero overlap, zero gap!)
    tr.set_batch_visibility(ac8_meshes, [(1, False), (swap_in - 1, False), (swap_in, True), (swap_out - 1, True), (swap_out, False)])
    tr.set_batch_visibility(gg_meshes + we_meshes, [(1, True), (swap_in - 1, True), (swap_in, False), (swap_out - 1, False), (swap_out, True)])

    # Continuous single-take camera smoothly arcing around the aircraft (looping back to start angle at frame 140!)
    # Note: In AC8 coords, +X is nose forward, -Y is starboard (right), +Z is up.
    # So front-right 3/4 view is azimuth around +40 deg from +X toward -Y!
    all_meshes = ac8_meshes + gg_meshes + we_meshes

    def cam_dir_ac8(az_deg: float, el_deg: float) -> Vector:
        # az=0 -> dead-front (+X), az=+45 -> front-starboard (+X, -Y), az=-45 -> front-port (+X, +Y)
        az = math.radians(az_deg)
        el = math.radians(el_deg)
        return Vector((math.cos(az) * math.cos(el), -math.sin(az) * math.cos(el), math.sin(el))).normalized()

    def az_el_loop(f: int) -> tuple[float, float]:
        # Smooth periodic camera orbit (starts and ends at exact same angle az=+40, el=+15 for seamless GIF loop!)
        u = (f - 1) / 140.0
        az = 40.0 - 26.0 * math.sin(u * math.pi)
        el = 15.0 - 5.0 * math.sin(u * math.pi)
        return az, el

    # Auto-compute smooth, zero-clipping camera track in AC8 cm coordinates
    lens = cam.data.lens
    sw = cam.data.sensor_width
    sh = sw * (res_y / res_x)
    tan_hx = (sw * 0.5) / lens
    tan_hy = (sh * 0.5) / lens
    avail = 1.0 - 2.0 * 0.085

    centers: list[Vector] = []
    req_dists: list[float] = []
    dirs: list[Vector] = []
    for f in range(1, 141):
        s.frame_set(f)
        bpy.context.view_layer.update()
        az_deg, el_deg = az_el_loop(f)
        dr = cam_dir_ac8(az_deg, el_deg)
        dirs.append(dr)

        pts = []
        for ob in all_meshes:
            if ob.hide_render:
                continue
            mw = ob.matrix_world
            for c in ob.bound_box:
                pts.append(mw @ Vector(c))
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        zs = [p.z for p in pts]
        c = Vector(((min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5, (min(zs) + max(zs)) * 0.5))
        centers.append(c)

        fwd = -dr
        right = fwd.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(fwd).normalized()
        d_need = 2200.0
        for p in pts:
            rel = p - c
            zc = rel.dot(fwd)
            xc = abs(rel.dot(right))
            yc = abs(rel.dot(up))
            dx = xc / (avail * tan_hx) - zc
            dy = yc / (avail * tan_hy) - zc
            d_need = max(d_need, dx, dy)
        req_dists.append(d_need)

    # Periodic smoothing so frame 1 and frame 140 connect seamlessly!
    n = len(centers)
    smooth_centers = []
    smooth_dists = []
    max_d = max(req_dists)
    for i in range(n):
        c_sum = Vector((0, 0, 0))
        d_loc = 0.0
        for k in range(-9, 10):
            idx = (i + k) % n
            c_sum += centers[idx]
            if req_dists[idx] > d_loc:
                d_loc = req_dists[idx]
        smooth_centers.append(c_sum / 19.0)
        smooth_dists.append(0.45 * max_d + 0.55 * d_loc + 60.0)

    cam.rotation_mode = "QUATERNION"
    prev_q = None
    for i, f in enumerate(range(1, 141)):
        dr = dirs[i]
        cam.location = smooth_centers[i] + dr * smooth_dists[i]
        q = (-dr).to_track_quat("-Z", "Y")
        if prev_q is not None and q.dot(prev_q) < 0:
            q.negate()
        prev_q = q
        cam.rotation_quaternion = q
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # Verify screen bounds
    min_u, max_u, min_v, max_v = 1.0, 0.0, 1.0, 0.0
    for f in range(1, 141, 4):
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
    print(f"[PLAN2-FRAME-CHECK] U=[{min_u:.3f},{max_u:.3f}] V=[{min_v:.3f},{max_v:.3f}] max_dist={max(smooth_dists):.0f} cm")
    return ac8_meshes, gg_meshes + we_meshes, swap_in, swap_out


# ---------------- Pure-Python + NumPy High-Quality GIF89a Encoder ----------------

def build_median_cut_palette(sample_rgb: np.ndarray, num_colors: int = 256) -> np.ndarray:
    """Build an optimal 256-color RGB uint8 palette using median cut on sampled pixels."""
    boxes = [sample_rgb]
    while len(boxes) < num_colors:
        # Pick box with largest range * sqrt(count)
        best_i = -1
        best_score = -1.0
        best_ch = 0
        for idx, b in enumerate(boxes):
            if len(b) < 2:
                continue
            rng = b.max(axis=0).astype(np.int32) - b.min(axis=0).astype(np.int32)
            ch = int(np.argmax(rng))
            score = float(rng[ch]) * math.sqrt(len(b))
            if score > best_score:
                best_score = score
                best_i = idx
                best_ch = ch
        if best_i < 0 or best_score <= 0:
            break
        box = boxes.pop(best_i)
        order = np.argsort(box[:, best_ch], kind="mergesort")
        mid = len(order) // 2
        boxes.append(box[order[:mid]])
        boxes.append(box[order[mid:]])

    pal = np.zeros((num_colors, 3), dtype=np.uint8)
    for i, b in enumerate(boxes[:num_colors]):
        pal[i] = np.clip(np.round(b.mean(axis=0)), 0, 255).astype(np.uint8)
    return pal


def build_rgb_lut_555(palette: np.ndarray) -> np.ndarray:
    """Precompute a 32x32x32 nearest-palette-index LUT for instant vectorized quantization."""
    pal_f = palette.astype(np.float32)
    # 32 levels spanning 0..255
    grid_vals = np.linspace(0.0, 255.0, 32, dtype=np.float32)
    rr, gg, bb = np.meshgrid(grid_vals, grid_vals, grid_vals, indexing="ij")
    pts = np.stack([rr.ravel(), gg.ravel(), bb.ravel()], axis=1)  # (32768, 3)
    # Chunked L2 distance (weighted slightly for human luminance perception)
    w = np.array([0.30, 0.59, 0.11], dtype=np.float32)
    pal_w = pal_f * np.sqrt(w)
    pts_w = pts * np.sqrt(w)
    lut = np.empty(len(pts), dtype=np.uint8)
    pal_norm2 = np.sum(pal_w * pal_w, axis=1)[None, :]
    chunk = 2048
    for start in range(0, len(pts), chunk):
        p = pts_w[start : start + chunk]
        d2 = np.sum(p * p, axis=1, keepdims=True) + pal_norm2 - 2.0 * (p @ pal_w.T)
        lut[start : start + chunk] = np.argmin(d2, axis=1).astype(np.uint8)
    return lut.reshape((32, 32, 32))


def lzw_encode_gif(indices: np.ndarray, min_code_size: int = 8) -> bytes:
    """Fast GIF LZW encoder producing sub-blocked byte stream."""
    clear_code = 1 << min_code_size
    eoi_code = clear_code + 1
    data = indices.tobytes()

    out = bytearray()
    bit_buf = 0
    bit_cnt = 0

    def emit(code: int, code_size: int):
        nonlocal bit_buf, bit_cnt
        bit_buf |= code << bit_cnt
        bit_cnt += code_size
        while bit_cnt >= 8:
            out.append(bit_buf & 0xFF)
            bit_buf >>= 8
            bit_cnt -= 8

    code_size = min_code_size + 1
    next_code = eoi_code + 1
    table: dict[int, int] = {}
    emit(clear_code, code_size)

    prefix = data[0]
    for sym in data[1:]:
        key = (prefix << 8) | sym
        found = table.get(key)
        if found is not None:
            prefix = found
        else:
            emit(prefix, code_size)
            if next_code < 4096:
                table[key] = next_code
                next_code += 1
                if next_code > (1 << code_size) and code_size < 12:
                    code_size += 1
            else:
                emit(clear_code, code_size)
                table.clear()
                code_size = min_code_size + 1
                next_code = eoi_code + 1
            prefix = sym

    emit(prefix, code_size)
    emit(eoi_code, code_size)
    if bit_cnt > 0:
        out.append(bit_buf & 0xFF)

    # Pack into GIF sub-blocks (max 255 bytes each) + 0x00 terminator
    blocked = bytearray()
    blocked.append(min_code_size)
    mv = memoryview(out)
    for pos in range(0, len(out), 255):
        chunk = mv[pos : pos + 255]
        blocked.append(len(chunk))
        blocked.extend(chunk)
    blocked.append(0)
    return bytes(blocked)


def write_animated_gif(frames_rgb: list[np.ndarray], out_gif: Path, delay_cs: int = 5):
    """Write looping animated GIF89a with optimal global 256-color palette + Bayer dithering + bounding-box delta frames."""
    t0 = time.time()
    h, w, _ = frames_rgb[0].shape
    # Sample ~150k pixels uniformly across frames for optimal global palette
    step_f = max(1, len(frames_rgb) // 24)
    samples = [fr[::2, ::2, :].reshape(-1, 3) for fr in frames_rgb[::step_f]]
    sample_all = np.concatenate(samples, axis=0)
    if len(sample_all) > 120000:
        idx = np.linspace(0, len(sample_all) - 1, 120000, dtype=np.int32)
        sample_all = sample_all[idx]

    # Reserve index 255 for transparency on delta frames!
    palette_255 = build_median_cut_palette(sample_all, num_colors=255)
    palette = np.vstack([palette_255, np.array([[0, 0, 0]], dtype=np.uint8)])
    lut = build_rgb_lut_555(palette_255)
    trans_idx = 255

    # Subtle 4x4 ordered Bayer dither matrix (amplitude +-3.5 out of 255 -> smooth gradients, zero banding)
    bayer4 = (
        np.array(
            [
                [0, 8, 2, 10],
                [12, 4, 14, 6],
                [3, 11, 1, 9],
                [15, 7, 13, 5],
            ],
            dtype=np.float32,
        )
        / 16.0
        - 0.5
    ) * 7.0
    bayer_full = np.tile(bayer4, (h // 4 + 1, w // 4 + 1))[:h, :w, None]

    buf = bytearray()
    # Header + Logical Screen Descriptor (Global Color Table, 256 colors)
    buf.extend(b"GIF89a")
    buf.extend(struct.pack("<HHBBB", w, h, 0xF7, 0, 0))
    buf.extend(palette.tobytes())
    # NETSCAPE2.0 Infinite Loop Extension
    buf.extend(b"\x21\xFF\x0BNETSCAPE2.0\x03\x01\x00\x00\x00")

    prev_idx = None
    for fi, rgb in enumerate(frames_rgb):
        dith = np.clip(rgb.astype(np.float32) + bayer_full, 0.0, 255.0)
        q = np.clip(np.round(dith * (31.0 / 255.0)).astype(np.int32), 0, 31)
        idx_map = lut[q[:, :, 0], q[:, :, 1], q[:, :, 2]]

        if prev_idx is None:
            left, top, fw, fh = 0, 0, w, h
            sub = idx_map
            use_trans = False
        else:
            diff = idx_map != prev_idx
            ys, xs = np.where(diff)
            if len(xs) == 0:
                left, top, fw, fh = 0, 0, 1, 1
                sub = np.array([[trans_idx]], dtype=np.uint8)
                use_trans = True
            else:
                top, bot = int(ys.min()), int(ys.max())
                left, right = int(xs.min()), int(xs.max())
                fw, fh = right - left + 1, bot - top + 1
                sub = idx_map[top : bot + 1, left : right + 1].copy()
                same = ~diff[top : bot + 1, left : right + 1]
                sub[same] = trans_idx
                use_trans = True
        prev_idx = idx_map

        # Graphic Control Extension (disposal=1 keep previous, optional transparent index 255)
        gce_flags = 0x05 if use_trans else 0x04
        buf.extend(struct.pack("<BBBBHBB", 0x21, 0xF9, 4, gce_flags, delay_cs, trans_idx if use_trans else 0, 0))
        # Image Descriptor
        buf.extend(struct.pack("<BHHHHB", 0x2C, left, top, fw, fh, 0x00))
        buf.extend(lzw_encode_gif(sub, min_code_size=8))

    buf.append(0x3B)  # GIF Trailer
    out_gif.write_bytes(bytes(buf))
    print(f"[GIF] Wrote {out_gif} ({len(frames_rgb)} frames, {w}x{h}, {out_gif.stat().st_size / (1024*1024):.2f} MB in {time.time()-t0:.1f}s)")


def render_swap_ab_sheet(swap_in: int, swap_out: int, out_png: Path):
    """Render 2x2 comparison: Frame 16 (AC8 F) vs Frame 17 (gg_290 F), Frame 119 (gg_290 F) vs Frame 120 (AC8 F)."""
    s = bpy.context.scene
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    frames = [swap_in - 1, swap_in, swap_out - 1, swap_out]
    tmps = []
    for idx, f in enumerate(frames):
        s.frame_set(f)
        p = OUT_DIR / f"_plan2_ab_{idx}.png"
        s.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tmps.append(p)

    imgs = [bpy.data.images.load(str(p)) for p in tmps]
    w, h = imgs[0].size
    grid = bpy.data.images.new("SwapAB", width=w * 2, height=h * 2, alpha=False)
    arr = np.zeros((h * 2, w * 2, 4), dtype=np.float32)
    for idx, (r, c) in enumerate([(1, 0), (1, 1), (0, 0), (0, 1)]):
        px = np.array(imgs[idx].pixels[:], dtype=np.float32).reshape((h, w, 4))
        arr[r * h : (r + 1) * h, c * w : (c + 1) * w, :] = px
    arr[h - 1 : h + 1, :, :3] = 0.35
    arr[:, w - 1 : w + 1, :3] = 0.35
    grid.pixels.foreach_set(arr.ravel())
    grid.filepath_raw = str(out_png)
    grid.file_format = "PNG"
    grid.save()
    for p in tmps:
        p.unlink(missing_ok=True)
    print(f"[SWAP-AB] Saved 2x2 swap comparison -> {out_png}")


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["align", "render"], default="align")
    parser.add_argument("--samples", type=int, default=28)
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _, _, swap_in, swap_out = build_plan2_scene(res_x=768, res_y=432, samples=args.samples)

    if args.mode == "align":
        render_swap_ab_sheet(swap_in, swap_out, OUT_DIR / "YF29_Plan2_SwapAB_check.png")
        return 0

    # Save swap A/B proof sheet first
    render_swap_ab_sheet(swap_in, swap_out, OUT_DIR / "YF29_Plan2_SwapAB_check.png")

    # Render all 140 PNG frames at 640x360 @ 20fps and assemble animated GIF!
    s = bpy.context.scene
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"

    frame_dir = OUT_DIR / "_plan2_frames"
    frame_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    frames_rgb: list[np.ndarray] = []
    for f in range(s.frame_start, s.frame_end + 1):
        s.frame_set(f)
        p = frame_dir / f"f_{f:04d}.png"
        s.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(str(p), check_existing=False)
        w, h = im.size
        px = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
        bpy.data.images.remove(im)
        # Flip vertically (Blender images are bottom-up) and convert to uint8 RGB
        rgb = np.clip(np.round(px[::-1, :, :3] * 255.0), 0, 255).astype(np.uint8)
        frames_rgb.append(rgb)

    print(f"[PLAN2] Rendered {len(frames_rgb)} frames in {time.time()-t0:.1f}s ({(time.time()-t0)/len(frames_rgb):.2f}s/f)")
    out_gif = OUT_DIR / "YF29_Plan2_Seamless_Transform.gif"
    write_animated_gif(frames_rgb, out_gif, delay_cs=5)

    # Also render matching MP4 from the same scene
    s.render.image_settings.media_type = "VIDEO"
    s.render.ffmpeg.format = "MPEG4"
    s.render.ffmpeg.codec = "H264"
    s.render.ffmpeg.constant_rate_factor = "HIGH"
    s.render.ffmpeg.ffmpeg_preset = "GOOD"
    s.render.filepath = str(OUT_DIR / "YF29_Plan2_Seamless_Transform.mp4")
    bpy.ops.render.render(animation=True)

    # Clean up temp PNG frames
    for p in frame_dir.glob("*.png"):
        p.unlink(missing_ok=True)
    try:
        frame_dir.rmdir()
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
