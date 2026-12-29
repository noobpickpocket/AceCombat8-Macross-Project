# AC8（Ace Combat 8）飞行设计：环境与操作对机动性的影响

> 逆向对象：*Ace Combat 8: Wings of Theve*，Steam Build 26581806，UE 5.4.4 `Live` 模块 + `AceFlightEngine` 模块
> 配套文档：`docs/AC8_伪空气动力学与气动设计逆向.md`（参数结构与"伪气动"模型本身）
> 相关工程：`E:/新项目#·1`（YF-29 Durandal 模组仓库）
> 文档性质：个人研究存档，不公开发布

---

## 0. 摘要：AC8 的飞行设计可以拆成"三层模型 + 四类环境"

```
┌─────────────────────────────────────────────────────────────────────┐
│ 操作层  输入轴(6) × 操控配置(ControlType/HighGTurnType/FlightAssist) │
│            └─ 改写 SpeedRot / AddRotR / DecRotR / StdArtificialRoll  │
├─────────────────────────────────────────────────────────────────────┤
│ 机体层  AceFlightEnginePlayerParameter (134 字段 / 0x3f8)            │
│            └─ 速度包线 × 10 节点曲线 × 角加速度弹簧 × 失速/PSM 开关  │
├─────────────────────────────────────────────────────────────────────┤
│ 环境层  云(66% 减速) / 气流体积 / 湍流 / 风 / 高度(11~12 km 失速)     │
│            └─ 改写"当前生效的"速度包线与失速门槛                    │
└─────────────────────────────────────────────────────────────────────┘
        AI 走另一条完全不同的通路：AceFlightEngineNpcParameter(9 字段)
        难度只改 AI 的 2 个系数(0.8~1.2)与玩家血量/弹药规则
```

**核心设计取向**：玩家机体是"参数化伪气动 + 操作配置改写手感"，AI 是"9 个运动学参数的简化体"，环境不是连续气动扰动而是**离散的倍率/阈值改写**（云内 66% 减速、11 km 以上失速、气流体积内的强度阈值与正向加速度限制）。

---

## 1. 三层飞行模型：谁在飞

### 1.1 玩家：`AceFlightEnginePlayerParameter`（134 字段）

| 项目 | 值 | 证据 |
|---|---|---|
| 结构 | `/Script/AceFlightEngine.AceFlightEnginePlayerParameter`，134 属性，0x3f8 字节 | usmap；`.workbuddy/afep_layout.json` |
| 挂载 | `LivePlayerPlane + 0x2c28` | `YF29FlightControl.lua` L36；运行时读回日志 |
| 数据 | `DT_PlayerParameter_*` → 31 级 `LevelParameter` | `.workbuddy/ac8_json/DT_PlayerParameter_*.json` |

### 1.2 AI：`AceFlightEngineNpcParameterDataTable`（9 字段）

usmap 里 AI 的飞行参数表**只有 9 个字段**：

```text
AceFlightEngineNpcParameterDataTable : TableRowBase (9)
  PitchSpeed   RollSpeed   YawSpeed
  SpeedNormal  SpeedMax    SpeedMin
  SpeedTurn    Acceleration Deceleration
```

42 张 `DT_FlightEngineNpcParameter_*.json` 每张 5 行（行名 `1..5`）：

