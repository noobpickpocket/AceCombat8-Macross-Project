# 游戏与工具链环境基线记录（`baseline.md`）

> **维护要求**：阶段 0 完成摸底后，由成员 A 与成员 B 共同填写下表并提交 Git。每当《皇牌空战8》推送 Steam 官方更新补丁时，必须核对 Build ID 是否变化，并先跑白模回归测试与更新 `.usmap`。

---

## 一、 游戏本体与加载前置基线（成员 A 宿主环境）

| 基线项 | 当前锁定值 | 验证状态 | 备注 |
| :--- | :--- | :--- | :--- |
| **游戏名称** | *Ace Combat 8: Wings of Theve* (Steam PC) | ⏳ 待填 | 严禁带 Mod 连接线上多人模式 |
| **Steam AppID / Build ID** | `待填写（Steam 属性 -> 更新 -> 构建 ID）` | ⏳ 待填 | 每次游戏更新必查 |
| **游戏 `.exe` 文件版本号** | `待填写（如 5.4.x.x）` | ⏳ 待填 | 确认主次引擎版本为 `5.4` |
| **Pak / IoStore 是否加密** | `待确认（未加密 / 需 AES Key）` | ⏳ 待填 | 决定 `FModel` / `retoc` 参数 |
| **`.usmap` 来源与生成日期** | `待填写（UE4SS 本地导出 / GitHub 归档）` | ⏳ 待填 | 本地存放于 `raw_extracts/`（不进 Git） |
| **`UE4SS` 版本号** | `待填写` | ⏳ 待填 | 需适配 UE 5.4 Shipping |
| **Mod Loader 名称与版本** | `待填写（如 IoStoreLoaderMod vX.Y）` | ⏳ 待填 | 记录原作者发布页链接供发布文档引用 |

---

## 二、 离线编译与打包工具基线（成员 B 离线环境）

| 工具名称 | 锁定版本 | 用途说明 |
| :--- | :--- | :--- |
| **Unreal Engine** | `5.4.4`（`CL-35576357`，已自检） | 严禁使用 `5.8.4` 等高版本引擎 Cook 资产 |
| **`retoc`** | `v0.1.5`（`retoc_cli 0.1.5`） | Zen IoStore (`.utoc`/`.ucas`) ↔ Legacy (`.uasset`) 互转与打包 |
| **`UAssetGUI`** | `v1.1.0` | 加载 `.usmap` 编辑飞机/武器 DataTable 与原版资产属性 |
| **`FModel`** | `4.4.4.0`（Release `nov-2026`） | 成员 A 提取参考包与成员 B 离线浏览生数据（需 `.NET 10.0 Desktop Runtime x64`） |
| **Syncthing / Parsec** | `Syncthing v2.1.7` / `Parsec 150-104a` | 离线数据包与 `_P` 测试包同步、后期远程试飞调参 |
| **Blender / Substance Painter** | `Blender 5.3.0`（成员 B 离线环境）；成员 A 版本待填 | 成员 A 建模、刚体绑定与 UDIM 贴图绘制 |

---

## 三、 V1.0 基底机（Donor Aircraft）四维选型评估记录

| 评估维度 | 候选机 1（如 `Su-47`） | 候选机 2（如 `ASF-X`） | 最终选定结论 |
| :--- | :--- | :--- | :--- |
| **内部资产代号与路径** | `Vehicles/Aircraft/...` | `Vehicles/Aircraft/...` | `待锁定` |
| **1. 构型与可动骨骼匹配度**<br>*(鸭翼/前掠翼/双垂尾/起落架方向)* | 待填 | 待填 | |
| **2. 原生完整 PSM 支持** | 待填（是/否） | 待填（是/否） | |
| **3. 战役敌机/固定剧情出场频率**<br>*(越低越好，减少全局替换违和感)* | 待填（高/中/低） | 待填（高/中/低） | |
| **4. 是否含内置弹舱门骨骼** | 待填（是/否） | 待填（是/否） | |

---

## 四、 阶段 0 一次性离线数据包提取核对单（A 导出 -> B 接收）

- [ ] **社区现成 Mod 样本拆解（1~2 个）**：已确认其内部挂载点路径、修改表范围及前置依赖
- [ ] **`.usmap` 映射文件**：已放入 `raw_extracts/`，且成员 B 用 `UAssetGUI` 成功打开原版资产无报错
- [ ] **导出包 ①（美术转换格式）**：基底机 `.psk` / `.gltf` 模型 + 1 套原版 UDIM 贴图 + 座舱玻璃贴图
- [ ] **导出包 ②（`Save Raw Data` 原始字节）**：基底机全目录 `.uasset`/`.uexp`/`.ubulk` + 材质 `Save Properties` JSON + 飞机/武器 DataTable
- [ ] **关键机制核查 1（翼尖内焰）**：已查明原版喷口材质是否含代码驱动推力参数（结果记入 `docs/material_spec.md`）
- [ ] **关键机制核查 2（Socket 归属）**：已查明尾焰与机炮 Socket 位于 `Skeletal Mesh`、`Skeleton` 还是 `Blueprint`（结果记入 `docs/skeleton_and_socket_spec.md`）
- [ ] **关键机制核查 3（贴图通道）**：已书面确认混合贴图各通道定义（结果记入 `docs/material_spec.md`）
- [ ] **M0 端到端闭环实测通过**：成员 B 离线修改基底机某项可见数值 → `retoc` 打包 → 成员 A 实机验证生效且无崩溃
