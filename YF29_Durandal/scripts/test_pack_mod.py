"""Unit tests for scripts/pack_mod.py stub isolation and staging logic."""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack_mod


class PackModTests(unittest.TestCase):
    def test_locked_stubs_are_always_excluded(self) -> None:
        excludes = pack_mod.build_exclude_set([])
        for stub in (
            "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47.uasset",
            "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn.uexp",
            "Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47.uasset",
            "Base/Material/M_Live_Vehicle_Base.uasset",
            "Base/Material/Vechicle/MP/MP_Live_Vehicle_Base_UDIM.uasset",
            "Base/Material/Vechicle/M_Live_Canopy_PNO_.uexp",
            "Base/Texture/Common/T_UDIM_Color.uasset",
            "Base/Texture/Common/T_UDIM_Normal.ubulk",
            "Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Decal.uasset",
            "Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Emissive.uasset",
            "Vehicles/Aircraft/Common/Material/MP/MP_Canopy_Outside.uasset",
            "Vehicles/Aircraft/Common/Material/MP/MP_Gear.uasset",
            "Vehicles/Aircraft/PP/PP0026_su47/Materials/Common/MP_PP0026_su47_Decal.uasset",
            "Metadata/DevelopmentAssetRegistry.bin",
        ):
            self.assertTrue(pack_mod.is_excluded_asset(stub, excludes), f"Should exclude {stub}")

    def test_real_mod_assets_are_kept(self) -> None:
        excludes = pack_mod.build_exclude_set(["Vehicles/Aircraft/Common/Material/MP/MP_CustomDummy"])
        for valid in (
            "Vehicles/Aircraft/PP/PP0026_su47/Model/SK_PP0026_su47.uasset",
            "Vehicles/Aircraft/PP/PP0026_su47/Model/SK_PP0026_su47.uexp",
            "Vehicles/Aircraft/PP/PP0026_su47/Materials/001/MI_YF29_Body.uasset",
            "Datatables/Player/Parameter/DT_PlayerParameter_PP0026_su47.uasset",
        ):
            self.assertFalse(pack_mod.is_excluded_asset(valid, excludes), f"Should keep {valid}")
        self.assertTrue(
            pack_mod.is_excluded_asset("Vehicles/Aircraft/Common/Material/MP/MP_CustomDummy.uasset", excludes)
        )

    def test_stage_directory_filters_stubs_and_keeps_valid_assets(self) -> None:
        excludes = pack_mod.build_exclude_set([])
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cook_content = tmp_path / "Cooked" / "Live" / "Content"
            stub_file = cook_content / "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47.uasset"
            mat_stub = cook_content / "Base/Material/Vechicle/MP/MP_Live_Vehicle_Base_UDIM.uasset"
            mesh_file = cook_content / "Vehicles/Aircraft/PP/PP0026_su47/Model/SK_PP0026_su47.uasset"
            for f in (stub_file, mat_stub, mesh_file):
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b"dummy")

            stage_content = tmp_path / "Stage" / "Live" / "Content"
            staged, excluded = pack_mod.stage_directory(cook_content, stage_content, excludes, "cook")
            self.assertEqual(len(staged), 1)
            self.assertTrue((stage_content / "Vehicles/Aircraft/PP/PP0026_su47/Model/SK_PP0026_su47.uasset").exists())
            self.assertFalse((stage_content / "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47.uasset").exists())
            self.assertEqual(len(excluded), 2)

    def test_legacy_skeleton_exception_blocks_cooked_stubs_and_allows_verified_donor_clone(self) -> None:
        excludes = pack_mod.build_exclude_set([])
        whitelist = {pack_mod.strip_asset_ext(p).casefold() for p in pack_mod.LEGACY_CLONE_SKELETON_STEMS}

        # Synthetic unversioned donor Skeleton header (magic + -8 + 0,0,0 + SkeletalMeshSocket token)
        genuine_donor_bytes = struct.pack("<Ii3iI", pack_mod.UE_PACKAGE_FILE_TAG, -8, 0, 0, 0, 0) + b"SkeletalMeshSocket"
        # Synthetic UE 5.4.4 Editor cooked stub Skeleton header (versioned + no sockets)
        cooked_stub_bytes = struct.pack("<Ii3iI", pack_mod.UE_PACKAGE_FILE_TAG, -8, 864, 522, 1012, 0) + b"DummyStub"

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            rel_skel = "Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47.uasset"

            # 1) Cook directory MUST still block Skeletons unconditionally
            cook_dir = tmp_path / "Cooked" / "Live" / "Content"
            (cook_dir / rel_skel).parent.mkdir(parents=True, exist_ok=True)
            (cook_dir / rel_skel).write_bytes(genuine_donor_bytes)
            stage_1 = tmp_path / "Stage1" / "Live" / "Content"
            staged_1, excluded_1 = pack_mod.stage_directory(cook_dir, stage_1, excludes, "cook")
            self.assertEqual(len(staged_1), 0)
            self.assertEqual(len(excluded_1), 1)

            # 2) staged_legacy with a mis-copied Editor cooked stub MUST raise RuntimeError
            bad_legacy = tmp_path / "BadLegacy" / "Live" / "Content"
            (bad_legacy / rel_skel).parent.mkdir(parents=True, exist_ok=True)
            (bad_legacy / rel_skel).write_bytes(cooked_stub_bytes)
            stage_2 = tmp_path / "Stage2" / "Live" / "Content"
            with self.assertRaises(RuntimeError):
                pack_mod.stage_directory(
                    bad_legacy,
                    stage_2,
                    excludes,
                    "staged_legacy",
                    allowed_legacy_skeleton_stems=whitelist,
                )

            # 3) staged_legacy with genuine unversioned donor clone + whitelist succeeds
            good_legacy = tmp_path / "GoodLegacy" / "Live" / "Content"
            (good_legacy / rel_skel).parent.mkdir(parents=True, exist_ok=True)
            (good_legacy / rel_skel).write_bytes(genuine_donor_bytes)
            (good_legacy / rel_skel).with_suffix(".uexp").write_bytes(b"uexp_payload")
            stage_3 = tmp_path / "Stage3" / "Live" / "Content"
            staged_3, excluded_3 = pack_mod.stage_directory(
                good_legacy,
                stage_3,
                excludes,
                "staged_legacy",
                allowed_legacy_skeleton_stems=whitelist,
            )
            self.assertEqual(len(staged_3), 2)
            self.assertEqual(len(excluded_3), 0)
            self.assertTrue((stage_3 / rel_skel).exists())


if __name__ == "__main__":
    unittest.main()
