# YF29WeaponSystem (UE4SS Lua Companion Mod)

Clean, lightweight UE4SS Lua companion for the **AC8 YF-29 Durandal** (`PP0026_su47`, `PlaneTypeID = 26010`) mod.

## What It Does
1. **Hangar SPW Unlock & Loadout Migration (`PlaneID == 26010` only)**
   - Ensures `WID_6aam (6)`, `WID_tls (28)`, and `WID_8agm (9)` are present in `CampaignSaveData.AircraftTypeRecords[26010].OwnedWeapons` so all 3 SPWs are selectable in both slots on existing saves.
   - Replaces stale vanilla `SAAM / UGB / HPAA` (`23 / 30 / 14`) entries in Su-47 `PilotData` & `AircraftSets` with `{6, 28}` (`6AAM + TLS`) without modifying currency/MRP or any other aircraft.
2. **Weapon Activator Binding (`BP_PlayerPlane_PP0026_su47_C` only)**
   - Rebinds `PlayerWeaponActivator.SpecialWeaponConfigs[1..3]` to:
     - Slot 1 (`SOC_Swp_1`, 20 fanned leg-bay tubes `SOC_Swp_1001..1020`, active 12-tube salvo): `BP_plwp_6aam_r0_C` (`WID_6aam`, upgraded to **12-target Air+Ground omni-purpose micro-missile swarm** matching AC8's native 12-slot HUD ceiling, up to 3 stacked locks per target, 240 rounds = 20 full salvos)
     - Slot 2 (`SOC_Swp_2`): `BP_plwp_tls_x0_C` (`WID_tls`)
     - Slot 3 (`SOC_Swp_3`): `BP_plwp_8agm_a0_C` (`WID_8agm`)
3. **Scoped YF-29 Weapon Performance Tuning**
   - Applies tuned YF-29 combat stats to `GUN` (`BP_plwp_gun_x1_C`), `MSL` (`BP_plwp_msl_r0_C`), `6AAM`, `TLS`, and `8AGM` **only while piloting `PlaneTypeID == 26010`**, and snapshots/restores vanilla CDO defaults automatically when switching to any other aircraft.

## Installation
1. Copy the `YF29WeaponSystem/` folder into `<AC8>/Game/Binaries/Win64/ue4ss/Mods/YF29WeaponSystem/`.
2. Add `YF29WeaponSystem : 1` to `<AC8>/Game/Binaries/Win64/ue4ss/Mods/mods.txt` (or keep `enabled.txt` present).
3. Pair with `99_YF29_Durandal_M2_Params_P.{pak,utoc,ucas}` in `IoStoreLoaderMod/YF29_Durandal/`.
4. **Offline single-player testing only.**
