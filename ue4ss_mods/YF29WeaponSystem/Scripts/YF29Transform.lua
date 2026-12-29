--[[
  YF29Transform - Plan 2 Seamless F <-> G <-> B Transformation + Stage T2 Combat Driver (v3.30-T2)
  Features:
    1. Seamless F <-> G <-> B transformation on SK_YF29_Transform with 4-engine afterburner alignment
       and smooth single-stage continuous camera tracking.
    2. Macross 30 Pure Aerial Hover Dynamic Pose BlendSpace (G: mg290_63/13/14/15/16, B: mb290_63/36/46/37/38/39)
       driven by live speed, throttle/brake acceleration, and lateral bank/turn rate (zero ground walking!).
    3. DX Chogokin Leg Micro-Missile Bays (G & B forms ONLY when 6AAM selected/fired):
       - Both upper & lower pods swivel in the SAME direction around shin lateral pin to stay dead-horizontal
         with the aircraft fuselage, while both rear-hinged covers open 100 deg with black openings facing forward.
       - Relocates 6AAM 12-missile salvos to erupt directly from all 4 horizontally-rotated shin pods!
    4. GUN (we_290) Auto-Aiming Enemy Tracker (Option 1: auto-tracks locked target whenever inside firing cone):
       - Raises gunpod into M30 aerial shooting stance (mg290_64 / mb290_91), rotates entire right-arm chain
         around BN_r_kata shoulder pivot + head look-at to track enemy lead point, adds firing recoil, and
         aligns live AC8 GUN bullets & muzzle origin directly to the aimed we_290 barrel tip!
]]

local poses = require("yf29_transform_poses")
local okHover, hover = pcall(require, "yf29_hover_poses")
if not (okHover and type(hover) == "table" and hover.clips) then
    hover = nil
end
local okFlight, flightCtrl = pcall(require, "YF29FlightControl")
if not (okFlight and type(flightCtrl) == "table" and type(flightCtrl.tick) == "function") then
    flightCtrl = nil
end
local okRep, replayRec = pcall(require, "YF29ReplayTransform")
if not (okRep and type(replayRec) == "table" and type(replayRec.record) == "function") then
    print(string.format("[YF29Transform] WARN: YF29ReplayTransform unavailable: %s\n", tostring(replayRec)))
    replayRec = nil
end

local M = {}

local LOG_TAG = "[YF29Transform]"
local TRANSFORM_MESH_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SK_YF29_Transform.SK_YF29_Transform"
local GUN_BULLET_SPEED = 222222.0
local SIXAAM_INIT_SPEED = 16000.0

local FORM_F = 0
local FORM_G = 1
local FORM_B = 2
local FORM_NAMES = { [FORM_F] = "Fighter (F)", [FORM_G] = "GERWALK (G)", [FORM_B] = "Battroid (B)" }

local DONOR_MESH_FIELDS = {
    "PlaneBodyMesh",
    "RefuelOffMesh",
    "RefuelOnMesh",
    "SWP2",
    "LandingGearOffMesh",
    "LandingGearOnMesh",
}

local CAM_FIELDS = {
    "NeutralCameraLocation",
    "LookAroundCameraLocation",
    "EnemyFocusCameraLocation",
}

local VAPOR_VFX_FIELDS = {
    "WingOverVaporInstances",
    "WingSurfaceVaporInstances",
    "ShoulderVaporInstances",
    "WingOverVaporHighGTurnInstances",
    "VaporConeInstances",
    "WingTipVaporInstances",
    "HeatDistortionInstances",
}

local BURNER_VFX_FIELDS = {
    "AfterburnerInstances",
    "ABMaxInstances",
}

-- Bone name -> 1-based index lookup in poses.bones
local BONE_IDX = {}
for i, bn in ipairs(poses.bones) do
    BONE_IDX[bn] = i
end

-- Right upper-arm ball joint (BN_r_nino_02) through gunpod & fingers.
-- Keeps shoulder armor (BN_r_kata, BN_r_nino, BN_r_kata_cover) cleanly anchored!
local RIGHT_ARM_NAMES = {
    "BN_r_nino_02", "BN_r_nino_03",
    "BN_r_ude", "BN_r_te", "BN_r_te_02", "BN_r_buki_fix",
    "BN_r_yubi00", "BN_r_yubi01", "BN_r_yubi02", "BN_r_yubi03", "BN_r_yubi04",
}
-- Left arm chain (including BN_tate shield!) so Battroid gracefully guards with left arm when aiming one-handed
local LEFT_ARM_NAMES = {
    "BN_l_nino_02", "BN_l_nino_03",
    "BN_l_ude", "BN_tate", "BN_l_te", "BN_l_te_02",
    "BN_l_yubi00", "BN_l_yubi01", "BN_l_yubi02", "BN_l_yubi03", "BN_l_yubi04",
}
local HEAD_LOOK_NAMES = {
    "BN_kubi", "BN_atama", "BN_l_tuno", "BN_r_tuno", "BN_l_tuno2", "BN_r_tuno2",
}

