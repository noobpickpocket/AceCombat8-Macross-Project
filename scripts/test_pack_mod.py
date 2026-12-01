"""Unit tests for scripts/pack_mod.py stub isolation and staging logic."""

from __future__ import annotations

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


if __name__ == "__main__":
    unittest.main()
