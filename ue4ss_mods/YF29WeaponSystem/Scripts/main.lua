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
    gunBase = "/Game/Blueprints/Weapons/GUN/GUN/Player/BP_plwp_gun_x0.BP_plwp_gun_x0_C",
    msl     = "/Game/Blueprints/Weapons/MSL/Player/Msl/BP_plwp_msl_r0.BP_plwp_msl_r0_C",
    mslBase = "/Game/Blueprints/Weapons/MSL/Player/Msl/BP_plwp_msl_a0.BP_plwp_msl_a0_C",
    sp1     = "/Game/Blueprints/Weapons/MSL/Player/6aam/BP_plwp_6aam_r0.BP_plwp_6aam_r0_C",
    sp1Base = "/Game/Blueprints/Weapons/MSL/Player/6aam/BP_plwp_6aam_a0.BP_plwp_6aam_a0_C",
    sp2     = "/Game/Blueprints/Weapons/EML/Player/BP_plwp_eml_x3.BP_plwp_eml_x3_C",
    sp2Base = "/Game/Blueprints/Weapons/EML/Player/BP_plwp_eml_x0.BP_plwp_eml_x0_C",
    sp3     = "/Game/Blueprints/Weapons/Electronic/IEWS/Player/BP_plwp_iews_x0.BP_plwp_iews_x0_C",
    agmRef  = "/Game/Blueprints/Weapons/MSL/Player/8agm/BP_plwp_8agm_a0.BP_plwp_8agm_a0_C",
}

