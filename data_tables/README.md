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
