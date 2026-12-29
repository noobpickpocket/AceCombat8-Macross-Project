--[[
  YF29FlightControl - Dynamic F <-> G <-> B Flight Physics, Full-Speed PSM,
                      Transform Aero-Brake, Hover Assists & Ground-Crash Immunity (v3.32-T3.1)

  Features:
    1. Verified live runtime parameter swapping on LivePlayerPlane + 0x2c28
       (AceFlightEnginePlayerParameter, 0x3f8 bytes, verified against reflected offsets
       and 4-field F-form runtime invariants before any write ever occurs).
    2. Full-speed Kulbit PSM in BOTH G & B forms at ANY speed (0 ~ 9999 km/h, unit-proof ratio scaling).
    3. Distinct Yaw & Handling feel:
       - F (Fighter)  : 100% untouched bit-exact baseline (6500 km/h).
       - G (GERWALK)  : 3650 km/h high-speed half-transform assault, 0 km/h zero-stall hover,
                        Yaw slightly quicker than F (~1.2x, YawRateStdNrm=0.68), sweeping power-slide drift.
       - B (Battroid) : 3050 km/h super-robot high-mobility melee/gunfight mecha, 0 km/h absolute hover,
                        ultra-snappy mecha action-game Yaw pivot (YawRateStdNrm=1.0, Yaw up to 950,
                        high AddRotR/DecRotR for instant start & dead-stop turnaround!), dramatic whip-drift.
    4. Unmistakable "Transform Aero-Brake" deceleration feel on EVERY F->G and G->B transition
       (dynamically dips SpeedMax/ThrustMaxWait/DeceleR relative to entry speed so you genuinely
       feel the legs/airframe bite the air at 1400, 3000, or 6000 km/h!).
    5. G & B Ground / Sea / Obstacle Crash Immunity (any speed, even 3650 km/h vertical plunge!):
       - Predictive downward + forward + angled-dive traces + sea-level guard.
       - Activates temporary impact invincibility & MinHealth floor ONLY during imminent terrain
         contact (preserving normal enemy missile/gun combat damage!), restores any crash HP loss,
         and performs clean surface-normal skim/bounce deflection so you NEVER explode or clip under map.
]]

local M = {}

local LOG_TAG = "[YF29Flight]"

local FORM_F = 0
local FORM_G = 1
local FORM_B = 2
local FORM_NAMES = { [FORM_F] = "Fighter (F)", [FORM_G] = "GERWALK (G)", [FORM_B] = "Battroid (B)" }

-- Verified AC8 LivePlayerPlane runtime struct base offset (GamerNameRenderTexture=0x2260, SkinComplition=0x3a98)
local FE_PARAM_BASE_OFFSET      = 0x2c28
local EXPECTED_GAMER_TEX_OFFSET = 0x2260
local EXPECTED_SKIN_COMP_OFFSET = 0x3a98
local EXPECTED_EMBLEM_OFFSET    = 0x3aa0

-- Reference Lv00 YF-29 F-form DataTable values (DT_PlayerParameter_PP0026_su47_YF29_M2.json)
local F_DT = {
    SpeedBreak                     = 6800.0,
    SpeedMax                       = 6500.0,
    SpeedCruise                    = 600.0,
    SpeedCruiseCorrectMin          = 450.0,
    SpeedBuffet                    = 195.0,
    SpeedStall                     = 135.0,
    SpeedMin                       = 115.0,
    AcceleR                        = 3.9,
    DeceleR                        = 6.3825,
    DeceleR_LowSpeed               = 6.3825,
    ThrustMinWait                  = 1.4,
    AfterburnerWait                = 0.95,
    ThrustMaxWait                  = 15.5,
    PowerAfterBurnerR              = 1.38,
    MaxSpeedAfterBurnerR           = 1.1818,
    SpeedUpperR                    = 0.5,
    SpeedDownerR                   = -0.4,
    SpeedRollDownerR               = 2.25,
    BuffetRotX                     = 0.1,
    BuffetRotY                     = 0.2,
    RotStallR                      = 5.0,
    PitchUpDownR                   = 0.75,
    AddRotR                        = { 3.9, 4.875, 4.875 },
    DecRotR                        = { 5.2, 5.2, 5.2 },
    InputRotAdd                    = { 2.2, 2.7, 2.0 },
    InputRotDec                    = { 1.5, 1.1, 1.25 },
    YawRateStdNrm                  = 0.58,
    SpeedGraph0                    = 0.0,
    SpeedGraph1                    = 135.0,
    SpeedGraph2                    = 195.0,
    SpeedGraph3                    = 600.0,
    SpeedGraph4                    = 1600.0,
    SpeedGraph5                    = 3000.0,
    SpeedGraph6                    = 4800.0,
    SpeedGraph7                    = 5500.0,
    SpeedGraph8                    = 5930.0,
    SpeedGraph9                    = 6500.0,
    DiffNoseVelocityR0             = 10.0,
    DiffNoseVelocityR1             = 10.0,
    DiffNoseVelocityR2             = 10.0,
    DiffNoseVelocityR3             = 10.0,
    DiffNoseVelocityR4             = 10.0,
    DiffNoseVelocityR5             = 10.0,
    DiffNoseVelocityR6             = 10.0,
    DiffNoseVelocityR7             = 9.5,
    DiffNoseVelocityR8             = 9.5,
    DiffNoseVelocityR9             = 9.5,
    SpeedRot0                      = { 0.0, 0.0, 0.0 },
    SpeedRot1                      = { 245.0, 85.0, 185.0 },
    SpeedRot2                      = { 340.0, 155.0, 225.0 },
    SpeedRot3                      = { 415.0, 195.0, 255.0 },
    SpeedRot4                      = { 435.0, 210.0, 270.0 },
    SpeedRot5                      = { 430.0, 208.0, 270.0 },
    SpeedRot6                      = { 405.0, 198.0, 260.0 },
    SpeedRot7                      = { 375.0, 185.0, 248.0 },
    SpeedRot8                      = { 345.0, 172.0, 235.0 },
    SpeedRot9                      = { 310.0, 155.0, 215.0 },
    RotGravR0                      = { 0.0, 0.0, 0.0 },
    RotGravR1                      = { 27.3, 3.9, 0.0 },
    RotGravR2                      = { 23.4, 3.12, 0.0 },
    RotGravR3                      = { 15.6, 1.56, 0.0 },
    RotGravR4                      = { 15.6, 1.56, 0.0 },
    RotGravR5                      = { 15.6, 1.56, 0.0 },
    RotGravR6                      = { 15.6, 1.56, 0.0 },
    RotGravR7                      = { 15.6, 1.56, 0.0 },
    RotGravR8                      = { 15.6, 1.56, 0.0 },
    RotGravR9                      = { 11.7, 0.78, 0.0 },
    DriftStartInputTime            = 0.22,
    DriftSpeedMinStart             = 100.0,
    DriftSpeedEnd                  = 150.0,
    DriftStopDiffRadian            = 2.5,
    DriftAddPitchR                 = 0.028,
    DriftPitchRate                 = 0.58,
    DriftYawRate                   = 0.78,
    DriftRollRate                  = 4.2,
    DriftPitchRate_PSM             = 5.8,
    DriftYawRate_PSM               = 1.9,
    DriftRollRate_PSM              = 5.2,
    DriftRadDecR                   = 5.0,
    DriftSpeedDecR                 = 135.0,
    DriftSpeedDecR_LowSpeed        = 60.0,
    DriftSpeedDecMax               = 6500.0,
    DriftPostStallManeuverability  = 2,
    DriftPostStallManeuverSpeedEnd = 2500.0,
}

-- Managed field list: kind = 1 (float32), 2 (FVector 3x float64), 4 (uint8 enum)
local MANAGED_FIELDS = {
    { name = "SpeedBreak",                     kind = 1, mode = "speed_max" },
    { name = "SpeedMax",                       kind = 1, mode = "speed_max" },
    { name = "SpeedCruise",                    kind = 1, mode = "speed" },
    { name = "SpeedCruiseCorrectMin",          kind = 1, mode = "speed" },
    { name = "SpeedBuffet",                    kind = 1, mode = "speed" },
    { name = "SpeedStall",                     kind = 1, mode = "speed" },
    { name = "SpeedMin",                       kind = 1, mode = "speed" },
    { name = "AcceleR",                        kind = 1, mode = "ratio" },
    { name = "DeceleR",                        kind = 1, mode = "ratio" },
    { name = "DeceleR_LowSpeed",               kind = 1, mode = "ratio" },
    { name = "ThrustMinWait",                  kind = 1, mode = "ratio" },
    { name = "AfterburnerWait",                kind = 1, mode = "ratio" },
    { name = "ThrustMaxWait",                  kind = 1, mode = "ratio" },
    { name = "PowerAfterBurnerR",              kind = 1, mode = "ratio" },
    { name = "MaxSpeedAfterBurnerR",           kind = 1, mode = "ratio" },
    { name = "SpeedUpperR",                    kind = 1, mode = "ratio" },
    { name = "SpeedDownerR",                   kind = 1, mode = "ratio" },
    { name = "SpeedRollDownerR",               kind = 1, mode = "ratio" },
    { name = "BuffetRotX",                     kind = 1, mode = "ratio" },
    { name = "BuffetRotY",                     kind = 1, mode = "ratio" },
    { name = "RotStallR",                      kind = 1, mode = "ratio" },
    { name = "PitchUpDownR",                   kind = 1, mode = "ratio" },
    { name = "AddRotR",                        kind = 2, mode = "ratio" },
    { name = "DecRotR",                        kind = 2, mode = "ratio" },
    { name = "InputRotAdd",                    kind = 2, mode = "ratio" },
    { name = "InputRotDec",                    kind = 2, mode = "ratio" },
    { name = "YawRateStdNrm",                  kind = 1, mode = "ratio" },
    { name = "SpeedGraph0",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph1",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph2",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph3",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph4",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph5",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph6",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph7",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph8",                    kind = 1, mode = "speed" },
    { name = "SpeedGraph9",                    kind = 1, mode = "speed" },
    { name = "DiffNoseVelocityR0",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR1",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR2",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR3",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR4",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR5",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR6",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR7",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR8",             kind = 1, mode = "ratio" },
    { name = "DiffNoseVelocityR9",             kind = 1, mode = "ratio" },
    { name = "SpeedRot0",                      kind = 2, mode = "rot" },
    { name = "SpeedRot1",                      kind = 2, mode = "rot" },
    { name = "SpeedRot2",                      kind = 2, mode = "rot" },
    { name = "SpeedRot3",                      kind = 2, mode = "rot" },
    { name = "SpeedRot4",                      kind = 2, mode = "rot" },
    { name = "SpeedRot5",                      kind = 2, mode = "rot" },
    { name = "SpeedRot6",                      kind = 2, mode = "rot" },
    { name = "SpeedRot7",                      kind = 2, mode = "rot" },
    { name = "SpeedRot8",                      kind = 2, mode = "rot" },
    { name = "SpeedRot9",                      kind = 2, mode = "rot" },
    { name = "RotGravR0",                      kind = 2, mode = "grav" },
    { name = "RotGravR1",                      kind = 2, mode = "grav" },
    { name = "RotGravR2",                      kind = 2, mode = "grav" },
    { name = "RotGravR3",                      kind = 2, mode = "grav" },
    { name = "RotGravR4",                      kind = 2, mode = "grav" },
    { name = "RotGravR5",                      kind = 2, mode = "grav" },
    { name = "RotGravR6",                      kind = 2, mode = "grav" },
    { name = "RotGravR7",                      kind = 2, mode = "grav" },
    { name = "RotGravR8",                      kind = 2, mode = "grav" },
    { name = "RotGravR9",                      kind = 2, mode = "grav" },
    { name = "DriftStartInputTime",            kind = 1, mode = "ratio" },
    -- Use unit-proof "ratio" mode for all Drift speed thresholds so whether AC8 stores them
    -- in m/s or km/h internally, scaling relative to live F-form snapshot is ALWAYS 100% exact!
    { name = "DriftSpeedMinStart",             kind = 1, mode = "ratio" },
    { name = "DriftSpeedEnd",                  kind = 1, mode = "ratio" },
    { name = "DriftStopDiffRadian",            kind = 1, mode = "ratio" },
    { name = "DriftAddPitchR",                 kind = 1, mode = "ratio" },
    { name = "DriftPitchRate",                 kind = 1, mode = "ratio" },
    { name = "DriftYawRate",                   kind = 1, mode = "ratio" },
    { name = "DriftRollRate",                  kind = 1, mode = "ratio" },
    { name = "DriftPitchRate_PSM",             kind = 1, mode = "ratio" },
    { name = "DriftYawRate_PSM",               kind = 1, mode = "ratio" },
    { name = "DriftRollRate_PSM",              kind = 1, mode = "ratio" },
    { name = "DriftRadDecR",                   kind = 1, mode = "ratio" },
    { name = "DriftSpeedDecR",                 kind = 1, mode = "ratio" },
    { name = "DriftSpeedDecR_LowSpeed",        kind = 1, mode = "ratio" },
    { name = "DriftSpeedDecMax",               kind = 1, mode = "ratio" },
    { name = "DriftPostStallManeuverability",  kind = 4, mode = "byte" },
    { name = "DriftPostStallManeuverSpeedEnd", kind = 1, mode = "ratio" },
}

