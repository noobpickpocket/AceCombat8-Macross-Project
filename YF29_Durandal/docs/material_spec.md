# 材质插槽、贴图通道与翼尖内焰规范表（`material_spec.md`）

> **防全局崩坏警告**：壳工程内建立的所有**占位母材质（Dummy Master Materials）**仅用于让 `Material Instance` 编译出正确的参数名引用，**绝对禁止打进最终 `_P` 包**，否则会覆盖游戏内共用该母材质的所有原版战机！

---

## 一、 占位母材质清单（强制列入打包排除名单）

> 实测材质继承链：`/Game/Base/Material/Vechicle/MP/MP_Live_Vehicle_Base_UDIM`（根母材质，注意原版目录拼写为 `Vechicle`）→ `/Game/Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Decal`（公共机体实例）→ `/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/Common/MP_PP0026_su47_Decal`（Su-47 基础实例）→ `MI_PP0026_su47_001_Decal`。

| 用途分类 | 原版母材质虚拟路径 | 壳工程占位文件路径 | 打包排除状态 |
| :--- | :--- | :--- | :--- |
| **机体外部根母材质（支持 UDIM）** | `/Game/Base/Material/Vechicle/MP/MP_Live_Vehicle_Base_UDIM` | `Content/Base/Material/Vechicle/MP/MP_Live_Vehicle_Base_UDIM.uasset` | 🚫 强制排除（严禁打包！） |
| **机体外部公共母实例（Decal）** | `/Game/Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Decal` | `Content/Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Decal.uasset` | 🚫 强制排除（严禁打包！） |
| **Su-47 单机基础母实例（Decal）** | `/Game/Vehicles/Aircraft/PP/PP0026_su47/Materials/Common/MP_PP0026_su47_Decal` | `Content/Vehicles/Aircraft/PP/PP0026_su47/Materials/Common/MP_PP0026_su47_Decal.uasset` | 🚫 强制排除（严禁打包！） |
| **座舱盖外视玻璃母材质** | `/Game/Base/Material/Vechicle/M_Live_Canopy_PNO_`（公共实例 `.../Common/Material/MP/MP_Canopy_Outside`） | `Content/Base/Material/Vechicle/M_Live_Canopy_PNO_.uasset`（及 `MP_Canopy_Outside`） | 🚫 强制排除（严禁打包！） |
| **自发光灯具母实例（航行/防撞/编队灯）** | `/Game/Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Emissive`（继承 `MP_Live_Vehicle_Base_UDIM`） | `Content/Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Emissive.uasset` | 🚫 强制排除（严禁打包！） |

---

## 二、 贴图混合通道实测结论（阶段 0 书面锁死，严禁盲猜！）

2026-11-28 实测解析 `MP_Live_Vehicle_Base_UDIM`、`MP_PP0026_su47_Decal`、`MP_PP0038_adfx02_Decal` 及原版 `.ubulk`（DXT1/BC7 区块）确认，**《皇牌空战8》机体主材质不再使用 AC7 传统的 `_MREC` 命名，而是采用 `_MRX` + `_NO`（`BC7` 四通道）双贴图拆包方案**（注：仅起落架独立材质 `MP_Gear` 使用常规 `_C` / `_MRO` (`PF_DXT1`) / `_N` (`PF_BC5`)）：