local MICRO_MISSILE_MESH_PATH   = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SM_YF29_MicroMissile.SM_YF29_MicroMissile"
local SWP2_DEPLOYED_MESH_PATH   = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SM_PP0026_su47_SWP2.SM_PP0026_su47_SWP2"
local SWP2_STOWED_MESH_PATH     = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SM_PP0026_su47_SWP2_Stowed.SM_PP0026_su47_SWP2_Stowed"
local GUN_MUZZLE_NIAGARA_PATH   = "/Game/VFX/Vehicles/Weapon/Plsl/NS_PLSL_Muzzleflash.NS_PLSL_Muzzleflash"
local GUN_MUZZLE_FALLBACK_PATH  = "/Game/VFX/Vehicles/Weapon/TLS/NS_TLS_Muzzleflash01.NS_TLS_Muzzleflash01"
local GUN_HIT_NIAGARA_PATH      = "/Game/VFX/Vehicles/Weapon/UAV/Barrier/NS_UAV_GunHit001.NS_UAV_GunHit001"
-- Cooked Macross 30 SoundWaves + runtime audio state (grouped in 1 table to stay well below Lua 5.4's 200-local limit):
--   Active picks: EMLB=E3 (SE_ID_027), GUN=G7 (SE_ID_152), Deploy=T5 (SE_ID_272), Stow=T4 (SE_ID_244)
--   Extra cooked alternates in pak: SW_YF29_EMLB_TwinBeam, SW_YF29_EMLB_HeavyLaser, SW_YF29_Gun_BeamPulse, SW_YF29_Gun_GunpodBeam, SW_YF29_Gun_FighterGunpod, SW_YF29_Transform_Deploy, SW_YF29_Transform_Stow
local YF29Audio = {
    paths = {
        emlbFire        = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Audio/SW_YF29_EMLB_Cannon.SW_YF29_EMLB_Cannon",
        gunBeam         = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Audio/SW_YF29_Gun_RapidCannon.SW_YF29_Gun_RapidCannon",
        transformDeploy = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Audio/SW_YF29_Transform_WeaponDeploy.SW_YF29_Transform_WeaponDeploy",
        transformStow   = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Audio/SW_YF29_Transform_Lock.SW_YF29_Transform_Lock",
        transformF2G    = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Audio/SW_YF29_Transform_F2G.SW_YF29_Transform_F2G",
        transformG2B    = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Audio/SW_YF29_Transform_G2B.SW_YF29_Transform_G2B",
        transformB2F    = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Audio/SW_YF29_Transform_B2F.SW_YF29_Transform_B2F",
    },
    mutedProps = {
        "ContinuousFireStartSoundEvent",
        "ContinuousFireStopSoundEvent",
        "LoopStartSoundEvent",
        "LoopStopSoundEvent",
        "OneShotSoundEvent",
    },
    gunInterval = 0.095,
    emlbInterval = 0.060,
    sounds = {},
    gameplayStatics = nil,
    kismetSys = nil,
    audioCompClass = nil,
    vanillaSnapshots = {},
    muteLogDone = false,
    playLogDone = {},
    gunPoolLogCount = 0,
    gunPending = false,
    nextGunClock = 0.0,
    nextEmlbClock = 0.0,
    nextGunFallbackScanClock = 0.0,
    bankOwnerAddr = nil,
    bank = nil,
    identityTf = {
        Rotation = { X = 0.0, Y = 0.0, Z = 0.0, W = 1.0 },
        Translation = { X = 0.0, Y = 0.0, Z = 0.0 },
        Scale3D = { X = 1.0, Y = 1.0, Z = 1.0 },
    },
    poolOwnerAddr = nil,
    poolActAddr = nil,
    gunPool = {},
    gunPoolLastSeen = {},
    emlbPool = {},
    emlbPoolLastSeen = {},
    prevGunAddrs = {},
    curGunAddrs = {},
    prevGunD2 = {},
    prevEmlbAddrs = {},
    curEmlbAddrs = {},
    ignoredWeaponAddrs = {},
    ignoredWeaponCount = 0,
    activeScanInit = false,
    tickErrLogged = false,
    wasNonCombat = false,
    nextMountHideClock = 0.0,
    hiddenMountNames = { "SWP1", "SWP3", "SWP4", "SWP5", "SWP6" },
    lastGearOnVis = nil,
    gearLogCount = 0,
    inHangarMenu = false,
    debugBindLog = false,
    lastBoundCdoAddr = nil,
    lastBoundCdoClock = 0.0,
    transformMod = nil,
    tfErrLogged = false,
}
do
    local okTf, modTf = pcall(require, "YF29Transform")
    if okTf and type(modTf) == "table" then
        YF29Audio.transformMod = modTf
    else
        print(string.format("%s WARN: YF29Transform unavailable: %s\n", MOD_TAG, tostring(modTf)))
    end
end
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
        extraClassKeys = { "gunBase" },
        props = {
            damage = 28.0,
            LoadTime = 0.08,
            SpeedInitial = 222222.0,       -- 8000 km/h
            SpeedInitialRandRate = 0.0,    -- pinpoint Fold-beam pulse speed (zero random jitter)
            EffectiveTime = 1.35,          -- ~3000 m effective range
            LifeTime = 1.50,               -- ~3330 m max travel
            RayCastRadius = 750.0,         -- 7.5 m generous hit envelope
            MaxSpawnAngle = 0.15,          -- razor-tight pulse dispersion for G/B auto-aim
            RandomInitialPosRangeFrontMin = 0, -- zero 11-14 m random forward jump so bolts emerge right from we_290 barrel tip
            RandomInitialPosRangeFront = 0,
            RandomInitialPosRangeBlur = 0.0,
            GravitationalAcceleration = 0.0,   -- true straight-line Fold-beam bolts (zero ballistic drop)
            AntiShipDamageRate = 150.0,    -- AC8 unit is PERCENT (100.0 = 1.0x, 150.0 = 1.5x; 1.5 was 1.5%!)
        },
    },
    [WID_MSL] = {
        classKey = "msl",
        extraClassKeys = { "mslBase" },
        checkProp = "MaxRotationAngle",
        props = {
            damage = 360.0,                -- high-precision single-target MSL (> 6AAM 320.0, < EMLB 480.0; no AOE splash)
            AntiShipDamageRate = 150.0,    -- 150% = 1.5x anti-ship multiplier (AC8 divides by 100.0!)
            bIsAntiShip = true,            -- enable AC8 C++ anti-ship missile damage path so AntiShipDamageRate applies!
            ImpactRadius = 400.0,          -- 4.0 m crisp proximity/impact envelope to prevent near-miss re-loops
            LoadTime = 2.2,
            LockonRange = 450000.0,        -- 4500 m
            LockonAngle = 55.0,
            LockonInitialSpeed = 120.0,
            LockonMaximumSpeed = 480.0,
            MaxHomingAngle = 135.0,        -- high off-boresight tracking without endless 360-deg zombie orbiting
            MaxRotationAngle = 250.0,      -- ultra-tight turning radius (~424 m at 6660 km/h) for first-pass kills
            ReducedHomingDuration = 0.0,
            ReducedHomingRotationAngle = 250.0,
            bShouldDetonateOnMiss = false,
            bIsForceHitCorrection = true,  -- native AC8 terminal hit correction
            bIsReactiveToPSM = false,      -- resists enemy PSM lock-break
            HomingForesightAmount = 1.0,   -- 100% native predictive lead-intercept toward target flight path
            HomingReductionInCloud = 0.0,
            SpeedMaximum = 185000.0,       -- 6660 km/h (cleanly outruns 5930~6500 km/h YF-29 with tight turn radius)
            Acceleration = 60000.0,        -- 2160 km/h/s explosive rail separation
            AccelerationDelayFromStart = 0.0,
            HomingDelayFromStart = 0.0,
            LifeTime = 10.0,               -- 18.5 km reach; prevents zombie missile buildup
        },
    },
    [WID_6AAM] = {
        classKey = "sp1",
        extraClassKeys = { "sp1Base" },
        checkProp = "PotentialTargets",
        props = {
            -- 12-Target Air+Ground+Anti-Ship Omni-Purpose Micro-Missile Swarm (YF-29 Itano Circus; capped at AC8 native 12-slot HUD ceiling)
            -- Enforced on CDO, EquippedWeapons.WeaponParameters, AND post-LiveWeaponBase:OnInitialized so Campaign DT_WeaponSettings
            -- can never nerf damage, AntiShipDamageRate, AreaOfEffectDamage, or ExplosionRadius back to vanilla 6AAM!
            damage = 320.0,                -- heavy direct hit (base damage buffed with unified 1.5x anti-ship rate)
            AreaOfEffectDamage = 185.0,    -- strong 50m explosive splash for ship decks/turrets & clustered ground targets
            AntiShipDamageRate = 150.0,    -- 150% = 1.5x anti-ship multiplier (AC8 divides by 100.0; 1.5 gave 320*1.5%=4.8!)
            bIsAntiShip = true,            -- enable AC8 C++ anti-ship missile damage path (matches LASM!)
            ImpactRadius = 350.0,          -- tightened 3.5 m proximity envelope so missiles hit ship hulls instead of detonating 8.5 m early on deck turrets
            ExplosionRadius = 5000.0,      -- 50.0 m blast splash radius (unchanged)
            ProximityFuseRadiusSquared = 122500.0, -- (350 cm)^2 = 3.5 m proximity detonation
            ProximityFuseDuration = 0.05,
            HitType = 1,                   -- ELiveMissileHitType::Everything (full ground/ship/subpart collision)
            bShouldConformToTerrain = true,        -- native AC8 terrain-following avoidance for low-altitude ground/sea strikes
            IgnoreTerrainDistanceMeters = 150.0,   -- prevents premature hill/deck clipping in terminal dive onto target
            HomingLowerLimitAltitude = 8.0,        -- prevents cruising missiles from scraping sea/ground before terminal dive
            MaxRotationAngleDuringTopAttack = 340.0,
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
            LockonDelayBetweenSeekers = 0.035, -- rapid multi-lock sweep
            LockonReductionInCloud = 0.0,
            LockonRangeReductionInCloud = 0.0,
            InitialSpeed = 16000.0,        -- 576 km/h controlled radial ejection (prevents lower tubes slamming into terrain)
            IgnitionInitialSpeed = 22000.0,
            MaxAngleForDelayedAcc = 180.0,
            AccelerationDelayFromStart = 0.04,
            HomingDelayFromStart = 0.08,   -- crisp umbrella bloom then immediate snap onto ground/ship/air targets
            MaxHomingAngle = 160.0,        -- wide omni-aspect retention during low-altitude sweeps
            MaxRotationAngle = 320.0,      -- razor-sharp micro-missile agility (~295 m min radius at 5940 km/h, ~130 m mid-boost)
            MaxHomingAngleNotCaptured = 160.0,
            MaxRotationAngleNotCaptured = 320.0,
            ReducedHomingDuration = 0.0,
            ReducedHomingRotationAngle = 320.0,
            bShouldDetonateOnMiss = false,
            bIsForceHitCorrection = true,  -- native AC8 terminal hit correction
            bIsReactiveToFlare = false,
            bIsReactiveToPSM = false,      -- resists enemy PSM lock-break
            HomingForesightAmount = 1.0,   -- 100% native predictive lead-intercept toward target flight path
            HomingReductionInCloud = 0.0,
            SpeedMaximum = 165000.0,       -- 5940 km/h (nearly halves turning radius vs 7600 km/h while outpacing cruise)
            Acceleration = 54000.0,        -- 1944 km/h/s (gives brief high-G turn window before supersonic sprint)
            LifeTime = 14.0,               -- ~23 km reach; prevents multi-salvo zombie missile lag
        },
    },
    [WID_EMLB] = {
        classKey = "sp2",
        extraClassKeys = { "sp2Base" },
        checkProp = "damage",
        props = {
            -- YF-29 Dorsal Twin Heavy Quantum Beam Cannon:
            -- Single-press single-barrel alternating fire, 6-slot rapid tap magazine with independent slot recharge,
            -- zero gravity drop, zero random spawn offset, widened 15m quantum beam hit envelope (RayCastRadiusMetersCurve cleared),
            -- dedicated WeaponSockets SceneComponent muzzle adapters pointed via KismetMathLibrary:FindLookAtRotation + OnInitialized snap!
            damage = 480.0,                -- heavy dorsal quantum beam sniper punch (> MSL 360.0 > 6AAM 320.0)
            LoadTime = 2.5,                -- 2.5 s per-slot independent recharge (vanilla 10.5 s)
            MaxLoadedCount = 6,            -- 6 ready slots for rapid continuous tapping (alternating left/right barrels)
            bBurstShot = false,            -- single barrel fires per trigger press
            BurstShotCount = 1,
            bFireAllInOneShot = false,
            bAutoFireOnHold = false,       -- crisp single-press per tap; press repeatedly to fire continuously
            VolleyRestInterval = 0.10,     -- responsive 100 ms tap cadence
            bReloadOnFire = true,          -- each fired slot immediately starts independent recharge
            bReloadAfterAllFired = false,
            bCanUseSameSlot = true,
            SpeedInitial = 1111111.125,    -- 40,000 km/h instant quantum beam
            SpeedInitialRandRate = 0.0,    -- pinpoint quantum beam velocity (zero random scatter)
            MaxSpawnAngle = 0.0,           -- zero random dispersion
            RandomInitialPosRangeFrontMin = 0, -- zero random bullet spawn offset (matches Xi EML pinpoint start)
            RandomInitialPosRangeFront = 0,
            RandomInitialPosRangeBlur = 0.0,
            GravitationalAcceleration = 0.0, -- true straight-line quantum beam (zero ballistic drop)
            RayCastRadius = 1500.0,        -- 15.0 m generous quantum beam hit envelope (vanilla 4.0 m)
            RayRadius = 1500.0,            -- LiveEMLBullet-specific ray radius sync
            RayCastRadiusToNotGameObject_UU = 50.0, -- minimal terrain/building graze radius to prevent premature clipping
            HitType = 2,                   -- ELiveBulletHitType::Everything
            EffectiveTime = 1.25,          -- ~13.9 km effective range
            LifeTime = 2.8,
            TrailTime = 2.2,               -- lingering luminous heavy quantum beam trail
            AntiShipDamageRate = 150.0,    -- 150% = 1.5x anti-ship multiplier (AC8 divides by 100.0!)
            -- Native AC8 EML Selection Assist & FCS auto-aim enhancement (paired with World-space FindLookAtRotation muzzle adapters!)
            SelectionAssistType = 1,       -- ELiveSelectionAssistType::UNGUIDED_MGP
            SelectionAssistRange = 1200000.0, -- 12 km tracking & auto-aim range
            SelectionAssistAngle = 85.0,   -- widened forward assist cone
            SelectionAssistRadius = 4000.0,
            SelectionAssistLockOnTime = 0.02, -- instant assist lock snap
            bFCSUseBaseLockOn = true,
            bFCSUseObjectLockOn = true,
            FCSAngleLimit = 100.0,
            FCSForesightAmount = 1.0,
            FCSActivationDist = 1200000.0,
            FCSActivationMinDist = 5000.0,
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
local retainedGunMuzzleNiagara = nil
local retainedGunHitNiagara = nil
local retainedSmCompClass = nil
local vanillaSnapshots = {}
local vanillaObjectTypes = {}
local vanillaGunVfxSnapshots = {}
local gunVfxLogDone = false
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
local enable_yf29_weapon_profiles
local pendingMicroSwaps = {}
local pendingMicroSwapQueued = false

-- Persistent reusable structs for hot-path UE calls (minimizes Lua GC churn inside UE4SS!)
-- CRITICAL AC8 UE5.4 FRotator FIX: AC8 reflection exposes lowercase `pitch` (not `Pitch`), while `Yaw` and `Roll` are capitalized!
-- Always supply BOTH `pitch` and `Pitch` in every FRotator table so vertical turret pitch & beam aim NEVER silently zero to 0.0 deg!
local REUSE_LOC_ZERO  = { X = 0.0, Y = 0.0, Z = 0.0 }
local REUSE_ROT_ZERO  = { pitch = 0.0, Pitch = 0.0, Yaw = 0.0, Roll = 0.0 }
local REUSE_LOC_BOOM  = { X = 0.0, Y = 0.0, Z = 0.0 }
local REUSE_LOC_SWP2  = { X = 0.0, Y = 0.0, Z = 0.0 }
local REUSE_ROT_SWP2  = { pitch = 0.0, Pitch = 0.0, Yaw = 0.0, Roll = 0.0 }
local REUSE_HIT       = {}

local SWP2_STOW_Z = -225.0          -- Retracted boom Z offset (stays above -154.8 cm ventral belly; 85 cm vertical rise stroke)
local SWP2_DEPLOY_DURATION = 0.35
local SWP2_GIMBAL_PIVOT = {
    x = 219.499, y = 0.0, z = 375.750, -- Exact se3 swivel gimbal joint on top of se2 boom
    deployZOffset = -140.0,            -- Lower deployed boom & gimbal by 140 cm for sleeker dorsal profile (boom bottom stays 93 cm above belly)
    deployedZ = 235.750,               -- Actual deployed gimbal Z (375.750 - 140.0)
}
local SWP2_SLEW_SPEED_DEG = 950.0   -- Rapid Macross turret tracking slew rate (deg/s) for visual turret SWP2
local SWP2_PITCH_MIN_FRONT_DEG = -32.0 -- Canon DX Chogokin / anime large forward depression over canopy!
local SWP2_PITCH_MIN_SIDE_DEG  = -42.0 -- Wide side/rear depression where nose is out of line of sight
local SWP2_PITCH_MAX_DEG = 85.0     -- Canon high-elevation dorsal upper-hemisphere pitch-up!
local SWP2_BELLY_REJECT_DEG = -50.0 -- Ventral fuselage occlusion cutoff (covers steep dive & ship/ground sweeps)
local SWP2_TRACK_MIN_RANGE = 1000.0 -- 10 m close dogfight minimum range
local SWP2_TRACK_MAX_RANGE = 1200000.0 -- 12 km auto-aim tracking range
local EMLB_BEAM_SPEED = 1111111.125 -- cm/s (40,000 km/h)
local EMLB_SNAP_ERR_DEG = 0.08      -- Pinpoint angular tolerance (~4 m at 3 km; well inside 15 m beam radius)
local EMLB_SPAWN_LATENCY_SEC = 0.008 -- Half-frame lead compensation at 60Hz tracking
local EMLB_AMMO_REGEN_INTERVAL = 4.0 -- Regenerate +1 reserve EMLB round every 4.0 s when below mission max
local EMLB_AMMO_REGEN_AMOUNT = 1

-- Grouped auto-aim & stability state (1 table = +1 local, keeping well below Lua 5.4's 200-local limit)
local YF29Aim = {
    rawPitch = 0.0,
    rawYaw = 0.0,
    rigRot = { pitch = 0.0, Pitch = 0.0, Yaw = 0.0, Roll = 0.0 },
    velCache = {},          -- [addr] = { x, y, z, t, vx, vy, vz } (numbers only, zero UObject refs)
    velCacheCount = 0,
    emlbCurveSnapshots = {}, -- [snapKey] = { RayCastRadiusMetersCurve = ..., RayCastRadiusMPMetersCurve = ... }
    lastPoolReaimClock = {}, -- [addr] = clock
    emlbReaimLogCount = 0,
    sixAamObjTypesLogged = false,
    syncedSaveAddr = nil,   -- skips redundant FindAllOf(LiveCampaignSaveGame) across Hangar/Wingman menus
    nextGearSyncClock = 0.0,
    preloadStage = 0,
    preloadScheduled = false,
    inMissionWorld = false,
    -- Xi-style WeaponSockets SceneComponent muzzle adapters for zero-lag Frame-0 EMLB auto-aim!
    mathLib = nil,
    sceneCompClass = nil,
    emlbAdapterOwnerAddr = nil,
    emlbAdapterActAddr = nil,
    emlbAdapterEqAddr = nil,
    emlbSocketsDataAddr = nil,
    emlbCfgIdx = nil,
    nextEmlbBindCheckClock = 0.0,
    weaponResumeAt = 0.0,
    wasWeaponsSuspended = false,
    emlbAdapters = nil,     -- { [1] = leftAdapter, [2] = rightAdapter }
    emlbSocketLogDone = false,
    equippedPatchedActAddr = nil,
    equippedPatchedEqAddr = nil,
    equippedPatchedCfgsAddr = nil,
    onInitHookRegistered = false,
    onInitLogCount = 0,
    turretPitchLogCount = 0,
    -- v3.23: WeaponSettingsId clear/restore + Frame-0 MainWeaponPressed pre-hook + live ShotVerify/HitDiag telemetry
    weaponSettingsSnapshots = {},
    mainFireHookRegistered = false,
    destroyHookRegistered = false,
    wpParamLogDone = false,
    shotVerifyCounts = {},
    hitDiagCounts = {},
    trackedShots = {},
    hitOffsetReady = false,
    hitOffsetFailed = false,
    planeVelRec = nil,
    lastFiredTarget = nil,
    lastFiredBeforeHp = nil,
    lastFiredMaxHp = nil,
    lastFiredName = "",
}

local swp2CurYaw = 0.0
local swp2CurPitch = 0.0
local emlbAimValid = false
local emlbAimTarget = nil
local emlbAimWorldDir = nil
local emlbAimWorldRot = nil
local emlbAimLeadPos = nil
local emlbAimLogCount = 0
local emlbFallbackNextScanClock = 0.0
local emlbFallbackCachedTarget = nil

-- Reusable scratch state for zero-closure candidate scanning inside 20Hz tick
local fbScanPlane = nil
local fbScanLat = 0.0
local fbScanChecked = 0
local fbScanBestScore = 1e18
local fbScanBestTgt = nil
local fbScanBestP, fbScanBestY = 0.0, 0.0
local fbScanBestDir, fbScanBestRot, fbScanBestLead = nil, nil, nil

-- Reserve ammo periodic regeneration state (verified via LiveEquippedWeaponConfig+0x0C + GetWeaponCount readback)
local EMLB_AMMO_PROP_NAME = "YF29RemainingAmmo"
local EMLB_AMMO_PROP_OFFSET = 0x0C
local emlbAmmoPropRegistered = false
local emlbAmmoLayoutFailed = false
local emlbAmmoLastActName = ""
local emlbAmmoSlotIndex = nil       -- 2 (SPW1) or 3 (SPW2) matching 0-based GetWeaponCount(slot)
local emlbAmmoMaxKnown = 0
local emlbAmmoNextRegenClock = 0.0
local emlbAmmoRegenLogCount = 0

local EMLB_MUZZLE_LOCAL = {
    { x = 370.014, y = -133.911, z = 20.090, sock = "SOC_Swp_2001" }, -- Left dorsal barrel relative to gimbal
    { x = 370.014, y =  133.917, z = 20.090, sock = "SOC_Swp_2002" }, -- Right dorsal barrel relative to gimbal
}

local function log(msg)
    print(string.format("%s %s\n", MOD_TAG, tostring(msg)))
end

local function _raw_is_valid(obj)
    return obj:IsValid()
end

local function _raw_get_field(obj, key)
    return obj[key]
end

local function _raw_set_field(obj, key, val)
    obj[key] = val
end

local function _raw_get_full_name(obj)
    return obj:GetFullName()
end

local function is_valid(obj)
    if obj == nil then
        return false
    end
    local ok, valid = pcall(_raw_is_valid, obj)
    return ok and valid == true
end

local function safe_get(obj, key)
    if not is_valid(obj) then
        return nil
    end
    local ok, val = pcall(_raw_get_field, obj, key)
    if ok then
        return val
    end
    return nil
end

local function safe_set(obj, key, val)
    if not is_valid(obj) then
        return false
    end
    local ok = pcall(_raw_set_field, obj, key, val)
    return ok
end

local function get_full_name(obj)
    if not is_valid(obj) then
        return ""
    end
    local ok, name = pcall(_raw_get_full_name, obj)
    return ok and tostring(name) or ""
end

local function find_class_cached(key, allowLoad)
    local cached = retainedClasses[key]
    if is_valid(cached) and YF29Audio.get_safe_addr(cached) > 0 then
        return cached
    end
    retainedClasses[key] = nil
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
    if is_valid(obj) and YF29Audio.get_safe_addr(obj) > 0 then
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

local function get_gun_muzzle_niagara(allowLoad)
    if is_valid(retainedGunMuzzleNiagara) then
        return retainedGunMuzzleNiagara
    end
    for _, path in ipairs({ GUN_MUZZLE_NIAGARA_PATH, GUN_MUZZLE_FALLBACK_PATH }) do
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
            retainedGunMuzzleNiagara = obj
            return obj
        end
    end
    return nil
end

local function get_gun_hit_niagara(allowLoad)
    if is_valid(retainedGunHitNiagara) then
        return retainedGunHitNiagara
    end
    local ok, obj = pcall(StaticFindObject, GUN_HIT_NIAGARA_PATH)
    if (not (ok and is_valid(obj))) and allowLoad then
        local okLoad, loaded = pcall(LoadAsset, GUN_HIT_NIAGARA_PATH)
        if okLoad and is_valid(loaded) then
            obj = loaded
        else
            ok, obj = pcall(StaticFindObject, GUN_HIT_NIAGARA_PATH)
        end
    end
    if is_valid(obj) then
        retainedGunHitNiagara = obj
        return obj
    end
    return nil
end

function YF29Audio.get_gameplay_statics()
    if is_valid(YF29Audio.gameplayStatics) then
        return YF29Audio.gameplayStatics
    end
    local ok, obj = pcall(StaticFindObject, "/Script/Engine.Default__GameplayStatics")
    if ok and is_valid(obj) then
        YF29Audio.gameplayStatics = obj
        return obj
    end
    return nil
end

function YF29Audio.get_kismet_system()
    if is_valid(YF29Audio.kismetSys) then
        return YF29Audio.kismetSys
    end
    local ok, obj = pcall(StaticFindObject, "/Script/Engine.Default__KismetSystemLibrary")
    if ok and is_valid(obj) then
        YF29Audio.kismetSys = obj
        return obj
    end
    return nil
end

function YF29Audio.get_sound(soundKey, allowLoad)
    local cached = YF29Audio.sounds[soundKey]
    if is_valid(cached) then
        return cached
    end
    local path = YF29Audio.paths[soundKey]
    if not path then
        return nil
    end
    local ok, obj = pcall(StaticFindObject, path)
    if (not (ok and is_valid(obj))) and allowLoad then
        local ksl = YF29Audio.get_kismet_system()
        if is_valid(ksl) then
            local okKsl, loaded = pcall(function()
                local ref = ksl:Conv_SoftObjPathToSoftObjRef(ksl:MakeSoftObjectPath(path))
                return ksl:LoadAsset_Blocking(ref)
            end)
            if okKsl and is_valid(loaded) then
                obj = loaded
            end
        end
        if not is_valid(obj) then
            local okLoad, loaded = pcall(LoadAsset, path)
            if okLoad and is_valid(loaded) then
                obj = loaded
            else
                ok, obj = pcall(StaticFindObject, path)
            end
        end
    end
    if is_valid(obj) then
        YF29Audio.sounds[soundKey] = obj
        return obj
    end
    return nil
end

function YF29Audio.get_audio_comp_class()
    if is_valid(YF29Audio.audioCompClass) then
        return YF29Audio.audioCompClass
    end
    local ok, cls = pcall(StaticFindObject, "/Script/Engine.AudioComponent")
    if ok and is_valid(cls) then
        YF29Audio.audioCompClass = cls
        return cls
    end
    return nil
end

function YF29Audio.create_persistent_comp(plane, soundKey, defaultVol)
    local sw = YF29Audio.get_sound(soundKey, true)
    local cls = YF29Audio.get_audio_comp_class()
    local root = is_valid(plane) and safe_get(plane, "RootComponent") or nil
    if not (is_valid(sw) and is_valid(cls) and is_valid(root)) then
        return nil
    end
    local ok, comp = pcall(function()
        local c = plane:AddComponentByClass(cls, true, YF29Audio.identityTf, false)
        if not is_valid(c) then
            return nil
        end
        c.bAutoActivate = false
        c.bAutoDestroy = false
        c.bStopWhenOwnerDestroyed = true
        pcall(function() c.bAllowSpatialization = false end)
        c:K2_AttachToComponent(root, FName("None"), 2, 2, 2, false)
        c:SetSound(sw)
        c:SetVolumeMultiplier(defaultVol or 0.60)
        return c
    end)
    if ok and is_valid(comp) then
        return comp
    end
    return nil
end

function YF29Audio.stop_bank()
    local bank = YF29Audio.bank
    if type(bank) ~= "table" then
        return
    end
    for _, list in pairs(bank) do
        if type(list) == "table" then
            for i = 1, #list do
                local c = list[i]
                if is_valid(c) then
                    pcall(YF29Audio._stop_audio_comp, c)
                end
            end
        end
    end
end

function YF29Audio._stop_audio_comp(c)
    c:Stop()
end

function YF29Audio._play_audio_comp(c, vol, pit)
    c:SetVolumeMultiplier(vol)
    c:SetPitchMultiplier(pit)
    c:Play(0.0)
end

function YF29Audio.ensure_plane_bank(plane)
    if not is_valid(plane) then
        return nil
    end
    local okA, pAddr = pcall(YF29Audio._get_addr, plane)
    if not (okA and pAddr ~= nil) then
        return nil
    end
    if YF29Audio.bank ~= nil and YF29Audio.bankOwnerAddr == pAddr then
        local td = YF29Audio.bank.transformDeploy and YF29Audio.bank.transformDeploy[1]
        if is_valid(td) then
            return YF29Audio.bank
        end
    end
    -- Build a fixed GC-rooted bank of persistent non-auto-destroying UAudioComponents on this plane:
    -- Each component holds a real C++ UPROPERTY() reference to its USoundWave so UE5 GC can NEVER collect it
    -- while async Bink Audio decode threads are running, and combat emits ZERO dynamic SpawnSoundAttached churn!
    local bank = {
        transformDeploy = {},
        transformStow = {},
        transformF2G = {},
        transformG2B = {},
        transformB2F = {},
        emlbFire = {},
        gunBeam = {},
        emlbIdx = 0,
        gunIdx = 0,
    }
    local specs = {
        { key = "transformDeploy", count = 1, vol = 0.64 },
        { key = "transformStow",   count = 1, vol = 0.60 },
        { key = "transformF2G",    count = 1, vol = 0.86 },
        { key = "transformG2B",    count = 1, vol = 0.86 },
        { key = "transformB2F",    count = 1, vol = 0.86 },
        { key = "emlbFire",        count = 3, vol = 0.62 },
        { key = "gunBeam",         count = 6, vol = 0.54 },
    }
    local total = 0
    for i = 1, #specs do
        local sp = specs[i]
        for k = 1, sp.count do
            local c = YF29Audio.create_persistent_comp(plane, sp.key, sp.vol)
            if is_valid(c) then
                bank[sp.key][#bank[sp.key] + 1] = c
                total = total + 1
            end
        end
    end
    if total > 0 then
        YF29Audio.bank = bank
        YF29Audio.bankOwnerAddr = pAddr
        log(string.format("YF-29 Persistent AudioComponent Bank attached (%d GC-rooted voices).", total))
        return bank
    end
    return nil
end

function YF29Audio.play(soundKey, plane, attachComp, sockName, volume, pitch, isTransform)
    if not is_valid(plane) then
        return nil
    end
    local bank = YF29Audio.ensure_plane_bank(plane)
    if bank == nil then
        return nil
    end
    local list = bank[soundKey]
    if type(list) ~= "table" or #list == 0 then
        return nil
    end
    if isTransform then
        if soundKey == "transformF2G" or soundKey == "transformG2B" or soundKey == "transformB2F" then
            for _, otherKey in ipairs({ "transformF2G", "transformG2B", "transformB2F" }) do
                if otherKey ~= soundKey then
                    local otherList = bank[otherKey]
                    if type(otherList) == "table" and is_valid(otherList[1]) then
                        pcall(YF29Audio._stop_audio_comp, otherList[1])
                    end
                end
            end
        else
            local otherKey = (soundKey == "transformDeploy") and "transformStow" or "transformDeploy"
            local otherList = bank[otherKey]
            if type(otherList) == "table" and is_valid(otherList[1]) then
                pcall(YF29Audio._stop_audio_comp, otherList[1])
            end
        end
    end
    local comp = nil
    if soundKey == "gunBeam" then
        bank.gunIdx = (bank.gunIdx % #list) + 1
        comp = list[bank.gunIdx]
    elseif soundKey == "emlbFire" then
        bank.emlbIdx = (bank.emlbIdx % #list) + 1
        comp = list[bank.emlbIdx]
    else
        comp = list[1]
    end
    if not is_valid(comp) then
        return nil
    end
    local vol = volume or 0.60
    local pit = pitch or 1.0
    -- Always Stop() before Play(0.0) on persistent streamed BinkAudio voices so rapid re-triggers never silently no-op
    pcall(YF29Audio._stop_audio_comp, comp)
    pcall(YF29Audio._play_audio_comp, comp, vol, pit)
    if not YF29Audio.playLogDone[soundKey] then
        YF29Audio.playLogDone[soundKey] = true
        local sw = YF29Audio.sounds[soundKey]
        log(string.format(
            "YF-29 Persistent Audio Played [%s]: asset=%s voices=%d vol=%.2f pitch=%.2f",
            soundKey,
            is_valid(sw) and (get_full_name(sw):match("([^%.]+)$") or soundKey) or soundKey,
            #list,
            vol,
            pit
        ))
    end
    return comp
end

function YF29Audio.play_gun(plane, now)
    if now < YF29Audio.nextGunClock then
        return
    end
    YF29Audio.nextGunClock = now + YF29Audio.gunInterval
    local body = is_valid(plane) and (safe_get(plane, "PlaneBodyMesh") or safe_get(plane, "RootComponent")) or nil
    local pitch = 0.96 + (math.random() * 0.08)
    YF29Audio.play("gunBeam", plane, body, "SOC_Gun_01", 0.52, pitch, false)
end

function YF29Audio._get_addr(obj)
    return obj:GetAddress()
end

function YF29Audio.get_safe_addr(obj)
    if obj == nil then
        return 0
    end
    local ok, addr = pcall(YF29Audio._get_addr, obj)
    if ok and type(addr) == "number" and addr > 0x10000 then
        return addr
    end
    return 0
end

function YF29Audio.clear_retained_classes()
    for k in pairs(retainedClasses) do
        retainedClasses[k] = nil
    end
    YF29Audio.lastBoundCdoAddr = nil
    YF29Audio.lastBoundCdoClock = 0.0
end

function YF29Audio._get_actor_loc(actor)
    return actor:K2_GetActorLocation()
end

function YF29Audio._read_arr_num(arr)
    return arr:GetArrayNum()
end

function YF29Audio._read_arr_elem(arr, idx)
    return arr[idx]
end

function YF29Audio._read_bullet_state(b)
    if b:IsActorBeingDestroyed() then
        return false, nil, true
    end
    local dead = b:IsDestroyed()
    local hid = (b.bHidden == true)
    if dead or hid then
        return false, nil, false
    end
    return true, b:K2_GetActorLocation(), false
end

function YF29Audio._is_plane_live_combat(plane)
    if not is_valid(plane) then
        return false
    end
    if plane:IsActorBeingDestroyed() then
        return false
    end
    if plane.bIsReplayMode == true then
        return false
    end
    if plane:IsPlayerControlled() ~= true then
        return false
    end
    if plane:IsLocallyControlled() ~= true then
        return false
    end
    if plane:IsCinematicMode() == true then
        return false
    end
    if plane:IsAlive() ~= true then
        return false
    end
    local gs = YF29Audio.get_gameplay_statics()
    if is_valid(gs) and gs:IsGamePaused(plane) == true then
        return false
    end
    return true
end

function YF29Audio.clear_transient_pools()
    YF29Audio.stop_bank()
    YF29Audio.gunPending = false
    YF29Audio.poolOwnerAddr = nil
    YF29Audio.poolActAddr = nil
    YF29Audio.activeScanInit = false
    YF29Audio.nextGunFallbackScanClock = 0.0
    for k in pairs(YF29Audio.gunPool) do YF29Audio.gunPool[k] = nil end
    for k in pairs(YF29Audio.gunPoolLastSeen) do YF29Audio.gunPoolLastSeen[k] = nil end
    for k in pairs(YF29Audio.emlbPool) do YF29Audio.emlbPool[k] = nil end
    for k in pairs(YF29Audio.emlbPoolLastSeen) do YF29Audio.emlbPoolLastSeen[k] = nil end
    for k in pairs(YF29Audio.prevGunAddrs) do YF29Audio.prevGunAddrs[k] = nil end
    for k in pairs(YF29Audio.curGunAddrs) do YF29Audio.curGunAddrs[k] = nil end
    for k in pairs(YF29Audio.prevGunD2) do YF29Audio.prevGunD2[k] = nil end
    for k in pairs(YF29Audio.prevEmlbAddrs) do YF29Audio.prevEmlbAddrs[k] = nil end
    for k in pairs(YF29Audio.curEmlbAddrs) do YF29Audio.curEmlbAddrs[k] = nil end
    for k in pairs(YF29Audio.ignoredWeaponAddrs) do YF29Audio.ignoredWeaponAddrs[k] = nil end
    YF29Audio.ignoredWeaponCount = 0
end

function YF29Audio.register_gun_bullet(w, now)
    if not is_valid(w) then
        return
    end
    local okA, addr = pcall(YF29Audio._get_addr, w)
    if okA and addr ~= nil then
        YF29Audio.gunPool[addr] = w
        YF29Audio.gunPoolLastSeen[addr] = now or os.clock()
    end
end

function YF29Audio.register_emlb_bullet(w, now)
    if not is_valid(w) then
        return
    end
    local okA, addr = pcall(YF29Audio._get_addr, w)
    if okA and addr ~= nil then
        YF29Audio.emlbPool[addr] = w
        YF29Audio.emlbPoolLastSeen[addr] = now or os.clock()
    end
end

function YF29Audio.tick_weapon_audio(plane, swp2, now)
    local act = safe_get(plane, "PlayerWeaponActivator")
    if not is_valid(act) then
        YF29Audio.clear_transient_pools()
        return
    end

    -- Bind transient bullet pools strictly to the current live plane & activator; purge immediately on any swap
    local okPA, pAddr = pcall(YF29Audio._get_addr, plane)
    local okAA, aAddr = pcall(YF29Audio._get_addr, act)
    if not (okPA and okAA and pAddr ~= nil and aAddr ~= nil) then
        YF29Audio.clear_transient_pools()
        return
    end
    if YF29Audio.poolOwnerAddr ~= pAddr or YF29Audio.poolActAddr ~= aAddr then
        YF29Audio.clear_transient_pools()
        YF29Audio.poolOwnerAddr = pAddr
        YF29Audio.poolActAddr = aAddr
    end

    local okP, pLoc = pcall(YF29Audio._get_actor_loc, plane)
    if not (okP and pLoc) then
        return
    end

    for k in pairs(YF29Audio.curGunAddrs) do YF29Audio.curGunAddrs[k] = nil end
    for k in pairs(YF29Audio.curEmlbAddrs) do YF29Audio.curEmlbAddrs[k] = nil end

    local triggeredGun = false
    local gunReason = ""
    local triggeredEmlb = false

    -- 1. Consume instant NotifyOnNewObject gun signal (zero ExecuteInGameThread from NotifyOnNewObject!)
    if YF29Audio.gunPending then
        YF29Audio.gunPending = false
        triggeredGun = true
        gunReason = "pending"
    end

    -- 2. Read ONLY ActiveWeapons with O(1) address-cached missile skip (zero per-tick GetFullName() on live missiles!)
    local arr = safe_get(act, "ActiveWeapons")
    if arr ~= nil then
        local okNum, arrNum = pcall(YF29Audio._read_arr_num, arr)
        if okNum and type(arrNum) == "number" and arrNum > 0 then
            local limit = math.min(128, arrNum)
            for i = 1, limit do
                local okW, w = pcall(YF29Audio._read_arr_elem, arr, i)
                if okW and is_valid(w) then
                    local okAddr, addr = pcall(YF29Audio._get_addr, w)
                    if okAddr and addr ~= nil then
                        if YF29Audio.gunPool[addr] ~= nil then
                            YF29Audio.gunPoolLastSeen[addr] = now
                        elseif YF29Audio.emlbPool[addr] ~= nil then
                            YF29Audio.emlbPoolLastSeen[addr] = now
                        elseif not YF29Audio.ignoredWeaponAddrs[addr] then
                            local fn = get_full_name(w)
                            if fn:find("BP_plwp_gun_", 1, true) then
                                YF29Audio.gunPool[addr] = w
                                YF29Audio.gunPoolLastSeen[addr] = now
                            elseif fn:find("BP_plwp_eml_", 1, true) then
                                YF29Audio.emlbPool[addr] = w
                                YF29Audio.emlbPoolLastSeen[addr] = now
                            elseif fn:find("BP_plwp_6aam_", 1, true) or fn:find("BP_plwp_msl_", 1, true) then
                                -- Keep 6AAM / MSL visible for live ActiveWeapons ShotVerify & HitDiag tracking
                            else
                                if YF29Audio.ignoredWeaponCount > 512 then
                                    for k in pairs(YF29Audio.ignoredWeaponAddrs) do YF29Audio.ignoredWeaponAddrs[k] = nil end
                                    YF29Audio.ignoredWeaponCount = 0
                                end
                                YF29Audio.ignoredWeaponAddrs[addr] = true
                                YF29Audio.ignoredWeaponCount = YF29Audio.ignoredWeaponCount + 1
                            end
                        end
                        if (not YF29Audio.ignoredWeaponAddrs[addr]) and type(YF29Aim.register_and_verify_active_shot) == "function" then
                            YF29Aim.register_and_verify_active_shot(w, plane)
                        end
                    end
                end
            end
        end
    end

    -- 3. Continuous GUN detection across live pooled BP_plwp_gun_* actors.
    --    NEVER evict idle pooled bullets via a short TTL: AC8 object-pools BP_plwp_gun_x1 actors across the
    --    entire mission, so NotifyOnNewObject only fires on the very first burst! Only remove if invalid or destroying.
    --    (Map transitions / death / non-combat states still wipe gunPool cleanly via clear_transient_pools().)
    local poolCount = 0
    local activeGunCount = 0
    local minActiveD2 = 1e20
    for addr, b in pairs(YF29Audio.gunPool) do
        if not is_valid(b) then
            YF29Audio.gunPool[addr] = nil
            YF29Audio.gunPoolLastSeen[addr] = nil
            YF29Audio.prevGunD2[addr] = nil
        else
            local okState, alive, bLoc, beingDestroyed = pcall(YF29Audio._read_bullet_state, b)
            if (not okState) or beingDestroyed then
                YF29Audio.gunPool[addr] = nil
                YF29Audio.gunPoolLastSeen[addr] = nil
                YF29Audio.prevGunD2[addr] = nil
            else
                poolCount = poolCount + 1
                if alive and bLoc then
                    YF29Audio.gunPoolLastSeen[addr] = now
                    activeGunCount = activeGunCount + 1
                    YF29Audio.curGunAddrs[addr] = true
                    local dx = bLoc.X - pLoc.X
                    local dy = bLoc.Y - pLoc.Y
                    local dz = bLoc.Z - pLoc.Z
                    local d2 = (dx * dx) + (dy * dy) + (dz * dz)
                    if d2 < minActiveD2 then
                        minActiveD2 = d2
                    end
                    local prevD2 = YF29Audio.prevGunD2[addr]
                    YF29Audio.prevGunD2[addr] = d2
                    -- Detect pooled bullet recycled back to gunpod muzzle even without an intervening bHidden frame
                    local snappedBack = (prevD2 ~= nil) and (d2 < (prevD2 - 25000.0)) and (d2 <= 640000000.0)
                    local moved = (prevD2 == nil) or (math.abs(d2 - prevD2) > 40000.0)
                    local isFreshGun = (YF29Audio.activeScanInit and (not YF29Audio.prevGunAddrs[addr])) or snappedBack or (prevD2 == nil and d2 <= 25000000.0)
                    if isFreshGun and d2 <= 625000000.0 and YF29Audio.transformMod ~= nil and YF29Audio.transformMod.is_transformed() then
                        pcall(YF29Audio.transformMod.reaim_gun_bullet, b, plane, now)
                    end
                    if (not triggeredGun) and YF29Audio.activeScanInit and (not YF29Audio.prevGunAddrs[addr]) then
                        triggeredGun = true
                        gunReason = "newActive"
                    elseif (not triggeredGun) and snappedBack then
                        triggeredGun = true
                        gunReason = "recycled"
                    elseif (not triggeredGun) and moved and d2 >= 2500.0 and d2 <= 640000000.0 then
                        triggeredGun = true
                        gunReason = "proximity"
                    end
                else
                    YF29Audio.prevGunD2[addr] = nil
                end
            end
        end
    end

    -- NOTE: Never run periodic FindAllOf("LiveBullet") here! In UE4SS v4 without FUObjectHashTables,
    -- FindAllOf linearly scans the entire GUObjectArray (hundreds of thousands of UObjects) on GameThread,
    -- causing severe periodic hitches. Gun/EMLB actors already register via NotifyOnNewObject & ActiveWeapons!

    -- 4. Recycled EMLB shot detection (same lifetime retention without premature 4s TTL eviction)
    --    CRITICAL: AC8 object-pools BP_plwp_eml_x3_C actors across the mission, so shots after initial pool allocation
    --    NEVER trigger NotifyOnNewObject! Immediately re-aim any newly activated pooled EMLB projectile here as well.
    local newlyActiveEmlb = nil
    for addr, eb in pairs(YF29Audio.emlbPool) do
        if not is_valid(eb) then
            YF29Audio.emlbPool[addr] = nil
            YF29Audio.emlbPoolLastSeen[addr] = nil
            YF29Aim.lastPoolReaimClock[addr] = nil
        else
            local okState, alive, _, beingDestroyed = pcall(YF29Audio._read_bullet_state, eb)
            if (not okState) or beingDestroyed then
                YF29Audio.emlbPool[addr] = nil
                YF29Audio.emlbPoolLastSeen[addr] = nil
                YF29Aim.lastPoolReaimClock[addr] = nil
            elseif alive then
                YF29Audio.emlbPoolLastSeen[addr] = now
                YF29Audio.curEmlbAddrs[addr] = true
                if YF29Audio.activeScanInit and (not YF29Audio.prevEmlbAddrs[addr]) then
                    triggeredEmlb = true
                    newlyActiveEmlb = eb
                end
            end
        end
    end

    if triggeredGun then
        if YF29Audio.gunPoolLogCount < 4 then
            YF29Audio.gunPoolLogCount = YF29Audio.gunPoolLogCount + 1
            local minM = (minActiveD2 < 1e19) and (math.sqrt(minActiveD2) / 100.0) or -1.0
            log(string.format(
                "YF-29 GUN Trigger #%d: via=%s pool=%d active=%d minDist=%.1fm",
                YF29Audio.gunPoolLogCount, gunReason, poolCount, activeGunCount, minM
            ))
            if YF29Audio.gunPoolLogCount == 1 and is_valid(retainedGunMuzzleNiagara) then
                local liveSwapped = YF29Audio.patch_live_gun_muzzle_niagara_comps(retainedGunMuzzleNiagara)
                if liveSwapped > 0 then
                    log(string.format("Swapped %d lazily-created live GUN muzzle NiagaraComponent(s) on first trigger.", liveSwapped))
                end
            end
        end
        if YF29Audio.transformMod ~= nil and type(YF29Audio.transformMod.notify_gun_fired) == "function" then
            pcall(YF29Audio.transformMod.notify_gun_fired, now, plane)
        end
        YF29Audio.play_gun(plane, now)
    end
    if triggeredEmlb then
        emlbBarrelIndex = (emlbBarrelIndex % 2) + 1
        local barrel = EMLB_MUZZLE_LOCAL[emlbBarrelIndex]
        if is_valid(newlyActiveEmlb) and type(YF29Aim.reaim_emlb_shot) == "function" then
            YF29Aim.reaim_emlb_shot(newlyActiveEmlb, plane, swp2, barrel, "pool")
        end
        YF29Audio.play_emlb(plane, swp2, barrel.sock, now)
    end

    YF29Audio.prevGunAddrs, YF29Audio.curGunAddrs = YF29Audio.curGunAddrs, YF29Audio.prevGunAddrs
    YF29Audio.prevEmlbAddrs, YF29Audio.curEmlbAddrs = YF29Audio.curEmlbAddrs, YF29Audio.prevEmlbAddrs
    YF29Audio.activeScanInit = true
end

function YF29Audio.play_pending_gun()
    YF29Audio.gunQueued = false
    if mapTransitionPaused or not yf29Active then
        return
    end
    local plane = is_valid(cachedYf29Plane) and cachedYf29Plane or find_live_yf29_plane()
    if not is_valid(plane) then
        return
    end
    YF29Audio.play_gun(plane, os.clock())
end

function YF29Audio.play_emlb(plane, swp2, sockName, now)
    if now < YF29Audio.nextEmlbClock then
        return
    end
    YF29Audio.nextEmlbClock = now + YF29Audio.emlbInterval
    local isRep = false
    if is_valid(plane) then
        pcall(function() isRep = (plane.bIsReplayMode == true) end)
    end
    if (not isRep) and YF29Audio.transformMod ~= nil and type(YF29Audio.transformMod.notify_emlb_fired) == "function" then
        pcall(YF29Audio.transformMod.notify_emlb_fired, now)
    end
    local comp = is_valid(swp2) and swp2 or (is_valid(plane) and (safe_get(plane, "PlaneBodyMesh") or safe_get(plane, "RootComponent")) or nil)
    local pitch = 0.96 + (math.random() * 0.08)
    YF29Audio.play("emlbFire", plane, comp, sockName or "SOC_Swp_2001", 0.62, pitch, false)
end

function YF29Audio.clear_uobject_prop(obj, propName)
    if not is_valid(obj) then
        return false
    end
    local cur = safe_get(obj, propName)
    if not is_valid(cur) then
        return false
    end
    if safe_set(obj, propName, nil) then
        if not is_valid(safe_get(obj, propName)) then
            return true
        end
    end
    if type(CreateInvalidObject) == "function" then
        local okInv, inv = pcall(CreateInvalidObject)
        if okInv and inv ~= nil and safe_set(obj, propName, inv) then
            if not is_valid(safe_get(obj, propName)) then
                return true
            end
        end
    end
    return false
end

function YF29Audio._hide_comp_tree(comp)
    comp:SetHiddenInGame(true, true)
    comp:SetVisibility(false, true)
end

function YF29Audio._show_comp_tree(comp)
    comp:SetHiddenInGame(false, true)
    comp:SetVisibility(true, true)
end

function YF29Audio._is_comp_visible(comp)
    return comp:IsVisible() == true
end

function YF29Audio._get_comp_mat0(comp)
    return comp:GetMaterial(0)
end

-- In-flight Emissive Keep-Alive for YF-29 M30 Navigation Lights, Fold Quartz & Nose Crystals.
-- AC8's combat flight controller zeroes Ctrl_All_Emissive / Ctrl_NavigationEmissive on aircraft MIDs
-- when transitioning from Hangar to combat mission; this 4Hz keep-alive restores them on YF-29 only.
local FN_CTRL_ALL_EMISSIVE = nil
local FN_CTRL_NAV_EMISSIVE = nil
local FN_NAV_EMISSIVE_INT  = nil
local emissiveDiagLogged   = false
local cachedMpcEmissive    = nil
local cachedKismetMatLib   = nil

function YF29Audio.sync_emissive_lights(plane)
    if not is_valid(plane) then
        return
    end
    local body = safe_get(plane, "PlaneBodyMesh")
    if not is_valid(body) then
        return
    end
    if FN_CTRL_ALL_EMISSIVE == nil then
        FN_CTRL_ALL_EMISSIVE = FName("Ctrl_All_Emissive")
        FN_CTRL_NAV_EMISSIVE = FName("Ctrl_NavigationEmissive")
        FN_NAV_EMISSIVE_INT  = FName("Navigation_Emissive_Intensity")
    end

    local okNum, numMats = pcall(function() return body:GetNumMaterials() end)
    if not okNum or type(numMats) ~= "number" or numMats <= 0 then
        return
    end

    local logDiag = not emissiveDiagLogged
    local diagParts = logDiag and {} or nil
    local touched = 0

    -- First read/clamp MPC_MEC_EmissiveControl.Navigation_Emissive_Intensity:
    -- On stealth night missions AC8 sets MPC_NavInt=0.0; lifting it gently to 0.05 (instead of 1.0)
    -- keeps AI jets from turning into blinding suns while letting YF-29 hit exact calibrated nit targets!
    local effMpc = 1.0
    pcall(function()
        if not is_valid(cachedMpcEmissive) then
            cachedMpcEmissive = StaticFindObject("/Game/Base/Material/MPC/MPC_MEC_EmissiveControl.MPC_MEC_EmissiveControl")
        end
        if not is_valid(cachedKismetMatLib) then
            cachedKismetMatLib = StaticFindObject("/Script/Engine.Default__KismetMaterialLibrary")
        end
        if is_valid(cachedMpcEmissive) and is_valid(cachedKismetMatLib) then
            local mpcVal = cachedKismetMatLib:GetScalarParameterValue(plane, cachedMpcEmissive, FN_NAV_EMISSIVE_INT)
            if logDiag then
                diagParts[#diagParts + 1] = string.format("MPC_NavInt=%s", tostring(mpcVal))
            end
            if type(mpcVal) == "number" then
                if mpcVal < 0.05 then
                    cachedKismetMatLib:SetScalarParameterValue(plane, cachedMpcEmissive, FN_NAV_EMISSIVE_INT, 0.05)
                    effMpc = 0.05
                else
                    effMpc = mpcVal
                end
            end
        end
    end)

    for idx = 0, math.min(numMats - 1, 15) do
        local okM, mat = pcall(function() return body:GetMaterial(idx) end)
        if okM and is_valid(mat) then
            local mname = get_full_name(mat)
            local targetNits = nil
            if mname:find("MI_YF29_M30_BodyLight", 1, true) ~= nil then
                targetNits = 45.0   -- Crisp tailtip nav beacons (~45 nits) + subtle dorsal/canopy sensors (~10-16 nits)
            elseif mname:find("MI_YF29_M30_Body", 1, true) ~= nil and mname:find("BodyStatic", 1, true) == nil then
                targetNits = 32.0   -- Rich purple/magenta Fold Quartz crystal glow (~28-32 nits)
            elseif mname:find("MI_YF29_M30_CanopyInner", 1, true) ~= nil then
                targetNits = 22.0   -- v7 3D normal-mapped smoked sapphire crystal (8 nits Hangar -> 22 nits Night Flight)
            elseif mname:find("MI_YF29_M30_NoseLight", 1, true) ~= nil then
                targetNits = 26.0   -- Soft emerald honeycomb crystal glow (~10 nits after linear albedo)
            end

            if targetNits ~= nil then
                local scaledInt = targetNits / effMpc
                if mname:find("MaterialInstanceDynamic", 1, true) == nil then
                    local okD, dyn = pcall(function() return body:CreateDynamicMaterialInstance(idx, mat) end)
                    if okD and is_valid(dyn) then
                        mat = dyn
                    end
                end
                if logDiag then
                    diagParts[#diagParts + 1] = string.format("slot%d(%.0f nits -> int=%.0f)", idx, targetNits, scaledInt)
                end
                pcall(function()
                    mat:SetScalarParameterValue(FN_CTRL_ALL_EMISSIVE, 1.0)
                    mat:SetScalarParameterValue(FN_CTRL_NAV_EMISSIVE, 1.0)
                    mat:SetScalarParameterValue(FN_NAV_EMISSIVE_INT, scaledInt)
                end)
                touched = touched + 1
            end
        end
    end

    if logDiag and touched > 0 then
        emissiveDiagLogged = true
        log("YF-29 In-Flight Emissive Keep-Alive armed (effMpc=" .. string.format("%.3f", effMpc) .. "): " .. table.concat(diagParts, " "))
    end
end

function YF29Audio.sync_landing_gear_cover(plane, force)
    if not is_valid(plane) then
        return
    end
    local now = os.clock()
    if (not force) and now < YF29Aim.nextGearSyncClock then
        return
    end
    YF29Aim.nextGearSyncClock = now + 0.25

    -- Keep YF-29 tail nav lights, Fold Quartz, and nose crystals lit throughout combat flight
    YF29Audio.sync_emissive_lights(plane)

    -- While transformed in G/B form (including G/B Landing Mode), keep donor gear meshes suppressed!
    if YF29Audio.transformMod ~= nil and YF29Audio.transformMod.is_transformed() then
        return
    end

    local gearOn = safe_get(plane, "LandingGearOnMesh")
    local gearOff = safe_get(plane, "LandingGearOffMesh")
    if not is_valid(gearOff) then
        return
    end

    local onVis = false
    local onHidden = true
    if is_valid(gearOn) then
        local okV, v = pcall(YF29Audio._is_comp_visible, gearOn)
        onVis = (okV and v == true)
        onHidden = (safe_get(gearOn, "bHiddenInGame") == true)
    end
    local gearDown = onVis and (not onHidden)

    if gearDown ~= YF29Audio.lastGearOnVis then
        YF29Audio.lastGearOnVis = gearDown
        if YF29Audio.gearLogCount < 8 then
            YF29Audio.gearLogCount = YF29Audio.gearLogCount + 1
            local offVis = false
            local okOV, ov = pcall(YF29Audio._is_comp_visible, gearOff)
            if okOV then offVis = ov end
            local offHidden = (safe_get(gearOff, "bHiddenInGame") == true)
            local offMesh = get_full_name(safe_get(gearOff, "StaticMesh"))
            local okOM, om = pcall(YF29Audio._get_comp_mat0, gearOff)
            local offMat = (okOM and is_valid(om)) and get_full_name(om) or ""
            local animName = ""
            if is_valid(gearOn) then
                pcall(function() animName = get_full_name(gearOn:GetAnimInstance()) end)
            end
            log(string.format(
                "LandingGear sync #%d: gearDown=%s (onVis=%s onHid=%s) gearOff(vis=%s hid=%s mesh=%s mat0=%s) anim=%s",
                YF29Audio.gearLogCount, tostring(gearDown), tostring(onVis), tostring(onHidden),
                tostring(offVis), tostring(offHidden), offMesh, offMat, animName
            ))
        end
        if gearDown then
            pcall(YF29Audio._hide_comp_tree, gearOff)
        else
            pcall(YF29Audio._show_comp_tree, gearOff)
        end
    end

    if not gearDown then
        -- Guard against AC8 skin system overwriting LandingGearOffMesh slot 0 with jet-black vanilla Su-47 skin
        local okM, m0 = pcall(YF29Audio._get_comp_mat0, gearOff)
        local curMat = (okM and is_valid(m0)) and get_full_name(m0) or ""
        if curMat ~= "" and curMat:find("MI_YF29_M30_Body", 1, true) == nil then
            local refOff = safe_get(plane, "RefuelOffMesh")
            if is_valid(refOff) then
                local okRM, bodyMat = pcall(YF29Audio._get_comp_mat0, refOff)
                if okRM and is_valid(bodyMat) then
                    pcall(function() gearOff:SetMaterial(0, bodyMat) end)
                end
            end
        end
    end
end

function YF29Audio.enforce_hidden_mounts(plane)
    if not is_valid(plane) then
        return
    end
    local names = YF29Audio.hiddenMountNames
    for i = 1, #names do
        local comp = safe_get(plane, names[i])
        if is_valid(comp) then
            pcall(YF29Audio._hide_comp_tree, comp)
        end
    end
    YF29Audio.sync_landing_gear_cover(plane)
end

function YF29Audio.reset_for_map()
    YF29Audio.stop_bank()
    YF29Audio.bank = nil
    YF29Audio.bankOwnerAddr = nil
    YF29Audio.nextGunClock = 0.0
    YF29Audio.nextEmlbClock = 0.0
    YF29Audio.nextMountHideClock = 0.0
    YF29Audio.wasNonCombat = false
    YF29Audio.gunPoolLogCount = 0
    YF29Audio.tickErrLogged = false
    YF29Audio.lastGearOnVis = nil
    YF29Audio.gearLogCount = 0
    YF29Audio.inHangarMenu = false
    YF29Audio.visualPlanes = {}
    YF29Audio.nextNonCombatEmissiveClock = 0.0
    YF29Audio.nextReplayVfxClock = 0.0
    YF29Audio.nextReplayPlaneScanClock = 0.0
    YF29Audio.replayEmlbHoldUntil = 0.0
    YF29Audio.replayEmlbTargetPitch = 0.0
    YF29Audio.replayEmlbTargetYaw = 0.0
    YF29Audio.replayTurretAlpha = 0.0
    YF29Audio.replayTurretYaw = 0.0
    YF29Audio.replayTurretPitch = 0.0
    YF29Audio.replayLastTickClock = 0.0
    YF29Audio.replayLogDone = false
    YF29Audio.replayStowedAddr = 0
    YF29Audio.replayGunPool = {}
    YF29Audio.replayEmlbPool = {}
    YF29Audio.replayPrevGunAddrs = {}
    YF29Audio.replayCurGunAddrs = {}
    YF29Audio.replayPrevGunD2 = {}
    YF29Audio.replayPrevEmlbAddrs = {}
    YF29Audio.replayCurEmlbAddrs = {}
    YF29Audio.replayScanInit = false
    YF29Audio.replayLastPlanePos = nil
    YF29Audio.replayStillFrames = 0
    YF29Audio.replayAudioPaused = false
    YF29Audio.replayGunAudioLogCount = 0
    YF29Audio.replayEmlbAudioLogCount = 0
    YF29Audio.clear_transient_pools()
end

YF29Audio.visualPlanes = YF29Audio.visualPlanes or {}
YF29Audio.nextNonCombatEmissiveClock = 0.0
YF29Audio.nextReplayVfxClock = 0.0
YF29Audio.nextReplayPlaneScanClock = 0.0
YF29Audio.replayEmlbHoldUntil = 0.0
YF29Audio.replayEmlbTargetPitch = 0.0
YF29Audio.replayEmlbTargetYaw = 0.0
YF29Audio.replayTurretAlpha = 0.0
YF29Audio.replayTurretYaw = 0.0
YF29Audio.replayTurretPitch = 0.0
YF29Audio.replayLastTickClock = 0.0
YF29Audio.replayLogDone = false
YF29Audio.replayStowedAddr = 0
YF29Audio.replayGunPool = YF29Audio.replayGunPool or {}
YF29Audio.replayEmlbPool = YF29Audio.replayEmlbPool or {}
YF29Audio.replayPrevGunAddrs = YF29Audio.replayPrevGunAddrs or {}
YF29Audio.replayCurGunAddrs = YF29Audio.replayCurGunAddrs or {}
YF29Audio.replayPrevGunD2 = YF29Audio.replayPrevGunD2 or {}
YF29Audio.replayPrevEmlbAddrs = YF29Audio.replayPrevEmlbAddrs or {}
YF29Audio.replayCurEmlbAddrs = YF29Audio.replayCurEmlbAddrs or {}
YF29Audio.replayScanInit = false
YF29Audio.replayLastPlanePos = nil
YF29Audio.replayStillFrames = 0
YF29Audio.replayAudioPaused = false
YF29Audio.replayGunAudioLogCount = 0
YF29Audio.replayEmlbAudioLogCount = 0

function YF29Audio.register_visual_plane(plane)
    if not is_valid(plane) then
        return
    end
    local addr = YF29Audio.get_safe_addr(plane)
    if addr ~= 0 then
        YF29Audio.visualPlanes[addr] = plane
    end
end

function YF29Audio.find_active_replay_plane()
    for addr, p in pairs(YF29Audio.visualPlanes) do
        if not is_valid(p) then
            YF29Audio.visualPlanes[addr] = nil
        else
            local okD, dest = pcall(function() return p:IsActorBeingDestroyed() end)
            if (not okD) or dest then
                YF29Audio.visualPlanes[addr] = nil
            else
                local isRep = false
                pcall(function() isRep = (p.bIsReplayMode == true) end)
                if isRep then
                    return p
                end
            end
        end
    end
    return nil
end

function YF29Audio.notify_replay_emlb_shot(shotObj, now)
    local rp = YF29Audio.find_active_replay_plane()
    if not is_valid(rp) then
        return
    end
    now = now or os.clock()
    YF29Audio.replayEmlbHoldUntil = now + 4.5
    -- Compute replayed beam direction in replay plane local space so SWP2 tracks the actual replayed beam!
    if is_valid(shotObj) then
        pcall(function()
            local bFwd = shotObj:GetActorForwardVector()
            local pFwd = rp:GetActorForwardVector()
            local pRgt = rp:GetActorRightVector()
            local pUp  = rp:GetActorUpVector()
            if bFwd and pFwd and pRgt and pUp then
                local lf = bFwd.X * pFwd.X + bFwd.Y * pFwd.Y + bFwd.Z * pFwd.Z
                local lr = bFwd.X * pRgt.X + bFwd.Y * pRgt.Y + bFwd.Z * pRgt.Z
                local lu = bFwd.X * pUp.X  + bFwd.Y * pUp.Y  + bFwd.Z * pUp.Z
                local horiz = math.sqrt(lf * lf + lr * lr)
                local fnAtan2 = math.atan2 or math.atan
                local pitchDeg = math.deg(fnAtan2(lu, math.max(horiz, 1e-4)))
                local yawDeg = math.deg(fnAtan2(lr, lf))
                YF29Audio.replayEmlbTargetPitch = math.max(-22.0, math.min(85.0, pitchDeg))
                YF29Audio.replayEmlbTargetYaw = yawDeg
            end
        end)
    end
end

function YF29Audio.tick_replay_weapon_audio(replayPlane, swp2, now)
    if not is_valid(replayPlane) then
        YF29Audio.replayAudioPaused = true
        return
    end

    -- Detect replay pause via GlobalTimeDilation or frozen aircraft position so audio never loops while paused
    local timeDilation = 1.0
    pcall(function()
        local gs = YF29Audio.get_gameplay_statics()
        if is_valid(gs) then
            local td = gs:GetGlobalTimeDilation(replayPlane)
            if type(td) == "number" then
                timeDilation = td
            end
        end
    end)

    local okP, pLoc = pcall(YF29Audio._get_actor_loc, replayPlane)
    if not (okP and pLoc) then
        YF29Audio.replayAudioPaused = true
        return
    end

    local movedPlane = true
    local lp = YF29Audio.replayLastPlanePos
    if lp ~= nil then
        local dx = pLoc.X - lp.X
        local dy = pLoc.Y - lp.Y
        local dz = pLoc.Z - lp.Z
        if (dx * dx + dy * dy + dz * dz) < 1.0 then
            YF29Audio.replayStillFrames = YF29Audio.replayStillFrames + 1
            if YF29Audio.replayStillFrames >= 4 then
                movedPlane = false
            end
        else
            YF29Audio.replayStillFrames = 0
        end
    end
    YF29Audio.replayLastPlanePos = { X = pLoc.X, Y = pLoc.Y, Z = pLoc.Z }

    if timeDilation < 0.05 or (not movedPlane) then
        YF29Audio.replayAudioPaused = true
        return
    end
    YF29Audio.replayAudioPaused = false

    -- Discover active replay GUN & EMLB projectiles from PlayerWeaponActivator.ActiveWeapons
    local rpAct = safe_get(replayPlane, "PlayerWeaponActivator")
    if is_valid(rpAct) then
        local arr = safe_get(rpAct, "ActiveWeapons")
        if arr ~= nil then
            local okN, cnt = pcall(YF29Audio._read_arr_num, arr)
            if okN and type(cnt) == "number" and cnt > 0 then
                for i = 1, math.min(64, cnt) do
                    local okE, w = pcall(YF29Audio._read_arr_elem, arr, i)
                    if okE and is_valid(w) then
                        local wAddr = YF29Audio.get_safe_addr(w)
                        if wAddr ~= 0 then
                            if YF29Audio.replayGunPool[wAddr] == nil and YF29Audio.replayEmlbPool[wAddr] == nil then
                                local wid = safe_get(w, "WeaponID")
                                if wid == WID_EMLB then
                                    YF29Audio.replayEmlbPool[wAddr] = w
                                elseif wid == WID_MG then
                                    YF29Audio.replayGunPool[wAddr] = w
                                else
                                    local fn = get_full_name(w):lower()
                                    if fn:find("bp_plwp_eml_", 1, true) then
                                        YF29Audio.replayEmlbPool[wAddr] = w
                                    elseif fn:find("bp_plwp_gun_", 1, true) then
                                        YF29Audio.replayGunPool[wAddr] = w
                                    end
                                end
                            end
                        end
                    end
                end
            end
        end
    end

    for k in pairs(YF29Audio.replayCurGunAddrs) do YF29Audio.replayCurGunAddrs[k] = nil end
    for k in pairs(YF29Audio.replayCurEmlbAddrs) do YF29Audio.replayCurEmlbAddrs[k] = nil end

    local triggeredGun = false
    for addr, b in pairs(YF29Audio.replayGunPool) do
        if not is_valid(b) then
            YF29Audio.replayGunPool[addr] = nil
            YF29Audio.replayPrevGunD2[addr] = nil
        else
            local okS, alive, bLoc, beingDest = pcall(YF29Audio._read_bullet_state, b)
            if (not okS) or beingDest then
                YF29Audio.replayGunPool[addr] = nil
                YF29Audio.replayPrevGunD2[addr] = nil
            elseif alive and bLoc then
                YF29Audio.replayCurGunAddrs[addr] = true
                local dx = bLoc.X - pLoc.X
                local dy = bLoc.Y - pLoc.Y
                local dz = bLoc.Z - pLoc.Z
                local d2 = dx * dx + dy * dy + dz * dz
                local prevD2 = YF29Audio.replayPrevGunD2[addr]
                YF29Audio.replayPrevGunD2[addr] = d2
                local snappedBack = (prevD2 ~= nil) and (d2 < (prevD2 - 25000.0)) and (d2 <= 640000000.0)
                local moved = (prevD2 ~= nil) and (math.abs(d2 - prevD2) > 40000.0)
                if (not triggeredGun) and YF29Audio.replayScanInit and (not YF29Audio.replayPrevGunAddrs[addr]) then
                    triggeredGun = true
                elseif (not triggeredGun) and snappedBack then
                    triggeredGun = true
                elseif (not triggeredGun) and moved and d2 >= 2500.0 and d2 <= 640000000.0 then
                    triggeredGun = true
                end
            else
                YF29Audio.replayPrevGunD2[addr] = nil
            end
        end
    end

    local triggeredEmlb = false
    for addr, eb in pairs(YF29Audio.replayEmlbPool) do
        if not is_valid(eb) then
            YF29Audio.replayEmlbPool[addr] = nil
        else
            local okS, alive, _, beingDest = pcall(YF29Audio._read_bullet_state, eb)
            if (not okS) or beingDest then
                YF29Audio.replayEmlbPool[addr] = nil
            elseif alive then
                YF29Audio.replayCurEmlbAddrs[addr] = true
                YF29Audio.notify_replay_emlb_shot(eb, now)
                if YF29Audio.replayScanInit and (not YF29Audio.replayPrevEmlbAddrs[addr]) then
                    triggeredEmlb = true
                end
            end
        end
    end

    if triggeredGun then
        YF29Audio.play_gun(replayPlane, now)
        if YF29Audio.replayGunAudioLogCount < 3 then
            YF29Audio.replayGunAudioLogCount = YF29Audio.replayGunAudioLogCount + 1
            log(string.format("YF-29 Replay GUN Audio Trigger #%d", YF29Audio.replayGunAudioLogCount))
        end
    end
    if triggeredEmlb then
        emlbBarrelIndex = (emlbBarrelIndex % 2) + 1
        local barrel = EMLB_MUZZLE_LOCAL[emlbBarrelIndex]
        YF29Audio.play_emlb(replayPlane, swp2, barrel.sock, now)
        if YF29Audio.replayEmlbAudioLogCount < 3 then
            YF29Audio.replayEmlbAudioLogCount = YF29Audio.replayEmlbAudioLogCount + 1
            log(string.format("YF-29 Replay EMLB Audio Trigger #%d", YF29Audio.replayEmlbAudioLogCount))
        end
    end

    YF29Audio.replayPrevGunAddrs, YF29Audio.replayCurGunAddrs = YF29Audio.replayCurGunAddrs, YF29Audio.replayPrevGunAddrs
    YF29Audio.replayPrevEmlbAddrs, YF29Audio.replayCurEmlbAddrs = YF29Audio.replayCurEmlbAddrs, YF29Audio.replayPrevEmlbAddrs
    YF29Audio.replayScanInit = true
end

local function preload_all_classes()
    local allReady = is_valid(retainedMicroMissile)
        and is_valid(retainedGunMuzzleNiagara)
        and is_valid(retainedGunHitNiagara)
    for key, _ in pairs(CLASS_PATHS) do
        if not is_valid(retainedClasses[key]) then
            allReady = false
            break
        end
    end
    if allReady then
        for sKey, _ in pairs(YF29Audio.paths) do
            if not is_valid(YF29Audio.sounds[sKey]) then
                allReady = false
                break
            end
        end
    end
    if allReady then
        return
    end
    for key, _ in pairs(CLASS_PATHS) do
        find_class_cached(key, true)
    end
    get_micro_missile_mesh(true)
    get_gun_muzzle_niagara(true)
    get_gun_hit_niagara(true)
    for sKey, _ in pairs(YF29Audio.paths) do
        YF29Audio.get_sound(sKey, true)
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
    if (not force) and YF29Aim.syncedSaveAddr ~= nil then
        -- Already synchronized current campaign save in this session: skip expensive FindAllOf full GUObjectArray scans
        -- during Hangar / Wingman / Standby menu transitions!
        return
    end
    if not force and (now - lastSaveSyncClock) < 8.0 then
        return
    end
    lastSaveSyncClock = now

    local seen = {}
    local function try_save(obj)
        if not is_valid(obj) then
            return
        end
        local addr = YF29Audio.get_safe_addr(obj)
        local key = (addr ~= 0) and tostring(addr) or get_full_name(obj)
        if key == "" or seen[key] then
            return
        end
        seen[key] = true
        sync_campaign_save_game(obj)
        if addr ~= 0 then
            YF29Aim.syncedSaveAddr = addr
        end
    end

    local ok1, saves = pcall(FindAllOf, "LiveCampaignSaveGame")
    if ok1 and type(saves) == "table" then
        for _, s in ipairs(saves) do
            try_save(s)
        end
    end

    if YF29Aim.syncedSaveAddr == nil then
        local ok2, mgrs = pcall(FindAllOf, "LiveSaveDataManager")
        if ok2 and type(mgrs) == "table" then
            for _, m in ipairs(mgrs) do
                try_save(safe_get(m, "CampaignSaveGame"))
            end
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
    local actAddr = YF29Audio.get_safe_addr(activator)
    if actAddr == 0 then
        return false
    end

    local clsMap = {}
    local addrMap = {}
    for _, spec in ipairs(SPW_SLOT_SPEC) do
        local cls = find_class_cached(spec.key, allowLoad)
        local cAddr = YF29Audio.get_safe_addr(cls)
        if (not is_valid(cls)) or cAddr == 0 then
            return false
        end
        clsMap[spec.index] = cls
        addrMap[spec.index] = cAddr
    end

    local ok, changed, writeCount = pcall(function()
        local configs = activator.SpecialWeaponConfigs
        if configs == nil then
            return false, 0
        end
        -- Guard against uninitialized/empty TArray during early object construction
        local okNum, arrNum = pcall(YF29Audio._read_arr_num, configs)
        if (not okNum) or type(arrNum) ~= "number" or arrNum < 3 then
            return false, 0
        end
        local modified = false
        local writes = 0
        for _, spec in ipairs(SPW_SLOT_SPEC) do
            local entry = configs[spec.index]
            if entry ~= nil then
                -- NEVER call GetFullName() or dereference curCls: compare strictly by raw UClass address!
                -- NEVER write SpWeaponID: BP_su47 SpecialWeaponConfigs only serializes WeaponClass + SocketPrefix,
                -- and writing SpWeaponID alongside WeaponClass correlated directly with UE4SS v4 GUObjectArray corruption.
                local curAddr = YF29Audio.get_safe_addr(entry.WeaponClass)
                local expAddr = addrMap[spec.index]
                if curAddr ~= expAddr then
                    entry.WeaponClass = clsMap[spec.index]
                    modified = true
                    writes = writes + 1
                    if YF29Audio.debugBindLog then
                        local afterAddr = YF29Audio.get_safe_addr(entry.WeaponClass)
                        log(string.format(
                            "BindDiag [%s] slot=%d: cur=0x%X -> exp=0x%X (after=0x%X)",
                            tostring(sourceLabel), spec.index, curAddr, expAddr, afterAddr
                        ))
                    end
                end
            end
        end
        return modified, writes
    end)

    if ok and changed then
        log(string.format(
            "Bound SpecialWeaponConfigs[1..3] (WeaponClass-only, writes=%d) on %s (0x%X)",
            tonumber(writeCount) or 0, tostring(sourceLabel), actAddr
        ))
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
        -- Preload lightweight GUN energy Niagara VFX (NS_PLSL_Muzzleflash / NS_UAV_GunHit001) once during archetype
        -- bind so gun CDOs are 100% patched BEFORE PlayerPlane::BeginPlay() ever spawns its muzzle NiagaraComponent!
        if allowLoad then
            if not is_valid(retainedGunMuzzleNiagara) then
                get_gun_muzzle_niagara(true)
            end
            if not is_valid(retainedGunHitNiagara) then
                get_gun_hit_niagara(true)
            end
        end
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
                if safe_get(c, "StaticMesh") == microMesh then
                    return
                end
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

local function apply_swp2_visual_state(plane, swp2, wantDeployed, relZ, pitchDeg, yawDeg, rigPitchDeg, rigYawDeg)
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
    local rpDeg = (rigPitchDeg ~= nil) and rigPitchDeg or pDeg
    local ryDeg = (rigYawDeg ~= nil) and rigYawDeg or yDeg
    if wantDeployed then
        swp2StowedApplied = false
        REUSE_LOC_BOOM.Z = relZ
        REUSE_LOC_SWP2.X = SWP2_GIMBAL_PIVOT.x
        REUSE_LOC_SWP2.Y = SWP2_GIMBAL_PIVOT.y
        REUSE_LOC_SWP2.Z = SWP2_GIMBAL_PIVOT.z + relZ
        REUSE_ROT_SWP2.pitch = pDeg
        REUSE_ROT_SWP2.Pitch = pDeg
        REUSE_ROT_SWP2.Yaw = yDeg
        REUSE_ROT_SWP2.Roll = 0.0
        YF29Aim.rigRot.pitch = rpDeg
        YF29Aim.rigRot.Pitch = rpDeg
        YF29Aim.rigRot.Yaw = ryDeg
        YF29Aim.rigRot.Roll = 0.0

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
        -- Decouple hidden firing rigs SWP4 & SWP6 from visual turret slew lag and -22 deg visual clamp:
        -- point SWP4/SWP6 INSTANTLY at exact unclamped lead angles (rpDeg, ryDeg) so native Frame-0 shots
        -- (both new AND object-pooled!) leave the muzzle sockets already aligned dead-on!
        swp2RigsMoved = true
        for _, rigName in ipairs({ "SWP4", "SWP6" }) do
            local rig = safe_get(plane, rigName)
            if is_valid(rig) then
                pcall(function()
                    rig:SetHiddenInGame(true, true)
                    rig:SetVisibility(false, true)
                    rig:K2_SetRelativeLocation(REUSE_LOC_SWP2, false, {}, true)
                    rig:K2_SetRelativeRotation(YF29Aim.rigRot, false, {}, true)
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
                        rig:SetHiddenInGame(true, true)
                        rig:SetVisibility(false, true)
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
    -- Hide unused Su-47 pylons (LandingGearOffMesh = closed M30 nose gear doors, RefuelOffMesh = stowed pods, RefuelOnMesh = boom, SWP2 = turret head)
    local hideNames = { "SWP1", "SWP3", "SWP4", "SWP5", "SWP6" }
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
    nextHudSearchClock = now + 4.0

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

function YF29Audio.is_6aam_selected(plane)
    local pName = get_full_name(plane)
    if pName:find("Hangar", 1, true) ~= nil then
        return false
    end
    local act = safe_get(plane, "PlayerWeaponActivator")
    if not is_valid(act) or (not ensure_hud_cursor_widgets()) then
        return false
    end
    local vis1 = is_umg_cursor_visible(cachedSel1)
    local vis2 = is_umg_cursor_visible(cachedSel2)
    local sp1Name = get_weapon_name_slot(act, 2):upper()
    local sp2Name = get_weapon_name_slot(act, 3):upper()
    if vis1 and sp1Name:find("6AAM", 1, true) ~= nil then
        return true
    end
    if vis2 and sp2Name:find("6AAM", 1, true) ~= nil then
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

local function is_live_enemy_target(tgt, plane)
    if not (is_valid(tgt) and tgt ~= plane) then
        return false
    end
    local activated = safe_get(tgt, "bIsActivated")
    if activated == false then
        return false
    end
    local hp = safe_get(tgt, "HealthInternal")
    if type(hp) == "number" and hp <= 0 then
        return false
    end
    return true
end

function YF29Aim.is_hangar_or_menu_name(fname)
    if type(fname) ~= "string" or fname == "" then
        return false
    end
    return (fname:find("Hangar", 1, true) ~= nil)
        or (fname:find("MainMenu", 1, true) ~= nil)
        or (fname:find("Title", 1, true) ~= nil)
        or (fname:find("Briefing", 1, true) ~= nil)
        or (fname:find("Standby", 1, true) ~= nil)
        or (fname:find("Squad", 1, true) ~= nil)
        or (fname:find("Wingman", 1, true) ~= nil)
        or (fname:find("Lobby", 1, true) ~= nil)
        or (fname:find("Entry", 1, true) ~= nil)
end

function YF29Aim.is_ingame_mission_name(wName)
    if type(wName) ~= "string" or wName == "" then
        return false
    end
    if YF29Aim.is_hangar_or_menu_name(wName) then
        return false
    end
    return (wName:find("/Ingame/", 1, true) ~= nil)
        or (wName:find("Mission", 1, true) ~= nil)
        or (wName:find("FreeFlight", 1, true) ~= nil)
end

function YF29Aim.schedule_staggered_preload()
    if YF29Aim.preloadScheduled or mapTransitionPaused then
        return
    end
    YF29Aim.preloadScheduled = true
    -- Stage 1 (immediate on /Ingame/ mission map): core 5 combat classes + lightweight GUN energy Niagara VFX
    -- Loading NS_PLSL_Muzzleflash & NS_UAV_GunHit001 in Stage 1 ensures GUN CDOs are patched BEFORE PlayerPlane::BeginPlay!
    for _, key in ipairs({ "sp1", "sp2", "sp3", "gun", "msl" }) do
        find_class_cached(key, true)
    end
    get_gun_muzzle_niagara(true)
    get_gun_hit_niagara(true)
    -- Stage 2 (+140ms): base weapon classes & micro-missile mesh
    ExecuteWithDelay(140, function()
        ExecuteInGameThread(function()
            if mapTransitionPaused or (not YF29Aim.inMissionWorld) then
                YF29Aim.preloadScheduled = false
                return
            end
            for _, key in ipairs({ "sp1Base", "sp2Base", "mslBase", "gunBase", "agmRef" }) do
                find_class_cached(key, true)
            end
            get_micro_missile_mesh(true)
            get_gun_muzzle_niagara(true)
            get_gun_hit_niagara(true)
            if yf29Active then
                enable_yf29_weapon_profiles(false, true)
            end
        end)
    end)
    -- Stage 3 (+320ms): 4 Macross 30 SoundWaves
    ExecuteWithDelay(320, function()
        ExecuteInGameThread(function()
            YF29Aim.preloadScheduled = false
            if mapTransitionPaused or (not YF29Aim.inMissionWorld) then
                return
            end
            for sKey, _ in pairs(YF29Audio.paths) do
                YF29Audio.get_sound(sKey, true)
            end
        end)
    end)
end

function YF29Aim.reset_caches()
    YF29Aim.rawPitch = 0.0
    YF29Aim.rawYaw = 0.0
    YF29Aim.nextGearSyncClock = 0.0
    YF29Aim.preloadScheduled = false
    YF29Aim.emlbAdapters = nil
    YF29Aim.emlbAdapterOwnerAddr = nil
    YF29Aim.emlbAdapterActAddr = nil
    YF29Aim.emlbAdapterEqAddr = nil
    YF29Aim.emlbSocketsDataAddr = nil
    YF29Aim.emlbCfgIdx = nil
    YF29Aim.nextEmlbBindCheckClock = 0.0
    YF29Aim.weaponResumeAt = 0.0
    YF29Aim.wasWeaponsSuspended = false
    YF29Aim.emlbSocketLogDone = false
    YF29Aim.equippedPatchedActAddr = nil
    YF29Aim.equippedPatchedEqAddr = nil
    YF29Aim.equippedPatchedCfgsAddr = nil
    YF29Aim.wpParamLogDone = false
    YF29Aim.turretPitchLogCount = 0
    YF29Aim.planeVelRec = nil
    YF29Aim.lastFiredTarget = nil
    YF29Aim.lastFiredBeforeHp = nil
    YF29Aim.lastFiredMaxHp = nil
    YF29Aim.lastFiredName = ""
    for k in pairs(YF29Aim.shotVerifyCounts) do YF29Aim.shotVerifyCounts[k] = nil end
    for k in pairs(YF29Aim.hitDiagCounts) do YF29Aim.hitDiagCounts[k] = nil end
    for k in pairs(YF29Aim.trackedShots) do YF29Aim.trackedShots[k] = nil end
    for k in pairs(YF29Aim.velCache) do YF29Aim.velCache[k] = nil end
    YF29Aim.velCacheCount = 0
    for k in pairs(YF29Aim.lastPoolReaimClock) do YF29Aim.lastPoolReaimClock[k] = nil end
end

function YF29Aim.read_target_hp(tgt)
    if not is_valid(tgt) then
        return nil, nil
    end
    local hp, maxHp = nil, nil
    pcall(function() hp = tgt:GetHealth() end)
    if hp == nil then
        hp = safe_get(tgt, "HealthInternal")
    end
    pcall(function() maxHp = tgt:GetMaxHealth() end)
    if maxHp == nil then
        maxHp = safe_get(tgt, "MaxHealth")
    end
    return hp, maxHp
end

function YF29Aim.short_actor_name(obj)
    if not is_valid(obj) then
        return "NONE"
    end
    local fn = get_full_name(obj)
    return fn:match("([^%.]+)$") or fn
end

-- Clear AC8 Campaign DT_WeaponSettings override keys (WeaponSettingsId_CSTORY / _ON / _DifficultyMap)
-- so Campaign difficulty lookup NEVER reverts YF-29 damage, AntiShipDamageRate, bIsAntiShip, or 50m ExplosionRadius!
-- Matches XiLadon.lua:180-182 and cleanly snapshots original FName strings for non-YF29 aircraft restoration.
function YF29Aim.clear_weapon_settings_ids(obj, snapKey)
    if not is_valid(obj) then
        return
    end
    if snapKey ~= nil and YF29Aim.weaponSettingsSnapshots[snapKey] == nil then
        local snap = { diffMap = {} }
        pcall(function()
            local cs = obj.WeaponSettingsId_CSTORY
            if cs ~= nil then snap.cstory = cs:ToString() end
        end)
        pcall(function()
            local onId = obj.WeaponSettingsId_ON
            if onId ~= nil then snap.onId = onId:ToString() end
        end)
        pcall(function()
            local dm = obj.WeaponSettingsId_DifficultyMap
            if dm ~= nil then
                dm:ForEach(function(k, v)
                    local kv, vv = k:get(), v:get()
                    if kv ~= nil and vv ~= nil then
                        snap.diffMap[kv] = vv:ToString()
                    end
                end)
            end
        end)
        YF29Aim.weaponSettingsSnapshots[snapKey] = snap
    end
    pcall(function() obj.WeaponSettingsId_CSTORY = FName("None") end)
    pcall(function() obj.WeaponSettingsId_ON = FName("None") end)
    pcall(function()
        local dm = obj.WeaponSettingsId_DifficultyMap
        if dm ~= nil then
            dm:ForEach(function(_, v)
                v:set(FName("None"))
            end)
        end
    end)
end

function YF29Aim.restore_weapon_settings_ids()
    for snapKey, snap in pairs(YF29Aim.weaponSettingsSnapshots) do
        local cdo = get_cdo_for_key(snapKey, false)
        if is_valid(cdo) and type(snap) == "table" then
            if type(snap.cstory) == "string" and snap.cstory ~= "" then
                pcall(function() cdo.WeaponSettingsId_CSTORY = FName(snap.cstory) end)
            end
            if type(snap.onId) == "string" and snap.onId ~= "" then
                pcall(function() cdo.WeaponSettingsId_ON = FName(snap.onId) end)
            end
            if type(snap.diffMap) == "table" then
                pcall(function()
                    local dm = cdo.WeaponSettingsId_DifficultyMap
                    if dm ~= nil then
                        dm:ForEach(function(k, v)
                            local orig = snap.diffMap[k:get()]
                            if type(orig) == "string" and orig ~= "" then
                                v:set(FName(orig))
                            end
                        end)
                    end
                end)
            end
        end
    end
end

function YF29Aim.get_math_lib()
    if is_valid(YF29Aim.mathLib) then
        return YF29Aim.mathLib
    end
    local ok, lib = pcall(StaticFindObject, "/Script/Engine.Default__KismetMathLibrary")
    if ok and is_valid(lib) then
        YF29Aim.mathLib = lib
        return lib
    end
    return nil
end

function YF29Aim.get_scene_comp_class()
    if is_valid(YF29Aim.sceneCompClass) then
        return YF29Aim.sceneCompClass
    end
    local ok, cls = pcall(StaticFindObject, "/Script/Engine.SceneComponent")
    if ok and is_valid(cls) then
        YF29Aim.sceneCompClass = cls
        return cls
    end
    return nil
end

-- Patch EquippedWeapons.Configs[ci].WeaponParameters (cloned snapshot) AND bind Xi-style USceneComponent
-- muzzle adapters to EMLB WeaponSockets[si].ParentComponent so Frame-0 native firing uses our exact World-space
-- FindLookAtRotation(barrelMuzzle, leadTargetHitCenter) with 0.0 deg error on BOTH new AND object-pooled shots!
function YF29Aim.ensure_equipped_overrides_and_emlb_adapters(plane)
    if not is_valid(plane) then
        return nil
    end
    local act = safe_get(plane, "PlayerWeaponActivator")
    if not is_valid(act) then
        return nil
    end
    local eq = safe_get(act, "EquippedWeapons")
    if not is_valid(eq) then
        return nil
    end
    local pAddr = YF29Audio.get_safe_addr(plane)
    local aAddr = YF29Audio.get_safe_addr(act)
    local eqAddr = YF29Audio.get_safe_addr(eq)
    if pAddr == 0 or aAddr == 0 or eqAddr == 0 then
        return nil
    end

    local cfgsDataAddr = 0
    pcall(function()
        local cfgs = eq.Configs
        if cfgs ~= nil then
            cfgsDataAddr = cfgs:GetArrayDataAddress()
        end
    end)

    -- 1. Patch cloned WeaponParameters snapshots whenever activator, EquippedWeapons, or Configs buffer changes (incl. Runway Resupply!)
    if YF29Aim.equippedPatchedActAddr ~= aAddr
        or YF29Aim.equippedPatchedEqAddr ~= eqAddr
        or (cfgsDataAddr ~= 0 and YF29Aim.equippedPatchedCfgsAddr ~= cfgsDataAddr) then
        pcall(function()
            local configs = eq.Configs
            if configs == nil then
                return
            end
            local cnt = configs:GetArrayNum()
            for ci = 1, cnt do
                local cfg = configs[ci]
                if cfg ~= nil then
                    local cdo = cfg.WeaponClassDefaultObject
                    local params = cfg.WeaponParameters
                    if is_valid(cdo) then
                        local okWid, wid = pcall(function() return cdo:GetWeaponID() end)
                        local spec = (okWid and wid ~= nil) and YF29_WEAPON_PROFILES[wid] or nil
                        if spec and is_valid(params) then
                            if wid ~= WID_IEWS and wid ~= WID_MG then
                                YF29Aim.clear_weapon_settings_ids(params, nil)
                            end
                            apply_props(params, spec.props)
                            if wid == WID_EMLB then
                                YF29Audio.clear_uobject_prop(params, "RayCastRadiusMetersCurve")
                                YF29Audio.clear_uobject_prop(params, "RayCastRadiusMPMetersCurve")
                            end
                        end
                    end
                end
            end
            if cnt > 0 then
                YF29Aim.equippedPatchedActAddr = aAddr
                YF29Aim.equippedPatchedEqAddr = eqAddr
                YF29Aim.equippedPatchedCfgsAddr = cfgsDataAddr
                YF29Aim.wpParamLogDone = true
            end
        end)
    end

    -- 2. Return cached adapters if still valid AND bound to the current EquippedWeapons / WeaponSockets buffer
    -- Fast-path validates TArray data addresses at 2 Hz with ZERO UFunction ProcessEvent calls!
    if YF29Aim.emlbAdapters ~= nil
        and YF29Aim.emlbAdapterOwnerAddr == pAddr
        and YF29Aim.emlbAdapterActAddr == aAddr
        and YF29Aim.emlbAdapterEqAddr == eqAddr
        and YF29Aim.emlbSocketsDataAddr ~= nil
        and YF29Aim.emlbCfgIdx ~= nil
        and is_valid(YF29Aim.emlbAdapters[1])
        and is_valid(YF29Aim.emlbAdapters[2]) then
        local nowClk = os.clock()
        if cfgsDataAddr ~= 0 and YF29Aim.equippedPatchedCfgsAddr == cfgsDataAddr and nowClk < (YF29Aim.nextEmlbBindCheckClock or 0.0) then
            return YF29Aim.emlbAdapters
        end
        YF29Aim.nextEmlbBindCheckClock = nowClk + 0.50
        local stillBound = false
        pcall(function()
            local configs = eq.Configs
            if configs == nil or configs:GetArrayNum() < YF29Aim.emlbCfgIdx then return end
            local cfg = configs[YF29Aim.emlbCfgIdx]
            local sockets = cfg and cfg.WeaponSockets or nil
            if sockets ~= nil and sockets:GetArrayDataAddress() == YF29Aim.emlbSocketsDataAddr and sockets:GetArrayNum() >= 1 then
                local s1 = sockets[1]
                if s1 ~= nil and YF29Audio.get_safe_addr(s1.ParentComponent) == YF29Audio.get_safe_addr(YF29Aim.emlbAdapters[1]) then
                    stillBound = true
                end
            end
        end)
        if stillBound then
            return YF29Aim.emlbAdapters
        end
    end

    local sceneCls = YF29Aim.get_scene_comp_class()
    local root = safe_get(plane, "RootComponent")
    if not (is_valid(sceneCls) and is_valid(root)) then
        return nil
    end

    local adapters = nil
    local redirected = 0
    local boundSockAddr = nil
    local boundCfgIdx = nil
    pcall(function()
        local configs = eq.Configs
        if configs == nil then
            return
        end
        local cnt = configs:GetArrayNum()
        for ci = 1, cnt do
            local cfg = configs[ci]
            if cfg ~= nil then
                local cdo = cfg.WeaponClassDefaultObject
                if is_valid(cdo) then
                    local okWid, wid = pcall(function() return cdo:GetWeaponID() end)
                    if okWid and wid == WID_EMLB then
                        local sockets = cfg.WeaponSockets
                        local nSock = (sockets ~= nil) and sockets:GetArrayNum() or 0
                        if nSock >= 1 then
                            local a1, a2
                            if YF29Aim.emlbAdapters ~= nil and YF29Aim.emlbAdapterOwnerAddr == pAddr
                                and is_valid(YF29Aim.emlbAdapters[1]) and is_valid(YF29Aim.emlbAdapters[2]) then
                                a1, a2 = YF29Aim.emlbAdapters[1], YF29Aim.emlbAdapters[2]
                            else
                                a1 = plane:AddComponentByClass(sceneCls, true, YF29Audio.identityTf, false)
                                a2 = plane:AddComponentByClass(sceneCls, true, YF29Audio.identityTf, false)
                                if is_valid(a1) and is_valid(a2) then
                                    a1:SetMobility(2)
                                    a2:SetMobility(2)
                                    a1:K2_AttachToComponent(root, FName("None"), 2, 2, 2, false)
                                    a2:K2_AttachToComponent(root, FName("None"), 2, 2, 2, false)
                                end
                            end
                            if is_valid(a1) and is_valid(a2) then
                                adapters = { a1, a2 }
                                boundSockAddr = sockets:GetArrayDataAddress()
                                boundCfgIdx = ci
                                for si = 1, nSock do
                                    local sock = sockets[si]
                                    if sock ~= nil and is_valid(sock.ParentComponent) then
                                        sock.ParentComponent = adapters[((si - 1) % 2) + 1]
                                        redirected = redirected + 1
                                    end
                                end
                            end
                        end
                        break
                    end
                end
            end
        end
    end)

    if adapters ~= nil and redirected > 0 then
        YF29Aim.emlbAdapters = adapters
        YF29Aim.emlbAdapterOwnerAddr = pAddr
        YF29Aim.emlbAdapterActAddr = aAddr
        YF29Aim.emlbAdapterEqAddr = eqAddr
        YF29Aim.emlbSocketsDataAddr = boundSockAddr
        YF29Aim.emlbCfgIdx = boundCfgIdx
        YF29Aim.nextEmlbBindCheckClock = os.clock() + 0.50
        if not YF29Aim.emlbSocketLogDone then
            YF29Aim.emlbSocketLogDone = true
            log(string.format("Bound %d EMLB WeaponSocket(s) -> dedicated World-Space Auto-Aim Muzzle Adapters (Xi-style Frame-0).", redirected))
        end
        return adapters
    end
    return nil
end

-- Read live aircraft world velocity (cm/s) with automatic finite-difference fallback.
-- CRITICAL: AC8 LiveEMLBullet inherits 1.0 * planeVel at spawn (V_bullet = V_plane + SpeedInitial * muzzleFwd),
-- which bends off-boresight shots by 0.7~3.5 deg (50~275m miss!) at YF-29's 3000~6500 km/h speed unless cancelled!
function YF29Aim.get_plane_vel(plane, pLoc)
    local vx, vy, vz = 0.0, 0.0, 0.0
    local okVel, pv = pcall(function() return plane:GetVelocity() end)
    if okVel and pv then
        vx, vy, vz = pv.X or 0.0, pv.Y or 0.0, pv.Z or 0.0
    end
    local spdSq = (vx * vx) + (vy * vy) + (vz * vz)
    if pLoc == nil then
        local okL, loc = pcall(function() return plane:K2_GetActorLocation() end)
        if okL then pLoc = loc end
    end
    if pLoc ~= nil then
        local now = os.clock()
        local rec = YF29Aim.planeVelRec
        if rec == nil then
            YF29Aim.planeVelRec = { x = pLoc.X, y = pLoc.Y, z = pLoc.Z, t = now, vx = vx, vy = vy, vz = vz }
        else
            local dt = now - rec.t
            if dt >= 0.005 and dt <= 0.25 then
                local dvx = (pLoc.X - rec.x) / dt
                local dvy = (pLoc.Y - rec.y) / dt
                local dvz = (pLoc.Z - rec.z) / dt
                if (dvx * dvx + dvy * dvy + dvz * dvz) <= 9.0e10 then
                    rec.vx = (rec.vx * 0.25) + (dvx * 0.75)
                    rec.vy = (rec.vy * 0.25) + (dvy * 0.75)
                    rec.vz = (rec.vz * 0.25) + (dvz * 0.75)
                end
                rec.x, rec.y, rec.z, rec.t = pLoc.X, pLoc.Y, pLoc.Z, now
            elseif dt > 0.25 then
                rec.x, rec.y, rec.z, rec.t = pLoc.X, pLoc.Y, pLoc.Z, now
                rec.vx, rec.vy, rec.vz = vx, vy, vz
            end
            if spdSq < 2500.0 then
                local fSq = (rec.vx * rec.vx) + (rec.vy * rec.vy) + (rec.vz * rec.vz)
                if fSq >= 2500.0 then
                    vx, vy, vz = rec.vx, rec.vy, rec.vz
                end
            end
        end
    end
    return vx, vy, vz
end

-- Exact closed-form velocity-inheritance cancellation for LiveEMLBullet:
-- Given intercept unit vector d = normalize(leadPos - muzzle) and aircraft velocity V_plane,
-- decompose V_plane = v_par * d + V_perp, then solve s * u = sqrt(s^2 - |V_perp|^2) * d - V_perp.
-- When AC8 adds +V_plane at spawn, V_bullet = V_plane + s*u = (v_par + sqrt(s^2 - |V_perp|^2)) * d (0.000 deg error!).
function YF29Aim.compute_vel_compensated_aim_point(muzzle, leadPos, pvx, pvy, pvz)
    local dx, dy, dz = leadPos.X - muzzle.X, leadPos.Y - muzzle.Y, leadPos.Z - muzzle.Z
    local dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    if dist < 100.0 then
        return leadPos
    end
    local invD = 1.0 / dist
    local ux, uy, uz = dx * invD, dy * invD, dz * invD
    local vPar = (pvx * ux) + (pvy * uy) + (pvz * uz)
    local px, py, pz = pvx - (vPar * ux), pvy - (vPar * uy), pvz - (vPar * uz)
    local perpSq = (px * px) + (py * py) + (pz * pz)
    local sSq = EMLB_BEAM_SPEED * EMLB_BEAM_SPEED
    if perpSq >= (sSq * 0.90) then
        return leadPos
    end
    local sPar = math.sqrt(sSq - perpSq)
    local cx = (sPar * ux) - px
    local cy = (sPar * uy) - py
    local cz = (sPar * uz) - pz
    return {
        X = muzzle.X + cx,
        Y = muzzle.Y + cy,
        Z = muzzle.Z + cz,
    }
end

function YF29Aim.update_emlb_muzzle_adapters(plane, swp2, selected, leadPos)
    local adapters = YF29Aim.ensure_equipped_overrides_and_emlb_adapters(plane)
    if adapters == nil then
        return
    end
    local mathLib = YF29Aim.get_math_lib()
    if not is_valid(mathLib) then
        return
    end
    local okRot, planeRot = pcall(function() return plane:K2_GetActorRotation() end)
    local pvx, pvy, pvz = 0.0, 0.0, 0.0
    if selected and leadPos ~= nil then
        pvx, pvy, pvz = YF29Aim.get_plane_vel(plane, nil)
    end
    for idx = 1, 2 do
        local adp = adapters[idx]
        if is_valid(adp) then
            local barrel = EMLB_MUZZLE_LOCAL[idx]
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
                    z = SWP2_GIMBAL_PIVOT.deployedZ + barrel.z,
                })
            end
            if muzzle ~= nil then
                pcall(function()
                    adp:K2_SetWorldLocation(muzzle, false, {}, true)
                end)
                if selected and leadPos ~= nil then
                    local aimPt = YF29Aim.compute_vel_compensated_aim_point(muzzle, leadPos, pvx, pvy, pvz)
                    local okLook, lookRot = pcall(function()
                        return mathLib:FindLookAtRotation(muzzle, aimPt)
                    end)
                    if okLook and lookRot ~= nil then
                        pcall(function()
                            adp:K2_SetWorldRotation(lookRot, false, {}, true)
                        end)
                    end
                elseif okRot and planeRot ~= nil then
                    pcall(function()
                        adp:K2_SetWorldRotation(planeRot, false, {}, true)
                    end)
                end
            end
        end
    end
end

-- Native LiveGameObject cached HitCenterOffset at +0x408 (3 doubles = scaled local X,Y,Z; verified via XiAimTarget.lua)
function YF29Aim.ensure_hit_center_props()
    if YF29Aim.hitOffsetReady or YF29Aim.hitOffsetFailed then
        return YF29Aim.hitOffsetReady
    end
    local ok = pcall(function()
        for i, axis in ipairs({ "X", "Y", "Z" }) do
            local name = "YF29HitOff" .. axis
            FName(name)
            RegisterCustomProperty({
                Name = name,
                Type = PropertyTypes.Int64Property,
                BelongsToClass = "/Script/Live.LiveGameObject",
                OffsetInternal = 0x408 + (i - 1) * 8,
            })
        end
    end)
    if ok then
        YF29Aim.hitOffsetReady = true
    else
        YF29Aim.hitOffsetFailed = true
    end
    return YF29Aim.hitOffsetReady
end

function YF29Aim.get_target_center_and_vel(tgt, baseLoc)
    local cx, cy, cz = baseLoc.X, baseLoc.Y, baseLoc.Z
    -- Apply AC8 LiveGameObject native HitCenterOffset (+0x408) so ships, ground vehicles, VADS & structures are aimed dead-center!
    if YF29Aim.ensure_hit_center_props() then
        local okHco, ox, oy, oz = pcall(function()
            local rx = string.unpack("<d", string.pack("<i8", tgt.YF29HitOffX))
            local ry = string.unpack("<d", string.pack("<i8", tgt.YF29HitOffY))
            local rz = string.unpack("<d", string.pack("<i8", tgt.YF29HitOffZ))
            return rx, ry, rz
        end)
        if okHco and type(ox) == "number" and type(oy) == "number" and type(oz) == "number"
            and ox == ox and oy == oy and oz == oz
            and math.abs(ox) < 50000.0 and math.abs(oy) < 50000.0 and math.abs(oz) < 50000.0
            and (ox * ox + oy * oy + oz * oz) > 1.0 then
            local okAxes, tf, tr, tu = pcall(function()
                local root = tgt:K2_GetRootComponent()
                if is_valid(root) then
                    return root:GetForwardVector(), root:GetRightVector(), root:GetUpVector()
                end
                return tgt:GetActorForwardVector(), tgt:GetActorRightVector(), tgt:GetActorUpVector()
            end)
            if okAxes and tf and tr and tu then
                cx = cx + tf.X * ox + tr.X * oy + tu.X * oz
                cy = cy + tf.Y * ox + tr.Y * oy + tu.Y * oz
                cz = cz + tf.Z * ox + tr.Z * oy + tu.Z * oz
            else
                cx, cy, cz = cx + ox, cy + oy, cz + oz
            end
        end
    end

    -- Read native UE velocity; if near-zero (common on AC8 custom-flight AI planes!), fall back to finite-difference velocity
    local vx, vy, vz = 0.0, 0.0, 0.0
    local velSrc = "native"
    local okVel, tVel = pcall(function()
        return tgt:GetVelocity()
    end)
    if okVel and tVel then
        vx, vy, vz = tVel.X or 0.0, tVel.Y or 0.0, tVel.Z or 0.0
    end
    local speedSq = (vx * vx) + (vy * vy) + (vz * vz)

    local addr = YF29Audio.get_safe_addr(tgt)
    local now = os.clock()
    if addr ~= 0 then
        local rec = YF29Aim.velCache[addr]
        if rec == nil then
            if YF29Aim.velCacheCount > 128 then
                for k in pairs(YF29Aim.velCache) do YF29Aim.velCache[k] = nil end
                YF29Aim.velCacheCount = 0
            end
            YF29Aim.velCache[addr] = { x = cx, y = cy, z = cz, t = now, vx = vx, vy = vy, vz = vz }
            YF29Aim.velCacheCount = YF29Aim.velCacheCount + 1
        else
            local dt = now - rec.t
            if dt >= 0.008 and dt <= 0.30 then
                local dvx = (cx - rec.x) / dt
                local dvy = (cy - rec.y) / dt
                local dvz = (cz - rec.z) / dt
                local dSpeedSq = (dvx * dvx) + (dvy * dvy) + (dvz * dvz)
                if dSpeedSq <= 9.0e10 then -- <= 3000 m/s sanity bound
                    rec.vx = (rec.vx * 0.35) + (dvx * 0.65)
                    rec.vy = (rec.vy * 0.35) + (dvy * 0.65)
                    rec.vz = (rec.vz * 0.35) + (dvz * 0.65)
                end
                rec.x, rec.y, rec.z, rec.t = cx, cy, cz, now
            elseif dt > 0.30 then
                rec.x, rec.y, rec.z, rec.t = cx, cy, cz, now
                rec.vx, rec.vy, rec.vz = vx, vy, vz
            end
            if speedSq < 2500.0 then -- < 50 cm/s native velocity: use finite-difference fallback if moving
                local fSq = (rec.vx * rec.vx) + (rec.vy * rec.vy) + (rec.vz * rec.vz)
                if fSq >= 2500.0 then
                    vx, vy, vz = rec.vx, rec.vy, rec.vz
                    velSrc = "diff"
                end
            end
        end
    end
    return cx, cy, cz, vx, vy, vz, velSrc
end

local function compute_turret_aim_solution(plane, tgt, latencyCompSec)
    if not (is_valid(plane) and is_live_enemy_target(tgt, plane)) then
        return false, 0.0, 0.0, nil, nil, nil, 0.0, 0.0
    end
    local okTf, pLoc, fwd, rgt, up, tLoc = pcall(function()
        return plane:K2_GetActorLocation(),
               plane:GetActorForwardVector(),
               plane:GetActorRightVector(),
               plane:GetActorUpVector(),
               tgt:K2_GetActorLocation()
    end)
    if not (okTf and pLoc and fwd and rgt and up and tLoc) then
        return false, 0.0, 0.0, nil, nil, nil, 0.0, 0.0
    end

    -- Turret swivel gimbal world position (matches deployed Z offset)
    local gx = pLoc.X + fwd.X * SWP2_GIMBAL_PIVOT.x + up.X * SWP2_GIMBAL_PIVOT.deployedZ
    local gy = pLoc.Y + fwd.Y * SWP2_GIMBAL_PIVOT.x + up.Y * SWP2_GIMBAL_PIVOT.deployedZ
    local gz = pLoc.Z + fwd.Z * SWP2_GIMBAL_PIVOT.x + up.Z * SWP2_GIMBAL_PIVOT.deployedZ

    local tx, ty, tz, vx, vy, vz = YF29Aim.get_target_center_and_vel(tgt, tLoc)

    local dx0, dy0, dz0 = tx - gx, ty - gy, tz - gz
    local dist0 = math.sqrt(dx0 * dx0 + dy0 * dy0 + dz0 * dz0)
    if dist0 < SWP2_TRACK_MIN_RANGE or dist0 > SWP2_TRACK_MAX_RANGE then
        return false, 0.0, 0.0, nil, nil, nil, 0.0, 0.0
    end

    -- 2-pass iterative lead-intercept prediction accounting for exact effective beam speed
    -- v_eff = v_plane_par + sqrt(s^2 - |v_plane_perp|^2) along the line of sight!
    local pvx, pvy, pvz = YF29Aim.get_plane_vel(plane, pLoc)
    local invD0 = 1.0 / dist0
    local u0x, u0y, u0z = dx0 * invD0, dy0 * invD0, dz0 * invD0
    local vPar0 = (pvx * u0x) + (pvy * u0y) + (pvz * u0z)
    local p0x, p0y, p0z = pvx - vPar0 * u0x, pvy - vPar0 * u0y, pvz - vPar0 * u0z
    local sSq = EMLB_BEAM_SPEED * EMLB_BEAM_SPEED
    local vEff0 = math.max(200000.0, vPar0 + math.sqrt(math.max(1.0, sSq - (p0x * p0x + p0y * p0y + p0z * p0z))))

    local lat = latencyCompSec or 0.0
    local tof = math.min(dist0 / vEff0, 1.25) + lat
    local lx1, ly1, lz1 = tx + vx * tof, ty + vy * tof, tz + vz * tof
    local dx1, dy1, dz1 = lx1 - gx, ly1 - gy, lz1 - gz
    local dist1 = math.sqrt(dx1 * dx1 + dy1 * dy1 + dz1 * dz1)
    if dist1 >= 100.0 then
        local invD1 = 1.0 / dist1
        local u1x, u1y, u1z = dx1 * invD1, dy1 * invD1, dz1 * invD1
        local vPar1 = (pvx * u1x) + (pvy * u1y) + (pvz * u1z)
        local p1x, p1y, p1z = pvx - vPar1 * u1x, pvy - vPar1 * u1y, pvz - vPar1 * u1z
        local vEff1 = math.max(200000.0, vPar1 + math.sqrt(math.max(1.0, sSq - (p1x * p1x + p1y * p1y + p1z * p1z))))
        tof = math.min(dist1 / vEff1, 1.25) + lat
    end

    local leadPos = {
        X = tx + vx * tof,
        Y = ty + vy * tof,
        Z = tz + vz * tof,
    }

    local ax, ay, az = leadPos.X - gx, leadPos.Y - gy, leadPos.Z - gz
    local dist = math.sqrt(ax * ax + ay * ay + az * az)
    if dist < 100.0 then
        return false, 0.0, 0.0, nil, nil, nil, 0.0, 0.0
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

    -- Reject targets far below the ventral fuselage (cannot shoot straight down through our own belly)
    if localPitch < SWP2_BELLY_REJECT_DEG then
        return false, 0.0, 0.0, nil, nil, nil, 0.0, 0.0
    end
    local pitchMin = (math.abs(localYaw) > 35.0) and SWP2_PITCH_MIN_SIDE_DEG or SWP2_PITCH_MIN_FRONT_DEG
    local clampedPitch = math.max(pitchMin, math.min(SWP2_PITCH_MAX_DEG, localPitch))
    local rawPitch = math.max(SWP2_BELLY_REJECT_DEG, math.min(SWP2_PITCH_MAX_DEG, localPitch))

    local horizW = math.sqrt(dirW.X * dirW.X + dirW.Y * dirW.Y)
    local wPitch = math.deg(atan2(dirW.Z, horizW))
    local worldRot = {
        pitch = wPitch,
        Pitch = wPitch,
        Yaw   = math.deg(atan2(dirW.Y, dirW.X)),
        Roll  = 0.0,
    }
    return true, clampedPitch, localYaw, dirW, worldRot, leadPos, dist, rawPitch
end

local function fb_scan_candidate_elem(_, elem)
    if fbScanChecked >= 32 then
        return
    end
    fbScanChecked = fbScanChecked + 1
    local cand = elem:get()
    if is_live_enemy_target(cand, fbScanPlane) then
        local okAim, pDeg, yDeg, dirW, rotW, leadPos, dist, rawP = compute_turret_aim_solution(fbScanPlane, cand, fbScanLat)
        if okAim then
            -- Favor targets close to nose/boresight and within closer engagement range
            local angErr = math.sqrt((yDeg * yDeg) + (rawP * rawP))
            local score = (angErr * 150.0) + (dist * 0.01)
            if score < fbScanBestScore then
                fbScanBestScore = score
                fbScanBestTgt = cand
                fbScanBestP, fbScanBestY = pDeg, yDeg
                fbScanBestDir, fbScanBestRot, fbScanBestLead = dirW, rotW, leadPos
                YF29Aim.fbBestRawP = rawP
            end
        end
    end
end

local function scan_tsc_array_for_fallback(tsc, arrProp)
    local arr = safe_get(tsc, arrProp)
    if arr == nil then
        return
    end
    pcall(function()
        arr:ForEach(fb_scan_candidate_elem)
    end)
end

local function get_best_emlb_target_and_solution(plane, latencyCompSec, forceFallbackScan)
    local tsc = safe_get(plane, "TargetSelectionComponent")

    -- Priority 1: Authoritative native HUD target (plane:GetSelectedTarget() matches XiAimTarget; fallback to tsc.SelectedTarget)
    local selTgt = nil
    local okNativeSel, nativeSel = pcall(function() return plane:GetSelectedTarget() end)
    if okNativeSel and is_valid(nativeSel) then
        selTgt = nativeSel
    elseif is_valid(tsc) then
        selTgt = safe_get(tsc, "SelectedTarget")
    end
    local selOk, selP, selY, selDir, selRot, selLead, selDist, selRawP = false, 0.0, 0.0, nil, nil, nil, 0.0, 0.0
    if is_live_enemy_target(selTgt, plane) then
        selOk, selP, selY, selDir, selRot, selLead, selDist, selRawP = compute_turret_aim_solution(plane, selTgt, latencyCompSec)
        if selOk and math.sqrt((selY * selY) + (selRawP * selRawP)) <= 45.0 then
            emlbFallbackCachedTarget = nil
            return selTgt, true, selP, selY, selDir, selRot, selLead, selRawP
        end
    end

    if not is_valid(tsc) then
        if selOk then
            return selTgt, true, selP, selY, selDir, selRot, selLead, selRawP
        end
        return nil, false, 0.0, 0.0, nil, nil, nil, 0.0
    end

    -- Priority 2: Native EML / Selection-Assist reticle target (aim-where-you-point snap)
    for _, assistProp in ipairs({ "SelectedEmlTarget", "CurrentSelectionAssistLockTarget" }) do
        local aTgt = safe_get(tsc, assistProp)
        if is_live_enemy_target(aTgt, plane) then
            local okAim, pDeg, yDeg, dirW, rotW, leadPos, _, rawP = compute_turret_aim_solution(plane, aTgt, latencyCompSec)
            if okAim then
                emlbFallbackCachedTarget = nil
                return aTgt, true, pDeg, yDeg, dirW, rotW, leadPos, rawP
            end
        end
    end

    -- Priority 3: Player's off-boresight SelectedTarget (true 360-deg dorsal turret sniping!)
    if selOk then
        emlbFallbackCachedTarget = nil
        return selTgt, true, selP, selY, selDir, selRot, selLead, selRawP
    end

    -- Priority 4: Reuse recently acquired fallback target if still valid and in turret firing hemisphere
    if is_live_enemy_target(emlbFallbackCachedTarget, plane) then
        local okAim, pDeg, yDeg, dirW, rotW, leadPos, _, rawP = compute_turret_aim_solution(plane, emlbFallbackCachedTarget, latencyCompSec)
        if okAim then
            return emlbFallbackCachedTarget, true, pDeg, yDeg, dirW, rotW, leadPos, rawP
        end
        emlbFallbackCachedTarget = nil
    end

    -- Priority 5: Throttled zero-closure auto-fallback scan inside dorsal turret hemisphere
    local now = os.clock()
    if (not forceFallbackScan) and now < emlbFallbackNextScanClock then
        return nil, false, 0.0, 0.0, nil, nil, nil, 0.0
    end
    emlbFallbackNextScanClock = now + 0.12

    fbScanPlane = plane
    fbScanLat = latencyCompSec or 0.0
    fbScanChecked = 0
    fbScanBestScore = 1e18
    fbScanBestTgt = nil
    fbScanBestP, fbScanBestY = 0.0, 0.0
    fbScanBestDir, fbScanBestRot, fbScanBestLead = nil, nil, nil
    YF29Aim.fbBestRawP = 0.0

    scan_tsc_array_for_fallback(tsc, "TargetForwardCandidates")
    if fbScanBestTgt == nil then
        scan_tsc_array_for_fallback(tsc, "TargetCandidates")
    end

    local resTgt = fbScanBestTgt
    local resP, resY = fbScanBestP, fbScanBestY
    local resDir, resRot, resLead = fbScanBestDir, fbScanBestRot, fbScanBestLead
    local resRawP = YF29Aim.fbBestRawP or resP
    fbScanPlane = nil
    fbScanBestTgt = nil

    if resTgt ~= nil then
        emlbFallbackCachedTarget = resTgt
        return resTgt, true, resP, resY, resDir, resRot, resLead, resRawP
    end
    return nil, false, 0.0, 0.0, nil, nil, nil, 0.0
end

function YF29Aim.reaim_emlb_shot(weaponObj, plane, swp2, barrel, viaTag)
    if not (yf29Active and is_valid(weaponObj) and is_valid(plane)) then
        return false
    end
    local wAddr = YF29Audio.get_safe_addr(weaponObj)
    local now = os.clock()
    if wAddr ~= 0 then
        local prevT = YF29Aim.lastPoolReaimClock[wAddr]
        if prevT ~= nil and (now - prevT) < 0.05 then
            return true
        end
        YF29Aim.lastPoolReaimClock[wAddr] = now
    end

    -- Enforce EMLB profile + clear DT_WeaponSettings keys on BOTH new & recycled pooled EMLB shots
    local emlbSpec = YF29_WEAPON_PROFILES[WID_EMLB]
    if emlbSpec then
        YF29Aim.clear_weapon_settings_ids(weaponObj, nil)
        apply_props(weaponObj, emlbSpec.props)
        YF29Audio.clear_uobject_prop(weaponObj, "RayCastRadiusMetersCurve")
        YF29Audio.clear_uobject_prop(weaponObj, "RayCastRadiusMPMetersCurve")
    end

    local tgt, okAim, pDeg, yDeg, dirW, rotW, leadPos, rawP = get_best_emlb_target_and_solution(plane, EMLB_SPAWN_LATENCY_SEC, true)
    if okAim and is_valid(tgt) then
        safe_set(weaponObj, "TargetToHome", tgt)
        safe_set(weaponObj, "cachedTarget", tgt)
    end

    local muzzle = nil
    if YF29Audio.transformMod ~= nil and YF29Audio.transformMod.is_transformed() then
        local okTM, tfMuz = pcall(YF29Audio.transformMod.get_emlb_muzzle_world, plane, emlbBarrelIndex)
        if okTM and tfMuz ~= nil then
            muzzle = tfMuz
        end
    end
    if muzzle == nil and is_valid(swp2) then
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
            z = SWP2_GIMBAL_PIVOT.deployedZ + barrel.z,
        })
    end
    if muzzle == nil then
        return false
    end

    if not (okAim and dirW and rotW and leadPos) then
        local okCur, curRot = pcall(function()
            return weaponObj:K2_GetActorRotation()
        end)
        if okCur and curRot then
            pcall(function()
                weaponObj:K2_SetActorLocationAndRotation(muzzle, curRot, false, {}, true)
            end)
        end
        return false
    end

    -- Recompute exact vector from actual barrel muzzle to leadPos so parallax is 0.0 cm!
    local mdx, mdy, mdz = leadPos.X - muzzle.X, leadPos.Y - muzzle.Y, leadPos.Z - muzzle.Z
    local mdist = math.sqrt(mdx * mdx + mdy * mdy + mdz * mdz)
    if mdist < 100.0 then
        return false
    end
    local invM = 1.0 / mdist
    local fx, fy, fz = mdx * invM, mdy * invM, mdz * invM
    local mHoriz = math.sqrt(fx * fx + fy * fy)
    local mPitch = math.deg(atan2(fz, mHoriz))
    local mRot = {
        pitch = mPitch,
        Pitch = mPitch,
        Yaw   = math.deg(atan2(fy, fx)),
        Roll  = 0.0,
    }
    -- Prefer native KismetMathLibrary:FindLookAtRotation for exact engine FRotator layout
    local mathLib = YF29Aim.get_math_lib()
    if is_valid(mathLib) then
        local okLook, nativeLook = pcall(function() return mathLib:FindLookAtRotation(muzzle, leadPos) end)
        if okLook and nativeLook ~= nil then
            mRot = nativeLook
        end
    end

    local alreadyAligned = false
    local angleErrDeg = -1.0
    local muzzleErrCm = 9999.0
    local okPose, wFwd, wLoc = pcall(function()
        return weaponObj:GetActorForwardVector(), weaponObj:K2_GetActorLocation()
    end)
    if okPose and wFwd and wLoc then
        local dot = math.max(-1.0, math.min(1.0, (wFwd.X * fx) + (wFwd.Y * fy) + (wFwd.Z * fz)))
        angleErrDeg = math.deg(math.acos(dot))
        local ex, ey, ez = wLoc.X - muzzle.X, wLoc.Y - muzzle.Y, wLoc.Z - muzzle.Z
        muzzleErrCm = math.sqrt(ex * ex + ey * ey + ez * ez)
        if angleErrDeg <= EMLB_SNAP_ERR_DEG and muzzleErrCm <= 200.0 then
            alreadyAligned = true
        end
    end

    if not alreadyAligned then
        pcall(function()
            weaponObj:K2_SetActorLocationAndRotation(muzzle, mRot, false, {}, true)
        end)
        local mov = safe_get(weaponObj, "WeaponMovement")
        if is_valid(mov) then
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

    if emlbAimLogCount < 12 then
        emlbAimLogCount = emlbAimLogCount + 1
        local pvx, pvy, pvz = YF29Aim.get_plane_vel(plane, nil)
        local pSpdKmh = math.sqrt(pvx * pvx + pvy * pvy + pvz * pvz) * 0.036
        local adpDiffDeg = -1.0
        if YF29Aim.emlbAdapters ~= nil and is_valid(YF29Aim.emlbAdapters[1]) and okPose and wFwd then
            local okAF, aFwd = pcall(function() return YF29Aim.emlbAdapters[1]:GetForwardVector() end)
            if okAF and aFwd then
                local ad = math.max(-1.0, math.min(1.0, wFwd.X * aFwd.X + wFwd.Y * aFwd.Y + wFwd.Z * aFwd.Z))
                adpDiffDeg = math.deg(math.acos(ad))
            end
        end
        log(string.format(
            "EMLB Auto-Aim [%s/%s]: rig=(P=%.1f,Y=%.1f) errDeg=%.2f adpDiff=%.2f pSpd=%.0fkmh muzErr=%.0fcm dist=%.0fm nativeAligned=%s -> %s",
            barrel.sock, tostring(viaTag), rawP or pDeg, yDeg, angleErrDeg, adpDiffDeg, pSpdKmh, muzzleErrCm, mdist / 100.0, tostring(alreadyAligned), get_full_name(tgt)
        ))
    end
    return true
end

local function find_emlb_activator_slot(act)
    if not is_valid(act) then
        return nil
    end
    -- Matches 0-based GetWeaponCount(slot) & GetWeaponNameString(slot): 1=MSL, 2=SPW1, 3=SPW2
    local sp1Name = get_weapon_name_slot(act, 2):upper()
    if sp1Name:find("EML", 1, true) ~= nil then
        return 2
    end
    local sp2Name = get_weapon_name_slot(act, 3):upper()
    if sp2Name:find("EML", 1, true) ~= nil then
        return 3
    end
    return nil
end

local function ensure_emlb_ammo_custom_property()
    if emlbAmmoPropRegistered then
        return true
    end
    if emlbAmmoLayoutFailed then
        return false
    end
    local ok = pcall(function()
        FName(EMLB_AMMO_PROP_NAME)
        RegisterCustomProperty({
            Name = EMLB_AMMO_PROP_NAME,
            Type = PropertyTypes.IntProperty,
            BelongsToClass = "/Script/Live.LiveEquippedWeaponConfig",
            OffsetInternal = EMLB_AMMO_PROP_OFFSET,
        })
    end)
    if ok then
        emlbAmmoPropRegistered = true
        return true
    end
    emlbAmmoLayoutFailed = true
    log("WARN: RegisterCustomProperty(YF29RemainingAmmo) failed; reserve ammo regen disabled.")
    return false
end

local function read_weapon_count_safe(act, slot)
    if not is_valid(act) then
        return nil
    end
    local ok, val = pcall(function()
        return act:GetWeaponCount(slot)
    end)
    if ok and type(val) == "number" then
        return val
    end
    return nil
end

local function get_equipped_config_for_slot(act, slot)
    local eq = safe_get(act, "EquippedWeapons")
    if not is_valid(eq) then
        return nil
    end
    local ok, cfg = pcall(function()
        return eq.Configs[slot + 1]
    end)
    if ok and cfg ~= nil then
        return cfg
    end
    return nil
end

local function verify_emlb_ammo_layout(act, slot)
    if not ensure_emlb_ammo_custom_property() then
        return false, nil, nil
    end
    local curVal = read_weapon_count_safe(act, slot)
    if curVal == nil or curVal < 0 or curVal > 9999 then
        return false, nil, nil
    end
    local cfg = get_equipped_config_for_slot(act, slot)
    if cfg == nil then
        return false, nil, nil
    end
    local okProp, rawVal = pcall(function()
        return cfg[EMLB_AMMO_PROP_NAME]
    end)
    if not (okProp and rawVal == curVal) then
        return false, nil, nil
    end
    -- Cross-verify MSL slot (slot=1 -> Configs[2]) to guarantee offset 0x0C matches AC8 struct layout
    local mslVal = read_weapon_count_safe(act, 1)
    local mslCfg = get_equipped_config_for_slot(act, 1)
    if mslVal ~= nil and mslCfg ~= nil then
        local okMsl, mslRaw = pcall(function()
            return mslCfg[EMLB_AMMO_PROP_NAME]
        end)
        if not (okMsl and mslRaw == mslVal) then
            return false, nil, nil
        end
    end
    return true, cfg, curVal
end

local function tick_emlb_ammo_regen(plane, now)
    if emlbAmmoLayoutFailed or not is_valid(plane) then
        return
    end
    local act = safe_get(plane, "PlayerWeaponActivator")
    if not is_valid(act) then
        return
    end

    local actName = get_full_name(act)
    if actName == "" then
        return
    end

    -- Re-initialize cleanly whenever a new mission / respawned PlayerWeaponActivator becomes active
    if actName ~= emlbAmmoLastActName then
        local slot = find_emlb_activator_slot(act)
        if slot == nil then
            return
        end
        local okLayout, _, curVal = verify_emlb_ammo_layout(act, slot)
        if not okLayout then
            return
        end
        if curVal <= 0 then
            -- Wait until mission loadout ammo finishes initializing (briefing/cutscene actors can start at 0)
            return
        end
        emlbAmmoLastActName = actName
        emlbAmmoSlotIndex = slot
        emlbAmmoMaxKnown = curVal
        emlbAmmoNextRegenClock = now + EMLB_AMMO_REGEN_INTERVAL
        emlbAmmoRegenLogCount = 0
        log(string.format(
            "EMLB Reserve Ammo Regen ARMED (slot=%d, max=%d, +%d every %.1fs via LiveEquippedWeaponConfig+0x0C)",
            slot, emlbAmmoMaxKnown, EMLB_AMMO_REGEN_AMOUNT, EMLB_AMMO_REGEN_INTERVAL
        ))
        return
    end

    local slot = emlbAmmoSlotIndex
    if slot == nil or emlbAmmoMaxKnown <= 0 then
        return
    end

    local curVal = read_weapon_count_safe(act, slot)
    if curVal == nil then
        return
    end

    -- Keep max synced upward (e.g. return-line resupply) and hold full timer until ammo drops below max
    if curVal >= emlbAmmoMaxKnown then
        if curVal > emlbAmmoMaxKnown and curVal < 9999 then
            emlbAmmoMaxKnown = curVal
        end
        emlbAmmoNextRegenClock = now + EMLB_AMMO_REGEN_INTERVAL
        return
    end

    if now < emlbAmmoNextRegenClock then
        return
    end
    emlbAmmoNextRegenClock = now + EMLB_AMMO_REGEN_INTERVAL

    local okLayout, cfg, verifiedCur = verify_emlb_ammo_layout(act, slot)
    if not okLayout or cfg == nil or verifiedCur >= emlbAmmoMaxKnown then
        return
    end

    local nextVal = math.min(emlbAmmoMaxKnown, verifiedCur + EMLB_AMMO_REGEN_AMOUNT)
    local okWrite = pcall(function()
        cfg[EMLB_AMMO_PROP_NAME] = nextVal
    end)
    if not okWrite then
        emlbAmmoLayoutFailed = true
        log("WARN: Failed writing YF29RemainingAmmo; disabling reserve ammo regen.")
        return
    end

    -- Mandatory readback check via native GetWeaponCount(slot); rollback immediately on any mismatch
    local readBack = read_weapon_count_safe(act, slot)
    if readBack ~= nextVal then
        pcall(function()
            if cfg[EMLB_AMMO_PROP_NAME] == nextVal then
                cfg[EMLB_AMMO_PROP_NAME] = verifiedCur
            end
        end)
        emlbAmmoLayoutFailed = true
        log(string.format(
            "WARN: EMLB ammo readback mismatch (wrote=%d, read=%s); rolled back & disabled regen.",
            nextVal, tostring(readBack)
        ))
        return
    end

    if emlbAmmoRegenLogCount < 10 then
        emlbAmmoRegenLogCount = emlbAmmoRegenLogCount + 1
        log(string.format("EMLB Reserve Ammo Regen: %d -> %d / %d", verifiedCur, nextVal, emlbAmmoMaxKnown))
    end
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
        if next(YF29Audio.visualPlanes) ~= nil then
            pcall(YF29Audio.tick_non_combat_visuals, now)
        end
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
    -- Strictly guard against Replay, Cutscene, Paused, Dead, or Destroying aircraft (prevents GC/teardown SEGV!)
    local okLive, isLiveCombat = pcall(YF29Audio._is_plane_live_combat, plane)
    if not (okLive and isLiveCombat) then
        YF29Audio.wasNonCombat = true
        YF29Audio.clear_transient_pools()
        emlbAimValid = false
        emlbAimTarget = nil
        emlbFallbackCachedTarget = nil
        -- Keep Emissive Lights glowing in Cutscenes & Post-Mission Replays, and drive Replay Turret + GUN VFX!
        pcall(YF29Audio.tick_non_combat_visuals, now)
        return
    end
    -- Immediately re-hide donor pylons & pre-launch missiles after landing/takeoff resupply or cutscene return,
    -- and ensure the GC-rooted persistent AudioComponent bank is attached to the live plane!
    if YF29Audio.wasNonCombat or now >= YF29Audio.nextMountHideClock then
        if YF29Audio.wasNonCombat then
            YF29Audio.wasNonCombat = false
            swp2StowedApplied = false
            YF29Audio.ensure_plane_bank(plane)
        end
        YF29Audio.nextMountHideClock = now + 0.5
        YF29Audio.enforce_hidden_mounts(plane)
    end
    if YF29Audio.bank == nil then
        YF29Audio.ensure_plane_bank(plane)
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

    -- During landing, runway resupply, or weapon-disabled sequences, AC8 tears down & rebuilds EquippedWeapons
    -- and Flight HUD widgets: pause all HUD widget cursor queries & WeaponSockets/Params writes until airborne!
    local weaponsSuspended = false
    pcall(function()
        if plane:IsWeaponSystemDisabled() == true or plane:IsOnGround() == true then
            weaponsSuspended = true
            return
        end
        local g = plane:GetGearDownRate()
        if type(g) == "number" and g > 0.005 then
            weaponsSuspended = true
        end
    end)
    if weaponsSuspended then
        YF29Aim.weaponResumeAt = now + 0.75
        if not YF29Aim.wasWeaponsSuspended then
            YF29Aim.wasWeaponsSuspended = true
            cachedSel0, cachedSel1, cachedSel2 = nil, nil, nil
            cachedPlayerStateWidget = nil
            nextHudSearchClock = 0.0
        end
    elseif YF29Aim.wasWeaponsSuspended and now >= (YF29Aim.weaponResumeAt or 0.0) then
        YF29Aim.wasWeaponsSuspended = false
        YF29Aim.nextEmlbBindCheckClock = 0.0
    end
    local weaponOpsActive = (not weaponsSuspended) and (not YF29Aim.wasWeaponsSuspended)

    local selected = weaponOpsActive and is_emlb_selected_on_plane(plane) or false
    if selected ~= swp2LastSelected then
        local prevSelected = swp2LastSelected
        swp2LastSelected = selected
        log(string.format("Dorsal Twin Quantum Cannon -> %s", selected and "DEPLOYING (EMLB auto-track active)" or "STOWING"))
        if prevSelected ~= nil then
            if selected then
                YF29Audio.play("transformDeploy", plane, swp2, "None", 0.64, 1.00, true)
            else
                YF29Audio.play("transformStow", plane, swp2, "None", 0.60, 1.00, true)
            end
        end
    end

    local targetAlpha = selected and 1.0 or 0.0
    local step = dt / SWP2_DEPLOY_DURATION
    if swp2DeployAlpha < targetAlpha then
        swp2DeployAlpha = math.min(targetAlpha, swp2DeployAlpha + step)
    elseif swp2DeployAlpha > targetAlpha then
        swp2DeployAlpha = math.max(targetAlpha, swp2DeployAlpha - step)
    end

    -- Periodic EMLB reserve ammo regeneration (runs passively in airborne combat; paused during resupply)
    if weaponOpsActive then
        tick_emlb_ammo_regen(plane, now)
    end

    -- Compute real-time 360-deg turret tracking solution onto currently selected/fallback target
    local wantPitch, wantYaw = 0.0, 0.0
    local rigPitch, rigYaw = 0.0, 0.0
    emlbAimValid = false
    emlbAimTarget = nil
    emlbAimWorldDir = nil
    emlbAimWorldRot = nil
    emlbAimLeadPos = nil

    if selected and swp2DeployAlpha > 0.35 then
        local tgt, okAim, pDeg, yDeg, dirW, rotW, leadPos, rawP = get_best_emlb_target_and_solution(plane, EMLB_SPAWN_LATENCY_SEC)
        if okAim and is_valid(tgt) then
            wantPitch = pDeg
            wantYaw = yDeg
            rigPitch = rawP or pDeg
            rigYaw = yDeg
            YF29Aim.rawPitch = rigPitch
            YF29Aim.rawYaw = rigYaw
            emlbAimValid = true
            emlbAimTarget = tgt
            emlbAimWorldDir = dirW
            emlbAimWorldRot = rotW
            emlbAimLeadPos = leadPos
        end
    end

    local maxSlew = SWP2_SLEW_SPEED_DEG * dt
    swp2CurYaw = approach_angle_deg(swp2CurYaw, wantYaw, maxSlew)
    swp2CurPitch = approach_angle_deg(swp2CurPitch, wantPitch, maxSlew)

    -- Enforce 3-piece native mesh visibility, lift & gimbal rotation every tick:
    -- visual SWP2 uses smooth slewed (swp2CurPitch, swp2CurYaw) with fixed lowercase `pitch` (full -32..-42 to +85 deg arc!),
    -- while dedicated WeaponSockets muzzle adapters snap in World Space via KismetMathLibrary:FindLookAtRotation!
    if swp2DeployAlpha > 0.01 then
        local t = swp2DeployAlpha
        local ease = t * t * (3.0 - 2.0 * t)
        local relZ = SWP2_STOW_Z + (SWP2_GIMBAL_PIVOT.deployZOffset - SWP2_STOW_Z) * ease
        local useRigP = emlbAimValid and rigPitch or swp2CurPitch
        local useRigY = emlbAimValid and rigYaw or swp2CurYaw
        apply_swp2_visual_state(plane, swp2, true, relZ, swp2CurPitch, swp2CurYaw, useRigP, useRigY)
    else
        swp2CurYaw = 0.0
        swp2CurPitch = 0.0
        YF29Aim.rawPitch = 0.0
        YF29Aim.rawYaw = 0.0
        apply_swp2_visual_state(plane, swp2, false, 0.0, 0.0, 0.0, 0.0, 0.0)
    end

    -- Keep Xi-style WeaponSockets muzzle adapters synced to live barrel tips & FindLookAtRotation(muzzle, leadPos)
    if weaponOpsActive then
        YF29Aim.update_emlb_muzzle_adapters(plane, swp2, selected, emlbAimValid and emlbAimLeadPos or nil)
    end

    -- One-time readback verification that SWP2 actually applied non-zero vertical pitch in UE5
    -- (USceneComponent exposes RelativeRotation property directly, not K2_GetRelativeRotation!)
    if selected and emlbAimValid and swp2DeployAlpha > 0.9 and math.abs(swp2CurPitch) >= 4.0 and YF29Aim.turretPitchLogCount < 3 then
        YF29Aim.turretPitchLogCount = YF29Aim.turretPitchLogCount + 1
        local curR = safe_get(swp2, "RelativeRotation")
        local rbP = (curR ~= nil) and (curR.pitch or curR.Pitch) or -999
        local rbY = (curR ~= nil) and curR.Yaw or -999
        log(string.format(
            "SWP2 Pitch Readback #%d: cmd=(P=%.1f,Y=%.1f) actual=(P=%.1f,Y=%.1f)",
            YF29Aim.turretPitchLogCount, swp2CurPitch, swp2CurYaw, tonumber(rbP) or -999, tonumber(rbY) or -999
        ))
    end

    -- Update closed nose gear bay door cover (throttled internally to 4Hz with zero closure churn)
    YF29Audio.sync_landing_gear_cover(plane, false)

    -- Isolated audio detector runs AFTER turret animation so audio can never block turret deployment
    if weaponOpsActive then
        local okAud, audErr = pcall(YF29Audio.tick_weapon_audio, plane, swp2, now)
        if (not okAud) and (not YF29Audio.tickErrLogged) then
            YF29Audio.tickErrLogged = true
            log("WARN: YF29Audio.tick_weapon_audio error: " .. tostring(audErr))
        end
    end

    -- Plan 2 F <-> G <-> B transformation + Stage T2 driver (isolated pcall; zero impact on F-mode when idle)
    if YF29Audio.transformMod ~= nil then
        local is6AamSel = weaponOpsActive and YF29Audio.is_6aam_selected(plane) or false
        local okTf, tfErr = pcall(YF29Audio.transformMod.tick, plane, now, YF29Aim.inMissionWorld, YF29Audio, is6AamSel, swp2DeployAlpha, swp2CurPitch, swp2CurYaw)
        if (not okTf) and (not YF29Audio.tfErrLogged) then
            YF29Audio.tfErrLogged = true
            log("WARN: YF29Transform.tick error: " .. tostring(tfErr))
        end
    end
end

-- Native single-threaded GameThread tick (zero LoopAsync background thread -> zero Lua Registry ref race!)
local function safe_swp2_tick()
    swp2TickQueued = false
    if mapTransitionPaused then
        return false
    end
    if not yf29Active then
        if next(YF29Audio.visualPlanes) ~= nil then
            pcall(YF29Audio.tick_non_combat_visuals, os.clock())
        end
        return false
    end
    local ok, err = pcall(tick_swp2_deploy_animation)
    if (not ok) and (not YF29Audio.tickErrLogged) then
        YF29Audio.tickErrLogged = true
        log("WARN: tick_swp2_deploy_animation error: " .. tostring(err))
    end
    return false
end

local function ensure_swp2_anim_loop()
    if swp2LoopStarted then
        return
    end
    swp2LoopStarted = true
    swp2LastTickClock = os.clock()
    -- Primary: UE4SS native single-threaded 60Hz GameThread loop (16ms for tight EMLB socket tracking; zero LoopAsync!)
    local okDelay, resDelay = pcall(LoopInGameThreadWithDelay, 16, safe_swp2_tick)
    if okDelay and resDelay ~= false then
        log("Turret & Audio loop started via LoopInGameThreadWithDelay (16ms GameThread).")
        return
    end
    local okFrames, resFrames = pcall(LoopInGameThreadAfterFrames, 2, safe_swp2_tick)
    if okFrames and resFrames ~= false then
        log("Turret & Audio loop started via LoopInGameThreadAfterFrames (2 frames GameThread).")
        return
    end
    -- Last-resort fallback with self-healing 0.5s lease (never permanently deadlocks)
    log("Fallback: Turret & Audio loop using LoopAsync (50ms) with self-healing lease.")
    local queuedAt = 0.0
    LoopAsync(50, function()
        local t = os.clock()
        if (not mapTransitionPaused) and yf29Active and ((not swp2TickQueued) or (t - queuedAt > 0.5)) then
            swp2TickQueued = true
            queuedAt = t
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
    emlbFallbackCachedTarget = nil
    emlbFallbackNextScanClock = 0.0
    swp2HudLogDone = false
    emlbAmmoLastActName = ""
    emlbAmmoSlotIndex = nil
    emlbAmmoMaxKnown = 0
    emlbAmmoNextRegenClock = 0.0
    emlbAmmoRegenLogCount = 0
    for i = 1, #pendingMicroSwaps do pendingMicroSwaps[i] = nil end
    pendingMicroSwapQueued = false
    YF29Aim.inMissionWorld = false
    YF29Aim.reset_caches()
    YF29Audio.clear_retained_classes()
    YF29Audio.reset_for_map()
    if YF29Audio.transformMod ~= nil then
        pcall(YF29Audio.transformMod.reset_for_map)
    end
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
    emlbFallbackCachedTarget = nil
    emlbFallbackNextScanClock = 0.0
    emlbAmmoLastActName = ""
    emlbAmmoSlotIndex = nil
    emlbAmmoMaxKnown = 0
    emlbAmmoNextRegenClock = 0.0
    emlbAmmoRegenLogCount = 0
    YF29Aim.inMissionWorld = false
    YF29Aim.reset_caches()
    YF29Audio.clear_retained_classes()
    YF29Audio.reset_for_map()
    if YF29Audio.transformMod ~= nil then
        pcall(YF29Audio.transformMod.reset_for_map)
    end
    nextPlaneSearchClock = os.clock() + 3.0
    nextHudSearchClock = os.clock() + 3.0
    mapTransitionPaused = false
    -- ALWAYS pre-bind ONLY the 3 lightweight SPW classes (6AAM/EMLB/IEWS, ~35ms once, zero VFX/Audio/Mesh preload)
    -- onto Default__BP_PlayerPlane_PP0026_su47_C after every map load so mission BeginPlay NEVER sees vanilla SAAM/UGB/HPAA ("-----")!
    -- Keep heavy combat asset preload (VFX/Audio/Mesh/Base classes) strictly gated to real /Ingame/ mission maps (zero Hangar/Wingman stutter!).
    ExecuteInGameThread(function()
        local worldObj = nil
        pcall(function() worldObj = FindFirstOf("World") end)
        local wName = get_full_name(worldObj)
        local isMission = YF29Aim.is_ingame_mission_name(wName)
        YF29Aim.inMissionWorld = isMission
        YF29Audio.inHangarMenu = not isMission
        bind_su47_archetype(true)
        if isMission then
            YF29Aim.schedule_staggered_preload()
        end
    end)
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
                local okSet = pcall(function()
                    cdo.ObjectTypes = merged
                end)
                if okSet and not YF29Aim.sixAamObjTypesLogged then
                    YF29Aim.sixAamObjTypesLogged = true
                    local afterTypes = read_tarray_ints(safe_get(cdo, "ObjectTypes"))
                    log(string.format(
                        "Synced 6AAM Air+Ground ObjectTypes on %s: {%s} -> {%s}",
                        key, table.concat(curTypes, ","), table.concat(afterTypes, ",")
                    ))
                end
            end
        end
    end
end

function YF29Aim.sync_emlb_radius_curves_cdo(allowLoad)
    -- Clear vanilla EML RayCastRadiusMetersCurve / RayCastRadiusMPMetersCurve so flat 1400 cm RayCastRadius takes effect!
    for _, key in ipairs({ "sp2", "sp2Base" }) do
        local cdo = get_cdo_for_key(key, allowLoad)
        if is_valid(cdo) then
            local snap = YF29Aim.emlbCurveSnapshots[key]
            if snap == nil then
                snap = {}
                YF29Aim.emlbCurveSnapshots[key] = snap
            end
            for _, propName in ipairs({ "RayCastRadiusMetersCurve", "RayCastRadiusMPMetersCurve" }) do
                local cur = safe_get(cdo, propName)
                if is_valid(cur) then
                    if snap[propName] == nil then
                        snap[propName] = cur
                    end
                    YF29Audio.clear_uobject_prop(cdo, propName)
                end
            end
        end
    end
end

function YF29Aim.restore_emlb_radius_curves_cdo()
    for key, snap in pairs(YF29Aim.emlbCurveSnapshots) do
        local cdo = get_cdo_for_key(key, false)
        if is_valid(cdo) and type(snap) == "table" then
            for propName, origCurve in pairs(snap) do
                if is_valid(origCurve) then
                    safe_set(cdo, propName, origCurve)
                end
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

-- PhysicalMaterialType enum values for metallic / armor / boss / aircraft gun impacts (preserves Sea/Ground/Ice splashes)
local GUN_ENERGY_HIT_MAT_SET = {
    [0]  = true, -- Default
    [16] = true, -- HeavyMetal
    [17] = true, -- LightMetal
    [22] = true, -- Barrier
    [23] = true, -- Boss
    [27] = true, -- Building
    [28] = true, -- BossDamage
    [30] = true, -- BossNoDamage
    [31] = true, -- DFMNPC
}

local function should_replace_gun_hit_vfx(physMatKey, curVfx)
    local fn = get_full_name(curVfx)
    if fn:find("MachineGunHit", 1, true) ~= nil then
        return true
    end
    if physMatKey ~= nil and GUN_ENERGY_HIT_MAT_SET[physMatKey] and is_valid(curVfx) then
        if fn:find("WaterImpact", 1, true) == nil and fn:find("GroundImpact", 1, true) == nil and fn:find("IcebergImpact", 1, true) == nil then
            return true
        end
    end
    return false
end

function YF29Audio.same_uobj(a, b)
    if (not is_valid(a)) or (not is_valid(b)) then
        return false
    end
    local ok1, addr1 = pcall(YF29Audio._get_addr, a)
    local ok2, addr2 = pcall(YF29Audio._get_addr, b)
    return ok1 and ok2 and addr1 ~= nil and addr1 == addr2
end

local function patch_gun_vfx_on_object(gunObj, snapKey, muzzleNs, hitNs)
    if not is_valid(gunObj) then
        return 0, 0, 0, 0
    end
    local snap = nil
    if snapKey ~= nil then
        vanillaGunVfxSnapshots[snapKey] = vanillaGunVfxSnapshots[snapKey] or {
            baseParams = {},
            mapParams = {},
        }
        snap = vanillaGunVfxSnapshots[snapKey]
    end

    local muzzleCnt, modCnt, baseCnt, mapCnt = 0, 0, 0, 0

    -- 1. Ice-blue / pure-white core PLSL Muzzle Flash (replaces vanilla orange gunpowder flame + smoke)
    if is_valid(muzzleNs) then
        local curMuz = safe_get(gunObj, "MuzzleFlashParticle_Niagara")
        if snap ~= nil and not snap.muzzleCaptured then
            snap.muzzleCaptured = true
            snap.muzzleNiagara = curMuz
        end
        if (not YF29Audio.same_uobj(curMuz, muzzleNs)) and safe_set(gunObj, "MuzzleFlashParticle_Niagara", muzzleNs) then
            muzzleCnt = muzzleCnt + 1
        end
    end

    -- 2. Energy Hit Sparks + Lightning Flash on Aircraft/NPC/Boss impacts (preserves water/ground splashes)
    if is_valid(hitNs) then
        local mod = safe_get(gunObj, "CollisionEffectModule")
        if is_valid(mod) then
            for _, fieldName in ipairs({ "OnOtherPlaneCollisionParticle_Niagara", "OnOtherPlaneCollisionParticleForDebris_Niagara" }) do
                local curModVfx = safe_get(mod, fieldName)
                if snap ~= nil and snap[fieldName .. "_captured"] ~= true then
                    snap[fieldName .. "_captured"] = true
                    snap[fieldName] = curModVfx
                end
                if (not YF29Audio.same_uobj(curModVfx, hitNs)) and safe_set(mod, fieldName, hitNs) then
                    modCnt = modCnt + 1
                end
            end
        end

        -- OnBaseCollisionEffect.Parameters[i].VFX_Niagara
        pcall(function()
            local baseEff = gunObj.OnBaseCollisionEffect
            if baseEff ~= nil and baseEff.Parameters ~= nil then
                baseEff.Parameters:ForEach(function(idx, elem)
                    local entry = elem:get()
                    if entry ~= nil then
                        local curVfx = entry.VFX_Niagara
                        if should_replace_gun_hit_vfx(0, curVfx) then
                            if snap ~= nil and snap.baseParams[idx] == nil then
                                snap.baseParams[idx] = curVfx
                            end
                            if not YF29Audio.same_uobj(curVfx, hitNs) then
                                entry.VFX_Niagara = hitNs
                                baseCnt = baseCnt + 1
                            end
                        end
                    end
                end)
            end
        end)

        -- OnCollisionEffects[PhysMat].Parameters[i].VFX_Niagara
        pcall(function()
            local effMap = gunObj.OnCollisionEffects
            if effMap ~= nil then
                effMap:ForEach(function(kElem, vElem)
                    local pMat = nil
                    pcall(function()
                        pMat = kElem:get()
                    end)
                    local arrWrap = nil
                    pcall(function()
                        arrWrap = vElem:get()
                    end)
                    if arrWrap ~= nil and arrWrap.Parameters ~= nil then
                        arrWrap.Parameters:ForEach(function(pIdx, pElem)
                            local entry = pElem:get()
                            if entry ~= nil then
                                local curVfx = entry.VFX_Niagara
                                if should_replace_gun_hit_vfx(pMat, curVfx) then
                                    local mapKey = tostring(pMat) .. ":" .. tostring(pIdx)
                                    if snap ~= nil and snap.mapParams[mapKey] == nil then
                                        snap.mapParams[mapKey] = curVfx
                                    end
                                    if not YF29Audio.same_uobj(curVfx, hitNs) then
                                        entry.VFX_Niagara = hitNs
                                        mapCnt = mapCnt + 1
                                    end
                                end
                            end
                        end)
                    end
                end)
            end
        end)
    end

    return muzzleCnt, modCnt, baseCnt, mapCnt
end

function YF29Audio.patch_live_gun_muzzle_niagara_comps(muzzleNs, extraPlane)
    if not is_valid(muzzleNs) then
        return 0
    end
    local swapped = 0
    local okCls, ncCls = pcall(StaticFindObject, "/Script/Niagara.NiagaraComponent")
    if not (okCls and is_valid(ncCls)) then
        return 0
    end
    local origGunMuz = vanillaGunVfxSnapshots["gun"] and vanillaGunVfxSnapshots["gun"].muzzleNiagara or nil
    local origGunBaseMuz = vanillaGunVfxSnapshots["gunBase"] and vanillaGunVfxSnapshots["gunBase"].muzzleNiagara or nil
    local function scan_actor(actObj)
        if not is_valid(actObj) then
            return
        end
        pcall(function()
            local comps = actObj:K2_GetComponentsByClass(ncCls)
            if comps == nil then
                return
            end
            comps:ForEach(function(_, elem)
                local nc = elem:get()
                if is_valid(nc) then
                    local curAsset = safe_get(nc, "Asset")
                    if is_valid(curAsset) and (not YF29Audio.same_uobj(curAsset, muzzleNs)) then
                        -- Primary: exact UObject pointer match against captured vanilla GUN CDO muzzle asset (zero name guesswork!)
                        local matched = YF29Audio.same_uobj(curAsset, origGunMuz)
                            or YF29Audio.same_uobj(curAsset, origGunBaseMuz)
                        if not matched then
                            local anLow = get_full_name(curAsset):lower()
                            if (anLow:find("muzzle", 1, true) or anLow:find("flash", 1, true)) and (
                                anLow:find("gun", 1, true)
                                or anLow:find("machine", 1, true)
                                or anLow:find("vulcan", 1, true)
                                or anLow:find("mg", 1, true)
                                or anLow:find("bullet", 1, true)
                            ) then
                                matched = true
                            end
                        end
                        if matched then
                            local okSet = pcall(function() nc:SetAsset(muzzleNs, false) end)
                            if okSet then
                                swapped = swapped + 1
                            end
                        end
                    end
                end
            end)
        end)
    end
    local function scan_plane_and_weapons(pl)
        if not is_valid(pl) then
            return
        end
        scan_actor(pl)
        local act = safe_get(pl, "PlayerWeaponActivator")
        if is_valid(act) then
            for _, arrName in ipairs({ "SpawnedWeapons", "ActiveWeapons" }) do
                local arr = safe_get(act, arrName)
                if arr ~= nil then
                    local okN, cnt = pcall(YF29Audio._read_arr_num, arr)
                    if okN and type(cnt) == "number" and cnt > 0 then
                        for i = 1, cnt do
                            local okE, w = pcall(YF29Audio._read_arr_elem, arr, i)
                            if okE and is_valid(w) then
                                local fn = get_full_name(w):lower()
                                if fn:find("bp_plwp_gun_", 1, true) then
                                    scan_actor(w)
                                end
                            end
                        end
                    end
                end
            end
        end
    end
    if is_valid(cachedYf29Plane) then
        scan_plane_and_weapons(cachedYf29Plane)
    end
    if is_valid(extraPlane) and extraPlane ~= cachedYf29Plane then
        scan_plane_and_weapons(extraPlane)
    end
    for _, bObj in pairs(YF29Audio.gunPool) do
        scan_actor(bObj)
    end
    return swapped
end

-- Lightweight, crash-safe visual keep-alive during Cutscenes, Intro/Outro IGC, and Post-Mission Replays:
--   1. Keeps all YF-29 Emissive Lights & Fold Quartz crystals (including big cockpit crystals) lit at 4Hz;
--   2. In Post-Mission Replay (bIsReplayMode == true), syncs GUN energy Niagara VFX onto the replay plane;
--   3. In Post-Mission Replay, detects replayed EMLB shots and smoothly deploys & slews SWP2 dorsal turret!
function YF29Audio.tick_non_combat_visuals(now)
    -- Skip if world is paused or in Hangar/Menu
    if YF29Audio.inHangarMenu or not YF29Aim.inMissionWorld then
        return
    end
    local isPaused = false
    if is_valid(cachedYf29Plane) then
        pcall(function()
            local gs = YF29Audio.get_gameplay_statics()
            if is_valid(gs) then
                isPaused = (gs:IsGamePaused(cachedYf29Plane) == true)
            end
        end)
    end
    if isPaused then
        return
    end

    -- Ensure cachedYf29Plane is in visualPlanes
    if is_valid(cachedYf29Plane) then
        YF29Audio.register_visual_plane(cachedYf29Plane)
    end

    -- Collect valid non-destroying YF-29 planes (Cutscene clones + main plane + Replay plane)
    local replayPlane = nil
    local validCount = 0
    for addr, p in pairs(YF29Audio.visualPlanes) do
        local keep = false
        if is_valid(p) then
            local okD, dest = pcall(function() return p:IsActorBeingDestroyed() end)
            if okD and not dest then
                keep = true
                validCount = validCount + 1
                local isRep = false
                pcall(function() isRep = (p.bIsReplayMode == true) end)
                if isRep then
                    replayPlane = p
                end
            end
        end
        if not keep then
            YF29Audio.visualPlanes[addr] = nil
        end
    end

    -- Low-rate fallback discovery ONLY while non-combat & no replay plane seen yet (catches replay planes spawned silently)
    if (not is_valid(replayPlane)) and now >= YF29Audio.nextReplayPlaneScanClock then
        YF29Audio.nextReplayPlaneScanClock = now + 2.0
        local okAll, list = pcall(FindAllOf, "LivePlayerPlane")
        if okAll and type(list) == "table" then
            for _, p in ipairs(list) do
                if is_valid(p) then
                    local fn = get_full_name(p)
                    if (not fn:find("Default__", 1, true)) and (fn:find("BP_PlayerPlane_PP0026_su47", 1, true) ~= nil) then
                        YF29Audio.register_visual_plane(p)
                        local isRep = false
                        pcall(function() isRep = (p.bIsReplayMode == true) end)
                        if isRep then
                            replayPlane = p
                        end
                    end
                end
            end
        end
    end

    -- 1. 4Hz Emissive Lights & Gear Cover Keep-Alive on ALL active YF-29 Cutscene/Replay planes
    if now >= YF29Audio.nextNonCombatEmissiveClock then
        YF29Audio.nextNonCombatEmissiveClock = now + 0.25
        for _, p in pairs(YF29Audio.visualPlanes) do
            if is_valid(p) then
                YF29Audio.sync_emissive_lights(p)
                YF29Audio.sync_landing_gear_cover(p, true)
            end
        end
    end

    -- 2. Post-Mission Replay Support (GUN Energy VFX + Dorsal Turret SWP2 Deploy & Beam Tracking)
    if not is_valid(replayPlane) then
        return
    end

    local rpAddr = YF29Audio.get_safe_addr(replayPlane)
    if not YF29Audio.replayLogDone then
        YF29Audio.replayLogDone = true
        log(string.format("YF-29 Replay Visual Sync active on %s (Emissive + GUN VFX + SWP2 Turret).", get_full_name(replayPlane)))
    end

    -- Hide unused donor pylons on freshly spawned replay plane (never touches missile actors!)
    if rpAddr ~= 0 and YF29Audio.replayStowedAddr ~= rpAddr then
        YF29Audio.replayStowedAddr = rpAddr
        YF29Audio.replayTurretAlpha = 0.0
        YF29Audio.replayTurretYaw = 0.0
        YF29Audio.replayTurretPitch = 0.0
        YF29Audio.replayEmlbHoldUntil = 0.0
        for _, cname in ipairs({ "SWP1", "SWP3", "SWP4", "SWP5", "SWP6" }) do
            local comp = safe_get(replayPlane, cname)
            if is_valid(comp) then
                pcall(YF29Audio._hide_comp_tree, comp)
            end
        end
        swp2StowedApplied = false
        local swp2Init = safe_get(replayPlane, "SWP2")
        if is_valid(swp2Init) then
            apply_swp2_visual_state(replayPlane, swp2Init, false, 0.0, 0.0, 0.0, 0.0, 0.0)
        end
        if is_valid(retainedGunMuzzleNiagara) then
            YF29Audio.patch_live_gun_muzzle_niagara_comps(retainedGunMuzzleNiagara, replayPlane)
        end
    end

    -- 1Hz Replay GUN Niagara VFX sync + ActiveWeapons EMLB/GUN check
    if now >= YF29Audio.nextReplayVfxClock then
        YF29Audio.nextReplayVfxClock = now + 1.0
        if is_valid(retainedGunMuzzleNiagara) then
            YF29Audio.patch_live_gun_muzzle_niagara_comps(retainedGunMuzzleNiagara, replayPlane)
        end
        local rpAct = safe_get(replayPlane, "PlayerWeaponActivator")
        if is_valid(rpAct) then
            local arr = safe_get(rpAct, "ActiveWeapons")
            if arr ~= nil then
                local okN, cnt = pcall(YF29Audio._read_arr_num, arr)
                if okN and type(cnt) == "number" and cnt > 0 then
                    for i = 1, math.min(64, cnt) do
                        local okE, w = pcall(YF29Audio._read_arr_elem, arr, i)
                        if okE and is_valid(w) then
                            local fn = get_full_name(w):lower()
                            if fn:find("bp_plwp_gun_", 1, true) then
                                patch_gun_vfx_on_object(w, nil, retainedGunMuzzleNiagara, retainedGunHitNiagara)
                            elseif fn:find("bp_plwp_eml_", 1, true) then
                                local okA, alive = pcall(YF29Audio._read_bullet_state, w)
                                if okA and alive then
                                    YF29Audio.notify_replay_emlb_shot(w, now)
                                end
                            end
                        end
                    end
                end
            end
        end
    end

    -- Also check active EMLB & GUN pools at 60Hz for instant Replay turret trigger + Replay weapon audio!
    YF29Audio.tick_replay_weapon_audio(replayPlane, safe_get(replayPlane, "SWP2"), now)

    -- Smooth 60Hz Replay Dorsal Turret Deploy / Track / Stow animation
    local swp2 = safe_get(replayPlane, "SWP2")
    if not is_valid(swp2) then
        return
    end
    local dt = now - YF29Audio.replayLastTickClock
    if dt <= 0.0 or dt > 0.25 then
        dt = 0.05
    end
    YF29Audio.replayLastTickClock = now

    local wantDeploy = (now < YF29Audio.replayEmlbHoldUntil)
    local targetAlpha = wantDeploy and 1.0 or 0.0
    local step = dt / SWP2_DEPLOY_DURATION
    if YF29Audio.replayTurretAlpha < targetAlpha then
        YF29Audio.replayTurretAlpha = math.min(targetAlpha, YF29Audio.replayTurretAlpha + step)
    elseif YF29Audio.replayTurretAlpha > targetAlpha then
        YF29Audio.replayTurretAlpha = math.max(targetAlpha, YF29Audio.replayTurretAlpha - step)
    end

    local maxSlew = SWP2_SLEW_SPEED_DEG * dt
    local wantP = wantDeploy and YF29Audio.replayEmlbTargetPitch or 0.0
    local wantY = wantDeploy and YF29Audio.replayEmlbTargetYaw or 0.0
    YF29Audio.replayTurretYaw = approach_angle_deg(YF29Audio.replayTurretYaw, wantY, maxSlew)
    YF29Audio.replayTurretPitch = approach_angle_deg(YF29Audio.replayTurretPitch, wantP, maxSlew)

    -- Replay F <-> G <-> B transformation + M30 hover + gunpod + EMLB turret + DX leg bay playback!
    local rpTransformed = false
    if YF29Audio.transformMod ~= nil and type(YF29Audio.transformMod.tick_replay) == "function" then
        local okRT, resRT = pcall(
            YF29Audio.transformMod.tick_replay,
            replayPlane, now, YF29Audio,
            YF29Audio.replayTurretAlpha, YF29Audio.replayTurretPitch, YF29Audio.replayTurretYaw
        )
        if okRT and resRT == true then
            rpTransformed = true
        elseif (not okRT) and (not YF29Audio.replayTfErrLogged) then
            YF29Audio.replayTfErrLogged = true
            log("WARN: YF29Transform.tick_replay error: " .. tostring(resRT))
        end
    end

    if not rpTransformed then
        if YF29Audio.replayTurretAlpha > 0.01 then
            local t = YF29Audio.replayTurretAlpha
            local ease = t * t * (3.0 - 2.0 * t)
            local relZ = SWP2_STOW_Z + (SWP2_GIMBAL_PIVOT.deployZOffset - SWP2_STOW_Z) * ease
            apply_swp2_visual_state(replayPlane, swp2, true, relZ, YF29Audio.replayTurretPitch, YF29Audio.replayTurretYaw, YF29Audio.replayTurretPitch, YF29Audio.replayTurretYaw)
        else
            YF29Audio.replayTurretYaw = 0.0
            YF29Audio.replayTurretPitch = 0.0
            apply_swp2_visual_state(replayPlane, swp2, false, 0.0, 0.0, 0.0, 0.0, 0.0)
        end
    end
end

local function sync_gun_energy_vfx_cdo(allowLoad)
    local muzzleNs = get_gun_muzzle_niagara(allowLoad)
    local hitNs = get_gun_hit_niagara(allowLoad)
    if (not is_valid(muzzleNs)) and (not is_valid(hitNs)) then
        return
    end

    local totMuz, totMod, totBase, totMap, totPool = 0, 0, 0, 0, 0
    for _, key in ipairs({ "gun", "gunBase" }) do
        local cdo = get_cdo_for_key(key, allowLoad)
        if is_valid(cdo) then
            local m, md, b, mp = patch_gun_vfx_on_object(cdo, key, muzzleNs, hitNs)
            totMuz = totMuz + m
            totMod = totMod + md
            totBase = totBase + b
            totMap = totMap + mp
        end
    end

    -- Patch already-pooled player gun actors in O(poolSize) instead of a full GUObjectArray FindAllOf("LiveBullet") scan!
    for _, bObj in pairs(YF29Audio.gunPool) do
        if is_valid(bObj) then
            local m, md, b, mp = patch_gun_vfx_on_object(bObj, nil, muzzleNs, hitNs)
            if (m + md + b + mp) > 0 then
                totPool = totPool + 1
            end
        end
    end

    local liveCompSwapped = YF29Audio.patch_live_gun_muzzle_niagara_comps(muzzleNs)

    if (not gunVfxLogDone) or (totMuz + totMod + totBase + totMap + totPool + liveCompSwapped) > 0 then
        gunVfxLogDone = true
        log(string.format(
            "Applied YF-29 GUN Energy VFX (Muzzle=%s, Hit=%s): muzzle=%d mod=%d base=%d map=%d pooled=%d liveComp=%d",
            is_valid(muzzleNs) and get_full_name(muzzleNs):match("([^%.]+)$") or "NONE",
            is_valid(hitNs) and get_full_name(hitNs):match("([^%.]+)$") or "NONE",
            totMuz, totMod, totBase, totMap, totPool, liveCompSwapped
        ))
    end
end

local function restore_gun_energy_vfx_cdo()
    for key, snap in pairs(vanillaGunVfxSnapshots) do
        local cdo = get_cdo_for_key(key, false)
        if is_valid(cdo) and type(snap) == "table" then
            if snap.muzzleCaptured and is_valid(snap.muzzleNiagara) then
                safe_set(cdo, "MuzzleFlashParticle_Niagara", snap.muzzleNiagara)
            end
            local mod = safe_get(cdo, "CollisionEffectModule")
            if is_valid(mod) then
                for _, fieldName in ipairs({ "OnOtherPlaneCollisionParticle_Niagara", "OnOtherPlaneCollisionParticleForDebris_Niagara" }) do
                    if snap[fieldName .. "_captured"] and is_valid(snap[fieldName]) then
                        safe_set(mod, fieldName, snap[fieldName])
                    end
                end
            end
            pcall(function()
                local baseEff = cdo.OnBaseCollisionEffect
                if baseEff ~= nil and baseEff.Parameters ~= nil then
                    baseEff.Parameters:ForEach(function(idx, elem)
                        local orig = snap.baseParams[idx]
                        local entry = elem:get()
                        if entry ~= nil and is_valid(orig) then
                            entry.VFX_Niagara = orig
                        end
                    end)
                end
            end)
            pcall(function()
                local effMap = cdo.OnCollisionEffects
                if effMap ~= nil then
                    effMap:ForEach(function(kElem, vElem)
                        local pMat = nil
                        pcall(function()
                            pMat = kElem:get()
                        end)
                        local arrWrap = nil
                        pcall(function()
                            arrWrap = vElem:get()
                        end)
                        if arrWrap ~= nil and arrWrap.Parameters ~= nil then
                            arrWrap.Parameters:ForEach(function(pIdx, pElem)
                                local orig = snap.mapParams[tostring(pMat) .. ":" .. tostring(pIdx)]
                                local entry = pElem:get()
                                if entry ~= nil and is_valid(orig) then
                                    entry.VFX_Niagara = orig
                                end
                            end)
                        end
                    end)
                end
            end)
        end
    end
    gunVfxLogDone = false
end

function YF29Audio.mute_on_obj(obj, snapKey)
    if not is_valid(obj) then
        return 0
    end
    local snap = nil
    if snapKey ~= nil then
        YF29Audio.vanillaSnapshots[snapKey] = YF29Audio.vanillaSnapshots[snapKey] or {}
        snap = YF29Audio.vanillaSnapshots[snapKey]
    end
    local muted = 0
    for _, propName in ipairs(YF29Audio.mutedProps) do
        local cur = safe_get(obj, propName)
        if is_valid(cur) then
            if snap ~= nil and snap[propName] == nil then
                snap[propName] = cur
            end
            if YF29Audio.clear_uobject_prop(obj, propName) then
                muted = muted + 1
            end
        end
    end
    return muted
end

function YF29Audio.sync_weapon_audio_cdo(allowLoad)
    -- Strictly scoped to YF-29 beam weapons ONLY (GUN + EMLB). Never touches MSL, 6AAM, IEWS, lock-on, warnings, or voices.
    local cdoMuted, poolMuted = 0, 0
    for _, key in ipairs({ "gun", "gunBase", "sp2", "sp2Base" }) do
        local cdo = get_cdo_for_key(key, allowLoad)
        if is_valid(cdo) then
            cdoMuted = cdoMuted + YF29Audio.mute_on_obj(cdo, key)
        end
    end

    -- Mute already-registered pooled GUN/EMLB actors in O(poolSize) (zero FindAllOf full GUObjectArray stall!)
    for _, bObj in pairs(YF29Audio.gunPool) do
        if is_valid(bObj) and YF29Audio.mute_on_obj(bObj, nil) > 0 then
            poolMuted = poolMuted + 1
        end
    end
    for _, bObj in pairs(YF29Audio.emlbPool) do
        if is_valid(bObj) and YF29Audio.mute_on_obj(bObj, nil) > 0 then
            poolMuted = poolMuted + 1
        end
    end

    if (not YF29Audio.muteLogDone) or (cdoMuted + poolMuted) > 0 then
        YF29Audio.muteLogDone = true
        log(string.format(
            "Muted vanilla GUN/EMLB Wwise events for YF-29 custom Macross 30 beam audio (cdoProps=%d, pooledActors=%d).",
            cdoMuted, poolMuted
        ))
    end
end

function YF29Audio.restore_weapon_audio_cdo()
    for key, snap in pairs(YF29Audio.vanillaSnapshots) do
        local cdo = get_cdo_for_key(key, false)
        if is_valid(cdo) and type(snap) == "table" then
            for propName, origEvent in pairs(snap) do
                if is_valid(origEvent) then
                    safe_set(cdo, propName, origEvent)
                end
            end
        end
    end
    YF29Audio.muteLogDone = false
end

enable_yf29_weapon_profiles = function(allowLoad, force)
    local now = os.clock()
    if not force and (now - lastProfileApplyClock) < 0.8 then
        return
    end
    lastProfileApplyClock = now

    local appliedTypes = 0
    for wid, spec in pairs(YF29_WEAPON_PROFILES) do
        local cdo = get_cdo_for_key(spec.classKey, allowLoad)
        if is_valid(cdo) then
            snapshot_cdo(spec.classKey, cdo, spec.props)
            if wid ~= WID_IEWS and wid ~= WID_MG then
                YF29Aim.clear_weapon_settings_ids(cdo, spec.classKey)
            end
            if apply_props(cdo, spec.props) > 0 then
                appliedTypes = appliedTypes + 1
            end
        end
        if spec.extraClassKeys then
            for _, extraKey in ipairs(spec.extraClassKeys) do
                local extraCdo = get_cdo_for_key(extraKey, allowLoad)
                if is_valid(extraCdo) then
                    snapshot_cdo(extraKey, extraCdo, spec.props)
                    if wid ~= WID_IEWS and wid ~= WID_MG then
                        YF29Aim.clear_weapon_settings_ids(extraCdo, extraKey)
                    end
                    apply_props(extraCdo, spec.props)
                end
            end
        end
    end

    sync_6aam_air_ground_collision_cdo(allowLoad)
    YF29Aim.sync_emlb_radius_curves_cdo(allowLoad)
    sync_gun_energy_vfx_cdo(allowLoad)
    YF29Audio.sync_weapon_audio_cdo(allowLoad)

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
    YF29Aim.restore_weapon_settings_ids()
    YF29Aim.restore_emlb_radius_curves_cdo()
    restore_gun_energy_vfx_cdo()
    YF29Audio.restore_weapon_audio_cdo()
    lastProfileApplyClock = 0.0
    microSwapLogCount = 0
    sixAamSalvoIndex = 0
    if restoredTypes > 0 then
        log(string.format("Restored vanilla weapon CDOs for %d class(es) (non-YF29 aircraft active).", restoredTypes))
    end
end

local function flush_pending_micro_swaps()
    pendingMicroSwapQueued = false
    if mapTransitionPaused or not yf29Active then
        for i = 1, #pendingMicroSwaps do pendingMicroSwaps[i] = nil end
        return
    end
    local count = #pendingMicroSwaps
    for i = 1, count do
        local wObj = pendingMicroSwaps[i]
        pendingMicroSwaps[i] = nil
        if is_valid(wObj) then
            swap_missile_actor_to_micro(wObj, true)
        end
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
    -- High-frequency Gunpod beam pulse: register in pool + synchronously patch VFX/props/mute using already-loaded assets
    if fname:find("gun", 1, true) then
        YF29Audio.register_gun_bullet(weaponObj)
        YF29Audio.gunPending = true
        local mgSpec = YF29_WEAPON_PROFILES[WID_MG]
        if mgSpec then
            apply_props(weaponObj, mgSpec.props)
        end
        local tfActive = (YF29Audio.transformMod ~= nil and YF29Audio.transformMod.is_transformed())
        patch_gun_vfx_on_object(weaponObj, nil, tfActive and nil or retainedGunMuzzleNiagara, retainedGunHitNiagara)
        if tfActive then
            safe_set(weaponObj, "MuzzleFlashParticle_Niagara", nil)
            safe_set(weaponObj, "MuzzleFlashParticle", nil)
        end
        YF29Audio.mute_on_obj(weaponObj, nil)
        if tfActive then
            local gNow = os.clock()
            local pl = is_valid(cachedYf29Plane) and cachedYf29Plane or nil
            pcall(YF29Audio.transformMod.notify_gun_fired, gNow, pl)
            -- Do NOT call reaim_gun_bullet inside NotifyOnNewObject (pooled bullets are still at (0,0,0) 27km away!);
            -- LiveWeaponSlot handles Frame-0 native launch and OnInitialized #1 + burst poll verify after activation.
        end
        return
    end
    local wid = safe_get(weaponObj, "WeaponID")
    local isSixAam = (wid == WID_6AAM) or (fname:find("6aam", 1, true) ~= nil)
    local spec = wid and YF29_WEAPON_PROFILES[wid] or (isSixAam and YF29_WEAPON_PROFILES[WID_6AAM] or nil)
    if spec then
        apply_props(weaponObj, spec.props)
    end
    -- Cascading Itano Circus ripple wave: tight radial bloom & rapid booster ignition across 12 missiles
    -- (capped at 0.15s max delay so low-altitude ground strikes snap onto targets without slamming into terrain)
    if isSixAam then
        local now = os.clock()
        if (now - lastSixAamSpawnClock) > 0.22 then
            sixAamSalvoIndex = 0
        end
        lastSixAamSpawnClock = now
        sixAamSalvoIndex = (sixAamSalvoIndex % 12) + 1
        local waveStep = sixAamSalvoIndex - 1
        safe_set(weaponObj, "HomingDelayFromStart", 0.06 + (waveStep * 0.008))
        safe_set(weaponObj, "AccelerationDelayFromStart", 0.02 + (waveStep * 0.006))
        if YF29Audio.transformMod ~= nil then
            pcall(YF29Audio.transformMod.notify_6aam_fired, now)
            if YF29Audio.transformMod.is_transformed() then
                local capturedSalvo = sixAamSalvoIndex
                local pl = is_valid(cachedYf29Plane) and cachedYf29Plane or nil
                if is_valid(pl) then
                    pcall(YF29Audio.transformMod.reposition_6aam_to_leg_pod, weaponObj, pl, capturedSalvo)
                end
                ExecuteInGameThread(function()
                    if yf29Active and is_valid(weaponObj) and YF29Audio.transformMod.is_transformed() then
                        local p2 = is_valid(cachedYf29Plane) and cachedYf29Plane or find_live_yf29_plane()
                        if is_valid(p2) then
                            pcall(YF29Audio.transformMod.reposition_6aam_to_leg_pod, weaponObj, p2, capturedSalvo)
                        end
                    end
                end)
            end
        end
    end
    -- Auto-aim EMLB shot directly from the rotated dorsal twin cannon barrel tips toward the locked target's
    -- lead-predicted intercept point (pairs with zero-lag SWP4/SWP6 sockets + pooled-shot re-aim!).
    local isEmlb = (wid == WID_EMLB) or (fname:find("eml", 1, true) ~= nil) or (fname:find("EML", 1, true) ~= nil)
    if isEmlb then
        YF29Audio.register_emlb_bullet(weaponObj)
        YF29Audio.notify_replay_emlb_shot(weaponObj, os.clock())
        YF29Audio.clear_uobject_prop(weaponObj, "RayCastRadiusMetersCurve")
        YF29Audio.clear_uobject_prop(weaponObj, "RayCastRadiusMPMetersCurve")
        emlbBarrelIndex = (emlbBarrelIndex % 2) + 1
        local barrel = EMLB_MUZZLE_LOCAL[emlbBarrelIndex]
        if emlbAimValid and is_valid(emlbAimTarget) then
            safe_set(weaponObj, "TargetToHome", emlbAimTarget)
            safe_set(weaponObj, "cachedTarget", emlbAimTarget)
        end
        -- Defer 1 GameThread verification/re-aim pass (primary alignment is already Frame-0 via zero-lag SWP4/SWP6 sockets!)
        ExecuteInGameThread(function()
            if not (yf29Active and is_valid(weaponObj)) then
                return
            end
            local plane = is_valid(cachedYf29Plane) and cachedYf29Plane or find_live_yf29_plane()
            if not is_valid(plane) then
                return
            end
            local swp2 = safe_get(plane, "SWP2")
            local wAddr = YF29Audio.get_safe_addr(weaponObj)
            local isRep = false
            pcall(function() isRep = (plane.bIsReplayMode == true) end)
            if isRep then
                if wAddr ~= 0 then
                    YF29Audio.replayEmlbPool[wAddr] = weaponObj
                    YF29Audio.replayPrevEmlbAddrs[wAddr] = true
                end
                if not YF29Audio.replayAudioPaused then
                    YF29Audio.play_emlb(plane, swp2, barrel.sock, os.clock())
                end
            else
                if wAddr ~= 0 then
                    YF29Audio.prevEmlbAddrs[wAddr] = true
                end
                YF29Aim.reaim_emlb_shot(weaponObj, plane, swp2, barrel, "new")
                YF29Audio.play_emlb(plane, swp2, barrel.sock, os.clock())
            end
        end)
    end
    -- Defer 1 coalesced GameThread batch so 12-missile salvos schedule only 1 callback (zero closure storm)!
    local isMissileBp = (wid and MISSILE_SWAP_WIDS[wid])
        or fname:find("msl", 1, true)
        or fname:find("6aam", 1, true)
        or fname:find("8agm", 1, true)
    if isMissileBp then
        pendingMicroSwaps[#pendingMicroSwaps + 1] = weaponObj
        if not pendingMicroSwapQueued then
            pendingMicroSwapQueued = true
            ExecuteInGameThread(flush_pending_micro_swaps)
        end
    end
end

local function is_su47_player_plane(plane)
    if not is_valid(plane) then
        return false
    end
    local fullName = get_full_name(plane)
    if fullName:find("Default__", 1, true) or YF29Aim.is_hangar_or_menu_name(fullName) then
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
    -- Never treat Hangar / Menu showcase BP_PlayerPlane actors as live combat aircraft!
    if YF29Aim.is_hangar_or_menu_name(fullName) then
        return
    end

    local planeId = safe_get(plane, "PlaneTypeID")
    local isSu47 = (planeId == TARGET_PLANE_ID) or (fullName:find("BP_PlayerPlane_PP0026_su47", 1, true) ~= nil)

    if isSu47 then
        -- Register EVERY YF-29 plane instance (main combat plane, Cutscene/IGC clones, and Post-Mission Replay clones)
        -- so Emissive Lights stay lit across Cutscenes & Replays!
        YF29Audio.register_visual_plane(plane)
        local isReplayPlane = false
        pcall(function() isReplayPlane = (plane.bIsReplayMode == true) end)

        -- Guard against Mission014 cutscene/IGC dummy BP_PlayerPlane_PP0026_su47_C or Replay clones hijacking cachedYf29Plane!
        local newIsCtrl = false
        pcall(function() newIsCtrl = (plane:IsPlayerControlled() == true) end)
        local curIsLiveCtrl = false
        if is_valid(cachedYf29Plane) and cachedYf29Plane ~= plane then
            pcall(function() curIsLiveCtrl = (cachedYf29Plane:IsPlayerControlled() == true) end)
        end
        if isReplayPlane or (curIsLiveCtrl and (not newIsCtrl)) then
            -- Cutscene/IGC/Replay clone: keep emissive lights & hidden donor pylons active without disturbing live combat state
            ExecuteWithDelay(250, function()
                ExecuteInGameThread(function()
                    if is_valid(plane) then
                        YF29Audio.register_visual_plane(plane)
                        YF29Audio.enforce_hidden_mounts(plane)
                        YF29Audio.sync_emissive_lights(plane)
                        if isReplayPlane and is_valid(retainedGunMuzzleNiagara) then
                            YF29Audio.patch_live_gun_muzzle_niagara_comps(retainedGunMuzzleNiagara, plane)
                        end
                        ensure_swp2_anim_loop()
                    end
                end)
            end)
            return
        end

        local wasActive = yf29Active
        YF29Aim.inMissionWorld = true
        YF29Audio.inHangarMenu = false
        yf29Active = true
        cachedYf29Plane = plane
        swp2LastSelected = nil
        swp2CurrentPose = nil
        swp2StowedApplied = false
        swp2RigsMoved = false

        -- Apply 12-lock / 12-loaded CDOs BEFORE BeginPlay constructs EquippedWeapons & LockonSeekers!
        enable_yf29_weapon_profiles(allowLoad, not wasActive)

        -- Synchronously bind activator using already-loaded classes before BeginPlay constructs EquippedWeapons
        local act = safe_get(plane, "PlayerWeaponActivator")
        if is_valid(act) then
            bind_weapon_activator(act, "Spawned YF-29 PlayerPlane", allowLoad)
        end

        -- Single debounced GameThread follow-up after BeginPlay using staggered non-blocking preload
        ExecuteWithDelay(500, function()
            ExecuteInGameThread(function()
                if yf29Active and is_valid(plane) and YF29Aim.inMissionWorld then
                    YF29Aim.schedule_staggered_preload()
                    bind_su47_archetype(true)
                    enable_yf29_weapon_profiles(false, true)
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
                        "YF-29 Swarm Ready: PotentialTargets=%s MaxLoadedCount=%s StackMax=%s TargetType=%s AOE=%s Terrain=%s SWP1_Tube20=%s",
                        tostring(safe_get(sp1Cdo, "PotentialTargets")),
                        tostring(safe_get(sp1Cdo, "MaxLoadedCount")),
                        tostring(safe_get(sp1Cdo, "MultipleLockOnMaxNum")),
                        tostring(safe_get(sp1Cdo, "LockOnTargetType")),
                        tostring(safe_get(sp1Cdo, "AreaOfEffectDamage")),
                        tostring(safe_get(sp1Cdo, "bShouldConformToTerrain")),
                        tostring(hasTube20)
                    ))
                end
            end)
        end)
    else
        -- Only restore vanilla CDOs when an actual player-controlled non-YF29 aircraft is active and no YF-29 exists
        -- (ignores allied/cutscene LivePlayerPlane actors like Mission014 F-4E / F/A-18C!)
        if yf29Active and planeId ~= nil and planeId ~= 0 and planeId ~= TARGET_PLANE_ID then
            local otherIsCtrl = false
            pcall(function() otherIsCtrl = (plane:IsPlayerControlled() == true) end)
            if otherIsCtrl and find_live_yf29_plane() == nil then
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
    YF29Aim.syncedSaveAddr = nil
    ExecuteWithDelay(150, function()
        ExecuteInGameThread(function()
            sync_all_saves(true)
        end)
    end)
end)

NotifyOnNewObject("/Script/Live.LiveMenuBase", function(menuObj)
    local menuName = get_full_name(menuObj)
    local isHangar = YF29Aim.is_hangar_or_menu_name(menuName)
    if isHangar then
        YF29Audio.inHangarMenu = true
    end
    if not isHangar then
        return
    end
    -- Skip scheduling any GameThread work when already synced and not in combat (eliminates Hangar/Wingman UI hitches!)
    if (YF29Aim.syncedSaveAddr ~= nil) and (not yf29Active) then
        return
    end
    ExecuteInGameThread(function()
        sync_all_saves(false)
        -- Never synchronously LoadAsset() combat blueprints/VFX/audio while browsing Hangar/Wingman menus!
        -- Only restore vanilla CDOs when returning to Hangar/MainMenu with no live YF-29 plane.
        if yf29Active then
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
        if not isInstance then
            -- NEVER write to a Default__ CDO synchronously inside NotifyOnNewObject (StaticConstructObject / AsyncLoadingThread),
            -- and NEVER trigger blocking LoadAsset() while browsing Hangar / Wingman selection menus!
            ExecuteInGameThread(function()
                if not is_valid(act) then
                    return
                end
                local cdoAddr = YF29Audio.get_safe_addr(act)
                local now = os.clock()
                if cdoAddr ~= 0 and cdoAddr == YF29Audio.lastBoundCdoAddr and (now - YF29Audio.lastBoundCdoClock) < 0.5 then
                    return
                end
                -- Always bind ONLY the 3 lightweight SPW classes (6AAM/EMLB/IEWS) on Default__ CDO with allowLoad=true
                -- so live mission instances inherit 6AAM/EMLB/IEWS BEFORE Activator::BeginPlay (never "----- ---"),
                -- without ever triggering heavy VFX/Audio/Mesh preload in Hangar/Wingman menus!
                if bind_weapon_activator(act, "Su-47 CDO Archetype", true) then
                    YF29Audio.lastBoundCdoAddr = cdoAddr
                    YF29Audio.lastBoundCdoClock = now
                end
            end)
            return
        end
        if YF29Aim.is_hangar_or_menu_name(fname) then
            -- Hangar / Wingman-standby showcase BP_PlayerPlane instance: NEVER block GameThread with LoadAsset or start combat loop!
            ExecuteInGameThread(function()
                if is_valid(act) then
                    bind_weapon_activator(act, "Hangar YF-29 Activator", false)
                end
            end)
            return
        end
        YF29Aim.inMissionWorld = true
        YF29Audio.inHangarMenu = false
        local wasActive = yf29Active
        yf29Active = true
        -- Inject 12-target / 12-slot CDO values synchronously before Activator::BeginPlay initializes EquippedWeapons
        enable_yf29_weapon_profiles(false, not wasActive)
        -- Never call LoadAsset synchronously inside StaticConstructObject; WeaponClass-only address-safe bind
        if not bind_weapon_activator(act, "Live YF-29 Activator", false) then
            ExecuteInGameThread(function()
                if is_valid(act) then
                    bind_weapon_activator(act, "Live YF-29 Activator", true)
                end
                bind_su47_archetype(true)
                YF29Aim.schedule_staggered_preload()
                if yf29Active then
                    enable_yf29_weapon_profiles(false, true)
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

-- Post-hook /Script/Live.LiveWeaponBase:OnInitialized (matches XiAdmm):
-- AC8 Campaign DT_WeaponSettings overwrites shot damage, AntiShipDamageRate, AreaOfEffectDamage, ExplosionRadius,
-- and EML raycast fields during OnInitialized (on BOTH new AND object-pooled launches!).
-- Re-enforcing YF-29 profiles + Frame-0 EMLB FindLookAtRotation snap right here guarantees 100% persistence!
function YF29Aim.register_on_initialized_hook()
    if YF29Aim.onInitHookRegistered then
        return
    end
    local ok, err = pcall(RegisterHook, "/Script/Live.LiveWeaponBase:OnInitialized", function() end, function(ctx)
        if mapTransitionPaused or (not yf29Active) then
            return
        end
        local okShot, shot = pcall(function() return ctx:get() end)
        if (not okShot) or (not is_valid(shot)) then
            return
        end
        local fname = get_full_name(shot)
        if (not fname:find("BP_plwp_", 1, true)) or fname:find("Default__", 1, true) then
            return
        end
        local wid = safe_get(shot, "WeaponID")
        local isSixAam = (wid == WID_6AAM) or (fname:find("6aam", 1, true) ~= nil)
        local isEmlb = (wid == WID_EMLB) or (fname:find("eml", 1, true) ~= nil) or (fname:find("EML", 1, true) ~= nil)
        local isMsl = (wid == WID_MSL) or (fname:find("msl", 1, true) ~= nil)
        local isGun = (wid == WID_MG) or (fname:find("gun", 1, true) ~= nil)

        local spec = (isSixAam and YF29_WEAPON_PROFILES[WID_6AAM])
            or (isEmlb and YF29_WEAPON_PROFILES[WID_EMLB])
            or (isMsl and YF29_WEAPON_PROFILES[WID_MSL])
            or (isGun and YF29_WEAPON_PROFILES[WID_MG])
            or nil
        if spec then
            apply_props(shot, spec.props)
        end

        if isSixAam then
            local now = os.clock()
            if (now - lastSixAamSpawnClock) > 0.22 then
                sixAamSalvoIndex = 0
            end
            lastSixAamSpawnClock = now
            sixAamSalvoIndex = (sixAamSalvoIndex % 12) + 1
            local waveStep = sixAamSalvoIndex - 1
            safe_set(shot, "HomingDelayFromStart", 0.06 + (waveStep * 0.008))
            safe_set(shot, "AccelerationDelayFromStart", 0.02 + (waveStep * 0.006))
            if YF29Aim.onInitLogCount < 4 then
                YF29Aim.onInitLogCount = YF29Aim.onInitLogCount + 1
                log(string.format(
                    "6AAM OnInitialized #%d enforced: dmg=%s aoe=%s blast=%s antiShip=%s rot=%s",
                    YF29Aim.onInitLogCount,
                    tostring(safe_get(shot, "damage")),
                    tostring(safe_get(shot, "AreaOfEffectDamage")),
                    tostring(safe_get(shot, "ExplosionRadius")),
                    tostring(safe_get(shot, "AntiShipDamageRate")),
                    tostring(safe_get(shot, "MaxRotationAngle"))
                ))
            end
        elseif isEmlb then
            YF29Audio.register_emlb_bullet(shot)
            YF29Audio.notify_replay_emlb_shot(shot, os.clock())
            YF29Audio.clear_uobject_prop(shot, "RayCastRadiusMetersCurve")
            YF29Audio.clear_uobject_prop(shot, "RayCastRadiusMPMetersCurve")
            local plane = is_valid(cachedYf29Plane) and cachedYf29Plane or nil
            if is_valid(plane) then
                local swp2 = safe_get(plane, "SWP2")
                emlbBarrelIndex = (emlbBarrelIndex % 2) + 1
                local barrel = EMLB_MUZZLE_LOCAL[emlbBarrelIndex]
                local wAddr = YF29Audio.get_safe_addr(shot)
                local isRep = false
                pcall(function() isRep = (plane.bIsReplayMode == true) end)
                if isRep then
                    if wAddr ~= 0 then
                        YF29Audio.replayEmlbPool[wAddr] = shot
                        YF29Audio.replayPrevEmlbAddrs[wAddr] = true
                    end
                    if not YF29Audio.replayAudioPaused then
                        YF29Audio.play_emlb(plane, swp2, barrel.sock, os.clock())
                    end
                else
                    if wAddr ~= 0 then
                        YF29Audio.prevEmlbAddrs[wAddr] = true
                    end
                    YF29Aim.reaim_emlb_shot(shot, plane, swp2, barrel, "onInit")
                    YF29Audio.play_emlb(plane, swp2, barrel.sock, os.clock())
                end
            end
        end
    end)
    if ok then
        YF29Aim.onInitHookRegistered = true
        log("Registered post-hook on /Script/Live.LiveWeaponBase:OnInitialized (6AAM Anti-Ship/Blast & EMLB Frame-0 Snap).")
    else
        log("WARN: Failed registering LiveWeaponBase:OnInitialized hook: " .. tostring(err))
    end
end
YF29Aim.register_on_initialized_hook()

function YF29Aim.fmt_val(v)
    local t = type(v)
    if t == "number" or t == "boolean" or t == "string" then
        return tostring(v)
    end
    return "-"
end

-- Called from both MainWeaponPressed post-hook AND 16ms ActiveWeapons scan so 6AAM / MSL / EMLB
-- shots spawned in TickComponent (including pooled ones!) always get tracked, verified & HP-monitored!
function YF29Aim.register_and_verify_active_shot(shot, plane)
    if (not yf29Active) or (not is_valid(shot)) then
        return
    end
    local sAddr = YF29Audio.get_safe_addr(shot)
    if sAddr == 0 then
        return
    end
    local prev = YF29Aim.trackedShots[sAddr]
    if prev ~= nil then
        return
    end
    local okAlive, isDead = pcall(function() return shot:IsDestroyed() end)
    if okAlive and isDead == true then
        return
    end
    local fname = get_full_name(shot)
    if (not fname:find("BP_plwp_", 1, true)) or fname:find("Default__", 1, true) or fname:find("gun", 1, true) then
        return
    end
    local wid = safe_get(shot, "WeaponID")
    local kind, spec = nil, nil
    if wid == WID_6AAM or fname:find("6aam", 1, true) then
        kind, spec = "6AAM", YF29_WEAPON_PROFILES[WID_6AAM]
    elseif wid == WID_EMLB or fname:find("eml", 1, true) or fname:find("EML", 1, true) then
        kind, spec = "EMLB", YF29_WEAPON_PROFILES[WID_EMLB]
    elseif wid == WID_MSL or fname:find("msl", 1, true) then
        kind, spec = "MSL", YF29_WEAPON_PROFILES[WID_MSL]
    else
        return
    end

    YF29Aim.clear_weapon_settings_ids(shot, nil)
    apply_props(shot, spec.props)
    if kind == "EMLB" then
        YF29Audio.clear_uobject_prop(shot, "RayCastRadiusMetersCurve")
        YF29Audio.clear_uobject_prop(shot, "RayCastRadiusMPMetersCurve")
    end

    local sTgt = safe_get(shot, "TargetToHome")
    if not is_live_enemy_target(sTgt, plane) then sTgt = safe_get(shot, "cachedTarget") end
    if (not is_live_enemy_target(sTgt, plane)) and is_valid(plane) then
        local okSel, nativeSel = pcall(function() return plane:GetSelectedTarget() end)
        if okSel and is_live_enemy_target(nativeSel, plane) then
            sTgt = nativeSel
        end
    end
    if not is_live_enemy_target(sTgt, plane) then
        sTgt = is_live_enemy_target(YF29Aim.lastFiredTarget, plane) and YF29Aim.lastFiredTarget or nil
    end

    local bHp, mHp = YF29Aim.read_target_hp(sTgt)
    local tName = is_valid(sTgt) and YF29Aim.short_actor_name(sTgt) or YF29Aim.lastFiredName
    if bHp == nil then bHp = YF29Aim.lastFiredBeforeHp end
    if mHp == nil then mHp = YF29Aim.lastFiredMaxHp end

    local rDmg = safe_get(shot, "damage")
    local rAnti = safe_get(shot, "AntiShipDamageRate")
    local rIsAnti = safe_get(shot, "bIsAntiShip")
    local rAoe = safe_get(shot, "AreaOfEffectDamage")
    local rBlast = safe_get(shot, "ExplosionRadius")
    local rImp = safe_get(shot, "ImpactRadius")

    YF29Aim.trackedShots[sAddr] = {
        kind = kind,
        tgt = sTgt,
        tgtName = tName,
        beforeHp = bHp,
        maxHp = mHp,
        dmg = rDmg,
        antiShip = rAnti,
        isAntiShip = rIsAnti,
        aoe = rAoe,
        blast = rBlast,
    }
    local c = (YF29Aim.shotVerifyCounts[kind] or 0) + 1
    YF29Aim.shotVerifyCounts[kind] = c
    if c <= 8 then
        log(string.format(
            "[ShotVerify %s #%d] dmg=%s antiShip=%s isAntiShip=%s aoe=%s blast=%s impR=%s | tgt=%s hp=%s/%s",
            kind, c, YF29Aim.fmt_val(rDmg), YF29Aim.fmt_val(rAnti), YF29Aim.fmt_val(rIsAnti),
            YF29Aim.fmt_val(rAoe), YF29Aim.fmt_val(rBlast), YF29Aim.fmt_val(rImp),
            tostring(tName), tostring(bHp), tostring(mHp)
        ))
    end
end

-- Native Pre/Post Hook on /Script/Live.LivePlayerWeaponActivator:MainWeaponPressed:
-- 1. PRE-HOOK: Synchronously aligns EMLB World-Space Muzzle Adapters (with V_plane inheritance cancellation!)
--    at 0.000ms latency right BEFORE native firing, and records target pre-fire HP.
-- 2. POST-HOOK: Scans ActiveWeapons for any immediate spawns (complemented by 16ms ActiveWeapons scan for TickComponent spawns).
function YF29Aim.register_native_fire_and_hit_hooks()
    if not YF29Aim.mainFireHookRegistered then
        local okFire, errFire = pcall(
            RegisterHook,
            "/Script/Live.LivePlayerWeaponActivator:MainWeaponPressed",
            function(ctx)
                if mapTransitionPaused or (not yf29Active) then
                    return
                end
                local plane = is_valid(cachedYf29Plane) and cachedYf29Plane or nil
                if not is_valid(plane) then
                    return
                end
                local okAct, act = pcall(function() return ctx:get() end)
                if not (okAct and is_valid(act)) then
                    return
                end
                local planeAct = safe_get(plane, "PlayerWeaponActivator")
                if (not is_valid(planeAct)) or YF29Audio.get_safe_addr(act) ~= YF29Audio.get_safe_addr(planeAct) then
                    return
                end
                -- Snapshot live target HP right before weapon fires
                local selTgt = nil
                local okSel, nativeSel = pcall(function() return plane:GetSelectedTarget() end)
                if okSel and is_valid(nativeSel) then
                    selTgt = nativeSel
                else
                    local tsc = safe_get(plane, "TargetSelectionComponent")
                    if is_valid(tsc) then
                        selTgt = safe_get(tsc, "SelectedTarget")
                    end
                end
                if is_valid(selTgt) then
                    local bHp, mHp = YF29Aim.read_target_hp(selTgt)
                    YF29Aim.lastFiredTarget = selTgt
                    YF29Aim.lastFiredBeforeHp = bHp
                    YF29Aim.lastFiredMaxHp = mHp
                    YF29Aim.lastFiredName = YF29Aim.short_actor_name(selTgt)
                else
                    YF29Aim.lastFiredTarget = nil
                    YF29Aim.lastFiredBeforeHp = nil
                    YF29Aim.lastFiredMaxHp = nil
                    YF29Aim.lastFiredName = ""
                end
                -- Zero-latency Frame-0 EMLB muzzle alignment (with V_plane cancellation) BEFORE native firing reads WeaponSockets!
                if is_emlb_selected_on_plane(plane) then
                    local swp2 = safe_get(plane, "SWP2")
                    local tgt, okAim, _, _, _, _, leadPos = get_best_emlb_target_and_solution(plane, 0.0, true)
                    if okAim and leadPos ~= nil then
                        emlbAimValid = true
                        emlbAimTarget = tgt
                        emlbAimLeadPos = leadPos
                        YF29Aim.update_emlb_muzzle_adapters(plane, swp2, true, leadPos)
                        if is_valid(tgt) then
                            local bHp, mHp = YF29Aim.read_target_hp(tgt)
                            YF29Aim.lastFiredTarget = tgt
                            YF29Aim.lastFiredBeforeHp = bHp
                            YF29Aim.lastFiredMaxHp = mHp
                            YF29Aim.lastFiredName = YF29Aim.short_actor_name(tgt)
                        end
                    end
                end
            end,
            function(ctx)
                if mapTransitionPaused or (not yf29Active) then
                    return
                end
                local plane = is_valid(cachedYf29Plane) and cachedYf29Plane or nil
                if not is_valid(plane) then
                    return
                end
                local okAct, act = pcall(function() return ctx:get() end)
                if not (okAct and is_valid(act)) then
                    return
                end
                local planeAct = safe_get(plane, "PlayerWeaponActivator")
                if (not is_valid(planeAct)) or YF29Audio.get_safe_addr(act) ~= YF29Audio.get_safe_addr(planeAct) then
                    return
                end
                local actList = safe_get(act, "ActiveWeapons")
                if actList == nil then
                    return
                end
                local okNum, cnt = pcall(YF29Audio._read_arr_num, actList)
                if (not okNum) or type(cnt) ~= "number" or cnt <= 0 then
                    return
                end
                for i = 1, cnt do
                    local okEl, shot = pcall(YF29Audio._read_arr_elem, actList, i)
                    if okEl and is_valid(shot) then
                        YF29Aim.register_and_verify_active_shot(shot, plane)
                    end
                end
            end
        )
        if okFire then
            YF29Aim.mainFireHookRegistered = true
            log("Registered native pre/post hook on /Script/Live.LivePlayerWeaponActivator:MainWeaponPressed (Frame-0 EMLB Align & ShotVerify).")
        else
            log("WARN: Failed registering MainWeaponPressed hook: " .. tostring(errFire))
        end
    end

    if not YF29Aim.destroyHookRegistered then
        local okDest, errDest = pcall(
            RegisterHook,
            "/Script/Live.LiveWeaponBase:OnWeaponDestroyed",
            function() end,
            function(ctx)
                if mapTransitionPaused or (not yf29Active) then
                    return
                end
                local okShot, shot = pcall(function() return ctx:get() end)
                if (not okShot) or (not is_valid(shot)) then
                    return
                end
                local sAddr = YF29Audio.get_safe_addr(shot)
                local rec = (sAddr ~= 0) and YF29Aim.trackedShots[sAddr] or nil
                if sAddr ~= 0 then
                    YF29Aim.trackedShots[sAddr] = nil
                end
                local fname = get_full_name(shot)
                if (not fname:find("BP_plwp_", 1, true)) or fname:find("Default__", 1, true) or fname:find("gun", 1, true) then
                    return
                end
                local kind = rec and rec.kind or nil
                if kind == nil then
                    local wid = safe_get(shot, "WeaponID")
                    if wid == WID_6AAM or fname:find("6aam", 1, true) then kind = "6AAM"
                    elseif wid == WID_EMLB or fname:find("eml", 1, true) or fname:find("EML", 1, true) then kind = "EMLB"
                    elseif wid == WID_MSL or fname:find("msl", 1, true) then kind = "MSL"
                    else return end
                end
                -- Independent per-weapon log budget (12 per kind: 6AAM / MSL / EMLB never crowd each other out!)
                local kCount = (YF29Aim.hitDiagCounts[kind] or 0) + 1
                if kCount > 12 then
                    return
                end
                YF29Aim.hitDiagCounts[kind] = kCount
                local collided = safe_get(shot, "bCollided")
                local hitTgt = safe_get(shot, "HitTarget")
                if not is_valid(hitTgt) then hitTgt = safe_get(shot, "cachedTarget") end
                if not is_valid(hitTgt) then hitTgt = safe_get(shot, "TargetToHome") end
                if (not is_valid(hitTgt)) and rec ~= nil then hitTgt = rec.tgt end
                local tName = is_valid(hitTgt) and YF29Aim.short_actor_name(hitTgt) or (rec and rec.tgtName or "NONE")
                local beforeHp = rec and rec.beforeHp or nil
                local maxHp = rec and rec.maxHp or nil
                local afterHp = nil
                if is_valid(hitTgt) then
                    local curHp, curMax = YF29Aim.read_target_hp(hitTgt)
                    afterHp = curHp
                    if curMax ~= nil then maxHp = curMax end
                elseif beforeHp ~= nil then
                    afterHp = 0.0
                end
                local deltaStr = (type(beforeHp) == "number" and type(afterHp) == "number")
                    and string.format("%.1f", afterHp - beforeHp) or "N/A"
                log(string.format(
                    "[HitDiag %s #%d] collided=%s dmg=%s antiShip=%s isAntiShip=%s aoe=%s blast=%s | tgt=%s hp=%s->%s (delta=%s / max=%s)",
                    kind, kCount, YF29Aim.fmt_val(collided),
                    YF29Aim.fmt_val(safe_get(shot, "damage")),
                    YF29Aim.fmt_val(safe_get(shot, "AntiShipDamageRate")),
                    YF29Aim.fmt_val(safe_get(shot, "bIsAntiShip")),
                    YF29Aim.fmt_val(safe_get(shot, "AreaOfEffectDamage")),
                    YF29Aim.fmt_val(safe_get(shot, "ExplosionRadius")),
                    tostring(tName), tostring(beforeHp), tostring(afterHp), deltaStr, tostring(maxHp)
                ))
            end
        )
        if okDest then
            YF29Aim.destroyHookRegistered = true
            log("Registered native post-hook on /Script/Live.LiveWeaponBase:OnWeaponDestroyed (Per-Weapon Hit/HP Delta Diagnostics).")
        else
            log("WARN: Failed registering OnWeaponDestroyed hook: " .. tostring(errDest))
        end
    end
end
YF29Aim.register_native_fire_and_hit_hooks()

-- Initial deferred sync once game instance & save data finish loading (binds only 3 SPWs on CDO, zero combat VFX/Audio preload)
ExecuteWithDelay(2500, function()
    ExecuteInGameThread(function()
        sync_all_saves(true)
        bind_su47_archetype(true)
        local ok, planes = pcall(FindAllOf, "LivePlayerPlane")
        if ok and type(planes) == "table" then
            for _, p in ipairs(planes) do
                handle_player_plane(p, true)
            end
        end
    end)
end)

log("Loaded v3.30-T2 (YF-29 Durandal: F<->G<->B Transform + M30 Aerial Hover + DX Leg 6AAM Pods + GUN Auto-Aim).")
