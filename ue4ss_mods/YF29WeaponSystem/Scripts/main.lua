--[[
  YF29WeaponSystem - Clean UE4SS Lua runtime companion for AC8 YF-29 Durandal Mod
  Donor Aircraft: PP0026_su47 (PlaneTypeID = 26010)

  Responsibilities:
    1. Save SPW Unlock & Loadout Migration (strictly scoped to PlaneID 26010):
       Ensures WID_6aam (6), WID_tls (28), and WID_8agm (9) are present in
       CampaignSaveData.AircraftTypeRecords[PlaneID=26010].OwnedWeapons and
       replaces stale vanilla SAAM/UGB/HPAA (23/30/14) entries in PilotData &
       AircraftSets so all 3 SPWs are selectable in Hangar on existing saves.
    2. PlayerWeaponActivator Binding (strictly scoped to BP_PlayerPlane_PP0026_su47_C):
       Rebinds SpecialWeaponConfigs[1..3] on the Su-47 archetype & spawned actors
       to BP_plwp_6aam_r0_C, BP_plwp_tls_x0_C, and BP_plwp_8agm_a0_C.
    3. YF-29 Scoped Weapon Performance Tuning:
       Applies YF-29 combat performance profiles (GUN / MSL / 6AAM / TLS / 8AGM)
       ONLY while piloting PlaneTypeID == 26010, and snapshots/restores vanilla
       CDO defaults whenever switching to any other aircraft.
]]

local MOD_TAG = "[YF29WeaponSystem]"

local TARGET_PLANE_ID = 26010

local WID_MG   = 1
local WID_MSL  = 2
local WID_6AAM = 6
local WID_8AGM = 9
local WID_HPAA = 14
local WID_SAAM = 23
local WID_TLS  = 28
local WID_UGB  = 30
local WID_IEWS = 41
local WID_EMLB = 45

local DESIRED_OWNED_SPWS = { WID_6AAM, WID_EMLB, WID_IEWS }
local DEFAULT_EQUIP_SPWS = { WID_6AAM, WID_EMLB }
local VALID_YF29_SPW_SET = { [WID_6AAM] = true, [WID_EMLB] = true, [WID_IEWS] = true }
local STALE_SU47_SPW_SET = { [WID_SAAM] = true, [WID_UGB] = true, [WID_HPAA] = true, [WID_TLS] = true, [WID_8AGM] = true }

local CLASS_PATHS = {
    su47    = "/Game/Blueprints/Vehicle/Player/Plane/PP0026_su47/BP_PlayerPlane_PP0026_su47.BP_PlayerPlane_PP0026_su47_C",
    gun     = "/Game/Blueprints/Weapons/GUN/GUN/Player/BP_plwp_gun_x1.BP_plwp_gun_x1_C",
    msl     = "/Game/Blueprints/Weapons/MSL/Player/Msl/BP_plwp_msl_r0.BP_plwp_msl_r0_C",
    mslBase = "/Game/Blueprints/Weapons/MSL/Player/Msl/BP_plwp_msl_a0.BP_plwp_msl_a0_C",
    sp1     = "/Game/Blueprints/Weapons/MSL/Player/6aam/BP_plwp_6aam_r0.BP_plwp_6aam_r0_C",
    sp1Base = "/Game/Blueprints/Weapons/MSL/Player/6aam/BP_plwp_6aam_a0.BP_plwp_6aam_a0_C",
    sp2     = "/Game/Blueprints/Weapons/EML/Player/BP_plwp_eml_x3.BP_plwp_eml_x3_C",
    sp2Base = "/Game/Blueprints/Weapons/EML/Player/BP_plwp_eml_x0.BP_plwp_eml_x0_C",
    sp3     = "/Game/Blueprints/Weapons/Electronic/IEWS/Player/BP_plwp_iews_x0.BP_plwp_iews_x0_C",
    agmRef  = "/Game/Blueprints/Weapons/MSL/Player/8agm/BP_plwp_8agm_a0.BP_plwp_8agm_a0_C",
}

local MICRO_MISSILE_MESH_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SM_YF29_MicroMissile.SM_YF29_MicroMissile"
local SWP2_DEPLOYED_MESH_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SM_PP0026_su47_SWP2.SM_PP0026_su47_SWP2"
local SWP2_STOWED_MESH_PATH   = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SM_PP0026_su47_SWP2_Stowed.SM_PP0026_su47_SWP2_Stowed"
local MISSILE_SWAP_KEYS = { "msl", "sp1" }
local MISSILE_SWAP_WIDS = { [WID_MSL] = true, [WID_6AAM] = true }

local SPW_SLOT_SPEC = {
    { index = 1, key = "sp1", wid = WID_6AAM },
    { index = 2, key = "sp2", wid = WID_EMLB },
    { index = 3, key = "sp3", wid = WID_IEWS },
}

-- Verified against AC8 C++ UProperty schema & vanilla CDO units (cm, cm/s, deg, sec)
local YF29_WEAPON_PROFILES = {
    [WID_MG] = {
        classKey = "gun",
        props = {
            damage = 28.0,
            LoadTime = 0.08,
            SpeedInitial = 222222.0,       -- 8000 km/h
            EffectiveTime = 1.35,          -- ~3000 m effective range
            LifeTime = 1.50,               -- ~3330 m max travel
            RayCastRadius = 750.0,         -- 7.5 m generous hit envelope
            MaxSpawnAngle = 0.25,          -- tight pulse dispersion
            AntiShipDamageRate = 30.0,
        },
    },
    [WID_MSL] = {
        classKey = "msl",
        extraClassKeys = { "mslBase" },
        checkProp = "MaxRotationAngle",
        props = {
            damage = 80.0,
            LoadTime = 2.2,
            LockonRange = 450000.0,        -- 4500 m
            LockonAngle = 55.0,
            LockonInitialSpeed = 120.0,
            LockonMaximumSpeed = 480.0,
            MaxHomingAngle = 180.0,        -- full-sphere seeker retention for high-speed loop-backs
            MaxRotationAngle = 185.0,      -- razor-sharp dogfight turn rate (vanilla 60 deg/s)
            ReducedHomingDuration = 0.0,
            ReducedHomingRotationAngle = 185.0,
            bShouldDetonateOnMiss = false,
            HomingForesightAmount = 0.70,  -- strong lead-pursuit interception (vanilla 0.20)
            HomingReductionInCloud = 0.0,
            SpeedMaximum = 180556.0,       -- 6500 km/h (outruns 5500 km/h YF-29)
            Acceleration = 50000.0,        -- 1800 km/h/s explosive rail separation
            AccelerationDelayFromStart = 0.0,
            HomingDelayFromStart = 0.0,
            LifeTime = 22.0,               -- extended missile fuel for sustained high-speed pursuit (vanilla 9.0 s)
        },
    },
    [WID_6AAM] = {
        classKey = "sp1",
        extraClassKeys = { "sp1Base" },
        checkProp = "PotentialTargets",
        props = {
            -- 12-Target Air+Ground Omni-Purpose Micro-Missile Swarm (YF-29 Itano Circus; capped at AC8 native 12-slot HUD ceiling)
            damage = 85.0,
            AntiShipDamageRate = 1.6,
            ImpactRadius = 450.0,          -- 4.5 m micro-warhead proximity/ground splash
            ExplosionRadius = 1200.0,      -- 12.0 m blast envelope
            LoadTime = 4.5,                -- 4.5 s salvo reload (vanilla 24.0 s)
            MaxLoadedCount = 12,           -- 12 micro-missiles per ready salvo (AC8 HUD hard cap = 12; 240 ammo = 20 full salvos)
            bFireAllInOneShot = true,      -- Option 1: single press launches entire locked salvo
            bCanUseSameSlot = true,        -- allow multi-slot sharing if needed
            LockOnTargetType = 0,          -- ELiveTargetType::AIR_AND_GROUND (0)
            PotentialTargets = 12,         -- 12 concurrent seekers (AC8 engine/HUD native ADMM ceiling; >12 triggers 12-N negative TArray resize assert)
            bMultipleLockOn = true,
            MultipleLockOnMaxNum = 3,      -- stack up to 3 missiles per target when < 12 enemies
            LockonRange = 750000.0,        -- 7500 m multi-lock range
            TargetSelectionMidRange = 1000000.0,
            LockonAngle = 55.0,            -- 110-deg panoramic Ex-Gear multi-lock cone
            LockonInitialSpeed = 360.0,
            LockonMaximumSpeed = 980.0,
            LockonAccelerationTime = 0.35,
            LockonDelayBetweenSeekers = 0.035, -- 0.70 s rapid sweep across all 20 seekers (vanilla 0.15 s)
            LockonReductionInCloud = 0.0,
            LockonRangeReductionInCloud = 0.0,
            InitialSpeed = 24000.0,        -- 864 km/h radial ejection out of 20 fanned leg-bay tubes
            IgnitionInitialSpeed = 28000.0,
            MaxAngleForDelayedAcc = 180.0,
            AccelerationDelayFromStart = 0.06,
            HomingDelayFromStart = 0.16,   -- radial umbrella bloom before snapping onto target
            MaxHomingAngle = 180.0,        -- full-sphere 360-deg omni-directional seeker retention
            MaxRotationAngle = 175.0,      -- razor-sharp micro-missile snap turn (vanilla 45 deg/s)
            MaxHomingAngleNotCaptured = 180.0,
            MaxRotationAngleNotCaptured = 175.0,
            ReducedHomingDuration = 0.0,
            ReducedHomingRotationAngle = 175.0,
            bShouldDetonateOnMiss = false,
            bIsReactiveToFlare = false,
            HomingForesightAmount = 0.70,
            HomingReductionInCloud = 0.0,
            SpeedMaximum = 205000.0,       -- 7380 km/h (outruns 5500 km/h YF-29)
            Acceleration = 52000.0,        -- 1872 km/h/s
            LifeTime = 28.0,               -- extended fuel for long-range pursuit (vanilla 22.5 s)
        },
    },
    [WID_EMLB] = {
        classKey = "sp2",
        extraClassKeys = { "sp2Base" },
        checkProp = "damage",
        props = {
            -- YF-29 Dorsal Deployed Twin Heavy Quantum Beam Cannon (X-40 EMLB dual-barrel auto-tracking burst)
            damage = 125.0,
            LoadTime = 5.5,                -- vanilla 10.5 s -> 5.5 s
            MaxLoadedCount = 2,            -- dual dorsal barrels SOC_Swp_2001 & SOC_Swp_2002
            bBurstShot = true,
            BurstShotCount = 2,            -- twin synchronized EMLB quantum beams per trigger pull
            bFireAllInOneShot = true,
            bReloadOnFire = false,
            bReloadAfterAllFired = true,
            bCanUseSameSlot = true,
            SpeedInitial = 1111111.125,    -- 40,000 km/h instant quantum beam
            SpeedInitialRandRate = 0.0,    -- pinpoint quantum beam velocity (zero random scatter)
            MaxSpawnAngle = 0.0,           -- zero random dispersion
            RayCastRadius = 750.0,         -- 7.5 m generous quantum beam hit envelope (vanilla 4.0 m)
            EffectiveTime = 1.15,
            LifeTime = 2.8,
            TrailTime = 1.6,
            AntiShipDamageRate = 2.2,
            -- Native AC8 EML Selection Assist & FCS auto-aim enhancement (paired with 360-deg turret tracking!)
            SelectionAssistType = 1,       -- ELiveSelectionAssistType::UNGUIDED_MGP
            SelectionAssistRange = 1000000.0, -- 10 km tracking & auto-aim range
            SelectionAssistAngle = 45.0,   -- widened from vanilla 0.5 deg -> 45 deg forward cone
            SelectionAssistRadius = 1500.0,
            bFCSUseBaseLockOn = true,
            bFCSUseObjectLockOn = true,
            FCSAngleLimit = 65.0,
            FCSForesightAmount = 1.0,
        },
    },
    [WID_IEWS] = {
        classKey = "sp3",
        checkProp = "JammingEffectRangeMeter",
        props = {
            -- YF-29 Fold-Wave Integrated Electronic Warfare System (IEWS)
            SupportTimeCampaign = 30.0,    -- vanilla 26.0 s
            JammingTimeCampaign = 30.0,    -- vanilla 26.0 s
            JammingEffectRangeMeter = 5000.0, -- vanilla 3200 m -> 5.0 km Fold-Wave dome
            LifeTime = 34.0,               -- vanilla 30.0 s
            LoadTime = 24.0,               -- vanilla 42.0 s -> 24.0 s
        },
    },
}

