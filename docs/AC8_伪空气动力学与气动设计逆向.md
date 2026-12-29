# AC8（Ace Combat 8）"伪空气动力学"与气动设计逆向手册

> 逆向对象：*Ace Combat 8: Wings of Theve*，Steam Build 26581806，UE 5.4.4 `Live` 模块 + `AceFlightEngine` 模块
> 取证方式：纯离线只读静态取证（Zen→Legacy 解包 + usmap 结构重建 + 运行时读回），不对游戏本体做任何在线行为
> 相关工程：`E:/新项目#·1`（YF-29 Durandal 模组仓库，`ue4ss_mods/YF29WeaponSystem/`）
> 文档性质：个人研究存档，不公开发布

---

## 0. 一句话结论

AC8 **没有任何真实空气动力学求解**（无迎角、无升力线、无阻力极曲线、无马赫雷诺数、无气动导数、无 G 载荷计算）。整套"飞行手感"由 **`AceFlightEnginePlayerParameter` 一个 0x3F8 字节的纯数值结构体（134 个字段）** 驱动：速度包线阈值 + 10 节点手写曲线（`SpeedGraph0..9` / `SpeedRot0..9` / `RotGravR0..9` / `DiffNoseVelocityR0..9`）+ 一组角加速度弹簧系数（`AddRotR/DecRotR/InputRotAdd/InputRotDec`）+ 若干"事件触发器"（失速、抖振、高度失速、云内衰减、失速后机动）。

它是一台**参数化的手感合成器**：把真实飞行里"气动如何作用于机体"简化为"在某个速度节点上，机体应该以多少度/秒转动、以多快掉速、以多快下坠"。

---

## 1. 证据基础：我们是怎么拿到这些数据的

### 1.1 工具链（全部只读）

| 步骤 | 工具 | 命令要点 |
|---|---|---|
| 1 | `retoc.exe` | `-a 0x0890BB…0C9 to-legacy "<Paks>" <out> -f "<资产名>" --version UE5_4 --no-shaders` |
| 2 | `UAssetGUI.exe` | `tojson <uasset> <json> VER_UE5_4 "ace 5.4.3-0+UE5-Live"`（需 `LOCALAPPDATA=raw_extracts/tmp_localappdata`） |
| 3 | `.workbuddy/usmap_parse.py` | 自写 usmap(v4) 解析器：zstd 解压后按 `names → enums → schemas` 顺序解析 |
| 4 | `.workbuddy/dt_rows.py` | 把 UAssetAPI 的 `StructPropertyData/ArrayPropertyData/Vector` 递归降维成普通 dict |
| 5 | `.workbuddy/afep_layout.json` | 按 UE 对齐规则由 usmap 属性顺序推算 134 字段偏移 |
| 6 | `ue4ss/UE4SS.log` | 运行时读回日志（模组 `[YF29Flight]` 行） |

产出物：

```
.workbuddy/usmap_parsed.pkl        16162 个 schema、3120 个枚举、72101 个名称
.workbuddy/ac8_json/               121 个资产 JSON（37 张玩家参数表 + 42 张 AI 参数表 + 35 张僚机参数表 + DT_Difficulty + DT_LiveAircraft ×3 + CDT_LiveAircraft + 机体/座舱配置表等）
.workbuddy/cloud_extract/          DT_NPC_Cloud / DT_NPC_Difficulty（环境与难度）
.workbuddy/player_params_clean.json 37 机 × 31 等级参数，向量已展平为 [x,y,z]
.workbuddy/afep_layout.json         134 字段的 索引/偏移/类型
```

### 1.2 结构布局重建的可信度校验

usmap 本身**只给属性顺序与类型，不给偏移**，因此偏移是我们自己推算的，并做了三重交叉验证：

```python
# .workbuddy/afep_layout.json 生成逻辑（节选）
for i, arr, name, ptype in props:        # 按 usmap 的序列化顺序
    off = align_up(off, natural_align(ptype))
    layout.append({"idx": i, "offset": off, "name": name, "type": ptype})
    off += size(ptype) * arr
# 结果：总大小 0x3f8
```

| 校验 | 期望值 | 实测 | 结论 |
|---|---|---|---|
| 结构总大小 | `0x3f8`（模组注释亦记为 0x3f8） | **0x3f8** | 对齐规则与字段尺寸正确 |
| `SpeedBreak` / `SpeedMax` / `SpeedCruise` / `SpeedStall` | `0x00 / 0x04 / 0x08 / 0x1c` | **完全一致** | 头部 8 个 float 连续排布 |
| `SpeedRot1 - SpeedRot0` | `0x18`（= 3 × 8，double 步长） | **0x18 → stride 8** | `SpeedRot*` 为 `FVector`(3×double) |

这三条同时也是模组自己的运行时断言：

```lua
-- ue4ss_mods/YF29WeaponSystem/Scripts/YF29FlightControl.lua
-- L36:  local FE_PARAM_BASE_OFFSET = 0x2c28          (LivePlayerPlane + 0x2c28 = 参数结构体起始)
-- L652-663: 用反射逐个取偏移并断言头部布局没变
local fOffsets = {}
paramStruct:ForEachProperty(function(prop)
    fOffsets[prop:GetFName():ToString()] = prop:GetOffset_Internal()
end)
assert(
    fOffsets.SpeedBreak == 0x00 and fOffsets.SpeedMax == 0x04
        and fOffsets.SpeedCruise == 0x08 and fOffsets.SpeedStall == 0x1c,
    "AceFlightEnginePlayerParameter header offsets changed")
local vecStride = math.tointeger((fOffsets.SpeedRot1 - fOffsets.SpeedRot0) / 3)
assert(vecStride == 8, "Unexpected FVector axis stride: " .. tostring(vecStride))
```

并且反射查找本身就证明该结构在 `LivePlayerPlane` 上的真实存在：

```lua
-- L598-599
local planeCls    = StaticFindObject("/Script/Live.LivePlayerPlane")
local paramStruct = StaticFindObject("/Script/AceFlightEngine.AceFlightEnginePlayerParameter")
```

### 1.3 运行时读回（最硬的证据）

```
[2026-12-27 02:53:18.282] [Lua] [YF29Flight] Captured F-form baseline v3.35
    (SpeedMax=1819.4 m/s [6550 km/h], PSM_End_live=694.4, Rot1=(4.67,1.53,4.20)) -> ...
[2026-12-27 02:54:13.607] [Lua] [YF29Flight] Live 0x2c28 readback (GERWALK (G)):
    SpeedMax=1021.7 m/s [3678 km/h], Min=0.0, Stall=0.0, YawStd=0.76, Rot4=(8.86,5.66,5.68)
[2026-12-27 02:54:48.658] [Lua] [YF29Flight] Live 0x2c28 readback (Battroid (B)):
    SpeedMax=853.7 m/s [3073 km/h], Min=0.0, Stall=0.0, YawStd=1.00, Rot4=(8.67,15.46,5.00)
```

对应的写入实现（`YF29FlightControl.lua` L560-579 / L670-700 / L735-750）：

```lua
local function read_f32(plane, propName)
    return (string.unpack("<f", string.pack("<i4", plane[propName])))  -- 把 int32 位模式当 float32 读
end
local function write_f32(plane, propName, val)
    plane[propName] = string.unpack("<i4", string.pack("<f", val))     -- float32 → int32 位模式写入
end
local function write_f64(plane, loName, hiName, val)                   -- FVector 分量 = 两个 4 字节拼接的 double
    local lo, hi = string.unpack("<i4i4", string.pack("<d", val))
    plane[loName], plane[hiName] = lo, hi
end
-- kind=1 → float32 标量；kind=2 → FVector(3×float64)，按 8 字节步长切 lo/hi 两个属性；kind=4 → uint8 枚举
```

**由此确认的存储事实**：

- 参数结构体起始 = `LivePlayerPlane + 0x2c28`，大小 `0x3f8`。
- 标量字段用 **float32**，向量字段用 **3×float64**（步长 8 字节，故 `SpeedRot0` 起每 0x18 一个）。
- **速度字段在运行时是 m/s（float），在 DataTable 里是 km/h**。证据：读回 `SpeedMax=1819.4 m/s`，日志换算 `[6550 km/h]`；模组换算常数为
  `speedUnit = origF.SpeedCruise / F_DT.SpeedCruise`（L518，`= 1/3.6`）。
- 转速字段在 DataTable 是 **deg/s**（模组自己以 `SpeedRot1={245,85,185}` 这样的 deg/s 数值书写，见 L92），运行时读回 `(4.67,1.53,4.20)`，与 DT 值之比约 0.019～0.023，接近 `π/180 = 0.01745`，即引擎侧为弧度制（模组对三轴又做了独立缩放，故比值不严格等于 π/180）。

---

## 2. 核心数据结构：`AceFlightEnginePlayerParameter`（134 字段 / 0x3F8）

