# 游戏与工具链环境基线记录（`baseline.md`）

> **维护要求**：阶段 0 完成摸底后，由成员 A 与成员 B 共同填写下表并提交 Git。每当《皇牌空战8》推送 Steam 官方更新补丁时，必须核对 Build ID 是否变化，并先跑白模回归测试与更新 `.usmap`。

---

## 一、 游戏本体与加载前置基线（成员 A 宿主环境）

| 基线项 | 当前锁定值 | 验证状态 | 备注 |
| :--- | :--- | :--- | :--- |
| **游戏名称** | *Ace Combat 8: Wings of Theve* (Steam PC) | ✅ 已确认 | 严禁带 Mod 连接线上多人模式 |
| **Steam AppID / Build ID** | `2288340 / 26581806`（2026-12-01 Season 2 更新；由原基准 `26002268` 升级。2026-12-04 实测全项兼容：引擎仍为 `UE 5.4` Shipping、AES Key 未轮换、原 `.usmap` 解析核心表 0 Unknown、`PP0026_su47` 全部模型/骨架/物理/飞控表字节级未变动、`UE4SS v3.0.1` + `IoStoreLoaderMod 1.3.1` 全部挂载成功、M1 白模 `99_YF29_Durandal_P.utoc` 通过新版 `global.utoc` 校验） | ✅ 已验证（2026-12-04） | 每次游戏更新必查 |
| **游戏 `.exe` 文件版本号** | exe 无版本资源（Denuvo 加壳无法直读）；引擎构建标识以 `.usmap` 文件名 `5.4.3-0+UE5-Live` 与容器信息为准 | ✅ 已确认 | 游戏内工程名 `Live`，内容根 `Live/Content/` |
| **Pak / IoStore 是否加密** | **已确认加密**（容器标志 Compressed\|Encrypted\|Signed，Oodle 压缩）；AES Key 社区已公开且对 Build 26002268 实测有效，存于 `raw_extracts/usmap/aes_key.txt` | ✅ 已确认 | 大版本更新后密钥可能轮换 |
| **`.usmap` 来源与生成日期** | **渠道①验证通过**：GitHub 归档 `ace 5.4.3-0+UE5-Live.usmap`（归档库 2026-11-16 更新），2026-11-28 实测：成员 A 本机解析 `DT_LiveAircraft` / `DT_WeaponSettings` / `ABP_PlayerPlane_PP0009_su34_Body` 全部 0 Unknown，且成员 B 已用同一 `.usmap` 在离线环境成功编辑 `DT_PlayerParameter_PP0026_su47` 并通过 M0 实机验证；渠道② UE4SS 自产保底步骤见 `docs/usmap_export_guide.md` | ✅ 双端已验证（A & B） | 本地存放于 `raw_extracts/usmap/`（不进 Git） |
| **`UE4SS` 版本号** | `v3.0.1`（已装：`Game\Binaries\Win64\dwmapi.dll` + `ue4ss\` 目录，`bUseUObjectArrayCache=false` 已配置） | ✅ 已确认 | 已适配本游戏 UE 5.4 |
| **Mod Loader 名称与版本** | `IoStoreLoaderMod`（随 UE4SS 安装于 `ue4ss\Mods\`）+ `War's Mod Loader 1.3.1` + `AC8 Mod Launcher 2.0.1`（支持 Modded/Unmodded 一键切换） | ✅ 已确认 | 发布文档需补原作者发布页链接 |

---

## 二、 离线编译与打包工具基线（成员 B 离线环境）

