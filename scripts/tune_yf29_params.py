"""Generate tuned YF-29 Durandal DT_PlayerParameter_PP0026_su47 UAssetGUI JSON.

Reads the vanilla UAssetGUI JSON export of DT_PlayerParameter_PP0026_su47 and
applies smooth, physically coherent tuning across all 31 levels (LevelParameter[0..30],
preserving Campaign Lv00 vs Upgrade Lv01..Lv30 progression) while keeping vanilla
SpWeaponID1..3 intact (Plan A: 100% compatible with existing save OwnedWeapons).

Usage:
  python scripts/tune_yf29_params.py ^
      --input raw_extracts/json_refs/DT_Param_su47.json ^
      --output data_tables/DT_PlayerParameter_PP0026_su47_YF29_M2.json ^
      --preset ace_balanced
"""

from __future__ import annotations

import argparse
import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
_PRIMARY_INPUT = REPO_ROOT / "raw_extracts" / "json_refs" / "DT_Param_su47.json"
_FALLBACK_INPUT = REPO_ROOT / "raw_extracts" / "patch_check_26581806" / "DT_PlayerParameter_PP0026_su47.json"
DEFAULT_INPUT = _PRIMARY_INPUT if _PRIMARY_INPUT.exists() else _FALLBACK_INPUT
DEFAULT_OUTPUT = REPO_ROOT / "data_tables" / "DT_PlayerParameter_PP0026_su47_YF29_M2.json"


@dataclass(frozen=True)
class TuningPreset:
    name: str
    description: str
    # Linear speed envelope targets mapped proportionally onto vanilla Lv00..Lv30 SpeedMax [2650..2975]
    speed_max_lv0: float
    speed_max_lv30: float
    speed_break_margin: float  # SpeedBreak = SpeedMax + speed_break_margin
    speed_min: float
    speed_stall: float
    speed_buffet: float
    alt_stall_start: float
    alt_stall: float
    # Thrust & braking multipliers
    accele_mult: float
    decele_mult: float
    power_ab: float
    afterburner_wait: float
    thrust_min_wait: float
    # Agility & damping multipliers
    rot_low_mid_mult: float  # SpeedRot1..6
    rot_high_mult: float  # SpeedRot7..9
    add_rot_mult: float
    dec_rot_mult: float
    roll_speed_loss_mult: float  # SpeedRollDownerR (< 1.0 = better energy retention)
    # PSM (Kulbit) enhancements
    psm_speed_end: float
    psm_start_input_time: float
    psm_pitch_rate: float
    psm_yaw_rate: float
    psm_roll_rate: float
    psm_speed_dec_r: float
    # Armor & Plan-A ammo (vanilla SAAM / UGB / HPAA preserved)
    health_mult: float
    gun_mult: float
    msl_mult: float
    spw_mult: float
    flare_add: int
    # Hangar stat bar additive boosts (clamped <= 99)
    graph_speed_add: int
    graph_mobility_add: int
    graph_stability_add: int
    graph_defense_add: int
    graph_a2a_add: int
    graph_a2g_add: int
    # High-G turn (Drift non-PSM) & high-speed curve overrides (defaults preserve vanilla)
    high_g_pitch_rate: float = 0.80
    high_g_yaw_rate: float = 1.00
    high_g_roll_rate: float = 5.00
    high_g_add_pitch_r: float | None = None
    max_speed_ab_r: float | None = None
    thrust_max_wait: float | None = None
    drift_speed_dec_max: float | None = None
    speed_graph4: float | None = None
    speed_graph5: float | None = None
    speed_graph6: float | None = None
    speed_graph7: float | None = None
    speed_graph8: float | None = None
    speed_graph9: float | None = None
    # Explicit Lv00 SpeedRot1..9 (Pitch X, Yaw Y, Roll Z) override curve (preserves vanilla Lv01..Lv30 ratios)
    speed_rot_curve: tuple[tuple[float, float, float], ...] | None = None
    # Responsiveness, velocity-vector tracking & nose-weight feel overrides
    input_rot_add: tuple[float, float, float] | None = None
    input_rot_dec: tuple[float, float, float] | None = None
    diff_nose_vel_low_mid: float | None = None
    diff_nose_vel_high: float | None = None
    rot_grav_mult: float | None = None
    pitch_up_down_r: float | None = None
    # Optional SPW replacement (requires YF29WeaponSystem UE4SS Lua mod for save unlock & BP activator rebind)
    sp_weapon_ids: tuple[str, str, str] | None = None
    # Per-SPW (slot1_lv0, slot2_lv0, slot1_lv30, slot2_lv30) load counts; None = use spw_mult on vanilla counts
    sp_weapon_loads: tuple[tuple[int, int, int, int], tuple[int, int, int, int], tuple[int, int, int, int]] | None = None


