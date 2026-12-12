# 自动化辅助脚本目录（`scripts/`）

> **当前状态**：阶段 0~1 基建与阶段 2/3 核心质检工具线已全部就绪并完成单元测试与真实资产实测验收（13/13 单元测试通过）。

---

## 一、 脚本清单与状态

| 序号 | 脚本名称 | 当前状态 | 使用者 | 核心功能说明 |
| :--- | :--- | :--- | :--- | :--- |
| **1** | `pack_mod.py` + `config.local.example.json`（本地复制为被忽略的 `config.local.json`）+ `test_pack_mod.py` | ✅ **已实现并实测通过** | 成员 B | 支持 M0 纯数据表（`--no-cook`）、M1 纯白模（`--no-legacy`）与混合打包：收集 UE 5.4.4 `Live/Content` Cook 产物与 `data_tables/staged_legacy/` → **按 23 条锁定黑名单强制拦截占位 `Skeleton`、`PhysicsAsset`、`Master Material` 与占位贴图** → 调用 `retoc to-zen --version UE5_4` 生成 `99_YF29_Durandal_P.pak/.utoc/.ucas` → 自动跑 `retoc manifest` 二次审计确保 0 占位泄漏 → 可选同步至 Syncthing 目录 |
| **2** | `ue5_setup_stub_materials.py` / `ue5_setup_stub_skeletons.py` / `blender_build_donor_ref.py` | ✅ **已实现并实测通过** | 成员 B | 一键重建精确 Su-47 参考骨架（修正 FModel `.glb` 四元数与根骨 `-90° X` 姿态）、在 `ue5_dummy_project` 内自动生成全套占位母材质/父实例/55 骨 & 46 骨占位骨架与物理资产 |
| **3** | `blender_rig_check.py` + `test_blender_rig_check.py` | ✅ **已实现并实测通过** | 成员 A & B | 读取 [docs/donor_bones.json](../docs/donor_bones.json)（并自动比对 `raw_extracts/json_refs/S_su47*.json` 精确姿态），在 Blender 5.3.0 导出 `.fbx` 前一键体检：校验场景单位与 Transform 归零、`Armature` 命名、55/46 骨名称/层级/姿态误差（直接拦截 FModel `90°` 根骨偏转与 `100×` 缩放）、`_end` 末端骨、100% 刚体 `1.0` 权重与漏绑顶点、顶点组大小写拼写提示、材质槽契约与机腹触地安全边界 |
| **4** | `uasset_json_check.py` + `test_uasset_json_check.py` | ✅ **已实现并实测通过** | 成员 B | 校验 `UAssetGUI` / `FModel` 导出的 JSON：`ImportMap`/`ExportMap` 索引越界与循环引用检测、`UnknownPropertyData` 与 `NaN`/`Infinity` 扫描、`DT_PlayerParameter_PP*` 全 31 级 `LevelParameter[0..30]` 边界与速度包线合理性校验、`--baseline` 原版对照 diff 审计、`MaterialInstanceConstant` 父类名校验、UDIM 贴图 `VT=True` & `PF_BC7` 校验，以及 `--gt-skeleton` 对比 Cook 后 `SkeletalMesh` 全 55/46 骨 `RefBonePose` 误差 |
| **5** | `tune_yf29_params.py` | ✅ **已实现并实测通过** | 成员 B | 读取原版 `DT_Param_su47.json`，按预设档位（`ace_balanced` / `anime_super` / `subtle`）平滑调校全部 31 级 `LevelParameter[0..30]` 飞控曲线、Kulbit PSM 参数、装甲与备弹（保留原版 `SAAM / UGB / HPAA` 槽位兼容旧存档），输出至 `data_tables/DT_PlayerParameter_PP0026_su47_YF29_M2.json` |

---

## 二、 常用命令速查

### 1. 运行全套脚本单元测试
```powershell
python -m unittest discover -s scripts -p "test_*.py" -v
```

### 2. Blender 5.3.0 导出前一键绑骨体检（成员 A / 成员 B）
```powershell
# 主机身 55 骨体检（自动检测 S_su47.json 做精确姿态比对）
"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup ^
  --python "scripts/blender_rig_check.py" -- --input "path/to/YF29_body.fbx" --skeleton body

# 起落架 46 骨体检
"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup ^
  --python "scripts/blender_rig_check.py" -- --input "path/to/YF29_gear.fbx" --skeleton gear
```
*(注：也可以直接在 Blender 图形界面的 Text Editor 打开 `scripts/blender_rig_check.py` 点击 Run Script，省略 `--input` 时将直接体检当前打开的场景。)*

### 3. `UAssetGUI` JSON 离线改表 & Cook 资产质检（成员 B）
```powershell
# 1) 离线改完 DT_PlayerParameter JSON 后，与原版对照校验 + 打印改动清单
python scripts/uasset_json_check.py edited_DT_Param.json --baseline raw_extracts/json_refs/DT_Param_su47.json

# 2) 校验 Cook 后 SkeletalMesh 的 55 骨 RefBonePose 误差（< 0.01 cm / < 0.01 deg）
python scripts/uasset_json_check.py SK_PP0026_su47.json --gt-skeleton raw_extracts/json_refs/S_su47.json

# 3) 批量校验贴图/材质实例 JSON（严格检查 UDIM VT=True 与 _NO PF_BC7）
python scripts/uasset_json_check.py path/to/audit_json_dir/ --udim-strict
```

### 4. 纯净打包
```powershell
# M1 仅白模（隔离 staged_legacy 中的 M0 超速表）
python scripts/pack_mod.py --no-legacy

# M0 / M2 纯数据表
python scripts/pack_mod.py --no-cook

# 完整混合打包（Cook 模型/材质 + staged_legacy 数据表）
python scripts/pack_mod.py
```

---

## 三、 脚本编写硬约束（Agent 必读）
1. **严禁硬编码 Steam 游戏安装路径**（成员 B 本地无游戏本体），所有机器相关路径统一由被 `.gitignore` 忽略的 `scripts/config.local.json` 或 CLI 参数传入。
2. **严禁开发或包含任何绕过、注入或篡改反作弊（EAC）的逻辑**。