| AI 参数表 | 行数 | PitchSpeed | RollSpeed | YawSpeed | SpeedNormal | SpeedMax | SpeedMin | SpeedTurn | Acceleration | Deceleration |
|---|---|---|---|---|---|---|---|---|---|---|
| `A130` | 5 | 5.0 | 10.0 | 10.0 | 400.0 | 1870.0 | 300.0 | 330.0 | 35.0 | 50.0 |
| `ADF11F` | 5 | 80.0 | 193.0 | 10.0 | 800.0 | 2700.0 | 300.0 | 820.0 | 400.0 | 360.0 |
| `AIAS` | 5 | 4.0 | 4.0 | 3.0 | 550.0 | 600.0 | 200.0 | 550.0 | 35.0 | 40.0 |
| `AV8B` | 5 | 20.0 | 60.0 | 13.0 | 400.0 | 1870.0 | 330.0 | 370.0 | 90.0 | 55.0 |
| `BOT_TUT` | 5 | 50.0 | 150.0 | 7.0 | 600.0 | 600.0 | 550.0 | 600.0 | 80.0 | 65.0 |
| `CELO` | 5 | 30.0 | 20.0 | 20.0 | 600.0 | 3000.0 | 300.0 | 330.0 | 50.0 | 50.0 |
| `DummyPlane` | 5 | 26.0 | 80.0 | 7.0 | 600.0 | 1870.0 | 430.0 | 450.0 | 75.0 | 65.0 |
| `E767` | 5 | 5.0 | 10.0 | 10.0 | 400.0 | 1870.0 | 300.0 | 330.0 | 35.0 | 50.0 |
| `EX02_UAVM_First` | 5 | 90.0 | 240.0 | 4.0 | 1000.0 | 3000.0 | 800.0 | 600.0 | 300.0 | 300.0 |
| `F14D` | 5 | 39.0 | 117.0 | 9.100000381469727 | 650.0 | 2400.0 | 600.0 | 650.0 | 91.0 | 104.0 |
| `F17A` | 5 | 25.0 | 60.0 | 13.0 | 500.0 | 1870.0 | 450.0 | 500.0 | 75.0 | 55.0 |
| `F18C` | 5 | 26.0 | 80.0 | 7.0 | 600.0 | 2400.0 | 430.0 | 450.0 | 90.0 | 65.0 |
| `F18F` | 5 | 26.0 | 80.0 | 7.0 | 600.0 | 2400.0 | 430.0 | 450.0 | 90.0 | 65.0 |
| `F22A` | 5 | 75.0 | 175.0 | 7.0 | 1000.0 | 2600.0 | 800.0 | 900.0 | 400.0 | 400.0 |
| `LADN` | 5 | 30.0 | 20.0 | 20.0 | 2000.0 | 7000.0 | 600.0 | 330.0 | 300.0 | 200.0 |
| `M101` | 5 | 90.0 | 240.0 | 4.0 | 1000.0 | 3000.0 | 800.0 | 600.0 | 300.0 | 300.0 |
| `M29A` | 5 | 26.0 | 80.0 | 7.0 | 600.0 | 2400.0 | 430.0 | 450.0 | 90.0 | 65.0 |
| `M31B` | 5 | 50.0 | 110.0 | 10.0 | 1500.0 | 3000.0 | 1500.0 | 1750.0 | 500.0 | 55.0 |
| `MR2K` | 5 | 26.0 | 80.0 | 7.0 | 600.0 | 2400.0 | 430.0 | 450.0 | 90.0 | 65.0 |
| `NORN` | 5 | 4.0 | 3.0 | 0.800000011920929 | 1000.0 | 1000.0 | 200.0 | 1000.0 | 35.0 | 40.0 |
| `P01A` | 5 | 5.0 | 10.0 | 10.0 | 400.0 | 1870.0 | 300.0 | 330.0 | 35.0 | 50.0 |
| `PP0002_f02a` | 5 | 26.0 | 80.0 | 10.0 | 600.0 | 2400.0 | 370.0 | 450.0 | 90.0 | 65.0 |
| `PP0003_f04e` | 5 | 20.0 | 60.0 | 10.0 | 600.0 | 1870.0 | 370.0 | 370.0 | 75.0 | 55.0 |
| `PP0004_F15C` | 5 | 26.0 | 80.0 | 7.0 | 600.0 | 2400.0 | 430.0 | 450.0 | 90.0 | 65.0 |
| `PP0009_su34` | 5 | 26.0 | 80.0 | 10.0 | 650.0 | 2600.0 | 370.0 | 450.0 | 90.0 | 65.0 |
| `PP0014_rflm` | 5 | 35.0 | 100.0 | 13.0 | 650.0 | 2600.0 | 330.0 | 530.0 | 90.0 | 80.0 |
| `PP023_f16c` | 5 | 50.0 | 150.0 | 7.0 | 650.0 | 1870.0 | 550.0 | 600.0 | 80.0 | 65.0 |
| `PP025_BOT` | 5 | 60.0 | 100.0 | 10.0 | 1800.0 | 2400.0 | 800.0 | 900.0 | 600.0 | 400.0 |
| `PP025_f18f` | 5 | 35.0 | 95.0 | 10.0 | 700.0 | 2400.0 | 650.0 | 700.0 | 170.0 | 70.0 |
| `PP035_yf23` | 5 | 46.0 | 130.0 | 7.0 | 800.0 | 2600.0 | 700.0 | 750.0 | 140.0 | 100.0 |
| `SLCMP` | 5 | 51.0 | 149.0 | 8.0 | 400.0 | 2500.0 | 300.0 | 370.0 | 150.0 | 200.0 |
| `SU33` | 5 | 60.0 | 160.0 | 7.0 | 750.0 | 2400.0 | 600.0 | 700.0 | 300.0 | 300.0 |
| `SU35` | 5 | 60.0 | 160.0 | 7.0 | 750.0 | 2400.0 | 600.0 | 700.0 | 300.0 | 300.0 |
| `SU47` | 5 | 46.0 | 130.0 | 4.0 | 600.0 | 2400.0 | 500.0 | 580.0 | 140.0 | 100.0 |
| `SU48_SU57` | 5 | 75.0 | 175.0 | 7.0 | 950.0 | 2600.0 | 750.0 | 850.0 | 350.0 | 350.0 |
| `SUPS` | 5 | 25.0 | 10.0 | 3.0 | 600.0 | 2800.0 | 400.0 | 550.0 | 200.0 | 40.0 |
| `TYPN` | 5 | 45.0 | 150.0 | 7.0 | 800.0 | 2600.0 | 600.0 | 650.0 | 140.0 | 80.0 |
| `UAVM` | 5 | 60.0 | 270.0 | 4.0 | 4000.0 | 8000.0 | 180.0 | 530.0 | 840.0 | 1700.0 |
| `UAVN` | 5 | 90.0 | 325.0 | 7.0 | 1200.0 | 4500.0 | 300.0 | 900.0 | 600.0 | 520.0 |
| `UAVS` | 5 | 45.0 | 120.0 | 4.0 | 1400.0 | 2800.0 | 650.0 | 800.0 | 180.0 | 240.0 |
| `X40A` | 5 | 90.0 | 240.0 | 7.0 | 800.0 | 3000.0 | 600.0 | 600.0 | 300.0 | 300.0 |
| `j39e` | 5 | 50.0 | 140.0 | 10.0 | 700.0 | 2400.0 | 600.0 | 650.0 | 90.0 | 65.0 |

对照玩家侧：**AI 没有 SpeedRot 曲线、没有 AddRotR/DecRotR、没有失速、没有高度失速、没有云内衰减字段**——AI 的机动是 `PitchSpeed/RollSpeed/YawSpeed`（度/秒）+ `SpeedTurn`（转弯速度）+ 加减速速率直接驱动的运动学模型。这就是为什么玩家可以靠能量/失速机制和 AI 拉开差距，而 AI 永远"不会失速"。

少数表存在"行间差异"（只有 4 张）：`SU33`（行1 为 60/160/750，行2–5 为 26/80/600）、`SUPS`、`UAVM`、`UAVS`——即同一机型在不同行/档位上换一套机动数值。

### 1.3 僚机：35 张表，数值只有 1 套

`DT_WingmanFlightEngineNpcParameter_*.json` 共 35 张、每张 5 行，全部行去重后**只剩 1 个值**：

```json
{"PitchSpeed":90,"RollSpeed":325,"YawSpeed":7,"SpeedNormal":600,"SpeedMax":4500,
 "SpeedMin":300,"SpeedTurn":520,"Acceleration":600,"Deceleration":520}
```

即**僚机是一套统一的"高性能机动"参数**（Pitch 90 vs 普通 AI 的 26–80、SpeedMax 4500 vs 2400–2800），仅按文件名挂在各机型上便于索引。

---

## 2. 操作层设计

### 2.1 输入通道：`LivePlayerPlane` 上的 6 个 float 输入

运行时反射 dump 出的输入属性（`UE4SS.log`）：

```
[YF29Flight] LivePlayerPlane inputProps=[DropTankInputDuration, InputBrake, InputLeftYaw,
  InputPitch, InputRightYaw, InputRoll, InputThrottle, bEnableCameraInput,
  bEnableChangeTargetInput, bEnableFlareInput, bEnableMovmentInput,
  bEnableWeaponInput, bEnableWingInput]
  collProps=[EnvCollisionBottomLengthFromCenterInMeter, EnvCollisionTopLengthFromPilotInMeter]
```