PRESETS: dict[str, TuningPreset] = {
    "yf29_durandal": TuningPreset(
        name="yf29_durandal",
        description="YF-29 F形态平衡精调版：5930~6500 km/h 分段阻力极速（4800 轻阻 / 5500 明显阻力 / 5930 缓爬至 6500）、高速平直强操控、2500 km/h Kulbit PSM",
        speed_max_lv0=6500.0,
        speed_max_lv30=6500.0,
        speed_break_margin=300.0,
        speed_min=115.0,
        speed_stall=135.0,
        speed_buffet=195.0,
        alt_stall_start=15000.0,
        alt_stall=16500.0,
        accele_mult=1.56,
        decele_mult=1.85,
        power_ab=1.38,
        afterburner_wait=0.95,
        thrust_min_wait=1.40,
        rot_low_mid_mult=1.55,
        rot_high_mult=2.25,
        add_rot_mult=1.95,
        dec_rot_mult=2.00,
        roll_speed_loss_mult=0.45,
        psm_speed_end=2500.0,
        psm_start_input_time=0.22,
        psm_pitch_rate=5.8,
        psm_yaw_rate=1.9,
        psm_roll_rate=5.2,
        psm_speed_dec_r=135.0,
        health_mult=1.15,
        gun_mult=2.50,
        msl_mult=1.50,
        spw_mult=1.35,
        flare_add=2,
        graph_speed_add=26,
        graph_mobility_add=28,
        graph_stability_add=22,
        graph_defense_add=10,
        graph_a2a_add=26,
        graph_a2g_add=26,
        # Note: in AC7/AC8 FlightEngine, LOWER DriftPitchRate/DriftYawRate/DriftRollRate = faster High-G rotation
        # (vanilla: A-10C=1.3/1.5, F-22A/X-40A=1.1/1.3, Su-35/Su-47=0.8/1.0, Roll=5.0).
        high_g_pitch_rate=0.58,
        high_g_yaw_rate=0.78,
        high_g_roll_rate=4.20,
        high_g_add_pitch_r=0.028,
        max_speed_ab_r=1.1818,   # 6500 / 1.1818 = 5500.08 km/h noticeable drag knee (4800 onset -> 5500 knee -> slow to 5930 -> ultra-slow creep to 6500)
        thrust_max_wait=15.5,    # High asymptotic drag damping: smooth taper past 4800, strong drag at 5500, very slow climb 5930 -> 6500
        drift_speed_dec_max=6500.0,
        speed_graph4=1600.0,
        speed_graph5=3000.0,
        speed_graph6=4800.0,     # Onset of light aerodynamic drag
        speed_graph7=5500.0,     # Noticeable acceleration resistance knee
        speed_graph8=5930.0,     # Normal sustained top band; ultra-slow creep beyond 5930
        speed_graph9=6500.0,     # Hard top speed ceiling
        speed_rot_curve=(
            (245.0,  85.0, 185.0),  # SpeedRot1 @ 135 km/h (stall)
            (340.0, 155.0, 225.0),  # SpeedRot2 @ 195 km/h (buffet)
            (415.0, 195.0, 255.0),  # SpeedRot3 @ 600 km/h (low-speed cruise)
            (435.0, 210.0, 270.0),  # SpeedRot4 @ 1600 km/h (combat sweet spot)
            (430.0, 208.0, 270.0),  # SpeedRot5 @ 3000 km/h (fast combat, virtually zero loss)
            (405.0, 198.0, 260.0),  # SpeedRot6 @ 4800 km/h (light drag onset — crisp high-speed carve)
            (375.0, 185.0, 248.0),  # SpeedRot7 @ 5500 km/h (strong high-speed control retained)
            (345.0, 172.0, 235.0),  # SpeedRot8 @ 5930 km/h (+30% pitch / +24% roll vs prior build)
            (310.0, 155.0, 215.0),  # SpeedRot9 @ 6500 km/h (+48% pitch / +30% roll vs prior 6800)
        ),
        input_rot_add=None,      # Preserve vanilla Su-47 linear stick ramp (2.2, 2.7, 2.0) for smooth precision
        input_rot_dec=None,      # Preserve vanilla Su-47 stick release (1.5, 1.1, 1.25)
        diff_nose_vel_low_mid=10.0,
        diff_nose_vel_high=9.5,  # High-speed velocity vector tracks nose tightly (eliminates float/skid)
        rot_grav_mult=0.78,
        pitch_up_down_r=0.75,
        sp_weapon_ids=("WID_6aam", "WID_emlb", "WID_iews"),
        sp_weapon_loads=(
            (240, 240, 240, 240),  # SPW1: 12-lock Air+Ground micro-missile swarm (20 full 12-missile salvos = 240)
            (48, 36, 64, 48),      # SPW2: EMLB dorsal twin heavy quantum beam cannon (X-40 EMLB burst/twin salvo)
            (12, 8, 16, 12),       # SPW3: IEWS Fold-Wave electronic warfare & jamming support
        ),
    ),
    "ace_balanced": TuningPreset(
        name="ace_balanced",
        description="王牌高机动精调档：对齐并略超原版顶级超机，四发核涡轮推重比+高敏捷+680 km/h 顺滑 Kulbit PSM",
        speed_max_lv0=3150.0,
        speed_max_lv30=3450.0,
        speed_break_margin=350.0,
        speed_min=125.0,
        speed_stall=145.0,
        speed_buffet=210.0,
        alt_stall_start=12500.0,
        alt_stall=13800.0,
        accele_mult=1.28,
        decele_mult=1.20,
        power_ab=1.42,
        afterburner_wait=1.1,
        thrust_min_wait=2.2,
        rot_low_mid_mult=1.22,
        rot_high_mult=1.25,
        add_rot_mult=1.25,
        dec_rot_mult=1.18,
        roll_speed_loss_mult=0.75,
        psm_speed_end=680.0,
        psm_start_input_time=0.28,
        psm_pitch_rate=6.2,
        psm_yaw_rate=2.5,
        psm_roll_rate=6.2,
        psm_speed_dec_r=125.0,
        health_mult=1.13,
        gun_mult=1.50,
        msl_mult=1.25,
        spw_mult=1.35,
        flare_add=2,
        graph_speed_add=16,
        graph_mobility_add=18,
        graph_stability_add=14,
        graph_defense_add=10,
        graph_a2a_add=12,
        graph_a2g_add=8,
    ),
    "anime_super": TuningPreset(
        name="anime_super",
        description="动漫无双超机档：激进四发核涡轮与 850 km/h 高速 PSM",
        speed_max_lv0=3600.0,
        speed_max_lv30=4000.0,
        speed_break_margin=400.0,
        speed_min=110.0,
        speed_stall=130.0,
        speed_buffet=190.0,
        alt_stall_start=14000.0,
        alt_stall=15500.0,
        accele_mult=1.50,
        decele_mult=1.35,
        power_ab=1.55,
        afterburner_wait=0.8,
        thrust_min_wait=1.6,
        rot_low_mid_mult=1.35,
        rot_high_mult=1.40,
        add_rot_mult=1.40,
        dec_rot_mult=1.30,
        roll_speed_loss_mult=0.60,
        psm_speed_end=850.0,
        psm_start_input_time=0.22,
        psm_pitch_rate=7.2,
        psm_yaw_rate=3.0,
        psm_roll_rate=7.2,
        psm_speed_dec_r=100.0,
        health_mult=1.30,
        gun_mult=2.00,
        msl_mult=1.50,
        spw_mult=1.75,
        flare_add=4,
        graph_speed_add=24,
        graph_mobility_add=26,
        graph_stability_add=20,
        graph_defense_add=18,
        graph_a2a_add=20,
        graph_a2g_add=14,
    ),
    "subtle": TuningPreset(
        name="subtle",
        description="保守微调档：温和提升 +10%~15%，贴近原版战役难度平衡",
        speed_max_lv0=2900.0,
        speed_max_lv30=3225.0,
        speed_break_margin=320.0,
        speed_min=135.0,
        speed_stall=155.0,
        speed_buffet=225.0,
        alt_stall_start=11800.0,
        alt_stall=13000.0,
        accele_mult=1.14,
        decele_mult=1.10,
        power_ab=1.35,
        afterburner_wait=1.3,
        thrust_min_wait=2.6,
        rot_low_mid_mult=1.12,
        rot_high_mult=1.14,
        add_rot_mult=1.14,
        dec_rot_mult=1.10,
        roll_speed_loss_mult=0.88,
        psm_speed_end=580.0,
        psm_start_input_time=0.34,
        psm_pitch_rate=5.5,
        psm_yaw_rate=2.15,
        psm_roll_rate=5.5,
        psm_speed_dec_r=140.0,
        health_mult=1.06,
        gun_mult=1.25,
        msl_mult=1.12,
        spw_mult=1.15,
        flare_add=1,
        graph_speed_add=8,
        graph_mobility_add=10,
        graph_stability_add=8,
        graph_defense_add=5,
        graph_a2a_add=6,
        graph_a2g_add=4,
    ),
}


