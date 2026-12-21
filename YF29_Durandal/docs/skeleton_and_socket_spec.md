# 基底机骨骼层级与 Socket 归属契约表（`skeleton_and_socket_spec.md`）

> **接口契约铁律**：本文件在阶段 1 白模破冰前由成员 B（配合 `scripts/uasset_pipeline.py`）生成并锁定。一旦锁定，成员 A 在 Blender 中的骨骼树/顶点组命名、成员 B 在壳工程中的占位资产路径均不得擅自更改。

---

## 一、 原版占位资产路径映射（严禁打进最终 `_P` 包！）

> **已锁定基底机**：**`PP0026_su47`（Su-47 Berkut）**（2026-11-28 锁定）。AC8 玩家机的**机身气动舵面**与**起落架机构**拆分为两套独立的 SkeletalMesh + Skeleton：
> 1. **主机身**：`SK_PP0026_su47` + `S_PP0026_su47`（55 骨）+ `PA_PP0026_su47`（由 `ABP_PlayerPlane_PP0026_su47_Body` 驱动；主尾喷口叶片开合由 `afterburn` / `close` **Morph Target** 驱动）。
> 2. **起落架（GearOn）**：`SK_PP0026_su47_GearOn` + `S_PP0026_su47_GearOn`（46 骨，由 `ABP_PlayerPlane_PP0026_su47_LandingGear` 驱动；飞行收起状态由 `SM_PP0026_su47_GearOff` 闭合舱门表示）。
> *(完整骨骼层级、Morph Target 与 Socket 坐标已同步锁定导出至 [donor_bones.json](./donor_bones.json)。)*

| 资产类别 | 游戏内部虚拟路径（UE 引用路径） | 壳工程占位文件相对路径 | 打包排除状态 |
| :--- | :--- | :--- | :--- |
| **原版机身 `Skeleton`** | `/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47` | `Content/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47.uasset` | 🚫 强制排除（默认严禁打包） |
| **原版起落架 `Skeleton`** | `/Game/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn` | `Content/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn.uasset` | 🚫 强制排除（默认严禁打包） |
| **原版 `PhysicsAsset`** | `/Game/Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47` | `Content/Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47.uasset` | 🚫 强制排除（严禁打包） |
| **目标替换机身 `SkeletalMesh`** | `/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SK_PP0026_su47` | `Content/Vehicles/Aircraft/PP/PP0026_su47/Model/SK_PP0026_su47.uasset` | ✅ 允许打包（YF-29 主模型） |
| **目标替换起落架 `SkeletalMesh`** | `/Game/Vehicles/Aircraft/PP/PP0026_su47/Model/SK_PP0026_su47_GearOn` | `Content/Vehicles/Aircraft/PP/PP0026_su47/Model/SK_PP0026_su47_GearOn.uasset` | ✅ 允许打包（YF-29 起落架，阶段 3 替换） |

---

## 二、 YF-29 部件 -> 原版基底机（`PP0026_su47`）骨骼绑定映射表（100% 刚体权重 `1.0`）

> **说明**：V1.0 仅拆分原版骨骼已能驱动的部件；无对应原版驱动骨骼的部件（机腹 Gunpod、翼尖重核子引擎壳体、收起态背部双联 MDE 光束炮）一律刚性绑在机身主骨骼 `BN_Body` 上。

