# `data_tables/` 离线数据修改与 `UAssetGUI` 操作说明

> 本目录追踪通过 `UAssetGUI`（配 `.usmap`）导出的 JSON 修改稿与说明文档；二进制 `.uasset` / `.uexp` 临时还原文件放入 `data_tables/staged_legacy/`（已被 `.gitignore` 屏蔽，不进 Git）。

---

## 一、 M0 端到端闭环验证快速指引（成员 B 执行）

1. **前置确认（通过 Syncthing 收到成员 A 的数据包后）**：
   * 将 `ace 5.4.3-0+UE5-Live.usmap` 复制到 `%LOCALAPPDATA%\UAssetGUI\Mappings\`（注意：`UAssetGUI v1.1.0` 稳定版 CLI/GUI 按**不含扩展名的文件名** `"ace 5.4.3-0+UE5-Live"` 读取映射）。
   * 确认已收到 `DT_PlayerParameter_PP0026_su47.uasset` / `.uexp`（原版路径：`Live/Content/Datatables/Player/Parameter/`）。
2. **修改一个肉眼可见的验证项（M0 任选一项）**：
   * 在 `UAssetGUI v1.1.0`（引擎版本选 `VER_UE5_4` / `5.4`，Mapping 选 `ace 5.4.3-0+UE5-Live`）打开 `DT_PlayerParameter_PP0026_su47.uasset`；
   * 展开 `DataTable` 行 `su47` → `LevelParameter[0]` → `FlightEnginePlayerParameter`：
     * 例如将 `SpeedMax`（原版 `2650.0`）改为 `4500.0`，或将 `SpWeaponID1`（原版 `WID_saam`）改为 `WID_tls`（激光炮）以获得明显可见变化；
   * 另存修改后的 `.uasset` / `.uexp` 至：
     `data_tables/staged_legacy/Live/Content/Datatables/Player/Parameter/DT_PlayerParameter_PP0026_su47.uasset`（及 `.uexp`）。
3. **打包生成 M0 测试三件套**：
   * 复制 [scripts/config.local.example.json](../scripts/config.local.example.json) 为 `scripts/config.local.json` 并填入本机 `retoc.exe` 与输出/Syncthing 路径；
   * 运行：
     ```powershell
     python scripts/pack_mod.py --no-cook
     ```
   * 确认输出 `dist/99_YF29_Durandal_P.pak/.utoc/.ucas` 且审计报告含 `/Game/Datatables/Player/Parameter/DT_PlayerParameter_PP0026_su47`、0 违规占位资产。
4. **回传联调**：经 Syncthing 发给成员 A，按 [docs/test_checklist_template.md](../docs/test_checklist_template.md) 「阶段 M0」在离线单机环境验证生效。

---

## 二、 已实测确认的 `PP0026_su47` 核心数据表路径与关键字段

| 资产路径 | 关键字段（实测已全部解码，0 Unknown） | 用途 |
| :--- | :--- | :--- |
| `/Game/Datatables/Player/DT_LiveAircraft` | `PlaneID=26010`、`PlaneStringID=PP0026_su47`、`MainWeaponId=WID_msl`、`DefaultSkinID=26101001` | 机体主索引表（V1.0 尽量不改全局表以防冲突） |
| `/Game/Datatables/Player/Parameter/DT_PlayerParameter_PP0026_su47` | `SpWeaponID1/2/3`（原版 `WID_saam`/`WID_ugb`/`WID_hpaa`）、`SpeedMax=2650.0`、`SpeedBreak=2950.0`、`AcceleR=2.5`、`DriftPostStallManeuverability=Kulbit` | 飞控性能与特殊武器配置（M0/M2 核心表） |
| `/Game/Datatables/Player/Parts/DT_FlightEnginePartsAnimationConfig_PP0026_su47` | `OptionsElv=ANIM_ELV_ALR`、`OptionsRud=ANIM_RUD_ABK`、`bOptionsAnimCndAbk=True`、`bPartsExistsPartsCndExist=True`、`bPartsExistsPartsMsslcoverExist=True` | 舵面与弹舱动画开关配置（供阶段 3 参考） |

---

## 三、 M0 实测结论与阶段 2 特殊武器（SPW）替换机制备忘（2026-11-28 实测）

1. **M0 闭环已验证通过（飞控数值热覆盖）**：
   * 修改 `DT_PlayerParameter_PP0026_su47` 全部 31 级 `LevelParameter[0..30].FlightEnginePlayerParameter` 中的 `SpeedBreak=4800.0`、`SpeedMax=4500.0`、`AcceleR=4.0`，经 `retoc v0.1.5` 打成 `99_YF29_Durandal_P.pak/.utoc/.ucas` 放入 `ue4ss\Mods\IoStoreLoaderMod\YF29_Durandal\`（并在 `loadorder.txt` 启用 `+YF29_Durandal`）后，**自由飞行实测极速与加速度立即生效**。
2. **重要踩坑记录：仅改 `SpWeaponID1..3` 无法在旧存档机库中显示新特殊武器**：
   * M0 同包曾将 `SpWeaponID1` 从 `WID_saam`（`23`）改为 `WID_tls`（`28`），反编译核对资产本身完全正确，但机库中 Su-47 无法显示 `TLS`。
   * **根因有二**：
     1. **存档武器拥有权白名单校验**：AC8 机库菜单会校验存档 `CampaignSaveData.AircraftTypeRecords` 中该机型（`PlaneID=26010`）持久化的 `OwnedWeapons`（已解锁特殊武器 ID 列表）与 `PilotData[].SpWeaponIDs` / `AircraftSets[].SpWeaponIDs`（已装备武器 ID）。既有存档中 Su-47 的 `OwnedWeapons` 仅含原版解锁的 `SAAM / UGB / HPAA`，不含 `TLS`，故机库会直接过滤掉未在 `OwnedWeapons` 中的新武器。
     2. **蓝图挂架与展示映射**：`BP_DisplayPlane_PP0026_su47` 与 `BP_PlayerPlane_PP0026_su47` 内部仅绑定了原版 `saam / ugb / hpaa` 的机库展示挂架与发射挂点配置，未包含 `tls` 条目。
   * **对阶段 2（性能与武装调参）的工程指导**：
     * 飞行性能（极速、加速、俯仰/滚转角速度、PSM 参数）及载弹量：直接通过 `DT_PlayerParameter_PP0026_su47` 离线覆盖即可 100% 生效。
     * 跨机型换装特殊武器（`6AAM / TLS / 8AGM`）与武器战斗性能强化：配套轻量原创 UE4SS Lua 脚本 [ue4ss_mods/YF29WeaponSystem/Scripts/main.lua](../ue4ss_mods/YF29WeaponSystem/Scripts/main.lua) 实现旧存档解锁、Su-47 蓝图 `PlayerWeaponActivator` 重绑定以及仅限 YF-29（`PlaneTypeID=26010`）生效的武器性能强化。

---

## 四、 阶段 2（M2）YF-29 飞行性能 + 武装重做方案（2026-12-14 已实施）

* **数据表产物**：[DT_PlayerParameter_PP0026_su47_YF29_M2.json](DT_PlayerParameter_PP0026_su47_YF29_M2.json)（由 `python scripts/tune_yf29_params.py --preset yf29_durandal` 生成，已通过 `uasset_json_check.py` 0 Error / 0 Warning 与 18/18 单元测试）。
  * **飞控（四版实机调优）**：`SpeedMax = 5500/5650`、`SpeedBreak = 5900/6050`、`MaxSpeedAfterBurnerR = 1.25`（`4400 km/h` 阻力膝点）、`SpeedGraph7/8/9 = 3800/4400/5500`、`AcceleR = 4.35`、`ThrustMaxWait = 7.5`（3800 起缓降、4400 阻力点、缓步加速至 5500）；`2600 km/h` 以下全包线 Kulbit PSM（`DriftPostStallManeuverSpeedEnd = 2600`）；强化高速高 G 俯仰（`DriftPitchRate = 2.25`、`DriftAddPitchR = 0.032`、`SpeedRot1..6 ×1.42`、`SpeedRot7..9 ×1.85`）；`Flare = 8`。
  * **专属三特武与高携弹量**：`SpWeaponID1 = WID_6aam`（全等级 `240/240` 发，升级为 **12 目标空地一体多锁微导弹蜂群**、少于 12 目标最多叠锁 3 发、20 轮满额齐射，贴合 AC8 原生 HUD 12 槽安全上限）、`SpWeaponID2 = WID_emlb`（Lv00 `48/36` 发，背部展开双联量子光束炮 `SM_PP0026_su47_SWP2` + X-40 EMLB 效果）、`SpWeaponID3 = WID_iews`（Lv00 `12/8` 发，折跃波综合电子战）、`Gun = 2000`、`MSL = 202`，且 `bEnablePattern5..10 = True`。
* **配套 UE4SS Lua 模组**：[ue4ss_mods/YF29WeaponSystem/](../ue4ss_mods/YF29WeaponSystem/README.md)
  * 仅针对 `PlaneID = 26010`（Su-47 / YF-29）自动解锁 `6AAM / TLS / 8AGM` 并迁移旧存档残留的 `SAAM / UGB / HPAA` 槽位，解决旧存档机库中第 3 特武不可选的问题。
  * 自动将 `BP_PlayerPlane_PP0026_su47_C` 的 `PlayerWeaponActivator.SpecialWeaponConfigs[1..3]` 重绑定为 `BP_plwp_6aam_r0_C`、`BP_plwp_tls_x0_C`、`BP_plwp_8agm_a0_C`。
  * 仅在驾驶 YF-29 时对 `GUN / MSL / 6AAM / TLS / 8AGM` 应用强化，并对发射池中的在飞弹药做实时护航覆写（防止 `DT_WeaponSettings` 在导弹复用发射时将标弹 `MSL` 追踪/转向重置回原版 `60°/s`），切换至其他机型或回到机库后自动恢复原版 CDO 快照，零污染其他原版飞机。