local function log(msg)
    print(string.format("%s %s\n", LOG_TAG, tostring(msg)))
end

local function is_valid(obj)
    if obj == nil then return false end
    local ok, v = pcall(function() return obj:IsValid() end)
    return ok and v == true
end

local function safe_addr(obj)
    if not is_valid(obj) then return 0 end
    local ok, a = pcall(function() return obj:GetAddress() end)
    return (ok and type(a) == "number") and a or 0
end

local function clamp(v, lo, hi)
    if v < lo then return lo end
    if v > hi then return hi end
    return v
end

local function smoothstep(t)
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)
end

local function lerp(a, b, t)
    return a + (b - a) * t
end

local function load_config()
    local cfg = {
        enabled            = true,
        gerwalkSpeedMax    = 3650.0,
        battroidSpeedMax   = 3050.0,
        transformBrake     = 1.0,
        hoverCruiseHold    = true,
        hoverSnapBrake     = true,
        hoverAutoLevelRoll = true,
        hoverAutoLevelSpdG = 480.0,
        hoverAutoLevelSpdB = 650.0,
        hoverAutoLevelRate = 1.0,
        crashImmunity      = true,
    }
    local src = debug.getinfo(1, "S").source
    local dir = src and src:match("^@(.*[\\/])")
    if not dir then return cfg end
    local f = io.open(dir .. "../YF29TransformConfig.ini", "r")
    if not f then return cfg end
    for line in f:lines() do
        local clean = line:gsub(";.*$", ""):match("^%s*(.-)%s*$")
        if clean ~= "" then
            local k, v = clean:match("^([%w_]+)%s*=%s*(.+)$")
            if k and v then
                local n = tonumber(v:match("^%s*(.-)%s*$"))
                if n ~= nil then
                    if k == "EnableFlightControl" then cfg.enabled = (n ~= 0)
                    elseif k == "GerwalkSpeedMax" then cfg.gerwalkSpeedMax = clamp(n, 1200.0, 5500.0)
                    elseif k == "BattroidSpeedMax" then cfg.battroidSpeedMax = clamp(n, 800.0, 4800.0)
                    elseif k == "TransformBrakeAssist" then cfg.transformBrake = clamp(n, 0.0, 2.0)
                    elseif k == "HoverCruiseHold" then cfg.hoverCruiseHold = (n ~= 0)
                    elseif k == "HoverSnapBrake" then cfg.hoverSnapBrake = (n ~= 0)
                    elseif k == "HoverAutoLevelRoll" then cfg.hoverAutoLevelRoll = (n ~= 0)
                    elseif k == "HoverAutoLevelSpeedG" then cfg.hoverAutoLevelSpdG = clamp(n, 80.0, 1200.0)
                    elseif k == "HoverAutoLevelSpeedB" then cfg.hoverAutoLevelSpdB = clamp(n, 80.0, 1400.0)
                    elseif k == "HoverAutoLevelRate" then cfg.hoverAutoLevelRate = clamp(n, 0.1, 2.5)
                    elseif k == "CrashImmunityGB" then cfg.crashImmunity = (n ~= 0)
                    end
                end
            end
        end
    end
    f:close()
    return cfg
end

local CFG = load_config()

-- ============================================================================
-- G & B Target Profiles (DT units; scaled via live F-form snapshot ratios)
-- ============================================================================
local function build_gerwalk_dt()
    local vmax = CFG.gerwalkSpeedMax
    local s = vmax / 3650.0
    return {
        -- High-speed half-transform assault (3650 km/h) + 0 km/h zero-stall hover + ANY-SPEED PSM
        SpeedBreak                     = vmax + 300.0,
        SpeedMax                       = vmax,
        SpeedCruise                    = 420.0,
        SpeedCruiseCorrectMin          = 0.0,
        SpeedBuffet                    = 0.0,
        SpeedStall                     = 0.0,
        SpeedMin                       = 0.0,
        AcceleR                        = 6.2,
        DeceleR                        = 15.0,
        DeceleR_LowSpeed               = 18.5,
        ThrustMinWait                  = 0.65,
        AfterburnerWait                = 0.45,
        ThrustMaxWait                  = 5.2,
        PowerAfterBurnerR              = 1.95,
        MaxSpeedAfterBurnerR           = 1.14,
        SpeedUpperR                    = 0.18,
        SpeedDownerR                   = -0.15,
        SpeedRollDownerR               = 1.00,
        BuffetRotX                     = 0.0,
        BuffetRotY                     = 0.0,
        RotStallR                      = 0.0,
        PitchUpDownR                   = 0.88,
        AddRotR                        = { 6.2, 8.5, 5.4 },
        DecRotR                        = { 6.6, 9.0, 6.0 },
        InputRotAdd                    = { 2.5, 3.8, 2.0 },
        InputRotDec                    = { 1.7, 3.0, 1.4 },
        -- Smoothly quicker Yaw than F-form (F = 0.58 -> G = 0.76)
        YawRateStdNrm                  = 0.76,
        SpeedGraph0                    = 0.0,
        SpeedGraph1                    = 180.0 * s,
        SpeedGraph2                    = 400.0 * s,
        SpeedGraph3                    = 850.0 * s,
        SpeedGraph4                    = 1400.0 * s,
        SpeedGraph5                    = 2000.0 * s,
        SpeedGraph6                    = 2600.0 * s,
        SpeedGraph7                    = 3100.0 * s,
        SpeedGraph8                    = 3450.0 * s,
        SpeedGraph9                    = vmax,
        -- Crisp hover tracking (0~400), sweeping Macross GERWALK power-slide drift (850~3650)
        DiffNoseVelocityR0             = 8.8,
        DiffNoseVelocityR1             = 7.8,
        DiffNoseVelocityR2             = 6.6,
        DiffNoseVelocityR3             = 4.8,
        DiffNoseVelocityR4             = 4.2,
        DiffNoseVelocityR5             = 4.2,
        DiffNoseVelocityR6             = 4.5,
        DiffNoseVelocityR7             = 4.8,
        DiffNoseVelocityR8             = 5.0,
        DiffNoseVelocityR9             = 5.2,
        -- SpeedRot (X=Pitch, Y=Yaw, Z=Roll):
        -- G-form Yaw tuned ~1.45x~1.55x F-form (clearly quicker than F, never twitchy; includes smooth native 0 km/h yaw!)
        SpeedRot0                      = { 320.0, 360.0, 170.0 },
        SpeedRot1                      = { 365.0, 355.0, 190.0 },
        SpeedRot2                      = { 415.0, 345.0, 220.0 },
        SpeedRot3                      = { 455.0, 330.0, 240.0 },
        SpeedRot4                      = { 465.0, 315.0, 250.0 },
        SpeedRot5                      = { 445.0, 295.0, 245.0 },
        SpeedRot6                      = { 420.0, 275.0, 235.0 },
        SpeedRot7                      = { 395.0, 255.0, 225.0 },
        SpeedRot8                      = { 365.0, 235.0, 215.0 },
        SpeedRot9                      = { 340.0, 220.0, 205.0 },
        -- Zero gravity nose-drop while hovering (0~180 km/h), light buoyant feel at speed
        RotGravR0                      = { 0.0, 0.0, 0.0 },
        RotGravR1                      = { 0.0, 0.0, 0.0 },
        RotGravR2                      = { 3.0, 0.4, 0.0 },
        RotGravR3                      = { 5.0, 0.5, 0.0 },
        RotGravR4                      = { 5.0, 0.5, 0.0 },
        RotGravR5                      = { 5.0, 0.5, 0.0 },
        RotGravR6                      = { 5.0, 0.5, 0.0 },
        RotGravR7                      = { 5.0, 0.5, 0.0 },
        RotGravR8                      = { 5.0, 0.5, 0.0 },
        RotGravR9                      = { 3.8, 0.25, 0.0 },
        -- FULL-SPEED UNLIMITED KULBIT PSM (works at ANY speed from 0 km/h to 9999 km/h!)
        DriftStartInputTime            = 0.05,
        DriftSpeedMinStart             = -150.0,
        DriftSpeedEnd                  = -200.0,
        DriftStopDiffRadian            = 6.28,
        DriftAddPitchR                 = 0.085,
        DriftPitchRate                 = 0.46,
        DriftYawRate                   = 0.62,
        DriftRollRate                  = 3.8,
        DriftPitchRate_PSM             = 6.8,
        DriftYawRate_PSM               = 3.2,
        DriftRollRate_PSM              = 5.0,
        DriftRadDecR                   = 4.2,
        DriftSpeedDecR                 = 85.0,
        DriftSpeedDecR_LowSpeed        = 18.0,
        DriftSpeedDecMax               = 9999.0,
        DriftPostStallManeuverability  = 2,
        DriftPostStallManeuverSpeedEnd = 9999.0,
    }