| YF-29 部件说明 | `PP0026_su47` 原版骨骼节点名（区分大小写！） | 期望运动轴向检查项 | 绑定方式 |
| :--- | :--- | :--- | :--- |
| **机身主体 / Gunpod / 翼尖引擎壳 / 背部固定炮** | `BN_Body` | 静态基准 | `1.0` 刚体 |
| **左 / 右机首鸭翼（Canards）** | `BN_Canard_01` *(单骨左右联动，父级 `BN_LandingAirBrake_01`)* | 拉杆俯仰偏转方向正确 | `1.0` 刚体 |
| **左 / 右前掠翼副翼（Ailerons）** | `BN_L_Aileron_01` / `BN_R_Aileron_01` | 左滚转时左升右降 | `1.0` 刚体 |
| **左 / 右襟翼（Flaps）** | `BN_L_Flap_01` / `BN_R_Flap_01` *(另有前缘襟翼 `BN_L_FrontFlap_01` / `BN_R_FrontFlap_01`)* | 低速/起降放下方向正确 | `1.0` 刚体 |
| **左 / 右水平尾翼/平尾（Elevators）** | `BN_L_Elevator_01` / `BN_R_Elevator_01` | 俯仰偏转方向正确 | `1.0` 刚体 |
| **左 / 右外倾垂尾方向舵（Rudders）** | `BN_L_Rudder_01` / `BN_R_Rudder_01` | 偏航左转时舵面向左偏 | `1.0` 刚体 |
| **机背减速板（Airbrake）** | `BN_LandingAirBrake_01` | 减速时向上展开不穿模 | `1.0` 刚体 |
| **左 / 右翼根主引擎矢量喷口叶片** | Morph Targets：`afterburn` / `close` *(非骨骼)* | 俯仰/加力收缩方向正确 | Morph Target / `BN_Body` |
| **前起落架支柱 / 机轮 / 前舱门（`GearOn` 骨架）** | `BN_F_LandingGear_01..03` / `BN_F_Tire_01` / `BN_F_GearCover_01` / `BN_F_Steering_01` | 收起后完全藏入前机身内 | `1.0` 刚体 |
| **左 / 右主起落架支柱 / 机轮 / 主舱门（`GearOn` 骨架）** | `BN_L_LandingGear_01..08` / `BN_R_LandingGear_01..08` / `BN_L_Tire_01` / `BN_R_Tire_01` / `BN_L_GearCover_01` / `BN_R_GearCover_01` | 收起后完全藏入机身/翼根 | `1.0` 刚体 |
| **内置弹舱门（可选借用：微型导弹盖）** | `BN_MissileCover*` / `BN_SWPCover*` *(若转轴不符则绑回 `BN_Body`)* | 切特殊武器时开合不穿模 | `1.0` 刚体 |

*(注：完整骨骼名数组已导出为 [donor_bones.json](./donor_bones.json)，供 `scripts/blender_rig_check.py` 自动质检使用。)*

---

## 三、 Socket 挂点归属核查与校准方案（阶段 0 必填）

2026-11-28 阶段 0 解包核查 `SK_PP0026_su47`、`S_PP0026_su47`、`BP_PlayerPlane_PP0026_su47` 与 `DT_PP0026_su47_FX_MapTable` 确认：

- [ ] **情况 A：挂在 `Skeletal Mesh` 资产上**
- [x] **情况 B：挂在 `Skeleton` 资产上** → **实测 `SK_PP0026_su47` 本身无任何 Socket，全部 64 个 Socket（含尾焰 `SOC_EF_Burner_01/02`、机炮 `SOC_Gun_01`、导弹 `SOC_Msl_01/02`、翼尖拉烟 `SOC_EF_Vapor_L/R`、相机与机库锚点）均位于主骨架 `S_PP0026_su47` 上**（另 4 个起落架接地 Socket `SOC_Tire_*` 位于 `S_PP0026_su47_GearOn`）。**禁止打包壳工程占位 Skeleton**；M1 白模阶段维持不打包 Skeleton；M3 校准阶段评估直接用脚本微调原版提取出的 `S_PP0026_su47.uasset` 中 `SkeletalMeshSocket_*` 坐标后放入 `data_tables/staged_legacy/`，或接受轻微偏移维持不打包。
- [ ] **情况 C：写死在飞机 `Blueprint` 组件坐标里**