| 工具名称 | 锁定版本 | 用途说明 |
| :--- | :--- | :--- |
| **Unreal Engine** | `5.4.4`（`CL-35576357`，成员 B 已自检） | 严禁使用 `5.8.4` 等高版本引擎 Cook 资产 |
| **`retoc`** | `v0.1.5`（`retoc_cli 0.1.5`，已入 `raw_extracts/tools/`，含 `oo2core_9_win64.dll`） | Zen IoStore (`.utoc`/`.ucas`) ↔ Legacy (`.uasset`) 互转与打包 |
| **`UAssetGUI`** | `v1.1.0`（`1.1.0.0`，已入 `raw_extracts/tools/`；另备 `UAssetGUI-exp v2.0.0x` 需 `.NET 10`） | 加载 `.usmap` 编辑飞机/武器 DataTable 与原版资产属性 |
| **`FModel`** | `4.4.4.0`（Release `nov-2026`，需 `.NET 10.0 Desktop Runtime x64`；成员 A 本机已装 `.NET 10.0.15`） | 成员 A 提取参考模型（`.psk`/`.gltf`）与成员 B 离线浏览生数据 |
| **Syncthing / Parsec** | `Syncthing v2.1.7` / `Parsec 150-104a` | 离线数据包与 `_P` 测试包同步、后期远程试飞调参 |
| **Blender / Substance Painter** | `Blender 5.3.0`（成员 A 本机 & 成员 B 离线环境双端一致）；Substance Painter `待成员 A 补充` | 成员 A 建模、刚体绑定与 UDIM 贴图绘制 |

---

## 三、 V1.0 基底机（Donor Aircraft）四维选型评估记录

> 说明：已结合 `DT_LiveAircraft`（36 行）、全 35 架玩家机 `DT_PlayerParameter_PP*`、`DT_FlightEnginePartsAnimationConfig_PP*`、`Skeleton` 骨骼树及全包 `pakchunk0/10/20` 蓝图清单完成实测评估（同场另筛查 `PP0018_fa36` 缺方向舵骨且为可变后掠翼、`PP0021_su57` 常规后掠翼无鸭翼且敌方主役出场率极高，均不作为首选）。

| 评估维度 | 候选机 1：`PP0026_su47` (Su-47 Berkut) | 候选机 2：`PP0038_adfx02_L001` (ADFX-02 Morgan) | 最终选定结论 |
| :--- | :--- | :--- | :--- |
| **内部资产代号与路径** | 模型：`Vehicles/Aircraft/PP/PP0026_su47/`<br>蓝图：`Blueprints/Vehicle/Player/Plane/PP0026_su47/`<br>主骨架：`S_PP0026_su47`（55 骨）+ `S_PP0026_su47_GearOn`（46 骨） | 模型：`Vehicles/Aircraft/PP/PP0038_adfx02/`<br>蓝图：`Blueprints/Vehicle/Player/Plane/PP0038_adfx02_L001/`<br>主骨架：`S_PP0038_adfx02`（23 骨）+ `S_PP0038_adfx02_GearOn`（48 骨） | **✅ 已锁定：`PP0026_su47` (`Su-47`)**<br>*(2026-11-28 拍板锁定；详见 `docs/skeleton_and_socket_spec.md` 与 `docs/donor_bones.json`)* |
| **1. 构型与可动骨骼匹配度**<br>*(鸭翼/前掠翼/双垂尾/起落架方向)* | **极高**：天然前掠翼气动布局；含 `BN_Canard_01`（单骨左右联动鸭翼）、`BN_L/R_Aileron_01`、`BN_L/R_Flap_01`、`BN_L/R_FrontFlap_01`、`BN_L/R_Elevator_01`、`BN_L/R_Rudder_01`、`BN_LandingAirBrake_01`、`BN_L/R_AirIntake_01`；喷口通过 Morph Target `afterburn`/`close` 驱动；独立 `GearOn` 前三点起落架（前单轮/主单轮）。 | **高（鸭翼独立但缺平尾）**：机首左右独立鸭翼 `BN_L/R_Canard_01`（挂于 `BN_LandingAirBrake_01/02`）、`BN_L/R_Aileron_01`、`BN_L/R_Flap_01`、双段双垂尾 `BN_L/R_Rudder_01/02`、`BN_AirBrake_01..05`；喷口 Morph `Afterburn`/`Close`；独立 `GearOn` 前三点起落架（主双轮）。**无独立平尾骨**（`OptionsElv=ANIM_ELV_NONE`）。 | |
| **2. 原生完整 PSM 支持** | **是（原生 `Kulbit`）**：`DT_PlayerParameter_PP0026_su47` 实测 `DriftPostStallManeuverability = Kulbit`，原生完整过失速机动（常规解锁：`bAvailableAfterCampaignCleared = False`）。 | **否（原生仅 `Cobra`，可改表）**：实测 `DriftPostStallManeuverability = Cobra`（可在 `DT_PlayerParameter` 离线改为 `Kulbit`）；注：`bAvailableAfterCampaignCleared = True`（需通关后解锁）。 | |
| **3. 战役敌机/固定剧情出场频率**<br>*(越低越好，减少全局替换违和感)* | **高**：实测存在 `BP_OP1026_su47_CP`、`_Ally`、`_Named`、`_Shadow`、`_Tewy` 等多套战役 NPC/剧情蓝图；替换后战役同型敌/友机外观同步变化（符合计划书 V1.0 Model Swap 预期）。 | **极低（最优）**：全包清单实测**无任何 `BP_OP1038_adfx02_CP*` 战役敌机蓝图**，仅存在僚机 `BP_WOP1038_adfx02_L001` 与线上 NPC 蓝图 `BP_OP1038_adfx02_L001_ON`；且原生自带 `WID_mpbm` / `WID_tls` / `WID_ecm`。 | |
| **4. 是否含内置弹舱门骨骼** | **是**：自带 `BN_MissileCover*`（多段）与 `BN_SWPCover*` 弹舱盖骨骼，且 `DT_AnimCfg` 开启 `Msslcover`/`Spwccover`。 | **否**：外挂式挂点（`SOC_Msl_01/02` 挂于 `BN_Body`，含 `LAU127` 挂架），无内置弹舱门骨骼。 | |