end

local function build_battroid_dt()
    local vmax = CFG.battroidSpeedMax
    local s = vmax / 3050.0
    return {
        -- Super-robot high-mobility melee/gunfight Battroid (3050 km/h) + 0 km/h absolute hover + ANY-SPEED PSM
        SpeedBreak                     = vmax + 300.0,
        SpeedMax                       = vmax,
        SpeedCruise                    = 240.0,
        SpeedCruiseCorrectMin          = 0.0,
        SpeedBuffet                    = 0.0,
        SpeedStall                     = 0.0,
        SpeedMin                       = 0.0,
        AcceleR                        = 8.2,
        DeceleR                        = 19.5,
        DeceleR_LowSpeed               = 24.0,
        ThrustMinWait                  = 0.35,
        AfterburnerWait                = 0.25,
        ThrustMaxWait                  = 3.5,
        PowerAfterBurnerR              = 2.45,
        MaxSpeedAfterBurnerR           = 1.28,
        SpeedUpperR                    = 0.02,
        SpeedDownerR                   = -0.02,
        SpeedRollDownerR               = 0.45,
        BuffetRotX                     = 0.0,
        BuffetRotY                     = 0.0,
        RotStallR                      = 0.0,
        PitchUpDownR                   = 0.98,
        -- Snappy mecha action-game Yaw acceleration & clean stop damping (dialed back ~35% for zero overspin!)
        AddRotR                        = { 7.5, 20.0, 5.4 },
        DecRotR                        = { 8.0, 19.0, 7.2 },
        InputRotAdd                    = { 2.6, 7.5, 2.0 },
        InputRotDec                    = { 2.0, 6.5, 1.8 },
        -- Full 100% unlocked Yaw authority for mecha-action pivot!
        YawRateStdNrm                  = 1.0,
        SpeedGraph0                    = 0.0,
        SpeedGraph1                    = 150.0 * s,
        SpeedGraph2                    = 350.0 * s,
        SpeedGraph3                    = 700.0 * s,
        SpeedGraph4                    = 1150.0 * s,
        SpeedGraph5                    = 1650.0 * s,
        SpeedGraph6                    = 2100.0 * s,
        SpeedGraph7                    = 2500.0 * s,
        SpeedGraph8                    = 2850.0 * s,
        SpeedGraph9                    = vmax,
        -- Dead-solid hover (0~350), controllable super-robot high-angle whip-tail drift at speed (700~3050)
        DiffNoseVelocityR0             = 9.5,
        DiffNoseVelocityR1             = 8.5,
        DiffNoseVelocityR2             = 7.0,
        DiffNoseVelocityR3             = 4.6,
        DiffNoseVelocityR4             = 4.2,
        DiffNoseVelocityR5             = 4.2,
        DiffNoseVelocityR6             = 4.4,
        DiffNoseVelocityR7             = 4.7,
        DiffNoseVelocityR8             = 5.0,
        DiffNoseVelocityR9             = 5.2,
        -- SpeedRot (X=Pitch, Y=Yaw, Z=Roll):
        -- Responsive mecha action-game Yaw (1350 native 0 km/h hover -> 860 mid -> 460 top, dialed ~35% calmer!)
        SpeedRot0                      = { 365.0, 1350.0, 155.0 },
        SpeedRot1                      = { 395.0, 1220.0, 168.0 },
        SpeedRot2                      = { 425.0, 1080.0, 185.0 },
        SpeedRot3                      = { 445.0,  960.0, 205.0 },
        SpeedRot4                      = { 455.0,  860.0, 220.0 },
        SpeedRot5                      = { 440.0,  740.0, 222.0 },
        SpeedRot6                      = { 420.0,  640.0, 218.0 },
        SpeedRot7                      = { 395.0,  560.0, 210.0 },
        SpeedRot8                      = { 375.0,  500.0, 200.0 },
        SpeedRot9                      = { 355.0,  460.0, 190.0 },
        -- Zero gravity nose-drop across entire 0~350 km/h hover band, near-weightless mecha flight
        RotGravR0                      = { 0.0, 0.0, 0.0 },
        RotGravR1                      = { 0.0, 0.0, 0.0 },
        RotGravR2                      = { 0.0, 0.0, 0.0 },
        RotGravR3                      = { 1.8, 0.18, 0.0 },
        RotGravR4                      = { 1.8, 0.18, 0.0 },
        RotGravR5                      = { 1.8, 0.18, 0.0 },
        RotGravR6                      = { 1.8, 0.18, 0.0 },
        RotGravR7                      = { 1.8, 0.18, 0.0 },
        RotGravR8                      = { 1.8, 0.18, 0.0 },
        RotGravR9                      = { 1.2, 0.10, 0.0 },
        -- FULL-SPEED UNLIMITED KULBIT PSM (0~9999 km/h) with calm, controllable High-G sensitivity!
        -- Remember: in AC8 FlightEngine, HIGHER DriftPitchRate/DriftYawRate = calmer, less twitchy High-G!
        DriftStartInputTime            = 0.06,
        DriftSpeedMinStart             = -150.0,
        DriftSpeedEnd                  = -200.0,
        DriftStopDiffRadian            = 6.28,
        DriftAddPitchR                 = 0.036,
        DriftPitchRate                 = 0.64,
        DriftYawRate                   = 0.72,
        DriftRollRate                  = 4.8,
        DriftPitchRate_PSM             = 5.5,
        DriftYawRate_PSM               = 3.6,
        DriftRollRate_PSM              = 5.0,
        DriftRadDecR                   = 3.6,
        DriftSpeedDecR                 = 65.0,
        DriftSpeedDecR_LowSpeed        = 8.0,
        DriftSpeedDecMax               = 9999.0,
        DriftPostStallManeuverability  = 2,
        DriftPostStallManeuverSpeedEnd = 9999.0,
    }
end

local G_DT = build_gerwalk_dt()
local B_DT = build_battroid_dt()

local S = {
    schemaReady        = false,
    schemaFailed       = false,
    fields             = nil,
    rollInputPropName  = nil,
    probeLogged        = false,
    sysLib             = nil,

    planeAddr          = 0,
    captured           = false,
    captureFailed      = false,
    origF              = nil,
    liveF              = nil,       -- F-form with improved High-G energy retention (zero 1-turn High-G stall!)
    liveG              = nil,
    liveB              = nil,
    speedUnit          = 1.0 / 3.6,

    appliedStateKey    = "INIT",
    writtenCache       = {},

    -- Transform Aero-Brake state (smooth native drag, no brutal speed slam!)
    lastActiveClip     = nil,
    brakeActive        = false,
    brakeEntryKmh      = 0.0,
    brakeTargetKmh     = 0.0,
    brakeReleaseUntil  = 0.0,
    brakeReleaseStart  = 0.0,
    brakeResultLogged  = false,
    readbackCheckAt    = 0.0,
    readbackDone       = false,
    writeErrLogged     = false,

    -- Fast 2-level DataTable mirror (Lv00 + active upgrade level = 15x faster than 31 levels, zero morph hitch!)
    dtOrigF            = nil,
    dtActiveIndices    = nil,
    dtAppliedForm      = FORM_F,
    dtSyncFailed       = false,
    dtLogDone          = false,

    -- Hover assist state (100% native AC8 120fps FlightEngine — zero LoopAsync SetFE rubber-banding!)
    rollIdleTime       = 0.0,
    injectedRollActive = false,
    hoverCruiseSmooth  = 420.0,
    setFeSigLogged     = false,

    -- Ground / Sea / Obstacle Crash Immunity state (zero-leak traces + altitude throttling!)
    crashShieldActive  = false,
    crashShieldUntil   = 0.0,
    crashSavedHp       = nil,
    crashPrevInvinc    = false,
    crashBounceCdUntil = 0.0,
    crashLogCount      = 0,
    nextTraceClock     = 0.0,
}

-- ============================================================================
-- Low-level verified float32 / float64 / uint8 read & write
-- ============================================================================
local function read_f32(plane, propName)
    return (string.unpack("<f", string.pack("<i4", plane[propName])))
end

local function write_f32(plane, propName, val)
    plane[propName] = string.unpack("<i4", string.pack("<f", val))
end

local function read_f64(plane, loName, hiName)
    return (string.unpack("<d", string.pack("<i4i4", plane[loName], plane[hiName])))
end

local function write_f64(plane, loName, hiName, val)
    local lo, hi = string.unpack("<i4i4", string.pack("<d", val))
    plane[loName] = lo
    plane[hiName] = hi
end

local function is_finite(x)
    return type(x) == "number" and x == x and x ~= math.huge and x ~= -math.huge
end

local function get_sys_lib()
    if is_valid(S.sysLib) then return S.sysLib end
    local ok, o = pcall(StaticFindObject, "/Script/Engine.Default__KismetSystemLibrary")
    if ok and is_valid(o) then
        S.sysLib = o
        return o
    end
    return nil
end

