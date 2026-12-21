"""Unit tests for scripts/blender_rig_check.py."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_rig_check as brc


def make_valid_body_snapshot() -> tuple[dict, dict]:
    contract = brc.load_donor_contract(brc.DEFAULT_DONOR_JSON, "body")
    bones = []
    for b in contract["bones"]:
        q = list(brc.EXPECTED_BODY_ROOT_BLENDER_QUAT) if b["name"] == "BN_Body" else [1.0, 0.0, 0.0, 0.0]
        bones.append(
            {
                "name": b["name"],
                "parent_name": b["parent_name"],
                "head_local": [0.0, 0.0, 0.0],
                "quat_wxyz": q,
            }
        )
    snap = {
        "unit_scale": 0.01,
        "armatures": [
            {
                "name": "Armature",
                "location": [0.0, 0.0, 0.0],
                "rotation_euler": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
                "bones": bones,
            }
        ],
        "meshes": [
            {
                "name": "SK_PP0026_su47",
                "parent_name": "Armature",
                "location": [0.0, 0.0, 0.0],
                "rotation_euler": [0.0, 0.0, 0.0],
                "scale": [1.0, 1.0, 1.0],
                "vertex_count": 1000,
                "poly_count": 500,
                "vertex_groups": ["BN_Body", "BN_Canard_01"],
                "unweighted_verts": 0,
                "multi_bone_verts": 0,
                "non_unit_weight_verts": 0,
                "zero_weight_entries": 0,
                "nan_vertices": 0,
                "bone_vert_counts": {"BN_Body": 900, "BN_Canard_01": 100},
                "material_slots": ["MI_YF29_Body", "MI_su47_Glass", "MI_YF29_WingtipBurner"],
                "uv_layers": ["UVMap"],
                "nan_uvs": 0,
                "armature_modifiers": ["Armature"],
                "shape_keys": ["afterburn", "close"],
                "bbox_min": [-446.4, -834.7, -199.4],
                "bbox_max": [1680.8, 834.7, 244.4],
            }
        ],
    }
    return snap, contract


class BlenderRigCheckTests(unittest.TestCase):
    def test_valid_body_rig_passes(self) -> None:
        snap, contract = make_valid_body_snapshot()
        rep = brc.validate_rig_snapshot(snap, contract, "body", "valid_test")
        self.assertTrue(rep.passed, [e.message for e in rep.errors])
        self.assertEqual(len(rep.warnings), 0)

    def test_catches_fmodel_root_rotation_and_scale_100(self) -> None:
        snap, contract = make_valid_body_snapshot()
        snap["armatures"][0]["scale"] = [100.0, 100.0, 100.0]
        snap["armatures"][0]["bones"][0]["quat_wxyz"] = [1.0, 0.0, 0.0, 0.0]
        rep = brc.validate_rig_snapshot(snap, contract, "body", "bad_fmodel")
        codes = {e.code for e in rep.errors}
        self.assertIn("ARMATURE_SCALE", codes)
        self.assertIn("ROOT_BONE_ORIENTATION", codes)
        self.assertAlmostEqual(rep.metrics["root_bone_angle_err_deg"], 90.0, places=2)

    def test_catches_leaf_bones_and_wrong_armature_name(self) -> None:
        snap, contract = make_valid_body_snapshot()
        snap["armatures"][0]["name"] = "YF29_Rig"
        snap["meshes"][0]["parent_name"] = "YF29_Rig"
        snap["meshes"][0]["armature_modifiers"] = ["YF29_Rig"]
        snap["armatures"][0]["bones"].append(
            {"name": "BN_Canard_01_end", "parent_name": "BN_Canard_01", "head_local": [0, 0, 0], "quat_wxyz": [1, 0, 0, 0]}
        )
        rep = brc.validate_rig_snapshot(snap, contract, "body", "leaf_bones")
        codes = {e.code for e in rep.errors}
        self.assertIn("ARMATURE_NAME", codes)
        self.assertIn("LEAF_OR_SUFFIX_BONES", codes)
        self.assertIn("BONE_COUNT_MISMATCH", codes)

    def test_catches_soft_weights_unweighted_and_case_typo_vgroup(self) -> None:
        snap, contract = make_valid_body_snapshot()
        snap["meshes"][0]["vertex_groups"] = ["bn_body", "BN_Canard_01"]
        snap["meshes"][0]["unweighted_verts"] = 5
        snap["meshes"][0]["multi_bone_verts"] = 12
        snap["meshes"][0]["non_unit_weight_verts"] = 12
        rep = brc.validate_rig_snapshot(snap, contract, "body", "bad_weights")
        codes = {e.code for e in rep.errors}
        self.assertIn("INVALID_VERTEX_GROUPS", codes)
        self.assertIn("UNWEIGHTED_VERTICES", codes)
        self.assertIn("NON_RIGID_WEIGHTS", codes)
        vg_err = next(e for e in rep.errors if e.code == "INVALID_VERTEX_GROUPS")
        self.assertIn("BN_Body", vg_err.message)

    def test_gear_contract_46_bones(self) -> None:
        contract = brc.load_donor_contract(brc.DEFAULT_DONOR_JSON, "gear")
        self.assertEqual(contract["bone_count"], 46)
        snap, _ = make_valid_body_snapshot()
        snap["armatures"][0]["bones"] = [
            {
                "name": b["name"],
                "parent_name": b["parent_name"],
                "head_local": [0.0, 0.0, 0.0],
                "quat_wxyz": list(brc.EXPECTED_BODY_ROOT_BLENDER_QUAT) if b["name"] == "BN_Body" else [1.0, 0.0, 0.0, 0.0],
            }
            for b in contract["bones"]
        ]
        snap["meshes"][0]["vertex_groups"] = ["BN_Body", "BN_F_Tire_01"]
        snap["meshes"][0]["material_slots"] = ["MI_su47_Gear"]
        rep = brc.validate_rig_snapshot(snap, contract, "gear", "valid_gear")
        self.assertTrue(rep.passed, [e.message for e in rep.errors])

    def test_material_slot_schemes_and_strict_mode(self) -> None:
        # Scheme A (MI_YF29_Body) passes strict mode with 0 warnings
        snap, contract = make_valid_body_snapshot()
        rep_a = brc.validate_rig_snapshot(snap, contract, "body", "scheme_a", strict_material_slots=True)
        self.assertTrue(rep_a.passed, [e.message for e in rep_a.errors])
        self.assertEqual(len(rep_a.warnings), 0)

        # Scheme B (MI_su47_Decal) also passes strict mode and emits informative skin-override note
        snap_b = copy.deepcopy(snap)
        snap_b["meshes"][0]["material_slots"] = ["MI_su47_Decal", "MI_su47_Glass", "MI_YF29_WingtipBurner"]
        rep_b = brc.validate_rig_snapshot(snap_b, contract, "body", "scheme_b", strict_material_slots=True)
        self.assertTrue(rep_b.passed, [e.message for e in rep_b.errors])
        self.assertIn("SKIN_SLOT_OVERRIDE_NOTE", {i.code for i in rep_b.infos})

        # Arbitrary non-contract slot fails strict mode
        snap_bad = copy.deepcopy(snap)
        snap_bad["meshes"][0]["material_slots"] = ["Material.001"]
        rep_bad = brc.validate_rig_snapshot(snap_bad, contract, "body", "bad_slot", strict_material_slots=True)
        self.assertFalse(rep_bad.passed)
        self.assertIn("MATERIAL_SLOT0_NAME", {e.code for e in rep_bad.errors})


if __name__ == "__main__":
    unittest.main()
