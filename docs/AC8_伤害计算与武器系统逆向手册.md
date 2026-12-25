# AC8 伤害计算、武器系统与 UE4SS 模组逆向手册

> **适用范围**：《皇牌空战 8：希孚之翼》（*Ace Combat 8: Wings of Theve*，UE 5.4 / `Live` 模块）后续所有超时空要塞及自定义战机/武器 Mod 开发。
> **验证基线**：本手册所有结论均基于本机 `.usmap`（`ace 5.4.3-0+UE5-Live.usmap`）、解包 DataTable（`DT_LiveAircraft` / `DT_LiveWeapon` / `DT_WeaponSettings`）、社区实测对照（B 站 `BV1YV4B6wECX`）以及 YF-29 `v3.21`–`v3.25` 实机 `UE4SS.log` 精确扣血数据实证。

---

## 一、AC8 伤害计算体系与核心铁律

### 1. 铁律：`AntiShipDamageRate` 是“百分比制（÷ 100.0）”！
- `LiveWeaponBase.AntiShipDamageRate` 在 C++ 中以 **百分比** 参与运算，**不是 `1.0` 为基准的小数倍率**：
  $$\text{实测对舰直击伤害} = \text{damage} \times \frac{\text{AntiShipDamageRate}}{100.0}$$
- **实机 12 位小数实证**（YF-29 `v3.24` `Mission005` 日志）：
  - 当 `6AAM` 设为 `damage = 320.0`、`AntiShipDamageRate = 1.5` 时：
    - 命中护卫舰 `BP_VE015_grig_CP_C`（`75.0 HP`）→ `70.200004577637`（**`delta = -4.8`**）；
    - 命中驱逐舰 `BP_VE007_udal_CP_C`（`115.0 HP`）→ `110.20000457764`（**`delta = -4.8`**）；
    - 命中舰船炮台 `udal_ak130`（`20.0 HP`）→ `15.199999809265`（**`delta = -4.8`**）；
    - 精确满足 $320.0 \times 1.5 / 100.0 = 4.8$。
- **正确换算参考**：
  - `100.0` = `1.0×`（常规武装默认）
  - `150.0` = `1.5×`
  - `227.5` = `2.275×`（原版 `LASM` 对舰倍率：`80 × 2.275 = 182.0`）
  - `20.0` = `0.20×`（原版全系列 `GUN` 对舰倍率，打船被砍到 1/5）
- **教训**：切忌写成 `1.5`、`2.8`、`6.0` 等小数，否则会被引擎除以 100 导致对舰伤害惨遭 94%–98.5% 误砍。

### 2. 机种隐藏伤害倍率（`EPlaneCategory` × `CategoryDamageRateForPlayerDataTable`）
引擎通过 `LivePlayerPlane.CategoryDamgeRate`（原厂字段拼写即缺 `a`）读取 `CategoryDamageRateForPlayerDataTable`，按机种对不同目标类型乘算隐藏系数：

| 机种（`DT_LiveAircraft.Category`） | 对空（Air） | 对地（Ground） | 对舰（Ships） | 典型底板机 |
| :--- | :--- | :--- | :--- | :--- |
| **Fighter（战斗机）** | **125.0%** | **87.5%** | **87.5%** | F-22A 等 |
| **Multirole（多用途）** | **100.0%** | **100.0%** | **100.0%** | F/A-18F、X-40、**Su-47（YF-29 底板）** |
| **Attacker（攻击机）** | **87.5%** | **150.0%** | **100.0%** | A-10C 等 |
| **Electronic（电子战机）** | **100.0%** | **100.0%** | **100.0%** | EA-18G 等 |

> **选底板机提示**：制作全能型/空地兼顾的变形战机 Mod 时，优先选择 `Category = Multirole` 的底板机（如 `PP0026_su47`），避免 `Fighter` 自带的 `87.5%` 对地/对舰折减。

