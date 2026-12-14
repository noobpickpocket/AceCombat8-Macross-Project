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

local DESIRED_OWNED_SPWS = { WID_6AAM, WID_TLS, WID_8AGM }
local DEFAULT_EQUIP_SPWS = { WID_6AAM, WID_TLS }
local VALID_YF29_SPW_SET = { [WID_6AAM] = true, [WID_TLS] = true, [WID_8AGM] = true }
local STALE_SU47_SPW_SET = { [WID_SAAM] = true, [WID_UGB] = true, [WID_HPAA] = true }

local CLASS_PATHS = {
    su47    = "/Game/Blueprints/Vehicle/Player/Plane/PP0026_su47/BP_PlayerPlane_PP0026_su47.BP_PlayerPlane_PP0026_su47_C",
    gun     = "/Game/Blueprints/Weapons/GUN/GUN/Player/BP_plwp_gun_x1.BP_plwp_gun_x1_C",
    msl     = "/Game/Blueprints/Weapons/MSL/Player/Msl/BP_plwp_msl_r0.BP_plwp_msl_r0_C",
    mslBase = "/Game/Blueprints/Weapons/MSL/Player/Msl/BP_plwp_msl_a0.BP_plwp_msl_a0_C",
    sp1     = "/Game/Blueprints/Weapons/MSL/Player/6aam/BP_plwp_6aam_r0.BP_plwp_6aam_r0_C",
    sp1Base = "/Game/Blueprints/Weapons/MSL/Player/6aam/BP_plwp_6aam_a0.BP_plwp_6aam_a0_C",
    sp2     = "/Game/Blueprints/Weapons/Laser/Tls/Player/BP_plwp_tls_x0.BP_plwp_tls_x0_C",
    sp3     = "/Game/Blueprints/Weapons/MSL/Player/8agm/BP_plwp_8agm_a0.BP_plwp_8agm_a0_C",
}

local SPW_SLOT_SPEC = {
    { index = 1, key = "sp1", wid = WID_6AAM },
    { index = 2, key = "sp2", wid = WID_TLS  },
    { index = 3, key = "sp3", wid = WID_8AGM },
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
        checkProp = "MaxRotationAngle",
        props = {
            damage = 115.0,
            LoadTime = 3.5,                -- rapid Macross salvo cadence (vanilla 24.0 s -> 3.5 s)
            LockonRange = 650000.0,        -- 6500 m
            LockonAngle = 48.0,
            bMultipleLockOn = true,
            MultipleLockOnMaxNum = 2,
            LockonInitialSpeed = 140.0,
            LockonMaximumSpeed = 580.0,
            MaxHomingAngle = 170.0,        -- sustained multi-target loop tracking
            MaxRotationAngle = 150.0,      -- crisp micro-missile agility (vanilla 45 deg/s)
            ReducedHomingDuration = 0.0,
            ReducedHomingRotationAngle = 150.0,
            bShouldDetonateOnMiss = false,
            HomingForesightAmount = 0.65,
            HomingReductionInCloud = 0.0,
            AccelerationDelayFromStart = 0.05,
            HomingDelayFromStart = 0.05,
            SpeedMaximum = 200000.0,       -- 7200 km/h
            Acceleration = 44444.0,        -- 1600 km/h/s
            LifeTime = 28.0,               -- extended fuel for long-range high-speed tracking (vanilla 22.5 s)
        },
    },
    [WID_TLS] = {
        classKey = "sp2",
        checkProp = "SlipDamage",
        props = {
            damage = 95.0,
            SlipDamage = 55.0,             -- vanilla 18.0 / 0.4s -> ~305 DPS MDE heavy beam
            DamageInterval = 0.18,
            DamageStartDelay = 0.02,
            WeaponWarmUpTime = 0.35,       -- vanilla 0.95 s
            DamageDistance = 900000.0,     -- 9000 m
            DamageRadiusCampaign = 2600.0, -- 26 m beam envelope
            LifeTime = 8.5,
            LoadTime = 6.5,                -- vanilla 13.0 s
        },
    },
    [WID_8AGM] = {
        classKey = "sp3",
        checkProp = "MaxRotationAngle",
        props = {
            damage = 130.0,
            LoadTime = 6.0,                -- vanilla 26.5 s -> 6.0 s
            LockonRange = 600000.0,        -- 6000 m
            LockonAngle = 48.0,
            bMultipleLockOn = true,
            MultipleLockOnMaxNum = 2,
            MaxHomingAngle = 160.0,
            MaxRotationAngle = 125.0,      -- vanilla 60.0 deg/s
            ReducedHomingDuration = 0.0,
            ReducedHomingRotationAngle = 125.0,
            bShouldDetonateOnMiss = false,
            HomingForesightAmount = 0.55,
            HomingDelayFromStart = 0.05,
            SpeedMaximum = 175000.0,       -- 6300 km/h
            Acceleration = 38889.0,        -- 1400 km/h/s
            LifeTime = 20.0,               -- extended fuel (vanilla 9.0 s)
            AntiShipDamageRate = 1.6,
        },
    },
}

