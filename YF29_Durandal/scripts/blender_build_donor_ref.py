"""Build mathematically exact Su-47 reference .fbx & .blend files in Blender 5.3.0.

Why this script exists:
  FModel's glTF exporter swaps Y<->Z without negating quaternion W and loses BN_Body's
  -90 deg X root orientation in Blender, which would invert control-surface hinge axes
  when re-imported into UE 5.4.4. This script keeps the exact reference mesh, UVs,
  material slots, vertex weights, and shape keys (afterburn / close) from FModel's
  .glb while reconstructing all 55 / 46 bones from the ground-truth binary
  ReferenceSkeleton in raw_extracts/json_refs/S_su47*.json so that UE 5.4.4 FBX import
  achieves <0.001 cm and <0.01 deg error against AC8's in-game Skeletons.

Usage:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" ^
    --background --factory-startup --python "D:/ac8 mod/scripts/blender_build_donor_ref.py"
"""

from __future__ import annotations

import base64
import json
import struct
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

REPO_ROOT = Path(__file__).resolve().parent.parent
JSON_REFS = REPO_ROOT / "raw_extracts" / "json_refs"
GLB_DIR = REPO_ROOT / "raw_extracts" / "art_refs_su47" / "meshes_gltf"
OUT_DIR = REPO_ROOT / "art_source" / "su47_refs"


def load_ue_ground_truth_skeleton(json_path: Path, expected_count: int) -> tuple[list[tuple[str, int]], list[tuple[float, ...]]]:
    """Decode exact FName (including Number suffix) and FTransform3d RefBonePose from RawExport."""
    data = json.loads(json_path.read_text(encoding="utf-8"))
    nmap = data["NameMap"]
    skel_exp = next(e for e in data["Exports"] if e["ObjectName"].startswith("S_PP0026_su47"))
    raw = base64.b64decode(skel_exp["Data"])

    for pos in range(len(raw) - 16):
        if struct.unpack_from("<i", raw, pos)[0] == expected_count:
            off = pos + 4
            if off + expected_count * 12 + 4 > len(raw):
                continue
            bones: list[tuple[str, int]] = []
            ok = True
            for bi in range(expected_count):
                n_idx, n_num, p_idx = struct.unpack_from("<iii", raw, off + bi * 12)
                if not (0 <= n_idx < len(nmap)) or not (-1 <= p_idx < expected_count):
                    ok = False
                    break
                bname = nmap[n_idx] if n_num == 0 else f"{nmap[n_idx]}_{n_num - 1}"
                bones.append((bname, p_idx))
            if ok and bones[0][0] == "BN_Body":
                pose_off = off + expected_count * 12 + 4
                poses = [struct.unpack_from("<4d3d3d", raw, pose_off + bi * 80) for bi in range(expected_count)]
                return bones, poses
    raise RuntimeError(f"Could not locate {expected_count}-bone ReferenceSkeleton in {json_path}")


def build_ref_asset(
    glb_name: str,
    skel_json_name: str,
    bone_count: int,
    out_stem: str,
    sanity_bone: str,
) -> None:
    bones, poses = load_ue_ground_truth_skeleton(JSON_REFS / skel_json_name, bone_count)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    bpy.ops.import_scene.gltf(
        filepath=str(GLB_DIR / glb_name),
        bone_heuristic="BLENDER",
        disable_bone_shape=True,
    )

    old_arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh_obj = next(o for o in bpy.data.objects if o.type == "MESH")

    # Unparent mesh (keeping world transform) and remove FModel's inaccurate armature
    world_xf = mesh_obj.matrix_world.copy()
    mesh_obj.parent = None
    mesh_obj.matrix_world = world_xf
    for mod in list(mesh_obj.modifiers):
        if mod.type == "ARMATURE":
            mesh_obj.modifiers.remove(mod)
    bpy.data.objects.remove(old_arm, do_unlink=True)

    # Note: Because scene.unit_settings.scale_length = 0.01 was set BEFORE import_scene.gltf,
    # Blender's glTF importer already converted mesh vertices & shape keys to centimeters!
    mesh_data = mesh_obj.data
    mesh_obj.location = (0.0, 0.0, 0.0)
    mesh_obj.rotation_euler = (0.0, 0.0, 0.0)
    mesh_obj.scale = (1.0, 1.0, 1.0)
    mesh_obj.name = out_stem

    # Build exact UE5-matched Armature named 'Armature' (UE5 strips 'Armature' so BN_Body stays root [0])
    arm_data = bpy.data.armatures.new("Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    world_mats: list[Matrix] = []
    for idx, ((bname, pidx), pose) in enumerate(zip(bones, poses)):
        qx, qy, qz, qw, tx, ty, tz, sx, sy, sz = pose
        bl_t = Vector((tx, -ty, tz))
        bl_q = Quaternion((qw, -qx, qy, -qz))
        bl_q.normalize()
        rel_mat = Matrix.LocRotScale(bl_t, bl_q, Vector((1.0, 1.0, 1.0)))
        w_mat = (world_mats[pidx] @ rel_mat) if pidx >= 0 else rel_mat
        world_mats.append(w_mat)

        eb = arm_data.edit_bones.new(bname)
        eb.head = (0.0, 0.0, 0.0)
        eb.tail = (0.0, 15.0, 0.0)
        if pidx >= 0:
            eb.parent = arm_data.edit_bones[pidx]
        eb.matrix = w_mat

    bpy.ops.object.mode_set(mode="OBJECT")

    # Sanity-check mesh-to-bone alignment on a lateral bone (left/right sign check!)
    vg = mesh_obj.vertex_groups.get(sanity_bone)
    if vg is not None:
        pts = [
            v.co
            for v in mesh_data.vertices
            if any(g.group == vg.index and g.weight > 0.5 for g in v.groups)
        ]
        if pts:
            centroid = sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)
            bone_idx = next(i for i, (bn, _) in enumerate(bones) if bn == sanity_bone)
            bpos = world_mats[bone_idx].translation
            dist = (centroid - bpos).length
            print(f"[SANITY] {out_stem} | {sanity_bone}: mesh_centroid={tuple(round(x, 2) for x in centroid)} vs bone_head={tuple(round(x, 2) for x in bpos)} | dist={dist:.2f} cm")
            if dist > 200.0:
                raise RuntimeError(f"Lateral mirror mismatch detected on {sanity_bone}! dist={dist:.2f} cm")

    # Bind mesh to exact Armature
    mesh_obj.parent = arm_obj
    arm_mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    arm_mod.object = arm_obj

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    blend_out = OUT_DIR / f"{out_stem}.blend"
    fbx_out = OUT_DIR / f"{out_stem}.fbx"

    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=False,
        object_types={"ARMATURE", "MESH"},
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"[DONE] Saved {blend_out.name} and {fbx_out.name} ({bone_count} bones, {len(mesh_data.vertices)} verts)")


def main() -> None:
    build_ref_asset(
        glb_name="SK_PP0026_su47.glb",
        skel_json_name="S_su47.json",
        bone_count=55,
        out_stem="SK_PP0026_su47_ref",
        sanity_bone="BN_R_Rudder_01",
    )
    build_ref_asset(
        glb_name="SK_PP0026_su47_GearOn.glb",
        skel_json_name="S_su47_GearOn.json",
        bone_count=46,
        out_stem="SK_PP0026_su47_GearOn_ref",
        sanity_bone="BN_R_Tire_01",
    )


if __name__ == "__main__":
    main()