### 3. 配件增伤为“累乘”而非“累加”，且 EML 不吃导弹增伤件
- `.usmap` 中 `EPartsParameterList` 将 `MslPower`、`MslAirPower`、`MslGrdPower` 拆为独立参数，运算方式为 `EParameterOperationType::POT_RATE`（逐项相乘）。
  - 例：`MSL DMG (+20%)` 与 `MSL Air/Ground (+10%)` 同时装备时总倍率为 $1.20 \times 1.10 = 1.32$（`40 → 52.8`），而非 `1.30`。
- `SpMsl*Power` 仅作用于导弹类 SPW，`ELiveWeaponCategory::EML`（如 `EMLB`）**不受**空/地导弹增伤配件加成。

### 4. AC8 敌方真实 HP 量级与 90% 临界判定线
设计新 Mod 武器数值时务必锚定原版真实 HP（而非凭感觉设成上千）：

| 目标类别 | 典型单位 | 真实 HP |
| :--- | :--- | :--- |
| 轻型地面 / 舰船炮台 | APC、VADS、AA GUN、CIWS、SAM、VLS | `15 ~ 35` |
| 常规地面 / 轻中战机 | Tank、Gripen E、MiG-29A、Su-47、Typhoon | `55 ~ 60` |
| 重型战机 / 精英机 | F-35C、F-15C（Shark）、F-22A | `70 ~ 110` |
| 中型舰艇 | Gunboat (`35`)、Frigate / Container Ship (`75`)、Destroyer (`115`)、Cruiser (`135`) | `35 ~ 135` |
| 重型舰艇 / 战略目标 | Battlecruiser (`195`)、Land Aegis (`200`)、Aircraft Carrier (`235`) | `195 ~ 235` |
| 超大型 Boss | Celaeno 本体（各子部件 `40 ~ 120`） | `2000` |

- **原版武器基础伤害对照**：`GUN = 5/10/15`、`MSL = 40`（Story `56`）、`6AAM = 80`、`LASM = 80`（对舰 `227.5% = 182`）、`EMLB = 140`（战役）/ `80`（联机）、`HPAA = 160`。
- **90% 临界线**：当单发/多发有效伤害达到目标 HP 的 `90%` 以上时（如 `52.8` 对 `55 HP` 坦克、`182` 对 `200 HP` 陆基宙斯盾），进入临界斩杀/残血判定区间。

### 5. 导弹反舰开关、耐性表与舰船近炸防抢爆
- `LiveMissile` 拥有独立布尔开关 **`bIsAntiShip`**（原版 `6AAM`/`MSL` 为 `false`，`LASM` 为 `true`），且 `DT_WeaponSettings` 默认强制回写为 `False`；为自定义导弹开启反舰能力时应显式设置 `bIsAntiShip = true`。
- **耐性表机制**：引擎按 `DT_LiveWeapon.WeaponDurabilityCategory` 查 `LiveWeaponDurabilityDataTable`（例：`6AAM = Category03`、`EMLB = Category10`、`IEWS = Category00`），爆风则查 `LiveExplosionDurabilityDataTable`（含 `PlayerLACM / PlayerLAGM / PlayerLASM` 列）。
- **舰船近炸陷阱**：舰船主船体周围密布 4–6 座 `20~35 HP` 的甲板炮台/VLS（`DamageRateToParent` 通常不把炮台伤害全额传递至主船体）。若导弹近炸半径过大（如 `ImpactRadius = 850 cm`），极易在炮台/上层建筑前提前引爆导致直击浪费；实测收紧到 **`ImpactRadius = 350 cm`（`3.5 m`）、`ProximityFuseRadiusSquared = 122500.0`** 可大幅提升主船体直击命中率。

---

## 二、战役 `DT_WeaponSettings` 覆写与对象池陷阱

### 1. 必须清空 `WeaponSettingsId_*` 才能锁住自定义数值
- AC8 每个 `LiveWeaponBase` CDO 上都有 3 个查表键：
  - `WeaponSettingsId_CSTORY`
  - `WeaponSettingsId_ON`
  - `WeaponSettingsId_DifficultyMap`（`TMap<Difficulty, FName>`）
