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
}

local BURNER_VFX_FIELDS = {
    "AfterburnerInstances",
    "ABMaxInstances",
    "HeatDistortionInstances",
}

-- Bone name -> 1-based index lookup in poses.bones
local BONE_IDX = {}
for i, bn in ipairs(poses.bones) do
    BONE_IDX[bn] = i
end

-- Right upper-arm ball joint (BN_r_nino_02) through gunpod & fingers.
-- Keeps shoulder armor (BN_r_kata, BN_r_nino, BN_r_kata_cover) 100% locked to torso/hover pose!
local RIGHT_ARM_NAMES = {
    "BN_r_nino_02", "BN_r_nino_03",
    "BN_r_ude", "BN_r_te", "BN_r_te_02", "BN_r_buki_fix",
    "BN_r_yubi00", "BN_r_yubi01", "BN_r_yubi02", "BN_r_yubi03", "BN_r_yubi04",
}
local HEAD_LOOK_NAMES = {
    "BN_kubi", "BN_atama", "BN_l_tuno", "BN_r_tuno", "BN_l_tuno2", "BN_r_tuno2",
}
local RECOIL_NAMES = {
    "BN_r_ude", "BN_r_te", "BN_r_te_02", "BN_r_buki_fix",
    "BN_r_yubi00", "BN_r_yubi01", "BN_r_yubi02", "BN_r_yubi03", "BN_r_yubi04",
}