-- Runtime state
local retainedClasses = {}
local retainedMicroMissile = nil
local retainedSwp2DeployedMesh = nil
local retainedSwp2StowedMesh = nil
local retainedSmCompClass = nil
local vanillaSnapshots = {}
local vanillaObjectTypes = {}
local yf29Active = false
local microSwapLogCount = 0
local lastSaveSyncClock = 0.0
local lastProfileApplyClock = 0.0
local lastSixAamSpawnClock = 0.0
local sixAamSalvoIndex = 0
local emlbBarrelIndex = 0
local emlbSnapLogCount = 0
local swp2DeployAlpha = 0.0
local swp2LastTickClock = 0.0
local swp2LastSelected = nil
local swp2CurrentPose = nil
local swp2StowedApplied = false
local swp2RigsMoved = false
local swp2TickQueued = false
local swp2HudLogDone = false
local swp2LoopStarted = false
local mapTransitionPaused = false
local cachedYf29Plane = nil
local cachedPlayerStateWidget = nil
local cachedSel0 = nil
local cachedSel1 = nil
local cachedSel2 = nil
local nextPlaneSearchClock = 0.0
local nextHudSearchClock = 0.0
local archetypeBound = false
local find_live_yf29_plane

-- Persistent reusable structs for hot-path UE calls (minimizes Lua GC churn inside UE4SS!)
local REUSE_LOC_ZERO  = { X = 0.0, Y = 0.0, Z = 0.0 }
local REUSE_ROT_ZERO  = { Pitch = 0.0, Yaw = 0.0, Roll = 0.0 }
local REUSE_LOC_BOOM  = { X = 0.0, Y = 0.0, Z = 0.0 }
local REUSE_LOC_SWP2  = { X = 0.0, Y = 0.0, Z = 0.0 }
local REUSE_ROT_SWP2  = { Pitch = 0.0, Yaw = 0.0, Roll = 0.0 }
local REUSE_HIT       = {}

local SWP2_STOW_Z = -240.0
local SWP2_DEPLOY_DURATION = 0.35
local SWP2_GIMBAL_PIVOT = { x = 219.499, y = 0.0, z = 375.750 } -- Exact se3 swivel gimbal joint on top of se2 boom
local SWP2_SLEW_SPEED_DEG = 420.0   -- Snappy Macross turret tracking slew rate (deg/s)
local SWP2_PITCH_MIN_DEG = -15.0    -- Avoid barrel clipping into nose/cockpit
local SWP2_PITCH_MAX_DEG = 80.0     -- Full dorsal upper-hemisphere elevation
local SWP2_TRACK_MAX_RANGE = 1000000.0 -- 10 km auto-aim tracking range
local EMLB_BEAM_SPEED = 1111111.125 -- cm/s (40,000 km/h)

local swp2CurYaw = 0.0
local swp2CurPitch = 0.0
local emlbAimValid = false
local emlbAimTarget = nil
local emlbAimWorldDir = nil
local emlbAimWorldRot = nil
local emlbAimLeadPos = nil
local emlbAimLogCount = 0

local EMLB_MUZZLE_LOCAL = {
    { x = 370.014, y = -133.911, z = 20.090, sock = "SOC_Swp_2001" }, -- Left dorsal barrel relative to gimbal
    { x = 370.014, y =  133.917, z = 20.090, sock = "SOC_Swp_2002" }, -- Right dorsal barrel relative to gimbal
}

local function log(msg)
    print(string.format("%s %s\n", MOD_TAG, tostring(msg)))
end

local function is_valid(obj)
    if obj == nil then
        return false
    end
    local ok, valid = pcall(function()
        return obj:IsValid()
    end)
    return ok and valid == true
end

local function safe_get(obj, key)
    if not is_valid(obj) then
        return nil
    end
    local ok, val = pcall(function()
        return obj[key]
    end)
    if ok then
        return val
    end
    return nil
end

local function safe_set(obj, key, val)
    if not is_valid(obj) then
        return false
    end
    local ok = pcall(function()
        obj[key] = val
    end)
    return ok
end

local function get_full_name(obj)
    if not is_valid(obj) then
        return ""
    end
    local ok, name = pcall(function()
        return obj:GetFullName()
    end)
    return ok and tostring(name) or ""
end

local function find_class_cached(key, allowLoad)
    local cached = retainedClasses[key]
    if is_valid(cached) then
        return cached
    end
    local path = CLASS_PATHS[key]
    if not path then
        return nil
    end
    local ok, obj = pcall(StaticFindObject, path)
    if (not (ok and is_valid(obj))) and allowLoad then
        local okLoad, loaded = pcall(LoadAsset, path)
        if okLoad and is_valid(loaded) then
            obj = loaded
        else
            ok, obj = pcall(StaticFindObject, path)
        end
    end
    if is_valid(obj) then
        retainedClasses[key] = obj
        return obj
    end
    return nil
end

local function get_micro_missile_mesh(allowLoad)
    if is_valid(retainedMicroMissile) then
        return retainedMicroMissile
    end
    local ok, obj = pcall(StaticFindObject, MICRO_MISSILE_MESH_PATH)
    if (not (ok and is_valid(obj))) and allowLoad then
        local okLoad, loaded = pcall(LoadAsset, MICRO_MISSILE_MESH_PATH)
        if okLoad and is_valid(loaded) then
            obj = loaded
        else
            ok, obj = pcall(StaticFindObject, MICRO_MISSILE_MESH_PATH)
        end
    end
    if is_valid(obj) then
        retainedMicroMissile = obj
        return obj
    end
    return nil
end