| 属性 | usmap 索引 | 类型 | 语义 |
|---|---|---|---|
| `InputThrottle` | 8 | Float | 油门（0–1） |
| `InputBrake` | 9 | Float | 减速板 |
| `InputLeftYaw` / `InputRightYaw` | 10 / 11 | Float | 左右偏航（分开存，便于做坡度协调） |
| `InputRoll` | 12 | Float | 滚转 |
| `InputPitch` | 13 | Float | 俯仰 |

输入归一化后由输入开关门控（`bEnableMovmentInput`=能不能动、`bEnableWingInput`=能不能转、`bEnableCameraInput`、`bEnableWeaponInput`、`bEnableFlareInput`、`bEnableChangeTargetInput`），这是过场/落地/装填时的"锁操作"机制。

**反转与单键开关**（同样是 `LivePlayerPlane` 属性）：

| 属性 | 索引 | 作用 |
|---|---|---|
| `bIsPitchAxisReversed` | 81 | 俯仰轴反转 |
| `bIsTrottleYawReversed` | 82 | 油门/偏航反转（"Trottle" 为原文拼写） |
| `bIsHighGTurnSingleButton` | 83 | 高 G 转向改为单键触发 |
| `bIsABMaxSingleButton` | 84 | 最大加力改为单键触发 |

### 2.2 三选项的持久化：`LiveFlightSystemSaveData`

usmap（9 字段）就是玩家在菜单里看到的"操作设置"本体：

```
LiveFlightSystemSaveData
  0 ControlType          Enum:EOptionsControlTypes(Byte)      { Standard:0, Expert:1 }
  1 HighGTurnType        Enum:EOptionsHighGTurnTypes(Byte)     { TypeA:0, TypeB:1 }
  2 bIsFlightAssistOn    Bool
  3 bIsVibrationOn       Bool
  4 bIsHapticFeedbackOn  Bool
  5 bIsAdaptiveTriggerOn Bool
  6 bUseAutoWeathering   Bool
  7 bAllowInactiveGameUpdate Bool
  8 bAllowInactivePlaySound  Bool
```

| 选项 | 枚举 | 对飞行的影响路径 |
|---|---|---|
| `ControlType` | `Standard=0 / Expert=1` | 走 `StdArtificialRoll` / `YawRateStdNrm` / `PitchBounceGear_Standard`（或 `_Expert`）还是走 `SpeedRot` 曲线 + `AddRotR/DecRotR` 直驱 |
| `HighGTurnType` | `TypeA=0 / TypeB=1` | 高 G 转向（Drift）的输入形状（持续拉杆 vs 点按） |
| `bIsFlightAssistOn` | Bool | 飞行辅助开关（俯仰/滚转辅助与自动回正） |

**初始值由难度决定**（`DT_Difficulty` 的 `bFlightAssistOnForNewGame`）：

| 难度 | PlayerHealthModifier | 无限机枪 | 无限主武器 | 返航线回复血量 | **bFlightAssistOnForNewGame** |
|---|---|---|---|---|---|
| Casual | 300 | ✓ | ✓ | ✓ | **true** |
| Easy | 200 | ✓ | ✗ | ✓ | **true** |
| Normal | 100 | ✓ | ✗ | ✓ | **false** |
| Hard | 100 | ✗ | ✗ | ✓ | **false** |
| Ace | 100 | ✗ | ✗ | ✗ | **false** |
| FreeFlight | 100 | ✓ | ✗ | ✓ | **false** |

（数据源：`DT_Difficulty.json`，6 行；`MissionClearMRPModifier`/冷却时间为 100–150 与 25–150 的倍率，与飞行无关。）

> 结论：**飞行辅助默认只在 Casual/Easy 打开**，Normal 及以上要玩家自己在选项里开。

### 2.3 输入 → 角运动：弹簧模型与三条并行通路

从 AFEP 字段可以还原出三条并行的"输入→转动"通路：

```
通路 1（曲线直驱）  InputPitch/Roll/Yaw × SpeedRot_i  → 目标角速度(deg/s)
                         ↑ 按 SpeedGraph_i 做速度插值
通路 2（角加速度）  InputPitch/Roll/Yaw × InputRotAdd  → 角加速度
                    松杆        × InputRotDec  → 角减速度
                    起始/停止   × AddRotR / DecRotR
通路 3（Standard）  Roll → StdArtificialRoll (固定 43°/s) ；Yaw → YawRateStdNrm (0.58 归一化)
```

三条通路的数值对照（Su-47 Lv00）：

| 参数 | Pitch | Yaw | Roll | 语义 |
|---|---|---|---|---|
| `SpeedRot3`（600 km/h 节点） | 259.9 | 126.0 | 161.8 | 该速度下的目标角速度 deg/s |
| `AddRotR` | 2.0 | 2.5 | 2.5 | 起始角加速度 |
| `DecRotR` | 2.6 | 2.6 | 2.6 | 停止角减速度 |
| `InputRotAdd` | 2.2 | 2.7 | 2.0 | 输入期角加速度增益 |
| `InputRotDec` | 1.5 | 1.1 | 1.25 | 松杆期角减速度增益 |
| `StdArtificialRoll` | — | — | 43 | Standard 模式固定滚转率 |
| `YawRateStdNrm` | — | 0.58 | — | Standard 偏航率归一化 |

### 2.4 Standard vs Expert 的量化差异

| 差异点 | Standard | Expert | 证据 |
|---|---|---|---|
| 滚转 | `StdArtificialRoll = 43`（固定滚转率） | 由 `SpeedRot` 三轴 + `AddRotR` 驱动 | AFEP 字段名 + 数值 |
| 偏航 | × `YawRateStdNrm (0.58)` | 全量 | 同上 |
| 带架接地弹跳 | `PitchBounceGear_Standard = 40`, `RollBounceGear_Standard = 5` | `PitchBounceGear_Expert = 20`, `RollBounceGear_Expert = 25` | 37 机全部 40/5 与 20/25 |
| 气动限位 | 空中 `PitchLimitMax = RollLimitMax = 360`（不限位），带架 `PitchLimitMaxGear = 60`（`f16c` 为 15），`RollLimitMaxGear = 180` | 同（限位字段不区分模式） | usmap 字段 + 跨机统计 |
| 反转/单键 | `bIsPitchAxisReversed`、`bIsTrottleYawReversed`、`bIsHighGTurnSingleButton`、`bIsABMaxSingleButton` | 同 | LivePlayerPlane 属性 |

