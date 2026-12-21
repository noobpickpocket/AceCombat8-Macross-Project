"""Unit tests for scripts/uasset_json_check.py."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import uasset_json_check as ujc


def make_valid_player_param_json() -> dict:
    levels = []
    for i in range(31):
        levels.append(
            {
                "$type": "UAssetAPI.PropertyTypes.Structs.StructPropertyData, UAssetAPI",
                "Name": str(i),
                "Value": [
                    {
                        "$type": "UAssetAPI.PropertyTypes.Structs.StructPropertyData, UAssetAPI",
                        "Name": "FlightEnginePlayerParameter",
                        "Value": [
                            {"$type": "FloatPropertyData", "Name": "SpeedMin", "Value": 150.0},
                            {"$type": "FloatPropertyData", "Name": "SpeedStall", "Value": 170.0},
                            {"$type": "FloatPropertyData", "Name": "SpeedBuffet", "Value": 240.0},
                            {"$type": "FloatPropertyData", "Name": "SpeedCruise", "Value": 600.0},
                            {"$type": "FloatPropertyData", "Name": "SpeedMax", "Value": 2650.0 + i * 10.0},
                            {"$type": "FloatPropertyData", "Name": "SpeedBreak", "Value": 2950.0 + i * 10.0},
                            {"$type": "FloatPropertyData", "Name": "AcceleR", "Value": 2.5},
                            {"$type": "FloatPropertyData", "Name": "DeceleR", "Value": 3.45},
                        ],
                    },
                    {"$type": "IntPropertyData", "Name": "MaxHealth", "Value": 113 + i},
                    {"$type": "IntPropertyData", "Name": "GunLoadCount", "Value": 800},
                    {"$type": "IntPropertyData", "Name": "MainWeaponLoadCount", "Value": 134},
                ],
            }
        )
    return {
        "NameMap": ["DataTable", "DT_PlayerParameter_PP0026_su47", "su47"],
        "Imports": [
            {"ClassName": "Class", "ObjectName": "DataTable", "OuterIndex": 0},
        ],
        "Exports": [
            {
                "$type": "UAssetAPI.ExportTypes.DataTableExport, UAssetAPI",
                "ObjectName": "DT_PlayerParameter_PP0026_su47",
                "ClassIndex": -1,
                "SuperIndex": 0,
                "TemplateIndex": 0,
                "OuterIndex": 0,
                "Data": [],
                "Table": {
                    "Data": [
                        {
                            "Name": "su47",
                            "StructType": "LivePlayerParameterDataTable",
                            "Value": [
                                {"Name": "SpWeaponID1", "Value": 23},
                                {"Name": "LevelParameter", "Value": levels},
                            ],
                        }
                    ]
                },
            }
        ],
    }


class UAssetJsonCheckTests(unittest.TestCase):
    def test_valid_player_param_passes(self) -> None:
        data = make_valid_player_param_json()
        rep = ujc.validate_uasset_json_data(data, "valid_dt.json")
        self.assertTrue(rep.passed, [e.message for e in rep.errors])
        self.assertEqual(rep.metrics["row.su47.level_count"], 31)

    def test_catches_level_param_array_oob_and_speed_inversion(self) -> None:
        data = make_valid_player_param_json()
        lp = data["Exports"][0]["Table"]["Data"][0]["Value"][1]["Value"]
        # Invert SpeedMax > SpeedBreak on level 0 and truncate level 30
        fep = lp[0]["Value"][0]["Value"]
        fep[4]["Value"] = 3500.0  # SpeedMax > SpeedBreak (2950.0)
        lp.pop()  # Now only 30 elements instead of 31
        rep = ujc.validate_uasset_json_data(data, "bad_dt.json")
        codes = {e.code for e in rep.errors}
        self.assertIn("LEVEL_PARAMETER_LENGTH", codes)
        self.assertIn("SPEED_MAX_GT_BREAK", codes)

    def test_catches_unknown_property_nan_and_oob_import(self) -> None:
        data = make_valid_player_param_json()
        data["Exports"][0]["Data"] = [
            {"$type": "UAssetAPI.PropertyTypes.Objects.UnknownPropertyData, UAssetAPI", "Name": "Mystery", "Value": []},
            {"$type": "UAssetAPI.PropertyTypes.Objects.FloatPropertyData, UAssetAPI", "Name": "BadFloat", "Value": "NaN"},
            {"$type": "UAssetAPI.PropertyTypes.Objects.ObjectPropertyData, UAssetAPI", "Name": "BadRef", "Value": -99},
        ]
        rep = ujc.validate_uasset_json_data(data, "corrupt.json")
        codes = {e.code for e in rep.errors}
        self.assertIn("UNKNOWN_PROPERTY", codes)
        self.assertIn("NAN_OR_INF", codes)
        self.assertIn("IMPORT_INDEX_OOB", codes)

    def test_catches_wrong_mi_parent_class_and_udim_bc5_normal(self) -> None:
        mi_json = {
            "NameMap": ["MaterialInstanceConstant", "MI_YF29_Test"],
            "Imports": [
                {"ClassName": "Class", "ObjectName": "MaterialInstanceConstant", "OuterIndex": 0},
                {"ClassName": "Material", "ObjectName": "MP_PP0026_su47_Decal", "OuterIndex": 0},  # WRONG! Must be MI
            ],
            "Exports": [
                {
                    "$type": "UAssetAPI.ExportTypes.NormalExport, UAssetAPI",
                    "ObjectName": "MI_YF29_Test",
                    "ClassIndex": -1,
                    "OuterIndex": 0,
                    "Data": [{"$type": "ObjectPropertyData", "Name": "Parent", "Value": -2}],
                }
            ],
        }
        rep_mi = ujc.validate_uasset_json_data(mi_json, "bad_mi.json")
        self.assertIn("MI_PARENT_CLASS_MISMATCH", {e.code for e in rep_mi.errors})

        tex_json = {
            "NameMap": ["Texture2D", "T_YF29_001_NO", "PF_BC5"],
            "Imports": [{"ClassName": "Class", "ObjectName": "Texture2D", "OuterIndex": 0}],
            "Exports": [
                {
                    "$type": "UAssetAPI.ExportTypes.NormalExport, UAssetAPI",
                    "ObjectName": "T_YF29_001_NO",
                    "ClassIndex": -1,
                    "OuterIndex": 0,
                    "Data": [
                        {"Name": "SRGB", "Value": False},
                        {"Name": "VirtualTextureStreaming", "Value": True},
                    ],
                }
            ],
        }
        rep_tex = ujc.validate_uasset_json_data(tex_json, "bad_no.json", udim_strict=True)
        self.assertIn("UDIM_NO_FORMAT", {e.code for e in rep_tex.errors})

    def test_baseline_diff_audits_edits_and_catches_deleted_fields(self) -> None:
        base = make_valid_player_param_json()
        edited = copy.deepcopy(base)
        # Valid edit: increase SpeedMax on Lv[0] to 2800.0 (still <= SpeedBreak 2950.0)
        edited["Exports"][0]["Table"]["Data"][0]["Value"][1]["Value"][0]["Value"][0]["Value"][4]["Value"] = 2800.0
        rep_ok = ujc.validate_uasset_json_data(edited, "edited_ok.json", baseline_data=base)
        self.assertTrue(rep_ok.passed, [e.message for e in rep_ok.errors])
        self.assertEqual(rep_ok.metrics["baseline_diff_count"], 1)

        # Bad edit: drop SpeedMin field on Lv[0]
        edited_bad = copy.deepcopy(base)
        edited_bad["Exports"][0]["Table"]["Data"][0]["Value"][1]["Value"][0]["Value"][0]["Value"].pop(0)
        rep_bad = ujc.validate_uasset_json_data(edited_bad, "edited_bad.json", baseline_data=base)
        self.assertIn("BASELINE_FIELDS_REMOVED", {e.code for e in rep_bad.errors})


if __name__ == "__main__":
    unittest.main()
