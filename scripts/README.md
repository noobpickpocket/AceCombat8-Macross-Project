# 自动化辅助脚本目录（`scripts/`）

> **当前状态**：阶段 0 已锁定基底机 `PP0026_su47`、真实虚拟路径与 `retoc v0.1.5` 参数（`--version UE5_4`），已按 [项目计划书.md](../项目计划书.md) 交付阶段 1 打包脚本 `pack_mod.py` 及配置模板。其余阶段 2/3 脚本待对应节点启动时继续补充。

---

## 脚本清单与状态

| 序号 | 脚本名称 | 当前状态 | 使用者 | 核心功能要求 |
| :--- | :--- | :--- | :--- | :--- |
| **1** | `pack_mod.py` + `config.local.example.json`（实机复制为被忽略的 `config.local.json`）+ `test_pack_mod.py` | ✅ **已实现并自测通过** | 成员 B | 支持 M0 纯数据表模式（`--no-cook`）与 M1+ 混合打包：收集 UE 5.4.4 `Live/Content` Cook 产物与 `data_tables/staged_legacy/` → **按锁定黑名单强制拦截占位 `Skeleton`、`PhysicsAsset`、`Master Material`** → 调用 `retoc to-zen --version UE5_4` 生成 `99_YF29_Durandal_P.pak/.utoc/.ucas` → 自动运行 `retoc manifest` 二次审计确保 0 占位泄漏 → 可选同步至 Syncthing 目录 |
| **2** | `blender_rig_check.py` | ⏳ **阶段 3（M3 刚体权重绑定前）编写** | 成员 A | 读取 [docs/donor_bones.json](../docs/donor_bones.json)，在 Blender 5.3.0 导出 `.fbx` 前一键体检：校验 Transform 归零、顶点组名与原版骨骼大小写 100% 匹配、排查非 `1.0` 软权重残留或漏绑顶点、拦截 `_end` 末端冗余骨骼 |
| **3** | *(按需可选)* `uasset_json_check.py` | ⏳ **阶段 2（M2 离线改数据表时）编写** | 成员 B | 辅助解析 `FModel` / `UAssetGUI` 导出的 JSON，校验数组边界与 Import/Export 表完整性，防止改坏资产引发崩溃 |

## 脚本编写硬约束（Agent 必读）
1. **严禁硬编码 Steam 游戏安装路径**（成员 B 本地无游戏本体），所有机器相关路径统一由被 `.gitignore` 忽略的 `scripts/config.local.json` 传入。
2. **严禁开发或包含任何绕过、注入或篡改反作弊（EAC）的逻辑**。