local function get_swp2_deployed_mesh(allowLoad)
    if is_valid(retainedSwp2DeployedMesh) then
        return retainedSwp2DeployedMesh
    end
    local ok, obj = pcall(StaticFindObject, SWP2_DEPLOYED_MESH_PATH)
    if (not (ok and is_valid(obj))) and allowLoad then
        local okLoad, loaded = pcall(LoadAsset, SWP2_DEPLOYED_MESH_PATH)
        if okLoad and is_valid(loaded) then
            obj = loaded
        else
            ok, obj = pcall(StaticFindObject, SWP2_DEPLOYED_MESH_PATH)
        end
    end
    if is_valid(obj) then
        retainedSwp2DeployedMesh = obj
        return obj
    end
    return nil
end

local function get_swp2_stowed_mesh(allowLoad)
    if is_valid(retainedSwp2StowedMesh) then
        return retainedSwp2StowedMesh
    end
    local ok, obj = pcall(StaticFindObject, SWP2_STOWED_MESH_PATH)
    if (not (ok and is_valid(obj))) and allowLoad then
        local okLoad, loaded = pcall(LoadAsset, SWP2_STOWED_MESH_PATH)
        if okLoad and is_valid(loaded) then
            obj = loaded
        else
            ok, obj = pcall(StaticFindObject, SWP2_STOWED_MESH_PATH)
        end
    end
    if is_valid(obj) then
        retainedSwp2StowedMesh = obj
        return obj
    end
    return nil
end

local function preload_all_classes()
    local allReady = is_valid(retainedMicroMissile)
        and is_valid(retainedSwp2DeployedMesh)
        and is_valid(retainedSwp2StowedMesh)
    for key, _ in pairs(CLASS_PATHS) do
        if not is_valid(retainedClasses[key]) then
            allReady = false
            break
        end
    end
    if allReady then
        return
    end
    for key, _ in pairs(CLASS_PATHS) do
        find_class_cached(key, true)
    end
    get_micro_missile_mesh(true)
    get_swp2_deployed_mesh(true)
    get_swp2_stowed_mesh(true)
end

local function get_cdo_for_key(key, allowLoad)
    local cls = find_class_cached(key, allowLoad)
    if not is_valid(cls) then
        return nil
    end
    local ok, cdo = pcall(function()
        return cls:GetClassDefaultObject()
    end)
    if ok and is_valid(cdo) then
        return cdo
    end
    -- Fallback: lookup Default__<ClassName> by path
    local path = CLASS_PATHS[key]
    local pkg, cname = path:match("^([^%.]+)%.(.+)$")
    if pkg and cname then
        local ok2, cdo2 = pcall(StaticFindObject, pkg .. ".Default__" .. cname)
        if ok2 and is_valid(cdo2) then
            return cdo2
        end
    end
    return nil
end

--------------------------------------------------------------------------------
-- 1. Save SPW Unlock & Loadout Migration (PlaneID == 26010 only)
--------------------------------------------------------------------------------

local function read_tarray_ints(arr)
    local out = {}
    if arr == nil then
        return out
    end
    local ok = pcall(function()
        arr:ForEach(function(_, elem)
            local v = elem:get()
            if type(v) == "number" then
                table.insert(out, v)
            end
        end)
    end)
    if not ok then
        pcall(function()
            local n = #arr
            for i = 1, n do
                local v = arr[i]
                if type(v) == "number" then
                    table.insert(out, v)
                end
            end
        end)
    end
    return out
end

local function has_all_desired_spws(list)
    local seen = {}
    for _, v in ipairs(list) do
        seen[v] = true
    end
    for _, req in ipairs(DESIRED_OWNED_SPWS) do
        if not seen[req] then
            return false
        end
    end
    for _, v in ipairs(list) do
        if STALE_SU47_SPW_SET[v] then
            return false
        end
    end
    return true
end