local function ensure_schema()
    if S.schemaReady then return true end
    if S.schemaFailed then return false end

    local ok, err = pcall(function()
        local planeCls = StaticFindObject("/Script/Live.LivePlayerPlane")
        local paramStruct = StaticFindObject("/Script/AceFlightEngine.AceFlightEnginePlayerParameter")
        assert(is_valid(planeCls) and is_valid(paramStruct), "Missing LivePlayerPlane or AceFlightEnginePlayerParameter reflection")

        local pOffsets = {}
        local inputProps = {}
        local collProps = {}
        planeCls:ForEachProperty(function(prop)
            local rawName = prop:GetFName():ToString()
            local low = rawName:lower()
            pOffsets[low] = prop:GetOffset_Internal()
            if low:find("input", 1, true) then
                inputProps[#inputProps + 1] = rawName
                if low == "inputroll" or low == "inputaileron" then
                    S.rollInputPropName = rawName
                end
            elseif low:find("envcoll", 1, true) or low:find("crash", 1, true) or low:find("invinc", 1, true) then
                collProps[#collProps + 1] = rawName
            end
        end)
        assert(
            pOffsets["gamernamerendertexture"] == EXPECTED_GAMER_TEX_OFFSET
                and pOffsets["skincomplition"] == EXPECTED_SKIN_COMP_OFFSET
                and pOffsets["emblemsetter"] == EXPECTED_EMBLEM_OFFSET,
            string.format("LivePlayerPlane layout mismatch (tex=%s, skin=%s, emb=%s)",
                tostring(pOffsets["gamernamerendertexture"]),
                tostring(pOffsets["skincomplition"]),
                tostring(pOffsets["emblemsetter"]))
        )

        if not S.probeLogged then
            S.probeLogged = true
            table.sort(inputProps)
            table.sort(collProps)
            log("LivePlayerPlane inputProps=[" .. table.concat(inputProps, ", ")
                .. "] collProps=[" .. table.concat(collProps, ", ") .. "]")
        end

        -- Probe SetFELocationAndRotation parameter signature once for diagnostics
        if not S.setFeSigLogged then
            S.setFeSigLogged = true
            pcall(function()
                local fn = StaticFindObject("/Script/Live.LivePlane:SetFELocationAndRotation")
                    or StaticFindObject("/Script/Live.LivePlayerPlane:SetFELocationAndRotation")
                if is_valid(fn) then
                    local params = {}
                    fn:ForEachProperty(function(p)
                        params[#params + 1] = p:GetFName():ToString()
                    end)
                    log("SetFELocationAndRotation params=[" .. table.concat(params, ", ") .. "]")
                end
            end)
        end

        local fOffsets = {}
        paramStruct:ForEachProperty(function(prop)
            fOffsets[prop:GetFName():ToString()] = prop:GetOffset_Internal()
        end)
        assert(
            fOffsets.SpeedBreak == 0x00 and fOffsets.SpeedMax == 0x04
                and fOffsets.SpeedCruise == 0x08 and fOffsets.SpeedStall == 0x1c,
            "AceFlightEnginePlayerParameter header offsets changed"
        )
        local vecStride = math.tointeger((fOffsets.SpeedRot1 - fOffsets.SpeedRot0) / 3)
        assert(vecStride == 8, "Unexpected FVector axis stride: " .. tostring(vecStride))

        local function reg_prop(cname, ptype, absOff)
            FName(cname)
            RegisterCustomProperty({
                Name = cname,
                Type = ptype,
                BelongsToClass = "/Script/Live.LivePlayerPlane",
                OffsetInternal = absOff,
            })
        end

        local fields = {}
        for _, spec in ipairs(MANAGED_FIELDS) do
            local off = assert(fOffsets[spec.name], "Missing param offset: " .. spec.name)
            local base = FE_PARAM_BASE_OFFSET + off
            if spec.kind == 1 then
                local p0 = "YF29FC_" .. spec.name
                reg_prop(p0, PropertyTypes.IntProperty, base)
                fields[spec.name] = { kind = 1, mode = spec.mode, p0 = p0 }
            elseif spec.kind == 4 then
                local p0 = "YF29FC_" .. spec.name
                reg_prop(p0, PropertyTypes.ByteProperty, base)
                fields[spec.name] = { kind = 4, mode = spec.mode, p0 = p0 }
            else
                local rec = { kind = 2, mode = spec.mode }
                local axes = { "X", "Y", "Z" }
                for j = 1, 3 do
                    local loName = "YF29FC_" .. spec.name .. axes[j] .. "L"
                    local hiName = "YF29FC_" .. spec.name .. axes[j] .. "H"
                    local aOff = base + (j - 1) * 8
                    reg_prop(loName, PropertyTypes.IntProperty, aOff)
                    reg_prop(hiName, PropertyTypes.IntProperty, aOff + 4)
                    rec["lo" .. j] = loName
                    rec["hi" .. j] = hiName
                end
                fields[spec.name] = rec
            end
        end
        S.fields = fields
    end)

    if ok then
        S.schemaReady = true
        return true
    else
        S.schemaFailed = true
        log("WARN: Dynamic flight control disabled (layout check failed): " .. tostring(err))
        return false
    end
end

local function read_field(plane, f)
    if f.kind == 1 then
        return read_f32(plane, f.p0)
    elseif f.kind == 4 then
        return plane[f.p0]
    else
        return {
            read_f64(plane, f.lo1, f.hi1),
            read_f64(plane, f.lo2, f.hi2),
            read_f64(plane, f.lo3, f.hi3),
        }
    end
end

local function write_field(plane, name, f, val)
    if f.kind == 1 then
        local prev = S.writtenCache[name]
        if prev ~= nil and math.abs(prev - val) < 1e-6 then return end
        write_f32(plane, f.p0, val)
        S.writtenCache[name] = val
    elseif f.kind == 4 then
        local iv = math.floor(val + 0.5)
        if S.writtenCache[name] == iv then return end
        plane[f.p0] = iv
        S.writtenCache[name] = iv
    else
        local prev = S.writtenCache[name]
        if prev ~= nil
            and math.abs(prev[1] - val[1]) < 1e-6
            and math.abs(prev[2] - val[2]) < 1e-6
            and math.abs(prev[3] - val[3]) < 1e-6 then
            return
        end
        write_f64(plane, f.lo1, f.hi1, val[1])
        write_f64(plane, f.lo2, f.hi2, val[2])
        write_f64(plane, f.lo3, f.hi3, val[3])
        if prev == nil then
            S.writtenCache[name] = { val[1], val[2], val[3] }
        else
            prev[1], prev[2], prev[3] = val[1], val[2], val[3]
        end
    end
end

local function build_live_profile(dtTbl, origF, speedUnit, speedMaxPartsMult, rotScale, gravScale)
    local out = {}
    for _, spec in ipairs(MANAGED_FIELDS) do
        local name = spec.name
        local target = dtTbl[name]
        local baseF = F_DT[name]
        local liveF = origF[name]
        if spec.kind == 4 then
            out[name] = target
        elseif spec.kind == 1 then
            if target == 0.0 then
                out[name] = 0.0
            elseif spec.mode == "speed" then
                out[name] = target * speedUnit
            elseif spec.mode == "speed_max" then
                out[name] = target * speedUnit * speedMaxPartsMult
            else
                if baseF ~= nil and math.abs(baseF) > 1e-6 then
                    out[name] = liveF * (target / baseF)
                else
                    out[name] = target
                end
            end
        else
            local vec = { 0.0, 0.0, 0.0 }
            if spec.mode == "rot" then
                for j = 1, 3 do
                    vec[j] = target[j] * rotScale[j]
                end
            elseif spec.mode == "grav" then
                vec[1] = target[1] * gravScale[1]
                vec[2] = target[2] * gravScale[2]
                vec[3] = 0.0
            else
                for j = 1, 3 do
                    if baseF ~= nil and math.abs(baseF[j]) > 1e-6 then
                        vec[j] = liveF[j] * (target[j] / baseF[j])
                    else
                        vec[j] = target[j]
                    end
                end
            end
            out[name] = vec
        end
    end
    return out
end

local function capture_f_baseline(plane)
    local pAddr = safe_addr(plane)
    if pAddr == 0 then return false end
    if S.planeAddr == pAddr then
        if S.captured then return true end
        if S.captureFailed then return false end
    else
        S.planeAddr = pAddr
        S.captured = false
        S.captureFailed = false
        S.origF = nil
        S.liveF = nil
        S.liveG = nil
        S.liveB = nil
        S.appliedStateKey = "INIT"
        S.writtenCache = {}
        S.lastActiveClip = nil
        S.brakeActive = false
        S.brakeEntryKmh = 0.0
        S.brakeReleaseUntil = 0.0
        S.brakeResultLogged = false
        S.readbackCheckAt = 0.0
        S.readbackDone = false
        S.writeErrLogged = false
        S.rollIdleTime = 0.0
        S.injectedRollActive = false
        S.crashShieldActive = false
        S.crashShieldUntil = 0.0
        S.crashSavedHp = nil
        S.crashPrevInvinc = false
        S.crashBounceCdUntil = 0.0
        S.crashLogCount = 0
        S.nextTraceClock = 0.0
    end

    if not ensure_schema() then return false end

    local okHp, maxHp = pcall(function() return plane:GetMaxHealth() end)
    if not (okHp and type(maxHp) == "number" and maxHp > 0.0) then
        return false
    end

    local okRead, vBreak, vMax, vCruise, vStall = pcall(function()
        return read_f32(plane, S.fields.SpeedBreak.p0),
               read_f32(plane, S.fields.SpeedMax.p0),
               read_f32(plane, S.fields.SpeedCruise.p0),
               read_f32(plane, S.fields.SpeedStall.p0)
    end)
    if not okRead then
        S.captureFailed = true
        log("WARN: Failed reading live FlightEnginePlayerParameter: " .. tostring(vBreak))
        return false
    end
    if (not is_finite(vMax)) or vMax <= 1.0 then
        return false
    end

    if not (is_finite(vBreak) and is_finite(vCruise) and is_finite(vStall)
        and vBreak > vMax
        and vMax > 500.0 and vMax < 3500.0
        and vCruise > 100.0 and vCruise < 400.0
        and vStall > 15.0 and vStall < 100.0) then
        S.captureFailed = true
        log(string.format("WARN: Runtime flight invariant rejected (Break=%.2f, Max=%.2f, Cruise=%.2f, Stall=%.2f)",
            tonumber(vBreak) or -1, tonumber(vMax) or -1, tonumber(vCruise) or -1, tonumber(vStall) or -1))
        return false
    end

    local origF = {}
    local okSnap, snapErr = pcall(function()
        for _, spec in ipairs(MANAGED_FIELDS) do
            local val = read_field(plane, S.fields[spec.name])
            if spec.kind == 1 then
                assert(is_finite(val), "Non-finite scalar: " .. spec.name)
            elseif spec.kind == 4 then
                assert(type(val) == "number", "Non-numeric byte: " .. spec.name)
            else
                assert(is_finite(val[1]) and is_finite(val[2]) and is_finite(val[3]), "Non-finite vector: " .. spec.name)
            end
            origF[spec.name] = val
        end
    end)
    if not okSnap then
        S.captureFailed = true
        log("WARN: Baseline snapshot failed: " .. tostring(snapErr))
        return false
    end

    local speedUnit = origF.SpeedCruise / F_DT.SpeedCruise
    local speedMaxPartsMult = clamp(origF.SpeedMax / (F_DT.SpeedMax * speedUnit), 0.40, 1.80)
    local rotScale = {
        origF.SpeedRot1[1] / F_DT.SpeedRot1[1],
        origF.SpeedRot1[2] / F_DT.SpeedRot1[2],
        origF.SpeedRot1[3] / F_DT.SpeedRot1[3],
    }
    local gravScale = {
        origF.RotGravR1[1] / F_DT.RotGravR1[1],
        origF.RotGravR1[2] / F_DT.RotGravR1[2],
        0.0,
    }

    -- Build liveF = exact Fighter baseline with fixed High-G energy retention
    -- (prevents a single F-form High-G pull from dumping speed straight into 135 km/h stall!)
    local liveF = {}
    for _, spec in ipairs(MANAGED_FIELDS) do
        local k = spec.name
        if spec.kind == 2 then
            local v = origF[k]
            liveF[k] = { v[1], v[2], v[3] }
        else
            liveF[k] = origF[k]
        end
    end
    liveF.DriftSpeedDecR          = origF.DriftSpeedDecR * (42.0 / F_DT.DriftSpeedDecR)
    liveF.DriftSpeedDecR_LowSpeed = origF.DriftSpeedDecR_LowSpeed * (18.0 / F_DT.DriftSpeedDecR_LowSpeed)
    liveF.SpeedRollDownerR        = origF.SpeedRollDownerR * (1.40 / F_DT.SpeedRollDownerR)
    liveF.DeceleR                 = origF.DeceleR * (4.60 / F_DT.DeceleR)
    liveF.DeceleR_LowSpeed        = origF.DeceleR_LowSpeed * (4.80 / F_DT.DeceleR_LowSpeed)

    S.origF = origF
    S.liveF = liveF
    S.speedUnit = speedUnit
    S.liveG = build_live_profile(G_DT, origF, speedUnit, speedMaxPartsMult, rotScale, gravScale)
    S.liveB = build_live_profile(B_DT, origF, speedUnit, speedMaxPartsMult, rotScale, gravScale)
    S.captured = true
    S.appliedStateKey = "INIT"
    S.writtenCache = {}

    log(string.format(
        "Captured F-form baseline v3.35 (SpeedMax=%.1f m/s [%.0f km/h], PSM_End_live=%.1f, Rot1=(%.2f,%.2f,%.2f)) -> F(NoHighGStall) / G(%.0f) / B(%.0f) READY!",
        vMax, vMax / speedUnit, origF.DriftPostStallManeuverSpeedEnd,
        origF.SpeedRot1[1], origF.SpeedRot1[2], origF.SpeedRot1[3],
        CFG.gerwalkSpeedMax, CFG.battroidSpeedMax
    ))
    return true
end

local function profile_for_form(form)
    if form == FORM_G then return S.liveG end
    if form == FORM_B then return S.liveB end
    return S.liveF or S.origF
end

local BLEND_VEC = { 0.0, 0.0, 0.0 }

local function apply_blended_profile(plane, profA, profB, alpha, dynOverrides)
    -- Self-heal: if AC8's engine overwrote 0x2c28 back to F-form (e.g. after SetFELocationAndRotation),
    -- invalidate writtenCache so all 84 fields are immediately refreshed!
    if S.writtenCache.SpeedMax ~= nil then
        local liveMax = read_f32(plane, S.fields.SpeedMax.p0)
        if math.abs(liveMax - S.writtenCache.SpeedMax) > 1.0 then
            S.writtenCache = {}
        end
    end

    for _, spec in ipairs(MANAGED_FIELDS) do
        local name = spec.name
        local f = S.fields[name]
        if spec.kind == 4 then
            local v = (alpha >= 0.5) and profB[name] or profA[name]
            if dynOverrides ~= nil and dynOverrides[name] ~= nil then v = dynOverrides[name] end
            write_field(plane, name, f, v)
        elseif spec.kind == 1 then
            local v
            if dynOverrides ~= nil and dynOverrides[name] ~= nil then
                v = dynOverrides[name]
            elseif alpha <= 0.0 then
                v = profA[name]
            elseif alpha >= 1.0 then
                v = profB[name]
            else
                v = lerp(profA[name], profB[name], alpha)
            end
            write_field(plane, name, f, v)
        else
            local va, vb = profA[name], profB[name]
            if alpha <= 0.0 then
                BLEND_VEC[1], BLEND_VEC[2], BLEND_VEC[3] = va[1], va[2], va[3]
            elseif alpha >= 1.0 then
                BLEND_VEC[1], BLEND_VEC[2], BLEND_VEC[3] = vb[1], vb[2], vb[3]
            else
                BLEND_VEC[1] = lerp(va[1], vb[1], alpha)
                BLEND_VEC[2] = lerp(va[2], vb[2], alpha)
                BLEND_VEC[3] = lerp(va[3], vb[3], alpha)
            end
            write_field(plane, name, f, BLEND_VEC)
        end
    end
end

local function safe_apply_profile(plane, profA, profB, alpha, dynOverrides)
    local okW, errW = pcall(apply_blended_profile, plane, profA, profB, alpha, dynOverrides)
    if (not okW) and (not S.writeErrLogged) then
        S.writeErrLogged = true
        log("ERROR in apply_blended_profile: " .. tostring(errW))
    end
    return okW
end

-- ============================================================================
-- Live DataTable Sync (DT_PlayerParameter_PP0026_su47 -> su47)
-- Keeps AC8's own DataTable row aligned with active form (F/G/B) so any native
-- engine re-copy or SetFELocationAndRotation NEVER reverts parameters to F-form!
-- ============================================================================
local DT_SU47_PATH = "/Game/Datatables/Player/Parameter/DT_PlayerParameter_PP0026_su47.DT_PlayerParameter_PP0026_su47"

local function sync_datatable_form(targetForm)
    if S.dtSyncFailed or S.dtAppliedForm == targetForm then return end
    local ok, err = pcall(function()
        local dt = StaticFindObject(DT_SU47_PATH)
        if not is_valid(dt) then return end
        local row = dt:FindRow("su47")
        if row == nil then return end
        local levels = row.LevelParameter
        if levels == nil then return end
        local nLv = levels:GetArrayNum()
        if nLv <= 0 then return end

        -- Fast targeted level list (Lv00 + Lv01 = Campaign/Standard; avoids 31*84 = 2604 synchronous writes!)
        if S.dtActiveIndices == nil then
            S.dtActiveIndices = (nLv >= 2) and { 1, 2 } or { 1 }
        end
        local idxs = S.dtActiveIndices

        -- Snapshot original F-form DataTable values once before modifying
        if S.dtOrigF == nil then
            local snap = {}
            for _, li in ipairs(idxs) do
                local fep = levels[li].FlightEnginePlayerParameter
                local rec = {}
                for _, spec in ipairs(MANAGED_FIELDS) do
                    local v = fep[spec.name]
                    if spec.kind == 2 then
                        rec[spec.name] = { v.X, v.Y, v.Z }
                    else
                        rec[spec.name] = v
                    end
                end
                snap[li] = rec
            end
            S.dtOrigF = snap
        end

        if targetForm == FORM_F then
            for _, li in ipairs(idxs) do
                local fep = levels[li].FlightEnginePlayerParameter
                local rec = S.dtOrigF[li]
                for _, spec in ipairs(MANAGED_FIELDS) do
                    local rv = rec[spec.name]
                    if spec.kind == 2 then
                        local v = fep[spec.name]
                        v.X, v.Y, v.Z = rv[1], rv[2], rv[3]
                    else
                        fep[spec.name] = rv
                    end
                end
                -- Keep F-form High-G energy retention fix aligned in DataTable too!
                fep.DriftSpeedDecR          = 42.0
                fep.DriftSpeedDecR_LowSpeed = 18.0
                fep.SpeedRollDownerR        = 1.40
                fep.DeceleR                 = 4.60
                fep.DeceleR_LowSpeed        = 4.80
            end
        else
            local dtTbl = (targetForm == FORM_B) and B_DT or G_DT
            for _, li in ipairs(idxs) do
                local fep = levels[li].FlightEnginePlayerParameter
                local rec = S.dtOrigF[li]
                for _, spec in ipairs(MANAGED_FIELDS) do
                    local tv = dtTbl[spec.name]
                    if spec.kind == 2 then
                        local v = fep[spec.name]
                        if spec.mode == "rot" and spec.name ~= "SpeedRot0" and F_DT[spec.name] ~= nil then
                            local fb = F_DT[spec.name]
                            local ov = rec[spec.name]
                            v.X = tv[1] * math.max(0.9, ov[1] / math.max(1.0, fb[1]))
                            v.Y = tv[2] * math.max(0.9, ov[2] / math.max(1.0, fb[2]))
                            v.Z = tv[3] * math.max(0.9, ov[3] / math.max(1.0, fb[3]))
                        else
                            v.X, v.Y, v.Z = tv[1], tv[2], tv[3]
                        end
                    else
                        fep[spec.name] = tv
                    end
                end
            end
        end
        S.dtAppliedForm = targetForm
        if not S.dtLogDone then
            S.dtLogDone = true
            log(string.format("Synced live DT_PlayerParameter_PP0026_su47 (%d active levels, fast mode) -> %s", #idxs, FORM_NAMES[targetForm]))
        end
    end)
    if not ok then
        S.dtSyncFailed = true
        log("WARN: Live DataTable sync skipped: " .. tostring(err))
    end
end

local function restore_raw_datatable_for_exit()
    if S.dtOrigF == nil or S.dtActiveIndices == nil then return end
    pcall(function()
        local dt = StaticFindObject(DT_SU47_PATH)
        if not is_valid(dt) then return end
        local row = dt:FindRow("su47")
        if row == nil then return end
        local levels = row.LevelParameter
        if levels == nil then return end
        for _, li in ipairs(S.dtActiveIndices) do
            local rec = S.dtOrigF[li]
            if rec ~= nil then
                local fep = levels[li].FlightEnginePlayerParameter
                for _, spec in ipairs(MANAGED_FIELDS) do
                    local rv = rec[spec.name]
                    if spec.kind == 2 then
                        local v = fep[spec.name]
                        v.X, v.Y, v.Z = rv[1], rv[2], rv[3]
                    else
                        fep[spec.name] = rv
                    end
                end
            end
        end
    end)
end

local function read_flight_state(plane)
    local spdKmh, throttle, brake, inPitchAnim, inRollAnim, inYaw, isPsm = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, false
    local vel = nil
    pcall(function()
        vel = plane:GetVelocity()
        if vel then
            spdKmh = math.sqrt(vel.X * vel.X + vel.Y * vel.Y + vel.Z * vel.Z) * 0.036
        end
        throttle    = clamp(plane.InputThrottle or 0.0, 0.0, 1.0)
        brake       = clamp(plane.InputBrake or 0.0, 0.0, 1.0)
        inPitchAnim = clamp(plane:GetInputAnimationPitch() or 0.0, -1.0, 1.0)
        inRollAnim  = clamp(plane:GetInputAnimationRoll() or 0.0, -1.0, 1.0)
        local rYaw = plane.InputRightYaw or 0.0
        local lYaw = plane.InputLeftYaw or 0.0
        inYaw = clamp(rYaw - lYaw, -1.0, 1.0)
        if math.abs(inYaw) < 0.02 then
            local aYaw = plane:GetInputAnimationYaw() or 0.0
            if math.abs(aYaw) > 0.02 then inYaw = clamp(aYaw, -1.0, 1.0) end
        end
        if plane.IsPostStallManeuver then
            isPsm = (plane:IsPostStallManeuver() == true)
        end
    end)
    return spdKmh, throttle, brake, inPitchAnim, inRollAnim, inYaw, isPsm, vel
end

-- ============================================================================
-- G & B Ground / Ocean / Obstacle Crash Immunity (Zero-Leak + Altitude Throttled!)
-- ============================================================================
local ZERO_COLOR   = { R = 0.0, G = 0.0, B = 0.0, A = 0.0 }
local REUSE_HIT    = { ImpactPoint = {}, ImpactNormal = {} }
local REUSE_START  = { X = 0.0, Y = 0.0, Z = 0.0 }
local REUSE_END    = { X = 0.0, Y = 0.0, Z = 0.0 }
local REUSE_IGNORE = {}
local REUSE_BOUNCE = { X = 0.0, Y = 0.0, Z = 0.0 }
local FC_REGISTRY  = debug and debug.getregistry and debug.getregistry() or nil

-- Pops UE4SS v4's leaked luaL_ref for out-table UFunction args (eliminates progressive stutter!)
local function call_trace_noleak(sys, fnName, outIdx, ...)
    local fn = sys[fnName]
    if not FC_REGISTRY then return fn(sys, ...) end
    local before = rawlen(FC_REGISTRY)
    local outTbl = select(outIdx, ...)
    local ok, res = pcall(fn, sys, ...)
    local top = rawlen(FC_REGISTRY)
    if top == before + 1 and type(outTbl) == "table" and rawequal(rawget(FC_REGISTRY, before + 1), outTbl) then
        rawset(FC_REGISTRY, before + 1, nil)
    end
    if not ok then error(res, 0) end
    return res
end

local function keep_weapons_enabled(plane)
    pcall(function()
        local gear = plane:GetGearDownRate()
        if type(gear) == "number" and gear <= 0.01 then
            if plane:IsWeaponSystemDisabled() then
                plane:DisableWeaponSystem(false)
            end
            if plane.bEnableWeaponInput ~= true then
                plane.bEnableWeaponInput = true
            end
        end
    end)
end

local function release_crash_shield(plane)
    if not S.crashShieldActive then return end
    S.crashShieldActive = false
    S.crashShieldUntil = 0.0
    S.crashSavedHp = nil
    if is_valid(plane) then
        pcall(function()
            if not S.crashPrevInvinc then
                if plane.SetIsInvincible then plane:SetIsInvincible(false) end
                plane.bIsInvincible = false
            end
            if plane.SetMinHealth then plane:SetMinHealth(0.0) end
        end)
    end
end

local function activate_crash_shield(plane, now)
    if not S.crashShieldActive then
        local curHp = nil
        local prevInv = false
        pcall(function()
            curHp = plane:GetHealth()
            prevInv = (plane.bIsInvincible == true)
        end)
        S.crashPrevInvinc = prevInv
        S.crashSavedHp = (type(curHp) == "number" and curHp > 0.0) and curHp or nil
        S.crashShieldActive = true
        pcall(function()
            if plane.SetIsInvincible then plane:SetIsInvincible(true) end
            plane.bIsInvincible = true
            if S.crashSavedHp ~= nil and plane.SetMinHealth then
                plane:SetMinHealth(math.max(1.0, S.crashSavedHp))
            end
        end)
    end
    S.crashShieldUntil = math.max(S.crashShieldUntil, now + 0.45)
end

local function update_crash_immunity(plane, now, dt, vel, isGBActive, gbLandingMode)
    if (not CFG.crashImmunity) or (not isGBActive) then
        release_crash_shield(plane)
        return
    end

    -- In G/B Landing Mode: keep crash-proof invincibility shield so slow/vertical touchdown NEVER explodes,
    -- but DISABLE upward bounce deflection so the mecha can touch down cleanly on the runway!
    if gbLandingMode then
        activate_crash_shield(plane, now)
        if S.crashSavedHp ~= nil then
            pcall(function()
                local hp = plane:GetHealth()
                if type(hp) == "number" and hp < S.crashSavedHp - 0.1 then
                    plane:ModifyHealth(S.crashSavedHp - hp, plane, false)
                end
            end)
        end
        return
    end

    local okPos, loc, rot = pcall(function()
        return plane:K2_GetActorLocation(), plane:K2_GetActorRotation()
    end)
    if not (okPos and loc and rot) then return end

    local vx = (vel and vel.X) or 0.0
    local vy = (vel and vel.Y) or 0.0
    local vz = (vel and vel.Z) or 0.0
    local speedCms = math.sqrt(vx * vx + vy * vy + vz * vz)

    local clearance = 520.0
    pcall(function()
        local b = plane.EnvCollisionBottomLengthFromCenterInMeter
        if type(b) == "number" and b > 1.0 then
            clearance = math.max(520.0, b * 100.0 + 180.0)
        end
    end)

    -- 1. Predict imminent ocean / ground / obstacle contact (up to 180 ms ahead — covers 3650 km/h vertical dives!)
    local dangerNow = false
    local needBounce = false
    local bounceNormalZ = 1.0

    -- Check A: Ocean / Sea-level floor (Z = 0 in AC8 maps; water meshes often have no trace collision!)
    local seaWarnZ = clearance + math.max(950.0, math.abs(math.min(0.0, vz)) * 0.22)
    if loc.Z <= seaWarnZ then
        dangerNow = true
        local nextZ = loc.Z + vz * math.max(dt, 0.032)
        if loc.Z < clearance or nextZ < clearance then
            needBounce = true
            REUSE_BOUNCE.X = loc.X
            REUSE_BOUNCE.Y = loc.Y
            REUSE_BOUNCE.Z = math.max(loc.Z, clearance + 90.0)
            bounceNormalZ = 1.0
        end
    end

    -- Check B: Zero-leak terrain/obstacle traces, smartly throttled at high altitude to eliminate CPU stutter!
    local isLowOrDiving = (loc.Z < 26000.0) or (vz < -5000.0) or S.crashShieldActive
    local doTraceNow = isLowOrDiving or (now >= S.nextTraceClock)
    if not isLowOrDiving and doTraceNow then
        S.nextTraceClock = now + 0.125 -- 8 Hz cheap LineTrace when high up in clear air
    end

    local sys = doTraceNow and get_sys_lib() or nil
    if is_valid(sys) then
        REUSE_IGNORE[1] = plane
        local function probe_ray(sx, sy, sz, ex, ey, ez, useSphere, radiusCm, imminentDist)
            REUSE_START.X, REUSE_START.Y, REUSE_START.Z = sx, sy, sz
            REUSE_END.X,   REUSE_END.Y,   REUSE_END.Z   = ex, ey, ez
            local okT, blocked
            if useSphere then
                okT, blocked = pcall(call_trace_noleak, sys, "SphereTraceSingle", 9,
                    plane, REUSE_START, REUSE_END, radiusCm,
                    0, false, REUSE_IGNORE, 0, REUSE_HIT, true, ZERO_COLOR, ZERO_COLOR, 0.0)
            else
                okT, blocked = pcall(call_trace_noleak, sys, "LineTraceSingle", 8,
                    plane, REUSE_START, REUSE_END,
                    0, false, REUSE_IGNORE, 0, REUSE_HIT, true, ZERO_COLOR, ZERO_COLOR, 0.0)
            end
            if okT and blocked == true and REUSE_HIT.ImpactPoint then
                local ip = REUSE_HIT.ImpactPoint
                local nrm = REUSE_HIT.ImpactNormal or { X = 0.0, Y = 0.0, Z = 1.0 }
                local dx, dy, dz = ip.X - loc.X, ip.Y - loc.Y, ip.Z - loc.Z
                local dist = math.sqrt(dx * dx + dy * dy + dz * dz)
                dangerNow = true
                if dist <= imminentDist then
                    local nx, ny, nz = nrm.X or 0.0, nrm.Y or 0.0, nrm.Z or 1.0
                    local nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
                    if nlen > 0.01 then nx, ny, nz = nx / nlen, ny / nlen, nz / nlen else nx, ny, nz = 0.0, 0.0, 1.0 end
                    needBounce = true
                    REUSE_BOUNCE.X = ip.X + nx * (clearance + 140.0)
                    REUSE_BOUNCE.Y = ip.Y + ny * (clearance + 140.0)
                    REUSE_BOUNCE.Z = ip.Z + nz * (clearance + 140.0)
                    bounceNormalZ = nz
                end
                return true
            end
            return false
        end

        -- Trace 1: Downward terrain check (fast LineTrace; Sphere only when low/diving)
        local downLen = clearance + math.max(950.0, math.abs(math.min(0.0, vz)) * 0.22)
        local downImminent = clearance + math.max(140.0, math.abs(math.min(0.0, vz)) * 0.06)
        probe_ray(loc.X, loc.Y, loc.Z + clearance * 0.5, loc.X, loc.Y, loc.Z - downLen, false, 0.0, downImminent)

        -- Trace 2: Forward velocity check (SphereTrace when low/diving, cheap LineTrace when high)
        if speedCms > 2200.0 then
            local invS = 1.0 / speedCms
            local dx, dy, dz = vx * invS, vy * invS, vz * invS
            local fwdLen = math.max(1400.0, speedCms * 0.20)
            local fwdImminent = clearance + math.max(280.0, speedCms * 0.06)
            probe_ray(loc.X, loc.Y, loc.Z, loc.X + dx * fwdLen, loc.Y + dy * fwdLen, loc.Z + dz * fwdLen,
                isLowOrDiving, 550.0, fwdImminent)
        end
    end

    if dangerNow then
        activate_crash_shield(plane, now)
    end

    -- 2. Deflect / cushion safely off terrain or water so you NEVER explode or clip through the floor
    if needBounce and now >= S.crashBounceCdUntil then
        S.crashBounceCdUntil = now + 0.055
        local pitch = rot.Pitch or rot.pitch or 0.0
        local yaw   = rot.Yaw or 0.0
        local roll  = rot.Roll or 0.0
        local newPitch = pitch
        if bounceNormalZ > 0.35 and pitch < 10.0 then
            -- Skim / bounce nose cleanly above horizon when hitting ground or ocean!
            newPitch = clamp(math.max(10.0, -pitch * 0.35), 10.0, 28.0)
        end
        pcall(function()
            plane:SetFELocationAndRotation(
                REUSE_BOUNCE,
                { pitch = newPitch, Pitch = newPitch, Yaw = yaw, Roll = roll * 0.5 },
                false, false, nil
            )
        end)
        keep_weapons_enabled(plane)
        if S.crashLogCount < 6 then
            S.crashLogCount = S.crashLogCount + 1
            log(string.format("Crash immunity cushion #%d (spd=%.0f km/h, alt=%.1f m, newPitch=%.1f deg)",
                S.crashLogCount, speedCms * 0.036, REUSE_BOUNCE.Z * 0.01, newPitch))
        end
    end

    -- 3. While crash-shield is active, guard HP against any stray terrain scrape damage, then release cleanly
    if S.crashShieldActive then
        if S.crashSavedHp ~= nil then
            pcall(function()
                local hp = plane:GetHealth()
                if type(hp) == "number" and hp < S.crashSavedHp - 0.1 then
                    plane:ModifyHealth(S.crashSavedHp - hp, plane, false)
                end
            end)
        end
        if now >= S.crashShieldUntil and (not dangerNow) then
            release_crash_shield(plane)
        end
    end
end

-- ============================================================================
-- Low-Speed Hover Roll Auto-Level Assist (Pure Native InputRoll — Zero Stutter!)
-- ============================================================================
local function clear_injected_roll(plane)
    if S.injectedRollActive and S.rollInputPropName ~= nil and is_valid(plane) then
        pcall(function() plane[S.rollInputPropName] = 0.0 end)
    end
    S.injectedRollActive = false
end

local function update_hover_roll_autolevel(plane, dt, form, spdKmh, throttle, inRollAnim, isPsm)
    if (not CFG.hoverAutoLevelRoll) or form == FORM_F or isPsm or S.rollInputPropName == nil then
        S.rollIdleTime = 0.0
        clear_injected_roll(plane)
        return
    end

    local maxSpd = (form == FORM_B) and CFG.hoverAutoLevelSpdB or CFG.hoverAutoLevelSpdG
    if spdKmh > maxSpd or math.abs(inRollAnim) > 0.07 then
        S.rollIdleTime = 0.0
        clear_injected_roll(plane)
        return
    end

    S.rollIdleTime = math.min(2.0, S.rollIdleTime + dt)
    if S.rollIdleTime < 0.22 then
        clear_injected_roll(plane)
        return
    end

    local okRot, rot = pcall(function() return plane:K2_GetActorRotation() end)
    if not (okRot and rot) then return end
    local pitch = rot.Pitch or rot.pitch or 0.0
    local roll  = rot.Roll or 0.0

    while roll > 180.0 do roll = roll - 360.0 end
    while roll < -180.0 do roll = roll + 360.0 end

    if math.abs(pitch) > 68.0 or math.abs(roll) < 2.0 or math.abs(roll) > 168.0 then
        clear_injected_roll(plane)
        return
    end

    local speedFade = smoothstep(clamp((maxSpd - spdKmh) / (maxSpd * 0.55), 0.0, 1.0))
    local cmd = clamp((-roll / 52.0) * CFG.hoverAutoLevelRate * speedFade, -0.42, 0.42)
    local okW = pcall(function() plane[S.rollInputPropName] = cmd end)
    if okW then
        S.injectedRollActive = true
    else
        S.rollInputPropName = nil
    end
end

local DYN_OVERRIDES = {}

local function update_gb_landing_assist(plane, now, dt, curForm, spdKmh, throttle, brake, vel)
    local onGnd = false
    pcall(function() onGnd = (plane:IsOnGround() == true) end)

    -- Disable zero-speed hover/cruise in G/B Landing Mode!
    -- Restore Fighter-identical landing approach speed floor so AC8's native runway touchdown
    -- NEVER stalls into a 0 km/h mid-air hover above the runway!
    DYN_OVERRIDES.SpeedMin = S.liveF.SpeedMin
    DYN_OVERRIDES.SpeedStall = S.liveF.SpeedStall
    DYN_OVERRIDES.SpeedBuffet = S.liveF.SpeedBuffet
    DYN_OVERRIDES.SpeedCruise = S.liveF.SpeedCruise
    DYN_OVERRIDES.SpeedCruiseCorrectMin = S.liveF.SpeedCruiseCorrectMin
    DYN_OVERRIDES.DeceleR = S.liveF.DeceleR
    DYN_OVERRIDES.DeceleR_LowSpeed = S.liveF.DeceleR_LowSpeed

    if not onGnd then
        return
    end

    -- Touched down on runway! If player is NOT pushing throttle to take off / go around,
    -- brake smoothly to 0 km/h so AC8's native StopPlane -> Resupply triggers reliably.
    if throttle < 0.35 then
        DYN_OVERRIDES.DeceleR = S.origF.DeceleR * (22.0 / F_DT.DeceleR)
        DYN_OVERRIDES.DeceleR_LowSpeed = S.origF.DeceleR_LowSpeed * (28.0 / F_DT.DeceleR_LowSpeed)
        pcall(function()
            plane.InputThrottle = 0.0
            plane.InputBrake = 1.0
        end)
    end
end

-- ============================================================================
-- Public Tick & Lifecycle (called by YF29Transform.lua)
-- ============================================================================
function M.tick(plane, now, dt, curForm, activeClip, clipAlpha, blocked, gbLandingMode)
    if (not CFG.enabled) or (not is_valid(plane)) then
        return
    end

    if not capture_f_baseline(plane) then
        return
    end

    if blocked then
        clear_injected_roll(plane)
        release_crash_shield(plane)
        if curForm == FORM_F and activeClip == nil and S.appliedStateKey ~= "F" then
            sync_datatable_form(FORM_F)
            S.writtenCache = {}
            safe_apply_profile(plane, S.liveF, S.liveF, 0.0, nil)
            S.appliedStateKey = "F"
        end
        return
    end

    -- Settled Fighter (F): apply F-form (with High-G energy retention fix) once and idle at 0 cost!
    if activeClip == nil and curForm == FORM_F then
        clear_injected_roll(plane)
        release_crash_shield(plane)
        S.brakeActive = false
        S.brakeReleaseUntil = 0.0
        S.lastActiveClip = nil
        if S.appliedStateKey ~= "F" then
            sync_datatable_form(FORM_F)
            S.writtenCache = {}
            safe_apply_profile(plane, S.liveF, S.liveF, 0.0, nil)
            S.appliedStateKey = "F"
            log("Active flight profile -> Fighter (F) (6500 km/h, High-G energy retention tuned).")
        end
        return
    end

    local spdKmh, throttle, brake, inPitchAnim, inRollAnim, inYaw, isPsm, vel = read_flight_state(plane)

    -- Clear scratch overrides
    DYN_OVERRIDES.SpeedMax = nil
    DYN_OVERRIDES.SpeedBreak = nil
    DYN_OVERRIDES.SpeedCruise = nil
    DYN_OVERRIDES.SpeedCruiseCorrectMin = nil
    DYN_OVERRIDES.SpeedStall = nil
    DYN_OVERRIDES.SpeedMin = nil
    DYN_OVERRIDES.SpeedBuffet = nil
    DYN_OVERRIDES.RotStallR = nil
    DYN_OVERRIDES.DeceleR = nil
    DYN_OVERRIDES.DeceleR_LowSpeed = nil
    DYN_OVERRIDES.ThrustMinWait = nil
    DYN_OVERRIDES.ThrustMaxWait = nil
    DYN_OVERRIDES.MaxSpeedAfterBurnerR = nil
    DYN_OVERRIDES.PowerAfterBurnerR = nil

    -- Ground / Ocean / Obstacle Crash Immunity is active across G, B, f2g, and g2b!
    -- When gbLandingMode == true, crash shield stays armed (zero explosion) while upward bounce is disabled!
    local isGBCrashProtected = (curForm == FORM_G or curForm == FORM_B or activeClip == "f2g" or activeClip == "g2b")
    update_crash_immunity(plane, now, dt, vel, isGBCrashProtected, gbLandingMode == true)

    if activeClip ~= nil then
        local fromForm, toForm
        if activeClip == "f2g" then
            fromForm, toForm = FORM_F, FORM_G
        elseif activeClip == "g2b" then
            fromForm, toForm = FORM_G, FORM_B
        else
            fromForm, toForm = FORM_B, FORM_F
        end

        local profA = profile_for_form(fromForm)
        local profB = profile_for_form(toForm)
        local eased = smoothstep(clipAlpha)

        -- Sync live DataTable row to target form on morph start so AC8 never reverts 0x2c28!
        if S.lastActiveClip ~= activeClip then
            S.lastActiveClip = activeClip
            S.brakeResultLogged = false
            sync_datatable_form(toForm)
            if (activeClip == "f2g" or activeClip == "g2b") and CFG.transformBrake > 0.01 then
                -- Gentle, controllable auto-deceleration (drops ~35% on F->G, ~40% on G->B; never brutal!)
                local dropRatio = (activeClip == "f2g")
                    and clamp(1.0 - 0.35 * CFG.transformBrake, 0.35, 0.92)
                    or  clamp(1.0 - 0.40 * CFG.transformBrake, 0.30, 0.92)
                local minFloor = (activeClip == "f2g") and 600.0 or 380.0
                local maxCap   = (activeClip == "f2g") and 2600.0 or 1950.0
                if spdKmh > minFloor + 120.0 then
                    S.brakeActive = true
                    S.brakeEntryKmh = spdKmh
                    S.brakeTargetKmh = clamp(spdKmh * dropRatio, minFloor, maxCap)
                    S.brakeReleaseStart = 0.0
                    S.brakeReleaseUntil = 0.0
                    log(string.format("Transform Auto-Decel engaged (%s): entry=%.0f km/h -> target=%.0f km/h",
                        activeClip, spdKmh, S.brakeTargetKmh))
                else
                    S.brakeActive = false
                end
            else
                S.brakeActive = false
            end
        end

        -- Stall-free thruster launch when transforming B -> F out of low-speed hover
        if activeClip == "b2f" and spdKmh < 320.0 then
            local lateE = smoothstep(clamp((clipAlpha - 0.45) / 0.55, 0.0, 1.0))
            DYN_OVERRIDES.SpeedStall  = lerp(profA.SpeedStall,  profB.SpeedStall,  lateE)
            DYN_OVERRIDES.SpeedMin    = lerp(profA.SpeedMin,    profB.SpeedMin,    lateE)
            DYN_OVERRIDES.SpeedBuffet = lerp(profA.SpeedBuffet, profB.SpeedBuffet, lateE)
            DYN_OVERRIDES.RotStallR   = lerp(profA.RotStallR,   profB.RotStallR,   lateE)
        end

        -- Smooth, moderate aerodynamic deceleration during f2g / g2b (NO brutal SetFE speed slam!)
        if S.brakeActive and (activeClip == "f2g" or activeClip == "g2b") then
            local wantSpdKmh = lerp(S.brakeEntryKmh, S.brakeTargetKmh, eased)
            local targetLiveMax = wantSpdKmh * S.speedUnit
            DYN_OVERRIDES.SpeedMax = targetLiveMax
            DYN_OVERRIDES.SpeedBreak = targetLiveMax + 150.0 * S.speedUnit
            DYN_OVERRIDES.SpeedCruise = math.min(targetLiveMax * 0.70, lerp(profA.SpeedCruise, profB.SpeedCruise, eased))
            DYN_OVERRIDES.SpeedCruiseCorrectMin = 0.0
            DYN_OVERRIDES.ThrustMinWait = S.origF.ThrustMinWait * (0.35 / F_DT.ThrustMinWait)
            DYN_OVERRIDES.ThrustMaxWait = S.origF.ThrustMaxWait * (0.90 / F_DT.ThrustMaxWait)
            DYN_OVERRIDES.MaxSpeedAfterBurnerR = S.origF.MaxSpeedAfterBurnerR * (1.0 / F_DT.MaxSpeedAfterBurnerR)
            DYN_OVERRIDES.PowerAfterBurnerR = S.origF.PowerAfterBurnerR * (0.75 / F_DT.PowerAfterBurnerR)
            DYN_OVERRIDES.DeceleR = S.origF.DeceleR * ((24.0 * CFG.transformBrake) / F_DT.DeceleR)
            DYN_OVERRIDES.DeceleR_LowSpeed = S.origF.DeceleR_LowSpeed * ((22.0 * CFG.transformBrake) / F_DT.DeceleR_LowSpeed)

            -- Gentle native brake assist while above target speed (without slamming to 600 km/h!)
            if spdKmh > S.brakeTargetKmh + 80.0 then
                local overW = clamp((spdKmh - S.brakeTargetKmh) / 1600.0, 0.30, 0.75) * CFG.transformBrake
                pcall(function()
                    plane.InputThrottle = math.min(throttle, 0.20)
                    plane.InputBrake = math.max(brake, clamp(overW, 0.0, 0.80))
                end)
            end
        end

        safe_apply_profile(plane, profA, profB, eased, DYN_OVERRIDES)
        S.appliedStateKey = "TRANS_" .. activeClip
        clear_injected_roll(plane)
        return
    end

    -- Settled GERWALK (G) or Battroid (B)
    sync_datatable_form(curForm)
    local prof = profile_for_form(curForm)
    local baseCruiseKmh = (curForm == FORM_B) and 240.0 or 420.0
    local holdBandKmh   = (curForm == FORM_B) and 480.0 or 360.0

    -- Smoothly release Transform Auto-Decel over 0.50s after morph lock
    if S.brakeActive then
        if S.brakeReleaseStart == 0.0 then
            S.brakeReleaseStart = now
            S.brakeReleaseUntil = now + 0.50
            if not S.brakeResultLogged then
                S.brakeResultLogged = true
                log(string.format("Transform Auto-Decel complete: entry=%.0f km/h -> locked=%.0f km/h (target=%.0f km/h)",
                    S.brakeEntryKmh, spdKmh, S.brakeTargetKmh))
            end
        end
        if now < S.brakeReleaseUntil then
            local relE = smoothstep(clamp((now - S.brakeReleaseStart) / 0.50, 0.0, 1.0))
            local targetLiveMax = math.min(prof.SpeedMax, S.brakeTargetKmh * S.speedUnit)
            local relMax = lerp(targetLiveMax, prof.SpeedMax, relE)
            DYN_OVERRIDES.SpeedMax = relMax
            DYN_OVERRIDES.SpeedBreak = relMax + 250.0 * S.speedUnit
            DYN_OVERRIDES.ThrustMaxWait = lerp(S.origF.ThrustMaxWait * (1.0 / F_DT.ThrustMaxWait), prof.ThrustMaxWait, relE)
            DYN_OVERRIDES.DeceleR = lerp(S.origF.DeceleR * ((20.0 * CFG.transformBrake) / F_DT.DeceleR), prof.DeceleR, relE)
        else
            S.brakeActive = false
            S.brakeReleaseStart = 0.0
            S.brakeReleaseUntil = 0.0
        end
    end
    S.lastActiveClip = nil

    -- G/B Runway Landing Mode: DISABLE zero-speed hover cruise so touchdown never stalls into mid-air float!
    if gbLandingMode == true then
        S.hoverCruiseSmooth = baseCruiseKmh
        update_gb_landing_assist(plane, now, dt, curForm, spdKmh, throttle, brake, vel)
    else
        -- Low-Speed Assist 1: Hands-free Hover Cruise Hold (0 km/h zero-stall float!)
        if CFG.hoverCruiseHold then
            local wantCruiseKmh = baseCruiseKmh
            if throttle < 0.12 and spdKmh < holdBandKmh then
                if brake > 0.25 or spdKmh < 95.0 then
                    wantCruiseKmh = 0.0
                else
                    wantCruiseKmh = clamp(spdKmh * 0.90, 0.0, baseCruiseKmh)
                end
            elseif throttle >= 0.12 then
                wantCruiseKmh = baseCruiseKmh
            end
            local rate = (wantCruiseKmh < S.hoverCruiseSmooth) and 14.0 or 5.0
            S.hoverCruiseSmooth = S.hoverCruiseSmooth + (wantCruiseKmh - S.hoverCruiseSmooth) * clamp(dt * rate, 0.0, 1.0)
            if S.hoverCruiseSmooth < 3.0 then S.hoverCruiseSmooth = 0.0 end
            DYN_OVERRIDES.SpeedCruise = S.hoverCruiseSmooth * S.speedUnit
            DYN_OVERRIDES.SpeedCruiseCorrectMin = 0.0
        end

        -- Low-Speed Assist 2: Snap-Brake Hover Lock
        if CFG.hoverSnapBrake and spdKmh < 450.0 and brake > 0.45 and throttle < 0.15 then
            local lowBoost = (spdKmh < 160.0) and 1.65 or 1.35
            DYN_OVERRIDES.DeceleR_LowSpeed = prof.DeceleR_LowSpeed * lowBoost
        end
    end

    safe_apply_profile(plane, prof, prof, 1.0, DYN_OVERRIDES)

    local formKey = (curForm == FORM_B) and "B" or "G"
    if S.appliedStateKey ~= formKey then
        S.appliedStateKey = formKey
        S.readbackCheckAt = now + 0.55
        S.readbackDone = false
        log(string.format("Active flight profile -> %s (SpeedMax=%.0f km/h, AnySpdPSM=ON, ZeroSpdYaw=ON, CrashImmunity=%s)",
            FORM_NAMES[curForm],
            (curForm == FORM_B) and CFG.battroidSpeedMax or CFG.gerwalkSpeedMax,
            tostring(CFG.crashImmunity)))
    elseif (not S.readbackDone) and S.readbackCheckAt > 0.0 and now >= S.readbackCheckAt then
        S.readbackDone = true
        pcall(function()
            local rbMax = read_f32(plane, S.fields.SpeedMax.p0)
            local rbMin = read_f32(plane, S.fields.SpeedMin.p0)
            local rbStall = read_f32(plane, S.fields.SpeedStall.p0)
            local rbRot4 = read_field(plane, S.fields.SpeedRot4)
            local rbYawStd = read_f32(plane, S.fields.YawRateStdNrm.p0)
            log(string.format("Live 0x2c28 readback (%s): SpeedMax=%.1f m/s [%.0f km/h], Min=%.1f, Stall=%.1f, YawStd=%.2f, Rot4=(%.2f,%.2f,%.2f)",
                FORM_NAMES[curForm], rbMax, rbMax / S.speedUnit, rbMin, rbStall, rbYawStd, rbRot4[1], rbRot4[2], rbRot4[3]))
        end)
    end

    -- Low-Speed Assist 3: Smooth Native Low-Speed Roll Auto-Level (zero SetFE rubber-banding!)
    update_hover_roll_autolevel(plane, dt, curForm, spdKmh, throttle, inRollAnim, isPsm)
end

function M.reset_for_map()
    restore_raw_datatable_for_exit()
    S.sysLib = nil
    S.planeAddr = 0
    S.captured = false
    S.captureFailed = false
    S.origF = nil
    S.liveF = nil
    S.liveG = nil
    S.liveB = nil
    S.appliedStateKey = "INIT"
    S.writtenCache = {}
    S.lastActiveClip = nil
    S.brakeActive = false
    S.brakeEntryKmh = 0.0
    S.brakeTargetKmh = 0.0
    S.brakeReleaseStart = 0.0
    S.brakeReleaseUntil = 0.0
    S.brakeResultLogged = false
    S.readbackCheckAt = 0.0
    S.readbackDone = false
    S.writeErrLogged = false
    S.dtOrigF = nil
    S.dtActiveIndices = nil
    S.dtAppliedForm = FORM_F
    S.dtSyncFailed = false
    S.dtLogDone = false
    S.rollIdleTime = 0.0
    S.injectedRollActive = false
    S.hoverCruiseSmooth = 420.0
    S.crashShieldActive = false
    S.crashShieldUntil = 0.0
    S.crashSavedHp = nil
    S.crashPrevInvinc = false
    S.crashBounceCdUntil = 0.0
    S.crashLogCount = 0
    S.nextTraceClock = 0.0
end

return M