**注意**：Standard 模式是用"固定角速度"绕着真实曲线走，所以新手模式下**速度对滚转率几乎没有影响**（永远 43°/s），这也是"伪气动"最容易观测到的一处。

### 2.5 加力与推力时序：操作手感的时间常数

| 字段 | 37 机取值 | 含义 |
|---|---|---|
| `ThrustMinWait` | 3.0（37/37） | 从 0 到军推的响应延迟（s） |
| `AfterburnerWait` | 1.5（37/37） | 进入加力的延迟（s） |
| `ThrustMaxWait` | 6.0（`m21b` 为 4.0） | 到最大推力的时间常数（s） |
| `PowerAfterBurnerR` | 1.3（31 机）/ 1.0（6 机：`av8b, a10c, a06e, a06e_ms15, su25, e06b`） | 加力推力倍率 |
| `MaxSpeedAfterBurnerR` | 1.2（28 机）/ 1.0（9 机，含 `f14a, su30sm, adfx02`） | 加力最高速倍率 |
| `ABMaxDurationMax` / `ABMaxCoolTime` / `ABMaxProhibitionTime` | 30 / 20 / 3 s | 加力过热限制 |
| `AcceleR` / `DeceleR` / `DeceleR_LowSpeed` | 2.0–6.4 / 2.2–5.7 | 加减速倍率 |

→ 操作影响：**加力 30 秒后进入 20 秒冷却、3 秒禁用**，且"到最大推力要 6 秒"。这两个常数全机队统一，是《皇牌空战》系列一贯的"加力节奏"。

### 2.6 高 G 转向（Drift）：操作怎么改变机动性

状态机参数（跨 37 机统计，见配套文档 §3.8）：

| 参数 | 值/分布 | 操作含义 |
|---|---|---|
| `DriftStartInputTime` | 0.2 / 0.3 / 0.4 / 0.5 s（6/9/17/5 机） | **拉杆多久开始"高 G 漂移"**：重型机 0.4–0.5 s，轻型机 0.2–0.3 s |
| `DriftSpeedMinStart` / `DriftSpeedEnd` | 100 / 150 | 速度低于 100 不能进，掉到 150 退出 |
| `DriftStopDiffRadian` | 2.5（31 机）/ 3.0（6 机） | 转过 ~143°/172° 自动结束 |
| `DriftPitchRate` / `YawRate` / `RollRate` | 0.8 / 1.0 / 5.0 | 转向期三轴倍率（滚转 ×5） |
| `DriftSpeedDecR` / `_LowSpeed` | 150 / 150 | 转向期掉速率 |
| `DriftSpeedDecMax` | 5000 | 掉速底线 |
| `DriftAddPitchR` | 0.016 | 转向附加大迎角抬头 |
| `DriftIsEndReleaseThrottle` | true | **松油门立即结束** |
| `HighGTurnType` | TypeA / TypeB | 输入形状（持续 vs 点按） |

→ 操作推论（B 级推断）：
1. **高 G 转向 = 用速度换瞬时角速度**：`PitchRate 0.8` 实际上是"在 `SpeedRot` 基础上叠加/改写"，掉速率 150 是"每秒扣 150 km/h 量级"的硬扣。
2. 滚转倍率 5.0 → 高 G 转向里**滚转是主要输出**，所以体感是"整机被甩过去"而不是"压杆转圈"。
3. `DriftStopDiffRadian=2.5`（143°）意味着高 G 转向**天然只能转半个圈**，超过就自动退出——这就是"眼镜蛇"类动作的边界。

### 2.7 PSM（失速后机动）：操作上的"第二套飞控"

| 项目 | 值 | 证据 |
|---|---|---|
| 开关 | `DriftPostStallManeuverability`：None / **Cobra** / **Kulbit** | AFEP 枚举 `EAcePostStallManeuverability` |
| 支持机型 | Cobra 7 型、Kulbit 8 型，其余 22 型 None | 37 机统计（表见文末附录） |
| 俯仰倍率 | `DriftPitchRate_PSM = 5.0`（对主倍率 0.8 的 6.25 倍） | AFEP |
| 偏航/滚转倍率 | `DriftYawRate_PSM = 1.9`、`DriftRollRate_PSM = 5.0` | AFEP |
| 速度门限 | `DriftPostStallManeuverSpeedEnd = 500` | AFEP |
| 杆量归零判定 | `PostStallManeuverNeutralLengthTime` | LivePlayerPlane #60 |
| 甩导 | `PSMShakeOffEffectiveRange/Angle/Time` | LivePlayerPlane #61–63、PlayerPlaneDataTable #43–45 |
| 运行时状态 | 14 字段 `FlightEngineOnline_HighGTurn`（含 `PostStallManeuverPitchDeltaTotal` 等累计角） | usmap |

→ 操作影响：PSM 期间**俯仰能力直接 ×6.25**、**速度门限放宽到 500 km/h 以下仍可操控**，并附带"甩掉追尾导弹"的判定窗口。这是 AC8 里"人能做的事 AI 做不到"的核心来源（AI 侧无任何 PSM 字段）。

---

## 3. 环境层设计

### 3.1 云：一套"倍率 + 阈值重设"的离散机制

**数据表**（`DT_NPC_Cloud.json`，1 行 `NCID_00`；结构 = usmap `LiveCloudDataTable` 8 字段）：

| 字段 | 值 | 说明 |
|---|---|---|
| `InCloudDensityMin` / `InCloudDensityMax` | 0 / 1.0 | 云密度区间 |
| **`InCloudMovementDegradePercent`** | **66.0** | **云内机动性直接压到 66%** |
| `CloudEnterDensity` / `CloudExitDensity` | 0.25 / 0.1 | 进云/出云的**滞回阈值**（防抖） |
| `CloudSearchDistanceMeter` | 1000 | 云探测距离（m） |
| `CloudAvoidanceDensity` | 1.0 | 避让密度阈值 |
| `WingTipEffectExitCloudDuration` | 5.0 | 翼尖云絮特效残留（s） |