### 2.1 结构定位

| 项目 | 值 | 证据 |
|---|---|---|
| 所属模块 | `AceFlightEngine`（`/Script/AceFlightEngine`） | usmap schema 名 |
| 属性数 | 134（`numprops=134, ser=134`，无父结构） | usmap `AceFlightEnginePlayerParameter` |
| 大小 | `0x3f8`（1016 B） | 布局推算 = 模组注释 = 反射写入实跑通过 |
| 运行时挂载点 | `LivePlayerPlane + 0x2c28` | `YF29FlightControl.lua` L36、L606 |
| 数据来源 | `DT_PlayerParameter_*` → `LivePlayerParameterDataTable.LevelParameter[31]` → `LivePlayerLevelParameter.FlightEnginePlayerParameter` | usmap + DT JSON |
| 写入时机 | 每帧由 C++ 飞控（`AceFlightEngine`）读取；模组在属性变化时按需写入 | 读回日志 |

### 2.2 134 字段全表（含偏移与语义）

> 说明：偏移由 usmap 顺序推算，"语义"列为逆向推断；标注方式见第 6 节"可信度分级"。

#### A 速度包线 / 巡航纠偏（索引 0–9，偏移 `0x000`–`0x024`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 0 | `0x000` | `SpeedBreak` | Float | 极速上限（超过 SpeedMax 后的硬顶，DT 单位 km/h） |
| 1 | `0x004` | `SpeedMax` | Float | 平飞最大速度（无加力） |
| 2 | `0x008` | `SpeedCruise` | Float | 巡航目标速度（AI/自动驾驶与速度保持基准） |
| 3 | `0x00c` | `SpeedCruiseCorrectMin` | Float | 巡航纠偏的最小速度门限 |
| 4 | `0x010` | `AltitudeCruiseCorrectMax` | Float | 巡航速度纠偏生效的最大高度（m） |
| 5 | `0x014` | `AltitudeCruiseCorrectMin` | Float | 巡航速度纠偏生效的最小高度（m） |
| 6 | `0x018` | `SpeedBuffet` | Float | 抖振起始速度：低于此值机体开始抖动 |
| 7 | `0x01c` | `SpeedStall` | Float | 失速速度：低于此值进入失速（无升力维持） |
| 8 | `0x020` | `SpeedMin` | Float | 允许的最低速度（速度下界） |
| 9 | `0x024` | `CorrectSpeedGear` | Float | 带起落架时的速度修正系数 |

#### B 加减速与推力时序（索引 10–21，偏移 `0x028`–`0x054`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 10 | `0x028` | `AcceleR` | Float | 加速度系数（油门响应/加速率） |
| 11 | `0x02c` | `DeceleR` | Float | 减速度系数 |
| 12 | `0x030` | `DeceleR_LowSpeed` | Float | 低速段减速度系数 |
| 13 | `0x034` | `ThrustMinWait` | Float | 从 0 推到军推的响应延迟（s） |
| 14 | `0x038` | `AfterburnerWait` | Float | 进入加力的延迟（s） |
| 15 | `0x03c` | `ThrustMaxWait` | Float | 到最大推力的时间常数（s） |
| 16 | `0x040` | `PowerAfterBurnerR` | Float | 加力推力倍率 |
| 17 | `0x044` | `MaxSpeedAfterBurnerR` | Float | 加力速度上限相对 SpeedMax 的倍率 |
| 18 | `0x048` | `ABMaxDurationMax` | Float | 加力最长连续使用时间（s） |
| 19 | `0x04c` | `ABMaxCoolTime` | Float | 加力过热后的冷却时间（s） |
| 20 | `0x050` | `ABMaxAutoActivationTime` | Float | 加力自动激活/恢复的时间阈值（s） |
| 21 | `0x054` | `ABMaxProhibitionTime` | Float | 加力过热后的禁用时间（s） |

#### C 过速·低速阻尼与抖振（Buffet）（索引 22–30，偏移 `0x058`–`0x078`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 22 | `0x058` | `SpeedUpperR` | Float | 高于 SpeedMax 区间的速度衰减率 |
| 23 | `0x05c` | `SpeedDownerR` | Float | 低于巡航时的速度回拉率（负值=减速） |
| 24 | `0x060` | `SpeedRollDownerR` | Float | 滚转/高 G 动作时的掉速率 |
| 25 | `0x064` | `BuffetRecoverySpeedRate` | Float | 离开抖振区后的恢复速率倍率 |
| 26 | `0x068` | `BuffetRotX` | Float | 抖振俯仰角振幅 |
| 27 | `0x06c` | `BuffetRotY` | Float | 抖振偏航/滚转振幅 |
| 28 | `0x070` | `BuffetRotXFreq` | Float | 抖振 X 轴频率 |
| 29 | `0x074` | `BuffetRotYFreq` | Float | 抖振 Y 轴频率 |
| 30 | `0x078` | `BuffetOffset` | Float | 抖振偏移量（叠加在姿态上的固定偏置） |

#### D 高度失速（稀薄空气）（索引 31–32，偏移 `0x07c`–`0x080`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 31 | `0x07c` | `AltStallStart` | Float | 高度失速起始高度（m）：开始出现稀薄空气衰减 |
| 32 | `0x080` | `AltStall` | Float | 高度失速完全生效高度（m） |

#### E 地面 / 起降伪气动（索引 33–44，偏移 `0x084`–`0x0b0`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 33 | `0x084` | `GndSpeedTakeoff` | Float | 起飞判定地速（km/h） |
| 34 | `0x088` | `GndSpeedLanding` | Float | 着陆判定地速（km/h） |
| 35 | `0x08c` | `GndDrag0` | Float | 地面滑行阻力系数 0（分段，第一段） |
| 36 | `0x090` | `GndDrag1` | Float | 地面滑行阻力系数 1 |
| 37 | `0x094` | `GndDrag2` | Float | 地面滑行阻力系数 2 |
| 38 | `0x098` | `GndDrag3` | Float | 地面滑行阻力系数 3 |
| 39 | `0x09c` | `LandingAOALimitDeg` | Float | 着陆允许的最大攻角（deg） |
| 40 | `0x0a0` | `LandingAOADeg` | Float | 着陆接地时的目标攻角（deg） |
| 41 | `0x0a4` | `TakeoffAOADeg` | Float | 起飞抬头目标攻角（deg） |
| 42 | `0x0a8` | `ForceCatapultTakeoff` | Float | 弹射起飞推力（cm/s² 或等效冲量单位） |
| 43 | `0x0ac` | `TimeToLaunchCatapultTakeoff` | Float | 弹射起飞持续时长（s） |
| 44 | `0x0b0` | `RotStallR` | Float | 失速时俯仰失控速率（deg/s） |

#### F 角加速度、输入增益与 Standard 模式常数（索引 45–51，偏移 `0x0b4`–`0x11c`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 45 | `0x0b4` | `PitchUpDownR` | Float | 俯仰上下不对称系数（抬头 vs 低头响应比） |
| 46 | `0x0b8` | `AddRotR` | FVector | 角加速度：开始旋转的加速（Pitch/Yaw/Roll 三轴） |
| 47 | `0x0d0` | `DecRotR` | FVector | 角减速度：停止旋转的阻尼（三轴） |
| 48 | `0x0e8` | `InputRotAdd` | FVector | 输入引起的角加速度增益（三轴） |
| 49 | `0x100` | `InputRotDec` | FVector | 松杆后的角减速度增益（三轴） |
| 50 | `0x118` | `YawRateStdNrm` | Float | Standard 模式下的偏航率归一化系数 |
| 51 | `0x11c` | `StdArtificialRoll` | Float | Standard 模式下的固定滚转率（deg/s，非物理的"人造滚转"） |

#### G 姿态限幅与起落架弹跳（索引 52–63，偏移 `0x120`–`0x14c`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 52 | `0x120` | `PitchLimitPre` | Float | 俯仰限位预警角 |
| 53 | `0x124` | `PitchLimitMax` | Float | 俯仰硬限位角 |
| 54 | `0x128` | `RollLimitPre` | Float | 滚转限位预警角 |
| 55 | `0x12c` | `RollLimitMax` | Float | 滚转硬限位角 |
| 56 | `0x130` | `PitchLimitPreGear` | Float | 带起落架俯仰预警角 |
| 57 | `0x134` | `PitchLimitMaxGear` | Float | 带起落架俯仰硬限位 |
| 58 | `0x138` | `RollLimitPreGear` | Float | 带起落架滚转预警角 |
| 59 | `0x13c` | `RollLimitMaxGear` | Float | 带起落架滚转硬限位 |
| 60 | `0x140` | `PitchBounceGear_Standard` | Float | Standard 模式带架接地俯仰弹跳（deg） |
| 61 | `0x144` | `RollBounceGear_Standard` | Float | Standard 模式带架接地滚转弹跳（deg） |
| 62 | `0x148` | `PitchBounceGear_Expert` | Float | Expert 模式带架接地俯仰弹跳（deg） |
| 63 | `0x14c` | `RollBounceGear_Expert` | Float | Expert 模式带架接地滚转弹跳（deg） |