-- Runtime state
local retainedClasses = {}
local vanillaSnapshots = {}
local yf29Active = false
local activeYf29Plane = nil
local lastSaveSyncClock = 0.0
local archetypeBound = false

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

local function preload_all_classes()
    local allReady = true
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
        log(string.format("Bound SpecialWeaponConfigs[1..3] -> 6AAM / TLS / 8AGM on %s", sourceLabel))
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

local function enable_yf29_weapon_profiles(allowLoad)
    local appliedTypes = 0
    for wid, spec in pairs(YF29_WEAPON_PROFILES) do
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
    log(string.format("Applied YF-29 weapon profiles to %d/5 weapon CDOs.", appliedTypes))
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
    if restoredTypes > 0 then
        log(string.format("Restored vanilla weapon CDOs for %d class(es) (non-YF29 aircraft active).", restoredTypes))
    end
end

local function needs_profile_enforce(weaponObj, spec)
    local checkProp = spec.checkProp
    if not checkProp then
        return true
    end
    local target = spec.props[checkProp]
    if target == nil then
        return true
    end
    local cur = safe_get(weaponObj, checkProp)
    if type(cur) == "number" and type(target) == "number" then
        return math.abs(cur - target) > 0.5
    end
    return cur ~= target
end

local function patch_weapon_instance_if_yf29(weaponObj, skipIfMatched)
    if not yf29Active or not is_valid(weaponObj) then
        return
    end
    local wid = safe_get(weaponObj, "WeaponID")
    local spec = wid and YF29_WEAPON_PROFILES[wid] or nil
    if not spec then
        return
    end
    if skipIfMatched and not needs_profile_enforce(weaponObj, spec) then
        return
    end
    -- Strict ownership check so AI or other planes are never affected
    local owner = safe_get(weaponObj, "OwningGameObject")
    if is_valid(owner) then
        local ownerPlaneId = safe_get(owner, "PlaneTypeID")
        if ownerPlaneId ~= nil and ownerPlaneId ~= TARGET_PLANE_ID then
            return
        end
    elseif is_valid(activeYf29Plane) then
        -- Weapon may still be in construction before OwningGameObject is set; verify class name matches player weapon
        local fname = get_full_name(weaponObj)
        if not fname:find("BP_plwp_", 1, true) then
            return
        end
    else
        return
    end
    apply_props(weaponObj, spec.props)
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

local function find_live_yf29_plane()
    local ok, planes = pcall(FindAllOf, "LivePlayerPlane")
    if not (ok and type(planes) == "table") then
        return nil
    end
    for _, p in ipairs(planes) do
        if is_su47_player_plane(p) then
            return p
        end
    end
    return nil
end

local function enforce_active_flight_weapons()
    if not yf29Active then
        return
    end
    if not is_valid(activeYf29Plane) then
        local found = find_live_yf29_plane()
        if is_valid(found) then
            activeYf29Plane = found
        else
            return
        end
    end
    local lastW = safe_get(activeYf29Plane, "LastFiredWeapon")
    if is_valid(lastW) then
        patch_weapon_instance_if_yf29(lastW, true)
    end
    local act = safe_get(activeYf29Plane, "PlayerWeaponActivator")
    if not is_valid(act) then
        return
    end
    pcall(function()
        local arr = act.ActiveWeapons
        if arr ~= nil then
            arr:ForEach(function(_, elem)
                patch_weapon_instance_if_yf29(elem:get(), true)
            end)
        end
    end)
end