**玩家侧的云**（`LivePlayerPlane` 属性 #35–57，共 23 个云相关字段）：

| 字段 | 索引 | 语义 |
|---|---|---|
| `bIsInCloud` / `bIsInSand` / `bIsInIce` | 35 / 36 / 37 | 入云 / 沙尘 / 结冰状态位 |
| `CurrentCloudDensity` / `SmoothCloudDensity` | 38 / 39 | 当前密度 / 平滑后密度（用于插值） |
| `IceTriggerCloudDensity` | 52 | 结冰触发密度 |
| **`InCloudMovementDegradePercent`** | **53** | 云内机动衰减（%） |
| `InCloudMovementDegradeDuration` | 54 | 衰减的过渡时长（防瞬间掉速） |
| `InCloudStallSpeed` / `InCloudBuffetSpeed` | 55 / 56 | **云内替换失速/抖振门槛** |
| `InCloudMovementDegradePercent2` | 57 | 二级衰减（沙/冰等分层） |
| `CanopyEffect*`（41–51） | — | 座舱雨滴/结冰/后处理（纯表现） |

**附属规则**（usmap 名称表，属 `Live` 模块而非 `AceFlightEngine`）：

```
LockonRangeReductionInCloud / PA_LockonRangeReductionInCloud
HomingReductionInCloud
LostTargetInCloudTime / LostTargetInCloudRecoveryTime / LostTargetInCloudRecabvaryTime(原文)
LiveCloudDensityInfo{Enter, Exit}  ; LiveCloudDataTable.InCloudDensityMin/Max
LiveIsInCloudStatement / LiveAIDecoratorIsInCloud  (AI 侧云判断)
```

→ 量化影响：**云内机动性 66%（−34%）+ 失速门槛被 `InCloudStallSpeed` 改写 + 锁定距离与导弹追踪衰减**，且进出云用 0.25/0.1 的滞回与 `DegradeDuration` 平滑，避免"进出云瞬间抖一下"。

### 3.2 气流体积：AC8 的"上升/下沉气流 + 乱流容器"

**放置物**（usmap `LiveAirCurrentVolume : Actor`，15 字段）：

```
DirectionComponent(Object) Strength(Float) TurbulenceRange(Float)
bAllowTurbulenceInOppDir(Bool) OppDirProbability(Float)
TurbulenceStableDurationMin/Max(Float) TurbulenceMaxEffectDelay(Float)
TurbulenceFadeDelay(Float) TurbulenceRotationRate(Float)
TurbulenceMaxRotationAngle(Float) TurbulenceRotationDelay(Float)
RadiusUU(Float) MinAltitudeUU(Float) MaxAltitudeUU(Float)
```

**配置描述**（usmap `LiveAirCurrentVolumeDesc : LiveDescBase`，18 字段，与上 1:1 对应 + 位置/旋转/类）：

```
Location(Vector) Rotation(Rotator) AirCurrentVolumeClass(Object) Strength TurbulenceRange
OppDirProbability TurbulenceStableDurationMin/Max TurbulenceMaxEffectDelay TurbulenceFadeDelay
TurbulenceRotationRate TurbulenceMaxRotationAngle TurbulenceRotationDelay
Radius MinAltitude MaxAltitude bAllowTurbulenceInOppDir AttachParentAIObjectName
```

**玩家在气流里的规则**（usmap `LivePlayerAirCurrent`，23 字段，挂在 `LivePlayerPlane.PlayerAirCurrent` #67）：

| 字段 | 语义 |
|---|---|
| `InAirCurrentMovementDegradePercent` | 气流内机动衰减（%） |
| `AirCurrentStrengthThreshold` | 生效的强度阈值（弱气流不生效） |
| `AirMaximumAttenuation` | 最大衰减 |
| `AirMaximumAcceleration` | 气流能给的**最大加速度上限**（不是无限吹） |
| `AirRotationAdaptationRate` / `AirRotationInterpSpeed` | 姿态适配/插值速度 |
| `bAirCurrentSmallHandAvoidance` | 小舵量避让（防止微操被气流带偏） |
| `...VFX...`（11–20） | 粒子/尼亚加拉表现 |
| `OwnerPlane` | 反向引用 |

另有 `LiveAirCurrent`（2 字段）：`AirCurrentPositionInfluenceModifier`、`AirCurrentRotationInfluenceModifier`——**位置与旋转影响的两个独立修正系数**；联机同步结构 `FlightEngineOnline_AirCurrent{Movement(Vector), Rotation(Rotator)}`。

→ 设计读法：气流不是"力"，而是**带阈值、带上限、带位置/旋转修正的位移+旋转偏移**；它的效果通过 `InAirCurrentMovementDegradePercent` 与机动衰减同一条管线。

### 3.3 湍流与风

| 对象 | 字段 | 语义 |
|---|---|---|
| `LiveTurbulencePlug`（7） | `CachedPlayerPlane`、`ConfigureCameraShakeType(Enum:ELiveCameraShakeType)`、`ConfigureCameraShakeCloudDensity`、`ConfigureCameraShakeRequiredDuration`、`ConfigureCameraShakeCooldown(FloatInterval)`、`CameraShakeCloudDensityDuration`、`CameraShakeCooldown` | 湍流主要在**镜头震动**层：满足云密度与持续时长后触发 Cooldown 内的震屏 |
| `LiveWorldWind`（4） | `bManualWind`、`WindDirection(Vector2D)`、`WindSpeed(Float)`、`WindSpeedToVectorMag(Object)` | 全局风：方向(2D)+速度，可手动覆盖 |
| `LiveCharacterWindManager`（6） | `RigidBodyWindDirectionYaw/Power/Frequency`、`MaterialWindDirectionYaw/Power/Frequency` | 风只作用于**布料/植被材质与刚体抖动**（表现层） |
| `LiveWindsock`(6) / `LiveWindSockInstance`(6) | — | 风向袋 |

配套资产（pak 包清单 → `raw_extracts/verify_usmap/pakchunk*_manifest.json`）：