local function normalize_spw_slots(ownerStruct, propName, label)
    local okGet, arr = pcall(function()
        return ownerStruct[propName]
    end)
    if not okGet or arr == nil then
        return false
    end
    local vals = read_tarray_ints(arr)
    if #vals == 0 then
        return false
    end
    local changed = false
    local desired = {}
    for i = 1, #vals do
        local cur = vals[i]
        if VALID_YF29_SPW_SET[cur] then
            desired[i] = cur
        elseif STALE_SU47_SPW_SET[cur] or cur == 0 then
            desired[i] = DEFAULT_EQUIP_SPWS[((i - 1) % #DEFAULT_EQUIP_SPWS) + 1]
            changed = true
        else
            desired[i] = cur
        end
    end
    if not changed then
        return false
    end
    local okWrite = pcall(function()
        for i = 1, #desired do
            arr[i] = desired[i]
        end
    end)
    if not okWrite then
        okWrite = pcall(function()
            ownerStruct[propName] = desired
        end)
    end
    if okWrite then
        log(string.format("Normalized %s SpWeaponIDs -> {%s}", label, table.concat(desired, ", ")))
        return true
    end
    return false
end

local function sync_campaign_save_game(saveObj)
    if not is_valid(saveObj) then
        return false
    end
    local okData, csd = pcall(function()
        return saveObj.CampaignSaveData
    end)
    if not okData or csd == nil then
        return false
    end

    local anyChanged = false

    -- 1A. CampaignSaveData.AircraftTypeRecords (PlaneID == 26010)
    pcall(function()
        local recs = csd.AircraftTypeRecords
        if recs == nil then
            return
        end
        recs:ForEach(function(idx, elem)
            local rec = elem:get()
            if rec ~= nil and rec.PlaneID == TARGET_PLANE_ID then
                local owned = read_tarray_ints(rec.OwnedWeapons)
                if not has_all_desired_spws(owned) then
                    local okSet = pcall(function()
                        rec.OwnedWeapons = DESIRED_OWNED_SPWS
                    end)
                    local after = read_tarray_ints(rec.OwnedWeapons)
                    if okSet and has_all_desired_spws(after) then
                        anyChanged = true
                        log(string.format(
                            "Unlocked YF-29 (PlaneID=%d) OwnedWeapons: {%s} -> {%s}",
                            TARGET_PLANE_ID,
                            table.concat(owned, ", "),
                            table.concat(after, ", ")
                        ))
                    else
                        -- Fallback: overwrite existing slots in-place if TArray resize failed
                        pcall(function()
                            local arr = rec.OwnedWeapons
                            for i = 1, math.min(#owned, #DESIRED_OWNED_SPWS) do
                                arr[i] = DESIRED_OWNED_SPWS[i]
                            end
                        end)
                        log(string.format(
                            "WARN: OwnedWeapons table resize fallback on PlaneID=%d (before={%s}, after={%s})",
                            TARGET_PLANE_ID,
                            table.concat(owned, ", "),
                            table.concat(read_tarray_ints(rec.OwnedWeapons), ", ")
                        ))
                    end
                end

                -- Normalize pilot SPW slots for PlaneID 26010
                pcall(function()
                    local pilots = rec.PilotData
                    if pilots ~= nil then
                        pilots:ForEach(function(pIdx, pElem)
                            local p = pElem:get()
                            if p ~= nil then
                                if normalize_spw_slots(p, "SpWeaponIDs", string.format("AircraftRecord[%d].PilotData[%d]", idx, pIdx)) then
                                    anyChanged = true
                                end
                            end
                        end)
                    end
                end)
            end
        end)
    end)

    -- 1B. CampaignSaveData.AircraftSets (PlaneID == 26010)
    pcall(function()
        local sets = csd.AircraftSets
        if sets == nil then
            return
        end
        sets:ForEach(function(idx, elem)
            local s = elem:get()
            if s ~= nil and s.PlaneID == TARGET_PLANE_ID then
                if normalize_spw_slots(s, "SpWeaponIDs", string.format("AircraftSets[%d]", idx)) then
                    anyChanged = true
                end
            end
        end)
    end)

    return anyChanged
end

local function sync_all_saves(force)
    local now = os.clock()
    if not force and (now - lastSaveSyncClock) < 1.0 then
        return
    end
    lastSaveSyncClock = now

    local seen = {}
    local function try_save(obj)
        if not is_valid(obj) then
            return
        end
        local key = get_full_name(obj)
        if key == "" or seen[key] then
            return
        end
        seen[key] = true
        sync_campaign_save_game(obj)
    end

    local ok1, saves = pcall(FindAllOf, "LiveCampaignSaveGame")
    if ok1 and type(saves) == "table" then
        for _, s in ipairs(saves) do
            try_save(s)
        end
    end

    local ok2, mgrs = pcall(FindAllOf, "LiveSaveDataManager")
    if ok2 and type(mgrs) == "table" then
        for _, m in ipairs(mgrs) do
            try_save(safe_get(m, "CampaignSaveGame"))
        end
    end
end

--------------------------------------------------------------------------------
-- 2. PlayerWeaponActivator Binding (BP_PlayerPlane_PP0026_su47_C only)
--------------------------------------------------------------------------------

local function bind_weapon_activator(activator, sourceLabel, allowLoad)
    if not is_valid(activator) then
        return false
    end

    local clsMap = {}
    for _, spec in ipairs(SPW_SLOT_SPEC) do
        local cls = find_class_cached(spec.key, allowLoad)
        if not is_valid(cls) then
            return false
        end
        clsMap[spec.index] = cls
    end

    local ok, changed = pcall(function()
        local configs = activator.SpecialWeaponConfigs
        if configs == nil then
            return false
        end
        local modified = false
        for _, spec in ipairs(SPW_SLOT_SPEC) do
            local entry = configs[spec.index]
            if entry ~= nil then
                local curCls = entry.WeaponClass
                if (not is_valid(curCls)) or get_full_name(curCls) ~= get_full_name(clsMap[spec.index]) then
                    entry.WeaponClass = clsMap[spec.index]
                    modified = true
                end
                if entry.SpWeaponID ~= spec.wid then
                    entry.SpWeaponID = spec.wid
                    modified = true
                end
            end
        end
        return modified
    end)

    if ok and changed then
        log(string.format("Bound SpecialWeaponConfigs[1..3] -> 6AAM / EMLB / IEWS on %s", sourceLabel))
    end
    return ok
end

local function bind_su47_archetype(allowLoad)
    local cdo = get_cdo_for_key("su47", allowLoad)
    if not is_valid(cdo) then
        return false
    end
    local act = safe_get(cdo, "PlayerWeaponActivator")
    if not is_valid(act) then
        local ok, found = pcall(
            StaticFindObject,
            "/Game/Blueprints/Vehicle/Player/Plane/PP0026_su47/BP_PlayerPlane_PP0026_su47.Default__BP_PlayerPlane_PP0026_su47_C:PlayerWeaponActivator"
        )
        if ok and is_valid(found) then
            act = found
        end
    end
    if is_valid(act) and bind_weapon_activator(act, "Su-47 CDO Archetype", allowLoad) then
        archetypeBound = true
        return true
    end
    return false
end

--------------------------------------------------------------------------------
-- 3. Scoped YF-29 Weapon Performance Tuning (Snapshot & Restore)
--------------------------------------------------------------------------------

local function snapshot_cdo(snapKey, cdo, props)
    if vanillaSnapshots[snapKey] ~= nil then
        return
    end
    local snap = {}
    for propName, _ in pairs(props) do
        local v = safe_get(cdo, propName)
        if v ~= nil then
            snap[propName] = v
        end
    end
    vanillaSnapshots[snapKey] = snap
end

local function apply_props(obj, props)
    if not is_valid(obj) then
        return 0
    end
    local count = 0
    for propName, val in pairs(props) do
        if safe_set(obj, propName, val) then
            count = count + 1
        end
    end
    return count
end

local function get_sm_comp_class()
    if is_valid(retainedSmCompClass) then
        return retainedSmCompClass
    end
    local ok, cls = pcall(StaticFindObject, "/Script/Engine.StaticMeshComponent")
    if ok and is_valid(cls) then
        retainedSmCompClass = cls
        return cls
    end
    return nil
end

local function swap_missile_actor_to_micro(weaponObj, allowLoad)
    if not is_valid(weaponObj) then
        return false
    end
    local microMesh = get_micro_missile_mesh(allowLoad)
    local smClass = get_sm_comp_class()
    if not is_valid(microMesh) or not is_valid(smClass) then
        return false
    end
    local swapped = 0
    pcall(function()
        local comps = weaponObj:K2_GetComponentsByClass(smClass)
        if comps == nil then
            return
        end
        comps:ForEach(function(_, elem)
            local c = elem:get()
            if is_valid(c) then
                local ok = pcall(function()
                    c:SetStaticMesh(microMesh)
                end)
                if not ok then
                    ok = safe_set(c, "StaticMesh", microMesh)
                end
                if ok then
                    swapped = swapped + 1
                end
            end
        end)
    end)
    if swapped > 0 and microSwapLogCount < 6 then
        microSwapLogCount = microSwapLogCount + 1
        log(string.format("Swapped %d StaticMeshComponent(s) -> SM_YF29_MicroMissile on %s", swapped, get_full_name(weaponObj)))
    end
    return swapped > 0
end

local function swap_all_existing_yf29_missiles()
    if not yf29Active then
        return
    end
    local ok, list = pcall(FindAllOf, "LiveWeaponBase")
    if not (ok and type(list) == "table") then
        return
    end
    local count = 0
    for _, w in ipairs(list) do
        if is_valid(w) then
            local fname = get_full_name(w)
            if fname:find("BP_plwp_", 1, true) and not fname:find("Default__", 1, true) then
                local wid = safe_get(w, "WeaponID")
                if MISSILE_SWAP_WIDS[wid] or fname:find("msl", 1, true) or fname:find("6aam", 1, true) or fname:find("8agm", 1, true) then
                    if swap_missile_actor_to_micro(w, true) then
                        count = count + 1
                    end
                end
            end
        end
    end
    if count > 0 then
        log(string.format("Converted %d pre-mounted YF-29 missile actor(s) to SM_YF29_MicroMissile.", count))
    end
end

local function apply_swp2_visual_state(plane, swp2, wantDeployed, relZ, pitchDeg, yawDeg)
    if not is_valid(swp2) then
        return
    end
    -- 3-piece native static mesh assembly (zero LoadAsset / SetStaticMesh dependency!):
    --   RefuelOffMesh (SM_PP0026_su47_RefuelOff): Canon STOWED dorsal twin cannon pods (visible when not EMLB)
    --   RefuelOnMesh  (SM_PP0026_su47_RefuelOn):  Non-rotating vertical support boom se2 (rises straight vertically)
    --   SWP2          (SM_PP0026_su47_SWP2):      Gimbal-centered rotating twin cannon turret head (tracks locked target!)
    local stowedComp = safe_get(plane, "RefuelOffMesh")
    local boomComp = safe_get(plane, "RefuelOnMesh")
    local pDeg = pitchDeg or 0.0
    local yDeg = yawDeg or 0.0
    if wantDeployed then
        swp2StowedApplied = false
        REUSE_LOC_BOOM.Z = relZ
        REUSE_LOC_SWP2.X = SWP2_GIMBAL_PIVOT.x
        REUSE_LOC_SWP2.Y = SWP2_GIMBAL_PIVOT.y
        REUSE_LOC_SWP2.Z = SWP2_GIMBAL_PIVOT.z + relZ
        REUSE_ROT_SWP2.Pitch = pDeg
        REUSE_ROT_SWP2.Yaw = yDeg
        REUSE_ROT_SWP2.Roll = 0.0

        if is_valid(stowedComp) then
            pcall(function()
                stowedComp:SetHiddenInGame(true, true)
                stowedComp:SetVisibility(false, true)
            end)
        end
        if is_valid(boomComp) then
            pcall(function()
                boomComp:SetHiddenInGame(false, true)
                boomComp:SetVisibility(true, true)
                boomComp:K2_SetRelativeLocation(REUSE_LOC_BOOM, false, {}, true)
            end)
        end
        pcall(function()
            swp2:SetHiddenInGame(false, true)
            swp2:SetVisibility(true, true)
            swp2:K2_SetRelativeLocation(REUSE_LOC_SWP2, false, {}, true)
            swp2:K2_SetRelativeRotation(REUSE_ROT_SWP2, false, {}, true)
        end)
        -- Mirror gimbal pivot & (Pitch, Yaw) onto hidden SWP4 & SWP6 ONLY during active EMLB flight!
        -- Never move SkeletalMeshComponents during map load or stowed state.
        swp2RigsMoved = true
        for _, rigName in ipairs({ "SWP4", "SWP6" }) do
            local rig = safe_get(plane, rigName)
            if is_valid(rig) then
                pcall(function()
                    rig:K2_SetRelativeLocation(REUSE_LOC_SWP2, false, {}, true)
                    rig:K2_SetRelativeRotation(REUSE_ROT_SWP2, false, {}, true)
                end)
            end
        end
    else
        if swp2StowedApplied then
            return
        end
        swp2StowedApplied = true
        REUSE_LOC_BOOM.Z = SWP2_STOW_Z
        REUSE_LOC_SWP2.X = SWP2_GIMBAL_PIVOT.x
        REUSE_LOC_SWP2.Y = SWP2_GIMBAL_PIVOT.y
        REUSE_LOC_SWP2.Z = SWP2_GIMBAL_PIVOT.z + SWP2_STOW_Z

        if is_valid(stowedComp) then
            pcall(function()
                stowedComp:SetHiddenInGame(false, true)
                stowedComp:SetVisibility(true, true)
            end)
        end
        if is_valid(boomComp) then
            pcall(function()
                boomComp:SetHiddenInGame(true, true)
                boomComp:SetVisibility(false, true)
                boomComp:K2_SetRelativeLocation(REUSE_LOC_BOOM, false, {}, true)
            end)
        end
        pcall(function()
            swp2:SetHiddenInGame(true, true)
            swp2:SetVisibility(false, true)
            swp2:K2_SetRelativeLocation(REUSE_LOC_SWP2, false, {}, true)
            swp2:K2_SetRelativeRotation(REUSE_ROT_ZERO, false, {}, true)
        end)
        -- Only reset SWP4 & SWP6 if we previously moved them for EMLB (never touch them during initial load!)
        if swp2RigsMoved then
            swp2RigsMoved = false
            for _, rigName in ipairs({ "SWP4", "SWP6" }) do
                local rig = safe_get(plane, rigName)
                if is_valid(rig) then
                    pcall(function()
                        rig:K2_SetRelativeLocation(REUSE_LOC_ZERO, false, {}, true)
                        rig:K2_SetRelativeRotation(REUSE_ROT_ZERO, false, {}, true)
                    end)
                end
            end
        end
    end
end

local function hide_yf29_prelaunch_mounts(plane)
    if not is_valid(plane) then
        return
    end
    -- Hide unused Su-47 pylons & GearOff (RefuelOffMesh = stowed pods, RefuelOnMesh = boom, SWP2 = turret head)
    local hideNames = { "SWP1", "SWP3", "SWP4", "SWP5", "SWP6", "LandingGearOffMesh" }
    for _, cname in ipairs(hideNames) do
        local comp = safe_get(plane, cname)
        if is_valid(comp) then
            pcall(function()
                comp:SetHiddenInGame(true, true)
                comp:SetVisibility(false, true)
            end)
        end
    end
    -- Default to canon STOWED Fighter-mode pose (RefuelOffMesh visible flush on spine, boom & turret hidden)
    local swp2 = safe_get(plane, "SWP2")
    if is_valid(swp2) then
        swp2DeployAlpha = 0.0
        swp2LastSelected = false
        swp2CurrentPose = nil
        swp2StowedApplied = false
        swp2RigsMoved = false
        swp2CurYaw = 0.0
        swp2CurPitch = 0.0
        emlbAimValid = false
        emlbAimTarget = nil
        apply_swp2_visual_state(plane, swp2, false, 0.0, 0.0, 0.0)
    end
end

local function is_weapon_obj_emlb(w)
    if not is_valid(w) then
        return false
    end
    local wid = safe_get(w, "WeaponID")
    if wid == WID_EMLB then
        return true
    end
    local fn = get_full_name(w)
    return (fn:find("eml", 1, true) ~= nil) or (fn:find("EML", 1, true) ~= nil)
end

local function to_lua_str(raw)
    if raw == nil then
        return ""
    end
    if type(raw) == "string" then
        return raw
    end
    local okStr, conv = pcall(function()
        return raw:ToString()
    end)
    if okStr and type(conv) == "string" then
        return conv
    end
    return tostring(raw)
end

local function get_weapon_name_slot(act, slot)
    if not is_valid(act) then
        return ""
    end
    local ok, raw = pcall(function()
        return act:GetWeaponNameString(slot)
    end)
    if ok and raw ~= nil then
        return to_lua_str(raw)
    end
    return ""
end

local function is_umg_cursor_visible(w)
    if not is_valid(w) then
        return false, -1, 0.0, ""
    end
    local vis = -1
    local op = 1.0
    local txt = ""
    local hasTextFn = false
    pcall(function()
        vis = w:GetVisibility()
    end)
    pcall(function()
        op = w:GetRenderOpacity()
    end)
    pcall(function()
        local raw = w:GetText()
        if raw ~= nil then
            hasTextFn = true
            txt = to_lua_str(raw)
        end
    end)
    -- ESlateVisibility: 0=Visible, 1=Collapsed, 2=Hidden, 3=HitTestInvisible, 4=SelfHitTestInvisible
    local shown = (vis == 0 or vis == 3 or vis == 4) and (op > 0.1)
    if shown and hasTextFn then
        -- If AC8 hides a TextBlock cursor by clearing its text to "" / whitespace, require non-empty trimmed text
        if txt:gsub("%s+", "") == "" then
            shown = false
        end
    end
    return shown, vis, op, txt
end

local function is_live_runtime_widget(w)
    if not is_valid(w) then
        return false
    end
    local fn = get_full_name(w)
    if fn == "" or fn:find("Default__", 1, true) then
        return false
    end
    -- Exact proven AC8 runtime check (matches ReloadGauge): live UMG widgets live under /Engine/Transient or PersistentLevel
    return (fn:find("/Engine/Transient", 1, true) ~= nil) or (fn:find("PersistentLevel", 1, true) ~= nil)
end

local function ensure_hud_cursor_widgets()
    if is_live_runtime_widget(cachedSel1) or is_live_runtime_widget(cachedSel2) then
        return true
    end
    cachedSel0, cachedSel1, cachedSel2 = nil, nil, nil
    cachedPlayerStateWidget = nil
    local now = os.clock()
    if now < nextHudSearchClock then
        return false
    end
    nextHudSearchClock = now + 1.5

    -- Direct one-time TextBlock lookup (UWidgetTree::FindWidget is not a UFunction in UE5.4 AC8;
    -- scanning FindAllOf("TextBlock") once per map for live WBP_PlayerStateWidget cursors is 100% reliable!).
    local s0, s1, s2 = nil, nil, nil
    local ok, list = pcall(FindAllOf, "TextBlock")
    if ok and type(list) == "table" then
        for _, tb in ipairs(list) do
            if is_live_runtime_widget(tb) then
                local fn = get_full_name(tb)
                if fn:find("PlayerState", 1, true) or fn:find("WeaponSel", 1, true) then
                    local leaf = fn:match("([^:%.]+)$") or ""
                    if leaf == "NormalWeaponSel" then
                        s0 = tb
                    elseif leaf == "SpecialWeaponSel" then
                        s1 = tb
                    elseif leaf == "SpecialWeaponSel2" then
                        s2 = tb
                    end
                end
            end
        end
    end

    if is_valid(s1) or is_valid(s2) then
        cachedSel0, cachedSel1, cachedSel2 = s0, s1, s2
        cachedPlayerStateWidget = s1 or s2
        return true
    end
    return false
end

local function is_emlb_selected_on_plane(plane)
    -- Never deploy dorsal turret in Hangar
    local pName = get_full_name(plane)
    if pName:find("Hangar", 1, true) ~= nil then
        return false
    end

    local act = safe_get(plane, "PlayerWeaponActivator")
    if not is_valid(act) then
        return false
    end

    if not ensure_hud_cursor_widgets() then
        return false
    end

    -- Exact Flight HUD selection cursors from ps.WidgetTree:
    --   NormalWeaponSel   -> ">" cursor on MSL  (Activator slot 1)
    --   SpecialWeaponSel  -> ">" cursor on SPW1 (Activator slot 2)
    --   SpecialWeaponSel2 -> ">" cursor on SPW2 (Activator slot 3)
    local vis0, v0, o0, t0 = is_umg_cursor_visible(cachedSel0)
    local vis1, v1, o1, t1 = is_umg_cursor_visible(cachedSel1)
    local vis2, v2, o2, t2 = is_umg_cursor_visible(cachedSel2)

    local sp1Name = get_weapon_name_slot(act, 2):upper()
    local sp2Name = get_weapon_name_slot(act, 3):upper()

    if not swp2HudLogDone then
        swp2HudLogDone = true
        log(string.format(
            "HUD Weapon Cursor Ready (%s): MSL(vis=%s,v=%d,op=%.2f,t='%s') SPW1='%s'(vis=%s,v=%d,op=%.2f,t='%s') SPW2='%s'(vis=%s,v=%d,op=%.2f,t='%s')",
            get_full_name(cachedPlayerStateWidget), tostring(vis0), v0, o0, t0, sp1Name, tostring(vis1), v1, o1, t1, sp2Name, tostring(vis2), v2, o2, t2
        ))
    end

    if vis1 and sp1Name:find("EML", 1, true) ~= nil then
        return true
    end
    if vis2 and sp2Name:find("EML", 1, true) ~= nil then
        return true
    end
    return false
end

local function compute_emlb_muzzle_world(plane, barrelSpec)
    -- Always compute the DEPLOYED dorsal twin barrel world position relative to the aircraft
    -- (never use SWP2:GetSocketLocation while SWP2 may still be mid-rise from SWP2_STOW_Z!).
    local okTf, loc, fwd, rgt, up = pcall(function()
        return plane:K2_GetActorLocation(), plane:GetActorForwardVector(), plane:GetActorRightVector(), plane:GetActorUpVector()
    end)
    if okTf and loc and fwd and rgt and up then
        return {
            X = loc.X + fwd.X * barrelSpec.x + rgt.X * barrelSpec.y + up.X * barrelSpec.z,
            Y = loc.Y + fwd.Y * barrelSpec.x + rgt.Y * barrelSpec.y + up.Y * barrelSpec.z,
            Z = loc.Z + fwd.Z * barrelSpec.x + rgt.Z * barrelSpec.y + up.Z * barrelSpec.z,
        }
    end
    return nil
end

local atan2 = math.atan2 or math.atan

local function normalize_angle_deg(a)
    while a > 180.0 do
        a = a - 360.0
    end
    while a < -180.0 do
        a = a + 360.0
    end
    return a
end

local function approach_angle_deg(cur, target, maxStep)
    local diff = normalize_angle_deg(target - cur)
    if math.abs(diff) <= maxStep then
        return normalize_angle_deg(target)
    end
    if diff > 0.0 then
        return normalize_angle_deg(cur + maxStep)
    end
    return normalize_angle_deg(cur - maxStep)
end

local function get_active_locked_target(plane)
    local tsc = safe_get(plane, "TargetSelectionComponent")
    if not is_valid(tsc) then
        return nil
    end
    local candidates = {
        safe_get(tsc, "SelectedTarget"),
        safe_get(tsc, "SelectedEmlTarget"),
        safe_get(tsc, "CurrentSelectionAssistLockTarget"),
    }
    for _, tgt in ipairs(candidates) do
        if is_valid(tgt) and tgt ~= plane then
            local activated = safe_get(tgt, "bIsActivated")
            local hp = safe_get(tgt, "HealthInternal")
            if activated ~= false and (type(hp) ~= "number" or hp > 0) then
                return tgt
            end
        end
    end
    return nil
end

local function compute_turret_aim_solution(plane, tgt)
    if not (is_valid(plane) and is_valid(tgt)) then
        return false, 0.0, 0.0, nil, nil, nil
    end
    local okTf, pLoc, fwd, rgt, up, tLoc = pcall(function()
        return plane:K2_GetActorLocation(),
               plane:GetActorForwardVector(),
               plane:GetActorRightVector(),
               plane:GetActorUpVector(),
               tgt:K2_GetActorLocation()
    end)
    if not (okTf and pLoc and fwd and rgt and up and tLoc) then
        return false, 0.0, 0.0, nil, nil, nil
    end

    -- Turret swivel gimbal world position
    local gx = pLoc.X + fwd.X * SWP2_GIMBAL_PIVOT.x + up.X * SWP2_GIMBAL_PIVOT.z
    local gy = pLoc.Y + fwd.Y * SWP2_GIMBAL_PIVOT.x + up.Y * SWP2_GIMBAL_PIVOT.z
    local gz = pLoc.Z + fwd.Z * SWP2_GIMBAL_PIVOT.x + up.Z * SWP2_GIMBAL_PIVOT.z

    local dx0, dy0, dz0 = tLoc.X - gx, tLoc.Y - gy, tLoc.Z - gz
    local dist0 = math.sqrt(dx0 * dx0 + dy0 * dy0 + dz0 * dz0)
    if dist0 < 2000.0 or dist0 > SWP2_TRACK_MAX_RANGE then
        return false, 0.0, 0.0, nil, nil, nil
    end

    -- Lead prediction for moving targets at 40,000 km/h EMLB speed
    local vx, vy, vz = 0.0, 0.0, 0.0
    local okVel, tVel = pcall(function()
        return tgt:GetVelocity()
    end)
    if okVel and tVel then
        vx, vy, vz = tVel.X or 0.0, tVel.Y or 0.0, tVel.Z or 0.0
    end
    local tof = math.min(dist0 / EMLB_BEAM_SPEED, 1.0)
    local leadPos = {
        X = tLoc.X + vx * tof,
        Y = tLoc.Y + vy * tof,
        Z = tLoc.Z + vz * tof,
    }

    local ax, ay, az = leadPos.X - gx, leadPos.Y - gy, leadPos.Z - gz
    local dist = math.sqrt(ax * ax + ay * ay + az * az)
    if dist < 100.0 then
        return false, 0.0, 0.0, nil, nil, nil
    end
    local invD = 1.0 / dist
    local dirW = { X = ax * invD, Y = ay * invD, Z = az * invD }

    -- Transform world aim direction into aircraft local axes (UE5: +X fwd, +Y right, +Z up)
    local lx = dirW.X * fwd.X + dirW.Y * fwd.Y + dirW.Z * fwd.Z
    local ly = dirW.X * rgt.X + dirW.Y * rgt.Y + dirW.Z * rgt.Z
    local lz = dirW.X * up.X  + dirW.Y * up.Y  + dirW.Z * up.Z
    local horizLocal = math.sqrt(lx * lx + ly * ly)
    local localYaw = math.deg(atan2(ly, lx))
    local localPitch = math.deg(atan2(lz, horizLocal))

    -- Reject targets far below the ventral fuselage (cannot shoot through our own belly)
    if localPitch < -25.0 then
        return false, 0.0, 0.0, nil, nil, nil
    end
    local clampedPitch = math.max(SWP2_PITCH_MIN_DEG, math.min(SWP2_PITCH_MAX_DEG, localPitch))

    local horizW = math.sqrt(dirW.X * dirW.X + dirW.Y * dirW.Y)
    local worldRot = {
        Pitch = math.deg(atan2(dirW.Z, horizW)),
        Yaw   = math.deg(atan2(dirW.Y, dirW.X)),
        Roll  = 0.0,
    }
    return true, clampedPitch, localYaw, dirW, worldRot, leadPos
end

local function tick_swp2_deploy_animation()
    if mapTransitionPaused or not yf29Active then
        return
    end
    local now = os.clock()
    local planeOk = is_valid(cachedYf29Plane)
    if planeOk then
        local isCtrl = false
        pcall(function()
            isCtrl = (cachedYf29Plane:IsPlayerControlled() == true)
        end)
        if not isCtrl and now >= nextPlaneSearchClock then
            nextPlaneSearchClock = now + 2.0
            local better = find_live_yf29_plane()
            if is_valid(better) then
                cachedYf29Plane = better
            end
        end
    else
        if now < nextPlaneSearchClock then
            return
        end
        nextPlaneSearchClock = now + 2.0
        cachedYf29Plane = find_live_yf29_plane()
        if not is_valid(cachedYf29Plane) then
            return
        end
    end
    local plane = cachedYf29Plane
    -- Only drive turret & SWP4/SWP6 on the live player-controlled aircraft (never on loading/cutscene actors!)
    local isPlayerCtrl = false
    pcall(function()
        isPlayerCtrl = (plane:IsPlayerControlled() == true)
    end)
    if not isPlayerCtrl then
        return
    end
    local swp2 = safe_get(plane, "SWP2")
    if not is_valid(swp2) then
        return
    end

    local dt = now - swp2LastTickClock
    if dt <= 0.0 or dt > 0.25 then
        dt = 0.05
    end
    swp2LastTickClock = now

    local selected = is_emlb_selected_on_plane(plane)
    if selected ~= swp2LastSelected then
        swp2LastSelected = selected
        log(string.format("Dorsal Twin Quantum Cannon -> %s", selected and "DEPLOYING (EMLB auto-track active)" or "STOWING"))
    end

    local targetAlpha = selected and 1.0 or 0.0
    local step = dt / SWP2_DEPLOY_DURATION
    if swp2DeployAlpha < targetAlpha then
        swp2DeployAlpha = math.min(targetAlpha, swp2DeployAlpha + step)
    elseif swp2DeployAlpha > targetAlpha then
        swp2DeployAlpha = math.max(targetAlpha, swp2DeployAlpha - step)
    end

    -- Compute real-time 360-deg turret tracking solution onto currently selected/locked target
    local wantPitch, wantYaw = 0.0, 0.0
    emlbAimValid = false
    emlbAimTarget = nil
    emlbAimWorldDir = nil
    emlbAimWorldRot = nil
    emlbAimLeadPos = nil

    if selected and swp2DeployAlpha > 0.45 then
        local tgt = get_active_locked_target(plane)
        if is_valid(tgt) then
            local okAim, pDeg, yDeg, dirW, rotW, leadPos = compute_turret_aim_solution(plane, tgt)
            if okAim then
                wantPitch = pDeg
                wantYaw = yDeg
                emlbAimValid = true
                emlbAimTarget = tgt
                emlbAimWorldDir = dirW
                emlbAimWorldRot = rotW
                emlbAimLeadPos = leadPos
            end
        end
    end

    local maxSlew = SWP2_SLEW_SPEED_DEG * dt
    swp2CurYaw = approach_angle_deg(swp2CurYaw, wantYaw, maxSlew)
    swp2CurPitch = approach_angle_deg(swp2CurPitch, wantPitch, maxSlew)

    -- Enforce 3-piece native mesh visibility, lift & gimbal rotation every tick
    if swp2DeployAlpha > 0.01 then
        local t = swp2DeployAlpha
        local ease = t * t * (3.0 - 2.0 * t)
        local relZ = SWP2_STOW_Z * (1.0 - ease)
        apply_swp2_visual_state(plane, swp2, true, relZ, swp2CurPitch, swp2CurYaw)
    else
        swp2CurYaw = 0.0
        swp2CurPitch = 0.0
        apply_swp2_visual_state(plane, swp2, false, 0.0, 0.0, 0.0)
    end
end

-- Single persistent function reused every tick with in-flight backpressure guard:
-- NEVER queues multiple ExecuteInGameThread calls during loading-screen hitches (prevents UE4SS Lua stack corruption!).
local function safe_swp2_tick()
    swp2TickQueued = false
    if mapTransitionPaused or not yf29Active then
        return
    end
    pcall(tick_swp2_deploy_animation)
end

local function ensure_swp2_anim_loop()
    if swp2LoopStarted then
        return
    end
    swp2LoopStarted = true
    swp2LastTickClock = os.clock()
    LoopAsync(50, function()
        if (not mapTransitionPaused) and yf29Active and (not swp2TickQueued) then
            swp2TickQueued = true
            ExecuteInGameThread(safe_swp2_tick)
        end
        return false
    end)
end

-- Map transition protection: pause LoopAsync & drop cached UObject pointers before world teardown!
pcall(RegisterLoadMapPreHook, function()
    mapTransitionPaused = true
    swp2TickQueued = false
    cachedYf29Plane = nil
    cachedPlayerStateWidget = nil
    cachedSel0, cachedSel1, cachedSel2 = nil, nil, nil
    swp2CurrentPose = nil
    swp2StowedApplied = false
    swp2RigsMoved = false
    swp2CurYaw = 0.0
    swp2CurPitch = 0.0
    emlbAimValid = false
    emlbAimTarget = nil
    swp2HudLogDone = false
end)
pcall(RegisterLoadMapPostHook, function()
    cachedYf29Plane = nil
    cachedPlayerStateWidget = nil
    cachedSel0, cachedSel1, cachedSel2 = nil, nil, nil
    swp2CurrentPose = nil
    swp2StowedApplied = false
    swp2RigsMoved = false
    swp2TickQueued = false
    swp2CurYaw = 0.0
    swp2CurPitch = 0.0
    emlbAimValid = false
    emlbAimTarget = nil
    nextPlaneSearchClock = os.clock() + 2.5
    nextHudSearchClock = os.clock() + 2.5
    mapTransitionPaused = false
end)

local function sync_6aam_air_ground_collision_cdo(allowLoad)
    -- Ensure 6AAM CDOs include all Air + Ground + Anti-Ship collision query channels from MSL & 8AGM
    local mslCdo = get_cdo_for_key("mslBase", allowLoad) or get_cdo_for_key("msl", allowLoad)
    local agmCdo = get_cdo_for_key("agmRef", allowLoad)
    local mslTypes = is_valid(mslCdo) and read_tarray_ints(safe_get(mslCdo, "ObjectTypes")) or {}
    local agmTypes = is_valid(agmCdo) and read_tarray_ints(safe_get(agmCdo, "ObjectTypes")) or {}
    if #mslTypes == 0 and #agmTypes == 0 then
        return
    end
    for _, key in ipairs({ "sp1", "sp1Base" }) do
        local cdo = get_cdo_for_key(key, allowLoad)
        if is_valid(cdo) then
            local curTypes = read_tarray_ints(safe_get(cdo, "ObjectTypes"))
            if vanillaObjectTypes[key] == nil and #curTypes > 0 then
                vanillaObjectTypes[key] = curTypes
            end
            local merged = {}
            local seen = {}
            for _, list in ipairs({ curTypes, mslTypes, agmTypes }) do
                for _, v in ipairs(list) do
                    if not seen[v] then
                        seen[v] = true
                        table.insert(merged, v)
                    end
                end
            end
            if #merged > #curTypes then
                pcall(function()
                    cdo.ObjectTypes = merged
                end)
            end
        end
    end
end

local function restore_6aam_collision_cdo()
    for key, origTypes in pairs(vanillaObjectTypes) do
        local cdo = get_cdo_for_key(key, false)
        if is_valid(cdo) and type(origTypes) == "table" and #origTypes > 0 then
            pcall(function()
                cdo.ObjectTypes = origTypes
            end)
        end
    end
end

local function enable_yf29_weapon_profiles(allowLoad, force)
    local now = os.clock()
    if not force and (now - lastProfileApplyClock) < 0.8 then
        return
    end
    lastProfileApplyClock = now

    local appliedTypes = 0
    for _, spec in pairs(YF29_WEAPON_PROFILES) do
        local cdo = get_cdo_for_key(spec.classKey, allowLoad)
        if is_valid(cdo) then
            snapshot_cdo(spec.classKey, cdo, spec.props)
            if apply_props(cdo, spec.props) > 0 then
                appliedTypes = appliedTypes + 1
            end
        end
        if spec.extraClassKeys then
            for _, extraKey in ipairs(spec.extraClassKeys) do
                local extraCdo = get_cdo_for_key(extraKey, allowLoad)
                if is_valid(extraCdo) then
                    snapshot_cdo(extraKey, extraCdo, spec.props)
                    apply_props(extraCdo, spec.props)
                end
            end
        end
    end

    sync_6aam_air_ground_collision_cdo(allowLoad)

    if allowLoad then
        get_micro_missile_mesh(true)
    end
    if appliedTypes >= 5 then
        lastProfileApplyClock = now
    else
        lastProfileApplyClock = 0.0
    end
    log(string.format("Applied YF-29 weapon profiles to %d/5 weapon CDOs (SPW1=12-lock Air+Ground Swarm).", appliedTypes))
end

local function restore_vanilla_weapon_profiles()
    local restoredTypes = 0
    for snapKey, snap in pairs(vanillaSnapshots) do
        local cdo = get_cdo_for_key(snapKey, false)
        if is_valid(cdo) then
            if apply_props(cdo, snap) > 0 then
                restoredTypes = restoredTypes + 1
            end
        end
    end
    restore_6aam_collision_cdo()
    lastProfileApplyClock = 0.0
    microSwapLogCount = 0
    sixAamSalvoIndex = 0
    if restoredTypes > 0 then
        log(string.format("Restored vanilla weapon CDOs for %d class(es) (non-YF29 aircraft active).", restoredTypes))
    end
end

local function patch_new_weapon_sync(weaponObj)
    if not yf29Active or not is_valid(weaponObj) then
        return
    end
    -- Only patch player weapon blueprints (never AI weapons or CDOs)
    local fname = get_full_name(weaponObj)
    if (not fname:find("BP_plwp_", 1, true)) or fname:find("Default__", 1, true) then
        return
    end
    -- Skip high-frequency gun bullets
    if fname:find("gun", 1, true) then
        return
    end
    local wid = safe_get(weaponObj, "WeaponID")
    local isSixAam = (wid == WID_6AAM) or (fname:find("6aam", 1, true) ~= nil)
    local spec = wid and YF29_WEAPON_PROFILES[wid] or (isSixAam and YF29_WEAPON_PROFILES[WID_6AAM] or nil)
    if spec then
        apply_props(weaponObj, spec.props)
    end
    -- Cascading Itano Circus ripple wave: stagger radial bloom & booster ignition across 12 missiles in a salvo
    if isSixAam then
        local now = os.clock()
        if (now - lastSixAamSpawnClock) > 0.22 then
            sixAamSalvoIndex = 0
        end
        lastSixAamSpawnClock = now
        sixAamSalvoIndex = (sixAamSalvoIndex % 12) + 1
        local waveStep = sixAamSalvoIndex - 1
        safe_set(weaponObj, "HomingDelayFromStart", 0.14 + (waveStep * 0.018))
        safe_set(weaponObj, "AccelerationDelayFromStart", 0.04 + (waveStep * 0.012))
    end
    -- Auto-aim EMLB shot directly from the rotated dorsal twin cannon barrel tips toward the locked target's
    -- lead-predicted intercept point (pairs with native AC8 SelectionAssist/FCS for true 360-deg dorsal off-boresight sniping!).
    local isEmlb = (wid == WID_EMLB) or (fname:find("eml", 1, true) ~= nil) or (fname:find("EML", 1, true) ~= nil)
    if isEmlb then
        emlbBarrelIndex = (emlbBarrelIndex % 2) + 1
        local barrel = EMLB_MUZZLE_LOCAL[emlbBarrelIndex]
        if emlbAimValid and is_valid(emlbAimTarget) then
            safe_set(weaponObj, "TargetToHome", emlbAimTarget)
            safe_set(weaponObj, "cachedTarget", emlbAimTarget)
        end
        ExecuteInGameThread(function()
            if not (yf29Active and is_valid(weaponObj)) then
                return
            end
            local plane = is_valid(cachedYf29Plane) and cachedYf29Plane or find_live_yf29_plane()
            if not is_valid(plane) then
                return
            end
            local tgt = get_active_locked_target(plane)
            local okAim, pDeg, yDeg, dirW, rotW, leadPos = compute_turret_aim_solution(plane, tgt)
            if not (okAim and dirW and rotW and leadPos) then
                return
            end
            -- Compute exact rotated barrel tip world position from SWP2 socket (falls back to gimbal + barrel offset)
            local swp2 = safe_get(plane, "SWP2")
            local muzzle = nil
            if is_valid(swp2) then
                local okSock, sLoc = pcall(function()
                    return swp2:GetSocketLocation(FName(barrel.sock))
                end)
                if okSock and sLoc then
                    muzzle = { X = sLoc.X, Y = sLoc.Y, Z = sLoc.Z }
                end
            end
            if muzzle == nil then
                muzzle = compute_emlb_muzzle_world(plane, {
                    x = SWP2_GIMBAL_PIVOT.x + barrel.x,
                    y = SWP2_GIMBAL_PIVOT.y + barrel.y,
                    z = SWP2_GIMBAL_PIVOT.z + barrel.z,
                })
            end
            if muzzle == nil then
                return
            end

            -- Recompute exact vector from actual barrel muzzle to leadPos so parallax is 0.0 cm!
            local mdx, mdy, mdz = leadPos.X - muzzle.X, leadPos.Y - muzzle.Y, leadPos.Z - muzzle.Z
            local mdist = math.sqrt(mdx * mdx + mdy * mdy + mdz * mdz)
            if mdist < 100.0 then
                return
            end
            local invM = 1.0 / mdist
            local fx, fy, fz = mdx * invM, mdy * invM, mdz * invM
            local mHoriz = math.sqrt(fx * fx + fy * fy)
            local mRot = {
                Pitch = math.deg(atan2(fz, mHoriz)),
                Yaw   = math.deg(atan2(fy, fx)),
                Roll  = 0.0,
            }

            -- Check if AC8 native Frame-0 socket spawn already aimed within 1.5 deg!
            local alreadyAligned = false
            local angleErrDeg = -1.0
            local okFwd, wFwd = pcall(function()
                return weaponObj:GetActorForwardVector()
            end)
            if okFwd and wFwd then
                local dot = math.max(-1.0, math.min(1.0, (wFwd.X * fx) + (wFwd.Y * fy) + (wFwd.Z * fz)))
                angleErrDeg = math.deg(math.acos(dot))
                if angleErrDeg <= 1.5 then
                    alreadyAligned = true
                end
            end

            if not alreadyAligned then
                pcall(function()
                    weaponObj:K2_SetActorLocationAndRotation(muzzle, mRot, false, {}, true)
                end)
                local mov = safe_get(weaponObj, "WeaponMovement")
                if is_valid(mov) then
                    -- Use both BlueprintCallable SetVelocityInLocalSpace AND direct Velocity write for max compatibility
                    pcall(function()
                        mov:SetVelocityInLocalSpace({ X = EMLB_BEAM_SPEED, Y = 0.0, Z = 0.0 })
                    end)
                    safe_set(mov, "Velocity", {
                        X = fx * EMLB_BEAM_SPEED,
                        Y = fy * EMLB_BEAM_SPEED,
                        Z = fz * EMLB_BEAM_SPEED,
                    })
                end
            end

            if emlbAimLogCount < 8 then
                emlbAimLogCount = emlbAimLogCount + 1
                log(string.format(
                    "EMLB Auto-Aim [%s]: turret=(P=%.1f,Y=%.1f) errDeg=%.2f dist=%.0fm nativeAligned=%s -> %s",
                    barrel.sock, pDeg, yDeg, angleErrDeg, mdist / 100.0, tostring(alreadyAligned), get_full_name(tgt)
                ))
            end
        end)
    end
    -- Defer 1 GameThread tick so Blueprint SCS StaticMeshComponents ("Static Mesh" / "Hidden Missile Mesh") are constructed!
    local isMissileBp = (wid and MISSILE_SWAP_WIDS[wid])
        or fname:find("msl", 1, true)
        or fname:find("6aam", 1, true)
        or fname:find("8agm", 1, true)
    if isMissileBp then
        ExecuteInGameThread(function()
            if yf29Active and is_valid(weaponObj) then
                swap_missile_actor_to_micro(weaponObj, true)
            end
        end)
    end
end

local function is_su47_player_plane(plane)
    if not is_valid(plane) then
        return false
    end
    local fullName = get_full_name(plane)
    if fullName:find("Default__", 1, true) then
        return false
    end
    local planeId = safe_get(plane, "PlaneTypeID")
    return (planeId == TARGET_PLANE_ID) or (fullName:find("BP_PlayerPlane_PP0026_su47", 1, true) ~= nil)
end

find_live_yf29_plane = function()
    local ok, planes = pcall(FindAllOf, "LivePlayerPlane")
    if not (ok and type(planes) == "table") then
        return nil
    end
    local fallback = nil
    for _, p in ipairs(planes) do
        if is_su47_player_plane(p) then
            local isCtrl = false
            pcall(function()
                isCtrl = (p:IsPlayerControlled() == true)
            end)
            if isCtrl then
                return p
            end
            fallback = p
        end
    end
    return fallback
end

local function handle_player_plane(plane, allowLoad)
    if not is_valid(plane) then
        return
    end
    local fullName = get_full_name(plane)
    if fullName:find("Default__", 1, true) then
        return
    end

    local planeId = safe_get(plane, "PlaneTypeID")
    local isSu47 = (planeId == TARGET_PLANE_ID) or (fullName:find("BP_PlayerPlane_PP0026_su47", 1, true) ~= nil)

    if isSu47 then
        local wasActive = yf29Active
        yf29Active = true
        cachedYf29Plane = plane
        swp2LastSelected = nil
        swp2CurrentPose = nil
        swp2StowedApplied = false
        swp2RigsMoved = false

        -- Apply 20-lock / 20-loaded CDOs BEFORE BeginPlay constructs EquippedWeapons & LockonSeekers!
        enable_yf29_weapon_profiles(allowLoad, not wasActive)

        -- Synchronously bind activator using already-loaded classes before BeginPlay constructs EquippedWeapons
        local act = safe_get(plane, "PlayerWeaponActivator")
        if is_valid(act) then
            bind_weapon_activator(act, "Spawned YF-29 PlayerPlane", allowLoad)
        end

        -- Single debounced GameThread follow-up after BeginPlay (only touches permanent CDOs, mount visibility & initial missiles)
        ExecuteWithDelay(500, function()
            ExecuteInGameThread(function()
                if yf29Active then
                    preload_all_classes()
                    bind_su47_archetype(true)
                    enable_yf29_weapon_profiles(true, true)
                    hide_yf29_prelaunch_mounts(plane)
                    ensure_swp2_anim_loop()
                    swap_all_existing_yf29_missiles()
                    local sp1Cdo = get_cdo_for_key("sp1", false)
                    local swp1Comp = safe_get(plane, "SWP1")
                    local hasTube20 = false
                    if is_valid(swp1Comp) then
                        pcall(function()
                            hasTube20 = swp1Comp:DoesSocketExist(FName("SOC_Swp_1020"))
                        end)
                    end
                    log(string.format(
                        "YF-29 Swarm Ready: PotentialTargets=%s MaxLoadedCount=%s StackMax=%s TargetType=%s SWP1_Tube20=%s",
                        tostring(safe_get(sp1Cdo, "PotentialTargets")),
                        tostring(safe_get(sp1Cdo, "MaxLoadedCount")),
                        tostring(safe_get(sp1Cdo, "MultipleLockOnMaxNum")),
                        tostring(safe_get(sp1Cdo, "LockOnTargetType")),
                        tostring(hasTube20)
                    ))
                end
            end)
        end)
    else
        -- Only restore vanilla CDOs when an actual non-YF29 player aircraft is active and no YF-29 exists
        if yf29Active and planeId ~= nil and planeId ~= 0 and planeId ~= TARGET_PLANE_ID then
            if find_live_yf29_plane() == nil then
                yf29Active = false
                restore_vanilla_weapon_profiles()
            end
        end
    end
end

--------------------------------------------------------------------------------
-- 4. Hooks & Lifecycle
--------------------------------------------------------------------------------

NotifyOnNewObject("/Script/Live.LiveCampaignSaveGame", function(_)
    ExecuteWithDelay(150, function()
        ExecuteInGameThread(function()
            sync_all_saves(true)
        end)
    end)
end)

NotifyOnNewObject("/Script/Live.LiveMenuBase", function(menuObj)
    local menuName = get_full_name(menuObj)
    ExecuteInGameThread(function()
        sync_all_saves(false)
        preload_all_classes()
        if not archetypeBound then
            bind_su47_archetype(true)
        end
        -- Only restore vanilla CDOs when actually back in Hangar/MainMenu with no live YF-29 plane
        if yf29Active and (menuName:find("Hangar", 1, true) or menuName:find("MainMenu", 1, true) or menuName:find("Title", 1, true)) then
            if find_live_yf29_plane() == nil then
                yf29Active = false
                restore_vanilla_weapon_profiles()
            end
        end
    end)
end)

NotifyOnNewObject("/Script/Live.LivePlayerWeaponActivator", function(act)
    local fname = get_full_name(act)
    if fname:find("PP0026_su47", 1, true) then
        local isInstance = (fname:find("Default__", 1, true) == nil)
        if isInstance then
            local wasActive = yf29Active
            yf29Active = true
            -- Inject 20-target / 20-slot CDO values synchronously before Activator::BeginPlay initializes EquippedWeapons
            enable_yf29_weapon_profiles(false, not wasActive)
        end
        -- Never call LoadAsset synchronously inside StaticConstructObject
        if not bind_weapon_activator(act, fname, false) then
            ExecuteInGameThread(function()
                preload_all_classes()
                bind_su47_archetype(true)
                if yf29Active then
                    enable_yf29_weapon_profiles(true, true)
                end
            end)
        end
    end
end)

NotifyOnNewObject("/Script/Live.LivePlayerPlane", function(plane)
    handle_player_plane(plane, false)
end)

NotifyOnNewObject("/Script/Live.LiveWeaponBase", function(weaponObj)
    -- Synchronous-only property override at construction time: zero timers, zero LoopAsync, zero volatile TArray ForEach
    patch_new_weapon_sync(weaponObj)
end)

-- Initial deferred sync once game instance & save data finish loading
ExecuteWithDelay(2500, function()
    ExecuteInGameThread(function()
        sync_all_saves(true)
        preload_all_classes()
        bind_su47_archetype(true)
        local ok, planes = pcall(FindAllOf, "LivePlayerPlane")
        if ok and type(planes) == "table" then
            for _, p in ipairs(planes) do
                handle_player_plane(p, true)
            end
        end
    end)
end)

log("Loaded v3.2 (YF-29 Durandal: Backpressure-Guarded 20Hz Turret Tracking + Loading-Safe Gimbal-Synced SWP4/SWP6 EMLB Firing).")