| 功能挂点 | 原版 Socket 名称 | 归属位置 (`Skeleton` + 挂载骨) | `PP0026_su47` 原版坐标 `(X, Y, Z)` (cm) | YF-29 校准后坐标 `(X, Y, Z)` |
| :--- | :--- | :--- | :--- | :--- |
| **左翼根主尾焰** | `SOC_EF_Burner_01` | `S_PP0026_su47` (`BN_Body`) | `(-388.18, 7.06, -72.04)` | `(-255.00, 56.00, -139.50)` *(深入主喷口喉部居中)* |
| **右翼根主尾焰** | `SOC_EF_Burner_02` | `S_PP0026_su47` (`BN_Body`) | `(-388.18, 7.06, 72.04)` | `(-255.00, 56.00, 139.50)` *(深入主喷口喉部居中)* |
| **左 / 右翼尖副引擎尾焰** | `SOC_EF_PitchupBody_L` / `R` | `S_PP0026_su47` (`BN_Body`) + `DT_PP0026_su47_FX_MapTable` | *(原版未用挂点)* | `(34.00, 4.50, ∓599.70)` `rot=(0,-180,0)` *(4 发动态 Niagara 加力尾焰)* |
| **机炮发射口（Gunpod）** | `SOC_Gun_01` | `S_PP0026_su47` (`BN_Body`) | `(712.05, -50.33, -103.26)` | `(760.00, 84.00, 0.00)` *(机腹中线 Gunpod)* |
| **标准导弹挂点 L / R** | `SOC_Msl_01` / `SOC_Msl_02` | `S_PP0026_su47` (`BN_MissileCover_18` / `BN_MissileCover_17`) | `(86.25, 18.18, 0.00)` *(相对弹舱骨)* | `沿用原版内置弹舱` |
| **翼尖拉烟 L / R** | `SOC_EF_Vapor_L` / `SOC_EF_Vapor_R` | `S_PP0026_su47` (`BN_Body`) | `(346.99, -0.48, -831.83)` / `(350.32, 0.00, 832.55)` | `(319.20, 13.60, -835.00)` / `(319.20, 13.60, 835.00)` *(对称校准)* |
| **机库地面原点** | `SOC_HangerOrigin` | `S_PP0026_su47` (`BN_Body`) | `(474.60, 254.35, 0.00)` | `阶段 1 对齐参考` |
| **飞行员相机 / 原点** | `SOC_Cam_Cockpit` / `SOC_Pilot_Origin_01` | `S_PP0026_su47` (`BN_Body`) | `(985.35, -76.10, 0.00)` / `(1015.51, -19.22, 0.00)` | `沿用原版座舱` |
| **前 / 左 / 右轮接地点** | `SOC_Tire_F` / `SOC_Tire_L` / `SOC_Tire_R` | `S_PP0026_su47_GearOn` (`BN_*_Suspension_01`) | `(0.04, 34.58, -2.29)` / `(31.00, 117.80, 6.83)` / `(-31.00, -117.80, -6.83)` | `阶段 3 起落架对齐参考` |

> **🔔 阶段 3C 真铰链重定位与 7 舵面全联动（2026-12-16 落地）**：
> 通过同步修正 `S_PP0026_su47` 与 `SK_PP0026_su47` 中 7 根舵面骨的 `RefBonePose` 枢轴与轴向（保持 `SK` 与 `S` 误差 `< 0.001 cm`），实现了无脱体、无穿模的全套真铰链气动面联动：
> - **外倾双垂尾方向舵** (`BN_L_Rudder_01` / `BN_R_Rudder_01`)：铰链移至 YF-29 垂尾真实舵面缝 `(-276.5, ±250.0, 146.6)`、轴向 `(-0.609, ±0.430, +0.670)`；
> - **主翼内侧襟翼** (`BN_L_Flap_01` / `BN_R_Flap_01`)：沿前掠翼后缘真实铰链 `(+55.0, ±389.1, +4.0)` 切分，随加减速/低速/减速板动态收放；
> - **主翼外侧襟副翼** (`BN_L_Elevator_01` / `BN_R_Elevator_01`)：沿前掠翼外后缘 `(+175.0, ±489.1, -1.5)` 切分，随俯仰与滚转全时联动；
> - **机首前鸭翼** (`BN_Canard_01` / `BN_LandingAirBrake_01`)：铰链移至鸭翼根部 `(+985.9, 0.9, +34.9)`，随俯仰拉杆与减速板同步偏转。