- 若不清空，战役初始化或对象池复用时会按难度从 `DT_WeaponSettings` 静默把 `damage`、`AreaOfEffectDamage`、`ExplosionRadius`、`bIsAntiShip` 还原回原版。
- **标准做法**（参考 `XiLadon` 并已在 YF-29 `v3.23+` 实证生效）：
  ```lua
  -- 激活自定义机体前先保存原始 FName 字符串快照，切回原版机体时完整还原
  cdo.WeaponSettingsId_CSTORY = FName("None")
  cdo.WeaponSettingsId_ON = FName("None")
  cdo.WeaponSettingsId_DifficultyMap:ForEach(function(_, v)
      v:set(FName("None"))
  end)
  ```

### 2. 三大常见 Hook / 属性坑
1. **`LiveWeaponBase:OnInitialized` 是 `script hook`（BlueprintImplementableEvent）**：
   - 在未重写该事件的原版 `BP_plwp_6aam_r0_C` / `BP_plwp_msl_r0_C` / `BP_plwp_eml_x3_C` 上**全程 0 次触发**，不能把核心数值覆盖或发射逻辑只押在它上面。
2. **`EquippedWeapons.Configs[].WeaponParameters` 不是 `LiveWeaponBase`**：
   - 它是 `LiveWeaponParameters` 轻量参数对象，**没有** `damage`、`AntiShipDamageRate`、`ExplosionRadius` 等字段（读它们会返回无效 `TrivialObject`）。真正控制实弹属性的是 CDO + `ActiveWeapons` 里的实弹 Actor。
3. **`MainWeaponPressed` 仅置开火标志，且实弹走对象池复用**：
   - `LivePlayerWeaponActivator:MainWeaponPressed`（原生 Hook）触发时，新弹药尚未进入 `ActiveWeapons`（实际生成/激活发生在后续 `TickComponent`），且 AC8 会反复复用池内 `LiveBullet` / `LiveMissile` 而不再次触发 `NotifyOnNewObject`。
   - **正确做法**：`MainWeaponPressed` **Pre-Hook** 用于 Frame-0 炮口对齐与记录发射前目标 HP；实弹补写、自瞄与 `[ShotVerify]` 放在 16 ms `ActiveWeapons` 增量扫描中统一捕获；命中/扣血验证挂原生 Hook **`/Script/Live.LiveWeaponBase:OnWeaponDestroyed`**。

---

## 三、UE5.4 / AC8 炮台旋转与 EML 自瞄工程规范

### 1. AC8 `FRotator` 小写 `pitch` 与 `RelativeRotation` 回读
- AC8 的 UE5.4 反射对 `FRotator` 暴露的是**小写 `pitch`**（而 `Yaw`、`Roll` 为大写）。只传 `{ Pitch = ..., Yaw = ..., Roll = ... }` 会导致俯仰角被静默清零为 `0.0°`。
- **规范**：所有 Lua `FRotator` 表必须同时提供 `{ pitch = p, Pitch = p, Yaw = y, Roll = r }`。
- **回读**：`USceneComponent` **没有** `K2_GetRelativeRotation()` 蓝图函数，回读本地旋转应直接读取属性 **`comp.RelativeRotation`**（实测 `cmd=(P=-5.4, Y=-9.1)` → `actual=(P=-5.4, Y=-9.1)` 完全一致）。

### 2. Xi 式世界空间 `WeaponSockets` 炮口适配器
- 将 `EquippedWeapons.Configs[emlb].WeaponSockets[i].ParentComponent` 重定向到动态创建的 `USceneComponent`（`Mobility = 2` Movable，挂到 `RootComponent`）。
- 每帧（及 `MainWeaponPressed` Pre-Hook 瞬间）将其世界位置同步到炮管实际枪口（`swp2:GetSocketLocation(...)`），世界旋转设为 `KismetMathLibrary:FindLookAtRotation(muzzle, aimPoint)`。
- 必须同时清空 `RayCastRadiusMetersCurve` 和 `RayCastRadiusMPMetersCurve`，否则 `RayCastRadius` / `RayRadius` 会在中远距离被原版距离曲线缩回极小值。

