"""Unit tests for scripts/tune_skeleton_sockets.py."""

from __future__ import annotations

import base64
import copy
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tune_skeleton_sockets as tss


def _make_raw_socket_b64(
    sock_idx: int,
    sock_num: int,
    bone_idx: int,
    bone_num: int,
    loc: tuple[float, float, float],
    rot: tuple[float, float, float],
    scale: tuple[float, float, float] | None = None,
) -> str:
    if scale is None:
        buf = bytearray(74)
        buf[4:6] = tss.RAW_SOCKET_MASK_NO_SCALE
        struct.pack_into("<iiii", buf, 6, sock_idx, sock_num, bone_idx, bone_num)
        struct.pack_into("<3d", buf, 22, *loc)
        struct.pack_into("<3d", buf, 46, *rot)
    else:
        buf = bytearray(98)
        buf[4:6] = tss.RAW_SOCKET_MASK_WITH_SCALE
        struct.pack_into("<iiii", buf, 6, sock_idx, sock_num, bone_idx, bone_num)
        struct.pack_into("<3d", buf, 22, *loc)
        struct.pack_into("<3d", buf, 46, *rot)
        struct.pack_into("<3d", buf, 70, *scale)
    return base64.b64encode(bytes(buf)).decode("ascii")


def make_synthetic_skeleton_json() -> dict:
    return {
        "NameMap": [
            "BN_Body",
            "BN_MissileCover",
            "SOC_EF_Burner_01",
            "SOC_EF_Burner_02",
            "SOC_Gun_01",
            "SOC_Msl_01",
            "S_PP0026_su47",
        ],
        "IsUnversioned": True,
        "ObjectVersionUE5": "PROPERTY_TAG_COMPLETE_TYPE_NAME",
        "CustomVersionContainer": [],
        "Imports": [],
        "Exports": [
            {
                "$type": "UAssetAPI.ExportTypes.RawExport, UAssetAPI",
                "ObjectName": "S_PP0026_su47",
                "Data": base64.b64encode(b"BONE_TREE_DO_NOT_TOUCH_BYTES").decode("ascii"),
            },
            {
                "$type": "UAssetAPI.ExportTypes.RawExport, UAssetAPI",
                "ObjectName": "SkeletalMeshSocket_15",
                "Data": _make_raw_socket_b64(2, 0, 0, 0, (-388.18, 7.06, -72.04), (0.0, -180.0, 0.0)),
            },
            {
                "$type": "UAssetAPI.ExportTypes.RawExport, UAssetAPI",
                "ObjectName": "SkeletalMeshSocket_16",
                "Data": _make_raw_socket_b64(3, 0, 0, 0, (-388.18, 7.06, 72.04), (0.0, -180.0, 0.0)),
            },
            {
                "$type": "UAssetAPI.ExportTypes.RawExport, UAssetAPI",
                "ObjectName": "SkeletalMeshSocket_14",
                "Data": _make_raw_socket_b64(4, 0, 0, 0, (712.05, -50.33, -103.26), (0.0, 0.0, -90.0)),
            },
            {
                "$type": "UAssetAPI.ExportTypes.RawExport, UAssetAPI",
                "ObjectName": "SkeletalMeshSocket_4",
                "Data": _make_raw_socket_b64(
                    5, 0, 1, 19, (86.25, 18.18, 0.0), (0.0, 0.0, -90.0), scale=(1.0, 1.0, 1.0)
                ),
            },
        ],
    }


class TuneSkeletonSocketsTests(unittest.TestCase):
    def test_list_sockets_resolves_numbered_fnames_and_scales(self) -> None:
        skel = make_synthetic_skeleton_json()
        recs = {r.socket_name: r for r in tss.list_sockets(skel)}
        self.assertEqual(len(recs), 4)
        self.assertEqual(recs["SOC_EF_Burner_01"].bone_name, "BN_Body")
        self.assertAlmostEqual(recs["SOC_EF_Burner_01"].location_cm[0], -388.18, places=2)
        # Numbered FName: index=1 ("BN_MissileCover"), number=19 -> "BN_MissileCover_18"
        self.assertEqual(recs["SOC_Msl_01"].bone_name, "BN_MissileCover_18")
        self.assertTrue(recs["SOC_Msl_01"].has_explicit_scale)

    def test_apply_overrides_updates_target_sockets_and_preserves_skeleton_bytes(self) -> None:
        skel = make_synthetic_skeleton_json()
        updated, changelog = tss.apply_socket_overrides(
            skel,
            {
                "SOC_EF_Burner_01": {"location_cm": (-412.0, 7.06, -76.5)},
                "SOC_Gun_01": {"delta_location_cm": (25.0, 0.0, -5.0)},
                "SOC_Msl_01": {"location_cm": (90.0, 20.0, 0.0), "rotation_deg": (0.0, 5.0, -90.0)},
            },
        )
        self.assertEqual(len(changelog), 3)
        # Non-socket skeleton export & untouched socket export must be bit-identical
        self.assertEqual(skel["Exports"][0], updated["Exports"][0])
        self.assertEqual(skel["Exports"][2], updated["Exports"][2])

        recs = {r.socket_name: r for r in tss.list_sockets(updated)}
        self.assertEqual(recs["SOC_EF_Burner_01"].location_cm, (-412.0, 7.06, -76.5))
        self.assertAlmostEqual(recs["SOC_Gun_01"].location_cm[0], 737.05, places=4)
        self.assertAlmostEqual(recs["SOC_Gun_01"].location_cm[2], -108.26, places=4)
        self.assertEqual(recs["SOC_Msl_01"].rotation_deg, (0.0, 5.0, -90.0))
        self.assertEqual(recs["SOC_Msl_01"].scale, (1.0, 1.0, 1.0))

    def test_rejects_unknown_socket_nan_and_bone_tree_tampering(self) -> None:
        skel = make_synthetic_skeleton_json()
        with self.assertRaises(KeyError):
            tss.apply_socket_overrides(skel, {"SOC_DoesNotExist": {"location_cm": (0.0, 0.0, 0.0)}})
        with self.assertRaises(ValueError):
            tss.apply_socket_overrides(skel, {"SOC_Gun_01": {"location_cm": (float("nan"), 0.0, 0.0)}})

        tampered = copy.deepcopy(skel)
        tampered["Exports"][0]["Data"] = base64.b64encode(b"CORRUPTED_BONE_TREE").decode("ascii")
        with self.assertRaises(ValueError):
            tss.verify_skeleton_socket_only_diff(skel, tampered)


if __name__ == "__main__":
    unittest.main()