```
/Game/Blueprints/Vehicle/Player/Camera/CameraShake/BP_CamShake_Turbulence(_Cockpit)
/Game/Blueprints/Vehicle/Player/Camera/CameraShake/BP_CamShake_AirCurrentEnter
/Game/Blueprints/Vehicle/Player/Camera/CameraShake/BP_CamShake_CloudIn / CloudEnter / CloudExit
/Game/Blueprints/Vibration/Curve/CUR_VibrationAirCurrent / CUR_VibrationInAirCurrentCameraShake / CUR_VibrationStall
```

以及 usmap 名称：`InAirCurrentCameraShake`、`VelocityTurbulenceScale`、`bTurbulence`。

→ **重要区分**：`LiveWorldWind`/`LiveCharacterWindManager` 影响的是**表现（布料、植被、烟）**，没有字段连到 AFEP；真正影响玩家机动的是 `LivePlayerAirCurrent` + `LiveTurbulencePlug`（震屏）+ 云。不要把"环境风"当成气动风。

### 3.4 高度：唯一的"空气稀薄"机制

| 字段 | 值 | 生效 |
|---|---|---|
| `AltStallStart` | 11000 m（36 机）/ 12000 m（`x40a`） | 开始衰减 |
| `AltStall` | 12000 m（36 机）/ 13000 m（`x40a`） | 完全生效 |
| `RotStallR` | 2.0–6.0（8 档） | 失速时的失控角速度 |

→ 超过 11 km 后进入"稀薄空气"衰减，超过 12 km 完全生效：表现为**速度包线收缩/失速门槛上移/失控率增大**（具体耦合系数在 C++，数据表只给这三个参数）。`x40a`（高升限验证机）被单独放宽 1000 m。

### 3.5 碰撞与地形

| 字段 | 位置 | 语义 |
|---|---|---|
| `EnvCollisionBottomLengthFromCenterInMeter` | LivePlayerPlane #150 | 机体向下的碰撞半径 |
| `EnvCollisionTopLengthFromPilotInMeter` | LivePlayerPlane #151 | 座舱向上的碰撞长度 |
| `BackFlightAngle` | #69 | 后退判定角度 |
| `PlaneSphereCollisionRadiusCoefficient` | `DT_NPC_Difficulty` | AI 碰撞球半径系数（难度 1.2 → 0.8） |

运行时也被模组实测确认（`UE4SS.log` 的 `collProps=[...]` 行）；模组的"防撞"逻辑就是读这两个字段做前向探测（`YF29FlightControl.lua` L1256–1364）。

---

## 4. 量化影响矩阵（可直接当"操作手册"用）

### 4.1 环境 → 机动性

| 环境 | 触发条件 | 作用字段 | 数值 | 对机动的影响 |
|---|---|---|---|---|
| 入云 | 密度 > `CloudEnterDensity` | `InCloudMovementDegradePercent` | **66%** | 机动性 −34%，失速/抖振门槛由 `InCloudStallSpeed/BuffetSpeed` 改写 |
| 出云 | 密度 < `CloudExitDensity` | 同上 | 滞回 0.25/0.1 | 防抖；`DegradeDuration` 平滑 |
| 气流体积内 | 强度 > `AirCurrentStrengthThreshold` | `InAirCurrentMovementDegradePercent`、`AirMaximumAcceleration`、`AirMaximumAttenuation` | 配置化 | 位移/旋转被推走，机动被衰减，但有加速度上限 |
| 湍流 | 云密度 + 持续时长 | `LiveTurbulencePlug` | Cooldown 控制 | 主要是镜头震动，不改 AFEP |
| 高空 | > 11000 m | `AltStallStart/AltStall` + `RotStallR` | 11000/12000 m | 速度/姿态包线收缩，失控率上升 |
| 低空 | < `SpeedStall` | `SpeedStall/Buffet/RotStallR` | 机型相关（140–230） | 抖振→失速→失控 |

### 4.2 操作 → 机动性

| 操作 | 生效字段 | Su-47 数值 | 效果 |
|---|---|---|---|
| 拉杆（Pitch 输入） | `InputPitch` → `InputRotAdd` / `SpeedRot*[0]` | 2.2 / 66–271 deg/s | 角加速度 + 目标角速度双通路 |
| 松杆 | `InputRotDec` / `DecRotR` | 1.5 / 2.6 | 角速度收敛（弹簧回中） |
| 滚转 | `InputRoll` → `SpeedRot*[2]` / `StdArtificialRoll` | 67–162 deg/s / 43（Standard） | Expert 随速度变化，Standard 恒定 |
| 偏航 | `InputLeftYaw/RightYaw` → `SpeedRot*[1]` × `YawRateStdNrm` | 50–132 deg/s × 0.58 | 偏航最弱轴 |
| 高 G 转向 | 持续拉杆 > `DriftStartInputTime` | 0.4 s；`DriftPitchRate 0.8`、`Roll 5.0` | 瞬时角速度放大，按 `DriftSpeedDecR 150` 掉速，转 2.5 rad 结束 |
| PSM（Kulbit/Cobra） | 低速 + PSM 机型 | `DriftPitchRate_PSM 5.0`、`SpeedEnd 500` | 俯仰能力 ×6.25，可低于 500 km/h 操控并甩导 |
| 油门/加力 | `InputThrottle` → `ThrustMinWait/AfterburnerWait/ThrustMaxWait` | 3 / 1.5 / 6 s | 加力 30 s → 冷却 20 s → 禁用 3 s |
| 减速板 | `InputBrake` → `DeceleR` | 3.45 | 减速倍率 |
| 起落架 | `PitchLimitMaxGear` / `RollLimitMaxGear` / `BounceGear_*` | 60（`f16c` 15）/ 180 / Standard 40·5、Expert 20·25 | 限位收紧 + 接地弹跳 |
| 飞行辅助 | `bIsFlightAssistOn` | — | 俯仰/滚转辅助与回正（C++ 侧，表内无字段） |

### 4.3 环境 × 操作 的交互点