local function patch_plane_live_weapons(plane)
    if not is_valid(plane) then
        return
    end
    local act = safe_get(plane, "PlayerWeaponActivator")
    if not is_valid(act) then
        return
    end

    -- Patch EquippedWeapons CDOs
    local eq = safe_get(act, "EquippedWeapons")
    if is_valid(eq) then
        pcall(function()
            local cfgs = eq.Configs
            if cfgs ~= nil then
                cfgs:ForEach(function(_, elem)
                    local cfg = elem:get()
                    if cfg ~= nil then
                        local wCdo = cfg.WeaponClassDefaultObject
                        if is_valid(wCdo) then
                            local wid = safe_get(wCdo, "WeaponID")
                            local spec = wid and YF29_WEAPON_PROFILES[wid] or nil
                            if spec then
                                snapshot_cdo(spec.classKey, wCdo, spec.props)
                                apply_props(wCdo, spec.props)
                            end
                        end
                    end
                end)
            end
        end)
    end

    -- Patch pooled / active spawned weapon instances owned by YF-29
    for _, listProp in ipairs({ "SpawnedWeapons", "ActiveWeapons" }) do
        pcall(function()
            local arr = act[listProp]
            if arr ~= nil then
                arr:ForEach(function(_, elem)
                    patch_weapon_instance_if_yf29(elem:get())
                end)
            end
        end)
    end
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
        yf29Active = true
        activeYf29Plane = plane

        -- Synchronously bind activator using already-loaded classes before BeginPlay constructs EquippedWeapons
        local act = safe_get(plane, "PlayerWeaponActivator")
        if is_valid(act) then
            bind_weapon_activator(act, "Spawned YF-29 PlayerPlane", allowLoad)
        end
        enable_yf29_weapon_profiles(allowLoad)

        -- Follow-up passes on GameThread after BeginPlay / DT_WeaponSettings init
        for _, delayMs in ipairs({ 250, 800, 1800 }) do
            ExecuteWithDelay(delayMs, function()
                ExecuteInGameThread(function()
                    if yf29Active and is_valid(activeYf29Plane) then
                        preload_all_classes()
                        local a2 = safe_get(activeYf29Plane, "PlayerWeaponActivator")
                        if is_valid(a2) then
                            bind_weapon_activator(a2, "YF-29 Post-BeginPlay", true)
                        end
                        enable_yf29_weapon_profiles(true)
                        patch_plane_live_weapons(activeYf29Plane)
                    end
                end)
            end)
        end
    else
        -- Only restore vanilla CDOs when an actual non-YF29 player aircraft is active and no YF-29 exists
        if yf29Active and planeId ~= nil and planeId ~= 0 and planeId ~= TARGET_PLANE_ID then
            if find_live_yf29_plane() == nil then
                yf29Active = false
                activeYf29Plane = nil
                restore_vanilla_weapon_profiles()
            end
        end
    end
end

--------------------------------------------------------------------------------
-- 4. Hooks & Lifecycle
--------------------------------------------------------------------------------

local pendingWeaponRescan = false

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
                activeYf29Plane = nil
                restore_vanilla_weapon_profiles()
            end
        end
    end)
end)

NotifyOnNewObject("/Script/Live.LivePlayerWeaponActivator", function(act)
    local fname = get_full_name(act)
    if fname:find("PP0026_su47", 1, true) then
        -- Never call LoadAsset synchronously inside StaticConstructObject
        if not bind_weapon_activator(act, fname, false) then
            ExecuteInGameThread(function()
                preload_all_classes()
                bind_su47_archetype(true)
            end)
        end
    end
end)

NotifyOnNewObject("/Script/Live.LivePlayerPlane", function(plane)
    handle_player_plane(plane, false)
end)

NotifyOnNewObject("/Script/Live.LiveWeaponBase", function(weaponObj)
    if not yf29Active then
        return
    end
    -- Immediate pass (no LoadAsset, no cross-frame capture of transient weaponObj)
    patch_weapon_instance_if_yf29(weaponObj)
    if not pendingWeaponRescan then
        pendingWeaponRescan = true
        ExecuteWithDelay(80, function()
            ExecuteInGameThread(function()
                pendingWeaponRescan = false
                if yf29Active and is_valid(activeYf29Plane) then
                    patch_plane_live_weapons(activeYf29Plane)
                end
            end)
        end)
    end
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

-- Lightweight post-fire guard for pooled missiles (overrides DT_WeaponSettings resets on MSL launch)
LoopAsync(60, function()
    if yf29Active then
        ExecuteInGameThread(function()
            enforce_active_flight_weapons()
        end)
    end
    return false
end)

log("Loaded v1.2 (YF-29 Durandal: 6AAM 3.5s reload, extended missile fuel/full-sphere tracking & mid-mission guard).")