---

## 四、 阶段 0 一次性离线数据包提取核对单（A 导出 -> B 接收）

- [x] **社区现成 Mod 样本拆解（1~2 个）**：已拆解本机实装的 3 个 AC8 社区 Mod 样本（`ZetaAssets / MSZ006Zeta_P` 256 包新增机、`MPBM Buff Type 1` 2 包数值覆盖、`MPBM_Visual` 1 包 VFX 覆盖）及 `IoStoreLoaderMod`（AC8 Mod Loader 1.3.1），确认其挂载目录（`ue4ss\Mods\IoStoreLoaderMod\<Mod>\` 或 `Game\Content\Paks\~mods\`）、三件套命名（`*_P.pak/.utoc/.ucas`）及加载顺序规则，详情见 `docs/阶段0_社区样本与机制核查报告_2026-11-28.md`
- [x] **`.usmap` 映射文件**：已放入 `raw_extracts/usmap/` 并同步给成员 B，A/B 双端均已通过 `UAssetGUI v1.1.0` 实测验证（0 Unknown）
- [x] **导出包 ①（美术转换格式）**（2026-11-29）：已使用与 FModel 4.4.4.0 同源的 `CUE4Parse` + `CUE4Parse-Conversion`（配 `ace 5.4.3-0+UE5-Live.usmap` + AES Key）导出 `SK_PP0026_su47`（`.glb` + `.pskx`，55 骨、63 Socket、`afterburn`/`close` Morph Targets）与 `SK_PP0026_su47_GearOn`（`.glb` + `.psk`，46 骨、4 轮胎 Socket）及 13 张 PNG 贴图（7 象限 UDIM `28672×4096` `_C`/`_MRX`/`_NO`/`_DirtMask` + `Gear` + `Canopy/CP` + `T_Glass_Scratch`），全部在 Blender 5.3.0 实测导入通过并已同步至 `raw_extracts/art_refs_su47/`；成员 B 已通过 `scripts/blender_build_donor_ref.py` 修正 FModel `.glb` 四元数 `qw` 反号与根骨姿态并导入 `Live.uproject` 重建全部占位骨架与物理资产（55/46 骨误差 `<0.0002 cm / <0.002°`），同时补齐 `docs/donor_bones.json` 中 13 处带编号后缀的 Socket 与挂骨名
- [x] **导出包 ②（`Save Raw Data` 原始字节）**：已提取 `PP0026_su47`（478 文件）、14 份 JSON 参考、`.usmap` 与 `retoc`/`UAssetGUI` 工具集（合计 500 文件）经 Syncthing 同步给成员 B，且已实际用于产出 M0 测试包
- [x] **关键机制核查 1（翼尖内焰）**：已查明原版机体网格材质（`MP_Aircraft_Decal`/`MP_Aircraft_Emissive`）**不含**代码驱动的推力/加力标量参数（加力火焰为 Niagara VFX 挂于 `SOC_EF_Burner_01/02`，喷口机械收敛为 `afterburn`/`close` Morph Target），结果已记入 `docs/material_spec.md`
- [x] **关键机制核查 2（Socket 归属）**：已查明尾焰（`SOC_EF_Burner_01/02`）、机炮（`SOC_Gun_01`）及挂点（`SOC_Msl_01/02`）等 64 个 Socket **全部位于 `Skeleton`（`S_PP00xx_*`）资产上**（`SkeletalMesh` 本身无 Socket；起落架接地 Socket `SOC_Tire_*` 位于 `S_PP00xx_*_GearOn`），结果已记入 `docs/skeleton_and_socket_spec.md`
- [x] **关键机制核查 3（贴图通道）**：已实测解码原版 `.ubulk` 区块确认：`Basecolor`=`_C`（`PF_DXT1` sRGB）；`Livemap`=`_MRX`（`PF_DXT1` Linear：`R`=Metallic、`G`=Roughness、`B`=`X` 掩膜）；`Normalmap`=`_NO`（`PF_BC7` Linear：`R`=Normal.X、`G`=Normal.Y(DX)、`B`=AO、`A`=UV 掩膜）；`DirtMask`=`_DirtMask`（`PF_DXT1` Linear：R/G/B 分别对应褪色/油污/烟熏）；起落架 `MP_Gear` 使用常规 `_C`/`_MRO`/`_N`，结果已记入 `docs/material_spec.md`
- [x] **M0 端到端闭环实测通过**（2026-11-28）：成员 B 离线编辑 `DT_PlayerParameter_PP0026_su47` → `retoc v0.1.5` 打包 `99_YF29_Durandal_P.pak/.utoc/.ucas` → 成员 A 经 `IoStoreLoaderMod`（`order=1105`）实机挂载；离线自由飞行实测 Su-47 极速（`SpeedMax=4500.0`、`SpeedBreak=4800.0`）与加速（`AcceleR=4.0`）已成功生效且无 Mod 引发崩溃。同时提前摸清 AC8 机库 SPW 机制：仅修改 `SpWeaponID1`（`WID_saam -> WID_tls`）不会在旧存档机库显示新武器（受存档 `CampaignSaveData.AircraftTypeRecords[].OwnedWeapons` 白名单及 `BP_DisplayPlane`/`BP_PlayerPlane` 挂架映射约束），详情已记入 `data_tables/README.md` 供阶段 2 设计使用

---

## 五、 阶段里程碑实机验收记录

- [x] **阶段 1（M1 静态白模破冰）实机验收通过**（2026-12-14 · Steam Build `26581806`）：
  * **实测包**：成员 B UE 5.4.4 无头 Cook + `pack_mod.py --no-legacy` 纯净三件套（6 个包、0 占位资产泄漏，已隔离 M0/M2 飞控表），成员 A 经 `IoStoreLoaderMod 1.3.1`（`order=1102`）离线实机验证。
  * **验收结果**：YF-29 静态白模正常加载运行，**机头朝向与 1:1 尺寸比例正常，机库与其他原版战机材质无污染，全程零崩溃无异常**。
  * **关键机制记录**：确认 AC8 涂装系统会按原版槽名 `MI_su47_Decal` 动态覆写为 `MI_PP0026_su47_001_Decal`（导致未展 UDIM UV 的白模显示为 Su-47 原版碎片贴图），阶段 2/3 规避方案（改槽名 `MI_YF29_Body` 阻断覆写，或覆盖 `MI_PP0026_su47_001_Decal`）已记入 [docs/material_spec.md](./material_spec.md)。
  * **合规声明**：M1 私有白模仅用于本次离线技术链路验证，严禁发布；阶段 2 正式精模将替换为 100% 原创合规模型。