| 场景 | 交互 |
|---|---|
| 云内 + 高 G 转向 | 高 G 转向靠速度换角速度，而云内又扣 34% 机动 → **云内做高 G 转向是双重惩罚**（速度掉得更快、角速度也被压） |
| 云内 + PSM | `InCloudStallSpeed` 改写失速门槛，但 PSM 的门限 `DriftPostStallManeuverSpeedEnd` 是独立字段 → 云内 PSM 的可用速度窗被压缩 |
| 高空 + 加力 | 高空失速上移 + 加力 30/20/3 限时 → 高空追击的"能量窗口"很短 |
| 气流 + 小舵量操作 | `bAirCurrentSmallHandAvoidance` 让微小输入不被气流放大，即"微操稳、猛推才被吹走" |
| 难度 Casual/Easy | `bFlightAssistOnForNewGame=true` → 默认开辅助；同时 AI 的 `PitchSpeedCoefficient/RollSpeedCoefficient=0.8` |

---

## 5. 难度到底改了什么（重要：不改玩家机动性）

**玩家侧**：`DT_Difficulty` 只改 4 件事——血量倍率（300/200/100）、无限机枪/主武器、返航线回血、`bFlightAssistOnForNewGame` 初始值、以及任务收益与冷却倍率。**没有任何字段缩放玩家的 `SpeedRot`/`AddRotR`**，即**难度不会让玩家飞机变笨或变灵**。

**AI 侧**（`DT_NPC_Difficulty`，5 行）：

| 难度 | PitchSpeedCoefficient | RollSpeedCoefficient | PlaneSphereCollisionRadiusCoefficient | PilotRankAddition |
|---|---|---|---|---|
| C.Story | 0.80 | 0.80 | 1.20 | −1 |
| Easy | 0.90 | 0.90 | 1.10 | −1 |
| Normal | 1.00 | 1.00 | 1.00 | 0 |
| Hard | 1.10 | 1.10 | 0.90 | +1 |
| Ace | 1.20 | 1.20 | 0.80 | +1 |

外加 `BlackoutStartTime/ExecTime` 的修正（±1~4 s，玩家黑视计时）与 `MissileNumberLimitPlane=2`。

→ 结论：**难度曲线是通过 AI 的俯仰/滚转系数（0.8→1.2，共 ±20%）与碰撞球大小（1.2→0.8，−33%）实现的**，几乎不碰玩家的飞行模型。

---

## 6. 设计意图推断（与可验证的玩法结论）

以下每条都给"推断"标记，便于区分硬证据。

1. **【推断】环境是"关卡编辑器里的作弊器"**：云内 66%、高度 11/12 km、气流体积，都是策划在关卡里放的**开关式修饰**，而不是物理场。证据：所有数值都是规整百分数/整数阈值，且没有连续场求解所需的数据。
2. **【强推断】Standard 是"轨道式手感"**：`StdArtificialRoll=43` 固定滚转率 + `YawRateStdNrm`，意味着 Standard 模式玩家几乎不用关心能量与速度对滚转的影响——这就是"新手友好"的实现方式。
3. **【强推断】"高 G 转向"是《PEM》之后的系列内核**：`DriftStartInputTime`、`DriftStopDiffRadian`、`DriftSpeedDecR` 这套字段在 AC7 已有同名概念，本作把它们数据化成 21 个字段并开放给每机调参。
4. **【强推断】PSM 是"玩家特权"**：AI 参数表只有 9 个字段，完全没有 PSM/失速/云内机制；PSM 的 `PSMShakeOff*` 直接作用于导弹追踪 → 这是唯一能"合法甩掉导弹"的机动。
5. **【推断】`RotGravR` 的"半值档"是给"轻手感冒险机"准备的**：13 台半值机（F-15C/F-22A/F-16C/MiG-31/Su-57 等）都是敏捷或高速重型机，半值即"慢速时掉头不那么沉"。
6. **【推断】云/气流层的真实实现主要在 C++ 侧**：`LivePlayerPlane` 提供了 20+ 个云字段与 23 个气流字段，但 `DT_NPC_Cloud` 只有 1 行、`LiveCloudDataTable` 只有 8 个标量 → 说明**艺人/策划只配"一组全局云参数"，每张关卡用同一套规则**。

---

## 7. 复现与自查

```bash
# 环境/难度取证
./raw_extracts/tools/retoc.exe -a 0x0890BB89…0C9 to-legacy \
    "F:/SteamLibrary/steamapps/common/ACE COMBAT 8/Game/Content/Paks" \
    .workbuddy/cloud_extract -f "DT_NPC_Cloud" --version UE5_4 --no-shaders
export LOCALAPPDATA="$(pwd)/raw_extracts/tmp_localappdata"
./raw_extracts/tools/UAssetGUI.exe tojson \
    .workbuddy/cloud_extract/Live/Content/Datatables/AI/NPC/Cloud/DT_NPC_Cloud.uasset \
    .workbuddy/cloud_extract/DT_NPC_Cloud.json VER_UE5_4 "ace 5.4.3-0+UE5-Live"
python .workbuddy/dt_rows.py .workbuddy/cloud_extract/DT_NPC_Cloud.json

# 运行时验证（模组读回）
grep -a "YF29Flight" "F:/SteamLibrary/steamapps/common/ACE COMBAT 8/Game/Binaries/Win64/ue4ss/UE4SS.log"
```

自查清单：

- [ ] `DT_NPC_Cloud.NCID_00.InCloudMovementDegradePercent == 66.0`
- [ ] `DT_Difficulty` 6 行，`bFlightAssistOnForNewGame` 仅 Casual/Easy 为 true
- [ ] `DT_NPC_Difficulty` 5 行，`PitchSpeedCoefficient` 0.8→1.2 线性
- [ ] `AceFlightEngineNpcParameterDataTable` 仅 9 字段；42 张表 × 5 行
- [ ] `LiveFlightSystemSaveData` 的 3 个飞行选项（ControlType/HighGTurnType/bIsFlightAssistOn）
- [ ] `LivePlayerPlane` 的 6 个输入属性 + 4 个反转/单键 + `bEnable*Input`

---

## 附录 A：证据索引（本文档引用）