local RIGHT_ARM_IDXS, HEAD_LOOK_IDXS, RECOIL_IDXS = {}, {}, {}
for _, n in ipairs(RIGHT_ARM_NAMES) do if BONE_IDX[n] then RIGHT_ARM_IDXS[#RIGHT_ARM_IDXS + 1] = BONE_IDX[n] end end
for _, n in ipairs(HEAD_LOOK_NAMES) do if BONE_IDX[n] then HEAD_LOOK_IDXS[#HEAD_LOOK_IDXS + 1] = BONE_IDX[n] end end
for _, n in ipairs(RECOIL_NAMES) do if BONE_IDX[n] then RECOIL_IDXS[#RECOIL_IDXS + 1] = BONE_IDX[n] end end

local IDX_R_KATA = BONE_IDX["BN_r_nino_02"]
local IDX_R_BUKI = BONE_IDX["BN_r_buki_fix"]
local IDX_KUBI   = BONE_IDX["BN_kubi"]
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
    skelMesh = nil,
    gunMuzzleAsset = nil,
    gunpodMuzzleFx = nil,
    gunpodMuzzleActive = false,
    bellyMuzzleSuppressed = false,
    savedBellyMuzzleObjs = {},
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

local function quat_to_snapped_rotator(qx, qy, qz, qw)
    local r = quat_to_rotator(qx, qy, qz, qw)
    local sp = snap90(r.Pitch)
    local sy = snap90(r.Yaw)
    local sr = snap90(r.Roll)
    return { pitch = sp, Pitch = sp, Yaw = sy, Roll = sr }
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
    S.gunMuzzleReanchorDone = true
    return 1
end

local function restore_gun_muzzle_vfx()
    if is_valid(S.gunpodMuzzleFx) then
        pcall(function()
            S.gunpodMuzzleFx:Deactivate()
            S.gunpodMuzzleFx:SetHiddenInGame(true, false)
        end)
    end
    S.gunpodMuzzleActive = false
    for addr, rec in pairs(S.savedBellyMuzzleObjs) do
        if is_valid(rec.obj) then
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

local function attach_vfx_for_transformed(plane)
    if S.vfxBound then return end
    local ctrl = find_plane_vfx_controller(plane)
    if not (is_valid(ctrl) and is_valid(S.poseComp)) then return end
    local pAddr = safe_addr(plane)
    local body = nil
    pcall(function() body = plane.PlaneBodyMesh end)
    if not is_valid(body) then return end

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

    local legCount, wingCount = 0, 0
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
                        local rl = comp.RelativeLocation
                        local rr = comp.RelativeRotation
                        local rs = comp.RelativeScale3D
                        local sName = is_valid(par) and sock:ToString():lower() or ""
                        local relTf = S.mathLib:MakeRelativeTransform(comp:K2_GetComponentToWorld(), body:K2_GetComponentToWorld())
                        -- Use permanent classification cache so rapid F<->G<->B cycles NEVER misclassify leg vs wing nozzles!
                        local cls = S.burnerClassCache[a]
                        if cls == nil then
                            local isLeft = (relTf.Translation.Y < 0.0)
                            if sName:find("_l", 1, true) or sName:find("_01", 1, true) then
                                isLeft = true
                            elseif sName:find("_r", 1, true) or sName:find("_02", 1, true) then
                                isLeft = false
                            end
                            local isWingAux
                            if sName:find("pitchup", 1, true) ~= nil then
                                isWingAux = true
                            elseif sName:find("burner", 1, true) ~= nil then
                                isWingAux = false
                            else
                                isWingAux = (math.abs(relTf.Translation.Y) >= 280.0)
                            end
                            local bq = relTf.Rotation
                            cls = {
                                isLeft = isLeft,
                                isWingAux = isWingAux,
                                cleanRot = quat_to_snapped_rotator(bq.X, bq.Y, bq.Z, bq.W),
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
                        S.savedBurners[a] = {
                            comp = comp,
                            parent = par,
                            socket = sock,
                            relLoc = { X = rl.X, Y = rl.Y, Z = rl.Z },
                            relRot = { pitch = rr.Pitch or rr.pitch or 0.0, Pitch = rr.Pitch or rr.pitch or 0.0, Yaw = rr.Yaw or 0.0, Roll = rr.Roll or 0.0 },
                            relScale = { X = rs.X, Y = rs.Y, Z = rs.Z },
                            autoManage = comp.bAutoManageAttachment == true,
                            absLoc = comp.bAbsoluteLocation == true,
                            absRot = comp.bAbsoluteRotation == true,
                            absScale = comp.bAbsoluteScale == true,
                            targetBone = targetBone,
                            isWingAux = cls.isWingAux,
                            boneOffsetTf = S.mathLib:MakeTransform(
                                { X = offX, Y = offY, Z = offZ },
                                cls.cleanRot,
                                { X = rs.X, Y = rs.Y, Z = rs.Z }
                            ),
                        }
                    end
                    local rec = S.savedBurners[a]
                    comp.bAutoManageAttachment = false
                    comp:SetAbsolute(false, false, false)
                    comp:K2_AttachToComponent(S.poseComp, FName(rec.targetBone), 0, 0, 0, false)
                    comp:K2_SetRelativeTransform(rec.boneOffsetTf, false, {}, true)
                    if rec.isWingAux then wingCount = wingCount + 1 else legCount = legCount + 1 end
                end
            end
        end)
    end

    reanchor_gun_muzzle_vfx(plane)

    S.vfxBound = true
    if (legCount + wingCount) > 0 then
        log(string.format("Re-anchored 4-engine afterburners: %d leg nozzle(s) + %d wing aux nozzle(s).", legCount, wingCount))
    end
end

local function restore_vfx_for_fighter()
    if not S.vfxBound then return end
    restore_gun_muzzle_vfx()
    for a, rec in pairs(S.savedBurners) do
        if is_valid(rec.comp) then
            pcall(function()
                rec.comp.bAutoManageAttachment = false
                if is_valid(rec.parent) then
                    rec.comp:K2_AttachToComponent(rec.parent, rec.socket, 0, 0, 0, false)
                end
                rec.comp:SetAbsolute(rec.absLoc, rec.absRot, rec.absScale)
                rec.comp:K2_SetRelativeLocation(rec.relLoc, false, {}, true)
                rec.comp:K2_SetRelativeRotation(rec.relRot, false, {}, true)
                rec.comp:SetRelativeScale3D(rec.relScale)
                rec.comp.bAutoManageAttachment = rec.autoManage
            end)
        end
        S.savedBurners[a] = nil
    end
    for a, rec in pairs(S.savedVapors) do
        if is_valid(rec.comp) then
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
    S.donorSuppressed = false
    S.poseVisible = false
    S.workPoseValid = false
    S.camCompAddr = 0
    S.camOrig = nil
    S.vfxController = nil
    S.vfxBound = false
    S.savedBurners = {}
    S.burnerClassCache = {}
    S.savedVapors = {}
    S.savedGunMuzzles = {}
    S.gunpodMuzzleFx = nil
    S.gunpodMuzzleActive = false
    S.bellyMuzzleSuppressed = false
    S.savedBellyMuzzleObjs = {}
    S.gunMuzzleReanchorDone = false
    S.gunBulletReaimClock = {}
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
    local latTarget = clamp(latRate * 1.10, -1.0, 1.0)
    S.hoverLat = S.hoverLat + (latTarget - S.hoverLat) * clamp(dt * 5.0, 0.0, 1.0)

    local enterW = smoothstep(S.hoverEnterAlpha)

    if S.curForm == FORM_G then
        -- GERWALK longitudinal axis: -1 (airbrake mg290_14) .. 0 (hover idle mg290_63) .. +1 (forward cruise/sprint mg290_13)
        local lonTarget
        if accel < -750.0 then
            lonTarget = clamp((accel + 750.0) / -3200.0, 0.0, 1.0) * -1.0
        elseif spdKmh < 850.0 then
            lonTarget = clamp((850.0 - spdKmh) / 500.0, 0.0, 0.65) * -1.0
        else
            local spdW = clamp((spdKmh - 1100.0) / 1800.0, 0.0, 1.0)
            local accBoost = clamp((accel - 600.0) / 3500.0, 0.0, 0.6)
            lonTarget = clamp(spdW + accBoost, 0.0, 1.0)
        end
        S.hoverLon = S.hoverLon + (lonTarget - S.hoverLon) * clamp(dt * 4.0, 0.0, 1.0)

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
        -- Battroid longitudinal axis: -1 (brake mb290_37) .. 0 (idle mb290_63) .. +1 (fwd mb290_36) .. +2 (boost forward-lean mb290_46!)
        local lonTarget
        if accel < -750.0 then
            lonTarget = clamp((accel + 750.0) / -3200.0, 0.0, 1.0) * -1.0
        elseif spdKmh < 850.0 then
            lonTarget = clamp((850.0 - spdKmh) / 500.0, 0.0, 0.70) * -1.0
        elseif spdKmh < 2400.0 and accel < 1800.0 then
            lonTarget = clamp((spdKmh - 950.0) / 1450.0, 0.0, 1.0)
        else
            local boostSpd = clamp((spdKmh - 2200.0) / 2200.0, 0.0, 1.0)
            local boostAcc = clamp((accel - 1200.0) / 3500.0, 0.0, 1.0)
            lonTarget = 1.0 + clamp(math.max(boostSpd, boostAcc), 0.0, 1.0)
        end
        S.hoverLon = S.hoverLon + (lonTarget - S.hoverLon) * clamp(dt * 3.8, 0.0, 1.0)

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
end

-- ============================================================================
-- Stage T2.2: GUN (we_290) Auto-Aiming Enemy Tracker + Live Muzzle Solution
-- ============================================================================
local function is_live_enemy_target(tgt, plane)
    if not (is_valid(tgt) and safe_addr(tgt) ~= safe_addr(plane)) then return false end
    local ok, alive = pcall(function()
        if tgt.bIsActivated == false then return false end
        local hp = tgt.HealthInternal
        if type(hp) == "number" and hp <= 0.0 then return false end
        return true
    end)
    return ok and alive == true
end

local function get_plane_velocity_safe(plane, pLoc, now)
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
    local okP, tLoc = pcall(function() return tgt:K2_GetActorLocation() end)
    if not (okP and tLoc) then return nil, nil, nil, nil, nil end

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

    -- Exact 2-pass iterative lead-intercept compensating for aircraft velocity (matches main.lua EMLB solver!)
    -- Notice: AC8 GUN bullet moves at exact world velocity = GUN_BULLET_SPEED * aimDir (when we set mov.Velocity directly!)
    local lat = 0.030
    local tof = clamp(dist0 / GUN_BULLET_SPEED, 0.0, 1.50) + lat
    local lx1, ly1, lz1 = tLoc.X + vx * tof, tLoc.Y + vy * tof, tLoc.Z + vz * tof
    local d1 = math.sqrt((lx1 - shoulderWorld.X)^2 + (ly1 - shoulderWorld.Y)^2 + (lz1 - shoulderWorld.Z)^2)
    if d1 >= 100.0 then
        tof = clamp(d1 / GUN_BULLET_SPEED, 0.0, 1.50) + lat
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

local function apply_gun_aim_overlay(plane, now, dt, buf)
    S.liveAimActive = false
    S.liveLeadWorld = nil

    if (not CFG.gunAutoAimEnabled) or hover == nil or IDX_R_KATA == nil or IDX_R_BUKI == nil then
        S.gunAimWeight = 0.0
        return
    end

    local okTf, pLoc, fwd, rgt, up = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector(), plane:GetActorUpVector()
    end)
    if not (okTf and pLoc and fwd and rgt and up) then return end

    local kOff = (IDX_R_KATA - 1) * 7
    local kx, ky, kz = buf[kOff + 1], buf[kOff + 2], buf[kOff + 3]
    local shoulderWorld = {
        X = pLoc.X + fwd.X * kx + rgt.X * ky + up.X * kz,
        Y = pLoc.Y + fwd.Y * kx + rgt.Y * ky + up.Y * kz,
        Z = pLoc.Z + fwd.Z * kx + rgt.Z * ky + up.Z * kz,
    }

    local firingNow = (now < S.gunFireRecoilUntil)
    local maxYaw   = (S.curForm == FORM_B) and 75.0 or 62.0
    local maxPitch = (S.curForm == FORM_B) and 58.0 or 48.0
    local tgt, leadWorld, lx, ly, lz = resolve_gun_target_lead(plane, now, pLoc, shoulderWorld, fwd, rgt, up, maxYaw, maxPitch)

    local wantAim = (leadWorld ~= nil)
    local wantDx, wantDy, wantDz = 1.0, 0.0, 0.0
    if wantAim then
        wantDx, wantDy, wantDz = lx, ly, lz
        S.liveAimActive = true
        S.liveLeadWorld = leadWorld
    end

    -- Raise gunpod whenever locked enemy is in firing cone (Option 1) OR while actively firing GUN (straight forward!)
    local activeAim = wantAim or firingNow
    if activeAim then
        S.gunAimWeight = clamp(S.gunAimWeight + dt * 9.0, 0.0, 1.0)
        local sb = clamp(dt * 24.0, 0.0, 1.0)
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
        rotate_bone_subset_around_pivot(buf, RIGHT_ARM_IDXS, kx, ky, kz, dqx, dqy, dqz, dqw)

        if IDX_KUBI ~= nil then
            local hOff = (IDX_KUBI - 1) * 7
            local hqx, hqy, hqz, hqw = qslerp_id(dqx, dqy, dqz, dqw, 0.45)
            rotate_bone_subset_around_pivot(buf, HEAD_LOOK_IDXS, buf[hOff + 1], buf[hOff + 2], buf[hOff + 3], hqx, hqy, hqz, hqw)
        end

        if firingNow then
            S.gunRecoilPhase = S.gunRecoilPhase + dt * 65.0
            local kick = (0.55 + 0.45 * math.sin(S.gunRecoilPhase)) * 16.0
            local bx, by, bz = qrot(buf[bOff + 4], buf[bOff + 5], buf[bOff + 6], buf[bOff + 7], -1.0, 0.0, 0.0)
            for i = 1, #RECOIL_IDXS do
                local ro = (RECOIL_IDXS[i] - 1) * 7
                buf[ro + 1] = buf[ro + 1] - bx * kick
                buf[ro + 2] = buf[ro + 2] - by * kick
                buf[ro + 3] = buf[ro + 3] - bz * kick
            end
        end
    end

    local bOff = (IDX_R_BUKI - 1) * 7
    local bqx, bqy, bqz, bqw = buf[bOff + 4], buf[bOff + 5], buf[bOff + 6], buf[bOff + 7]
    local mox, moy, moz = qrot(bqx, bqy, bqz, bqw, -760.0, -76.0, -36.0)
    S.liveMuzzleLocalX = buf[bOff + 1] + mox
    S.liveMuzzleLocalY = buf[bOff + 2] + moy
    S.liveMuzzleLocalZ = buf[bOff + 3] + moz
    S.liveBarrelLocalX, S.liveBarrelLocalY, S.liveBarrelLocalZ = qrot(bqx, bqy, bqz, bqw, -1.0, 0.0, 0.0)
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

local function is_transform_blocked(plane)
    local ok, blocked = pcall(function()
        if not plane:IsPlayerControlled() then return true end
        if plane.bIsReplayMode == true then return true end
        if plane:IsCinematicMode() then return true end
        if is_valid(S.gameplay) and S.gameplay:IsGamePaused(plane) then return true end
        local gearRate = plane:GetGearDownRate()
        if type(gearRate) == "number" and gearRate > 0.05 then return true end
        return false
    end)
    return (not ok) or blocked
end

local function poll_transform_input(plane)
    if S.inputFailed then return false end
    local okCtrl, ctrl = pcall(function() return plane:GetController() end)
    if not (okCtrl and is_valid(ctrl)) then
        S.keyWasDown = false
        S.padWasDown = false
        return false
    end
    if S.keyFKey == nil then
        S.keyFKey = { KeyName = FName(CFG.keyboardKey) }
    end
    if CFG.gamepadKey and S.padFKey == nil then
        S.padFKey = { KeyName = FName(CFG.gamepadKey) }
    end

    local okK, kDown = pcall(function() return ctrl:IsInputKeyDown(S.keyFKey) end)
    if not okK then
        S.inputFailed = true
        log("WARN: IsInputKeyDown unavailable: " .. tostring(kDown))
        return false
    end
    local kPressed = (kDown == true) and (S.keyWasDown == false)
    S.keyWasDown = (kDown == true)

    local pPressed = false
    if S.padFKey ~= nil then
        local okP, pDown = pcall(function() return ctrl:IsInputKeyDown(S.padFKey) end)
        if okP then
            pPressed = (pDown == true) and (S.padWasDown == false)
            S.padWasDown = (pDown == true)
        end
    end
    return kPressed or pPressed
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
        play_transform_sfx(audioMod, plane, "transformDeploy", 0.78)
    elseif S.curForm == FORM_G then
        S.activeClip = "g2b"
        S.clipAlpha = 0.0
        play_transform_sfx(audioMod, plane, "transformDeploy", 0.78)
    else
        S.activeClip = "b2f"
        S.clipAlpha = 0.0
        play_transform_sfx(audioMod, plane, "transformStow", 0.75)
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
    local tNow = now or os.clock()
    S.gunFireRecoilUntil = tNow + 0.16
    if not S.gunMuzzleReanchorDone then
        reanchor_gun_muzzle_vfx(plane)
    end
    local wAddr = safe_addr(weaponObj)
    if wAddr ~= 0 then
        local prevT = S.gunBulletReaimClock[wAddr]
        if prevT ~= nil and (tNow - prevT) < 0.04 then
            return true
        end
        S.gunBulletReaimClock[wAddr] = tNow
    end

    local okTf, pLoc, fwd, rgt, up = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector(), plane:GetActorUpVector()
    end)
    if not (okTf and pLoc and fwd and rgt and up) then return false end

    local mx, my, mz = S.liveMuzzleLocalX, S.liveMuzzleLocalY, S.liveMuzzleLocalZ
    local muzzleW = {
        X = pLoc.X + fwd.X * mx + rgt.X * my + up.X * mz,
        Y = pLoc.Y + fwd.Y * mx + rgt.Y * my + up.Y * mz,
        Z = pLoc.Z + fwd.Z * mx + rgt.Z * my + up.Z * mz,
    }

    local dx, dy, dz
    if S.liveAimActive and S.liveLeadWorld ~= nil then
        dx = S.liveLeadWorld.X - muzzleW.X
        dy = S.liveLeadWorld.Y - muzzleW.Y
        dz = S.liveLeadWorld.Z - muzzleW.Z
    else
        -- Free-fire with no target in cone: shoot straight along aircraft HUD reticle (+X), NEVER sideways!
        dx, dy, dz = fwd.X, fwd.Y, fwd.Z
    end
    local len = math.sqrt(dx * dx + dy * dy + dz * dz)
    if len < 1e-4 then return false end
    dx, dy, dz = dx / len, dy / len, dz / len

    -- Also compensate bullet velocity for AC8's own physics tick by matching exact world velocity vector!
    local horiz = math.sqrt(dx * dx + dy * dy)
    local pDeg = math.deg(atan2(dz, horiz))
    local yDeg = math.deg(atan2(dy, dx))
    local rot = { pitch = pDeg, Pitch = pDeg, Yaw = yDeg, Roll = 0.0 }
    if is_valid(S.mathLib) and S.liveAimActive and S.liveLeadWorld ~= nil then
        local okL, nativeLook = pcall(function() return S.mathLib:FindLookAtRotation(muzzleW, S.liveLeadWorld) end)
        if okL and nativeLook ~= nil then rot = nativeLook end
    end

    pcall(function()
        weaponObj:K2_SetActorLocationAndRotation(muzzleW, rot, false, {}, true)
        local mov = weaponObj.WeaponMovement
        if is_valid(mov) then
            mov:SetVelocityInLocalSpace({ X = GUN_BULLET_SPEED, Y = 0.0, Z = 0.0 })
            mov.Velocity = { X = dx * GUN_BULLET_SPEED, Y = dy * GUN_BULLET_SPEED, Z = dz * GUN_BULLET_SPEED }
        end
    end)

    if S.gunAimLogCount < 6 then
        S.gunAimLogCount = S.gunAimLogCount + 1
        log(string.format("GUN Gunpod Muzzle Fire #%d (form=%s, autoAim=%s): muzzleLocal=(%.0f,%.0f,%.0f)",
            S.gunAimLogCount, FORM_NAMES[S.curForm], tostring(S.liveAimActive), mx, my, mz))
    end
    return true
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
    local pressed = poll_transform_input(plane)

    if blocked and (S.curForm ~= FORM_F or S.activeClip ~= nil) then
        if S.activeClip == nil and S.curForm ~= FORM_F then
            S.targetForm = FORM_F
        end
    elseif pressed and (not blocked) then
        local nextForm = (S.targetForm + 1) % 3
        S.targetForm = nextForm
        log(string.format("Transform requested -> %s (cur=%s, clip=%s)",
            FORM_NAMES[nextForm], FORM_NAMES[S.curForm], tostring(S.activeClip or "idle")))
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
                play_transform_sfx(audioMod, plane, "transformStow", 0.58)
                log("Locked into " .. FORM_NAMES[S.curForm])
                if S.curForm == FORM_F then
                    S.bayAlpha = 0.0
                    S.gunAimWeight = 0.0
                    S.liveAimActive = false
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

    if math.abs(S.curCamBack) > 0.05 or math.abs(S.curCamUp) > 0.05 or math.abs(S.curCamSide) > 0.05
        or math.abs(wantBack) > 0.05 or math.abs(wantUp) > 0.05 or math.abs(wantSide) > 0.05 then
        apply_camera_offset(plane, wantBack, wantUp, wantSide)
    end
end

function M.reset_for_map()
    S.sysLib = nil
    S.mathLib = nil
    S.gameplay = nil
    S.poseClass = nil
    S.smClass = nil
    S.skClass = nil
    S.pilotClass = nil
    S.niagaraLib = nil
    S.niagaraClass = nil
    S.skelMesh = nil
    S.gunMuzzleAsset = nil
    S.gunpodMuzzleFx = nil
    S.gunpodMuzzleActive = false
    S.bellyMuzzleSuppressed = false
    S.savedBellyMuzzleObjs = {}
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
    S.savedVapors = {}
    S.savedGunMuzzles = {}
    S.gunpodMuzzleFx = nil
    S.gunpodMuzzleActive = false
    S.bellyMuzzleSuppressed = false
    S.savedBellyMuzzleObjs = {}
    S.gunMuzzleReanchorDone = false
    S.gunBulletReaimClock = {}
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