#### H 速度-机动 10 节点曲线表（索引 64–103，偏移 `0x150`–`0x368`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 64 | `0x150` | `SpeedGraph0` | Float | 速度节点 0（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 65 | `0x154` | `SpeedGraph1` | Float | 速度节点 1（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 66 | `0x158` | `SpeedGraph2` | Float | 速度节点 2（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 67 | `0x15c` | `SpeedGraph3` | Float | 速度节点 3（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 68 | `0x160` | `SpeedGraph4` | Float | 速度节点 4（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 69 | `0x164` | `SpeedGraph5` | Float | 速度节点 5（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 70 | `0x168` | `SpeedGraph6` | Float | 速度节点 6（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 71 | `0x16c` | `SpeedGraph7` | Float | 速度节点 7（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 72 | `0x170` | `SpeedGraph8` | Float | 速度节点 8（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 73 | `0x174` | `SpeedGraph9` | Float | 速度节点 9（km/h）；0 节点=0，1/2 节点≈失速/抖振速度，3 节点=巡航，8 节点≈最大速度，9 节点=极速 |
| 74 | `0x178` | `DiffNoseVelocityR0` | Float | 节点 0 的机头指向与速度矢量允许差（deg） |
| 75 | `0x17c` | `DiffNoseVelocityR1` | Float | 节点 1 的机头指向与速度矢量允许差（deg） |
| 76 | `0x180` | `DiffNoseVelocityR2` | Float | 节点 2 的机头指向与速度矢量允许差（deg） |
| 77 | `0x184` | `DiffNoseVelocityR3` | Float | 节点 3 的机头指向与速度矢量允许差（deg） |
| 78 | `0x188` | `DiffNoseVelocityR4` | Float | 节点 4 的机头指向与速度矢量允许差（deg） |
| 79 | `0x18c` | `DiffNoseVelocityR5` | Float | 节点 5 的机头指向与速度矢量允许差（deg） |
| 80 | `0x190` | `DiffNoseVelocityR6` | Float | 节点 6 的机头指向与速度矢量允许差（deg） |
| 81 | `0x194` | `DiffNoseVelocityR7` | Float | 节点 7 的机头指向与速度矢量允许差（deg） |
| 82 | `0x198` | `DiffNoseVelocityR8` | Float | 节点 8 的机头指向与速度矢量允许差（deg） |
| 83 | `0x19c` | `DiffNoseVelocityR9` | Float | 节点 9 的机头指向与速度矢量允许差（deg） |
| 84 | `0x1a0` | `SpeedRot0` | FVector | 节点 0 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 85 | `0x1b8` | `SpeedRot1` | FVector | 节点 1 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 86 | `0x1d0` | `SpeedRot2` | FVector | 节点 2 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 87 | `0x1e8` | `SpeedRot3` | FVector | 节点 3 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 88 | `0x200` | `SpeedRot4` | FVector | 节点 4 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 89 | `0x218` | `SpeedRot5` | FVector | 节点 5 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 90 | `0x230` | `SpeedRot6` | FVector | 节点 6 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 91 | `0x248` | `SpeedRot7` | FVector | 节点 7 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 92 | `0x260` | `SpeedRot8` | FVector | 节点 8 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 93 | `0x278` | `SpeedRot9` | FVector | 节点 9 的目标角速度 (Pitch, Yaw, Roll)，deg/s |
| 94 | `0x290` | `RotGravR0` | FVector | 节点 0 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 95 | `0x2a8` | `RotGravR1` | FVector | 节点 1 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 96 | `0x2c0` | `RotGravR2` | FVector | 节点 2 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 97 | `0x2d8` | `RotGravR3` | FVector | 节点 3 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 98 | `0x2f0` | `RotGravR4` | FVector | 节点 4 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 99 | `0x308` | `RotGravR5` | FVector | 节点 5 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 100 | `0x320` | `RotGravR6` | FVector | 节点 6 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 101 | `0x338` | `RotGravR7` | FVector | 节点 7 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 102 | `0x350` | `RotGravR8` | FVector | 节点 8 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |
| 103 | `0x368` | `RotGravR9` | FVector | 节点 9 的重力下坠角速度 (Pitch, Yaw, Roll)，deg/s |

#### I 高 G 转向（Drift）与 PSM（索引 104–124，偏移 `0x380`–`0x3d0`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 104 | `0x380` | `DriftStartInputTime` | Float | 进入高 G 转向所需的持续输入时间（s） |
| 105 | `0x384` | `DriftSpeedMinStart` | Float | 高 G 转向的最低进入速度 |
| 106 | `0x388` | `DriftSpeedEnd` | Float | 高 G 转向的退出速度门限 |
| 107 | `0x38c` | `DriftStopDiffRadian` | Float | 退出高 G 转向所需的姿态角差（rad） |
| 108 | `0x390` | `DriftIsEndReleaseThrottle` | Bool | 松油门是否直接结束高 G 转向 |
| 109 | `0x394` | `DriftAddRadStartingPitch` | Float | 进入高 G 转向时附加的起始俯仰角（rad） |
| 110 | `0x398` | `DriftAddPitchR` | Float | 高 G 转向期间的附加俯仰率 |
| 111 | `0x39c` | `DriftPitchRate` | Float | 高 G 转向：俯仰率系数 |
| 112 | `0x3a0` | `DriftYawRate` | Float | 高 G 转向：偏航率系数 |
| 113 | `0x3a4` | `DriftRollRate` | Float | 高 G 转向：滚转率系数 |
| 114 | `0x3a8` | `DriftPitchRate_PSM` | Float | PSM（失速后机动）俯仰率系数 |
| 115 | `0x3ac` | `DriftYawRate_PSM` | Float | PSM 偏航率系数 |
| 116 | `0x3b0` | `DriftRollRate_PSM` | Float | PSM 滚转率系数 |
| 117 | `0x3b4` | `DriftRadLimit` | Float | 高 G 转向允许的最大角度偏差（rad） |
| 118 | `0x3b8` | `DriftRadDecR` | Float | 高 G 转向退出时角度回正速率 |
| 119 | `0x3bc` | `DriftSpeedStartDec` | Float | 高 G 转向开始掉速的触发速度 |
| 120 | `0x3c0` | `DriftSpeedDecR` | Float | 高 G 转向掉速率（主） |
| 121 | `0x3c4` | `DriftSpeedDecR_LowSpeed` | Float | 低速段高 G 转向掉速率 |
| 122 | `0x3c8` | `DriftSpeedDecMax` | Float | 高 G 转向掉速上限（速度不得低于此值） |
| 123 | `0x3cc` | `DriftPostStallManeuverability` | Enum(Byte) | 该机是否具备失速后机动：None=0 / Cobra=1 / Kulbit=2 |
| 124 | `0x3d0` | `DriftPostStallManeuverSpeedEnd` | Float | PSM 结束速度门限 |

#### J 受击弹簧-阻尼（Stagger）（索引 125–133，偏移 `0x3d4`–`0x3f4`）

| # | 偏移 | 字段 | 类型 | 语义 |
|---|---|---|---|---|
| 125 | `0x3d4` | `StaggerSpringConstRotX` | Float | 受击姿态抖动：X 轴弹簧刚度 |
| 126 | `0x3d8` | `StaggerSpringConstRotZ` | Float | 受击姿态抖动：Z 轴弹簧刚度 |
| 127 | `0x3dc` | `StaggerDamperConstRotX` | Float | 受击姿态抖动：X 轴阻尼 |
| 128 | `0x3e0` | `StaggerDamperConstRotZ` | Float | 受击姿态抖动：Z 轴阻尼 |
| 129 | `0x3e4` | `StaggerTimeMax` | Float | 受击抖动最长持续时间（s） |
| 130 | `0x3e8` | `StaggerImpactRotXMax` | Float | 受击最大俯仰冲击角 |
| 131 | `0x3ec` | `StaggerImpactRotZMax` | Float | 受击最大偏航/滚转冲击角 |
| 132 | `0x3f0` | `StaggerImpactDamageMax` | Float | 受击冲击角对应的伤害上限 |
| 133 | `0x3f4` | `StaggerImpactDamageMin` | Float | 受击冲击角对应的伤害下限 |

### 2.3 字段来源：37 张玩家参数表 × 31 个等级