| 编号 | 内容 | 位置 |
|---|---|---|
| E2-01 | 玩家 134 字段结构、偏移、枚举 | `docs/AC8_伪空气动力学与气动设计逆向.md` §2；`.workbuddy/afep_layout.json` |
| E2-02 | AI 9 字段表结构 | usmap `AceFlightEngineNpcParameterDataTable` |
| E2-03 | 42 张 AI 表 × 5 行数值 | `.workbuddy/ac8_json/DT_FlightEngineNpcParameter_*.json` |
| E2-04 | 35 张僚机表数值唯一 | `.workbuddy/ac8_json/DT_WingmanFlightEngineNpcParameter_*.json` |
| E2-05 | 输入属性反射清单 | `UE4SS.log` `[YF29Flight] LivePlayerPlane inputProps=[...]` |
| E2-06 | 操作设置结构 | usmap `LiveFlightSystemSaveData`、`EOptionsControlTypes`、`EOptionsHighGTurnTypes` |
| E2-07 | `bIsPitchAxisReversed` 等 4 个开关 | usmap `LivePlayerPlane` #81–84 |
| E2-08 | 难度表 6 行 | `.workbuddy/ac8_json/DT_Difficulty.json` |
| E2-09 | NPC 难度表 5 行 | `.workbuddy/cloud_extract/DT_NPC_Difficulty.json` |
| E2-10 | 云数据表 NCID_00（66%） | `.workbuddy/cloud_extract/DT_NPC_Cloud.json` |
| E2-11 | 云字段 23 个（LivePlayerPlane #35–57） | usmap `LivePlayerPlane` |
| E2-12 | 气流体积 15 + 描述 18 + 玩家气流 23 字段 | usmap `LiveAirCurrentVolume` / `LiveAirCurrentVolumeDesc` / `LivePlayerAirCurrent` |
| E2-13 | 湍流 7 字段、风 4 + 6 字段 | usmap `LiveTurbulencePlug` / `LiveWorldWind` / `LiveCharacterWindManager` |
| E2-14 | 云/气流/湍流特效资产 | `raw_extracts/verify_usmap/pakchunk*_manifest.json`（BP_CamShake_*、CUR_Vibration*） |
| E2-15 | 云内锁定/追踪衰减名称 | usmap 名称表：`LockonRangeReductionInCloud`、`HomingReductionInCloud`、`LostTargetInCloud*`、`PA_Lockon*` |
| E2-16 | 高 G 转向性能字段名 | usmap 名称表：`PA_HighGDriftPitchRate/RollRate/YawRate/StartInputTime`、`PA_HighGSpeedDecMax/DecR/SpeedStartDec` |
| E2-17 | 碰撞长度字段 | usmap `LivePlayerPlane` #150–151；`UE4SS.log` `collProps=[...]` |
| E2-18 | 运行时读回与单位（m/s、1/3.6） | `YF29FlightControl.lua` L518、L1662；`UE4SS.log` |

## 附录 B：PSM 机型清单（Lv00）

| 机型 | InTime | MinSpd | EndSpd | P | Y | R | P_PSM | Y_PSM | R_PSM | SpdDec | PSMEnd | PSM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `PP0006_f35c` | 0.3 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Cobra |
| `PP0009_su34` | 0.4 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 500.0 | Cobra |
| `PP0020_m29a` | 0.3 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 500.0 | Cobra |
| `PP0024_f18f` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Cobra |
| `PP0030_su33` | 0.4 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Cobra |
| `PP0032_f18e` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Cobra |
| `PP0038_adfx02_L001` | 0.3 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Cobra |
| `PP0005_f22a` | 0.2 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Kulbit |
| `PP0016_x40a` | 0.3 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Kulbit |
| `PP0018_fa36` | 0.2 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Kulbit |
| `PP0019_ea36` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Kulbit |
| `PP0021_su57` | 0.2 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Kulbit |
| `PP0026_su47` | 0.4 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Kulbit |
| `PP0028_su35` | 0.4 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Kulbit |
| `PP0037_su30sm_L001` | 0.2 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 1.9 | 5.0 | 150.0 | 500.0 | Kulbit |
| `IP2041_av8b` | 0.5 | 100.0 | 100.0 | 1.3 | 1.5 | 5.0 | 1.5 | 1.7 | 1.0 | 150.0 | 0 | None |
| `PP0001_a10c` | 0.5 | 100.0 | 100.0 | 1.3 | 1.5 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0002_f02a` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0003_f04e` | 0.5 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0004_f15c` | 0.3 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0007_f18c` | 0.5 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0008_j39e` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0010_e18g` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0011_typn` | 0.3 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0012_f15j` | 0.3 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0013_a06e` | 0.2 | 100.0 | 150.0 | 0.8 | 1.1 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0013_a06e_ms15` | 0.2 | 100.0 | 150.0 | 0.8 | 1.1 | 5.0 | 1.5 | 1.7 | 1.0 | 150.0 | 0 | None |
| `PP0014_rflm` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0015_su25` | 0.5 | 100.0 | 100.0 | 0.8 | 1.0 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0017_mr2k` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0022_f16c` | 0.3 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0023_f14d` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0025_f15e` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0027_m21b` | 0.4 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0029_m31b` | 0.3 | 100.0 | 150.0 | 0.8 | 1.0 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0031_e06b` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |
| `PP0034_f14a` | 0.4 | 100.0 | 150.0 | 1.1 | 1.3 | 5.0 | 5.0 | 5.0 | 5.0 | 150.0 | 0 | None |

## 附录 C：操作 → 参数速查

| 你想改的东西 | 改哪个字段 | 单位 |
|---|---|---|
| 最高平飞速度 | `SpeedMax` | km/h |
| 极速上限 | `SpeedBreak` | km/h |
| 失速/抖振门槛 | `SpeedStall` / `SpeedBuffet` | km/h |
| 各速度节点角速度 | `SpeedRot0..9` | deg/s（三轴） |
| 慢速机头下坠 | `RotGravR0..9` | deg/s |
| 起转/停转快慢 | `AddRotR` / `DecRotR` | 三轴 |
| 杆量灵敏度 | `InputRotAdd` / `InputRotDec` | 三轴 |
| Standard 滚转率 | `StdArtificialRoll` | deg/s |
| Standard 偏航率 | `YawRateStdNrm` | 归一化 |
| 高 G 漂移 | `Drift*`（21 个） | 见 §2.6 |
| PSM 开关 | `DriftPostStallManeuverability` | 枚举 0/1/2 |
| 加力节奏 | `ThrustMinWait` / `AfterburnerWait` / `ThrustMaxWait` / `ABMax*` | s |
| 云内衰减 | `LivePlayerPlane.InCloudMovementDegradePercent`（全局表 `DT_NPC_Cloud`） | % |
| 失速后操控门限 | `DriftPostStallManeuverSpeedEnd` | km/h |