| 贴图类型后缀 | 压缩格式与分辨率 | 色彩空间 (`sRGB`) | `R` 红通道 | `G` 绿通道 | `B` 蓝通道 | `A` 透明通道 | 原版参数名 (`TextureParameter`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BaseColor** (`_001_C`) | `PF_DXT1`（UDIM VT，`4096×4096`） | ✅ 开启 `sRGB` | R | G | B | 无 Alpha | `Basecolor` |
| **Livemap 混合属性图** (`_001_MRX`) | `PF_DXT1`（UDIM VT，`4096×4096`） | ❌ 关闭 (Linear) | **Metallic 金属度** | **Roughness 粗糙度** | **`X` 辅助遮蔽/高光微掩膜** *(实测均值 232/255，86% > 200)* | 无 Alpha | `Livemap` |
| **Normal + AO 法线遮蔽图** (`_001_NO`) | `PF_BC7`（UDIM VT，`4096×4096`，**非 `BC5`**） | ❌ 关闭 (Linear) | **Normal X** *(中值 127)* | **Normal Y** *(DirectX `-Y`，中值 126)* | **Ambient Occlusion (`O`)** *(实测平法线处 54~254 变化)* | **UV 岛掩膜** *(有效区 `255`，空白背景 `0`)* | `Normalmap` |
| **DirtMask 污渍遮罩** (`_DirtMask`) | `PF_DXT1` | ❌ 关闭 (Linear) | 色差褪色 (`Ctrl_R_ColorUnevenness`) | 油污 (`Ctrl_G_OilDirt`) | 烟熏 (`Ctrl_B_Smoke`) | 无 Alpha | `DirtMask` |
| **Emissive 自发光贴图** *(折跃水晶/内焰)* | `2048` 或 `4096` | ✅ 开启 `sRGB` | R | G | B | — | `EmissiveLightMap`（若复用 `MP_Aircraft_Emissive`）或自定义自发光 `MI` |

---

## 三、 翼尖双引擎内焰锥（Emissive Cone Mesh）动态参数核查结果

阶段 0 实测核查 `MP_Aircraft_Decal`、`MP_Aircraft_Emissive`、`MP_Live_Vehicle_Base_UDIM`、`MI_PP0026_su47_Emissive`、`MI_PP0038_adfx02_Emissive`、`BP_PlayerPlane_*`、`ABP_*_Body` 与 `MPC_VFX_Control` 后确认：

- [ ] **存在可用动态参数**：*(已排除)*
- [x] **不存在可用动态参数（或仅由 Niagara VFX 独立消费）**：
  * **实测事实**：原版机体网格所用的 `MP_Aircraft_Emissive` 仅暴露 `Navigation_Emissive_Intensity`、`Landinglight_Emissive_Intensity`、`FormationEmissive_Intensity`、`AntiCollision_Emissive_Intensity`、`AntiCollisionEmissiveAnimSpeed` 等航行/灯光参数，**不存在任何由飞控代码按单机油门实时驱动的机体网格喷口推力标量参数**。游戏内主引擎尾焰（`AB_Core_L/R`、`AB_Cone_L/R`、`AB_FakeLight_L/R`）是由 `DT_PP00xx_FX_MapTable` 挂接于 `SOC_EF_Burner_01/02` 的 **Niagara 粒子系统**独立生成（使用 `M_AfterBurnerCone05_ON` 等 VFX 材质）；而物理喷口叶片开合则是 `ABP_*_Body` 中 `LiveAnimNode_FlightEngineBlend`（`ThrusterSettings`）驱动 `afterburn` / `close` **Morph Target** 实现。
  * **执行方案**：翼尖内焰锥使用**静态自发光 `Material Instance`**，将亮度校准至“白昼可见、夜间/机库怠速不刺眼过曝”的折中值，并在 V1.0 发布文档《已知限制》中注明“翼尖副引擎内焰保持常亮状态”。

---

## 四、 YF-29 `Skeletal Mesh` 材质插槽顺序契约表（基底机：`PP0026_su47`）

> 实测 `SK_PP0026_su47` 原版插槽共 13 个，其中外部核心槽位为 `MI_su47_Decal`、`MI_su47_Glass`、`MI_su47_Canopy1`、`MI_su47_Canopy2`、`MI_su47_Emissive`；`SK_PP0026_su47_GearOn` 共 3 个槽位（`MI_su47_Gear`、`MI_su47_Glass`、`MI_su47_Decal`）。
> V1.0 替换主网格 `SK_PP0026_su47` 时建议保留原版外部插槽名（便于继承或兼容机库/涂装切换），新增翼尖内焰槽位使用独立静态自发光 `Material Instance`。

| 插槽索引 (`Slot Index`) | 材质插槽名称 (`Material Slot Name`) | 对应 UE5 `Material Instance` 名称 | 覆盖部件范围 |
| :--- | :--- | :--- | :--- |
| `0` | `MI_su47_Decal` *(或 V1.0 锁定 `MI_YF29_Body`，见下方 M1 实测备注)* | `MI_YF29_Body` *(继承 `MP_PP0026_su47_Decal` 或 `MP_Aircraft_Decal`)* | 主机身、机翼、舵面、起落架与武器外壳（UDIM） |
| `1` | `MI_su47_Glass` | `MI_YF29_Glass` *(继承 `MP_Canopy_Outside`)* | 第三人称外视座舱盖透明玻璃 |
| `2` | `MI_YF29_WingtipBurner` | `MI_YF29_WingtipBurner` *(静态自发光 `MI`)* | 左右翼尖推进器内部多层自发光内焰锥网格 |

> **🔔 阶段 3B 实机验证与防串图最终落地方案（2026-12-15 确认）**：
> 1. **实测发现**：AC8 涂装覆写系统并非仅按槽名 `MI_su47_Decal` 匹配，而是会自动替换所有继承自 `MP_Live_Vehicle_Base_UDIM` 的机身材质实例（导致即便改槽名为 `MI_YF29_Body`，机库切换至非 `001` 默认皮肤槽时仍会被 Su-47 原版数码迷彩覆写）。
> 2. **最终防串图方案（已落地）**：
>    - **Slot 0 (`MI_YF29_Body`)** → `MI_YF29_Alto_Body` 继承原版 **`/Game/Vehicles/Aircraft/Common/Material/MP/MP_Gear`**（根母材质 `M_Live_Vehicle_Base`，非 UDIM、无需 VT，使用 `4096×4096` **`PF_BC7`** 高保真 `Basecolor` + **`PF_BC7`** `Livemap (MRO)` + `PF_BC5` `Normalmap`，彻底消除红白条纹 DXT1 色块压缩，完整保留 AC8 菲涅尔/雨雪/积冰），**100% 免疫全皮肤槽位覆写**；
>    - **Slot 1 (`MI_su47_Glass`)** → `MI_YF29_Canopy` 继承 **`MP_Canopy_Outside`**（`M_Live_Canopy_PNO_` 半透明外视座舱玻璃）；
>    - **Slot 2 (`MI_YF29_WingtipBurner`)** → `MI_YF29_WingtipBurner` 继承 **`MP_Gear`**（静态自发光青蓝折跃内焰锥）。

> **Stage A 涂装与模型升级（2026-12-16 — Bandai 30th 开源模型 + 官方分区 4K `PF_BC7/BC5` 烘焙）**：
> - 基于开源 Bandai 30th Anniversary YF-29 干净对称 F 形态重建（保留全部 46 个可拆分子件于 `YF29_StageA_Modular.blend` 供后续阶段 B 变形直接复用；实机网格 81,581 面，30° 机甲硬边锐化，含精简后早乙女阿尔托飞行员与深色战术座舱内饰）。
> - **4K `PF_BC7` 官方早乙女阿尔托红白黑金 PBR 烘焙**：直接继承官方模型按面红/白/黑/钛灰/喷口金属分区，升级机头香槟金六边形、宝石品红 Fold Quartz、对称高分辨率 `SMSlogo_3.png` / `NUNS_logo_6.png` 徽标、香槟金细线、16-sample Cycles 光追 AO（`T_YF29_Alto_MRO` B 通道）与 DirectX `-Y` 缝隙法线（`T_YF29_Alto_N` `PF_BC5`）。
> - **三槽位全皮肤免疫方案**：
>   - **Slot 0 (`MI_YF29_Body`)** → `MI_YF29_Alto_Body`（继承 `MP_Gear`，全涂装槽免疫原版 Su-47 覆盖）
>   - **Slot 1 (`MI_su47_Glass`)** → `MI_YF29_Canopy`（继承 `MP_Canopy_Outside`，`Opacity_ = 0.20` 清晰透视座舱与飞行员）
>   - **Slot 2 (`MI_YF29_WingtipBurner`)** → `MI_YF29_WingtipBurner`（继承 `MP_Gear`，翼尖引擎深槽青蓝等离子发光核，配合 `DT_PP0026_su47_FX_MapTable` 22 行动态四发 Niagara 尾焰）
