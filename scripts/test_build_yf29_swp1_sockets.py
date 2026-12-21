from __future__ import annotations

import unittest

import build_yf29_swp1_sockets as swp1


class BuildYF29Swp1SocketsTests(unittest.TestCase):
    def test_20_tube_layout_symmetry_and_concealment_bounds(self) -> None:
        tubes = swp1.build_20_tube_layout()
        self.assertEqual(len(tubes), 20)
        self.assertEqual(tubes[0]["socket_name"], "SOC_Swp_1001")
        self.assertEqual(tubes[-1]["socket_name"], "SOC_Swp_1020")

        # Verify alternating Left (-Z_bone) / Right (+Z_bone) pairs and lower-leg bay bounds
        for i in range(0, 20, 2):
            left = tubes[i]
            right = tubes[i + 1]
            lx, ly, lz = left["location_cm"]
            rx, ry, rz = right["location_cm"]
            self.assertEqual(lx, rx)
            self.assertEqual(ly, ry)
            self.assertAlmostEqual(lz, -rz)
            self.assertTrue(-200.0 <= lx <= 200.0)
            self.assertTrue(20.0 <= ly <= 100.0)
            self.assertTrue(140.0 <= abs(lz) <= 175.0)
            self.assertAlmostEqual(left["aircraft_pitch_deg"], right["aircraft_pitch_deg"])
            self.assertAlmostEqual(left["aircraft_yaw_deg"], -right["aircraft_yaw_deg"])

    def test_zero_angle_maps_to_bn_body_minus_90_roll(self) -> None:
        p, y, r = swp1.aircraft_angles_to_bn_body_rotator(0.0, 0.0, 0.0)
        self.assertAlmostEqual(p, 0.0, places=4)
        self.assertAlmostEqual(y, 0.0, places=4)
        self.assertAlmostEqual(r, -90.0, places=4)


if __name__ == "__main__":
    unittest.main()