### 3. 超高速机体 EML 的载机速度继承与闭式矢量抵消
- `LiveEMLBullet`（`LiveWeaponMovementComponent` / `ProjectileMovementComponent`，`bRotationFollowsVelocity = true`）出膛时会继承载机速度：
  $$\mathbf{V}_{\text{弹}} = \mathbf{V}_{\text{机}} + s\,\hat{\mathbf{u}}$$
- 对于 `4000~6500 km/h` 的超高速战机，即便 `10°` 离轴角也会引入 `~1°` 横向漂移（7 km 外偏靶 `120+ m`）。
- **闭式精确抵消**：将载机速度 $\mathbf{V}_{\text{机}}$ 按拦截单位方向 $\hat{\mathbf{d}}$ 分解为平行分量 $v_\parallel = \mathbf{V}_{\text{机}}\cdot\hat{\mathbf{d}}$ 与垂直分量 $\mathbf{V}_\perp = \mathbf{V}_{\text{机}} - v_\parallel\hat{\mathbf{d}}$，令枪口指向：
  $$s\,\hat{\mathbf{u}} = \sqrt{s^2 - |\mathbf{V}_\perp|^2}\,\hat{\mathbf{d}} - \mathbf{V}_\perp$$
  并用真实合速度 $v_{\text{eff}} = v_\parallel + \sqrt{s^2 - |\mathbf{V}_\perp|^2}$ 计算提前量飞行时间。引擎叠加 $+\mathbf{V}_{\text{机}}$ 后横向漂移归零（实机已测出 `errDeg = 0.03°~0.05°`、`nativeAligned=true`）。

### 4. 原生目标受击中心偏移（`LiveGameObject + 0x408`）
- `HitCenterOffset` 在 `LiveGameObject` 上未暴露为普通 UProperty，而是缓存为 `+0x408 / +0x410 / +0x418` 处的 3 个 `double`（已缩放的本地偏移，验证自 `XiAimTarget.lua`）。
- 可通过 `RegisterCustomProperty` 注册 `Int64Property` 后用 `string.unpack("<d", string.pack("<i8", raw))` 读取，再经 `tgt:K2_GetRootComponent()` 的 `Forward / Right / Up` 旋转至世界空间，确保对地面车辆、VADS 与舰船瞄准真实受击中心而非地面/水线脚底。

---

## 四、UE4SS v4 稳定性、机库零卡顿与 3-SPW 预绑定规范

1. **禁止周期性 `FindAllOf`**：AC8 的 UE4SS v4 无 `FUObjectHashTables`，每次 `FindAllOf` 都会线性遍历整个 `GUObjectArray`（数十万 UObject），在机库/选僚机/战斗中都会造成明显卡顿。必须改为 `NotifyOnNewObject` + `ActiveWeapons` 增量追踪 + 存档地址缓存。
2. **任务前轻量 3-SPW 预绑定（防止特武变成 `-----`）**：
   - `RegisterLoadMapPostHook` 与 `Default__` CDO 的 `NotifyOnNewObject` 必须**始终**在 GameThread 仅预绑 3 个轻量 SPW 蓝图类（耗时约 `35 ms` 且按地址去重），确保进任何任务 `BeginPlay` 之前 `Default__` 已替换好特武，绝不因过晚延迟绑定导致 HUD 特武变成 `-----`。
   - 重型战斗资源（模型、Niagara 特效、BinkAudio 音效、基类）严格限制在 `/Ingame/` 战斗地图中分阶段异步预加载，兼顾机库/选僚机零卡顿。
3. **Lua 5.4 的 200 顶层 `local` 上限**：文件顶层 `local` 总数严控在 `195` 以下（YF-29 当前 `186/200`），所有新增状态与辅助函数统一收口到模块表（如 `YF29Aim` / `YF29Audio`）。
4. **实机数值调试标配**：利用原生 Hook `/Script/Live.LiveWeaponBase:OnWeaponDestroyed` + `tgt:GetHealth()` / `tgt:GetMaxHealth()`，按武器类型独立配额打印 `[ShotVerify]` 与 `[HitDiag]`（过滤掉玩家自身），避免单一武器刷屏挤占日志，1 分钟即可定位任何伤害/倍率/脱靶问题。
