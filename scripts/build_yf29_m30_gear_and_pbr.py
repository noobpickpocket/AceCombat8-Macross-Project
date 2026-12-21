"""Build unswizzled DXT5nm normal maps, real MRO map, and AC8-rigged SK_PP0026_su47_GearOn.fbx
from Macross 30 high-res gf_290.mdl landing gear nodes.

Usage:
  blender -b --factory-startup -P scripts/build_yf29_m30_gear_and_pbr.py
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_yf29_m30_aircraft as m30

REPO_ROOT = Path(__file__).resolve().parent.parent
RES_290_PNG = REPO_ROOT / "YF29_Resources" / "03_PNG" / "ms" / "290"
STAGEA_GEAR_BLEND = REPO_ROOT / "art_source" / "stageA_new_model" / "YF29_StageA_GearOn_Rigged.blend"
OUT_DIR = REPO_ROOT / "art_source" / "stageB_m30_model"
TEX_OUT_DIR = OUT_DIR / "textures"
OUT_GEAR_FBX = OUT_DIR / "SK_PP0026_su47_GearOn.fbx"
GROUND_Z_FRONT_CM = -280.80
GROUND_Z_REAR_CM = -232.18


def save_np_png(arr: np.ndarray, out_path: Path, is_data: bool = True) -> None:
    h, w, _ = arr.shape
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False)
    if is_data:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.clip(arr, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def unswizzle_dxt5nm(src_png: Path, dst_png: Path) -> None:
    """Convert PS3 DXT5nm (X=Alpha, Y=Green, R=B=1) into standard DirectX Tangent-Space RGB normal map."""
    im = bpy.data.images.load(str(src_png), check_existing=False)
    w, h = im.size
    px = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(im)

    nx = px[:, :, 3] * 2.0 - 1.0
    ny = px[:, :, 1] * 2.0 - 1.0
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.0, 1.0))

    out = np.empty((h, w, 4), dtype=np.float32)
    out[:, :, 0] = nx * 0.5 + 0.5
    out[:, :, 1] = ny * 0.5 + 0.5
    out[:, :, 2] = nz * 0.5 + 0.5
    out[:, :, 3] = 1.0
    save_np_png(out, dst_png, is_data=True)
    print(
        f"[PBR] Unswizzled DXT5nm {src_png.name} -> {dst_png.name} ({w}x{h}) "
        f"R_mean={out[:,:,0].mean():.3f} G_mean={out[:,:,1].mean():.3f} B_mean={out[:,:,2].mean():.3f}"
    )


def build_body_mro(albedo_png: Path, spec_png: Path, dst_png: Path) -> None:
    """Synthesize 1024x1024 MRO (R=Metallic, G=Roughness, B=AO) from Macross 30 gb291_s + gb290_00."""
    im_c = bpy.data.images.load(str(albedo_png), check_existing=False)
    im_s = bpy.data.images.load(str(spec_png), check_existing=False)
    w, h = im_c.size
    if tuple(im_s.size) != (w, h):
        im_s.scale(w, h)
    px_c = np.array(im_c.pixels[:], dtype=np.float32).reshape((h, w, 4))
    px_s = np.array(im_s.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(im_c)
    bpy.data.images.remove(im_s)

    spec = (px_s[:, :, 0] + px_s[:, :, 1] + px_s[:, :, 2]) / 3.0
    luma = 0.299 * px_c[:, :, 0] + 0.587 * px_c[:, :, 1] + 0.114 * px_c[:, :, 2]

    out = np.empty((h, w, 4), dtype=np.float32)
    out[:, :, 0] = np.clip(0.18 + spec * 0.45, 0.0, 0.85)   # Metallic
    out[:, :, 1] = np.clip(0.58 - spec * 0.36, 0.18, 0.72)  # Roughness
    out[:, :, 2] = np.clip(0.55 + luma * 0.45, 0.45, 1.0)   # AO
    out[:, :, 3] = 1.0
    save_np_png(out, dst_png, is_data=True)
    print(f"[PBR] Synthesized MRO -> {dst_png.name} ({w}x{h}) M={out[:,:,0].mean():.2f} R={out[:,:,1].mean():.2f} AO={out[:,:,2].mean():.2f}")


def build_gear_on_fbx() -> None:
    """Extract gf_290.mdl's 16 native landing gear parts and rig onto S_PP0026_su47_GearOn."""
    # First compute exact alignment transform from StageA SK_PP0026_su47
    bpy.ops.wm.open_mainfile(filepath=str(m30.STAGEA_BLEND))
    old_mesh = bpy.data.objects["SK_PP0026_su47"]
    ref_mn, ref_mx = m30.world_bbox([old_mesh])
    ref_size = ref_mx - ref_mn
    ref_center = (ref_mn + ref_mx) * 0.5

    # Open StageA GearOn blend to inherit the exact 46-bone S_PP0026_su47_GearOn Armature
    bpy.ops.wm.open_mainfile(filepath=str(STAGEA_GEAR_BLEND))
    gear_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    for o in list(bpy.data.objects):
        if o.type == "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    # Load gf_290.mdl and apply the EXACT same 0-deg alignment as build_yf29_m30_aircraft.py
    csv_rows = list(csv.reader((m30.RES_ROOT / "05_索引/模型节点与骨架.csv").open(encoding="utf-8-sig")))[1:]
    gf_nodes, gf_meshes = m30.read_mdl_objects(m30.RES_ROOT / "01_原始资源/data/ms/290/gf_290.mdl", csv_rows, "gf290")

    gf_root = gf_nodes[0]
    gf_root.rotation_mode = "QUATERNION"
    gf_root.rotation_quaternion = Quaternion((1, 0, 0), math.pi / 2)
    bpy.context.view_layer.update()

    flight_entries = [(ob, nname) for (ob, nname) in gf_meshes if nname not in m30.GEAR_NODES and nname not in m30.DORSAL_CANNON_NODES]
    gear_entries = [(ob, nname) for (ob, nname) in gf_meshes if nname in m30.GEAR_NODES]

    nose_ob = next((ob for (ob, nn) in flight_entries if nn == "nose_decal"), None)
    tail_ob = next((ob for (ob, nn) in flight_entries if nn == "l_asi"), None)
    fwd = nose_ob.matrix_world.translation - tail_ob.matrix_world.translation
    yaw_to_pos_x = round(-math.atan2(fwd.y, fwd.x) / (math.pi / 2.0)) * (math.pi / 2.0)
    gf_root.rotation_quaternion = Quaternion((0, 0, 1), yaw_to_pos_x) @ gf_root.rotation_quaternion
    bpy.context.view_layer.update()

    raw_mn, raw_mx = m30.world_bbox([ob for (ob, _) in flight_entries])
    scale_factor = ref_size.x / (raw_mx.x - raw_mn.x)
    gf_root.scale = (scale_factor, scale_factor, scale_factor)
    bpy.context.view_layer.update()

    scaled_mn, scaled_mx = m30.world_bbox([ob for (ob, _) in flight_entries])
    scaled_center = (scaled_mn + scaled_mx) * 0.5
    offset = Vector((ref_mx.x - scaled_mx.x, -scaled_center.y, ref_center.z - scaled_center.z))
    gf_root.location += offset
    bpy.context.view_layer.update()

    # Measure raw front vs rear tire bottoms and strut tops
    front_strut_names = {"f_gear_parts00", "f_gear_parts01", "f_gear_parts02", "f_gear_parts03", "f_gear_parts04", "f_gear_parts05"}
    front_wheel_names = {"f_shaft04", "f_tire"}
    rear_strut_names = {"l_r_gear", "r_r_gear"}
    rear_wheel_names = {"l_r_shaft", "l_r_tire", "r_r_shaft", "r_r_tire"}
    door_names = {"l_gear_cover", "r_gear_cover"}

    f_tire_mn, _ = m30.world_bbox([ob for (ob, nn) in gear_entries if nn == "f_tire"])
    r_tire_mn, _ = m30.world_bbox([ob for (ob, nn) in gear_entries if nn in ("l_r_tire", "r_r_tire")])
    _, f_top_mx = m30.world_bbox([ob for (ob, nn) in gear_entries if nn in front_strut_names])
    _, r_top_mx = m30.world_bbox([ob for (ob, nn) in gear_entries if nn in rear_strut_names])

    dz_front = GROUND_Z_FRONT_CM - f_tire_mn.z
    dz_rear = GROUND_Z_REAR_CM - r_tire_mn.z
    # Scale struts vertically from their fuselage top anchor so they stay flush in the bay while reaching the lowered wheels
    f_strut_scale = (f_top_mx.z - GROUND_Z_FRONT_CM) / max(1.0, (f_top_mx.z - f_tire_mn.z))
    r_strut_scale = (r_top_mx.z - GROUND_Z_REAR_CM) / max(1.0, (r_top_mx.z - r_tire_mn.z))
    print(
        f"[GEAR] Front tire Z={f_tire_mn.z:.1f} -> {GROUND_Z_FRONT_CM} (dz={dz_front:+.1f}, strut_scale={f_strut_scale:.3f}); "
        f"Rear tire Z={r_tire_mn.z:.1f} -> {GROUND_Z_REAR_CM} (dz={dz_rear:+.1f}, strut_scale={r_strut_scale:.3f}); doors dz=0"
    )

    # Bake world transforms for gear parts: doors stay flush (dz=0), wheels translate cleanly (un-squashed), struts stretch from top anchor
    gear_objs = []
    for ob, nn in gear_entries:
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
        ob.data.transform(mw)
        if nn in door_names:
            pass  # 100% flush with nose bay!
        elif nn in front_wheel_names:
            ob.data.transform(Matrix.Translation((0.0, 0.0, dz_front)))
        elif nn in rear_wheel_names:
            ob.data.transform(Matrix.Translation((0.0, 0.0, dz_rear)))
        elif nn in front_strut_names:
            z0 = f_top_mx.z
            for v in ob.data.vertices:
                v.co.z = z0 + (v.co.z - z0) * f_strut_scale
            ob.data.update()
        elif nn in rear_strut_names:
            z0 = r_top_mx.z
            for v in ob.data.vertices:
                v.co.z = z0 + (v.co.z - z0) * r_strut_scale
            ob.data.update()
        ob.matrix_world = Matrix.Identity(4)
        vg = ob.vertex_groups.new(name="BN_Body")
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
        gear_objs.append(ob)

    for ob, _ in gf_meshes:
        if ob not in gear_objs:
            bpy.data.objects.remove(ob, do_unlink=True)
    for o in list(bpy.data.objects):
        if o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)

    bpy.ops.object.select_all(action="DESELECT")
    for ob in gear_objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = gear_objs[0]
    bpy.ops.object.join()
    gear_mesh = bpy.context.view_layer.objects.active
    gear_mesh.name = "SK_PP0026_su47_GearOn"
    gear_mesh.data.name = "SK_PP0026_su47_GearOn"

    for b in gear_arm.data.bones:
        if b.name not in gear_mesh.vertex_groups:
            gear_mesh.vertex_groups.new(name=b.name)
    gear_mesh.parent = gear_arm
    mod = gear_mesh.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = gear_arm

    fin_mn, fin_mx = m30.world_bbox([gear_mesh])
    print(
        f"[GEAR] SK_PP0026_su47_GearOn ready: verts={len(gear_mesh.data.vertices)}, "
        f"mats={[m.name for m in gear_mesh.data.materials]}, "
        f"bbox={tuple(round(v,2) for v in fin_mn)} to {tuple(round(v,2) for v in fin_mx)}"
    )

    bpy.ops.object.select_all(action="DESELECT")
    gear_arm.select_set(True)
    gear_mesh.select_set(True)
    bpy.context.view_layer.objects.active = gear_arm
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_GEAR_FBX),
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
    print(f"[FBX] Exported -> {OUT_GEAR_FBX} ({OUT_GEAR_FBX.stat().st_size} B)")


def main() -> int:
    TEX_OUT_DIR.mkdir(parents=True, exist_ok=True)
    unswizzle_dxt5nm(RES_290_PNG / "gb290_n.png", TEX_OUT_DIR / "T_YF29_M30_gb290_n.png")
    unswizzle_dxt5nm(RES_290_PNG / "mb250_tire_n.png", TEX_OUT_DIR / "T_YF29_M30_mb250_tire_n.png")
    build_body_mro(RES_290_PNG / "gb290_00.png", RES_290_PNG / "gb291_s.png", TEX_OUT_DIR / "T_YF29_M30_gb290_MRO.png")
    build_gear_on_fbx()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