- `LivePlayerParameterDataTable`（usmap）：`SpWeaponID1..4`、`bEnablePattern5..10`、`LevelParameter: Array<LivePlayerLevelParameter>`。
- `LivePlayerLevelParameter`（usmap）：`FlightEnginePlayerParameter`、`MaxHealth`、`StealthLevel`、`StealthSensorLevel`、`GunLoadCount`、`MainWeaponLoadCount`、`SPWeaponInfo1..4`、`FlareLoadCount`、`GraphAirToAir/AirToGround/Speed/Mobility/Stability/Defense`。
- 实测：每个 `DT_PlayerParameter_*` 都含 **31** 个等级行（`all_levels` 长度 = 31），全部展开后 37 机 × 150 字段 = 5550 个数值，落在 `.workbuddy/player_params_clean.json`。

---

## 3. "伪气动"模型逐模块拆解

### 3.1 速度包线：不是推力-阻力平衡，而是分段阈值

机体速度被 6 个量划成区间（`LivePlayerLevelParameter` → AFEP）：

| 字段 | Su-47 值 (km/h) | 语义 |
|---|---|---|
| `SpeedMin` | 150 | 速度下界 |
| `SpeedStall` | 170 | **失速速度**：低于此值进入失速 |
| `SpeedBuffet` | 240 | **抖振速度**：低于此值机体开始抖动 |
| `SpeedCruise` | 600 | 巡航基准速度（37 机全部为 600） |
| `SpeedMax` | 2650 | 平飞最大速度 |
| `SpeedBreak` | 2950 | 极速硬顶（`SpeedMax` 以上进入高阻/衰减区） |

区间行为由以下系数决定，而不是任何气动公式：

| 字段 | Su-47 | 作用区间 |
|---|---|---|
| `SpeedUpperR` | 0.5 | `> SpeedMax` 时的额外速度阻力 |
| `SpeedDownerR` | −0.4 | 巡航附近的回拉（负号即减速） |
| `SpeedRollDownerR` | 5.0 | 滚转/大机动时的掉速 |
| `AcceleR` | 2.5 | 加速倍率（推力响应） |
| `DeceleR` / `DeceleR_LowSpeed` | 3.45 / 3.45 | 减速倍率 / 低速段减速倍率 |

**结论**：所谓"推到极速要多久""做机动掉多少速度"，全部由这几个**无量纲倍率**直接乘出来，没有推力曲线与阻力极曲线（DT 中不存在任何推力 N、阻力 Cd、翼面积、推重比字段；134 字段里也没有）。

### 3.2 十节点手写曲线：整套模型的真正核心

四组 10 节点数组（索引 0–9）构成一张**按速度查表**的手感表：

| 数组 | 类型 | 单位 | 含义 |
|---|---|---|---|
| `SpeedGraph0..9` | Float | km/h | 节点对应的速度（横轴） |
| `DiffNoseVelocityR0..9` | Float | deg | 节点处机头指向与速度矢量之差（允许的"侧滑/离轴"容差） |
| `SpeedRot0..9` | FVector | deg/s | 节点处的目标角速度 (Pitch, Yaw, Roll) |
| `RotGravR0..9` | FVector | deg/s | 节点处的**重力下坠角速度** (Pitch, Yaw, Roll) |

节点语义（对 37 机做一致性统计）：

| 节点 | 对照包线字段 | 一致机型数 / 37 | 不一致机型（节点值 vs 包线值） |
|---|---|---|---|
| `SpeedGraph0` | `0（常量）` | 37 | 无 |
| `SpeedGraph1` | `SpeedStall` | 25 | av8b(220 vs 140); f22a(190 vs 200); su34(170 vs 180); su25(140 vs 160); x40a(170 vs 200); mr2k(190 vs 200); fa36(190 vs 230); ea36(170 vs 200); m29a(190 vs 200); f16c(190 vs 200); f18f(170 vs 190); su33(160 vs 170) |
| `SpeedGraph2` | `SpeedBuffet` | 30 | av8b(280 vs 180); ms15(240 vs 200); su25(180 vs 200); x40a(240 vs 250); fa36(250 vs 280); ea36(240 vs 250); f18f(240 vs 250) |
| `SpeedGraph3` | `SpeedCruise` | 37 | 无 |
| `SpeedGraph8` | `SpeedMax` | 30 | av8b(2850 vs 1890); typn(2800 vs 2750); ms15(2300 vs 1050); rflm(2800 vs 2750); x40a(2400 vs 2850); fa36(2800 vs 2850); m31b(2600 vs 2900) |
| `SpeedGraph9` | `SpeedBreak` | 31 | av8b(3150 vs 2190); typn(3100 vs 3050); ms15(2600 vs 1350); rflm(3100 vs 3050); fa36(3100 vs 3150); m31b(2900 vs 3200) |

- `SpeedGraph3 == SpeedCruise (600)` 与 `SpeedGraph0 == 0`：**37/37 完全一致** → 证明节点 0 是零速、节点 3 是巡航。
- `SpeedGraph1 ≈ SpeedStall`（25/37）、`SpeedGraph2 ≈ SpeedBuffet`（30/37）：主群一致。
- `SpeedGraph8 ≈ SpeedMax`（30/37）、`SpeedGraph9 == SpeedBreak`（31/37）：主群一致。
- **异常机型是手写的**：`av8b`(1890 km/h 的机身却配了 2850/3150 的曲线节点)、`x40a`(2400/3150)、`m31b`(2600/2900)、`a06e_ms15`(1050 km/h 却配 2300/2600)、`typn`/`rflm`/`fa36`(差 50)。说明：**曲线与包线是两张独立的表**，开发者对不同机型分别手工填数，甚至可以完全脱钩。

以 Su-47 为例（完整数值）：

| 节点 i | SpeedGraph_i | DiffNoseVelocityR_i | SpeedRot_i (P/Y/R) | RotGravR_i (P/Y/R) |
|---|---|---|---|---|
| **PP0026_su47** | | | | |
| 0 | 0 | 8 | (0, 0, 0) | (0, 0, 0) |
| 1 | 170 | 8 | (157.3, 50.4, 121) | (35, 5, 0) |
| 2 | 240 | 8 | (214.3, 100.8, 141.4) | (30, 4, 0) |
| 3 | 600 | 8 | (259.9, 126, 161.8) | (20, 2, 0) |
| 4 | 1000 | 8 | (237.1, 132.3, 148.2) | (20, 2, 0) |
| 5 | 1400 | 8 | (271.3, 132.3, 155) | (20, 2, 0) |
| 6 | 1700 | 8 | (180.1, 126, 137.4) | (20, 2, 0) |
| 7 | 2100 | 6 | (134.5, 100.8, 118.3) | (20, 2, 0) |
| 8 | 2650 | 6 | (111.7, 69.3, 100.6) | (20, 2, 0) |
| 9 | 2950 | 6 | (66.1, 56.7, 66.6) | (15, 1, 0) |
| **PP0001_a10c** | | | | |
| 0 | 0 | 5 | (0, 0, 0) | (0, 0, 0) |
| 1 | 140 | 5 | (120, 63.8, 58) | (35, 5, 0) |
| 2 | 180 | 5 | (170, 92.8, 116) | (30, 4, 0) |
| 3 | 600 | 5 | (204, 116, 139.2) | (20, 2, 0) |
| 4 | 800 | 5 | (204, 116, 116) | (20, 2, 0) |
| 5 | 1000 | 5 | (200, 116, 110.2) | (20, 2, 0) |
| 6 | 1200 | 4 | (120, 75.4, 69.6) | (20, 2, 0) |
| 7 | 1400 | 4 | (90, 46.4, 52.2) | (20, 2, 0) |
| 8 | 1890 | 4 | (70, 34.8, 34.8) | (20, 2, 0) |
| 9 | 2190 | 4 | (40, 23.2, 23.2) | (15, 1, 0) |
| **PP0016_x40a** | | | | |
| 0 | 0 | 10 | (0, 0, 0) | (0, 0, 0) |
| 1 | 170 | 10 | (122.5, 59.2, 124.3) | (35, 5, 0) |
| 2 | 240 | 10 | (205, 118.4, 146.5) | (30, 4, 0) |
| 3 | 600 | 10 | (247.5, 148, 171.7) | (20, 2, 0) |
| 4 | 1000 | 10 | (260, 155.4, 165.8) | (20, 2, 0) |
| 5 | 1400 | 10 | (280, 155.4, 153.9) | (20, 2, 0) |
| 6 | 1700 | 10 | (255, 148, 153.9) | (20, 2, 0) |
| 7 | 2100 | 8 | (235, 118.4, 135.4) | (20, 2, 0) |
| 8 | 2400 | 9 | (185, 81.4, 146.5) | (20, 2, 0) |
| 9 | 3150 | 9 | (122.5, 66.6, 153.9) | (15, 1, 0) |

读法（以 Su-47 为例）：

- 170 km/h 节点：俯仰 157.3°/s、偏航 50.4°/s、滚转 121°/s；同时重力下坠 **35°/s** 俯仰 + 5°/s 偏航（低速机头猛往下掉）。
- 600 km/h 节点：俯仰 259.9°/s、偏航 126°/s、滚转 161.8°/s；重力下坠降到 20/2。
- 1400 km/h 节点：俯仰 271.3°/s（峰值）→ 高速段持续衰减，2950 km/h 节点只剩 66.1/56.7/66.6。
- 重力下坠在高速度节点收敛为 **15/1/0**：即"高速时几乎不需要重力补偿"。