def find_prop(fields: list[dict[str, Any]], name: str) -> dict[str, Any]:
    for item in fields:
        if isinstance(item, dict) and item.get("Name") == name:
            return item
    raise KeyError(f"Missing property '{name}'")


def scale_fvector_prop(fields: list[dict[str, Any]], name: str, mult: float) -> None:
    wrapper = find_prop(fields, name)
    inner = wrapper["Value"][0]["Value"]
    for axis in ("X", "Y", "Z"):
        val = inner[axis]
        if isinstance(val, (int, float)):
            inner[axis] = round(float(val) * mult, 3)


def round_even(value: float, minimum: int = 2) -> int:
    n = max(minimum, int(round(value)))
    return n if n % 2 == 0 else n + 1


def apply_preset(
    vanilla_data: dict[str, Any],
    preset: TuningPreset,
    keep_vanilla_spw: bool = False,
) -> dict[str, Any]:
    out = copy.deepcopy(vanilla_data)
    rows = out["Exports"][0]["Table"]["Data"]
    if len(rows) != 1 or rows[0]["Name"] != "su47":
        raise RuntimeError(f"Unexpected DataTable rows: {[r.get('Name') for r in rows]}")

    row_fields = rows[0]["Value"]
    if preset.sp_weapon_ids is not None and not keep_vanilla_spw:
        for slot_idx, wid in enumerate(preset.sp_weapon_ids, start=1):
            find_prop(row_fields, f"SpWeaponID{slot_idx}")["Value"] = wid
        for pat_idx in range(5, 11):
            find_prop(row_fields, f"bEnablePattern{pat_idx}")["Value"] = True

    lp = find_prop(row_fields, "LevelParameter")["Value"]
    if len(lp) != 31:
        raise RuntimeError(f"Expected 31 LevelParameter entries, got {len(lp)}")

    # Capture vanilla Lv00 and Lv30 SpeedMax for exact proportional mapping
    v_fep0 = find_prop(lp[0]["Value"], "FlightEnginePlayerParameter")["Value"]
    v_smax_0 = float(find_prop(v_fep0, "SpeedMax")["Value"])
    v_smax_30 = float(find_prop(find_prop(lp[30]["Value"], "FlightEnginePlayerParameter")["Value"], "SpeedMax")["Value"])
    v_span = max(1.0, v_smax_30 - v_smax_0)
    v_rot0: dict[int, tuple[float, float, float]] = {}
    for idx in range(1, 10):
        inner0 = find_prop(v_fep0, f"SpeedRot{idx}")["Value"][0]["Value"]
        v_rot0[idx] = (float(inner0["X"]), float(inner0["Y"]), float(inner0["Z"]))

    for lv_idx, lv in enumerate(lp):
        lv_fields = lv["Value"]
        fep = find_prop(lv_fields, "FlightEnginePlayerParameter")["Value"]

        # 1. Speed envelope (preserve smooth 31-level progression)
        orig_smax = float(find_prop(fep, "SpeedMax")["Value"])
        t = (orig_smax - v_smax_0) / v_span
        new_smax = round(preset.speed_max_lv0 + t * (preset.speed_max_lv30 - preset.speed_max_lv0), 1)
        new_sbrk = round(new_smax + preset.speed_break_margin, 1)

        find_prop(fep, "SpeedMax")["Value"] = new_smax
        find_prop(fep, "SpeedBreak")["Value"] = new_sbrk
        find_prop(fep, "SpeedMin")["Value"] = preset.speed_min
        find_prop(fep, "SpeedStall")["Value"] = preset.speed_stall
        find_prop(fep, "SpeedBuffet")["Value"] = preset.speed_buffet
        find_prop(fep, "AltStallStart")["Value"] = preset.alt_stall_start
        find_prop(fep, "AltStall")["Value"] = preset.alt_stall

        # Keep SpeedGraph1..9 aligned with Stall/Buffet/HighSpeed/Knee/Max/Break envelope
        find_prop(fep, "SpeedGraph1")["Value"] = preset.speed_stall
        find_prop(fep, "SpeedGraph2")["Value"] = preset.speed_buffet
        if preset.speed_graph4 is not None:
            find_prop(fep, "SpeedGraph4")["Value"] = preset.speed_graph4
        if preset.speed_graph5 is not None:
            find_prop(fep, "SpeedGraph5")["Value"] = preset.speed_graph5
        if preset.speed_graph6 is not None:
            find_prop(fep, "SpeedGraph6")["Value"] = preset.speed_graph6
        if preset.speed_graph7 is not None:
            find_prop(fep, "SpeedGraph7")["Value"] = preset.speed_graph7
        find_prop(fep, "SpeedGraph8")["Value"] = preset.speed_graph8 if preset.speed_graph8 is not None else new_smax
        find_prop(fep, "SpeedGraph9")["Value"] = preset.speed_graph9 if preset.speed_graph9 is not None else new_sbrk

        # 2. Thrust, afterburner & airbrake
        find_prop(fep, "AcceleR")["Value"] = round(float(find_prop(fep, "AcceleR")["Value"]) * preset.accele_mult, 4)
        find_prop(fep, "DeceleR")["Value"] = round(float(find_prop(fep, "DeceleR")["Value"]) * preset.decele_mult, 4)
        find_prop(fep, "DeceleR_LowSpeed")["Value"] = round(
            float(find_prop(fep, "DeceleR_LowSpeed")["Value"]) * preset.decele_mult, 4
        )
        find_prop(fep, "PowerAfterBurnerR")["Value"] = preset.power_ab
        if preset.max_speed_ab_r is not None:
            find_prop(fep, "MaxSpeedAfterBurnerR")["Value"] = preset.max_speed_ab_r
        find_prop(fep, "AfterburnerWait")["Value"] = preset.afterburner_wait
        find_prop(fep, "ThrustMinWait")["Value"] = preset.thrust_min_wait
        if preset.thrust_max_wait is not None:
            find_prop(fep, "ThrustMaxWait")["Value"] = preset.thrust_max_wait

        # 3. Rotation speed curves, stick acceleration/damping & energy retention
        if preset.speed_rot_curve is not None:
            if len(preset.speed_rot_curve) != 9:
                raise ValueError("speed_rot_curve must contain 9 (X, Y, Z) tuples for SpeedRot1..9")
            for idx in range(1, 10):
                base_x, base_y, base_z = preset.speed_rot_curve[idx - 1]
                inner = find_prop(fep, f"SpeedRot{idx}")["Value"][0]["Value"]
                if lv_idx == 0:
                    inner["X"], inner["Y"], inner["Z"] = round(base_x, 3), round(base_y, 3), round(base_z, 3)
                else:
                    v0x, v0y, v0z = v_rot0[idx]
                    rx = max(0.90, float(inner["X"]) / max(1.0, v0x))
                    ry = max(0.90, float(inner["Y"]) / max(1.0, v0y))
                    rz = max(0.85, float(inner["Z"]) / max(1.0, v0z))
                    inner["X"] = round(base_x * rx, 3)
                    inner["Y"] = round(base_y * ry, 3)
                    inner["Z"] = round(base_z * rz, 3)
        else:
            for idx in range(1, 7):
                scale_fvector_prop(fep, f"SpeedRot{idx}", preset.rot_low_mid_mult)
            for idx in range(7, 10):
                scale_fvector_prop(fep, f"SpeedRot{idx}", preset.rot_high_mult)
        scale_fvector_prop(fep, "AddRotR", preset.add_rot_mult)
        scale_fvector_prop(fep, "DecRotR", preset.dec_rot_mult)
        if preset.input_rot_add is not None:
            inner = find_prop(fep, "InputRotAdd")["Value"][0]["Value"]
            inner["X"], inner["Y"], inner["Z"] = preset.input_rot_add
        if preset.input_rot_dec is not None:
            inner = find_prop(fep, "InputRotDec")["Value"][0]["Value"]
            inner["X"], inner["Y"], inner["Z"] = preset.input_rot_dec
        if preset.diff_nose_vel_low_mid is not None:
            for idx in range(0, 7):
                find_prop(fep, f"DiffNoseVelocityR{idx}")["Value"] = preset.diff_nose_vel_low_mid
        if preset.diff_nose_vel_high is not None:
            for idx in range(7, 10):
                find_prop(fep, f"DiffNoseVelocityR{idx}")["Value"] = preset.diff_nose_vel_high
        if preset.rot_grav_mult is not None:
            for idx in range(1, 10):
                scale_fvector_prop(fep, f"RotGravR{idx}", preset.rot_grav_mult)
        if preset.pitch_up_down_r is not None:
            find_prop(fep, "PitchUpDownR")["Value"] = preset.pitch_up_down_r
        find_prop(fep, "SpeedRollDownerR")["Value"] = round(
            float(find_prop(fep, "SpeedRollDownerR")["Value"]) * preset.roll_speed_loss_mult, 3
        )

        # 4. High-G Turn & PSM (Kulbit) optimization
        find_prop(fep, "DriftPitchRate")["Value"] = preset.high_g_pitch_rate
        find_prop(fep, "DriftYawRate")["Value"] = preset.high_g_yaw_rate
        find_prop(fep, "DriftRollRate")["Value"] = preset.high_g_roll_rate
        if preset.high_g_add_pitch_r is not None:
            find_prop(fep, "DriftAddPitchR")["Value"] = preset.high_g_add_pitch_r
        find_prop(fep, "DriftPostStallManeuverability")["Value"] = "Kulbit"
        find_prop(fep, "DriftPostStallManeuverSpeedEnd")["Value"] = preset.psm_speed_end
        find_prop(fep, "DriftStartInputTime")["Value"] = preset.psm_start_input_time
        find_prop(fep, "DriftPitchRate_PSM")["Value"] = preset.psm_pitch_rate
        find_prop(fep, "DriftYawRate_PSM")["Value"] = preset.psm_yaw_rate
        find_prop(fep, "DriftRollRate_PSM")["Value"] = preset.psm_roll_rate
        find_prop(fep, "DriftSpeedDecR")["Value"] = preset.psm_speed_dec_r
        if preset.drift_speed_dec_max is not None:
            find_prop(fep, "DriftSpeedDecMax")["Value"] = preset.drift_speed_dec_max

        # 5. Armor & ammo
        find_prop(lv_fields, "MaxHealth")["Value"] = int(round(int(find_prop(lv_fields, "MaxHealth")["Value"]) * preset.health_mult))
        find_prop(lv_fields, "GunLoadCount")["Value"] = int(round(int(find_prop(lv_fields, "GunLoadCount")["Value"]) * preset.gun_mult))
        find_prop(lv_fields, "MainWeaponLoadCount")["Value"] = round_even(
            int(find_prop(lv_fields, "MainWeaponLoadCount")["Value"]) * preset.msl_mult
        )
        for sp_idx, sp_key in enumerate(("SPWeaponInfo1", "SPWeaponInfo2", "SPWeaponInfo3")):
            sp_fields = find_prop(lv_fields, sp_key)["Value"]
            if preset.sp_weapon_loads is not None and not keep_vanilla_spw:
                c1_0, c2_0, c1_30, c2_30 = preset.sp_weapon_loads[sp_idx]
                find_prop(sp_fields, "SpWeaponLoadCount1")["Value"] = round_even(c1_0 + t * (c1_30 - c1_0))
                find_prop(sp_fields, "SpWeaponLoadCount2")["Value"] = round_even(c2_0 + t * (c2_30 - c2_0))
            else:
                for cnt_key in ("SpWeaponLoadCount1", "SpWeaponLoadCount2"):
                    orig_c = int(find_prop(sp_fields, cnt_key)["Value"])
                    if orig_c > 0:
                        find_prop(sp_fields, cnt_key)["Value"] = round_even(orig_c * preset.spw_mult)
        find_prop(lv_fields, "FlareLoadCount")["Value"] = int(find_prop(lv_fields, "FlareLoadCount")["Value"]) + preset.flare_add

        # 6. Hangar stat bars (clamped 1..99)
        for g_key, g_add in (
            ("GraphSpeed", preset.graph_speed_add),
            ("GraphMobility", preset.graph_mobility_add),
            ("GraphStability", preset.graph_stability_add),
            ("GraphDefense", preset.graph_defense_add),
            ("GraphAirToAir", preset.graph_a2a_add),
            ("GraphAirToGround", preset.graph_a2g_add),
        ):
            orig_g = int(find_prop(lv_fields, g_key)["Value"])
            find_prop(lv_fields, g_key)["Value"] = min(99, max(1, orig_g + g_add))

    return out