> **Stage A 重建更新（2026-12-16 — 开源 Bandai 30th YF-29 模块化 F 形态 + `A_PP0026_su47` 零偏移锁步迁移）**：
> - **根因彻底解决**：AC8 原版动画 `A_PP0026_su47.uasset`（`AnimCompress_BitwiseCompressOnly`、101 帧、帧 50 中立位）硬编码了 Su-47 的绝对骨骼位置与旋转基准。Stage A 将 `S_PP0026_su47`、`SK_PP0026_su47` 与 **`A_PP0026_su47`（全部 101 帧本地位置+四元数轨道）三者锁步迁移**至 YF-29 真铰链（中立帧 50 误差 **0.0000°**，`SK_REFPOSE_EXACT` 最大位置误差 `0.000060 cm` / 角度 `0.000872°`），彻底杜绝舵面偏移。
> - **原生分件绑定（0 撕裂、严格 1.0 刚体权重）**：
>   - 双外倾垂尾 (`BN_L/R_Rudder_01`)：`(-400.59, ±247.64, +171.78)`，前缘真斜轴 `(-0.6062, ±0.3844, +0.6962)`
>   - 原装主翼襟翼 (`BN_L/R_Flap_01`)：`(+15.53, ±432.30, +22.71)`，前掠后缘真轴 `(+0.7915, ±0.6038, +0.0942)`
>   - 独立前鸭翼 (`BN_Canard_01` / `BN_LandingAirBrake_01`)：`(+860.0, 0.0, +90.0)`，纯俯仰轴 `(0, +1, 0)`
> - **四引擎实测插槽校准（UE5 `BN_Body` 局部系）**：主双矢量喷口 `SOC_EF_Burner_01/02 = (-365.0, +45.8, ∓134.3)`，双翼尖引擎喷口 `SOC_EF_PitchupBody_L/R = (-87.0, -18.0, ∓581.7)`（`rot=(0,-180,0)`），翼尖拉烟 `SOC_EF_Vapor_L/R = (+443.1, -2.3, ∓810.2)`，机腹重型枪荚 `SOC_Gun_01 = (+935.5, +82.2, 0.0)`。

> **Stage A v3 终极强化（2026-12-16 — 双脚部主引擎二元矢量 + 双翼尖独立桶转 + 零悬空起落架对齐）**：
> - **四引擎全矢量 9 铰链体系**（`S_PP0026_su47` + `SK_PP0026_su47` + `A_PP0026_su47` 全部 9 条轨道 101 帧锁步迁移，中立帧 50 误差 **0.0000°**）：
>   - **双脚部主引擎二元矢量喷口**（`BN_L/R_Elevator_01`，`ANIM_ELV_ALR` ±20° 俯仰 + 滚转差动）：绑定上下矢量喷口叶片（各 1,300 顶点），枢轴 `(-235.0, ±134.3, -45.8)`；主尾焰 `SOC_EF_Burner_01/02` 同步挂载至 `BN_L/R_Elevator_01`，拉杆/大迎角/桶转时两股主加力尾焰随喷口实时二元偏转。
>   - **双翼尖副引擎桶转旋转**（`BN_L/R_Aileron_01`，±25° 纯横滚差动）：绑定双翼尖引擎舱与翼尖发光核（各 5,750 顶点），枢轴 `(+175.9, ±535.0, +19.2)`；双翼尖尾焰 `SOC_EF_PitchupBody_L/R` 同步挂载至 `BN_L/R_Aileron_01`。
>   - **小腿外侧导弹舱全插槽**：`SOC_Msl_01/02`（`BN_Body` `Y=±232 cm`）+ `S_PP0026_su47_SWP1`（`6AAM`，2026-12-19 由 `scripts/build_yf29_swp1_sockets.py` 扩充至 **20 管扇形微导弹弹舱 `SOC_Swp_1001..1020`**，左右小腿内舱各 `5×2=10` 管对称外倾排布，待发完全隐匿于小腿装甲内，发射时呈 3D 伞状“板野马戏”涟漪散开）+ `S_PP0026_su47_SWP3`（`8AGM`）全迁至小腿舱位，配合 `SM_YF29_MicroMissile` 听装易拉罐微导弹与 `YF29WeaponSystem` v2.0。
> - **零悬空起落架对齐（`SK_PP0026_su47_GearOn` 46 骨骼）**：剔除原版 Su-47 悬空机头大舱盒与外凸侧板；前起落架支柱与双前轮整体前移 `+215 cm` 居中对齐 `YF29_NoseGearDoor_L/R`（完全避让机腹重型枪荚），新增实心钛合金液压上延柱、前斜撑杆与双开珠光白舱门直插机头腹面（接地面精准保持 `Z = -297.80 cm`）；后主起落架保留原版 `BN_L/R_*` 减震与车轮旋转绑定，直接从双小腿引擎舱伸出。