**这就是 AC8 的"气动设计"本体**：一条手工调出来的"速度-角速度"曲线 + 一条"速度-重力下坠"曲线。

### 3.3 为什么说它不是真实气动

对照真实六自由度气动模型应具备的输入，134 字段里**全部缺席**：

| 真实气动要素 | AC8 是否有 | 替代物 |
|---|---|---|
| 迎角 α / 侧滑角 β | ✗ 无字段 | `DiffNoseVelocityR0..9`（机头与速度矢量允许差的常数表） |
| 升力系数 Cl(α)、升力面/翼载 | ✗ | `RotGravR0..9`（重力下坠角速度表） |
| 阻力极曲线 Cd(Cl)、马赫数 | ✗ | `SpeedUpperR` / `SpeedDownerR` / `SpeedRollDownerR` |
| 推力曲线、推重比 | ✗ | `AcceleR` / `DeceleR` / `PowerAfterBurnerR` / `MaxSpeedAfterBurnerR` |
| 转动惯量、舵面效能 | ✗ | `AddRotR` / `DecRotR` / `InputRotAdd` / `InputRotDec` |
| 失速的气动成因 | ✗ | `SpeedStall` 阈值 + `RotStallR` 失控率 + 抖振正弦 |
| 过载 G 计算 | ✗ 无 G 字段 | 只在 HUD/特效侧有黑视与镜头（见第二份文档） |
| 风洞/CFD 数据 | ✗ | 全部是美术/策划手填的 10 节点表 |

### 3.4 失速 = 阈值事件，不是气动现象

失速在这套模型里是**三个独立触发源**拼出来的：

1. **速度失速**：`SpeedStall`（Su-47 = 170 km/h）触发，失控强度由 `RotStallR`（Su-47 = 5.0）给出，抖动由 `SpeedBuffet`（240）+ `BuffetRotX=0.1`、`BuffetRotY=0.2`、`BuffetRotXFreq=0.003`、`BuffetRotYFreq=0.004`、`BuffetOffset=0.4`、`BuffetRecoverySpeedRate=1.0` 组成（频率极小 → 慢周期摇晃）。
2. **高度失速**：`AltStallStart=11000`、`AltStall=12000`（米）。37 机中只有 `x40a` 是 12000/13000。这是"高空空气稀薄"的**唯一**体现方式：到 11000 m 开始衰减，12000 m 完全生效。
3. **云内失速**：`LivePlayerPlane.InCloudStallSpeed` / `InCloudBuffetSpeed`（不在参数结构体里，是 `LivePlayerPlane` 上的 188 个属性之一），即进入云层后把失速门槛重设。

配套字段：`PitchUpDownR=0.7`（抬头/低头不对称）、`LS_StallTime`（`LivePlayerPlane` 属性）。

### 3.5 重力 = `RotGravR` 曲线，不是物理重力

真实的"慢速时机头下坠"来自重力投影到机体轴；AC8 直接把它做成 `RotGravR0..9` 三轴角速度表：

- Su-47：节点 1 → `(35, 5, 0)`，节点 2 → `(30, 4, 0)`，节点 3–8 → `(20, 2, 0)`，节点 9 → `(15, 1, 0)`。
- **37 机只有两档取值**（逐值二分，无过渡）：24 机用 `(35, 5)` / `(20, 2)` 这一档，13 机整体**减半**为 `(17.5, 3.75)` / `(10, 1.5)`——后者是 `f15c, f22a, typn, f15j, fa36, m29a, su57, f16c, f14d, m21b, m31b, f14a, su30sm`。档位与气动无关，纯粹是"手感轻/重"的二值配置。

### 3.6 角加速度：弹簧-阻尼式的转动模型

| 字段 | Su-47 值 | 方向 | 含义 |
|---|---|---|---|
| `AddRotR` | (2.0, 2.5, 2.5) | 加速 | 开始旋转时的角加速度 (P, Y, R) |
| `DecRotR` | (2.6, 2.6, 2.6) | 减速 | 停止旋转时的角阻尼 |
| `InputRotAdd` | (2.2, 2.7, 2.0) | 加速 | 输入驱动角加速度增益 |
| `InputRotDec` | (1.5, 1.1, 1.25) | 减速 | 松杆后的角减速度增益 |

数值语义与游戏手感一一对应：三轴增益大小排序 `偏航 > 俯仰 > 滚转` 出现于 `AddRotR`/`InputRotAdd`，而滚转的减速更快——这与玩家体感"偏航抬头快、滚转停得稳"一致。**注意：`AddRotR` 与 `SpeedRot` 是两套东西**，前者是"角加速度"，后者是"目标角速度"，两者 Reynolds 组合成实际的角运动（近似一阶惯性环节 + 限幅）。

### 3.7 Standard 模式的"人造滚转"

| 字段 | Su-47 | 说明 |
|---|---|---|
| `StdArtificialRoll` | 43 | Standard 操控下直接把滚转率固定为 43°/s（"人造滚转"） |
| `YawRateStdNrm` | 0.58 | Standard 模式偏航率归一化系数 |
| `PitchBounceGear_Standard` / `RollBounceGear_Standard` | 5 / 5 | 带起落架时 Standard 的接地弹跳限 |
| `PitchBounceGear_Expert` / `RollBounceGear_Expert` | 20 / 20 | 同上，Expert 模式 |

`StdArtificialRoll` 这个名字本身就是"伪气动"的自白：**Standard 模式不是靠力矩滚转，而是给机体套一个固定角速度**，这正是《皇牌空战》系列"新手手感"的技术来源。

### 3.8 高 G 转向（Drift）：用参数表做"伪能量管理"

`Drift*` 共 21 个字段（104–124）构成的高 G 转向子系统：

| 字段 | Su-47 | 语义 |
|---|---|---|
| `DriftStartInputTime` | 0.4 s | 持续拉杆多久才进入高 G 转向（37 机四档：0.2×6、0.3×9、0.4×17、0.5×5） |
| `DriftSpeedMinStart` | 100 | 进入的最低速度（37 机全部 100） |
| `DriftSpeedEnd` | 150 | 退出速度（37 机全部 150） |
| `DriftStopDiffRadian` | 2.5 rad | 姿态变化达到 2.5 rad 即结束（31 机 2.5，6 机 3.0） |
| `DriftAddRadStartingPitch` | 0 | 进入瞬间的附加俯仰角（Lv00 全部 0，留作扩展） |
| `DriftAddPitchR` | 0.016 | 高 G 转向期间的附加俯仰率（37 机全部 0.016） |
| `DriftPitchRate` / `DriftYawRate` / `DriftRollRate` | 0.8 / 1.0 / 5.0 | 转向期间的角速度倍率 |
| `DriftPitchRate_PSM` / `DriftYawRate_PSM` / `DriftRollRate_PSM` | 5.0 / 1.9 / 5.0 | PSM 状态下的倍率（俯仰 5.0 是主倍率的 6 倍） |
| `DriftSpeedDecR` / `DriftSpeedDecR_LowSpeed` | 150 / 150 | 转向掉速率 |
| `DriftSpeedDecMax` | 5000 | 掉速硬底（37 机全部 5000） |
| `DriftRadDecR` / `DriftRadLimit` / `DriftSpeedStartDec` | 5.0 / 360 / 0 | 回正速率 / 角度上限 / 开始掉速触发（37 机全部一致） |
| `DriftIsEndReleaseThrottle` | true | 松油门即结束高 G 转向（37 机全部 true） |
| `DriftPostStallManeuverSpeedEnd` | 500 | PSM 结束速度 |

**高 G 转向里真正被逐机差异化的只有 5 个量**：`DriftStartInputTime`、`DriftStopDiffRadian`、`DriftPitchRate`、`DriftYawRate`、`DriftPitchRate_PSM/YawRate_PSM/RollRate_PSM`；其余都是全局常数（100/150/0.016/5/5.0/360/5000）。这说明高 G 转向是一套**统一状态机 + 少量手感系数**，与机型气动无关。

"高 G 转向"= 一个状态机：输入持续 → 进入 → 按 `Drift*Rate` 放大角速度 + 按 `DriftSpeedDecR` 扣速度 → 达到 `DriftStopDiffRadian` 或速度落到 `DriftSpeedEnd` → 退出。**能量损耗（speed bleed）是查表扣的，不是能量守恒算的。**

### 3.9 PSM（失速后机动）：Cobra / Kulbit 是枚举开关

`DriftPostStallManeuverability` 的类型是 `Enum:EAcePostStallManeuverability`（usmap）：

```
EAcePostStallManeuverability { None: 0, Cobra: 1, Kulbit: 2, MAX: 3 }
```