local RIGHT_ARM_IDXS, LEFT_ARM_IDXS, HEAD_LOOK_IDXS = {}, {}, {}
for _, n in ipairs(RIGHT_ARM_NAMES) do if BONE_IDX[n] then RIGHT_ARM_IDXS[#RIGHT_ARM_IDXS + 1] = BONE_IDX[n] end end
for _, n in ipairs(LEFT_ARM_NAMES)  do if BONE_IDX[n] then LEFT_ARM_IDXS[#LEFT_ARM_IDXS + 1]   = BONE_IDX[n] end end
for _, n in ipairs(HEAD_LOOK_NAMES) do if BONE_IDX[n] then HEAD_LOOK_IDXS[#HEAD_LOOK_IDXS + 1] = BONE_IDX[n] end end

local IDX_R_KATA = BONE_IDX["BN_r_nino_02"]
local IDX_L_KATA = BONE_IDX["BN_l_nino_02"]
local IDX_R_BUKI = BONE_IDX["BN_r_buki_fix"]
local IDX_KUBI   = BONE_IDX["BN_kubi"]
local FOOT_SOLE_IDXS = {}
for _, fn in ipairs({ "BN_l_kakato_cover", "BN_r_kakato_cover", "BN_l_tsume_cover", "BN_r_tsume_cover" }) do
    if BONE_IDX[fn] then FOOT_SOLE_IDXS[#FOOT_SOLE_IDXS + 1] = BONE_IDX[fn] end
end
local FOOT_SOLE_PAD_CM = 32.0

-- Parent -> child rigid arm hierarchy links enforced after component-space blending
-- Guarantees 0.00 mm wrist/hand/elbow/shield separation in ALL hover poses, aims & recoil!
local ARM_RIGID_LINKS = {
    { "BN_l_nino_02", "BN_l_nino_03" },
    { "BN_l_nino_03", "BN_l_ude" },
    { "BN_l_ude",     "BN_tate" },
    { "BN_l_ude",     "BN_l_te" },
    { "BN_l_te",      "BN_l_te_02" },
    { "BN_l_te",      "BN_l_yubi00" },
    { "BN_l_te",      "BN_l_yubi01" },
    { "BN_l_te",      "BN_l_yubi02" },
    { "BN_l_te",      "BN_l_yubi03" },
    { "BN_l_te",      "BN_l_yubi04" },
    { "BN_r_nino_02", "BN_r_nino_03" },
    { "BN_r_nino_03", "BN_r_ude" },
    { "BN_r_ude",     "BN_r_te" },
    { "BN_r_te",      "BN_r_te_02" },
    { "BN_r_te",      "BN_r_buki_fix" },
    { "BN_r_te",      "BN_r_yubi00" },
    { "BN_r_te",      "BN_r_yubi01" },
    { "BN_r_te",      "BN_r_yubi02" },
    { "BN_r_te",      "BN_r_yubi03" },
    { "BN_r_te",      "BN_r_yubi04" },
}

-- Parent -> child rigid leg hierarchy links enforced after component-space hover blending
-- Guarantees 0.00 mm hip/thigh/knee/shin/ankle/foot separation across ALL G/B hover blends!
local LEG_RIGID_LINKS = {
    { "BN_l_momo",     "BN_l_momo_cover" },
    { "BN_l_momo",     "BN_l_momo_02" },
    { "BN_l_momo_02",  "BN_l_momo_03" },
    { "BN_l_momo_02",  "BN_l_sune" },
    { "BN_l_sune",     "BN_l_hiza" },
    { "BN_l_sune",     "BN_l_asi" },
    { "BN_l_asi",      "BN_l_kakato" },
    { "BN_l_kakato",   "BN_l_kakato_cover" },
    { "BN_l_asi",      "BN_l_tsume" },
    { "BN_l_tsume",    "BN_l_tsume_cover" },
    { "BN_l_sune",     "BN_l_air_break" },
    { "BN_l_sune",     "BN_l_air_break_cover" },
    { "BN_l_sune",     "BN_l_air_break2" },
    { "BN_l_sune",     "BN_l_air_break2_cover" },
    { "BN_r_momo",     "BN_r_momo_cover" },
    { "BN_r_momo",     "BN_r_momo_02" },
    { "BN_r_momo_02",  "BN_r_momo_03" },
    { "BN_r_momo_02",  "BN_r_sune" },
    { "BN_r_sune",     "BN_r_hiza" },
    { "BN_r_sune",     "BN_r_asi" },
    { "BN_r_asi",      "BN_r_kakato" },
    { "BN_r_kakato",   "BN_r_kakato_cover" },
    { "BN_r_asi",      "BN_r_tsume" },
    { "BN_r_tsume",    "BN_r_tsume_cover" },
    { "BN_r_sune",     "BN_r_air_break" },
    { "BN_r_sune",     "BN_r_air_break_cover" },
    { "BN_r_sune",     "BN_r_air_break2" },
    { "BN_r_sune",     "BN_r_air_break2_cover" },
}

-- Precompute exact parent-local rest offsets for G and B from hover clips (zero runtime drift!)
local function build_rigid_link_offsets(refFrame, pairList)
    if refFrame == nil or pairList == nil then return nil end
    local out = {}
    for _, pair in ipairs(pairList) do
        local pi, ci = BONE_IDX[pair[1]], BONE_IDX[pair[2]]
        if pi and ci then
            local po, co = (pi - 1) * 7, (ci - 1) * 7
            local dx = refFrame[co + 1] - refFrame[po + 1]
            local dy = refFrame[co + 2] - refFrame[po + 2]
            local dz = refFrame[co + 3] - refFrame[po + 3]
            -- Rotate (child - parent) by inverse of parent quaternion (-qx, -qy, -qz, qw)
            local qx, qy, qz, qw = -refFrame[po + 4], -refFrame[po + 5], -refFrame[po + 6], refFrame[po + 7]
            local tx = 2.0 * (qy * dz - qz * dy)
            local ty = 2.0 * (qz * dx - qx * dz)
            local tz = 2.0 * (qx * dy - qy * dx)
            local lx = dx + qw * tx + (qy * tz - qz * ty)
            local ly = dy + qw * ty + (qz * tx - qx * tz)
            local lz = dz + qw * tz + (qx * ty - qy * tx)
            out[#out + 1] = { pi = pi, ci = ci, lx = lx, ly = ly, lz = lz }
        end
    end
    return out
end

local ARM_LINKS_G = (hover and hover.clips and hover.clips.g_idle) and build_rigid_link_offsets(hover.clips.g_idle[1], ARM_RIGID_LINKS) or nil
local ARM_LINKS_B = (hover and hover.clips and hover.clips.b_idle) and build_rigid_link_offsets(hover.clips.b_idle[1], ARM_RIGID_LINKS) or nil
local LEG_LINKS_G = (hover and hover.clips and hover.clips.g_idle) and build_rigid_link_offsets(hover.clips.g_idle[1], LEG_RIGID_LINKS) or nil
local LEG_LINKS_B = (hover and hover.clips and hover.clips.b_idle) and build_rigid_link_offsets(hover.clips.b_idle[1], LEG_RIGID_LINKS) or nil
local IDX_SE1    = BONE_IDX["BN_se1"]
local IDX_SE2    = BONE_IDX["BN_se2"]
local IDX_SE3    = BONE_IDX["BN_se3"]
local IDX_L_CAN  = BONE_IDX["BN_l_cannon"]
local IDX_R_CAN  = BONE_IDX["BN_r_cannon"]

local TURRET_PART_NAMES = {
    "BN_se3",
    "BN_l_can_huta", "BN_l_can_huta2", "BN_l_can_naka", "BN_l_cannon",
    "BN_r_can_huta", "BN_r_can_huta2", "BN_r_can_naka", "BN_r_cannon",
}
local TURRET_PARTS = {}
for _, tn in ipairs(TURRET_PART_NAMES) do
    if BONE_IDX[tn] then
        local slideX = 0.0
        if tn == "BN_l_can_huta" or tn == "BN_r_can_huta" then
            slideX = -59.1
        elseif tn == "BN_l_can_huta2" or tn == "BN_r_can_huta2" then
            slideX = 22.5
        elseif tn == "BN_l_cannon" or tn == "BN_r_cannon" then
            slideX = 242.2
        end
        TURRET_PARTS[#TURRET_PARTS + 1] = {
            name = tn,
            idx = BONE_IDX[tn],
            slideX = slideX,
        }
    end
end

local DX_BAY_SPECS = {
    { sune = "BN_l_sune", pod = "BN_l_air_break",  cov = "BN_l_air_break_cover",  sideUE = -1.0, isLower = false },
    { sune = "BN_l_sune", pod = "BN_l_air_break2", cov = "BN_l_air_break2_cover", sideUE = -1.0, isLower = true  },
    { sune = "BN_r_sune", pod = "BN_r_air_break",  cov = "BN_r_air_break_cover",  sideUE =  1.0, isLower = false },
    { sune = "BN_r_sune", pod = "BN_r_air_break2", cov = "BN_r_air_break2_cover", sideUE =  1.0, isLower = true  },
}
for _, sp in ipairs(DX_BAY_SPECS) do
    sp.suneIdx = BONE_IDX[sp.sune]
    sp.podIdx  = BONE_IDX[sp.pod]
    sp.covIdx  = BONE_IDX[sp.cov]
end

local LEG_LAUNCH_PODS = {
    { podIdx = BONE_IDX["BN_l_air_break"],  sideUE = -1.0, pitchBias =  6.0 },
    { podIdx = BONE_IDX["BN_r_air_break"],  sideUE =  1.0, pitchBias =  6.0 },
    { podIdx = BONE_IDX["BN_l_air_break2"], sideUE = -1.0, pitchBias = -4.0 },
    { podIdx = BONE_IDX["BN_r_air_break2"], sideUE =  1.0, pitchBias = -4.0 },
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

local atan2 = math.atan2 or math.atan

-- Pure Lua Hamilton quaternion helpers (x, y, z, w) matching UE5 FQuat
local function qnorm(qx, qy, qz, qw)
    local len = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
    if len < 1e-12 then return 0.0, 0.0, 0.0, 1.0 end
    local inv = 1.0 / len
    return qx * inv, qy * inv, qz * inv, qw * inv
end

local function qmul(ax, ay, az, aw, bx, by, bz, bw)
    return
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz
end

local function qrot(qx, qy, qz, qw, vx, vy, vz)
    local tx = 2.0 * (qy * vz - qz * vy)
    local ty = 2.0 * (qz * vx - qx * vz)
    local tz = 2.0 * (qx * vy - qy * vx)
    return
        vx + qw * tx + (qy * tz - qz * ty),
        vy + qw * ty + (qz * tx - qx * tz),
        vz + qw * tz + (qx * ty - qy * tx)
end

local function qaxis(ax, ay, az, rad)
    local s = math.sin(rad * 0.5)
    local c = math.cos(rad * 0.5)
    return ax * s, ay * s, az * s, c
end

local function qfrom_to(ux, uy, uz, vx, vy, vz)
    local dot = clamp(ux * vx + uy * vy + uz * vz, -1.0, 1.0)
    if dot > 0.999999 then
        return 0.0, 0.0, 0.0, 1.0
    end
    if dot < -0.999999 then
        -- 180 deg fallback around Z or Y
        local ax, ay, az = -uy, ux, 0.0
        local l = math.sqrt(ax * ax + ay * ay)
        if l < 1e-4 then ax, ay, az = 0.0, 1.0, 0.0; l = 1.0 end
        return ax / l, ay / l, az / l, 0.0
    end
    local cx = uy * vz - uz * vy
    local cy = uz * vx - ux * vz
    local cz = ux * vy - uy * vx
    return qnorm(cx, cy, cz, 1.0 + dot)
end

local function qslerp_id(qx, qy, qz, qw, t)
    if qw < 0.0 then
        qx, qy, qz, qw = -qx, -qy, -qz, -qw
    end
    local halfAng = math.acos(clamp(qw, -1.0, 1.0))
    local s = math.sin(halfAng)
    if s < 1e-5 then
        return qnorm(qx * t, qy * t, qz * t, 1.0)
    end
    local newHalf = halfAng * t
    local ns = math.sin(newHalf) / s
    return qx * ns, qy * ns, qz * ns, math.cos(newHalf)
end

local function load_config()
    local cfg = {
        keyboardKey = "T",
        gamepadKey = "Gamepad_LeftThumbstick",
        duration = 0.85,
        tCamBreatheBack = 220.0,
        gCamBack = 850.0,
        gCamUp = 340.0,
        gCamSide = 0.0,
        bCamBack = 1250.0,
        bCamUp = 440.0,
        bCamSide = 0.0,
        legOffX = -145.0,
        legOffY = 0.0,
        legOffZ = -18.0,
        wingOffX = -258.0,
        wingOffY = 65.0,
        wingOffZ = 0.9,
        -- Stage T2 tuning
        hoverEnabled = true,
        gunAutoAimEnabled = true,
        gunAimMaxRangeM = 6000.0,
        legBayCoverDeg = 100.0,
        legBayPopCm = 14.0,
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
                v = v:match("^%s*(.-)%s*$")
                local n = tonumber(v)
                if k == "KeyboardKey" and v ~= "" then
                    cfg.keyboardKey = v
                elseif k == "GamepadKey" then
                    cfg.gamepadKey = (v:upper() == "NONE" or v == "") and nil or v
                elseif k == "TransformDuration" and n and n >= 0.25 and n <= 4.0 then
                    cfg.duration = n
                elseif k == "TransformCamBreatheBack" and n then cfg.tCamBreatheBack = clamp(n, 0.0, 1200.0)
                elseif k == "GerwalkCamBack" and n then cfg.gCamBack = clamp(n, 0.0, 2500.0)
                elseif k == "GerwalkCamUp" and n then cfg.gCamUp = clamp(n, -600.0, 1500.0)
                elseif k == "GerwalkCamSide" and n then cfg.gCamSide = clamp(n, -800.0, 800.0)
                elseif k == "BattroidCamBack" and n then cfg.bCamBack = clamp(n, 0.0, 3000.0)
                elseif k == "BattroidCamUp" and n then cfg.bCamUp = clamp(n, -600.0, 1800.0)
                elseif k == "BattroidCamSide" and n then cfg.bCamSide = clamp(n, -800.0, 800.0)
                elseif k == "LegBurnerOffX" and n then cfg.legOffX = clamp(n, -600.0, 200.0)
                elseif k == "LegBurnerOffY" and n then cfg.legOffY = clamp(n, -200.0, 200.0)
                elseif k == "LegBurnerOffZ" and n then cfg.legOffZ = clamp(n, -200.0, 200.0)
                elseif k == "WingBurnerOffX" and n then cfg.wingOffX = clamp(n, -600.0, 200.0)
                elseif k == "WingBurnerOffY" and n then cfg.wingOffY = clamp(n, 0.0, 300.0)
                elseif k == "WingBurnerOffZ" and n then cfg.wingOffZ = clamp(n, -200.0, 200.0)
                elseif k == "EnableHoverPoses" and n then cfg.hoverEnabled = (n ~= 0)
                elseif k == "EnableGunAutoAim" and n then cfg.gunAutoAimEnabled = (n ~= 0)
                elseif k == "GunAimMaxRangeM" and n then cfg.gunAimMaxRangeM = clamp(n, 500.0, 10000.0)
                elseif k == "LegBayCoverDeg" and n then cfg.legBayCoverDeg = clamp(n, 45.0, 130.0)
                elseif k == "LegBayPopCm" and n then cfg.legBayPopCm = clamp(n, 0.0, 40.0)
                end
            end
        end
    end
    f:close()
    return cfg
end

local CFG = load_config()

-- Pre-allocated reusable 102-bone work pose buffer (zero per-frame table GC!)
local WORK_POSE = {}
for i = 1, (#poses.bones * 7) do
    WORK_POSE[i] = 0.0
end

local S = {
    sysLib = nil,
    mathLib = nil,
    gameplay = nil,
    niagaraLib = nil,
    poseClass = nil,
    smClass = nil,
    skClass = nil,
    pilotClass = nil,
    niagaraClass = nil,
    sceneCompClass = nil,
    skelMesh = nil,
    gunMuzzleAsset = nil,
    gunpodMuzzleFx = nil,
    gunpodMuzzleActive = false,
    bellyMuzzleSuppressed = false,
    savedBellyMuzzleObjs = {},
    gunMuzzleAdapter = nil,
    savedGunSockets = {},
    gunSockEq = nil,
    gunSockEqAddr = 0,
    gunSockCfgsDataAddr = 0,
    gunSockCfgIdx = nil,
    gunSockDataAddr = 0,
    gunSockCount = 0,
    gunSocketsBound = false,
    gunSocketLogDone = false,
    nextGunSockCheckClock = 0.0,
    weaponOverridesSuspended = false,
    weaponResumeAt = 0.0,
    savedGunFcsObjs = {},
    gunFcsActive = false,
    gunFcsLogDone = false,
    meshLoadAttempted = false,
    meshLoadFailed = false,

    planeAddr = 0,
    poseComp = nil,
    boneFNames = nil,
    reuseTf = nil,
    useSplitApi = false,
    donorSuppressed = false,
    poseVisible = false,
    workPoseValid = false,

    hiddenPilots = {},
    hiddenWeaponMeshes = {},
    nextCleanupScanClock = 0.0,

    vfxController = nil,
    vfxBound = false,
    savedBurners = {},
    burnerClassCache = {},
    savedVapors = {},
    savedGunMuzzles = {},
    gunMuzzleReanchorDone = false,

    curForm = FORM_F,
    targetForm = FORM_F,
    activeClip = nil,
    clipAlpha = 0.0,
    lastClock = 0.0,
    missionReadyAt = 0.0,

    keyFKey = nil,
    padFKey = nil,
    keyWasDown = false,
    padWasDown = false,
    inputFailed = false,

    camCompAddr = 0,
    camOrig = nil,
    curCamBack = 0.0,
    curCamUp = 0.0,
    curCamSide = 0.0,
    camStageFromBack = 0.0,
    camStageFromUp = 0.0,
    camStageFromSide = 0.0,
    cameraHooked = false,
    inCockpitView = false,

    -- Stage T2: Macross 30 pure aerial hover BlendSpace state
    hoverPhase = 0.0,
    hoverEnterAlpha = 0.0,
    hoverLon = 0.0,
    hoverLat = 0.0,
    prevVFwd = nil,
    prevFwdVec = nil,
    prevUpVec = nil,
    smoothAccel = 0.0,

    -- Stage T2: DX Chogokin leg missile bays (6AAM in G/B only)
    bayAlpha = 0.0,
    sixAamHoldUntil = 0.0,
    legLaunchLogCount = 0,

    -- Stage T2: GUN auto-aim tracking & recoil
    gunAimWeight = 0.0,
    gunAimDirX = 1.0,
    gunAimDirY = 0.0,
    gunAimDirZ = 0.0,
    gunFireRecoilUntil = 0.0,
    gunRecoilPhase = 0.0,
    liveMuzzleLocalX = 1100.0,
    liveMuzzleLocalY = 0.0,
    liveMuzzleLocalZ = 0.0,
    liveBarrelLocalX = 1.0,
    liveBarrelLocalY = 0.0,
    liveBarrelLocalZ = 0.0,
    liveAimActive = false,
    liveLeadWorld = nil,
    gunAimLogCount = 0,
    gunBulletReaimClock = {},
    gunReticleWidget = nil,
    gunReticleTx = 0.0,
    gunReticleTy = 0.0,
    gunReticleSearchClock = 0.0,
    gunReticleLogDone = false,
    widgetLayoutLib = nil,
    lastTgtAddr = 0,
    lastTgtPos = nil,
    lastTgtClock = 0.0,
    lastTgtVel = nil,
    prevPlanePos = nil,
    prevPlaneClock = 0.0,
    prevPlaneVel = nil,

    -- Stage T2.1: EMLB dorsal/over-shoulder twin cannon live muzzle positions (aircraft-local UE5 cm)
    emlbMuzzleL = nil,
    emlbMuzzleR = nil,
    emlbTurretActive = false,
}

local function ensure_engine_libs()
    if not is_valid(S.sysLib) then
        local ok, o = pcall(StaticFindObject, "/Script/Engine.Default__KismetSystemLibrary")
        if ok and is_valid(o) then S.sysLib = o end
    end
    if not is_valid(S.mathLib) then
        local ok, o = pcall(StaticFindObject, "/Script/Engine.Default__KismetMathLibrary")
        if ok and is_valid(o) then S.mathLib = o end
    end
    if not is_valid(S.gameplay) then
        local ok, o = pcall(StaticFindObject, "/Script/Engine.Default__GameplayStatics")
        if ok and is_valid(o) then S.gameplay = o end
    end
    if not is_valid(S.widgetLayoutLib) then
        local ok, o = pcall(StaticFindObject, "/Script/UMG.Default__WidgetLayoutLibrary")
        if ok and is_valid(o) then S.widgetLayoutLib = o end
    end
    if not is_valid(S.poseClass) then
        local ok, o = pcall(StaticFindObject, "/Script/Engine.PoseableMeshComponent")
        if ok and is_valid(o) then S.poseClass = o end
    end
    if not is_valid(S.smClass) then
        local ok, o = pcall(StaticFindObject, "/Script/Engine.StaticMeshComponent")
        if ok and is_valid(o) then S.smClass = o end
    end
    if not is_valid(S.skClass) then
        local ok, o = pcall(StaticFindObject, "/Script/Engine.SkeletalMeshComponent")
        if ok and is_valid(o) then S.skClass = o end
    end
    if not is_valid(S.pilotClass) then
        local ok, o = pcall(StaticFindObject, "/Script/Live.LivePilotCharacter")
        if ok and is_valid(o) then S.pilotClass = o end
    end
    if not is_valid(S.niagaraClass) then
        local ok, o = pcall(StaticFindObject, "/Script/Niagara.NiagaraComponent")
        if ok and is_valid(o) then S.niagaraClass = o end
    end
    if not is_valid(S.niagaraLib) then
        local ok, o = pcall(StaticFindObject, "/Script/Niagara.Default__NiagaraFunctionLibrary")
        if ok and is_valid(o) then S.niagaraLib = o end
    end
    if not is_valid(S.sceneCompClass) then
        local ok, o = pcall(StaticFindObject, "/Script/Engine.SceneComponent")
        if ok and is_valid(o) then S.sceneCompClass = o end
    end
    return is_valid(S.sysLib) and is_valid(S.mathLib) and is_valid(S.poseClass)
end

local function load_transform_mesh()
    if is_valid(S.skelMesh) then return S.skelMesh end
    if S.meshLoadFailed then return nil end
    if not ensure_engine_libs() then return nil end

    local okF, found = pcall(StaticFindObject, TRANSFORM_MESH_PATH)
    if okF and is_valid(found) then
        S.skelMesh = found
        log("Found loaded SK_YF29_Transform in memory.")
        return found
    end

    S.meshLoadAttempted = true
    local okL, loaded = pcall(function()
        local soft = S.sysLib:MakeSoftObjectPath(TRANSFORM_MESH_PATH)
        local ref = S.sysLib:Conv_SoftObjPathToSoftObjRef(soft)
        return S.sysLib:LoadAsset_Blocking(ref)
    end)
    if (not (okL and is_valid(loaded))) then
        local okL2, loaded2 = pcall(LoadAsset, TRANSFORM_MESH_PATH)
        if okL2 and is_valid(loaded2) then loaded = loaded2 end
    end
    if is_valid(loaded) then
        S.skelMesh = loaded
        log("Loaded SK_YF29_Transform successfully: " .. tostring(loaded:GetFullName()))
        return loaded
    end
    S.meshLoadFailed = true
    log("ERROR: Failed to load " .. TRANSFORM_MESH_PATH)
    return nil
end

local function set_comp_render_suppressed(comp, suppressed)
    if not is_valid(comp) then return end
    local want = not suppressed
    pcall(function()
        if comp.bRenderInMainPass ~= want then comp:SetRenderInMainPass(want) end
        if comp.bRenderInDepthPass ~= want then comp:SetRenderInDepthPass(want) end
        if suppressed and comp.bRenderCustomDepth then comp:SetRenderCustomDepth(false) end
        if comp.CastShadow ~= want then comp:SetCastShadow(want) end
        if comp.bVisibleInRayTracing ~= want then comp:SetVisibleInRayTracing(want) end
    end)
end

-- 1. Hide / restore floating native pilot actor(s) & PilotMeshComponent
local function hide_one_pilot(pilot)
    if not is_valid(pilot) then return end
    local addr = safe_addr(pilot)
    if addr == 0 then return end
    local mesh = nil
    pcall(function() mesh = pilot.MeshComponent end)
    if not S.hiddenPilots[addr] then
        S.hiddenPilots[addr] = { actor = pilot, mesh = mesh }
    end
    pcall(function()
        if not pilot.bHidden then pilot:SetActorHiddenInGame(true) end
    end)
    if is_valid(mesh) then
        pcall(function()
            if not mesh.bHiddenInGame then mesh:SetHiddenInGame(true, false) end
        end)
        set_comp_render_suppressed(mesh, true)
    end
end

local function suppress_floating_pilots(plane)
    if not is_valid(plane) then return end
    pcall(function()
        local pm = plane.PilotMeshComponent
        if is_valid(pm) then
            local a = safe_addr(pm)
            if a ~= 0 and not S.hiddenWeaponMeshes[a] then
                S.hiddenWeaponMeshes[a] = pm
            end
            set_comp_render_suppressed(pm, true)
        end
    end)
    pcall(function()
        local act = plane.PilotCharacterActivator
        if is_valid(act) then
            local seats = act.PilotCharacterSpawnSettings
            if seats ~= nil then
                local n = seats:GetArrayNum()
                for i = 1, n do
                    local seat = seats[i]
                    if seat ~= nil then hide_one_pilot(seat.PilotCharacter) end
                end
            end
        end
    end)
    pcall(function()
        local attached = {}
        plane:GetAttachedActors(attached, true, false)
        for _, item in ipairs(attached) do
            local a = (type(item) == "userdata" and type(item.get) == "function") and item:get() or item
            if is_valid(a) and is_valid(S.pilotClass) and a:IsA(S.pilotClass) then
                hide_one_pilot(a)
            end
        end
    end)
    pcall(function()
        local pAddr = safe_addr(plane)
        for _, pilot in ipairs(FindAllOf("LivePilotCharacter") or {}) do
            if is_valid(pilot) then
                local par = pilot:GetAttachParentActor()
                local own = pilot:GetOwner()
                if safe_addr(par) == pAddr or safe_addr(own) == pAddr then
                    hide_one_pilot(pilot)
                end
            end
        end
    end)
end

local function restore_floating_pilots()
    for addr, rec in pairs(S.hiddenPilots) do
        if is_valid(rec.actor) then
            pcall(function() rec.actor:SetActorHiddenInGame(false) end)
        end
        if is_valid(rec.mesh) then
            pcall(function() rec.mesh:SetHiddenInGame(false, false) end)
            set_comp_render_suppressed(rec.mesh, false)
        end
        S.hiddenPilots[addr] = nil
    end
end

-- 2. Hide / restore floating pre-launch vanilla MSL / SPW mounted meshes
local function should_suppress_extra_mesh(comp, poseAddr)
    if not is_valid(comp) then return false end
    local cAddr = safe_addr(comp)
    if cAddr == 0 or cAddr == poseAddr then return false end
    local okName, fname = pcall(function() return comp:GetFullName():lower() end)
    if not okName then return false end
    if fname:find("poseablemesh", 1, true) or fname:find("sk_yf29_transform", 1, true) then
        return false
    end
    if fname:find("weapon", 1, true) or fname:find("msl", 1, true) or fname:find("swp", 1, true)
        or fname:find("missile", 1, true) or fname:find("pylon", 1, true) or fname:find("cockpit", 1, true)
        or fname:find("pilot", 1, true) or fname:find("droptank", 1, true) then
        return true
    end
    local okAsset, aName = pcall(function()
        local sm = comp.StaticMesh or comp.SkeletalMesh
        return is_valid(sm) and sm:GetFullName():lower() or ""
    end)
    if okAsset and aName ~= "" then
        if aName:find("/weapons/", 1, true) or aName:find("msl", 1, true) or aName:find("6aam", 1, true)
            or aName:find("micromissile", 1, true) or aName:find("swp", 1, true) or aName:find("pilot", 1, true) then
            return true
        end
    end
    return false
end

local function collect_and_suppress_list(list, poseAddr)
    if list == nil then return end
    if type(list) == "table" then
        for _, item in ipairs(list) do
            local c = (type(item) == "userdata" and type(item.get) == "function") and item:get() or item
            if is_valid(c) and safe_addr(c) ~= poseAddr then
                local a = safe_addr(c)
                if a ~= 0 then
                    S.hiddenWeaponMeshes[a] = c
                    set_comp_render_suppressed(c, true)
                end
            end
        end
    else
        pcall(function()
            local n = list:GetArrayNum()
            for i = 1, n do
                local item = list[i]
                local c = (type(item) == "userdata" and type(item.get) == "function") and item:get() or item
                if is_valid(c) and safe_addr(c) ~= poseAddr then
                    local a = safe_addr(c)
                    if a ~= 0 then
                        S.hiddenWeaponMeshes[a] = c
                        set_comp_render_suppressed(c, true)
                    end
                end
            end
        end)
    end
end

local function suppress_mounted_weapons(plane)
    if not is_valid(plane) then return end
    local poseAddr = safe_addr(S.poseComp)

    pcall(function()
        local act = plane.PlayerWeaponActivator
        local wm = is_valid(act) and act.WeaponManager or nil
        local wmm = is_valid(wm) and wm.WeaponMeshManager or nil
        if is_valid(wmm) then
            collect_and_suppress_list(wmm.WeaponMeshCache, poseAddr)
        end
    end)

    for _, cls in ipairs({ S.smClass, S.skClass }) do
        if is_valid(cls) then
            pcall(function()
                local comps = plane:K2_GetComponentsByClass(cls)
                if type(comps) == "table" then
                    for _, item in ipairs(comps) do
                        local c = (type(item) == "userdata" and type(item.get) == "function") and item:get() or item
                        if should_suppress_extra_mesh(c, poseAddr) then
                            S.hiddenWeaponMeshes[safe_addr(c)] = c
                            set_comp_render_suppressed(c, true)
                        end
                    end
                elseif comps ~= nil then
                    comps:ForEach(function(_, val)
                        local c = val:get()
                        if should_suppress_extra_mesh(c, poseAddr) then
                            S.hiddenWeaponMeshes[safe_addr(c)] = c
                            set_comp_render_suppressed(c, true)
                        end
                    end)
                end
            end)
        end
    end

    for addr, comp in pairs(S.hiddenWeaponMeshes) do
        if is_valid(comp) then
            set_comp_render_suppressed(comp, true)
        else
            S.hiddenWeaponMeshes[addr] = nil
        end
    end
end

local function restore_mounted_weapons()
    for addr, comp in pairs(S.hiddenWeaponMeshes) do
        if is_valid(comp) then
            set_comp_render_suppressed(comp, false)
        end
        S.hiddenWeaponMeshes[addr] = nil
    end
end

-- 3. Re-anchor 4-engine violet Afterburners & hide Fighter vapors in G/B mode
local function find_plane_vfx_controller(plane)
    if is_valid(S.vfxController) then return S.vfxController end
    local pAddr = safe_addr(plane)
    local ok, all = pcall(FindAllOf, "LivePlaneVFXComponent")
    if ok and type(all) == "table" then
        for _, c in ipairs(all) do
            if is_valid(c) and safe_addr(c:GetOwner()) == pAddr then
                S.vfxController = c
                return c
            end
        end
    end
    return nil
end

local function snap90(deg)
    return math.floor((deg or 0.0) / 90.0 + 0.5) * 90.0
end

local function quat_to_rotator(qx, qy, qz, qw)
    local sinp = 2.0 * (qw * qy - qz * qx)
    local pDeg
    if math.abs(sinp) >= 0.99999 then
        pDeg = (sinp >= 0.0) and 90.0 or -90.0
    else
        pDeg = math.deg(math.asin(sinp))
    end
    local siny = 2.0 * (qw * qz + qx * qy)
    local cosy = 1.0 - 2.0 * (qy * qy + qz * qz)
    local yDeg = math.deg(atan2(siny, cosy))
    local sinr = 2.0 * (qw * qx + qy * qz)
    local cosr = 1.0 - 2.0 * (qx * qx + qy * qy)
    local rDeg = math.deg(atan2(sinr, cosr))
    local uePitch = -pDeg
    return { pitch = uePitch, Pitch = uePitch, Yaw = yDeg, Roll = rDeg }
end

local function quat_to_straight_aft_rotator(qx, qy, qz, qw)
    -- Strictly enforce straight longitudinal exhaust alignment (Yaw = 0 or 180, Pitch = 0, Roll = 0).
    -- NEVER allow +-90 deg sideways snap from deflected Fighter aileron sockets (SOC_EF_PitchupBody_R)!
    local fx = qrot(qx, qy, qz, qw, 1.0, 0.0, 0.0)
    local yaw = (fx >= 0.0) and 0.0 or 180.0
    return { pitch = 0.0, Pitch = 0.0, Yaw = yaw, Roll = 0.0 }
end

-- Zero-leak helper for UE4SS UFunction out-table arguments (prevents luaL_ref registry growth!)
local LUA_REGISTRY = debug and debug.getregistry and debug.getregistry() or nil
local TF_REUSE_HIT = {}
local function call_out_noleak(obj, fnName, outIdx, ...)
    local fn = obj[fnName]
    if not LUA_REGISTRY then return fn(obj, ...) end
    local before = rawlen(LUA_REGISTRY)
    local outTbl = select(outIdx, ...)
    local ok, res = pcall(fn, obj, ...)
    local top = rawlen(LUA_REGISTRY)
    if top == before + 1 and type(outTbl) == "table" and rawequal(rawget(LUA_REGISTRY, before + 1), outTbl) then
        rawset(LUA_REGISTRY, before + 1, nil)
    end
    if not ok then error(res, 0) end
    return res
end

-- Suppress Fighter belly SOC_Gun_01 muzzle flash on GUN CDO/Params/Actors while transformed,
-- and drive our dedicated NS_PLSL_Muzzleflash NiagaraComponent attached directly to BN_r_buki_fix we_290 barrel tip!
local GUN_MUZZLE_NS_PATH = "/Game/VFX/Vehicles/Weapon/Plsl/NS_PLSL_Muzzleflash.NS_PLSL_Muzzleflash"
local GUN_CDO_CLASS_PATHS = {
    "/Game/Blueprints/Weapons/GUN/GUN/Player/BP_plwp_gun_x1.BP_plwp_gun_x1_C",
    "/Game/Blueprints/Weapons/GUN/GUN/Player/BP_plwp_gun_x0.BP_plwp_gun_x0_C",
}

local function resolve_gun_muzzle_asset()
    if is_valid(S.gunMuzzleAsset) then return S.gunMuzzleAsset end
    local ok, o = pcall(StaticFindObject, GUN_MUZZLE_NS_PATH)
    if ok and is_valid(o) then
        S.gunMuzzleAsset = o
        return o
    end
    return nil
end

local function suppress_muzzle_on_gun_obj(obj)
    if not is_valid(obj) then return end
    local addr = safe_addr(obj)
    if addr == 0 then return end
    pcall(function()
        local curN = obj.MuzzleFlashParticle_Niagara
        local curP = obj.MuzzleFlashParticle
        if not S.savedBellyMuzzleObjs[addr] then
            if is_valid(curN) then
                if not is_valid(S.gunMuzzleAsset) then S.gunMuzzleAsset = curN end
            end
            S.savedBellyMuzzleObjs[addr] = { obj = obj, niagara = curN, legacy = curP }
        end
        if is_valid(curN) then obj.MuzzleFlashParticle_Niagara = nil end
        if is_valid(curP) then obj.MuzzleFlashParticle = nil end
    end)
end

local function ensure_gunpod_muzzle_fx()
    if is_valid(S.gunpodMuzzleFx) then return S.gunpodMuzzleFx end
    if not (is_valid(S.poseComp) and is_valid(S.niagaraLib)) then return nil end
    local ast = resolve_gun_muzzle_asset()
    if not is_valid(ast) then return nil end

    local ok, fx = pcall(function()
        return S.niagaraLib:SpawnSystemAttached(
            ast,
            S.poseComp,
            FName("BN_r_buki_fix"),
            { X = -760.0, Y = -76.0, Z = -36.0 },
            { pitch = 0.0, Pitch = 0.0, Yaw = 180.0, Roll = 0.0 },
            0, false, false, 0, false
        )
    end)
    if ok and is_valid(fx) then
        pcall(function()
            fx:SetHiddenInGame(true, false)
            fx:Deactivate()
        end)
        S.gunpodMuzzleFx = fx
        S.gunpodMuzzleActive = false
        log("Spawned dedicated we_290 barrel-tip GUN muzzle NiagaraComponent on BN_r_buki_fix (-760,-76,-36).")
        return fx
    else
        log("WARN: SpawnSystemAttached for we_290 GUN muzzle failed: " .. tostring(fx))
    end
    return nil
end

local function clear_gun_socket_state()
    for si in pairs(S.savedGunSockets) do
        S.savedGunSockets[si] = nil
    end
    S.gunSockEq = nil
    S.gunSockEqAddr = 0
    S.gunSockCfgsDataAddr = 0
    S.gunSockCfgIdx = nil
    S.gunSockDataAddr = 0
    S.gunSockCount = 0
    S.gunSocketsBound = false
end

local function bind_gun_muzzle_adapter(plane)
    if not (is_valid(plane) and ensure_engine_libs() and is_valid(S.sceneCompClass)) then return false end
    local root = nil
    pcall(function() root = plane.RootComponent end)
    if not is_valid(root) then return false end

    local pAddr = safe_addr(plane)
    local adapterOwned = false
    if is_valid(S.gunMuzzleAdapter) then
        local okOwn, own = pcall(function() return S.gunMuzzleAdapter:GetOwner() end)
        adapterOwned = okOwn and safe_addr(own) == pAddr
    end
    if not adapterOwned then
        S.gunMuzzleAdapter = nil
        local okA, adp = pcall(function()
            local tf = S.mathLib:MakeTransform(
                { X = 0.0, Y = 0.0, Z = 0.0 },
                { pitch = 0.0, Pitch = 0.0, Yaw = 0.0, Roll = 0.0 },
                { X = 1.0, Y = 1.0, Z = 1.0 }
            )
            local c = plane:AddComponentByClass(S.sceneCompClass, true, tf, false)
            if not is_valid(c) then return nil end
            c:SetMobility(2)
            -- Attach to plane RootComponent with KeepWorld (exact proven EMLB adapter pattern in main.lua)
            -- so sync_gun_muzzle_adapter sets exact World Location & World Rotation with zero bone fight!
            c:K2_AttachToComponent(root, FName("None"), 2, 2, 2, false)
            return c
        end)
        if not (okA and is_valid(adp)) then
            if not S.gunSocketErrLogDone then
                S.gunSocketErrLogDone = true
                log("WARN: Failed creating gunMuzzleAdapter: " .. tostring(adp))
            end
            return false
        end
        S.gunMuzzleAdapter = adp
    end

    local adapterAddr = safe_addr(S.gunMuzzleAdapter)
    local boundCount = 0
    local alreadyBound = false
    local rebuilt = false
    local okBind, bindErr = pcall(function()
        local act = plane.PlayerWeaponActivator
        local eq = is_valid(act) and act.EquippedWeapons or nil
        if not is_valid(eq) then return end
        local eqAddr = safe_addr(eq)
        local cfgs = eq.Configs
        if cfgs == nil then return end
        local cfgsDataAddr = cfgs:GetArrayDataAddress()
        local nCfg = cfgs:GetArrayNum()

        -- Fast-path: verify EquippedWeapons, Configs buffer, and WeaponSockets buffer are all unchanged
        -- (detects Runway Resupply TArray reallocation immediately without ever touching stale struct memory!)
        if S.gunSocketsBound
            and S.gunSockEqAddr == eqAddr
            and S.gunSockCfgsDataAddr == cfgsDataAddr
            and S.gunSockCfgIdx ~= nil
            and S.gunSockCfgIdx <= nCfg then
            local curCfg = cfgs[S.gunSockCfgIdx]
            local curSockets = curCfg and curCfg.WeaponSockets or nil
            if curSockets ~= nil
                and curSockets:GetArrayDataAddress() == S.gunSockDataAddr
                and curSockets:GetArrayNum() == S.gunSockCount
                and S.gunSockCount > 0 then
                local s1 = curSockets[1]
                if s1 ~= nil and safe_addr(s1.ParentComponent) == adapterAddr then
                    alreadyBound = true
                    return
                end
            end
        end

        -- Buffer or EquippedWeapons changed (e.g. Runway Resupply): drop stale metadata WITHOUT touching freed memory!
        if S.gunSocketsBound then
            clear_gun_socket_state()
            rebuilt = true
        end

        for ci = 1, nCfg do
            local cfg = cfgs[ci]
            if cfg ~= nil then
                local cdo = cfg.WeaponClassDefaultObject
                local okWid, wid = pcall(function() return is_valid(cdo) and cdo:GetWeaponID() or -1 end)
                if okWid and wid == 1 then
                    local sockets = cfg.WeaponSockets
                    local nSock = (sockets ~= nil) and sockets:GetArrayNum() or 0
                    if nSock > 0 and nSock <= 16 then
                        local sockDataAddr = sockets:GetArrayDataAddress()
                        for si = 1, nSock do
                            local sock = sockets[si]
                            if sock ~= nil and is_valid(sock.ParentComponent) then
                                local origParent = sock.ParentComponent
                                -- CRITICAL: NEVER cache raw UScriptStruct pointer `sock` (becomes UAF after resupply)!
                                -- Cache ONLY the UObject `origParent` and re-index via validated TArrayDataAddress on restore!
                                if safe_addr(origParent) ~= adapterAddr then
                                    S.savedGunSockets[si] = { parent = origParent }
                                end
                                -- FLiveWeaponSocket only exposes ParentComponent (exact Xi/EMLB pattern in main.lua)
                                sock.ParentComponent = S.gunMuzzleAdapter
                                boundCount = boundCount + 1
                            end
                        end
                        if boundCount > 0 then
                            S.gunSockEq = eq
                            S.gunSockEqAddr = eqAddr
                            S.gunSockCfgsDataAddr = cfgsDataAddr
                            S.gunSockCfgIdx = ci
                            S.gunSockDataAddr = sockDataAddr
                            S.gunSockCount = nSock
                            -- Re-suppress belly muzzle & re-apply GUN FCS on rebuilt WeaponParameters after resupply
                            if rebuilt then
                                suppress_muzzle_on_gun_obj(cdo)
                                suppress_muzzle_on_gun_obj(cfg.WeaponParameters)
                                S.gunFcsActive = false
                            end
                        end
                    end
                    break
                end
            end
        end
    end)
    if (not okBind) and (not S.gunSocketErrLogDone) then
        S.gunSocketErrLogDone = true
        log("WARN: bind_gun_muzzle_adapter error: " .. tostring(bindErr))
    end

    if alreadyBound then
        return true
    end

    if boundCount > 0 then
        S.gunSocketsBound = true
        if rebuilt then
            log(string.format("Re-bound %d GUN WeaponSocket(s) after WeaponSockets rebuild/resupply (safe TArray addr tracking).", boundCount))
        elseif not S.gunSocketLogDone then
            S.gunSocketLogDone = true
            log(string.format("Bound %d GUN WeaponSocket(s) -> Frame-0 we_290 barrel-tip SceneComponent adapter!", boundCount))
        end
        return true
    end
    return false
end

local function restore_gun_muzzle_adapter()
    if S.gunSocketsBound and is_valid(S.gunSockEq) and safe_addr(S.gunSockEq) == S.gunSockEqAddr and S.gunSockCfgIdx ~= nil then
        pcall(function()
            local cfgs = S.gunSockEq.Configs
            if cfgs == nil or cfgs:GetArrayDataAddress() ~= S.gunSockCfgsDataAddr or cfgs:GetArrayNum() < S.gunSockCfgIdx then
                return
            end
            local cfg = cfgs[S.gunSockCfgIdx]
            if cfg == nil then return end
            local cdo = cfg.WeaponClassDefaultObject
            local okWid, wid = pcall(function() return is_valid(cdo) and cdo:GetWeaponID() or -1 end)
            if not (okWid and wid == 1) then return end
            local sockets = cfg.WeaponSockets
            if sockets == nil or sockets:GetArrayDataAddress() ~= S.gunSockDataAddr or sockets:GetArrayNum() ~= S.gunSockCount then
                return
            end
            local adapterAddr = safe_addr(S.gunMuzzleAdapter)
            for si, rec in pairs(S.savedGunSockets) do
                if si >= 1 and si <= S.gunSockCount and rec ~= nil and is_valid(rec.parent) then
                    local sock = sockets[si]
                    if sock ~= nil and (adapterAddr == 0 or safe_addr(sock.ParentComponent) == adapterAddr) then
                        sock.ParentComponent = rec.parent
                    end
                end
            end
        end)
    end
    clear_gun_socket_state()
end

-- Native AC8 GUN FCS & SelectionAssist properties (makes the HUD Gun Reticle dynamically track the target like a turret!)
local GUN_FCS_PROPS = {
    SelectionAssistType       = 1,        -- ELiveSelectionAssistType::UNGUIDED_MGP
    SelectionAssistRange      = 450000.0, -- 4.5 km auto-tracking HUD reticle range
    SelectionAssistAngle      = 68.0,     -- wide G/B forward turret cone
    SelectionAssistRadius     = 4000.0,
    SelectionAssistLockOnTime = 0.02,
    bFCSUseBaseLockOn         = true,
    bFCSUseObjectLockOn       = true,
    FCSAngleLimit             = 68.0,
    FCSForesightAmount        = 1.0,
    FCSActivationDist         = 450000.0,
    FCSActivationMinDist      = 500.0,
}

local function apply_gun_fcs_on_obj(obj)
    if not is_valid(obj) then return end
    local addr = safe_addr(obj)
    if addr == 0 then return end
    if not S.savedGunFcsObjs[addr] then
        local snap = {}
        for k, _ in pairs(GUN_FCS_PROPS) do
            local okR, v = pcall(function() return obj[k] end)
            if okR then snap[k] = v end
        end
        S.savedGunFcsObjs[addr] = { obj = obj, snap = snap }
    end
    for k, v in pairs(GUN_FCS_PROPS) do
        pcall(function() obj[k] = v end)
    end
end

local function enable_gun_fcs_for_gb(plane)
    if not is_valid(plane) then return end
    for _, cpath in ipairs(GUN_CDO_CLASS_PATHS) do
        pcall(function()
            local cls = StaticFindObject(cpath)
            if is_valid(cls) then apply_gun_fcs_on_obj(cls:GetCDO()) end
        end)
    end
    pcall(function()
        local act = plane.PlayerWeaponActivator
        local eq = is_valid(act) and act.EquippedWeapons or nil
        local cfgs = is_valid(eq) and eq.Configs or nil
        if cfgs == nil then return end
        for ci = 1, cfgs:GetArrayNum() do
            local cfg = cfgs[ci]
            if cfg ~= nil then
                local cdo = cfg.WeaponClassDefaultObject
                local okWid, wid = pcall(function() return is_valid(cdo) and cdo:GetWeaponID() or -1 end)
                if okWid and wid == 1 then
                    apply_gun_fcs_on_obj(cdo)
                    apply_gun_fcs_on_obj(cfg.WeaponParameters)
                    break
                end
            end
        end
    end)
    S.gunFcsActive = true
    if not S.gunFcsLogDone then
        S.gunFcsLogDone = true
        log("Enabled native AC8 GUN FCS & SelectionAssist turret reticle (68 deg cone, 4.5 km) for G/B forms!")
        -- One-time reflection scan of GUN reticle / auto-aim properties on plane & GUN CDO for diagnostics
        pcall(function()
            local hits = {}
            local cls = plane:GetClass()
            if is_valid(cls) and cls.ForEachProperty then
                cls:ForEachProperty(function(prop)
                    local pn = prop:GetFName():ToString()
                    local pl = pn:lower()
                    if pl:find("gun", 1, true) or pl:find("reticle", 1, true) or pl:find("fcs", 1, true)
                       or pl:find("autoaim", 1, true) or pl:find("sight", 1, true) or pl:find("assist", 1, true) then
                        hits[#hits + 1] = pn
                    end
                end)
            end
            if #hits > 0 then
                log("Plane GUN/FCS/Reticle props: " .. table.concat(hits, ", "))
            end
        end)
    end
end

local function restore_gun_fcs_for_fighter()
    if not S.gunFcsActive then return end
    for addr, rec in pairs(S.savedGunFcsObjs) do
        if is_valid(rec.obj) and safe_addr(rec.obj) == addr and rec.snap ~= nil then
            for k, v in pairs(rec.snap) do
                pcall(function() rec.obj[k] = v end)
            end
        end
        S.savedGunFcsObjs[addr] = nil
    end
    S.gunFcsActive = false
end

local get_plane_velocity_safe

local TF_REUSE_SCR_A = { X = 0.0, Y = 0.0 }
local TF_REUSE_SCR_B = { X = 0.0, Y = 0.0 }

-- ============================================================================
-- Frame-0 Native AC8 GUN Launch Controller (LiveWeaponSlot + OnInitialized #1)
--   AC8 GUN reads local launch FTransform (FQuat +0x00, FVector +0x20, bUsesRack +0x74)
--   directly from EquippedWeapons.Configs[gun].WeaponSlots[i] relative to
--   WeaponManager.CachedWeaponFireRootComponent BEFORE pulling a round from the pool!
-- ============================================================================
local GunSlot = {
    layoutReady = false,
    layoutFailed = false,
    onInitHooked = false,
    axes = { "X", "Y", "Z" },
    qAxes = { "X", "Y", "Z", "W" },
    boundPlane = nil,
    boundPlaneAddr = 0,
    boundAct = nil,
    boundEq = nil,
    boundEqAddr = 0,
    cfgsDataAddr = 0,
    cfgIdx = nil,
    gunClassAddr = 0,
    slotsDataAddr = 0,
    slotsCount = 0,
    savedSlots = nil,
    savedPatternCount = nil,
    savedPatternStorage = nil,
    ready = false,
    logDone = false,
    warnDone = false,
    lastRounds = nil,
    lastBurstActive = false,
    verifiedShotAt = {},
    verifyLogCount = 0,
    liveMuzzleWorld = nil,
    liveAimWorld = nil,
}

function GunSlot.register_layout()
    if GunSlot.layoutReady then return true end
    if GunSlot.layoutFailed then return false end
    local ok, err = pcall(function()
        local function add_prop(cls, name, off, kind)
            FName(name)
            RegisterCustomProperty({
                Name = name,
                Type = kind,
                BelongsToClass = "/Script/Live." .. cls,
                OffsetInternal = off,
            })
        end
        add_prop("LiveEquippedWeaponConfig", "YF29GunPatternStorage", 0x30, PropertyTypes.Int64Property)
        add_prop("LiveEquippedWeaponConfig", "YF29GunPatternCount",   0x38, PropertyTypes.IntProperty)
        add_prop("LiveWeaponSlot",           "YF29GunUsesRack",       0x74, PropertyTypes.Int8Property)
        for i, ax in ipairs(GunSlot.axes) do
            local off = 0x20 + (i - 1) * 8
            add_prop("LiveWeaponSlot", "YF29GunOrigin" .. ax,          off,     PropertyTypes.IntProperty)
            add_prop("LiveWeaponSlot", "YF29GunOrigin" .. ax .. "High", off + 4, PropertyTypes.IntProperty)
        end
        for i, ax in ipairs(GunSlot.qAxes) do
            add_prop("LiveWeaponSlot", "YF29GunLaunchQ" .. ax, (i - 1) * 8, PropertyTypes.Int64Property)
        end
        add_prop("LivePlayerWeaponActivator", "YF29GunBurstActive", 0x30e, PropertyTypes.Int8Property)
        add_prop("LivePlayerWeaponActivator", "YF29GunRounds",      0x34c, PropertyTypes.IntProperty)
        for i, ax in ipairs(GunSlot.axes) do
            add_prop("LiveGameObject", "YF29GunHitOff" .. ax, 0x408 + (i - 1) * 8, PropertyTypes.Int64Property)
        end
    end)
    if ok then
        GunSlot.layoutReady = true
        return true
    end
    GunSlot.layoutFailed = true
    log("WARN: GunSlot.register_layout failed: " .. tostring(err))
    return false
end

function GunSlot.get_target_hit_center(tgt)
    if not is_valid(tgt) then return nil end
    local okLoc, p = pcall(function() return tgt:K2_GetActorLocation() end)
    if not (okLoc and p) then return nil end
    if GunSlot.register_layout() then
        local okH, hc = pcall(function()
            local ox = string.unpack("<d", string.pack("<i8", tgt.YF29GunHitOffX))
            local oy = string.unpack("<d", string.pack("<i8", tgt.YF29GunHitOffY))
            local oz = string.unpack("<d", string.pack("<i8", tgt.YF29GunHitOffZ))
            if ox ~= ox or oy ~= oy or oz ~= oz then return nil end
            if math.abs(ox) > 1e6 or math.abs(oy) > 1e6 or math.abs(oz) > 1e6 then return nil end
            if ox == 0.0 and oy == 0.0 and oz == 0.0 then return nil end
            local root = tgt:K2_GetRootComponent()
            if not is_valid(root) then return nil end
            local f, r, u = root:GetForwardVector(), root:GetRightVector(), root:GetUpVector()
            return {
                X = p.X + ox * f.X + oy * r.X + oz * u.X,
                Y = p.Y + ox * f.Y + oy * r.Y + oz * u.Y,
                Z = p.Z + ox * f.Z + oy * r.Z + oz * u.Z,
            }
        end)
        if okH and hc ~= nil then return hc end
    end
    return { X = p.X, Y = p.Y, Z = p.Z }
end

function GunSlot.remember_slot(slot)
    local rec = {
        usesRack = slot.YF29GunUsesRack,
        orig = {},
        last = {},
        qOrig = nil,
        qValid = false,
    }
    for _, ax in ipairs(GunSlot.axes) do
        local k = "YF29GunOrigin" .. ax
        rec.orig[k] = slot[k]
        rec.orig[k .. "High"] = slot[k .. "High"]
    end
    local qBits, normSq = {}, 0.0
    for _, ax in ipairs(GunSlot.qAxes) do
        local bits = slot["YF29GunLaunchQ" .. ax]
        local v = string.unpack("<d", string.pack("<i8", bits))
        qBits[ax] = bits
        if v == v then normSq = normSq + v * v else normSq = -1.0 end
    end
    if math.abs(normSq - 1.0) <= 0.02 then
        rec.qOrig = qBits
        rec.qValid = true
    end
    return rec
end

function GunSlot.write_slot(slot, rec, localOrigin, rotQ)
    for _, ax in ipairs(GunSlot.axes) do
        local k = "YF29GunOrigin" .. ax
        local lo, hi = string.unpack("<i4i4", string.pack("<d", localOrigin[ax]))
        if slot[k] ~= lo then slot[k] = lo end
        if slot[k .. "High"] ~= hi then slot[k .. "High"] = hi end
        rec.last[k] = lo
        rec.last[k .. "High"] = hi
    end
    if slot.YF29GunUsesRack ~= 0 then
        slot.YF29GunUsesRack = 0
    end
    if rec.qValid and rotQ ~= nil then
        for _, ax in ipairs(GunSlot.qAxes) do
            slot["YF29GunLaunchQ" .. ax] = string.unpack("<i8", string.pack("<d", rotQ[ax]))
        end
    end
end

function GunSlot.restore()
    if GunSlot.savedSlots ~= nil and is_valid(GunSlot.boundEq) and safe_addr(GunSlot.boundEq) == GunSlot.boundEqAddr and GunSlot.cfgIdx ~= nil then
        pcall(function()
            local cfgs = GunSlot.boundEq.Configs
            if cfgs == nil or cfgs:GetArrayDataAddress() ~= GunSlot.cfgsDataAddr or cfgs:GetArrayNum() < GunSlot.cfgIdx then return end
            local cfg = cfgs[GunSlot.cfgIdx]
            if cfg == nil then return end
            local cdo = cfg.WeaponClassDefaultObject
            local okWid, wid = pcall(function() return is_valid(cdo) and cdo:GetWeaponID() or -1 end)
            if not (okWid and wid == 1) then return end
            local slots = cfg.WeaponSlots
            if slots ~= nil and slots:GetArrayDataAddress() == GunSlot.slotsDataAddr and slots:GetArrayNum() == GunSlot.slotsCount then
                for i, rec in ipairs(GunSlot.savedSlots) do
                    local sl = slots[i]
                    if sl ~= nil then
                        if rec.qValid and rec.qOrig ~= nil then
                            for _, ax in ipairs(GunSlot.qAxes) do
                                sl["YF29GunLaunchQ" .. ax] = rec.qOrig[ax]
                            end
                        end
                        for _, ax in ipairs(GunSlot.axes) do
                            local k = "YF29GunOrigin" .. ax
                            if sl[k] == rec.last[k] and sl[k .. "High"] == rec.last[k .. "High"] then
                                sl[k] = rec.orig[k]
                                sl[k .. "High"] = rec.orig[k .. "High"]
                            end
                        end
                        if sl.YF29GunUsesRack == 0 then
                            sl.YF29GunUsesRack = rec.usesRack
                        end
                    end
                end
            end
            if GunSlot.savedPatternCount ~= nil and cfg.YF29GunPatternStorage == GunSlot.savedPatternStorage and cfg.YF29GunPatternCount == 0 then
                cfg.YF29GunPatternCount = GunSlot.savedPatternCount
            end
        end)
    end
    GunSlot.boundEq = nil
    GunSlot.boundEqAddr = 0
    GunSlot.cfgsDataAddr = 0
    GunSlot.cfgIdx = nil
    GunSlot.slotsDataAddr = 0
    GunSlot.slotsCount = 0
    GunSlot.savedSlots = nil
    GunSlot.savedPatternCount = nil
    GunSlot.savedPatternStorage = nil
    GunSlot.ready = false
    GunSlot.lastRounds = nil
    GunSlot.lastBurstActive = false
    GunSlot.verifiedShotAt = {}
    GunSlot.liveMuzzleWorld = nil
    GunSlot.liveAimWorld = nil
end

function GunSlot.sync(plane, muzzleW, aimW)
    GunSlot.liveMuzzleWorld = muzzleW
    GunSlot.liveAimWorld = aimW
    if not (is_valid(plane) and is_valid(S.mathLib) and GunSlot.register_layout()) then
        return false
    end
    local ok, synced = pcall(function()
        local act = plane.PlayerWeaponActivator
        if not is_valid(act) then return false end
        local eq = act.EquippedWeapons
        if not is_valid(eq) then return false end
        local mgr = act.WeaponManager
        local fireRoot = is_valid(mgr) and mgr.CachedWeaponFireRootComponent or nil
        if not is_valid(fireRoot) then fireRoot = plane.PlaneBodyMesh end
        if not is_valid(fireRoot) then fireRoot = plane:K2_GetRootComponent() end
        if not is_valid(fireRoot) then return false end

        local eqAddr = safe_addr(eq)
        local cfgs = eq.Configs
        if cfgs == nil then return false end
        local cfgsDataAddr = cfgs:GetArrayDataAddress()
        local nCfg = cfgs:GetArrayNum()

        -- Resolve GUN config (wid == 1) when unbound or EquippedWeapons / Configs buffer changed (e.g. Runway Resupply)
        if GunSlot.boundEqAddr ~= eqAddr or GunSlot.cfgsDataAddr ~= cfgsDataAddr or GunSlot.cfgIdx == nil or GunSlot.cfgIdx > nCfg then
            if GunSlot.savedSlots ~= nil then GunSlot.restore() end
            local foundIdx, foundClsAddr = nil, 0
            for ci = 1, nCfg do
                local c = cfgs[ci]
                if c ~= nil and is_valid(c.WeaponClassDefaultObject) then
                    local okW, wid = pcall(function() return c.WeaponClassDefaultObject:GetWeaponID() end)
                    if okW and wid == 1 then
                        foundIdx = ci
                        local cls = c.WeaponClassDefaultObject:GetClass()
                        if is_valid(cls) then foundClsAddr = safe_addr(cls) end
                        break
                    end
                end
            end
            if foundIdx == nil then return false end
            GunSlot.boundPlane = plane
            GunSlot.boundPlaneAddr = safe_addr(plane)
            GunSlot.boundAct = act
            GunSlot.boundEq = eq
            GunSlot.boundEqAddr = eqAddr
            GunSlot.cfgsDataAddr = cfgsDataAddr
            GunSlot.cfgIdx = foundIdx
            GunSlot.gunClassAddr = foundClsAddr
            GunSlot.slotsDataAddr = 0
            GunSlot.slotsCount = 0
            GunSlot.savedSlots = nil
            GunSlot.savedPatternCount = nil
            GunSlot.savedPatternStorage = nil
        end

        local cfg = cfgs[GunSlot.cfgIdx]
        if cfg == nil then return false end
        local slots = cfg.WeaponSlots
        if slots == nil then return false end
        local count = slots:GetArrayNum()
        if count <= 0 or count > 16 then return false end
        local dataAddr = slots:GetArrayDataAddress()

        if GunSlot.savedSlots == nil or GunSlot.slotsDataAddr ~= dataAddr or GunSlot.slotsCount ~= count then
            GunSlot.slotsDataAddr = dataAddr
            GunSlot.slotsCount = count
            GunSlot.savedSlots = {}
            local allQValid = true
            for i = 1, count do
                local rec = GunSlot.remember_slot(slots[i])
                GunSlot.savedSlots[i] = rec
                if not rec.qValid then allQValid = false end
            end
            local patCnt = cfg.YF29GunPatternCount
            local clearedPat = 0
            if type(patCnt) == "number" and patCnt > 0 and patCnt <= 256 then
                GunSlot.savedPatternCount = patCnt
                GunSlot.savedPatternStorage = cfg.YF29GunPatternStorage
                cfg.YF29GunPatternCount = 0
                clearedPat = patCnt
            end
            GunSlot.ready = true
            if not GunSlot.logDone then
                GunSlot.logDone = true
                log(string.format(
                    "Bound %d GUN LiveWeaponSlot(s) (patterns=%d->0, qValid=%s) -> Frame-0 we_290 auto-aim!",
                    count, clearedPat, tostring(allQValid)
                ))
            end
        end

        local frame = fireRoot:K2_GetComponentToWorld()
        local localOrigin = S.mathLib:InverseTransformLocation(frame, muzzleW)
        local localAim = S.mathLib:InverseTransformLocation(frame, aimW)
        if localOrigin.X ~= localOrigin.X or localAim.X ~= localAim.X then return false end
        local lookRot = S.mathLib:FindLookAtRotation(localOrigin, localAim)
        local rotQ = S.mathLib:MakeTransform(localOrigin, lookRot, { X = 1.0, Y = 1.0, Z = 1.0 }).Rotation

        for i = 1, count do
            GunSlot.write_slot(slots[i], GunSlot.savedSlots[i], localOrigin, rotQ)
        end
        return true
    end)
    if (not ok) and (not GunSlot.warnDone) then
        GunSlot.warnDone = true
        log("WARN: GunSlot.sync error: " .. tostring(synced))
    end
    return ok and synced == true
end

function GunSlot.direct_bullet(shot, plane, viaTag, now)
    if (not M.is_transformed()) or (S.activeClip ~= nil) or (not S.workPoseValid) or (not is_valid(shot)) or (not is_valid(plane)) then
        return false
    end
    local okAlive, isLive = pcall(function()
        if shot:IsActorBeingDestroyed() then return false end
        if shot:IsDestroyed() then return false end
        if shot.bHidden == true then return false end
        if shot.bCollided == true then return false end
        return true
    end)
    if not (okAlive and isLive) then return false end

    -- Ownership check: only steer player's own YF-29 GUN rounds
    local pAddr = safe_addr(plane)
    local okOwn, ownMatch = pcall(function()
        local o = shot.OwningGameObject
        if not is_valid(o) then o = shot:GetInstigator() end
        if not is_valid(o) then o = shot:GetOwner() end
        if not is_valid(o) then return true end
        return safe_addr(o) == pAddr
    end)
    if not (okOwn and ownMatch) then return false end

    local tNow = now or os.clock()
    local sAddr = safe_addr(shot)
    if sAddr ~= 0 then
        local prevT = GunSlot.verifiedShotAt[sAddr]
        if prevT ~= nil and (tNow - prevT) < 0.12 and viaTag ~= "onInit" then
            return true
        end
    end

    local muzzleW = GunSlot.liveMuzzleWorld
    local fwd = nil
    local okTf, pLoc, aFwd, aRgt, aUp = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector(), plane:GetActorUpVector()
    end)
    if not (okTf and pLoc and aFwd and aRgt and aUp) then return false end
    fwd = aFwd
    if muzzleW == nil then
        local mx, my, mz = S.liveMuzzleLocalX, S.liveMuzzleLocalY, S.liveMuzzleLocalZ
        if is_valid(S.poseComp) and is_valid(S.mathLib) then
            local okM, mw = pcall(function()
                return S.mathLib:TransformLocation(S.poseComp:K2_GetComponentToWorld(), { X = mx, Y = my, Z = mz })
            end)
            if okM and mw then muzzleW = { X = mw.X, Y = mw.Y, Z = mw.Z } end
        end
        if muzzleW == nil then
            muzzleW = {
                X = pLoc.X + aFwd.X * mx + aRgt.X * my + aUp.X * mz,
                Y = pLoc.Y + aFwd.Y * mx + aRgt.Y * my + aUp.Y * mz,
                Z = pLoc.Z + aFwd.Z * mx + aRgt.Z * my + aUp.Z * mz,
            }
        end
    end

    local okPose, wLoc, wFwd = pcall(function()
        return shot:K2_GetActorLocation(), shot:GetActorForwardVector()
    end)
    if not (okPose and wLoc and wFwd) then return false end

    -- CRITICAL: Reject idle pooled rounds parked at world (0,0,0) (27 km away) or already far downrange (>250 m)!
    local ex, ey, ez = wLoc.X - muzzleW.X, wLoc.Y - muzzleW.Y, wLoc.Z - muzzleW.Z
    local muzDistCm = math.sqrt(ex * ex + ey * ey + ez * ez)
    if muzDistCm > 25000.0 then
        return false
    end

    local dx, dy, dz
    if S.liveAimActive and S.liveLeadWorld ~= nil then
        dx = S.liveLeadWorld.X - wLoc.X
        dy = S.liveLeadWorld.Y - wLoc.Y
        dz = S.liveLeadWorld.Z - wLoc.Z
    else
        dx, dy, dz = fwd.X, fwd.Y, fwd.Z
    end
    local len = math.sqrt(dx * dx + dy * dy + dz * dz)
    if len < 10.0 then return false end
    dx, dy, dz = dx / len, dy / len, dz / len

    local fwdErrDeg = math.deg(math.acos(clamp(wFwd.X * dx + wFwd.Y * dy + wFwd.Z * dz, -1.0, 1.0)))
    local velErrDeg = fwdErrDeg
    local curSpeed = GUN_BULLET_SPEED
    local mov = nil
    pcall(function()
        mov = shot.WeaponMovement
        if is_valid(mov) then
            local v = mov.Velocity
            if v ~= nil then
                local sp = math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z)
                if sp > 10000.0 then
                    curSpeed = sp
                    velErrDeg = math.deg(math.acos(clamp((v.X * dx + v.Y * dy + v.Z * dz) / sp, -1.0, 1.0)))
                end
            end
        end
    end)

    local needFix = (velErrDeg > 0.8) or (fwdErrDeg > 1.2)
    if needFix then
        pcall(function()
            local rot
            if is_valid(S.mathLib) then
                rot = S.mathLib:MakeRotFromX({ X = dx, Y = dy, Z = dz })
            else
                local horiz = math.sqrt(dx * dx + dy * dy)
                local pDeg = math.deg(atan2(dz, horiz))
                rot = { pitch = pDeg, Pitch = pDeg, Yaw = math.deg(atan2(dy, dx)), Roll = 0.0 }
            end
            shot:K2_SetActorRotation(rot, false)
            if viaTag == "onInit" and muzDistCm > 450.0 and muzDistCm < 8000.0 then
                call_out_noleak(shot, "K2_SetActorLocation", 3, muzzleW, false, TF_REUSE_HIT, true)
            end
            if is_valid(mov) then
                mov.Velocity = { X = dx * curSpeed, Y = dy * curSpeed, Z = dz * curSpeed }
            end
        end)
    end

    if sAddr ~= 0 then
        GunSlot.verifiedShotAt[sAddr] = tNow
    end
    S.gunFireRecoilUntil = tNow + 0.16

    if GunSlot.verifyLogCount < 8 then
        GunSlot.verifyLogCount = GunSlot.verifyLogCount + 1
        log(string.format(
            "GUN AutoAim Verify #%d (form=%s, via=%s, autoAim=%s, slotReady=%s, muzDist=%.0fcm, velErr=%.2fdeg, fwdErr=%.2fdeg, fixed=%s)",
            GunSlot.verifyLogCount, FORM_NAMES[S.curForm], tostring(viaTag),
            tostring(S.liveAimActive), tostring(GunSlot.ready),
            muzDistCm, velErrDeg, fwdErrDeg, tostring(needFix)
        ))
    end
    return true
end

function GunSlot.ensure_on_init_hook()
    if GunSlot.onInitHooked then return end
    GunSlot.onInitHooked = true
    -- CRITICAL: /Script/Live.LiveWeaponBase:OnInitialized is a BlueprintImplementableEvent / script hook;
    -- UE4SS invokes callback #1 (NOT callback #2)! Filter strictly to our active YF-29 GUN rounds in G/B form.
    local ok, err = pcall(RegisterHook, "/Script/Live.LiveWeaponBase:OnInitialized", function(ctx)
        if not M.is_transformed() then return end
        local pl = GunSlot.boundPlane
        if not is_valid(pl) then return end
        local okS, shot = pcall(function() return ctx:get() end)
        if not (okS and is_valid(shot)) then return end
        local isGun = false
        if GunSlot.gunClassAddr ~= 0 then
            local okC, cls = pcall(function() return shot:GetClass() end)
            if okC and is_valid(cls) and safe_addr(cls) == GunSlot.gunClassAddr then
                isGun = true
            end
        end
        if not isGun then
            local okN, fn = pcall(function() return shot:GetFullName():lower() end)
            if okN and fn and fn:find("bp_plwp_gun_", 1, true) then
                isGun = true
            end
        end
        if isGun then
            GunSlot.direct_bullet(shot, pl, "onInit", os.clock())
        end
    end)
    if ok then
        log("Registered callback #1 hook on /Script/Live.LiveWeaponBase:OnInitialized for G/B GUN verification.")
    else
        log("WARN: Failed registering GunSlot OnInitialized hook: " .. tostring(err))
    end
end

function GunSlot.poll_active_burst(plane, now)
    if (not GunSlot.layoutReady) or (not is_valid(plane)) then return end
    pcall(function()
        local act = plane.PlayerWeaponActivator
        if not is_valid(act) then return end
        local burst = (act.YF29GunBurstActive == 1)
        local rounds = act.YF29GunRounds
        local fired = false
        if type(rounds) == "number" then
            if GunSlot.lastRounds ~= nil and rounds ~= GunSlot.lastRounds then
                fired = true
            end
            GunSlot.lastRounds = rounds
        end
        GunSlot.lastBurstActive = burst
        if burst or fired then
            S.gunFireRecoilUntil = now + 0.16
            if fired then
                local fx = ensure_gunpod_muzzle_fx()
                if is_valid(fx) and (not S.inCockpitView) then
                    if fx.bHiddenInGame then fx:SetHiddenInGame(false, false) end
                    fx:Activate(true)
                    S.gunpodMuzzleActive = true
                end
            end
            local arr = act.ActiveWeapons
            if arr ~= nil then
                local n = math.min(arr:GetArrayNum(), 64)
                for i = 1, n do
                    local w = arr[i]
                    if is_valid(w) then
                        local match = false
                        if GunSlot.gunClassAddr ~= 0 then
                            local cls = w:GetClass()
                            match = is_valid(cls) and safe_addr(cls) == GunSlot.gunClassAddr
                        else
                            match = w:GetFullName():lower():find("bp_plwp_gun_", 1, true) ~= nil
                        end
                        if match then
                            GunSlot.direct_bullet(w, plane, "burst", now)
                        end
                    end
                end
            end
        end
    end)
end

local function reset_turret_gun_reticle()
    if is_valid(S.gunReticleWidget) then
        pcall(function()
            S.gunReticleWidget:SetRenderTranslation({ X = 0.0, Y = 0.0 })
        end)
    end
    S.gunReticleTx = 0.0
    S.gunReticleTy = 0.0
end

local function update_turret_gun_reticle(plane, pLoc, fwd, now, dt)
    if (not is_valid(plane)) or (not is_valid(S.gameplay)) then return end
    if not is_valid(S.gunReticleWidget) then
        if (now - S.gunReticleSearchClock) < 1.50 then return end
        S.gunReticleSearchClock = now
        local found = nil
        pcall(function()
            for _, cand in ipairs(FindAllOf("LiveGunReticleWidget") or {}) do
                if is_valid(cand) and is_valid(cand.GunReticleBar) and cand:IsVisible() then
                    found = cand
                    break
                end
            end
        end)
        if not is_valid(found) then
            local okW, w = pcall(FindFirstOf, "LiveGunReticleWidget")
            if okW and is_valid(w) then found = w end
        end
        if is_valid(found) then
            S.gunReticleWidget = found
            if not S.gunReticleLogDone then
                S.gunReticleLogDone = true
                log("Bound LiveGunReticleWidget for G/B turret-tracking HUD gun reticle: " .. tostring(found:GetFullName()))
            end
        else
            return
        end
    end

    local wantTx, wantTy = 0.0, 0.0
    if S.liveAimActive and S.liveLeadWorld ~= nil then
        local okProj, tx, ty = pcall(function()
            local pc = S.gameplay:GetPlayerController(plane, 0)
            if not is_valid(pc) then return 0.0, 0.0 end
            local dx = S.liveLeadWorld.X - pLoc.X
            local dy = S.liveLeadWorld.Y - pLoc.Y
            local dz = S.liveLeadWorld.Z - pLoc.Z
            local dist = math.sqrt(dx * dx + dy * dy + dz * dz)
            if dist < 100.0 then return 0.0, 0.0 end
            local boreW = {
                X = pLoc.X + fwd.X * dist,
                Y = pLoc.Y + fwd.Y * dist,
                Z = pLoc.Z + fwd.Z * dist,
            }
            local ok1 = call_out_noleak(pc, "ProjectWorldLocationToScreen", 2, S.liveLeadWorld, TF_REUSE_SCR_A, true)
            local ok2 = call_out_noleak(pc, "ProjectWorldLocationToScreen", 2, boreW, TF_REUSE_SCR_B, true)
            if not (ok1 and ok2) then return 0.0, 0.0 end
            local dpi = 1.0
            if is_valid(S.widgetLayoutLib) then
                local okS, sc = pcall(function() return S.widgetLayoutLib:GetViewportScale(plane) end)
                if okS and type(sc) == "number" and sc > 0.1 then dpi = sc end
            end
            return clamp((TF_REUSE_SCR_A.X - TF_REUSE_SCR_B.X) / dpi, -640.0, 640.0),
                   clamp((TF_REUSE_SCR_A.Y - TF_REUSE_SCR_B.Y) / dpi, -380.0, 380.0)
        end)
        if okProj and type(tx) == "number" and type(ty) == "number" then
            wantTx, wantTy = tx, ty
        end
    end

    local k = clamp((dt or 0.016) * 20.0, 0.0, 1.0)
    S.gunReticleTx = S.gunReticleTx + (wantTx - S.gunReticleTx) * k
    S.gunReticleTy = S.gunReticleTy + (wantTy - S.gunReticleTy) * k
    if math.abs(S.gunReticleTx) < 0.25 and math.abs(S.gunReticleTy) < 0.25 and wantTx == 0.0 and wantTy == 0.0 then
        S.gunReticleTx, S.gunReticleTy = 0.0, 0.0
    end
    pcall(function()
        S.gunReticleWidget:SetRenderTranslation({ X = S.gunReticleTx, Y = S.gunReticleTy })
    end)
end

local function sync_gun_muzzle_adapter(plane, pLoc, fwd, rgt, up, now, dt)
    local tNow = now or os.clock()
    update_turret_gun_reticle(plane, pLoc, fwd, tNow, dt or 0.016)
    if not is_valid(S.mathLib) then return end

    -- Exact world position of we_290 barrel tip from S.poseComp (= PlaneBodyMesh) component space!
    local mx, my, mz = S.liveMuzzleLocalX, S.liveMuzzleLocalY, S.liveMuzzleLocalZ
    local muzzleW = nil
    if is_valid(S.poseComp) then
        local okM, mw = pcall(function()
            return S.mathLib:TransformLocation(S.poseComp:K2_GetComponentToWorld(), { X = mx, Y = my, Z = mz })
        end)
        if okM and mw ~= nil then
            muzzleW = { X = mw.X, Y = mw.Y, Z = mw.Z }
        end
    end
    if muzzleW == nil then
        muzzleW = {
            X = pLoc.X + fwd.X * mx + rgt.X * my + up.X * mz,
            Y = pLoc.Y + fwd.Y * mx + rgt.Y * my + up.Y * mz,
            Z = pLoc.Z + fwd.Z * mx + rgt.Z * my + up.Z * mz,
        }
    end

    local aimW
    if S.liveAimActive and S.liveLeadWorld ~= nil then
        -- Closed-form V_plane velocity cancellation so Frame-0 GUN bullets drill dead-center into target!
        local dx = S.liveLeadWorld.X - muzzleW.X
        local dy = S.liveLeadWorld.Y - muzzleW.Y
        local dz = S.liveLeadWorld.Z - muzzleW.Z
        local dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        if dist > 100.0 then
            local invD = 1.0 / dist
            local ux, uy, uz = dx * invD, dy * invD, dz * invD
            local pvx, pvy, pvz = get_plane_velocity_safe(plane, pLoc, tNow)
            local vPar = pvx * ux + pvy * uy + pvz * uz
            local vpx = pvx - vPar * ux
            local vpy = pvy - vPar * uy
            local vpz = pvz - vPar * uz
            local vpSq = vpx * vpx + vpy * vpy + vpz * vpz
            local sSq = GUN_BULLET_SPEED * GUN_BULLET_SPEED
            if vpSq < sSq * 0.90 then
                local fwdS = math.sqrt(sSq - vpSq)
                local cx = fwdS * ux - vpx
                local cy = fwdS * uy - vpy
                local cz = fwdS * uz - vpz
                aimW = { X = muzzleW.X + cx, Y = muzzleW.Y + cy, Z = muzzleW.Z + cz }
            else
                aimW = S.liveLeadWorld
            end
        else
            aimW = S.liveLeadWorld
        end
    else
        aimW = {
            X = muzzleW.X + fwd.X * 150000.0,
            Y = muzzleW.Y + fwd.Y * 150000.0,
            Z = muzzleW.Z + fwd.Z * 150000.0,
        }
    end

    -- 1. Primary Frame-0 native GUN launch control via LiveWeaponSlot (FQuat + FVector + bUsesRack=0)!
    GunSlot.sync(plane, muzzleW, aimW)
    GunSlot.ensure_on_init_hook()
    GunSlot.poll_active_burst(plane, tNow)

    -- 2. Keep WeaponSockets SceneComponent adapter synced as well (for any VFX/audio querying WeaponSockets)
    if S.gunSocketsBound and is_valid(S.gunMuzzleAdapter) then
        pcall(function()
            call_out_noleak(S.gunMuzzleAdapter, "K2_SetWorldLocation", 3, muzzleW, false, TF_REUSE_HIT, true)
            local rot = S.mathLib:FindLookAtRotation(muzzleW, aimW)
            call_out_noleak(S.gunMuzzleAdapter, "K2_SetWorldRotation", 3, rot, false, TF_REUSE_HIT, true)
        end)
    end
end

local function reanchor_gun_muzzle_vfx(plane)
    if not is_valid(plane) then return 0 end
    -- 1. Clear belly SOC_Gun_01 muzzle flash on GUN CDOs, EquippedWeapons[1], and spawned GUN actors
    for _, cpath in ipairs(GUN_CDO_CLASS_PATHS) do
        pcall(function()
            local cls = StaticFindObject(cpath)
            if is_valid(cls) then suppress_muzzle_on_gun_obj(cls:GetCDO()) end
        end)
    end
    pcall(function()
        local act = plane.PlayerWeaponActivator
        if not is_valid(act) then return end
        local eq = act.EquippedWeapons
        local cfgs = is_valid(eq) and eq.Configs or nil
        if cfgs ~= nil and cfgs:GetArrayNum() >= 1 then
            local c1 = cfgs[1]
            if c1 ~= nil then
                suppress_muzzle_on_gun_obj(c1.WeaponClassDefaultObject)
                suppress_muzzle_on_gun_obj(c1.WeaponParameters)
            end
        end
        for _, arrName in ipairs({ "SpawnedWeapons", "ActiveWeapons" }) do
            local arr = act[arrName]
            if arr ~= nil then
                local n = arr:GetArrayNum()
                for i = 1, n do
                    local w = arr[i]
                    if is_valid(w) and w:GetFullName():lower():find("bp_plwp_gun_", 1, true) then
                        suppress_muzzle_on_gun_obj(w)
                    end
                end
            end
        end
    end)
    -- 2. Hide any stray active belly SOC_Gun_01 NiagaraComponent already attached to PlaneBodyMesh
    if is_valid(S.niagaraClass) then
        pcall(function()
            local comps = plane:K2_GetComponentsByClass(S.niagaraClass)
            if comps == nil then return end
            local myFxAddr = safe_addr(S.gunpodMuzzleFx)
            comps:ForEach(function(_, elem)
                local nc = elem:get()
                if not is_valid(nc) then return end
                local addr = safe_addr(nc)
                if addr == 0 or addr == myFxAddr or S.savedBurners[addr] or S.savedVapors[addr] then return end
                local sock = nc:GetAttachSocketName()
                local sLow = sock and sock:ToString():lower() or ""
                local aLow = ""
                pcall(function()
                    local ast = nc.Asset or nc:GetAsset()
                    if is_valid(ast) then aLow = ast:GetFullName():lower() end
                end)
                if sLow:find("soc_gun", 1, true) or aLow:find("plsl_muzzle", 1, true) or aLow:find("tls_muzzle", 1, true) then
                    nc:SetHiddenInGame(true, false)
                    nc:Deactivate()
                end
            end)
        end)
    end
    S.bellyMuzzleSuppressed = true
    ensure_gunpod_muzzle_fx()
    bind_gun_muzzle_adapter(plane)
    enable_gun_fcs_for_gb(plane)
    S.gunMuzzleReanchorDone = true
    return 1
end

local function restore_gun_muzzle_vfx()
    GunSlot.restore()
    restore_gun_fcs_for_fighter()
    restore_gun_muzzle_adapter()
    reset_turret_gun_reticle()
    if is_valid(S.gunpodMuzzleFx) then
        pcall(function()
            S.gunpodMuzzleFx:Deactivate()
            S.gunpodMuzzleFx:SetHiddenInGame(true, false)
        end)
    end
    S.gunpodMuzzleActive = false
    for addr, rec in pairs(S.savedBellyMuzzleObjs) do
        if is_valid(rec.obj) and safe_addr(rec.obj) == addr then
            pcall(function()
                if is_valid(rec.niagara) then
                    rec.obj.MuzzleFlashParticle_Niagara = rec.niagara
                elseif is_valid(S.gunMuzzleAsset) then
                    rec.obj.MuzzleFlashParticle_Niagara = S.gunMuzzleAsset
                end
                if is_valid(rec.legacy) then
                    rec.obj.MuzzleFlashParticle = rec.legacy
                end
            end)
        end
        S.savedBellyMuzzleObjs[addr] = nil
    end
    S.bellyMuzzleSuppressed = false
    S.gunMuzzleReanchorDone = false
end

local function verify_transformed_burners()
    if (not S.vfxBound) or (not is_valid(S.poseComp)) then return end
    local poseAddr = safe_addr(S.poseComp)
    for _, rec in pairs(S.savedBurners) do
        if is_valid(rec.comp) then
            pcall(function()
                local par = rec.comp:GetAttachParent()
                local sock = rec.comp:GetAttachSocketName()
                local sStr = sock and sock:ToString() or ""
                if safe_addr(par) ~= poseAddr or sStr ~= rec.targetBone or rec.comp.bAutoManageAttachment == true then
                    rec.comp.bAutoManageAttachment = false
                    rec.comp:SetAbsolute(false, false, true)
                    rec.comp:K2_AttachToComponent(S.poseComp, FName(rec.targetBone), 0, 0, 0, false)
                    call_out_noleak(rec.comp, "K2_SetRelativeTransform", 3, rec.boneOffsetTf, false, TF_REUSE_HIT, true)
                    rec.comp:SetWorldScale3D(rec.worldScale)
                end
            end)
        end
    end
end

local function attach_vfx_for_transformed(plane)
    if S.vfxBound then
        verify_transformed_burners()
        return
    end
    local ctrl = find_plane_vfx_controller(plane)
    if not (is_valid(ctrl) and is_valid(S.poseComp)) then return end
    local pAddr = safe_addr(plane)
    local body = nil
    pcall(function() body = plane.PlaneBodyMesh end)
    if not is_valid(body) then return end

    local okAxes, pLoc, pFwd, pRgt = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector()
    end)
    if not (okAxes and pLoc and pFwd and pRgt) then return end

    for _, field in ipairs(VAPOR_VFX_FIELDS) do
        pcall(function()
            local list = ctrl[field]
            if list == nil then return end
            local n = list:GetArrayNum()
            for i = 1, n do
                local inst = list[i]
                local comp = inst and inst.VFX_Niagara or nil
                if is_valid(comp) and safe_addr(comp:GetOwner()) == pAddr then
                    local okA, aName = pcall(function()
                        local ast = comp:GetAsset()
                        return is_valid(ast) and ast:GetFullName():lower() or ""
                    end)
                    if not (okA and (aName:find("burner", 1, true) or aName:find("afterburn", 1, true))) then
                        local a = safe_addr(comp)
                        if not S.savedVapors[a] then
                            S.savedVapors[a] = { comp = comp, origHidden = comp.bHiddenInGame == true }
                        end
                        comp:SetHiddenInGame(true, false)
                    end
                end
            end
        end)
    end

    -- Helper: read socket name from ALL 3 sources (DataTable row inst.SocketName, live attach socket, AutoAttachSocketName)
    local function resolve_burner_socket_str(inst, comp)
        local parts = {}
        pcall(function()
            if inst.SocketName ~= nil then
                local s = inst.SocketName:ToString()
                if s and s ~= "" and s ~= "None" then parts[#parts + 1] = s end
            end
        end)
        pcall(function()
            local s = comp:GetAttachSocketName():ToString()
            if s and s ~= "" and s ~= "None" then parts[#parts + 1] = s end
        end)
        pcall(function()
            if comp.AutoAttachSocketName ~= nil then
                local s = comp.AutoAttachSocketName:ToString()
                if s and s ~= "" and s ~= "None" then parts[#parts + 1] = s end
            end
        end)
        return table.concat(parts, "|"):lower(), parts[1]
    end

    -- Determine single canonical straight-aft exhaust Yaw (0 or 180) directly in true AIRCRAFT World space
    -- ONLY vote using components actually attached to the aircraft (never detached idle components at world 0,0,0)!
    -- (All 4 YF-29 nozzle bones BN_l/r_asi and BN_l/r_hane_02 have identical (0,0,0,1) Fighter rest axes where +X=Fwd!)
    local canonicalYaw = S.burnerCanonicalYaw
    if canonicalYaw == nil then
        local fxPosVotes, fxNegVotes = 0, 0
        for _, field in ipairs(BURNER_VFX_FIELDS) do
            pcall(function()
                local list = ctrl[field]
                if list == nil then return end
                local n = list:GetArrayNum()
                for i = 1, n do
                    local inst = list[i]
                    local comp = inst and inst.VFX_Niagara or nil
                    if is_valid(comp) and safe_addr(comp:GetOwner()) == pAddr and is_valid(comp:GetAttachParent()) then
                        local sLow = resolve_burner_socket_str(inst, comp)
                        -- Prefer main leg burners (SOC_EF_Burner_01/02) for clean majority vote
                        if sLow:find("burner", 1, true) ~= nil and sLow:find("pitchup", 1, true) == nil then
                            local cf = comp:GetForwardVector()
                            local fx = cf.X * pFwd.X + cf.Y * pFwd.Y + cf.Z * pFwd.Z
                            if fx >= 0.0 then fxPosVotes = fxPosVotes + 1 else fxNegVotes = fxNegVotes + 1 end
                        end
                    end
                end
            end)
        end
        if (fxPosVotes + fxNegVotes) == 0 then
            for _, field in ipairs(BURNER_VFX_FIELDS) do
                pcall(function()
                    local list = ctrl[field]
                    if list == nil then return end
                    local n = list:GetArrayNum()
                    for i = 1, n do
                        local inst = list[i]
                        local comp = inst and inst.VFX_Niagara or nil
                        if is_valid(comp) and safe_addr(comp:GetOwner()) == pAddr and is_valid(comp:GetAttachParent()) then
                            local cf = comp:GetForwardVector()
                            local fx = cf.X * pFwd.X + cf.Y * pFwd.Y + cf.Z * pFwd.Z
                            if fx >= 0.0 then fxPosVotes = fxPosVotes + 1 else fxNegVotes = fxNegVotes + 1 end
                        end
                    end
                end)
            end
        end
        canonicalYaw = (fxPosVotes >= fxNegVotes) and 0.0 or 180.0
        S.burnerCanonicalYaw = canonicalYaw
    end

    local legL, legR, wingL, wingR = 0, 0, 0, 0
    for _, field in ipairs(BURNER_VFX_FIELDS) do
        pcall(function()
            local list = ctrl[field]
            if list == nil then return end
            local n = list:GetArrayNum()
            for i = 1, n do
                local inst = list[i]
                local comp = inst and inst.VFX_Niagara or nil
                if is_valid(comp) and safe_addr(comp:GetOwner()) == pAddr then
                    local a = safe_addr(comp)
                    if not S.savedBurners[a] then
                        local par = comp:GetAttachParent()
                        local sock = comp:GetAttachSocketName()
                        local sLow, bestSockStr = resolve_burner_socket_str(inst, comp)
                        -- Fallback parent/socket if AutoManageAttachment detached an inactive burner
                        if (not is_valid(par)) then
                            pcall(function()
                                if is_valid(comp.AutoAttachParent) then par = comp.AutoAttachParent end
                            end)
                            if not is_valid(par) then par = body end
                        end
                        local sockStr = sock and sock:ToString() or "None"
                        if (sockStr == "" or sockStr == "None") and bestSockStr ~= nil then
                            sock = FName(bestSockStr)
                        end
                        -- Save EXACT native FTransform (no Euler / lowercase-pitch loss on Fighter restore!)
                        local origRelTf = comp:GetRelativeTransform()
                        local ws = comp:K2_GetComponentScale()
                        local worldScale = { X = ws.X, Y = ws.Y, Z = ws.Z }

                        -- Permanent classification cache computed ONCE in pristine Fighter mode!
                        local cls = S.burnerClassCache[a]
                        if cls == nil then
                            -- Project component world position onto true AIRCRAFT Right vector (+Y = Right, -Y = Left)
                            -- Leg nozzles sit at +-134 cm; Wing aux nozzles sit at +-592 cm!
                            local cLoc = comp:K2_GetComponentLocation()
                            local localY = (cLoc.X - pLoc.X) * pRgt.X + (cLoc.Y - pLoc.Y) * pRgt.Y + (cLoc.Z - pLoc.Z) * pRgt.Z
                            local isLeft = (localY < 0.0)
                            if sLow:find("_l", 1, true) or sLow:find("_01", 1, true) then
                                isLeft = true
                            elseif sLow:find("_r", 1, true) or sLow:find("_02", 1, true) then
                                isLeft = false
                            end
                            local isWingAux
                            if sLow:find("pitchup", 1, true) ~= nil or sLow:find("_wt_", 1, true) ~= nil then
                                isWingAux = true
                            elseif sLow:find("burner", 1, true) ~= nil then
                                isWingAux = false
                            else
                                isWingAux = (math.abs(localY) >= 280.0)
                            end
                            -- All 4 SK_YF29_Transform nozzle bones share identical (0,0,0,1) Fighter rest axes,
                            -- so every emitter uses the single heading-independent canonicalYaw!
                            cls = {
                                isLeft = isLeft,
                                isWingAux = isWingAux,
                                yaw = canonicalYaw,
                                worldScale = worldScale,
                            }
                            S.burnerClassCache[a] = cls
                        end
                        local targetBone, offX, offY, offZ
                        if cls.isWingAux then
                            targetBone = cls.isLeft and "BN_l_hane_02" or "BN_r_hane_02"
                            offX = CFG.wingOffX
                            offY = cls.isLeft and -CFG.wingOffY or CFG.wingOffY
                            offZ = CFG.wingOffZ
                        else
                            targetBone = cls.isLeft and "BN_l_asi" or "BN_r_asi"
                            offX = CFG.legOffX
                            offY = cls.isLeft and -CFG.legOffY or CFG.legOffY
                            offZ = CFG.legOffZ
                        end
                        local boneRot = { pitch = 0.0, Pitch = 0.0, Yaw = cls.yaw or canonicalYaw, Roll = 0.0 }
                        local useScale = cls.worldScale or worldScale
                        S.savedBurners[a] = {
                            comp = comp,
                            parent = par,
                            socket = sock,
                            relTf = origRelTf,
                            worldScale = useScale,
                            autoManage = comp.bAutoManageAttachment == true,
                            absLoc = comp.bAbsoluteLocation == true,
                            absRot = comp.bAbsoluteRotation == true,
                            absScale = comp.bAbsoluteScale == true,
                            targetBone = targetBone,
                            isWingAux = cls.isWingAux,
                            isLeft = cls.isLeft,
                            boneOffsetTf = S.mathLib:MakeTransform(
                                { X = offX, Y = offY, Z = offZ },
                                boneRot,
                                useScale
                            ),
                        }
                    end
                    local rec = S.savedBurners[a]
                    rec.comp.bAutoManageAttachment = false
                    rec.comp:SetAbsolute(false, false, true)
                    rec.comp:K2_AttachToComponent(S.poseComp, FName(rec.targetBone), 0, 0, 0, false)
                    call_out_noleak(rec.comp, "K2_SetRelativeTransform", 3, rec.boneOffsetTf, false, TF_REUSE_HIT, true)
                    rec.comp:SetWorldScale3D(rec.worldScale)
                    if rec.isWingAux then
                        if rec.isLeft then wingL = wingL + 1 else wingR = wingR + 1 end
                    else
                        if rec.isLeft then legL = legL + 1 else legR = legR + 1 end
                    end
                end
            end
        end)
    end

    if not S.weaponOverridesSuspended then
        reanchor_gun_muzzle_vfx(plane)
    end

    S.vfxBound = true
    if (legL + legR + wingL + wingR) > 0 then
        log(string.format(
            "Re-anchored 4-engine afterburners: %d leg [L=%d,R=%d] + %d wing aux [L=%d,R=%d] (canonicalYaw=%.0f).",
            legL + legR, legL, legR, wingL + wingR, wingL, wingR, canonicalYaw
        ))
    end
end

local function restore_vfx_for_fighter()
    if not S.vfxBound then return end
    restore_gun_muzzle_vfx()
    for a, rec in pairs(S.savedBurners) do
        if is_valid(rec.comp) and safe_addr(rec.comp) == a then
            pcall(function()
                rec.comp.bAutoManageAttachment = false
                if is_valid(rec.parent) then
                    rec.comp:K2_AttachToComponent(rec.parent, rec.socket, 0, 0, 0, false)
                end
                rec.comp:SetAbsolute(rec.absLoc, rec.absRot, rec.absScale)
                if rec.relTf ~= nil then
                    call_out_noleak(rec.comp, "K2_SetRelativeTransform", 3, rec.relTf, false, TF_REUSE_HIT, true)
                end
                rec.comp.bAutoManageAttachment = rec.autoManage
            end)
        end
        S.savedBurners[a] = nil
    end
    for a, rec in pairs(S.savedVapors) do
        if is_valid(rec.comp) and safe_addr(rec.comp) == a then
            pcall(function() rec.comp:SetHiddenInGame(rec.origHidden, false) end)
        end
        S.savedVapors[a] = nil
    end
    S.vfxBound = false
end

local function set_donor_suppressed(plane, suppressed)
    if not is_valid(plane) then return end
    for _, field in ipairs(DONOR_MESH_FIELDS) do
        local ok, comp = pcall(function() return plane[field] end)
        if ok and is_valid(comp) then
            set_comp_render_suppressed(comp, suppressed)
            if suppressed and (field == "PlaneBodyMesh" or field == "LandingGearOnMesh") then
                pcall(function()
                    if comp.VisibilityBasedAnimTickOption ~= 0 then
                        comp.VisibilityBasedAnimTickOption = 0
                    end
                end)
            end
        end
    end
    if suppressed then
        suppress_floating_pilots(plane)
        suppress_mounted_weapons(plane)
        attach_vfx_for_transformed(plane)
    else
        restore_vfx_for_fighter()
        restore_mounted_weapons()
        restore_floating_pilots()
    end
    S.donorSuppressed = suppressed
end

local function set_pose_comp_visible(vis)
    if not is_valid(S.poseComp) then return end
    local finalVis = vis and (not S.inCockpitView)
    if S.poseVisible == finalVis then return end
    pcall(function()
        S.poseComp:SetVisibility(finalVis, false)
        S.poseComp:SetHiddenInGame(not finalVis, false)
    end)
    S.poseVisible = finalVis
end

local function is_cockpit_camera_active(plane)
    local ok, res = pcall(function()
        local view = plane.CameraViewComponent
        if not is_valid(view) then return false end
        local cp = view.CachedCockpitCamera
        if is_valid(cp) and cp:IsActive() then return true end
        local fp = view.CachedFirstPersonCamera
        if is_valid(fp) and fp:IsActive() then return true end
        return false
    end)
    return ok and res == true
end

local function ensure_camera_hook()
    if S.cameraHooked then return end
    S.cameraHooked = true
    pcall(RegisterHook, "/Script/Live.LivePlayerPlane:OnCameraViewChanged",
        function(ctx)
            local p = ctx:get()
            if S.donorSuppressed and safe_addr(p) == S.planeAddr then
                set_donor_suppressed(p, true)
            end
        end,
        function(ctx, viewType)
            local p = ctx:get()
            if safe_addr(p) ~= S.planeAddr then return end
            local vt = nil
            pcall(function() vt = viewType:get() end)
            if type(vt) == "number" then
                S.inCockpitView = (vt == 0 or vt == 1)
            else
                S.inCockpitView = is_cockpit_camera_active(p)
            end
            if S.donorSuppressed then
                set_donor_suppressed(p, true)
                set_pose_comp_visible(true)
            end
        end
    )
end

local function ensure_pose_component(plane)
    local pAddr = safe_addr(plane)
    if pAddr == 0 then return nil end
    if S.planeAddr == pAddr and is_valid(S.poseComp) then
        return S.poseComp
    end

    S.poseComp = nil
    S.planeAddr = pAddr
    pcall(GunSlot.restore)
    GunSlot.boundPlane = nil
    GunSlot.boundPlaneAddr = 0
    GunSlot.boundAct = nil
    GunSlot.gunClassAddr = 0
    GunSlot.logDone = false
    GunSlot.warnDone = false
    GunSlot.verifyLogCount = 0
    S.donorSuppressed = false
    S.poseVisible = false
    S.workPoseValid = false
    S.camCompAddr = 0
    S.camOrig = nil
    S.vfxController = nil
    S.vfxBound = false
    S.savedBurners = {}
    S.burnerClassCache = {}
    S.burnerCanonicalYaw = nil
    S.savedVapors = {}
    S.savedGunMuzzles = {}
    S.gunpodMuzzleFx = nil
    S.gunpodMuzzleActive = false
    S.bellyMuzzleSuppressed = false
    S.savedBellyMuzzleObjs = {}
    S.gunMuzzleAdapter = nil
    clear_gun_socket_state()
    S.gunSocketLogDone = false
    S.nextGunSockCheckClock = 0.0
    S.weaponOverridesSuspended = false
    S.weaponResumeAt = 0.0
    S.savedGunFcsObjs = {}
    S.gunFcsActive = false
    S.gunFcsLogDone = false
    S.gunSocketErrLogDone = false
    S.gunMuzzleReanchorDone = false
    S.gunBulletReaimClock = {}
    S.gunReticleWidget = nil
    S.gunReticleTx = 0.0
    S.gunReticleTy = 0.0
    S.gunReticleLogDone = false
    S.prevPlanePos = nil
    S.prevPlaneVel = nil
    S.emlbMuzzleL = nil
    S.emlbMuzzleR = nil
    S.emlbTurretActive = false
    S.hiddenPilots = {}
    S.hiddenWeaponMeshes = {}
    S.curForm = FORM_F
    S.targetForm = FORM_F
    S.activeClip = nil
    S.clipAlpha = 0.0
    S.bayAlpha = 0.0
    S.gunAimWeight = 0.0
    S.hoverEnterAlpha = 0.0
    S.prevVFwd = nil
    S.prevFwdVec = nil
    S.prevUpVec = nil

    local skelMesh = load_transform_mesh()
    if not is_valid(skelMesh) then return nil end

    local okBody, body = pcall(function() return plane.PlaneBodyMesh end)
    if not (okBody and is_valid(body)) then return nil end

    local okSpawn, comp = pcall(function()
        local tf = S.mathLib:MakeTransform(
            { X = 0.0, Y = 0.0, Z = 0.0 },
            { pitch = 0.0, Pitch = 0.0, Yaw = 0.0, Roll = 0.0 },
            { X = 1.0, Y = 1.0, Z = 1.0 }
        )
        local c = plane:AddComponentByClass(S.poseClass, true, tf, true)
        if not is_valid(c) then return nil end
        if c.SetSkinnedAssetAndUpdate then
            c:SetSkinnedAssetAndUpdate(skelMesh, true)
        else
            c:SetSkeletalMesh(skelMesh)
        end
        c:SetCollisionEnabled(0)
        c:SetBoundsScale(4.0)
        c.VisibilityBasedAnimTickOption = 0
        c:K2_AttachToComponent(body, FName("None"), 2, 2, 2, false)
        c:SetVisibility(false, false)
        c:SetHiddenInGame(true, false)
        plane:FinishAddComponent(c, true, tf)
        return c
    end)
    if not (okSpawn and is_valid(comp)) then
        log("WARN: Failed to spawn PoseableMeshComponent: " .. tostring(comp))
        return nil
    end

    S.poseComp = comp
    S.reuseTf = S.mathLib:MakeTransform(
        { X = 0.0, Y = 0.0, Z = 0.0 },
        { pitch = 0.0, Pitch = 0.0, Yaw = 0.0, Roll = 0.0 },
        { X = 1.0, Y = 1.0, Z = 1.0 }
    )
    if S.boneFNames == nil then
        S.boneFNames = {}
        for i, bn in ipairs(poses.bones) do
            S.boneFNames[i] = FName(bn)
        end
    end
    ensure_camera_hook()
    S.inCockpitView = is_cockpit_camera_active(plane)
    log(string.format("Attached SK_YF29_Transform v3.30-T2.4 (%d bones, hover=%s, gunAim=%s, key=%s, pad=%s).",
        #poses.bones, tostring(hover ~= nil and CFG.hoverEnabled), tostring(CFG.gunAutoAimEnabled),
        tostring(CFG.keyboardKey), tostring(CFG.gamepadKey or "NONE")))
    return comp
end

-- ============================================================================
-- Pose Buffer Sampling & Blending (Zero-GC Flat 7-Float Stride)
-- ============================================================================
local N_BONES = #poses.bones

local function sample_clip_into(clip, alpha, buf)
    local nFrames = #clip
    local fPos = 1.0 + clamp(alpha, 0.0, 1.0) * (nFrames - 1)
    local i0 = math.floor(fPos)
    local i1 = math.min(nFrames, i0 + 1)
    local t = fPos - i0
    local fr0 = clip[i0]
    local fr1 = clip[i1]
    for bi = 1, N_BONES do
        local off = (bi - 1) * 7
        buf[off + 1] = fr0[off + 1] + (fr1[off + 1] - fr0[off + 1]) * t
        buf[off + 2] = fr0[off + 2] + (fr1[off + 2] - fr0[off + 2]) * t
        buf[off + 3] = fr0[off + 3] + (fr1[off + 3] - fr0[off + 3]) * t
        local ax, ay, az, aw = fr0[off + 4], fr0[off + 5], fr0[off + 6], fr0[off + 7]
        local bx, by, bz, bw = fr1[off + 4], fr1[off + 5], fr1[off + 6], fr1[off + 7]
        if (ax * bx + ay * by + az * bz + aw * bw) < 0.0 then
            bx, by, bz, bw = -bx, -by, -bz, -bw
        end
        local qx, qy, qz, qw = qnorm(
            ax + (bx - ax) * t,
            ay + (by - ay) * t,
            az + (bz - az) * t,
            aw + (bw - aw) * t
        )
        buf[off + 4], buf[off + 5], buf[off + 6], buf[off + 7] = qx, qy, qz, qw
    end
end

local function blend_clip_into(clip, alpha, weight, buf, maskIdxs)
    if weight <= 0.001 or clip == nil or #clip == 0 then return end
    weight = clamp(weight, 0.0, 1.0)
    local nFrames = #clip
    local fPos = 1.0 + clamp(alpha, 0.0, 1.0) * (nFrames - 1)
    local i0 = math.floor(fPos)
    local i1 = math.min(nFrames, i0 + 1)
    local t = fPos - i0
    local fr0 = clip[i0]
    local fr1 = clip[i1]

    local function blend_one(bi)
        local off = (bi - 1) * 7
        local sx = fr0[off + 1] + (fr1[off + 1] - fr0[off + 1]) * t
        local sy = fr0[off + 2] + (fr1[off + 2] - fr0[off + 2]) * t
        local sz = fr0[off + 3] + (fr1[off + 3] - fr0[off + 3]) * t
        local ax, ay, az, aw = fr0[off + 4], fr0[off + 5], fr0[off + 6], fr0[off + 7]
        local bx, by, bz, bw = fr1[off + 4], fr1[off + 5], fr1[off + 6], fr1[off + 7]
        if (ax * bx + ay * by + az * bz + aw * bw) < 0.0 then
            bx, by, bz, bw = -bx, -by, -bz, -bw
        end
        local sqx, sqy, sqz, sqw = qnorm(
            ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t, aw + (bw - aw) * t
        )
        local dx, dy, dz = buf[off + 1], buf[off + 2], buf[off + 3]
        buf[off + 1] = dx + (sx - dx) * weight
        buf[off + 2] = dy + (sy - dy) * weight
        buf[off + 3] = dz + (sz - dz) * weight

        local dqx, dqy, dqz, dqw = buf[off + 4], buf[off + 5], buf[off + 6], buf[off + 7]
        if (dqx * sqx + dqy * sqy + dqz * sqz + dqw * sqw) < 0.0 then
            sqx, sqy, sqz, sqw = -sqx, -sqy, -sqz, -sqw
        end
        local rqx, rqy, rqz, rqw = qnorm(
            dqx + (sqx - dqx) * weight,
            dqy + (sqy - dqy) * weight,
            dqz + (sqz - dqz) * weight,
            dqw + (sqw - dqw) * weight
        )
        buf[off + 4], buf[off + 5], buf[off + 6], buf[off + 7] = rqx, rqy, rqz, rqw
    end

    if maskIdxs ~= nil then
        for i = 1, #maskIdxs do
            blend_one(maskIdxs[i])
        end
    else
        for bi = 1, N_BONES do
            blend_one(bi)
        end
    end
end

local function flush_work_pose(comp, buf)
    local tr = S.reuseTf
    local trans = tr.Translation
    local rotQ = tr.Rotation
    local boneNames = S.boneFNames
    for bi = 1, N_BONES do
        local off = (bi - 1) * 7
        trans.X, trans.Y, trans.Z = buf[off + 1], buf[off + 2], buf[off + 3]
        if S.useSplitApi then
            comp:SetBoneLocationByName(boneNames[bi], trans, 1)
            comp:SetBoneRotationByName(boneNames[bi], quat_to_rotator(buf[off + 4], buf[off + 5], buf[off + 6], buf[off + 7]), 1)
        else
            rotQ.X, rotQ.Y, rotQ.Z, rotQ.W = buf[off + 4], buf[off + 5], buf[off + 6], buf[off + 7]
            local ok = pcall(function() comp:SetBoneTransformByName(boneNames[bi], tr, 1) end)
            if not ok then
                S.useSplitApi = true
                comp:SetBoneLocationByName(boneNames[bi], trans, 1)
                comp:SetBoneRotationByName(boneNames[bi], quat_to_rotator(buf[off + 4], buf[off + 5], buf[off + 6], buf[off + 7]), 1)
            end
        end
    end
    S.workPoseValid = true
end

-- ============================================================================
-- Stage T2.1: Macross 30 Pure Aerial Hover Dynamic Pose BlendSpace
-- ============================================================================
local function update_flight_telemetry(plane, dt)
    local ok, vel, fwd, rgt, up = pcall(function()
        return plane:GetVelocity(), plane:GetActorForwardVector(), plane:GetActorRightVector(), plane:GetActorUpVector()
    end)
    if not (ok and vel and fwd and rgt and up) then
        return 1500.0, 0.0, 0.0
    end
    local vFwd = vel.X * fwd.X + vel.Y * fwd.Y + vel.Z * fwd.Z
    local spdKmh = vFwd * 0.036
    local invDt = (dt > 0.002) and (1.0 / dt) or 60.0

    local rawAccel = 0.0
    if S.prevVFwd ~= nil then
        rawAccel = clamp((vFwd - S.prevVFwd) * invDt, -25000.0, 25000.0)
    end
    S.prevVFwd = vFwd
    S.smoothAccel = S.smoothAccel + (rawAccel - S.smoothAccel) * clamp(dt * 4.5, 0.0, 1.0)

    local latRate = 0.0
    if S.prevFwdVec ~= nil and S.prevUpVec ~= nil then
        local dfx = (fwd.X - S.prevFwdVec.X) * invDt
        local dfy = (fwd.Y - S.prevFwdVec.Y) * invDt
        local dfz = (fwd.Z - S.prevFwdVec.Z) * invDt
        local yawRate = dfx * rgt.X + dfy * rgt.Y + dfz * rgt.Z
        local dux = (up.X - S.prevUpVec.X) * invDt
        local duy = (up.Y - S.prevUpVec.Y) * invDt
        local duz = (up.Z - S.prevUpVec.Z) * invDt
        local rollRate = dux * rgt.X + duy * rgt.Y + duz * rgt.Z
        latRate = yawRate * 0.9 + rollRate * 0.55
    end
    S.prevFwdVec = { X = fwd.X, Y = fwd.Y, Z = fwd.Z }
    S.prevUpVec  = { X = up.X,  Y = up.Y,  Z = up.Z  }

    return spdKmh, S.smoothAccel, latRate
end

local function evaluate_hover_pose(plane, dt, buf)
    -- Base transform end pose (used if hover disabled or during 0.30s enter crossfade)
    local endClip = (S.curForm == FORM_G) and poses.clips.f2g or poses.clips.g2b
    sample_clip_into(endClip, 1.0, buf)

    if (not CFG.hoverEnabled) or hover == nil then
        return
    end

    local spdKmh, accel, latRate = update_flight_telemetry(plane, dt)
    S.hoverEnterAlpha = clamp(S.hoverEnterAlpha + dt / 0.30, 0.0, 1.0)
    S.hoverPhase = (S.hoverPhase + dt * 0.33) % 1.0

    local hc = hover.clips
    local inLandingStance = (S.gbLandingMode == true) and (S.landingOnGround or spdKmh < 320.0)
    local latTarget = inLandingStance and 0.0 or clamp(latRate * 1.10, -1.0, 1.0)
    S.hoverLat = S.hoverLat + (latTarget - S.hoverLat) * clamp(dt * 5.0, 0.0, 1.0)

    local enterW = smoothstep(S.hoverEnterAlpha)
    local inThrottle, inBrake = 0.0, 0.0
    pcall(function()
        inThrottle = clamp(plane.InputThrottle or 0.0, 0.0, 1.0)
        inBrake    = clamp(plane.InputBrake or 0.0, 0.0, 1.0)
    end)

    if S.curForm == FORM_G then
        -- GERWALK longitudinal axis:
        --   -1 = airbrake lean (mg290_14) on active braking / sharp deceleration
        --    0 = upright aerial hover idle (mg290_63) at 0..280 km/h (and level touchdown stance in Landing Mode!)
        --   +1 = forward assault cruise/sprint (mg290_13) at 320..2200+ km/h or throttle boost
        local lonTarget
        if inLandingStance then
            lonTarget = 0.0
        elseif inBrake > 0.25 and inThrottle < 0.20 and spdKmh > 60.0 then
            lonTarget = -clamp(math.max(inBrake * 0.90, (accel < -650.0) and ((accel + 650.0) / -2800.0) or 0.0), 0.0, 1.0)
        elseif accel < -750.0 and spdKmh > 120.0 then
            lonTarget = -clamp((accel + 750.0) / -3000.0, 0.0, 1.0)
        elseif spdKmh < 280.0 and inThrottle < 0.25 then
            lonTarget = 0.0
        else
            local spdW = clamp((spdKmh - 260.0) / 1850.0, 0.0, 1.0)
            local thrBoost = clamp((inThrottle - 0.20) * 0.65, 0.0, 0.50)
            local accBoost = clamp((accel - 550.0) / 3200.0, 0.0, 0.45)
            lonTarget = clamp(spdW + math.max(thrBoost, accBoost), 0.0, 1.0)
        end
        S.hoverLon = S.hoverLon + (lonTarget - S.hoverLon) * clamp(dt * 4.5, 0.0, 1.0)

        -- Blend idle -> back/fwd -> lateral hover
        blend_clip_into(hc.g_idle, S.hoverPhase, enterW, buf, nil)
        if S.hoverLon < -0.02 then
            blend_clip_into(hc.g_back, S.hoverPhase, (-S.hoverLon) * enterW, buf, nil)
        elseif S.hoverLon > 0.02 then
            blend_clip_into(hc.g_fwd, S.hoverPhase, S.hoverLon * enterW, buf, nil)
        end
        if S.hoverLat < -0.04 then
            blend_clip_into(hc.g_left, S.hoverPhase, (-S.hoverLat) * 0.75 * enterW, buf, nil)
        elseif S.hoverLat > 0.04 then
            blend_clip_into(hc.g_right, S.hoverPhase, S.hoverLat * 0.75 * enterW, buf, nil)
        end
    elseif S.curForm == FORM_B then
        -- Battroid longitudinal axis:
        --   -1 = airbrake lean (mb290_37) on active braking / sharp deceleration
        --    0 = upright aerial hover idle (mb290_63) at 0..260 km/h (and upright standing stance in Landing Mode!)
        --   +1 = forward combat cruise (mb290_36) at 260..1650 km/h
        --   +2 = super-robot vernier forward-lean boost (mb290_46) at 1650..3050 km/h or full AB!
        local lonTarget
        if inLandingStance then
            lonTarget = 0.0
        elseif inBrake > 0.25 and inThrottle < 0.20 and spdKmh > 60.0 then
            lonTarget = -clamp(math.max(inBrake * 0.92, (accel < -650.0) and ((accel + 650.0) / -2800.0) or 0.0), 0.0, 1.0)
        elseif accel < -750.0 and spdKmh > 120.0 then
            lonTarget = -clamp((accel + 750.0) / -3000.0, 0.0, 1.0)
        elseif spdKmh < 260.0 and inThrottle < 0.25 then
            lonTarget = 0.0
        elseif spdKmh < 1650.0 and inThrottle < 0.75 and accel < 1600.0 then
            local spdW = clamp((spdKmh - 240.0) / 1400.0, 0.0, 1.0)
            local thrW = clamp((inThrottle - 0.15) * 0.55, 0.0, 0.40)
            lonTarget = clamp(math.max(spdW, thrW), 0.0, 1.0)
        else
            local boostSpd = clamp((spdKmh - 1500.0) / 1400.0, 0.0, 1.0)
            local boostThr = (spdKmh > 550.0 and inThrottle > 0.70) and clamp((inThrottle - 0.70) / 0.30, 0.0, 1.0) or 0.0
            local boostAcc = clamp((accel - 1100.0) / 3000.0, 0.0, 1.0)
            lonTarget = 1.0 + clamp(math.max(boostSpd, boostThr, boostAcc), 0.0, 1.0)
        end
        S.hoverLon = S.hoverLon + (lonTarget - S.hoverLon) * clamp(dt * 4.2, 0.0, 1.0)

        blend_clip_into(hc.b_idle, S.hoverPhase, enterW, buf, nil)
        if S.hoverLon < -0.02 then
            blend_clip_into(hc.b_back, S.hoverPhase, (-S.hoverLon) * enterW, buf, nil)
        elseif S.hoverLon <= 1.0 then
            if S.hoverLon > 0.02 then
                blend_clip_into(hc.b_fwd, S.hoverPhase, S.hoverLon * enterW, buf, nil)
            end
        else
            blend_clip_into(hc.b_fwd, S.hoverPhase, enterW, buf, nil)
            blend_clip_into(hc.b_boost, S.hoverPhase, (S.hoverLon - 1.0) * enterW, buf, nil)
        end
        if S.hoverLat < -0.04 then
            blend_clip_into(hc.b_left, S.hoverPhase, (-S.hoverLat) * 0.70 * enterW, buf, nil)
        elseif S.hoverLat > 0.04 then
            blend_clip_into(hc.b_right, S.hoverPhase, S.hoverLat * 0.70 * enterW, buf, nil)
        end
    end

    -- Enforce exact rigid leg bone lengths after component-space blending (0.00 mm hip/thigh/knee/ankle separation!)
    local legLinks = (S.curForm == FORM_B) and LEG_LINKS_B or LEG_LINKS_G
    if legLinks ~= nil then
        for i = 1, #legLinks do
            local lk = legLinks[i]
            local po = (lk.pi - 1) * 7
            local co = (lk.ci - 1) * 7
            local rx, ry, rz = qrot(buf[po + 4], buf[po + 5], buf[po + 6], buf[po + 7], lk.lx, lk.ly, lk.lz)
            buf[co + 1] = buf[po + 1] + rx
            buf[co + 2] = buf[po + 2] + ry
            buf[co + 3] = buf[po + 3] + rz
        end
    end
end

-- ============================================================================
-- Stage T2.2: GUN (we_290) Auto-Aiming Enemy Tracker + Live Muzzle Solution
-- ============================================================================
local function is_live_enemy_target(tgt, plane)
    if not (is_valid(tgt) and safe_addr(tgt) ~= safe_addr(plane)) then return false end
    local ok, alive = pcall(function()
        if tgt.IsAlive and tgt:IsAlive() == false then return false end
        if tgt.IsActivated and tgt:IsActivated() == false then return false end
        if tgt.GetHealth then
            local hp = tgt:GetHealth()
            if type(hp) == "number" and hp <= 0.0 then return false end
        end
        return true
    end)
    return ok and alive == true
end

get_plane_velocity_safe = function(plane, pLoc, now)
    local pvx, pvy, pvz = 0.0, 0.0, 0.0
    local okV, vObj = pcall(function() return plane:GetVelocity() end)
    if okV and vObj then
        pvx, pvy, pvz = vObj.X, vObj.Y, vObj.Z
    end
    if (pvx * pvx + pvy * pvy + pvz * pvz) < 2500.0 then
        if S.prevPlanePos ~= nil and (now - S.prevPlaneClock) > 0.005 and (now - S.prevPlaneClock) < 0.35 then
            local idt = 1.0 / (now - S.prevPlaneClock)
            pvx = (pLoc.X - S.prevPlanePos.X) * idt
            pvy = (pLoc.Y - S.prevPlanePos.Y) * idt
            pvz = (pLoc.Z - S.prevPlanePos.Z) * idt
            S.prevPlaneVel = { X = pvx, Y = pvy, Z = pvz }
        elseif S.prevPlaneVel ~= nil then
            pvx, pvy, pvz = S.prevPlaneVel.X, S.prevPlaneVel.Y, S.prevPlaneVel.Z
        end
    else
        S.prevPlaneVel = { X = pvx, Y = pvy, Z = pvz }
    end
    S.prevPlanePos = { X = pLoc.X, Y = pLoc.Y, Z = pLoc.Z }
    S.prevPlaneClock = now
    return pvx, pvy, pvz
end

local function compute_gun_lead_for_target(plane, tgt, now, pLoc, shoulderWorld, fwd, rgt, up, maxYaw, maxPitch)
    if not is_live_enemy_target(tgt, plane) then return nil, nil, nil, nil, nil end
    local tLoc = GunSlot.get_target_hit_center(tgt)
    if tLoc == nil then return nil, nil, nil, nil, nil end

    local dx0 = tLoc.X - shoulderWorld.X
    local dy0 = tLoc.Y - shoulderWorld.Y
    local dz0 = tLoc.Z - shoulderWorld.Z
    local dist0 = math.sqrt(dx0 * dx0 + dy0 * dy0 + dz0 * dz0)
    if dist0 < 150.0 or dist0 > (CFG.gunAimMaxRangeM * 100.0) then
        return nil, nil, nil, nil, nil
    end

    -- Target velocity (native GetVelocity or finite difference fallback)
    local vx, vy, vz = 0.0, 0.0, 0.0
    local okV, vObj = pcall(function() return tgt:GetVelocity() end)
    if okV and vObj then
        vx, vy, vz = vObj.X, vObj.Y, vObj.Z
    end
    local tAddr = safe_addr(tgt)
    if (vx * vx + vy * vy + vz * vz) < 2500.0 then
        if S.lastTgtAddr == tAddr and S.lastTgtPos ~= nil and (now - S.lastTgtClock) > 0.005 and (now - S.lastTgtClock) < 0.35 then
            local idt = 1.0 / (now - S.lastTgtClock)
            vx = (tLoc.X - S.lastTgtPos.X) * idt
            vy = (tLoc.Y - S.lastTgtPos.Y) * idt
            vz = (tLoc.Z - S.lastTgtPos.Z) * idt
            S.lastTgtVel = { X = vx, Y = vy, Z = vz }
        elseif S.lastTgtAddr == tAddr and S.lastTgtVel ~= nil then
            vx, vy, vz = S.lastTgtVel.X, S.lastTgtVel.Y, S.lastTgtVel.Z
        end
    else
        S.lastTgtVel = { X = vx, Y = vy, Z = vz }
    end
    S.lastTgtAddr = tAddr
    S.lastTgtPos = { X = tLoc.X, Y = tLoc.Y, Z = tLoc.Z }
    S.lastTgtClock = now

    -- Exact 2-pass iterative lead-intercept accounting for V_plane closing speed along intercept axis!
    local pvx, pvy, pvz = get_plane_velocity_safe(plane, pLoc, now)
    local invD0 = 1.0 / dist0
    local u0x, u0y, u0z = dx0 * invD0, dy0 * invD0, dz0 * invD0
    local vPar = pvx * u0x + pvy * u0y + pvz * u0z
    local vpx, vpy, vpz = pvx - vPar * u0x, pvy - vPar * u0y, pvz - vPar * u0z
    local vpSq = vpx * vpx + vpy * vpy + vpz * vpz
    local sSq = GUN_BULLET_SPEED * GUN_BULLET_SPEED
    local vEff = GUN_BULLET_SPEED
    if vpSq < sSq * 0.90 then
        vEff = clamp(vPar + math.sqrt(sSq - vpSq), GUN_BULLET_SPEED * 0.40, GUN_BULLET_SPEED * 1.60)
    end

    local lat = 0.008
    local tof = clamp(dist0 / vEff, 0.0, 1.50) + lat
    local lx1, ly1, lz1 = tLoc.X + vx * tof, tLoc.Y + vy * tof, tLoc.Z + vz * tof
    local d1 = math.sqrt((lx1 - shoulderWorld.X)^2 + (ly1 - shoulderWorld.Y)^2 + (lz1 - shoulderWorld.Z)^2)
    if d1 >= 100.0 then
        tof = clamp(d1 / vEff, 0.0, 1.50) + lat
    end

    local leadWorld = {
        X = tLoc.X + vx * tof,
        Y = tLoc.Y + vy * tof,
        Z = tLoc.Z + vz * tof,
    }
    local wx = leadWorld.X - shoulderWorld.X
    local wy = leadWorld.Y - shoulderWorld.Y
    local wz = leadWorld.Z - shoulderWorld.Z
    local wLen = math.sqrt(wx * wx + wy * wy + wz * wz)
    if wLen < 100.0 then return nil, nil, nil, nil, nil end
    wx, wy, wz = wx / wLen, wy / wLen, wz / wLen

    local lx = wx * fwd.X + wy * fwd.Y + wz * fwd.Z
    local ly = wx * rgt.X + wy * rgt.Y + wz * rgt.Z
    local lz = wx * up.X  + wy * up.Y  + wz * up.Z
    local yawDeg   = math.deg(atan2(ly, lx))
    local pitchDeg = math.deg(atan2(lz, math.sqrt(lx * lx + ly * ly)))
    if math.abs(yawDeg) <= maxYaw and math.abs(pitchDeg) <= maxPitch then
        return tgt, leadWorld, lx, ly, lz
    end
    return nil, nil, nil, nil, nil
end

local function resolve_gun_target_lead(plane, now, pLoc, shoulderWorld, fwd, rgt, up, maxYaw, maxPitch)
    -- Priority 1: Player's native HUD SelectedTarget
    local tgt = nil
    pcall(function() tgt = plane:GetSelectedTarget() end)
    if not is_valid(tgt) then
        pcall(function()
            local tsc = plane.TargetSelectionComponent
            if is_valid(tsc) then tgt = tsc.SelectedTarget end
        end)
    end
    if is_valid(tgt) then
        local t, lw, lx, ly, lz = compute_gun_lead_for_target(plane, tgt, now, pLoc, shoulderWorld, fwd, rgt, up, maxYaw, maxPitch)
        if lw ~= nil then return t, lw, lx, ly, lz end
    end

    -- Priority 2: Closest live enemy inside forward firing cone from TargetForwardCandidates
    local bestT, bestLW, bestLx, bestLy, bestLz = nil, nil, 1.0, 0.0, 0.0
    local bestScore = 1e18
    pcall(function()
        local tsc = plane.TargetSelectionComponent
        if not is_valid(tsc) then return end
        local arr = tsc.TargetForwardCandidates
        if arr == nil then return end
        local n = math.min(arr:GetArrayNum(), 16)
        for i = 1, n do
            local cand = arr[i]
            if is_valid(cand) then
                local t, lw, lx, ly, lz = compute_gun_lead_for_target(plane, cand, now, pLoc, shoulderWorld, fwd, rgt, up, maxYaw, maxPitch)
                if lw ~= nil then
                    local ang = math.deg(math.acos(clamp(lx, -1.0, 1.0)))
                    local dx, dy, dz = lw.X - shoulderWorld.X, lw.Y - shoulderWorld.Y, lw.Z - shoulderWorld.Z
                    local dist = math.sqrt(dx * dx + dy * dy + dz * dz)
                    local sc = ang * 180.0 + dist * 0.01
                    if sc < bestScore then
                        bestScore = sc
                        bestT, bestLW, bestLx, bestLy, bestLz = t, lw, lx, ly, lz
                    end
                end
            end
        end
    end)
    if bestLW ~= nil then
        return bestT, bestLW, bestLx, bestLy, bestLz
    end
    S.lastTgtAddr = 0
    return nil, nil, nil, nil, nil
end

local function rotate_bone_subset_around_pivot(buf, idxs, px, py, pz, qx, qy, qz, qw)
    for i = 1, #idxs do
        local off = (idxs[i] - 1) * 7
        local bx, by, bz = buf[off + 1] - px, buf[off + 2] - py, buf[off + 3] - pz
        local rx, ry, rz = qrot(qx, qy, qz, qw, bx, by, bz)
        buf[off + 1], buf[off + 2], buf[off + 3] = px + rx, py + ry, pz + rz
        local nqx, nqy, nqz, nqw = qnorm(qmul(qx, qy, qz, qw, buf[off + 4], buf[off + 5], buf[off + 6], buf[off + 7]))
        buf[off + 4], buf[off + 5], buf[off + 6], buf[off + 7] = nqx, nqy, nqz, nqw
    end
end

local function enforce_rigid_arm_links(buf, form)
    local links = (form == FORM_B) and ARM_LINKS_B or ARM_LINKS_G
    if links == nil then return end
    for i = 1, #links do
        local lk = links[i]
        local po = (lk.pi - 1) * 7
        local co = (lk.ci - 1) * 7
        local rx, ry, rz = qrot(buf[po + 4], buf[po + 5], buf[po + 6], buf[po + 7], lk.lx, lk.ly, lk.lz)
        buf[co + 1] = buf[po + 1] + rx
        buf[co + 2] = buf[po + 2] + ry
        buf[co + 3] = buf[po + 3] + rz
    end
end

local function apply_gun_aim_overlay(plane, now, dt, buf)
    S.liveAimActive = false
    S.liveLeadWorld = nil

    if S.weaponOverridesSuspended then
        S.gunAimWeight = 0.0
        enforce_rigid_arm_links(buf, S.curForm)
        return
    end

    if (not CFG.gunAutoAimEnabled) or hover == nil or IDX_R_KATA == nil or IDX_R_BUKI == nil then
        S.gunAimWeight = 0.0
        enforce_rigid_arm_links(buf, S.curForm)
        return
    end

    local okTf, pLoc, fwd, rgt, up = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector(), plane:GetActorUpVector()
    end)
    if not (okTf and pLoc and fwd and rgt and up) then return end

    -- First lock arm bone lengths cleanly after component-space hover blending (0.00 mm wrist/hand gap!)
    enforce_rigid_arm_links(buf, S.curForm)

    local kOff = (IDX_R_KATA - 1) * 7
    local kx, ky, kz = buf[kOff + 1], buf[kOff + 2], buf[kOff + 3]
    local shoulderWorld = {
        X = pLoc.X + fwd.X * kx + rgt.X * ky + up.X * kz,
        Y = pLoc.Y + fwd.Y * kx + rgt.Y * ky + up.Y * kz,
        Z = pLoc.Z + fwd.Z * kx + rgt.Z * ky + up.Z * kz,
    }

    local firingNow = (now < S.gunFireRecoilUntil)
    local maxYaw   = (S.curForm == FORM_B) and 68.0 or 62.0
    local maxPitch = (S.curForm == FORM_B) and 55.0 or 48.0
    local tgt, leadWorld, lx, ly, lz = resolve_gun_target_lead(plane, now, pLoc, shoulderWorld, fwd, rgt, up, maxYaw, maxPitch)

    local wantAim = (leadWorld ~= nil)
    local wantDx, wantDy, wantDz = 1.0, 0.0, 0.0
    if wantAim then
        -- Clamp visual arm aim direction to natural biomechanical cone (46 deg yaw / 42 deg pitch)
        -- while S.gunMuzzleAdapter + HUD FCS still track the full 68 deg firing cone!
        local rawYaw = clamp(math.deg(atan2(ly, lx)), -46.0, 46.0)
        local rawPit = clamp(math.deg(atan2(lz, math.sqrt(lx * lx + ly * ly))), -36.0, 42.0)
        local yr, pr = math.rad(rawYaw), math.rad(rawPit)
        local cp = math.cos(pr)
        wantDx, wantDy, wantDz = cp * math.cos(yr), cp * math.sin(yr), math.sin(pr)
        S.liveAimActive = true
        S.liveLeadWorld = leadWorld
    end

    -- Raise gunpod whenever locked enemy is in firing cone (Option 1) OR while actively firing GUN
    local activeAim = wantAim or firingNow
    if activeAim then
        S.gunAimWeight = clamp(S.gunAimWeight + dt * 9.0, 0.0, 1.0)
        local sb = clamp(dt * 22.0, 0.0, 1.0)
        local sx = S.gunAimDirX + (wantDx - S.gunAimDirX) * sb
        local sy = S.gunAimDirY + (wantDy - S.gunAimDirY) * sb
        local sz = S.gunAimDirZ + (wantDz - S.gunAimDirZ) * sb
        local sl = math.sqrt(sx * sx + sy * sy + sz * sz)
        if sl > 1e-4 then
            S.gunAimDirX, S.gunAimDirY, S.gunAimDirZ = sx / sl, sy / sl, sz / sl
        end
    else
        S.gunAimWeight = clamp(S.gunAimWeight - dt * 3.5, 0.0, 1.0)
    end

    if S.gunAimWeight > 0.005 then
        local w = smoothstep(S.gunAimWeight)
        kx, ky, kz = buf[kOff + 1], buf[kOff + 2], buf[kOff + 3]
        local bOff = (IDX_R_BUKI - 1) * 7
        local curDx, curDy, curDz = qrot(buf[bOff + 4], buf[bOff + 5], buf[bOff + 6], buf[bOff + 7], -1.0, 0.0, 0.0)
        local cl = math.sqrt(curDx * curDx + curDy * curDy + curDz * curDz)
        if cl > 1e-4 then curDx, curDy, curDz = curDx / cl, curDy / cl, curDz / cl end

        local fqx, fqy, fqz, fqw = qfrom_to(curDx, curDy, curDz, S.gunAimDirX, S.gunAimDirY, S.gunAimDirZ)
        local dqx, dqy, dqz, dqw = qslerp_id(fqx, fqy, fqz, fqw, w)

        -- Pure rotational recoil kick around shoulder pivot (ZERO elbow/forearm detachment!)
        if firingNow then
            S.gunRecoilPhase = S.gunRecoilPhase + dt * 65.0
            local kickDeg = (0.55 + 0.45 * math.sin(S.gunRecoilPhase)) * 2.2
            local rqx, rqy, rqz, rqw = qaxis(0.0, 1.0, 0.0, math.rad(-kickDeg))
            dqx, dqy, dqz, dqw = qnorm(qmul(rqx, rqy, rqz, rqw, dqx, dqy, dqz, dqw))
        end

        rotate_bone_subset_around_pivot(buf, RIGHT_ARM_IDXS, kx, ky, kz, dqx, dqy, dqz, dqw)

        -- In Battroid, smoothly swing the left arm + shield into a natural balanced guard stance
        -- instead of leaving the left hand hovering in midair where the gunpod foregrip used to be!
        if S.curForm == FORM_B and IDX_L_KATA ~= nil then
            local lo = (IDX_L_KATA - 1) * 7
            local lqx1, lqy1, lqz1, lqw1 = qaxis(0.0, 0.0, 1.0, math.rad(-26.0 * w))
            local lqx2, lqy2, lqz2, lqw2 = qaxis(0.0, 1.0, 0.0, math.rad(18.0 * w))
            local lqx, lqy, lqz, lqw = qnorm(qmul(lqx1, lqy1, lqz1, lqw1, lqx2, lqy2, lqz2, lqw2))
            rotate_bone_subset_around_pivot(buf, LEFT_ARM_IDXS, buf[lo + 1], buf[lo + 2], buf[lo + 3], lqx, lqy, lqz, lqw)
        end

        if IDX_KUBI ~= nil then
            local hOff = (IDX_KUBI - 1) * 7
            local hqx, hqy, hqz, hqw = qslerp_id(dqx, dqy, dqz, dqw, 0.45)
            rotate_bone_subset_around_pivot(buf, HEAD_LOOK_IDXS, buf[hOff + 1], buf[hOff + 2], buf[hOff + 3], hqx, hqy, hqz, hqw)
        end
    end

    -- Final rigid arm-link lock pass (guarantees 0.00 mm wrist/hand/shield/elbow separation!)
    enforce_rigid_arm_links(buf, S.curForm)

    local bOff = (IDX_R_BUKI - 1) * 7
    local bqx, bqy, bqz, bqw = buf[bOff + 4], buf[bOff + 5], buf[bOff + 6], buf[bOff + 7]
    local mox, moy, moz = qrot(bqx, bqy, bqz, bqw, -760.0, -76.0, -36.0)
    S.liveMuzzleLocalX = buf[bOff + 1] + mox
    S.liveMuzzleLocalY = buf[bOff + 2] + moy
    S.liveMuzzleLocalZ = buf[bOff + 3] + moz
    S.liveBarrelLocalX, S.liveBarrelLocalY, S.liveBarrelLocalZ = qrot(bqx, bqy, bqz, bqw, -1.0, 0.0, 0.0)

    -- Keep Frame-0 GUN WeaponSockets SceneComponent adapter locked to exact live we_290 barrel tip + V_plane cancellation!
    -- Fast-path validates TArray data addresses at 2 Hz in active combat (never touches weapons during landing/resupply!).
    if (not S.gunSocketsBound) or now >= (S.nextGunSockCheckClock or 0.0) then
        S.nextGunSockCheckClock = now + 0.50
        bind_gun_muzzle_adapter(plane)
    end
    if not S.gunFcsActive then
        enable_gun_fcs_for_gb(plane)
    end
    sync_gun_muzzle_adapter(plane, pLoc, fwd, rgt, up, now, dt)
end

-- ============================================================================
-- Stage T2.4: EMLB Dorsal (G) / Over-Shoulder (B) Twin Beam Cannon Turret
-- ============================================================================
local function apply_emlb_turret_overlay(buf, deployAlpha, pitchDeg, yawDeg)
    S.emlbTurretActive = false
    S.emlbMuzzleL = nil
    S.emlbMuzzleR = nil
    if hover == nil or hover.rest_pos_ue == nil or IDX_SE1 == nil or IDX_SE2 == nil or IDX_SE3 == nil then
        return
    end
    local a = clamp(deployAlpha or 0.0, 0.0, 1.0)
    if a <= 0.01 then return end

    local e = smoothstep(a)
    local restUE = hover.rest_pos_ue
    local rSe2 = restUE["BN_se2"]
    local rSe3 = restUE["BN_se3"]
    if rSe2 == nil or rSe3 == nil then return end

    local o2 = (IDX_SE2 - 1) * 7
    local s2x, s2y, s2z = buf[o2 + 1], buf[o2 + 2], buf[o2 + 3]
    local s2qx, s2qy, s2qz, s2qw = buf[o2 + 4], buf[o2 + 5], buf[o2 + 6], buf[o2 + 7]

    -- 1. Pure kinematic hinge of BN_se2 around its real base pivot on BN_se1 (0.00 mm gap to backplate!)
    --    GERWALK: +78 deg (exact Fighter SM_PP0026_su47_SWP2 rise angle)
    --    Battroid: +122 deg (clears folded backpack & rises cleanly over shoulders/head)
    local boomDeg = (S.curForm == FORM_G) and 78.0 or 122.0
    local hqx, hqy, hqz, hqw = qaxis(0.0, 1.0, 0.0, math.rad(boomDeg * e))
    local bqx, bqy, bqz, bqw = qnorm(qmul(s2qx, s2qy, s2qz, s2qw, hqx, hqy, hqz, hqw))
    buf[o2 + 4], buf[o2 + 5], buf[o2 + 6], buf[o2 + 7] = bqx, bqy, bqz, bqw

    -- 2. Lock BN_se3 gimbal hub to the EXACT rotated distal tip of BN_se2 throughout the entire arc (0.00 mm gap!)
    local d23x = rSe3[1] - rSe2[1]
    local d23y = rSe3[2] - rSe2[2]
    local d23z = rSe3[3] - rSe2[3]
    local hox, hoy, hoz = qrot(bqx, bqy, bqz, bqw, d23x, d23y, d23z)
    local hubX, hubY, hubZ = s2x + hox, s2y + hoy, s2z + hoz

    -- 3. Aim quaternion in UE5 (X fwd, Y right, Z up):
    --    +Yaw rotates +X toward +Y -> +Z axis (+yawRad)
    --    +Pitch tilts +X UP toward +Z -> -Y axis (-pitchRad)
    local yqx, yqy, yqz, yqw = qaxis(0.0, 0.0, 1.0, math.rad(yawDeg or 0.0))
    local pqx, pqy, pqz, pqw = qaxis(0.0, 1.0, 0.0, math.rad(-(pitchDeg or 0.0)))
    local aqx, aqy, aqz, aqw = qnorm(qmul(yqx, yqy, yqz, yqw, pqx, pqy, pqz, pqw))

    -- Smoothly transition turret orientation from stowed-on-boom (bqx..bqw) to level-aimed (aqx..aqw)
    if (bqx * aqx + bqy * aqy + bqz * aqz + bqw * aqw) < 0.0 then
        aqx, aqy, aqz, aqw = -aqx, -aqy, -aqz, -aqw
    end
    local tqx, tqy, tqz, tqw = qnorm(
        bqx + (aqx - bqx) * e, bqy + (aqy - bqy) * e, bqz + (aqz - bqz) * e, bqw + (aqw - bqw) * e
    )

    -- 4. Place all turret parts rigidly on hub + smooth Fighter-parity cowl separation & barrel extension
    local slideE = smoothstep(clamp((e - 0.20) / 0.80, 0.0, 1.0))
    for i = 1, #TURRET_PARTS do
        local tp = TURRET_PARTS[i]
        local rp = restUE[tp.name]
        if rp ~= nil then
            local rx = (rp[1] - rSe3[1]) + (tp.slideX * slideE)
            local ry = rp[2] - rSe3[2]
            local rz = rp[3] - rSe3[3]
            local ox, oy, oz = qrot(tqx, tqy, tqz, tqw, rx, ry, rz)
            local off = (tp.idx - 1) * 7
            buf[off + 1] = hubX + ox
            buf[off + 2] = hubY + oy
            buf[off + 3] = hubZ + oz
            buf[off + 4] = tqx
            buf[off + 5] = tqy
            buf[off + 6] = tqz
            buf[off + 7] = tqw
        end
    end

    -- Cache exact twin EMLB barrel tips in aircraft-local UE5 cm (BN_l/r_cannon front tip is +324 cm ahead of bone!)
    if IDX_L_CAN and IDX_R_CAN and e > 0.35 then
        local ol = (IDX_L_CAN - 1) * 7
        local or_ = (IDX_R_CAN - 1) * 7
        local tlx, tly, tlz = qrot(buf[ol + 4], buf[ol + 5], buf[ol + 6], buf[ol + 7], 324.0, 0.0, 0.0)
        local trx, try_, trz = qrot(buf[or_ + 4], buf[or_ + 5], buf[or_ + 6], buf[or_ + 7], 324.0, 0.0, 0.0)
        S.emlbMuzzleL = { buf[ol + 1] + tlx, buf[ol + 2] + tly, buf[ol + 3] + tlz }
        S.emlbMuzzleR = { buf[or_ + 1] + trx, buf[or_ + 2] + try_, buf[or_ + 3] + trz }
        S.emlbTurretActive = true
    end
end

-- ============================================================================
-- Stage T2.3: DX Chogokin Leg Micro-Missile Bays (G & B ONLY on 6AAM)
-- ============================================================================
local function apply_dx_leg_bays_overlay(buf, wantOpen, dt)
    if hover == nil or hover.rest_pos_ue == nil or hover.lower_cover_hinge_ue == nil then
        S.bayAlpha = 0.0
        return
    end
    if wantOpen then
        S.bayAlpha = clamp(S.bayAlpha + dt / 0.42, 0.0, 1.0)
    else
        S.bayAlpha = clamp(S.bayAlpha - dt / 0.40, 0.0, 1.0)
    end
    if S.bayAlpha <= 0.002 then return end

    local swAlpha = smoothstep(clamp(S.bayAlpha / 0.65, 0.0, 1.0))
    local cvAlpha = smoothstep(clamp((S.bayAlpha - 0.35) / 0.65, 0.0, 1.0))
    local restUE  = hover.rest_pos_ue
    local lowHingeUE = hover.lower_cover_hinge_ue
    local covRadBase = math.rad(CFG.legBayCoverDeg) * cvAlpha

    for i = 1, #DX_BAY_SPECS do
        local sp = DX_BAY_SPECS[i]
        if sp.suneIdx and sp.podIdx and sp.covIdx then
            local sOff = (sp.suneIdx - 1) * 7
            local spx, spy, spz = buf[sOff + 1], buf[sOff + 2], buf[sOff + 3]
            local sqx, sqy, sqz, sqw = qnorm(buf[sOff + 4], buf[sOff + 5], buf[sOff + 6], buf[sOff + 7])

            -- Automatic horizon-leveling swivel around shin local +Y (exact same direction for upper & lower!)
            local upX = qrot(sqx, sqy, sqz, sqw, 1.0, 0.0, 0.0)
            local fwX = qrot(sqx, sqy, sqz, sqw, 0.0, 0.0, -1.0)
            local thetaRad = atan2(fwX, upX) * swAlpha

            local rSune = restUE[sp.sune]
            local rPod  = restUE[sp.pod]
            local rCov  = restUE[sp.cov]

            -- Pod position in sune local (+ subtle outward pop along side pin)
            local prx = rPod[1] - rSune[1]
            local pry = (rPod[2] - rSune[2]) + sp.sideUE * CFG.legBayPopCm * swAlpha
            local prz = rPod[3] - rSune[3]
            local owx, owy, owz = qrot(sqx, sqy, sqz, sqw, prx, pry, prz)
            local ppx, ppy, ppz = spx + owx, spy + owy, spz + owz

            local swx, swy, swz, sww = qaxis(0.0, 1.0, 0.0, thetaRad)
            local pqx, pqy, pqz, pqw = qnorm(qmul(sqx, sqy, sqz, sqw, swx, swy, swz, sww))

            -- Cover opening around rear (-X) hinge (virtual rear hinge for lower pods!)
            local cqx, cqy, cqz, cqw = qaxis(0.0, 0.0, 1.0, sp.sideUE * covRadBase)
            local crx, cry, crz
            if not sp.isLower then
                crx = rCov[1] - rPod[1]
                cry = rCov[2] - rPod[2]
                crz = rCov[3] - rPod[3]
            else
                local hu = lowHingeUE[sp.cov]
                local hpx, hpy, hpz = hu[1] - rPod[1], hu[2] - rPod[2], hu[3] - rPod[3]
                local rcx, rcy, rcz = qrot(cqx, cqy, cqz, cqw, rCov[1] - hu[1], rCov[2] - hu[2], rCov[3] - hu[3])
                crx, cry, crz = hpx + rcx, hpy + rcy, hpz + rcz
            end
            local cwx, cwy, cwz = qrot(pqx, pqy, pqz, pqw, crx, cry, crz)
            local covpx, covpy, covpz = ppx + cwx, ppy + cwy, ppz + cwz
            local covqx, covqy, covqz, covqw = qnorm(qmul(pqx, pqy, pqz, pqw, cqx, cqy, cqz, cqw))

            local pOff = (sp.podIdx - 1) * 7
            buf[pOff + 1], buf[pOff + 2], buf[pOff + 3] = ppx, ppy, ppz
            buf[pOff + 4], buf[pOff + 5], buf[pOff + 6], buf[pOff + 7] = pqx, pqy, pqz, pqw

            local cOff = (sp.covIdx - 1) * 7
            buf[cOff + 1], buf[cOff + 2], buf[cOff + 3] = covpx, covpy, covpz
            buf[cOff + 4], buf[cOff + 5], buf[cOff + 6], buf[cOff + 7] = covqx, covqy, covqz, covqw
        end
    end
end

-- ============================================================================
-- Camera & Input
-- ============================================================================
local function apply_camera_offset(plane, newBack, newUp, newSide)
    local ok, cam = pcall(function()
        local view = plane.CameraViewComponent
        return is_valid(view) and view.CachedThirdPersonCameraInput or nil
    end)
    if not (ok and is_valid(cam)) then return end

    local cAddr = safe_addr(cam)
    if S.camCompAddr ~= cAddr or S.camOrig == nil then
        local orig = {}
        local okRead = pcall(function()
            for _, field in ipairs(CAM_FIELDS) do
                local loc = cam[field]
                orig[field] = { X = loc.X, Y = loc.Y, Z = loc.Z }
            end
        end)
        if not okRead then return end
        S.camCompAddr = cAddr
        S.camOrig = orig
        S.curCamBack = 0.0
        S.curCamUp = 0.0
        S.curCamSide = 0.0
    end

    if math.abs(newBack - S.curCamBack) < 0.05 and math.abs(newUp - S.curCamUp) < 0.05 and math.abs(newSide - S.curCamSide) < 0.05 then
        return
    end
    S.curCamBack = newBack
    S.curCamUp = newUp
    S.curCamSide = newSide

    pcall(function()
        for _, field in ipairs(CAM_FIELDS) do
            local o = S.camOrig[field]
            cam[field].X = o.X - newBack
            cam[field].Y = o.Y + newSide
            cam[field].Z = o.Z + newUp
        end
    end)
end

local function get_form_cam(form)
    if form == FORM_G then
        return CFG.gCamBack, CFG.gCamUp, CFG.gCamSide
    elseif form == FORM_B then
        return CFG.bCamBack, CFG.bCamUp, CFG.bCamSide
    end
    return 0.0, 0.0, 0.0
end

local function play_transform_sfx(audioMod, plane, soundKey, vol)
    if audioMod == nil or type(audioMod.play) ~= "function" then return end
    pcall(function()
        local root = plane.RootComponent or plane.PlaneBodyMesh
        audioMod.play(soundKey, plane, root, "None", vol or 0.72, 1.0, true)
    end)
end

-- Landing / Gear / Resupply context & diagnostic probe state
local LP = {
    dumpedClasses = {},
    nextTick = 0.0,
    tlComp = nil,
    tlPlaneAddr = 0,
    tlClass = nil,
    boxClass = nil,
    dumpedTowerAddr = 0,
    lastSig = "",
    lastStateLog = 0.0,
    gmRef = nil,
    towers = nil,
    nextTowerScan = 0.0,
}

local function is_transform_blocked(plane)
    local ok, blocked = pcall(function()
        if not plane:IsPlayerControlled() then return true end
        if plane.bIsReplayMode == true then return true end
        if plane:IsCinematicMode() then return true end
        if is_valid(S.gameplay) and S.gameplay:IsGamePaused(plane) then return true end
        return false
    end)
    return (not ok) or blocked
end

-- Check whether this mission allows gear deployment & whether the plane is inside a landing prompt zone
local L3_HOLD_TRANSFORM_SEC = 0.38
local L3_GEAR_OBSERVE_SEC   = 0.11

local TF_REG = (debug and debug.getregistry) and debug.getregistry() or nil
local TF_TRACE_START = { X = 0.0, Y = 0.0, Z = 0.0 }
local TF_TRACE_END   = { X = 0.0, Y = 0.0, Z = 0.0 }
local TF_TRACE_HIT   = {}
local TF_TRACE_IGN   = {}
local TF_ZERO_COL    = { R = 0.0, G = 0.0, B = 0.0, A = 0.0 }

local function tf_line_trace_down(plane, x, y, zStart, zEnd)
    if not is_valid(S.sysLib) then return nil end
    TF_TRACE_START.X, TF_TRACE_START.Y, TF_TRACE_START.Z = x, y, zStart
    TF_TRACE_END.X,   TF_TRACE_END.Y,   TF_TRACE_END.Z   = x, y, zEnd
    TF_TRACE_IGN[1] = plane
    local before = TF_REG and rawlen(TF_REG) or 0
    local ok, hit = pcall(S.sysLib.LineTraceSingle, S.sysLib,
        plane, TF_TRACE_START, TF_TRACE_END,
        0, false, TF_TRACE_IGN, 0, TF_TRACE_HIT, true, TF_ZERO_COL, TF_ZERO_COL, 0.0)
    if TF_REG and rawlen(TF_REG) == before + 1 and rawequal(rawget(TF_REG, before + 1), TF_TRACE_HIT) then
        rawset(TF_REG, before + 1, nil)
    end
    if ok and hit == true and TF_TRACE_HIT.ImpactPoint then
        return TF_TRACE_HIT.ImpactPoint.Z
    end
    return nil
end

local function update_pose_ground_lift(plane, comp, workPose, active, onGround, dt, stateTbl)
    if not is_valid(comp) then return 0.0 end
    local targetLift = 0.0
    if active and workPose ~= nil and #FOOT_SOLE_IDXS > 0 then
        local minFootZ = 0.0
        for i = 1, #FOOT_SOLE_IDXS do
            local z = workPose[(FOOT_SOLE_IDXS[i] - 1) * 7 + 3]
            if type(z) == "number" and z < minFootZ then
                minFootZ = z
            end
        end
        if minFootZ < -50.0 then
            local bodyComp = nil
            pcall(function() bodyComp = plane.PlaneBodyMesh or plane.RootComponent end)
            local bodyLoc = nil
            if is_valid(bodyComp) then
                pcall(function() bodyLoc = bodyComp:K2_GetComponentLocation() end)
            end
            if bodyLoc ~= nil then
                local bodyAgl = nil
                local floorZ = tf_line_trace_down(plane, bodyLoc.X, bodyLoc.Y, bodyLoc.Z + 120.0, bodyLoc.Z - 1800.0)
                if floorZ ~= nil then
                    bodyAgl = bodyLoc.Z - floorZ
                elseif onGround then
                    -- Fallback to calibrated F-mode landing gear standing height (250 cm)
                    bodyAgl = 250.0
                end
                if bodyAgl ~= nil and bodyAgl < 1600.0 then
                    local footClearance = bodyAgl + (minFootZ - FOOT_SOLE_PAD_CM)
                    if footClearance < 0.0 then
                        targetLift = clamp(-footClearance, 0.0, 1050.0)
                    end
                end
            end
        end
    end

    local curLift = stateTbl.poseLiftZ or 0.0
    local rate = (targetLift > curLift) and 24.0 or 5.5
    curLift = curLift + (targetLift - curLift) * clamp(dt * rate, 0.0, 1.0)
    if curLift < 0.3 and targetLift == 0.0 then curLift = 0.0 end
    stateTbl.poseLiftZ = curLift

    if math.abs(curLift - (stateTbl.appliedPoseLiftZ or 0.0)) > 0.25 or (curLift == 0.0 and (stateTbl.appliedPoseLiftZ or 0.0) ~= 0.0) then
        stateTbl.appliedPoseLiftZ = curLift
        pcall(function()
            call_out_noleak(comp, "K2_SetRelativeLocation", 3, { X = 0.0, Y = 0.0, Z = curLift }, false, TF_REUSE_HIT, true)
        end)
    end
    return curLift
end

local function read_gear_and_ground(plane)
    local gearRate, onGnd = 0.0, false
    pcall(function()
        local g = plane:GetGearDownRate()
        if type(g) == "number" then gearRate = g end
    end)
    pcall(function() onGnd = (plane:IsOnGround() == true) end)
    return gearRate, onGnd
end

local function query_landing_context(plane, now, gearRate, onGnd)
    local gmGearAvail = false
    if (not is_valid(LP.gmRef)) and ensure_engine_libs() and is_valid(S.gameplay) then
        pcall(function() LP.gmRef = S.gameplay:GetGameMode(plane) end)
    end
    if is_valid(LP.gmRef) then
        pcall(function() gmGearAvail = (LP.gmRef.bIsGearDownAvailable == true) end)
    end

    local inZone = (gearRate > 0.005) or onGnd
    if gmGearAvail and (not inZone) then
        -- Lazily cache LiveControlTowerBase actors once per mission to detect GearDownVolume overlap
        if LP.towers == nil and now >= (LP.nextTowerScan or 0.0) then
            LP.nextTowerScan = now + 2.5
            local okAll, list = pcall(FindAllOf, "LiveControlTowerBase")
            if okAll and type(list) == "table" and #list > 0 then
                LP.towers = list
                log(string.format("[Landing] Cached %d LiveControlTowerBase actor(s) for GearDownVolume detection.", #list))
            end
        end
        if type(LP.towers) == "table" then
            for i = 1, #LP.towers do
                local tw = LP.towers[i]
                if is_valid(tw) then
                    local hit = false
                    pcall(function()
                        for _, fName in ipairs({ "GearDownVolumeChildActorComponent", "ForceGearDownVolumeChildActorCompmonent" }) do
                            local cac = tw[fName]
                            if is_valid(cac) then
                                local ca = cac.ChildActor
                                if is_valid(ca) and ca:IsOverlappingActor(plane) then
                                    hit = true
                                    return
                                end
                            end
                        end
                    end)
                    if hit then
                        inZone = true
                        break
                    end
                end
            end
        end
    end
    return gmGearAvail, inZone
end

local function poll_transform_input(plane, now, gearRate, gmGearAvail, inLandingZone)
    if S.inputFailed then return false end
    local okCtrl, ctrl = pcall(function() return plane:GetController() end)
    if not (okCtrl and is_valid(ctrl)) then
        S.keyWasDown = false
        S.padWasDown = false
        S.padPending = false
        S.padHoldFired = false
        return false
    end
    if S.keyFKey == nil then
        S.keyFKey = { KeyName = FName(CFG.keyboardKey) }
    end
    if CFG.gamepadKey and S.padFKey == nil then
        S.padFKey = { KeyName = FName(CFG.gamepadKey) }
    end

    -- Keyboard key (T) always transforms immediately regardless of landing zone
    local okK, kDown = pcall(function() return ctrl:IsInputKeyDown(S.keyFKey) end)
    if not okK then
        S.inputFailed = true
        log("WARN: IsInputKeyDown unavailable: " .. tostring(kDown))
        return false
    end
    local kPressed = (kDown == true) and (S.keyWasDown == false)
    S.keyWasDown = (kDown == true)

    -- Gamepad L3 (Gamepad_LeftThumbstick):
    --   * Outside gear-enabled missions (gmGearAvail == false): instant 0 ms tap transform!
    --   * Inside landing prompt zone (inLandingZone == true, OR gearRate moves within 0.11s of L3 press):
    --       - Short tap L3 (< 0.38s): NO transform! F deploys/stows gear; G/B toggles G/B Landing Mode.
    --       - Long hold L3 (>= 0.38s): Transforms F <-> G <-> B!
    --   * Gear-enabled mission but outside landing prompt zone (gearRate stays unchanged for 0.11s):
    --       - Transforms immediately once 0.11s confirms AC8 did not consume L3 for gear!
    local pTriggered = false
    if S.padFKey ~= nil then
        local okP, pDown = pcall(function() return ctrl:IsInputKeyDown(S.padFKey) end)
        if okP then
            local isDown = (pDown == true)
            local justPressed = isDown and (S.padWasDown == false)
            local justReleased = (not isDown) and (S.padWasDown == true)
            S.padWasDown = isDown

            if not gmGearAvail then
                if justPressed then pTriggered = true end
                S.padPending = false
                S.padHoldFired = false
            else
                if justPressed then
                    S.padPressClock = now
                    S.padGearAtPress = gearRate
                    S.padZoneAtPress = inLandingZone
                    S.padHoldFired = false
                    S.padPending = true
                elseif isDown and S.padPending then
                    local held = now - (S.padPressClock or now)
                    local gearMoved = math.abs(gearRate - (S.padGearAtPress or 0.0)) > 0.0005
                    if gearMoved then
                        S.padZoneAtPress = true
                    end
                    if S.padZoneAtPress then
                        -- In landing prompt zone: require long hold (>= 0.38s) to transform
                        if (not S.padHoldFired) and held >= L3_HOLD_TRANSFORM_SEC then
                            S.padHoldFired = true
                            S.padPending = false
                            pTriggered = true
                            log(string.format("[Landing] L3 long-hold (%.2fs) -> transform in landing zone.", held))
                        end
                    else
                        -- Outside landing prompt zone: wait 0.11s to verify AC8 didn't trigger gear, then transform
                        if held >= L3_GEAR_OBSERVE_SEC then
                            S.padPending = false
                            S.padHoldFired = true
                            pTriggered = true
                        end
                    end
                elseif justReleased and S.padPending then
                    local held = now - (S.padPressClock or now)
                    local gearMoved = math.abs(gearRate - (S.padGearAtPress or 0.0)) > 0.0005
                    S.padPending = false
                    if (not S.padZoneAtPress) and (not gearMoved) then
                        -- Quick tap in open airspace (released before 0.11s): defer check by 0.09s via tapVerify
                        S.padTapVerifyAt = now + 0.09
                        S.padTapGearBase = S.padGearAtPress or 0.0
                    else
                        log(string.format("[Landing] L3 short tap (%.2fs, gear=%.2f, form=%s) -> handed to native Gear / Landing Mode.",
                            held, gearRate, FORM_NAMES[S.curForm]))
                    end
                end

                -- Complete quick-tap verification in gear-enabled missions (0.09s after release)
                if (not S.padPending) and S.padTapVerifyAt ~= nil and now >= S.padTapVerifyAt then
                    local baseG = S.padTapGearBase or 0.0
                    S.padTapVerifyAt = nil
                    local gearMoved = math.abs(gearRate - baseG) > 0.0005
                    if (not inLandingZone) and (not gearMoved) then
                        pTriggered = true
                    else
                        log(string.format("[Landing] L3 quick tap consumed by native Gear (gear %.2f -> %.2f, form=%s).",
                            baseG, gearRate, FORM_NAMES[S.curForm]))
                    end
                end
            end
        end
    end
    return kPressed or pTriggered
end

local function start_next_stage(plane, audioMod)
    S.camStageFromBack = S.curCamBack
    S.camStageFromUp = S.curCamUp
    S.camStageFromSide = S.curCamSide
    S.hoverEnterAlpha = 0.0
    S.bayAlpha = 0.0
    S.gunAimWeight = 0.0
    if S.curForm == FORM_F then
        S.activeClip = "f2g"
        S.clipAlpha = 0.0
        play_transform_sfx(audioMod, plane, "transformF2G", 0.86)
    elseif S.curForm == FORM_G then
        S.activeClip = "g2b"
        S.clipAlpha = 0.0
        play_transform_sfx(audioMod, plane, "transformG2B", 0.86)
    else
        GunSlot.restore()
        reset_turret_gun_reticle()
        S.activeClip = "b2f"
        S.clipAlpha = 0.0
        play_transform_sfx(audioMod, plane, "transformB2F", 0.86)
    end
end

-- ============================================================================
-- Public API (called by main.lua)
-- ============================================================================
function M.is_transformed()
    return S.donorSuppressed == true and (S.curForm == FORM_G or S.curForm == FORM_B)
end

function M.get_current_form()
    return S.curForm
end

function M.notify_6aam_fired(now)
    S.sixAamHoldUntil = (now or os.clock()) + 1.35
end

function M.notify_emlb_fired(now)
    S.emlbFireUntil = (now or os.clock()) + 0.16
end

function M.notify_gun_fired(now, plane)
    S.gunFireRecoilUntil = (now or os.clock()) + 0.16
    if M.is_transformed() then
        if (not S.gunMuzzleReanchorDone) and is_valid(plane) then
            reanchor_gun_muzzle_vfx(plane)
        end
        local fx = ensure_gunpod_muzzle_fx()
        if is_valid(fx) and (not S.inCockpitView) then
            pcall(function()
                if fx.bHiddenInGame then fx:SetHiddenInGame(false, false) end
                fx:Activate(true)
            end)
            S.gunpodMuzzleActive = true
        end
    end
end

function M.get_emlb_muzzle_world(plane, barrelIdx)
    if (not M.is_transformed()) or (not S.emlbTurretActive) or (not is_valid(plane)) then
        return nil
    end
    local m = (barrelIdx == 1) and S.emlbMuzzleL or S.emlbMuzzleR
    if m == nil then return nil end
    local okTf, pLoc, fwd, rgt, up = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector(), plane:GetActorUpVector()
    end)
    if not (okTf and pLoc and fwd and rgt and up) then return nil end
    return {
        X = pLoc.X + fwd.X * m[1] + rgt.X * m[2] + up.X * m[3],
        Y = pLoc.Y + fwd.Y * m[1] + rgt.Y * m[2] + up.Y * m[3],
        Z = pLoc.Z + fwd.Z * m[1] + rgt.Z * m[2] + up.Z * m[3],
    }
end

function M.reposition_6aam_to_leg_pod(weaponObj, plane, salvoIndex)
    if (not M.is_transformed()) or (not S.workPoseValid) or (not is_valid(weaponObj)) or (not is_valid(plane)) then
        return false
    end
    local slot = LEG_LAUNCH_PODS[((salvoIndex - 1) % 4) + 1]
    if not (slot and slot.podIdx) then return false end

    local okTf, pLoc, fwd, rgt, up = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector(), plane:GetActorUpVector()
    end)
    if not (okTf and pLoc and fwd and rgt and up) then return false end

    local pOff = (slot.podIdx - 1) * 7
    local px, py, pz = WORK_POSE[pOff + 1], WORK_POSE[pOff + 2], WORK_POSE[pOff + 3]
    local pqx, pqy, pqz, pqw = WORK_POSE[pOff + 4], WORK_POSE[pOff + 5], WORK_POSE[pOff + 6], WORK_POSE[pOff + 7]

    -- Honeycomb micro-missile tube stagger inside the horizontal shin pod (3 shots per pod)
    local sub = math.floor(((salvoIndex - 1) % 12) / 4) -- 0, 1, 2
    local tubeFwd = (sub - 1) * 45.0
    local tubeZ   = ((salvoIndex % 2 == 0) and 14.0 or -14.0)
    -- Outward clearance along pod outward face so missiles clear the open leg pod cleanly
    local outX, outY, outZ = qrot(pqx, pqy, pqz, pqw, tubeFwd, slot.sideUE * 58.0, tubeZ)
    local lx, ly, lz = px + outX, py + outY, pz + outZ

    local spawnW = {
        X = pLoc.X + fwd.X * lx + rgt.X * ly + up.X * lz,
        Y = pLoc.Y + fwd.Y * lx + rgt.Y * ly + up.Y * lz,
        Z = pLoc.Z + fwd.Z * lx + rgt.Z * ly + up.Z * lz,
    }

    -- Outward-forward anime Itano Circus fan vector (~28 deg outward + slight vertical spread)
    local fanYawRad = math.rad(slot.sideUE * (24.0 + sub * 7.0))
    local fanPitchRad = math.rad(slot.pitchBias + (sub - 1) * 6.0)
    local cp = math.cos(fanPitchRad)
    local ldx = cp * math.cos(fanYawRad)
    local ldy = cp * math.sin(fanYawRad)
    local ldz = math.sin(fanPitchRad)
    local wdx = fwd.X * ldx + rgt.X * ldy + up.X * ldz
    local wdy = fwd.Y * ldx + rgt.Y * ldy + up.Y * ldz
    local wdz = fwd.Z * ldx + rgt.Z * ldy + up.Z * ldz

    local horiz = math.sqrt(wdx * wdx + wdy * wdy)
    local wPitch = math.deg(atan2(wdz, horiz))
    local wYaw   = math.deg(atan2(wdy, wdx))
    local rot = { pitch = wPitch, Pitch = wPitch, Yaw = wYaw, Roll = 0.0 }

    pcall(function()
        weaponObj:K2_SetActorLocationAndRotation(spawnW, rot, false, {}, true)
        local mov = weaponObj.WeaponMovement
        if is_valid(mov) then
            mov:SetVelocityInLocalSpace({ X = SIXAAM_INIT_SPEED, Y = 0.0, Z = 0.0 })
            mov.Velocity = { X = wdx * SIXAAM_INIT_SPEED, Y = wdy * SIXAAM_INIT_SPEED, Z = wdz * SIXAAM_INIT_SPEED }
        end
    end)

    if S.legLaunchLogCount < 4 then
        S.legLaunchLogCount = S.legLaunchLogCount + 1
        log(string.format("6AAM Leg-Pod Launch #%d (salvo=%d, form=%s): local=(%.0f,%.0f,%.0f)",
            S.legLaunchLogCount, salvoIndex, FORM_NAMES[S.curForm], lx, ly, lz))
    end
    return true
end

function M.reaim_gun_bullet(weaponObj, plane, now)
    if (not M.is_transformed()) or (not S.workPoseValid) or (not is_valid(weaponObj)) or (not is_valid(plane)) then
        return false
    end
    if not S.gunMuzzleReanchorDone then
        reanchor_gun_muzzle_vfx(plane)
    end
    return GunSlot.direct_bullet(weaponObj, plane, "pool", now or os.clock())
end

function M.tick(plane, now, inMissionWorld, audioMod, is6AamSelected, emlbAlpha, emlbPitch, emlbYaw)
    if (not inMissionWorld) or (not is_valid(plane)) then
        return
    end

    local dt = (S.lastClock > 0.0) and clamp(now - S.lastClock, 0.0, 0.1) or 0.016
    S.lastClock = now

    if S.missionReadyAt == 0.0 then
        S.missionReadyAt = now
    end

    if (not S.meshLoadAttempted) and (now - S.missionReadyAt > 1.5) and (not is_transform_blocked(plane)) then
        ensure_pose_component(plane)
    end

    local blocked = is_transform_blocked(plane)
    local gearRate, onGround = read_gear_and_ground(plane)
    S.landingOnGround = onGround
    local weaponsDisabled = false
    pcall(function() weaponsDisabled = (plane:IsWeaponSystemDisabled() == true) end)

    -- Suspend ALL weapon-slot / WeaponSockets / GunFCS / GunReticle overrides across landing, runway resupply,
    -- and takeoff roll so AC8 can freely tear down & rebuild EquippedWeapons + Flight HUD without any UAF or GC race!
    local suspendWeaponNow = blocked or (gearRate > 0.005) or onGround or weaponsDisabled
    if suspendWeaponNow then
        S.weaponResumeAt = now + 0.75
        if not S.weaponOverridesSuspended then
            S.weaponOverridesSuspended = true
            local hadOverrides = S.gunSocketsBound or S.gunFcsActive or S.gunMuzzleReanchorDone or GunSlot.ready or is_valid(S.gunReticleWidget)
            restore_gun_muzzle_vfx()
            S.gunReticleWidget = nil
            S.liveAimActive = false
            S.liveLeadWorld = nil
            if hadOverrides then
                log(string.format("[Landing] Suspended G/B weapon & reticle overrides for landing/resupply (gear=%.2f, onGnd=%s, wpnDis=%s).",
                    gearRate, tostring(onGround), tostring(weaponsDisabled)))
            end
        end
    elseif S.weaponOverridesSuspended and now >= (S.weaponResumeAt or 0.0) then
        S.weaponOverridesSuspended = false
        S.nextGunSockCheckClock = 0.0
        if (S.curForm == FORM_G or S.curForm == FORM_B) and S.activeClip == nil then
            reanchor_gun_muzzle_vfx(plane)
            log(string.format("[Landing] Resumed G/B weapon & reticle overrides after takeoff (form=%s).",
                FORM_NAMES[S.curForm]))
        end
    end

    local gmGearAvail, inLandingZone = query_landing_context(plane, now, gearRate, onGround)
    local pressed = poll_transform_input(plane, now, gearRate, gmGearAvail, inLandingZone)

    -- Track G/B Landing Mode: active whenever transformed (G/B) while native gear/landing state is engaged!
    local wantGbLanding = (not blocked) and (S.curForm == FORM_G or S.curForm == FORM_B) and (gearRate > 0.005)
    if wantGbLanding ~= (S.gbLandingMode == true) then
        S.gbLandingMode = wantGbLanding
        if wantGbLanding then
            play_transform_sfx(audioMod, plane, "transformStow", 0.55)
            log(string.format("[Landing] Entered %s Landing Mode (gear=%.2f, onGnd=%s) — touch down & stop on runway to resupply!",
                FORM_NAMES[S.curForm], gearRate, tostring(onGround)))
        else
            log(string.format("[Landing] Exited G/B Landing Mode (form=%s, gear=%.2f).",
                FORM_NAMES[S.curForm], gearRate))
        end
    end

    if blocked and (S.curForm ~= FORM_F or S.activeClip ~= nil) then
        if S.activeClip == nil and S.curForm ~= FORM_F then
            S.targetForm = FORM_F
        end
    elseif pressed and (not blocked) then
        local nextForm = (S.targetForm + 1) % 3
        S.targetForm = nextForm
        log(string.format("Transform requested -> %s (cur=%s, clip=%s, landing=%s)",
            FORM_NAMES[nextForm], FORM_NAMES[S.curForm], tostring(S.activeClip or "idle"), tostring(S.gbLandingMode == true)))
    end

    if S.activeClip == nil and S.targetForm ~= S.curForm then
        local comp = ensure_pose_component(plane)
        if not is_valid(comp) then
            S.targetForm = S.curForm
            return
        end
        set_donor_suppressed(plane, true)
        set_pose_comp_visible(true)
        start_next_stage(plane, audioMod)
    end

    if S.activeClip ~= nil then
        local comp = ensure_pose_component(plane)
        if not is_valid(comp) then
            S.activeClip = nil
            S.curForm = FORM_F
            S.targetForm = FORM_F
            set_donor_suppressed(plane, false)
            return
        end

        S.clipAlpha = clamp(S.clipAlpha + dt / CFG.duration, 0.0, 1.0)
        local eased = smoothstep(S.clipAlpha)
        if not S.donorSuppressed then
            set_donor_suppressed(plane, true)
        end
        set_pose_comp_visible(true)
        sample_clip_into(poses.clips[S.activeClip], eased, WORK_POSE)
        flush_work_pose(comp, WORK_POSE)
        update_pose_ground_lift(plane, comp, WORK_POSE, (gearRate > 0.005) or onGround, onGround, dt, S)

        if S.clipAlpha >= 1.0 then
            if S.activeClip == "f2g" then
                S.curForm = FORM_G
            elseif S.activeClip == "g2b" then
                S.curForm = FORM_B
            else
                S.curForm = FORM_F
            end
            S.activeClip = nil
            S.clipAlpha = 0.0
            S.hoverEnterAlpha = 0.0

            if S.targetForm ~= S.curForm then
                start_next_stage(plane, audioMod)
            else
                -- Final L2 mechanical lock latch is already pre-mixed at +0.62s inside transformF2G/G2B/B2F
                log("Locked into " .. FORM_NAMES[S.curForm])
                if S.curForm == FORM_F then
                    S.bayAlpha = 0.0
                    S.gunAimWeight = 0.0
                    S.liveAimActive = false
                    update_pose_ground_lift(plane, comp, nil, false, false, 1.0, S)
                    set_pose_comp_visible(false)
                    set_donor_suppressed(plane, false)
                end
            end
        end
    elseif S.curForm ~= FORM_F then
        -- Settled G or B combat state:
        --   1. Macross 30 pure aerial hover dynamic pose BlendSpace
        --   2. GUN (we_290) automatic enemy tracking aim + head look-at + recoil
        --   3. DX Chogokin leg missile bay rotation & cover opening (6AAM only!)
        local comp = ensure_pose_component(plane)
        if is_valid(comp) then
            S.inCockpitView = is_cockpit_camera_active(plane)
            set_pose_comp_visible(true)
            if now >= S.nextCleanupScanClock then
                S.nextCleanupScanClock = now + 0.25
                set_donor_suppressed(plane, true)
            end

            -- Auto-deactivate dedicated we_290 barrel muzzle flash cleanly once trigger stops
            if S.gunpodMuzzleActive and now >= S.gunFireRecoilUntil and is_valid(S.gunpodMuzzleFx) then
                pcall(function()
                    S.gunpodMuzzleFx:Deactivate()
                    S.gunpodMuzzleFx:SetHiddenInGame(true, false)
                end)
                S.gunpodMuzzleActive = false
            end

            evaluate_hover_pose(plane, dt, WORK_POSE)
            apply_gun_aim_overlay(plane, now, dt, WORK_POSE)
            apply_emlb_turret_overlay(WORK_POSE, emlbAlpha, emlbPitch, emlbYaw)
            local wantBays = (is6AamSelected == true) or (now < S.sixAamHoldUntil)
            apply_dx_leg_bays_overlay(WORK_POSE, wantBays, dt)
            flush_work_pose(comp, WORK_POSE)
            update_pose_ground_lift(plane, comp, WORK_POSE, (S.gbLandingMode == true) or onGround, onGround, dt, S)
        end
    end

    -- Single-stage continuous smoothstep camera glide directly synchronized with S.clipAlpha
    local wantBack, wantUp, wantSide = get_form_cam(S.curForm)
    if S.activeClip ~= nil then
        local nextForm = (S.activeClip == "f2g") and FORM_G or ((S.activeClip == "g2b") and FORM_B or FORM_F)
        local toBack, toUp, toSide = get_form_cam(nextForm)
        local e = smoothstep(S.clipAlpha)
        local breathe = (nextForm ~= FORM_F) and (math.sin(math.pi * S.clipAlpha) * CFG.tCamBreatheBack) or 0.0
        wantBack = S.camStageFromBack + (toBack - S.camStageFromBack) * e + breathe
        wantUp = S.camStageFromUp + (toUp - S.camStageFromUp) * e
        wantSide = S.camStageFromSide + (toSide - S.camStageFromSide) * e
    end
    if (S.poseLiftZ or 0.0) > 1.0 then
        wantUp = wantUp + (S.poseLiftZ * 0.52)
    end

    if math.abs(S.curCamBack) > 0.05 or math.abs(S.curCamUp) > 0.05 or math.abs(S.curCamSide) > 0.05
        or math.abs(wantBack) > 0.05 or math.abs(wantUp) > 0.05 or math.abs(wantSide) > 0.05 then
        apply_camera_offset(plane, wantBack, wantUp, wantSide)
    end

    -- Stage T3: Dynamic F <-> G <-> B flight control feel, hover assists & G/B runway landing control
    if flightCtrl ~= nil then
        pcall(flightCtrl.tick, plane, now, dt, S.curForm, S.activeClip, S.clipAlpha, blocked, S.gbLandingMode == true)
    end

    -- Record live transformation + pose state for Post-Mission Replay & Replay Viewer
    if replayRec ~= nil and (not blocked) and ensure_engine_libs() and is_valid(S.gameplay) then
        local clipId = 0
        if S.activeClip == "f2g" then clipId = 1
        elseif S.activeClip == "g2b" then clipId = 2
        elseif S.activeClip == "b2f" then clipId = 3 end
        S.recScratch = S.recScratch or {}
        local rs = S.recScratch
        rs.form = S.curForm
        rs.clip = clipId
        rs.calpha = S.clipAlpha
        rs.hlon = S.hoverLon
        rs.hlat = S.hoverLat
        rs.hph = S.hoverPhase
        rs.hent = S.hoverEnterAlpha
        rs.gaw = S.gunAimWeight
        rs.gdx = S.gunAimDirX
        rs.gdy = S.gunAimDirY
        rs.gdz = S.gunAimDirZ
        rs.bay = S.bayAlpha
        rs.emlb = emlbAlpha or 0.0
        rs.ep = emlbPitch or 0.0
        rs.ey = emlbYaw or 0.0
        local gfMask = ((now < (S.gunFireRecoilUntil or 0.0)) and 1 or 0)
            + ((now < (S.emlbFireUntil or 0.0)) and 2 or 0)
        rs.gunFire = gfMask
        local okR, errR = pcall(replayRec.record, plane, S.gameplay, rs)
        if (not okR) and (not S.recErrLogged) then
            S.recErrLogged = true
            log("WARN: replayRec.record error: " .. tostring(errR))
        end
    end
end

-- ============================================================================
-- Read-Only Landing / Gear / Resupply Probe (for designing G/B Runway Landing)
-- ============================================================================
local function lp_dump_class_funcs(label, obj, filterWords)
    if not is_valid(obj) then return end
    local okC, cls = pcall(function() return obj:GetClass() end)
    if not (okC and is_valid(cls)) then return end
    local cAddr = safe_addr(cls)
    if cAddr == 0 or LP.dumpedClasses[cAddr] then return end
    LP.dumpedClasses[cAddr] = true
    local funcs = {}
    local cur = cls
    for _ = 1, 6 do
        if not is_valid(cur) then break end
        local cn = ""
        pcall(function() cn = cur:GetFName():ToString() end)
        if cn == "Actor" or cn == "ActorComponent" or cn == "SceneComponent" or cn == "Object" then break end
        pcall(function()
            cur:ForEachFunction(function(fn)
                local fname = ""
                pcall(function() fname = fn:GetFName():ToString() end)
                if fname ~= "" then
                    local keep = (filterWords == nil)
                    if not keep then
                        local low = fname:lower()
                        for i = 1, #filterWords do
                            if low:find(filterWords[i], 1, true) then keep = true; break end
                        end
                    end
                    if keep then
                        funcs[#funcs + 1] = cn .. ":" .. fname
                    end
                end
            end)
        end)
        local okS, sup = pcall(function() return cur:GetSuperStruct() end)
        cur = (okS and is_valid(sup)) and sup or nil
    end
    table.sort(funcs)
    log(string.format("[LandingProbe] %s UFunctions (%d): %s", label, #funcs, table.concat(funcs, ", ")))
end

local function lp_find_tl_comp(plane)
    local pAddr = safe_addr(plane)
    if pAddr == 0 then return nil end
    if LP.tlPlaneAddr == pAddr and is_valid(LP.tlComp) then
        return LP.tlComp
    end
    LP.tlPlaneAddr = pAddr
    LP.tlComp = nil
    if not is_valid(LP.tlClass) then
        pcall(function() LP.tlClass = StaticFindObject("/Script/Live.LivePlayerTakeoffAndLandingComponent") end)
    end
    if is_valid(LP.tlClass) then
        pcall(function()
            local c = plane:GetComponentByClass(LP.tlClass)
            if is_valid(c) then LP.tlComp = c end
        end)
    end
    return LP.tlComp
end

local function lp_dump_tower(tower)
    local tAddr = safe_addr(tower)
    if tAddr == 0 or LP.dumpedTowerAddr == tAddr then return end
    LP.dumpedTowerAddr = tAddr
    lp_dump_class_funcs("ControlTower", tower, nil)
    local tName = ""
    local isCarrier = false
    pcall(function() tName = tower:GetFullName() end)
    pcall(function() isCarrier = (tower.bIsAirCarrier == true) end)
    log(string.format("[LandingProbe] Tower detected: %s (bIsAirCarrier=%s)", tName, tostring(isCarrier)))
    if not is_valid(LP.boxClass) then
        pcall(function() LP.boxClass = StaticFindObject("/Script/Live.LivePlayerLandingBoxComponent") end)
    end
    if is_valid(LP.boxClass) then
        pcall(function()
            local comps = tower:K2_GetComponentsByClass(LP.boxClass)
            local function inspect_box(b)
                if not is_valid(b) then return end
                lp_dump_class_funcs("LandingBox", b, nil)
                local loc = b:K2_GetComponentLocation()
                local rot = b:K2_GetComponentRotation()
                log(string.format(
                    "[LandingProbe]   LandingBox loc=(%.0f,%.0f,%.0f) rot=(P=%.1f,Y=%.1f,R=%.1f) W=%.0f H=%.0f D=%.0f tolDeg=%.1f wire=%s twoWay=%s catch=%s",
                    loc and loc.X or 0, loc and loc.Y or 0, loc and loc.Z or 0,
                    rot and (rot.pitch or rot.Pitch or 0) or 0, rot and (rot.Yaw or 0) or 0, rot and (rot.Roll or 0) or 0,
                    tonumber(b.LandingBoxWidth) or 0, tonumber(b.LandingBoxHeight) or 0, tonumber(b.LandingBoxDepth) or 0,
                    tonumber(b.LandingToleranceAngle) or 0, tostring(b.bArrestingWire), tostring(b.bLandingTwoWay), tostring(b.bCatchPlane)
                ))
            end
            if type(comps) == "table" then
                for _, it in ipairs(comps) do inspect_box((type(it) == "userdata" and type(it.get) == "function") and it:get() or it) end
            elseif comps ~= nil then
                comps:ForEach(function(_, v) inspect_box(v:get()) end)
            end
        end)
    end
end

function M._landingProbeTick(plane, now)
    if not is_valid(plane) then return end
    if now < LP.nextTick then return end
    LP.nextTick = now + 0.25

    lp_dump_class_funcs("PlayerPlane(land/gear)", plane, { "gear", "land", "ground", "takeoff", "suppl", "stop", "runway", "hangar", "tower" })
    local tl = lp_find_tl_comp(plane)
    if is_valid(tl) then
        lp_dump_class_funcs("TakeoffAndLandingComp", tl, nil)
    end

    if (not is_valid(LP.gmRef)) and ensure_engine_libs() and is_valid(S.gameplay) then
        pcall(function() LP.gmRef = S.gameplay:GetGameMode(plane) end)
        if is_valid(LP.gmRef) then
            lp_dump_class_funcs("GameMode(land/gear)", LP.gmRef, { "gear", "land", "takeoff", "suppl", "hangar", "stop", "fade", "minigame", "state" })
        end
    end

    local gmDown, gmUp = nil, nil
    if is_valid(LP.gmRef) then
        pcall(function() gmDown = LP.gmRef.bIsGearDownAvailable; gmUp = LP.gmRef.bIsGearUpAvailable end)
    end

    local lTower, tTower = nil, nil
    local tlState, tlCanGear, tlInVol = nil, nil, nil
    if is_valid(tl) then
        pcall(function() lTower = tl.LandingControlTower; tTower = tl.TakeoffControlTower end)
        if is_valid(lTower) then lp_dump_tower(lTower) end
        pcall(function() if tl.GetState then tlState = tl:GetState() end end)
        pcall(function() if tl.GetTakeoffAndLandingState then tlState = tl:GetTakeoffAndLandingState() end end)
        pcall(function() if tl.CanGearDown then tlCanGear = tl:CanGearDown() end end)
        pcall(function() if tl.IsGearDownAvailable then tlCanGear = tl:IsGearDownAvailable() end end)
        pcall(function() if tl.IsInGearDownVolume then tlInVol = tl:IsInGearDownVolume() end end)
    end

    local gearRate, onGnd, chgGear, chgRel, spdKmh = -1, false, false, false, 0
    local altM, pitchDeg, rollDeg = 0, 0, 0
    pcall(function() gearRate = plane:GetGearDownRate() or -1 end)
    pcall(function() onGnd = (plane:IsOnGround() == true) end)
    pcall(function() chgGear = (plane.bIsChangingGear == true); chgRel = (plane.bIsChangingGearReleased == true) end)
    pcall(function()
        local v = plane:GetVelocity()
        if v then spdKmh = math.sqrt(v.X*v.X + v.Y*v.Y + v.Z*v.Z) * 0.036 end
        local p = plane:K2_GetActorLocation()
        if p then altM = p.Z * 0.01 end
        local r = plane:K2_GetActorRotation()
        if r then pitchDeg = r.pitch or r.Pitch or 0; rollDeg = r.Roll or 0 end
    end)

    local hasLT = is_valid(lTower)
    local hasTT = is_valid(tTower)
    local gearBucket = (gearRate > 0.99) and 2 or ((gearRate > 0.01) and 1 or 0)
    local sig = string.format("%s|%s|%s|%s|%s|%s|%s|%d|%s|%s",
        tostring(gmDown), tostring(gmUp), tostring(hasLT), tostring(hasTT),
        tostring(tlState), tostring(tlCanGear), tostring(tlInVol),
        gearBucket, tostring(onGnd), tostring(chgGear))

    if sig ~= LP.lastSig or ((hasLT or gearBucket > 0 or onGnd) and (now - LP.lastStateLog) >= 1.5) then
        LP.lastSig = sig
        LP.lastStateLog = now
        log(string.format(
            "[LandingProbe] gmGearAvail=(%s/%s) lTower=%s tTower=%s tlState=%s canGear=%s inVol=%s gear=%.2f onGnd=%s chgG=%s/%s spd=%.0fkmh alt=%.0fm P=%.1f R=%.1f form=%d",
            tostring(gmDown), tostring(gmUp), tostring(hasLT), tostring(hasTT),
            tostring(tlState), tostring(tlCanGear), tostring(tlInVol),
            tonumber(gearRate) or -1, tostring(onGnd), tostring(chgGear), tostring(chgRel),
            spdKmh, altM, pitchDeg, rollDeg, S.curForm
        ))
    end
end

-- ============================================================================
-- Post-Mission Replay & Replay Viewer Transformation Playback Driver
-- ============================================================================
local Replay = {
    planeAddr = 0,
    poseComp = nil,
    donorSuppressed = false,
    poseVisible = false,
    hiddenPilots = {},
    hiddenMeshes = {},
    vfxController = nil,
    vfxBound = false,
    savedBurners = {},
    burnerClassCache = {},
    burnerCanonicalYaw = nil,
    savedVapors = {},
    gunpodFx = nil,
    gunpodFxActive = false,
    nextCleanupClock = 0.0,
    lastFormLogged = -1,
    lastClip = 0,
    lastClipAlpha = 0.0,
    lastTransformSfxClock = 0.0,
    lastEmlbPulse = false,
}

function Replay.reset()
    Replay.planeAddr = 0
    Replay.poseComp = nil
    Replay.donorSuppressed = false
    Replay.poseVisible = false
    Replay.hiddenPilots = {}
    Replay.hiddenMeshes = {}
    Replay.vfxController = nil
    Replay.vfxBound = false
    Replay.savedBurners = {}
    Replay.burnerClassCache = {}
    Replay.burnerCanonicalYaw = nil
    Replay.savedVapors = {}
    Replay.gunpodFx = nil
    Replay.gunpodFxActive = false
    Replay.nextCleanupClock = 0.0
    Replay.lastFormLogged = -1
end

function Replay.ensure_pose_comp(plane)
    local pAddr = safe_addr(plane)
    if pAddr == 0 then return nil end
    if Replay.planeAddr == pAddr and is_valid(Replay.poseComp) then
        return Replay.poseComp
    end
    Replay.reset()
    Replay.planeAddr = pAddr

    if not ensure_engine_libs() then return nil end

    -- Reuse existing SK_YF29_Transform PoseableMeshComponent when AC8 switches the live plane into Replay in-place!
    if S.planeAddr == pAddr and is_valid(S.poseComp) then
        Replay.poseComp = S.poseComp
        log("Reused existing SK_YF29_Transform on Replay aircraft for F<->G<->B playback.")
        return Replay.poseComp
    end

    local skelMesh = load_transform_mesh()
    if not is_valid(skelMesh) then return nil end
    local okBody, body = pcall(function() return plane.PlaneBodyMesh end)
    if not (okBody and is_valid(body)) then return nil end

    local okSpawn, comp = pcall(function()
        local tf = S.mathLib:MakeTransform(
            { X = 0.0, Y = 0.0, Z = 0.0 },
            { pitch = 0.0, Pitch = 0.0, Yaw = 0.0, Roll = 0.0 },
            { X = 1.0, Y = 1.0, Z = 1.0 }
        )
        local c = plane:AddComponentByClass(S.poseClass, true, tf, true)
        if not is_valid(c) then return nil end
        if c.SetSkinnedAssetAndUpdate then
            c:SetSkinnedAssetAndUpdate(skelMesh, true)
        else
            c:SetSkeletalMesh(skelMesh)
        end
        c:SetCollisionEnabled(0)
        c:SetBoundsScale(4.0)
        c.VisibilityBasedAnimTickOption = 0
        c:K2_AttachToComponent(body, FName("None"), 2, 2, 2, false)
        c:SetVisibility(false, false)
        c:SetHiddenInGame(true, false)
        plane:FinishAddComponent(c, true, tf)
        return c
    end)
    if not (okSpawn and is_valid(comp)) then return nil end

    Replay.poseComp = comp
    if S.reuseTf == nil then
        S.reuseTf = S.mathLib:MakeTransform(
            { X = 0.0, Y = 0.0, Z = 0.0 },
            { pitch = 0.0, Pitch = 0.0, Yaw = 0.0, Roll = 0.0 },
            { X = 1.0, Y = 1.0, Z = 1.0 }
        )
    end
    if S.boneFNames == nil then
        S.boneFNames = {}
        for i, bn in ipairs(poses.bones) do
            S.boneFNames[i] = FName(bn)
        end
    end
    log("Attached SK_YF29_Transform to Replay aircraft for F<->G<->B playback.")
    return comp
end

function Replay.find_vfx_ctrl(plane)
    if is_valid(Replay.vfxController) then return Replay.vfxController end
    local pAddr = safe_addr(plane)
    local ok, all = pcall(FindAllOf, "LivePlaneVFXComponent")
    if ok and type(all) == "table" then
        for _, c in ipairs(all) do
            if is_valid(c) and safe_addr(c:GetOwner()) == pAddr then
                Replay.vfxController = c
                return c
            end
        end
    end
    return nil
end

function Replay.verify_burners()
    if (not Replay.vfxBound) or (not is_valid(Replay.poseComp)) then return end
    local poseAddr = safe_addr(Replay.poseComp)
    for _, rec in pairs(Replay.savedBurners) do
        if is_valid(rec.comp) then
            pcall(function()
                local par = rec.comp:GetAttachParent()
                local sock = rec.comp:GetAttachSocketName()
                local sStr = sock and sock:ToString() or ""
                if safe_addr(par) ~= poseAddr or sStr ~= rec.targetBone or rec.comp.bAutoManageAttachment == true then
                    rec.comp.bAutoManageAttachment = false
                    rec.comp:SetAbsolute(false, false, true)
                    rec.comp:K2_AttachToComponent(Replay.poseComp, FName(rec.targetBone), 0, 0, 0, false)
                    call_out_noleak(rec.comp, "K2_SetRelativeTransform", 3, rec.boneOffsetTf, false, TF_REUSE_HIT, true)
                    rec.comp:SetWorldScale3D(rec.worldScale)
                end
            end)
        end
    end
end

function Replay.attach_vfx(plane)
    if Replay.vfxBound then
        Replay.verify_burners()
        return
    end
    local ctrl = Replay.find_vfx_ctrl(plane)
    if not (is_valid(ctrl) and is_valid(Replay.poseComp)) then return end
    local pAddr = safe_addr(plane)
    local body = nil
    pcall(function() body = plane.PlaneBodyMesh end)
    if not is_valid(body) then return end
    local okAxes, pLoc, pFwd, pRgt = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector()
    end)
    if not (okAxes and pLoc and pFwd and pRgt) then return end

    for _, field in ipairs(VAPOR_VFX_FIELDS) do
        pcall(function()
            local list = ctrl[field]
            if list == nil then return end
            for i = 1, list:GetArrayNum() do
                local inst = list[i]
                local comp = inst and inst.VFX_Niagara or nil
                if is_valid(comp) and safe_addr(comp:GetOwner()) == pAddr then
                    local okA, aName = pcall(function()
                        local ast = comp:GetAsset()
                        return is_valid(ast) and ast:GetFullName():lower() or ""
                    end)
                    if not (okA and (aName:find("burner", 1, true) or aName:find("afterburn", 1, true))) then
                        local a = safe_addr(comp)
                        if not Replay.savedVapors[a] then
                            Replay.savedVapors[a] = { comp = comp, origHidden = comp.bHiddenInGame == true }
                        end
                        comp:SetHiddenInGame(true, false)
                    end
                end
            end
        end)
    end

    local function sock_str(inst, comp)
        local parts = {}
        pcall(function()
            if inst.SocketName ~= nil then
                local s = inst.SocketName:ToString()
                if s and s ~= "" and s ~= "None" then parts[#parts + 1] = s end
            end
        end)
        pcall(function()
            local s = comp:GetAttachSocketName():ToString()
            if s and s ~= "" and s ~= "None" then parts[#parts + 1] = s end
        end)
        pcall(function()
            if comp.AutoAttachSocketName ~= nil then
                local s = comp.AutoAttachSocketName:ToString()
                if s and s ~= "" and s ~= "None" then parts[#parts + 1] = s end
            end
        end)
        return table.concat(parts, "|"):lower(), parts[1]
    end

    local canonicalYaw = Replay.burnerCanonicalYaw
    if canonicalYaw == nil then
        local posV, negV = 0, 0
        for _, field in ipairs(BURNER_VFX_FIELDS) do
            pcall(function()
                local list = ctrl[field]
                if list == nil then return end
                for i = 1, list:GetArrayNum() do
                    local inst = list[i]
                    local comp = inst and inst.VFX_Niagara or nil
                    if is_valid(comp) and safe_addr(comp:GetOwner()) == pAddr and is_valid(comp:GetAttachParent()) then
                        local cf = comp:GetForwardVector()
                        local fx = cf.X * pFwd.X + cf.Y * pFwd.Y + cf.Z * pFwd.Z
                        if fx >= 0.0 then posV = posV + 1 else negV = negV + 1 end
                    end
                end
            end)
        end
        canonicalYaw = (posV >= negV) and 0.0 or 180.0
        Replay.burnerCanonicalYaw = canonicalYaw
    end

    for _, field in ipairs(BURNER_VFX_FIELDS) do
        pcall(function()
            local list = ctrl[field]
            if list == nil then return end
            for i = 1, list:GetArrayNum() do
                local inst = list[i]
                local comp = inst and inst.VFX_Niagara or nil
                if is_valid(comp) and safe_addr(comp:GetOwner()) == pAddr then
                    local a = safe_addr(comp)
                    if not Replay.savedBurners[a] then
                        local par = comp:GetAttachParent()
                        local sock = comp:GetAttachSocketName()
                        local sLow, bestSock = sock_str(inst, comp)
                        if not is_valid(par) then
                            pcall(function() if is_valid(comp.AutoAttachParent) then par = comp.AutoAttachParent end end)
                            if not is_valid(par) then par = body end
                        end
                        local sockStr = sock and sock:ToString() or "None"
                        if (sockStr == "" or sockStr == "None") and bestSock ~= nil then sock = FName(bestSock) end
                        local origRelTf = comp:GetRelativeTransform()
                        local ws = comp:K2_GetComponentScale()
                        local worldScale = { X = ws.X, Y = ws.Y, Z = ws.Z }
                        local cls = Replay.burnerClassCache[a]
                        if cls == nil then
                            local cLoc = comp:K2_GetComponentLocation()
                            local localY = (cLoc.X - pLoc.X) * pRgt.X + (cLoc.Y - pLoc.Y) * pRgt.Y + (cLoc.Z - pLoc.Z) * pRgt.Z
                            local isLeft = (localY < 0.0)
                            if sLow:find("_l", 1, true) or sLow:find("_01", 1, true) then isLeft = true
                            elseif sLow:find("_r", 1, true) or sLow:find("_02", 1, true) then isLeft = false end
                            local isWingAux
                            if sLow:find("pitchup", 1, true) ~= nil or sLow:find("_wt_", 1, true) ~= nil then isWingAux = true
                            elseif sLow:find("burner", 1, true) ~= nil then isWingAux = false
                            else isWingAux = (math.abs(localY) >= 280.0) end
                            cls = { isLeft = isLeft, isWingAux = isWingAux, yaw = canonicalYaw, worldScale = worldScale }
                            Replay.burnerClassCache[a] = cls
                        end
                        local targetBone, offX, offY, offZ
                        if cls.isWingAux then
                            targetBone = cls.isLeft and "BN_l_hane_02" or "BN_r_hane_02"
                            offX, offY, offZ = CFG.wingOffX, (cls.isLeft and -CFG.wingOffY or CFG.wingOffY), CFG.wingOffZ
                        else
                            targetBone = cls.isLeft and "BN_l_asi" or "BN_r_asi"
                            offX, offY, offZ = CFG.legOffX, (cls.isLeft and -CFG.legOffY or CFG.legOffY), CFG.legOffZ
                        end
                        local useScale = cls.worldScale or worldScale
                        Replay.savedBurners[a] = {
                            comp = comp, parent = par, socket = sock, relTf = origRelTf, worldScale = useScale,
                            autoManage = comp.bAutoManageAttachment == true,
                            absLoc = comp.bAbsoluteLocation == true, absRot = comp.bAbsoluteRotation == true, absScale = comp.bAbsoluteScale == true,
                            targetBone = targetBone,
                            boneOffsetTf = S.mathLib:MakeTransform(
                                { X = offX, Y = offY, Z = offZ },
                                { pitch = 0.0, Pitch = 0.0, Yaw = cls.yaw or canonicalYaw, Roll = 0.0 },
                                useScale
                            ),
                        }
                    end
                    local rec = Replay.savedBurners[a]
                    rec.comp.bAutoManageAttachment = false
                    rec.comp:SetAbsolute(false, false, true)
                    rec.comp:K2_AttachToComponent(Replay.poseComp, FName(rec.targetBone), 0, 0, 0, false)
                    call_out_noleak(rec.comp, "K2_SetRelativeTransform", 3, rec.boneOffsetTf, false, TF_REUSE_HIT, true)
                    rec.comp:SetWorldScale3D(rec.worldScale)
                end
            end
        end)
    end
    Replay.vfxBound = true
end

function Replay.restore_vfx()
    if not Replay.vfxBound then return end
    if is_valid(Replay.gunpodFx) then
        pcall(function() Replay.gunpodFx:Deactivate(); Replay.gunpodFx:SetHiddenInGame(true, false) end)
    end
    Replay.gunpodFxActive = false
    for a, rec in pairs(Replay.savedBurners) do
        if is_valid(rec.comp) then
            pcall(function()
                rec.comp.bAutoManageAttachment = false
                if is_valid(rec.parent) then
                    rec.comp:K2_AttachToComponent(rec.parent, rec.socket, 0, 0, 0, false)
                end
                rec.comp:SetAbsolute(rec.absLoc, rec.absRot, rec.absScale)
                if rec.relTf ~= nil then
                    call_out_noleak(rec.comp, "K2_SetRelativeTransform", 3, rec.relTf, false, TF_REUSE_HIT, true)
                end
                rec.comp.bAutoManageAttachment = rec.autoManage
            end)
        end
        Replay.savedBurners[a] = nil
    end
    for a, rec in pairs(Replay.savedVapors) do
        if is_valid(rec.comp) then
            pcall(function() rec.comp:SetHiddenInGame(rec.origHidden, false) end)
        end
        Replay.savedVapors[a] = nil
    end
    Replay.vfxBound = false
end

function Replay.set_donor_suppressed(plane, suppressed)
    if not is_valid(plane) then return end
    for _, field in ipairs(DONOR_MESH_FIELDS) do
        local ok, comp = pcall(function() return plane[field] end)
        if ok and is_valid(comp) then
            set_comp_render_suppressed(comp, suppressed)
            if suppressed and (field == "PlaneBodyMesh" or field == "LandingGearOnMesh") then
                pcall(function()
                    if comp.VisibilityBasedAnimTickOption ~= 0 then comp.VisibilityBasedAnimTickOption = 0 end
                end)
            end
        end
    end
    if suppressed then
        -- Hide pilot & mounted weapon meshes attached to replay plane
        local pAddr = safe_addr(plane)
        local poseAddr = safe_addr(Replay.poseComp)
        pcall(function()
            local pm = plane.PilotMeshComponent
            if is_valid(pm) then
                Replay.hiddenMeshes[safe_addr(pm)] = pm
                set_comp_render_suppressed(pm, true)
            end
            local attached = {}
            plane:GetAttachedActors(attached, true, false)
            for _, item in ipairs(attached) do
                local a = (type(item) == "userdata" and type(item.get) == "function") and item:get() or item
                if is_valid(a) and is_valid(S.pilotClass) and a:IsA(S.pilotClass) then
                    local aa = safe_addr(a)
                    local m = nil
                    pcall(function() m = a.MeshComponent end)
                    Replay.hiddenPilots[aa] = { actor = a, mesh = m }
                    pcall(function() if not a.bHidden then a:SetActorHiddenInGame(true) end end)
                    if is_valid(m) then set_comp_render_suppressed(m, true) end
                end
            end
        end)
        for _, cls in ipairs({ S.smClass, S.skClass }) do
            if is_valid(cls) then
                pcall(function()
                    local comps = plane:K2_GetComponentsByClass(cls)
                    local function visit(c)
                        if should_suppress_extra_mesh(c, poseAddr) then
                            Replay.hiddenMeshes[safe_addr(c)] = c
                            set_comp_render_suppressed(c, true)
                        end
                    end
                    if type(comps) == "table" then
                        for _, item in ipairs(comps) do visit((type(item) == "userdata" and type(item.get) == "function") and item:get() or item) end
                    elseif comps ~= nil then
                        comps:ForEach(function(_, val) visit(val:get()) end)
                    end
                end)
            end
        end
        Replay.attach_vfx(plane)
    else
        Replay.restore_vfx()
        for a, comp in pairs(Replay.hiddenMeshes) do
            if is_valid(comp) then set_comp_render_suppressed(comp, false) end
            Replay.hiddenMeshes[a] = nil
        end
        for a, rec in pairs(Replay.hiddenPilots) do
            if is_valid(rec.actor) then pcall(function() rec.actor:SetActorHiddenInGame(false) end) end
            if is_valid(rec.mesh) then set_comp_render_suppressed(rec.mesh, false) end
            Replay.hiddenPilots[a] = nil
        end
    end
    Replay.donorSuppressed = suppressed
end

function Replay.set_pose_visible(vis, inCockpit)
    if not is_valid(Replay.poseComp) then return end
    local want = vis and (not inCockpit)
    if Replay.poseVisible == want then return end
    pcall(function()
        Replay.poseComp:SetVisibility(want, false)
        Replay.poseComp:SetHiddenInGame(not want, false)
    end)
    Replay.poseVisible = want
end

function M.tick_replay(replayPlane, now, audioMod, emlbAlpha, emlbPitch, emlbYaw)
    if (replayRec == nil) or (not is_valid(replayPlane)) then return false end
    if not ensure_engine_libs() then return false end

    -- If AC8 switched the live plane into Post-Mission Replay in-place while still in G/B form,
    -- cleanly restore Fighter meshes & afterburners from live state S BEFORE Replay takes ownership!
    local rAddr = safe_addr(replayPlane)
    if rAddr ~= 0 and S.planeAddr == rAddr and (S.donorSuppressed or S.vfxBound or S.poseVisible) then
        set_pose_comp_visible(false)
        set_donor_suppressed(replayPlane, false)
        S.curForm = FORM_F
        S.targetForm = FORM_F
        S.activeClip = nil
        S.clipAlpha = 0.0
    end

    local samp = replayRec.sample(replayPlane, now, S.gameplay)
    if samp == nil then return false end

    -- Decode recorded fire mask (bit 1 = GUN, bit 2 = EMLB) and drive Replay SFX across ALL forms (F/G/B)
    local gfMask = math.floor((samp.gunFire or 0) + 0.5)
    local isGunFire = (gfMask == 1) or (gfMask == 3)
    local isEmlbFire = (gfMask == 2) or (gfMask == 3)
    local replayPaused = (audioMod ~= nil) and (audioMod.replayAudioPaused == true)

    if (not replayPaused) and audioMod ~= nil then
        local curClip = samp.clip or 0
        local curAlpha = samp.calpha or 0.0
        if curClip ~= 0 and curAlpha < 0.78 then
            local clipStarted = (curClip ~= Replay.lastClip) or ((curAlpha + 0.25) < Replay.lastClipAlpha)
            if clipStarted and now >= (Replay.lastTransformSfxClock + 0.30) then
                local sKey = (curClip == 1) and "transformF2G" or ((curClip == 2) and "transformG2B" or "transformB2F")
                play_transform_sfx(audioMod, replayPlane, sKey, 0.86)
                Replay.lastTransformSfxClock = now
            end
        end
        Replay.lastClip = curClip
        Replay.lastClipAlpha = curAlpha

        if isGunFire and type(audioMod.play_gun) == "function" then
            pcall(audioMod.play_gun, replayPlane, now)
        end
        if isEmlbFire and (not Replay.lastEmlbPulse) and type(audioMod.play_emlb) == "function" then
            local rpSwp2 = nil
            pcall(function() rpSwp2 = replayPlane.SWP2 end)
            pcall(audioMod.play_emlb, replayPlane, rpSwp2, "SOC_Swp_2001", now)
        end
        Replay.lastEmlbPulse = isEmlbFire
    end

    local isTf = (samp.clip ~= 0) or (samp.form == FORM_G) or (samp.form == FORM_B)
    if not isTf then
        if Replay.donorSuppressed then
            Replay.set_pose_visible(false, false)
            Replay.set_donor_suppressed(replayPlane, false)
        end
        return false
    end

    local comp = Replay.ensure_pose_comp(replayPlane)
    if not is_valid(comp) then return false end

    local inCockpit = is_cockpit_camera_active(replayPlane)
    if (not Replay.donorSuppressed) or (now >= Replay.nextCleanupClock) then
        Replay.nextCleanupClock = now + 0.25
        Replay.set_donor_suppressed(replayPlane, true)
    end
    Replay.set_pose_visible(true, inCockpit)

    -- Temporarily save S.curForm & S.bayAlpha so shared overlay helpers evaluate cleanly for Replay form
    local savedCurForm = S.curForm
    local savedBayAlpha = S.bayAlpha

    if samp.clip ~= 0 then
        local cname = (samp.clip == 1) and "f2g" or ((samp.clip == 2) and "g2b" or "b2f")
        sample_clip_into(poses.clips[cname], smoothstep(samp.calpha), WORK_POSE)
    else
        S.curForm = samp.form
        local endClip = (samp.form == FORM_G) and poses.clips.f2g or poses.clips.g2b
        sample_clip_into(endClip, 1.0, WORK_POSE)

        if CFG.hoverEnabled and hover ~= nil then
            local hc = hover.clips
            local enterW = smoothstep(samp.hent or 1.0)
            local ph = samp.hph or 0.0
            local hlon = samp.hlon or 0.0
            local hlat = samp.hlat or 0.0
            if samp.form == FORM_G then
                blend_clip_into(hc.g_idle, ph, enterW, WORK_POSE, nil)
                if hlon < -0.02 then
                    blend_clip_into(hc.g_back, ph, (-hlon) * enterW, WORK_POSE, nil)
                elseif hlon > 0.02 then
                    blend_clip_into(hc.g_fwd, ph, hlon * enterW, WORK_POSE, nil)
                end
                if hlat < -0.04 then
                    blend_clip_into(hc.g_left, ph, (-hlat) * 0.75 * enterW, WORK_POSE, nil)
                elseif hlat > 0.04 then
                    blend_clip_into(hc.g_right, ph, hlat * 0.75 * enterW, WORK_POSE, nil)
                end
            elseif samp.form == FORM_B then
                blend_clip_into(hc.b_idle, ph, enterW, WORK_POSE, nil)
                if hlon < -0.02 then
                    blend_clip_into(hc.b_back, ph, (-hlon) * enterW, WORK_POSE, nil)
                elseif hlon <= 1.0 then
                    if hlon > 0.02 then blend_clip_into(hc.b_fwd, ph, hlon * enterW, WORK_POSE, nil) end
                else
                    blend_clip_into(hc.b_fwd, ph, enterW, WORK_POSE, nil)
                    blend_clip_into(hc.b_boost, ph, (hlon - 1.0) * enterW, WORK_POSE, nil)
                end
                if hlat < -0.04 then
                    blend_clip_into(hc.b_left, ph, (-hlat) * 0.70 * enterW, WORK_POSE, nil)
                elseif hlat > 0.04 then
                    blend_clip_into(hc.b_right, ph, hlat * 0.70 * enterW, WORK_POSE, nil)
                end
            end
            local legLinks = (samp.form == FORM_B) and LEG_LINKS_B or LEG_LINKS_G
            if legLinks ~= nil then
                for i = 1, #legLinks do
                    local lk = legLinks[i]
                    local po, co = (lk.pi - 1) * 7, (lk.ci - 1) * 7
                    local rx, ry, rz = qrot(WORK_POSE[po + 4], WORK_POSE[po + 5], WORK_POSE[po + 6], WORK_POSE[po + 7], lk.lx, lk.ly, lk.lz)
                    WORK_POSE[co + 1], WORK_POSE[co + 2], WORK_POSE[co + 3] = WORK_POSE[po + 1] + rx, WORK_POSE[po + 2] + ry, WORK_POSE[po + 3] + rz
                end
            end
        end

        enforce_rigid_arm_links(WORK_POSE, samp.form)
        -- Apply recorded gunpod auto-aim pose & head look-at
        local gaw = samp.gaw or 0.0
        if gaw > 0.005 and IDX_R_KATA ~= nil and IDX_R_BUKI ~= nil then
            local w = smoothstep(gaw)
            local kOff = (IDX_R_KATA - 1) * 7
            local bOff = (IDX_R_BUKI - 1) * 7
            local curDx, curDy, curDz = qrot(WORK_POSE[bOff + 4], WORK_POSE[bOff + 5], WORK_POSE[bOff + 6], WORK_POSE[bOff + 7], -1.0, 0.0, 0.0)
            local cl = math.sqrt(curDx * curDx + curDy * curDy + curDz * curDz)
            if cl > 1e-4 then curDx, curDy, curDz = curDx / cl, curDy / cl, curDz / cl end
            local fqx, fqy, fqz, fqw = qfrom_to(curDx, curDy, curDz, samp.gdx or 1.0, samp.gdy or 0.0, samp.gdz or 0.0)
            local dqx, dqy, dqz, dqw = qslerp_id(fqx, fqy, fqz, fqw, w)
            rotate_bone_subset_around_pivot(WORK_POSE, RIGHT_ARM_IDXS, WORK_POSE[kOff + 1], WORK_POSE[kOff + 2], WORK_POSE[kOff + 3], dqx, dqy, dqz, dqw)
            if samp.form == FORM_B and IDX_L_KATA ~= nil then
                local lo = (IDX_L_KATA - 1) * 7
                local lqx1, lqy1, lqz1, lqw1 = qaxis(0.0, 0.0, 1.0, math.rad(-26.0 * w))
                local lqx2, lqy2, lqz2, lqw2 = qaxis(0.0, 1.0, 0.0, math.rad(18.0 * w))
                local lqx, lqy, lqz, lqw = qnorm(qmul(lqx1, lqy1, lqz1, lqw1, lqx2, lqy2, lqz2, lqw2))
                rotate_bone_subset_around_pivot(WORK_POSE, LEFT_ARM_IDXS, WORK_POSE[lo + 1], WORK_POSE[lo + 2], WORK_POSE[lo + 3], lqx, lqy, lqz, lqw)
            end
            if IDX_KUBI ~= nil then
                local hOff = (IDX_KUBI - 1) * 7
                local hqx, hqy, hqz, hqw = qslerp_id(dqx, dqy, dqz, dqw, 0.45)
                rotate_bone_subset_around_pivot(WORK_POSE, HEAD_LOOK_IDXS, WORK_POSE[hOff + 1], WORK_POSE[hOff + 2], WORK_POSE[hOff + 3], hqx, hqy, hqz, hqw)
            end
            enforce_rigid_arm_links(WORK_POSE, samp.form)
        end

        -- EMLB dorsal/over-shoulder twin cannon turret overlay
        local useEmlb = math.max(samp.emlb or 0.0, emlbAlpha or 0.0)
        local useEP = ((samp.emlb or 0.0) > 0.05) and (samp.ep or 0.0) or (emlbPitch or 0.0)
        local useEY = ((samp.emlb or 0.0) > 0.05) and (samp.ey or 0.0) or (emlbYaw or 0.0)
        apply_emlb_turret_overlay(WORK_POSE, useEmlb, useEP, useEY)

        -- DX Chogokin leg missile bays (driven directly by recorded bayAlpha)
        if (samp.bay or 0.0) > 0.005 then
            S.bayAlpha = samp.bay
            apply_dx_leg_bays_overlay(WORK_POSE, true, 0.0)
        end
    end

    S.curForm = savedCurForm
    S.bayAlpha = savedBayAlpha

    flush_work_pose(comp, WORK_POSE)
    local rpGear, rpOnGnd = read_gear_and_ground(replayPlane)
    update_pose_ground_lift(replayPlane, comp, WORK_POSE, (rpGear > 0.005) or rpOnGnd, rpOnGnd, 0.05, Replay)

    -- Trigger we_290 barrel muzzle flash in Replay when firing GUN
    if isGunFire and (not inCockpit) then
        if (not is_valid(Replay.gunpodFx)) and is_valid(S.niagaraLib) then
            local ast = resolve_gun_muzzle_asset()
            if is_valid(ast) then
                local okFx, fx = pcall(function()
                    return S.niagaraLib:SpawnSystemAttached(
                        ast, comp, FName("BN_r_buki_fix"),
                        { X = -760.0, Y = -76.0, Z = -36.0 },
                        { pitch = 0.0, Pitch = 0.0, Yaw = 180.0, Roll = 0.0 },
                        0, false, false, 0, false
                    )
                end)
                if okFx and is_valid(fx) then Replay.gunpodFx = fx end
            end
        end
        if is_valid(Replay.gunpodFx) and (not Replay.gunpodFxActive) then
            pcall(function()
                Replay.gunpodFx:SetHiddenInGame(false, false)
                Replay.gunpodFx:Activate(true)
            end)
            Replay.gunpodFxActive = true
        end
    elseif Replay.gunpodFxActive and is_valid(Replay.gunpodFx) then
        pcall(function()
            Replay.gunpodFx:Deactivate()
            Replay.gunpodFx:SetHiddenInGame(true, false)
        end)
        Replay.gunpodFxActive = false
    end

    return true
end

function M.reset_for_map()
    if flightCtrl ~= nil then
        pcall(flightCtrl.reset_for_map)
    end
    if replayRec ~= nil then
        pcall(replayRec.finalize)
    end
    Replay.reset()
    Replay.lastClip = 0
    Replay.lastClipAlpha = 0.0
    Replay.lastTransformSfxClock = 0.0
    Replay.lastEmlbPulse = false
    LP.tlComp = nil
    LP.tlPlaneAddr = 0
    LP.gmRef = nil
    LP.towers = nil
    LP.nextTowerScan = 0.0
    LP.dumpedTowerAddr = 0
    LP.lastSig = ""
    S.gbLandingMode = false
    S.landingOnGround = false
    S.poseLiftZ = 0.0
    S.appliedPoseLiftZ = 0.0
    Replay.poseLiftZ = 0.0
    Replay.appliedPoseLiftZ = 0.0
    S.padPending = false
    S.padHoldFired = false
    S.padTapVerifyAt = nil
    GunSlot.boundPlane = nil
    GunSlot.boundPlaneAddr = 0
    GunSlot.boundAct = nil
    GunSlot.boundEq = nil
    GunSlot.boundEqAddr = 0
    GunSlot.cfgsDataAddr = 0
    GunSlot.cfgIdx = nil
    GunSlot.gunClassAddr = 0
    GunSlot.slotsDataAddr = 0
    GunSlot.slotsCount = 0
    GunSlot.savedSlots = nil
    GunSlot.savedPatternCount = nil
    GunSlot.savedPatternStorage = nil
    GunSlot.ready = false
    GunSlot.logDone = false
    GunSlot.warnDone = false
    GunSlot.lastRounds = nil
    GunSlot.lastBurstActive = false
    GunSlot.verifiedShotAt = {}
    GunSlot.verifyLogCount = 0
    GunSlot.liveMuzzleWorld = nil
    GunSlot.liveAimWorld = nil
    S.sysLib = nil
    S.mathLib = nil
    S.gameplay = nil
    S.poseClass = nil
    S.smClass = nil
    S.skClass = nil
    S.pilotClass = nil
    S.niagaraLib = nil
    S.niagaraClass = nil
    S.sceneCompClass = nil
    S.skelMesh = nil
    S.gunMuzzleAsset = nil
    S.gunpodMuzzleFx = nil
    S.gunpodMuzzleActive = false
    S.bellyMuzzleSuppressed = false
    S.savedBellyMuzzleObjs = {}
    S.gunMuzzleAdapter = nil
    clear_gun_socket_state()
    S.gunSocketLogDone = false
    S.nextGunSockCheckClock = 0.0
    S.weaponOverridesSuspended = false
    S.weaponResumeAt = 0.0
    S.savedGunFcsObjs = {}
    S.gunFcsActive = false
    S.gunFcsLogDone = false
    S.meshLoadAttempted = false
    S.meshLoadFailed = false
    S.planeAddr = 0
    S.poseComp = nil
    S.reuseTf = nil
    S.donorSuppressed = false
    S.poseVisible = false
    S.workPoseValid = false
    S.hiddenPilots = {}
    S.hiddenWeaponMeshes = {}
    S.nextCleanupScanClock = 0.0
    S.vfxController = nil
    S.vfxBound = false
    S.savedBurners = {}
    S.burnerClassCache = {}
    S.burnerCanonicalYaw = nil
    S.savedVapors = {}
    S.savedGunMuzzles = {}
    S.gunSocketErrLogDone = false
    S.gunMuzzleReanchorDone = false
    S.gunBulletReaimClock = {}
    S.gunReticleWidget = nil
    S.gunReticleTx = 0.0
    S.gunReticleTy = 0.0
    S.gunReticleLogDone = false
    S.prevPlanePos = nil
    S.prevPlaneVel = nil
    S.emlbMuzzleL = nil
    S.emlbMuzzleR = nil
    S.emlbTurretActive = false
    S.curForm = FORM_F
    S.targetForm = FORM_F
    S.activeClip = nil
    S.clipAlpha = 0.0
    S.lastClock = 0.0
    S.missionReadyAt = 0.0
    S.keyWasDown = false
    S.padWasDown = false
    S.camCompAddr = 0
    S.camOrig = nil
    S.curCamBack = 0.0
    S.curCamUp = 0.0
    S.curCamSide = 0.0
    S.camStageFromBack = 0.0
    S.camStageFromUp = 0.0
    S.camStageFromSide = 0.0
    S.inCockpitView = false
    S.hoverPhase = 0.0
    S.hoverEnterAlpha = 0.0
    S.hoverLon = 0.0
    S.hoverLat = 0.0
    S.prevVFwd = nil
    S.prevFwdVec = nil
    S.prevUpVec = nil
    S.smoothAccel = 0.0
    S.bayAlpha = 0.0
    S.sixAamHoldUntil = 0.0
    S.legLaunchLogCount = 0
    S.gunAimWeight = 0.0
    S.gunAimDirX = 1.0
    S.gunAimDirY = 0.0
    S.gunAimDirZ = 0.0
    S.gunFireRecoilUntil = 0.0
    S.liveAimActive = false
    S.liveLeadWorld = nil
    S.gunAimLogCount = 0
    S.lastTgtAddr = 0
    S.lastTgtPos = nil
    S.lastTgtVel = nil
end

return M