def summarize(data: dict[str, Any], label: str) -> None:
    row = data["Exports"][0]["Table"]["Data"][0]["Value"]
    spw = [find_prop(row, f"SpWeaponID{i}")["Value"] for i in (1, 2, 3)]
    lp = find_prop(row, "LevelParameter")["Value"]
    print(f"=== {label} (SPW={spw}) ===")
    for i in (0, 1, 15, 30):
        lv = lp[i]["Value"]
        fep = find_prop(lv, "FlightEnginePlayerParameter")["Value"]
        sr5 = find_prop(fep, "SpeedRot5")["Value"][0]["Value"]
        sp1 = find_prop(lv, "SPWeaponInfo1")["Value"]
        sp2 = find_prop(lv, "SPWeaponInfo2")["Value"]
        sp3 = find_prop(lv, "SPWeaponInfo3")["Value"]
        print(
            f"  Lv{i:02d}: SpeedMax={find_prop(fep,'SpeedMax')['Value']} Break={find_prop(fep,'SpeedBreak')['Value']} "
            f"Acc={find_prop(fep,'AcceleR')['Value']} Dec={find_prop(fep,'DeceleR')['Value']} "
            f"Rot5=({sr5['X']},{sr5['Y']},{sr5['Z']}) PSM_End={find_prop(fep,'DriftPostStallManeuverSpeedEnd')['Value']} "
            f"HP={find_prop(lv,'MaxHealth')['Value']} Gun={find_prop(lv,'GunLoadCount')['Value']} "
            f"Msl={find_prop(lv,'MainWeaponLoadCount')['Value']} "
            f"SP1={find_prop(sp1,'SpWeaponLoadCount1')['Value']}/{find_prop(sp1,'SpWeaponLoadCount2')['Value']} "
            f"SP2={find_prop(sp2,'SpWeaponLoadCount1')['Value']}/{find_prop(sp2,'SpWeaponLoadCount2')['Value']} "
            f"SP3={find_prop(sp3,'SpWeaponLoadCount1')['Value']}/{find_prop(sp3,'SpWeaponLoadCount2')['Value']} "
            f"Flare={find_prop(lv,'FlareLoadCount')['Value']} "
            f"Gr=({find_prop(lv,'GraphSpeed')['Value']},{find_prop(lv,'GraphMobility')['Value']},{find_prop(lv,'GraphStability')['Value']},{find_prop(lv,'GraphDefense')['Value']})"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate tuned YF-29 DT_PlayerParameter_PP0026_su47 JSON.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT), help="Vanilla DT_Param_su47.json path")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output tuned JSON path")
    parser.add_argument("--preset", choices=tuple(PRESETS.keys()), default="yf29_durandal", help="Tuning preset")
    parser.add_argument("--keep-vanilla-spw", action="store_true", help="Keep vanilla SAAM/UGB/HPAA instead of YF-29 SPW loadout")
    args = parser.parse_args()

    in_path = Path(args.input)
    out_path = Path(args.output)
    preset = PRESETS[args.preset]

    vanilla = json.loads(in_path.read_text(encoding="utf-8"))
    tuned = apply_preset(vanilla, preset, keep_vanilla_spw=args.keep_vanilla_spw)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(tuned, indent=2, ensure_ascii=False), encoding="utf-8")

    summarize(vanilla, "VANILLA Su-47")
    summarize(tuned, f"YF-29 M2 ({preset.name})")
    print(f"[DONE] Wrote tuned JSON -> {out_path} ({out_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