37 机的分布（`all_levels` 各等级一致，只有 Lv0 检查过，见第 4 节的表）：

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

- `Kulbit`：(2) `f22a, x40a, fa36, ea36, su57, su47, su35, su30sm_L001`
- `Cobra`：(1) `f35c, su34, m29a, f18f, su33, f18e, adfx02_L001`
- `None`：(0) 其余 22 机

配套：`DriftPitchRate_PSM=5.0`、`DriftYawRate_PSM=1.9`、`DriftRollRate_PSM=5.0`、`DriftPostStallManeuverSpeedEnd=500`（**15 台 PSM 机型全部 500，22 台 None 机型全部 0**——该字段与枚举完全联动，可作为"是否支持 PSM"的二次校验）。

运行时状态位（usmap `LivePlayerPlane` #60–63）：

```
PostStallManeuverNeutralLengthTime   Float   (PSM 中杆量归零的"停留判定"时长)
PSMShakeOffEffectiveRange / Angle / Time    (PSM 甩掉追尾导弹的有效距离/角度/时间)
```

以及 `PlayerPlaneDataTable` 里同名的 3 个 `PSMShakeOff*` 字段（#43–45），说明 PSM 不只是姿态动作，还带**主动甩导**规则。

PSM 的状态量在联机同步包里可见（usmap `FlightEngineOnline_HighGTurn`，14 字段）：

```
PostStallManeuverStartMoveDir : Vector
PostStallManeuverInputPrev / MoveDirRate / ActiveRate : Float
PostStallManeuverPitchDeltaTotal / YawDeltaTotal / RollDeltaTotal : Float
PostStallManeuverYawInputTime : Float
TimeFromStart : Float ; CombinedState : Byte
MomentSpeed : Vector ; InputMoment : Vector ; Accele : Float ; EngineBrake : Float
```

说明 PSM 内部是**"输入方向 + 累计三轴角变化 + 时间"**驱动的脚本化动作，而非气动失速后的自然改出。

### 3.10 受击弹簧-阻尼（Stagger）

| 字段 | Su-47 Lv0 / Lv30 | 语义 |
|---|---|---|
| `StaggerSpringConstRotX` / `...RotZ` | 0 / 0 | 抖动弹簧刚度 |
| `StaggerDamperConstRotX` / `...RotZ` | 0 / 0 | 抖动阻尼 |
| `StaggerTimeMax` | 0 / 0 | 抖动最长时间 |
| `StaggerImpactRotXMax` / `...RotZMax` | 0 / 0 | 最大冲击角 |
| `StaggerImpactDamageMax` / `...Min` | 0 / **20 / 5** | 冲击伤害上下限 |

**注意这一组的实际情况**（Lv00 / Lv30 全 37 机统计）：

| 字段 | Lv00 取值集合 | Lv30 取值集合 |
|---|---|---|
| `StaggerSpringConstRotX/Z` | {0} | {0} |
| `StaggerDamperConstRotX/Z` | {0} | {0} |
| `StaggerImpactRotXMax/ZMax` | {0} | {0} |
| `StaggerTimeMax` | {0, 0.1} | {0} |
| `StaggerImpactDamageMax` | {0, 20} | {20} |
| `StaggerImpactDamageMin` | {0, 5} | {5} |

即：**弹簧/阻尼常数在数据表里全部为 0**（真实值只能由 C++ 构造默认值提供），只有"冲击伤害上下限"是逐机/逐级填写的（Lv00 有 11 机为 0，Lv30 全部为 20/5）。Su-47 正好属于"Lv30 才从 0 变 20/5"的那一批 → **这是一条升级解锁项**，不是气流/受击物理。

---

## 4. 37 机横向对比与设计规律

### 4.1 关键字段横向表（Lv00）

| 机型（行名） | Stall | Buffet | Max | Break | AccelR | DecelR | TmaxWait | ABPow | ABMaxX | AltStall | YawStd | ArtRoll | DriftP | DriftDec | PSM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `PP0013_a06e_ms15` | 160 | 200 | 1050 | 1350 | 4.5 | 5.2 | 6 | 1 | 1 | 11000 | 0.7 | 50 | 0.8 | 150 | None |
| `PP0013_a06e` | 160 | 200 | 1770 | 2070 | 6.38 | 5.2 | 6 | 1 | 1 | 11000 | 0.63 | 40 | 0.8 | 150 | None |
| `PP0015_su25` | 160 | 200 | 1830 | 2130 | 6.44 | 5.15 | 6 | 1 | 1 | 11000 | 0.61 | 40 | 0.8 | 150 | None |
| `PP0031_e06b` | 160 | 200 | 1830 | 2130 | 6.44 | 3.35 | 6 | 1 | 1 | 11000 | 0.59 | 35 | 1.1 | 150 | None |
| `IP2041_av8b` | 140 | 180 | 1890 | 2190 | 6 | 5.45 | 6 | 1 | 1 | 11000 | 0.56 | 40 | 1.3 | 150 | None |
| `PP0001_a10c` | 140 | 180 | 1890 | 2190 | 6 | 5.45 | 6 | 1 | 1 | 11000 | 0.56 | 40 | 1.3 | 150 | None |
| `PP0003_f04e` | 180 | 240 | 2450 | 2750 | 2.1 | 3.2 | 6 | 1.3 | 1.2 | 11000 | 0.62 | 40 | 1.1 | 150 | None |
| `PP0027_m21b` | 200 | 250 | 2450 | 2750 | 2.1 | 2.2 | 4 | 1.3 | 1.2 | 11000 | 0.56 | 50 | 0.8 | 150 | None |
| `PP0007_f18c` | 170 | 240 | 2500 | 2800 | 2.2 | 3.3 | 6 | 1.3 | 1.2 | 11000 | 0.58 | 40 | 1.1 | 150 | None |
| `PP0034_f14a` | 200 | 250 | 2500 | 2800 | 2 | 2.5 | 6 | 1.3 | 1 | 11000 | 0.58 | 35 | 1.1 | 150 | None |
| `PP0023_f14d` | 200 | 250 | 2550 | 2850 | 2.25 | 2.35 | 6 | 1.3 | 1.2 | 11000 | 0.56 | 35 | 1.1 | 150 | None |
| `PP0002_f02a` | 170 | 240 | 2600 | 2900 | 2.3 | 5.2 | 6 | 1.3 | 1.2 | 11000 | 0.57 | 40 | 1.1 | 150 | None |
| `PP0020_m29a` | 200 | 250 | 2600 | 2900 | 2.45 | 2.2 | 6 | 1.3 | 1.2 | 11000 | 0.53 | 35 | 0.8 | 150 | Cobra |
| `PP0017_mr2k` | 200 | 260 | 2650 | 2950 | 2.1 | 3.2 | 6 | 1.3 | 1.2 | 11000 | 0.56 | 50 | 1.1 | 150 | None |
| `PP0022_f16c` | 200 | 250 | 2650 | 2950 | 2.35 | 2.45 | 6 | 1.3 | 1.2 | 11000 | 0.58 | 40 | 1.1 | 150 | None |
| `PP0026_su47` | 170 | 240 | 2650 | 2950 | 2.5 | 3.45 | 6 | 1.3 | 1.2 | 11000 | 0.58 | 43 | 0.8 | 150 | Kulbit |
| `PP0030_su33` | 170 | 240 | 2650 | 2950 | 2.35 | 3.45 | 6 | 1.3 | 1.2 | 11000 | 0.55 | 40 | 0.8 | 150 | Cobra |
| `PP0004_f15c` | 190 | 250 | 2700 | 3000 | 2.55 | 2.5 | 6 | 1.3 | 1.2 | 11000 | 0.57 | 45 | 1.1 | 150 | None |
| `PP0009_su34` | 180 | 240 | 2700 | 3000 | 2.2 | 5.7 | 6 | 1.3 | 1.2 | 11000 | 0.56 | 35 | 0.8 | 150 | Cobra |
| `PP0012_f15j` | 190 | 250 | 2700 | 3000 | 2.55 | 2.5 | 6 | 1.3 | 1.2 | 11000 | 0.57 | 45 | 1.1 | 150 | None |
| `PP0024_f18f` | 190 | 250 | 2700 | 3000 | 2.4 | 3.5 | 6 | 1.3 | 1.2 | 11000 | 0.57 | 35 | 1.1 | 150 | Cobra |
| `PP0032_f18e` | 170 | 240 | 2700 | 3000 | 2.4 | 3.5 | 6 | 1.3 | 1.2 | 11000 | 0.57 | 35 | 1.1 | 150 | Cobra |
| `PP0008_j39e` | 190 | 260 | 2750 | 3050 | 2.2 | 3.5 | 6 | 1.3 | 1.2 | 11000 | 0.55 | 45 | 1.1 | 150 | None |
| `PP0010_e18g` | 170 | 240 | 2750 | 3050 | 2.45 | 3.55 | 6 | 1.3 | 1.2 | 11000 | 0.55 | 35 | 1.1 | 150 | None |
| `PP0011_typn` | 220 | 280 | 2750 | 3050 | 2.6 | 2.55 | 6 | 1.3 | 1.2 | 11000 | 0.53 | 45 | 1.1 | 150 | None |
| `PP0014_rflm` | 190 | 260 | 2750 | 3050 | 2.6 | 3.55 | 6 | 1.3 | 1.2 | 11000 | 0.58 | 45 | 1.1 | 150 | None |
| `PP0025_f15e` | 170 | 240 | 2750 | 3050 | 2.45 | 5.55 | 6 | 1.3 | 1.2 | 11000 | 0.54 | 35 | 1.1 | 150 | None |
| `PP0028_su35` | 170 | 240 | 2750 | 3050 | 2.45 | 3.55 | 6 | 1.3 | 1.2 | 11000 | 0.57 | 35 | 0.8 | 150 | Kulbit |
| `PP0005_f22a` | 200 | 250 | 2800 | 3100 | 2.65 | 2.8 | 6 | 1.3 | 1.2 | 11000 | 0.56 | 45 | 1.1 | 150 | Kulbit |
| `PP0006_f35c` | 180 | 240 | 2800 | 3100 | 2.5 | 3.6 | 6 | 1.3 | 1.2 | 11000 | 0.58 | 45 | 1.1 | 150 | Cobra |
| `PP0019_ea36` | 200 | 250 | 2800 | 3100 | 2.5 | 3.4 | 6 | 1.3 | 1.2 | 11000 | 0.58 | 35 | 1.1 | 150 | Kulbit |
| `PP0021_su57` | 190 | 250 | 2800 | 3100 | 2.5 | 2.6 | 6 | 1.3 | 1.2 | 11000 | 0.56 | 35 | 0.8 | 150 | Kulbit |
| `PP0037_su30sm_L001` | 190 | 250 | 2800 | 3100 | 2.65 | 2.8 | 6 | 1.3 | 1 | 11000 | 0.79 | 65 | 0.8 | 150 | Kulbit |
| `PP0038_adfx02_L001` | 170 | 240 | 2800 | 3100 | 2.5 | 2.6 | 6 | 1.3 | 1 | 11000 | 0.59 | 35 | 0.8 | 150 | Cobra |
| `PP0016_x40a` | 200 | 250 | 2850 | 3150 | 2.7 | 3.85 | 6 | 1.3 | 1.2 | 12000 | 0.54 | 30 | 1.1 | 150 | Kulbit |
| `PP0018_fa36` | 230 | 280 | 2850 | 3150 | 2.5 | 2.4 | 6 | 1.3 | 1.2 | 11000 | 0.57 | 35 | 1.1 | 150 | Kulbit |
| `PP0029_m31b` | 200 | 250 | 2900 | 3200 | 2.3 | 2.4 | 6 | 1.3 | 1.2 | 11000 | 0.58 | 40 | 0.8 | 150 | None |

### 4.2 观察到的设计规律（跨 37 机统计）

**A. 全局常数（37/37 完全相同，说明与机型气动无关）**

| 字段 | 值 |
|---|---|
| `SpeedCruise` | 600 km/h |
| `AltitudeCruiseCorrectMax/Min` | 1000 / 500 m |
| `ABMaxDurationMax` / `ABMaxCoolTime` / `ABMaxAutoActivationTime` / `ABMaxProhibitionTime` | 30 / 20 / 3600 / 3 s |
| `BuffetRotX` / `BuffetRotY` / `BuffetOffset` / `BuffetRecoverySpeedRate` | 0.1 / 0.2 / 0.4 / 1.0 |
| `PitchLimitPre` / `PitchLimitMax` / `RollLimitPre` / `RollLimitMax` | 360 / 360 / 360 / 360（空中不限位） |
| `RollLimitMaxGear` | 180 |
| `LandingAOALimitDeg` / `LandingAOADeg` | 10 / 4（仅 `x40a` 的 Limit 为 16） |
| `GndSpeedLanding` | 1000 km/h |
| `Drift*` 中的 100 / 150 / 0.016 / 360 / 5000 / 5.0 | 见 §3.8 |

**B. 少量档位差异（同一套数值发给多个机型）**

| 字段 | 档位分布 |
|---|---|
| `AltStallStart/AltStall` | 11000/12000（36 机）、12000/13000（`x40a`） |
| `RotGravR*` | 全值（24 机）/ 半值（13 机），见 §3.5 |
| `SpeedGraph4` | 1000（34 机）/ 800（`a10c, su25, e06b` 3 机） |
| `DiffNoseVelocityR3` | 5.0（34 机）/ 8.0（`su47, su30sm`）/ 10.0（`x40a`） |
| `ThrustMaxWait` | 6.0（36 机）/ 4.0（`m21b`） |
| `GndSpeedTakeoff` | 250–380 km/h，按机型吨位分档 |
| `PitchLimitMaxGear` | 15 或 60 |
| `RotStallR` | 2.0–6.0（8 档） |
| `PitchUpDownR` | 0.6 / 0.7 / 0.8 / 0.9（4 档） |

**C. 强机型相关**

| 字段 | 现象 |
|---|---|
| `SpeedMax` | 1050（`a06e_ms15`）→ 2900（`m31b`） |
| `AcceleR` | 亚音速攻击机 6.0–6.44，高速战斗机 2.0–2.6（与 `SpeedMax` 大致反向） |
| `PowerAfterBurnerR` / `MaxSpeedAfterBurnerR` | 主群 1.3 / 1.2；`PowerAfterBurnerR=1.0` 的 6 机：`a06e, a06e_ms15, su25, e06b, av8b, a10c`；`MaxSpeedAfterBurnerR=1.0` 的 9 机：上述 6 机 + `f14a, su30sm_L001, adfx02_L001` |
| `YawRateStdNrm` | 0.53–0.63 为主；`su30sm_L001` 0.79（配合 `StdArtificialRoll=65`，唯一被刻意调成"偏航/滚转特别灵"） |
| `StdArtificialRoll` | 30–50，`su30sm_L001` 65、`x40a` 30 |
| `DriftPostStallManeuverability` | 22 None / 7 Cobra / 8 Kulbit，与机型代际严格对应 |

**D. 设计意图读法**

- "手感轻/重"用 `RotGravR*` 二值翻转（全值/半值）表达；
- "偏航灵"用 `YawRateStdNrm` + `StdArtificialRoll` 两个 Standard 模式常数表达；
- "起步快/慢"用 `AcceleR` 与 `SpeedMax` 反向配平；
- "有没有 PSM"用枚举开关，配合 `DriftPitchRate_PSM`（统一 5.0）表达。
- 所有这些都是**表驱动的策划参数**，不涉及任何气动计算。

### 4.3 等级成长规则（Su-47 Lv00 → Lv30）

| 字段 | Lv00 | Lv30 | 变化 |
|---|---|---|---|
| `MaxHealth` | 113 | 149 | +31.9% |
| `GunLoadCount` | 800 | 600 | -25.0% |
| `MainWeaponLoadCount` | 134 | 162 | +20.9% |
| `SPWeaponInfo1` | {'SpWeaponLoadCount1': 26, 'SpWeaponLoadCount2': 14} | {'SpWeaponLoadCount1': 36, 'SpWeaponLoadCount2': 20} |  |
| `SPWeaponInfo2` | {'SpWeaponLoadCount1': 26, 'SpWeaponLoadCount2': 14} | {'SpWeaponLoadCount1': 36, 'SpWeaponLoadCount2': 20} |  |
| `SPWeaponInfo3` | {'SpWeaponLoadCount1': 26, 'SpWeaponLoadCount2': 14} | {'SpWeaponLoadCount1': 34, 'SpWeaponLoadCount2': 18} |  |
| `FlareLoadCount` | 6 | 8 | +33.3% |
| `GraphAirToAir` | 56 | 69 | +23.2% |
| `GraphAirToGround` | 53 | 66 | +24.5% |
| `GraphSpeed` | 73 | 99 | +35.6% |
| `GraphMobility` | 56 | 71 | +26.8% |
| `GraphStability` | 32 | 77 | +140.6% |
| `GraphDefense` | 50 | 75 | +50.0% |
| `SpeedBreak` | 2950 | 3275 | +11.0% |
| `SpeedMax` | 2650 | 2975 | +12.3% |
| `AcceleR` | 2.5 | 3.05 | +22.0% |
| `DeceleR` | 3.45 | 4.65 | +34.8% |
| `DeceleR_LowSpeed` | 3.45 | 4.65 | +34.8% |
| `SpeedRollDownerR` | 5 | 3 | -40.0% |
| `GndDrag0` | 0.03 | 0.01 | -66.7% |
| `RotStallR` | 5 | 4 | -20.0% |
| `AddRotR` | (2.00, 2.50, 2.50) | (4.40, 5.40, 4.40) | ×2.20 |
| `DecRotR` | (2.60, 2.60, 2.60) | (3.10, 3.60, 5.60) | ×1.19 |
| `InputRotAdd` | (2.20, 2.70, 2.00) | (2.50, 2.50, 2.50) | ×1.14 |
| `YawRateStdNrm` | 0.58 | 0.7 | +20.7% |
| `StdArtificialRoll` | 43 | 40 | -7.0% |
| `SpeedRot1` | (157.30, 50.40, 121.00) | (184.20, 62.00, 196.70) | ×1.17 |
| `SpeedRot2` | (214.30, 100.80, 141.40) | (251.00, 124.00, 229.80) | ×1.17 |
| `SpeedRot3` | (259.90, 126.00, 161.80) | (304.40, 155.00, 263.00) | ×1.17 |
| `SpeedRot4` | (237.10, 132.30, 148.20) | (277.70, 162.80, 240.90) | ×1.17 |
| `SpeedRot5` | (271.30, 132.30, 155.00) | (317.70, 162.80, 251.90) | ×1.17 |
| `SpeedRot6` | (180.10, 126.00, 137.40) | (210.90, 155.00, 223.20) | ×1.17 |
| `SpeedRot7` | (134.50, 100.80, 118.30) | (157.50, 124.00, 192.30) | ×1.17 |
| `SpeedRot8` | (111.70, 69.30, 100.60) | (130.80, 85.30, 163.50) | ×1.17 |
| `SpeedRot9` | (66.10, 56.70, 66.60) | (77.40, 69.80, 108.30) | ×1.17 |
| `StaggerImpactDamageMax` | 0 | 20 |  |
| `StaggerImpactDamageMin` | 0 | 5 |  |

由此可还原出成长规则：

- **只调"手感倍率"，不动结构**：没有任何机体的字段集合发生变化（37 机 × 31 级字段集合完全一致，150 个键）。
- 成长主要落在：`SpeedMax/SpeedBreak`（+12%）、`AcceleR`（+22%）、`DeceleR`（+35%）、`AddRotR`（×2.2）、`SpeedRot1..9`（+15%~+40%）、`YawRateStdNrm`。
- `GunLoadCount` **下降**（800 → 600），`MainWeaponLoadCount` 上升（134 → 162）→ 用弹药量做平衡而非性能。
- 部分字段是从 0 → 非 0（`StaggerImpactDamageMax/Min`），即**升级解锁特性**。

---

## 5. 这套"伪气动"没有解决什么

| 现实中会发生的事 | AC8 的处理 | 后果 |
|---|---|---|
| 大迎角失速后机头下坠、翼面抖振 | `SpeedStall` + `RotStallR` + `Buffet*` | 失速是速度阈值触发，不看迎角 → 低速但机头正对气流也照样"失速" |
| 高度增加空气稀薄 | 仅 `AltStallStart/AltStall` 两级 | 没有密度-速度耦合，只有"11000 m 开始减，12000 m 全减" |
| 云中结冰/乱流导致机动性下降 | 云内百分比 + 失速/抖振门槛重设 | 是"整体缩放"，不是局部气动扰动；且是 66% 这种规整数值 |
| 侧滑、尾旋、气动耦合 | 无 | 三轴角运动互相独立，只有 `AddRotR/DecRotR` 的统一阻尼 |
| 马赫数、跨音速抖动 | 无 | 高速段只用 `SpeedUpperR=0.5` 统一衰减 |

---

## 6. 可信度分级（阅读本手册时请对照）

| 级别 | 含义 | 本手册中的例子 |
|---|---|---|
| **A（硬证据）** | 来自 usmap 字段名/类型、JSON 实际数值、运行时读回 | 134 字段名与类型、各机数值、0x3f8 偏移校验、readback 数值 |
| **B（强推断）** | 由字段名 + 数值分布 + 命名约定 + 游戏内表现一致支持 | `SpeedRot` 三轴 = (Pitch,Yaw,Roll)、`RotGravR` = 重力下坠、`StdArtificialRoll` = Standard 固定滚转率 |
| **C（语义推测）** | 仅由字段名推断，未在运行时单独验证 | `DriftAddRadStartingPitch`、`DiffNoseVelocityR` 的确切物理定义、`LS_StallTime` |

---

## 7. 复现步骤

```bash
# 1) 提取 usmap 并从 pak 解包目标资产
./raw_extracts/tools/retoc.exe -a 0x0890BB89…0C9 to-legacy \
    "F:/SteamLibrary/steamapps/common/ACE COMBAT 8/Game/Content/Paks" \
    .workbuddy/ac8_extract -f "DT_PlayerParameter_PP0026_su47" --version UE5_4 --no-shaders

# 2) 转 JSON
export LOCALAPPDATA="$(pwd)/raw_extracts/tmp_localappdata"
./raw_extracts/tools/UAssetGUI.exe tojson <uasset> <json> VER_UE5_4 "ace 5.4.3-0+UE5-Live"

# 3) 解析 usmap（生成 .workbuddy/usmap_parsed.pkl）
python .workbuddy/usmap_parse.py

# 4) 计算 134 字段偏移（生成 .workbuddy/afep_layout.json）
python - <<'PY'
import pickle
P=pickle.load(open('.workbuddy/usmap_parsed.pkl','rb'))
s=P['schemas']['AceFlightEnginePlayerParameter']
print(s['numprops'], s['props'][0], s['props'][-1])
PY
```

校验点（必须全部成立）：`numprops==134`、总大小 `0x3f8`、`SpeedStall` 偏移 `0x1c`、`SpeedRot1-SpeedRot0==0x18`。

---

## 附录 A：证据索引

| 编号 | 证据 | 位置 |
|---|---|---|
| E-01 | 134 字段、无父结构、`FVector`/`Float`/`Enum` 类型 | `usmap_parsed.pkl → schemas['AceFlightEnginePlayerParameter']` |
| E-02 | 字段偏移与 0x3f8 总大小 | `.workbuddy/afep_layout.json`（推算脚本见 §1.2） |
| E-03 | 运行时基址 0x2c28 / 结构体 0x3f8 | `YF29FlightControl.lua` L36、L7 |
| E-04 | 头部偏移断言与 FVector stride=8 | `YF29FlightControl.lua` L652–663 |
| E-05 | float32/FVector(F64) 读写实现 | `YF29FlightControl.lua` L560–579、L670–700 |
| E-06 | 运行时读回数值（m/s、弧度制） | `ue4ss/UE4SS.log` `[YF29Flight] Live 0x2c28 readback` 行 |
| E-07 | 速度单位换算 1/3.6 | `YF29FlightControl.lua` L518 |
| E-08 | 37 机 × 31 级参数 | `.workbuddy/player_params_clean.json`（源 `.workbuddy/ac8_json/DT_PlayerParameter_*.json`） |
| E-09 | 玩家参数表结构（`LevelParameter[31]`） | usmap `LivePlayerParameterDataTable` / `LivePlayerLevelParameter` |
| E-10 | `EAcePostStallManeuverability` 枚举 | usmap `enums` |
| E-11 | PSM 状态字段、甩导参数 | usmap `LivePlayerPlane` #60–63、`PlayerPlaneDataTable` #43–45 |
| E-12 | `FlightEngineOnline_HighGTurn/Physics/AirCurrent` | usmap |
| E-13 | 模组作者对字段的手工取值（deg/s 书写） | `YF29FlightControl.lua` L43–127 |

## 附录 B：字段分组速查

| 分组 | 索引 | 偏移 | 内容 |
|---|---|---|---|
| A 速度包线 | 0–9 | 0x000–0x024 | Break/Max/Cruise/Stall/Buffet/Min + 纠偏 |
| B 推力时序 | 10–21 | 0x028–0x054 | Accele/Decele/Wait/AB 限制 |
| C 阻尼与抖振 | 22–30 | 0x058–0x078 | Upper/Downer/RollDowner/Buffet* |
| D 高度失速 | 31–32 | 0x07c–0x080 | AltStallStart/AltStall |
| E 地面起降 | 33–44 | 0x084–0x0b0 | GndSpeed/GndDrag/AOA/弹射/RotStallR |
| F 角加速度与输入 | 45–51 | 0x0b4–0x11c | PitchUpDownR/AddRot/DecRot/Input/YawStd/StdArtificialRoll |
| G 限幅与弹跳 | 52–63 | 0x120–0x14c | PitchLimit/RollLimit/BounceGear |
| H 曲线表 | 64–103 | 0x150–0x378 | SpeedGraph/DiffNoseVelocity/SpeedRot/RotGrav |
| I 高 G 与 PSM | 104–124 | 0x380–0x3d0 | Drift* 21 字段 |
| J 受击弹簧 | 125–133 | 0x3d4–0x3f4 | Stagger* 9 字段 |
