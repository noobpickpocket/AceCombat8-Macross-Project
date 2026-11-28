# `.usmap` 获取与导出操作指引（成员 A 执行）

> 依据《项目计划书》§1.4 第 2 条「双渠道获取机制」：① 优先取社区归档库现成 `.usmap`；② 归档未同步时用 UE4SS Dumper 本地自产保底。本文件记录两条渠道的执行状态与操作步骤。

---

## 渠道 ①：GitHub 社区归档（✅ 2026-11-28 已验证匹配本机当前 Build）

- **来源**：`TheNaeem/Unreal-Mappings-Archive` → `Ace Combat 8/` 目录
- **文件名**：`ace 5.4.3-0+UE5-Live.usmap`（引擎构建号 `5.4.3-0+UE5-Live`）
- **归档库最近更新**：2026-11-16
- **本地存放**：`raw_extracts/usmap/ace 5.4.3-0+UE5-Live.usmap`（750 KB，已被 `.gitignore` 屏蔽，不进 Git）
- **完整性校验**：git blob SHA1 = `e771a7750bd0bf7b3c0d4a93f72b95ea7c566c36`，与远端一致；文件头魔数 `C4 30` 为合法 usmap 格式（Zstd 压缩段）
- **匹配性实测（2026-11-28）**：本机游戏为 Steam Build `26002268`（2026-11-02 推送的最新 public 版本）。用 `retoc` + 社区公开 AES Key 提取真实资产后，UAssetGUI 加载本映射成功解析：机体主表 `DT_LiveAircraft`（RowStruct `PlayerPlaneDataTable`，36 行 48 字段全实名）、`DT_WeaponSettings`、`ABP_PlayerPlane_PP0009_su34_Body`，**0 个 Unknown 字段** → 判定渠道①与当前游戏版本匹配。

### 配套事实（2026-11-28 一并查明）

- **Pak 加密状态**：**加密**（容器标志 Compressed | Encrypted | Signed，Oodle 压缩）。AES Key 社区已公开，实测对当前 Build 有效，存放于 `raw_extracts/usmap/aes_key.txt`（不进 Git）。
- **UAssetGUI 版本坑**：`v1.1.0` 稳定版的 `tojson` **不支持直接传映射文件路径**（会静默忽略导致全部 RawExport）；必须把 `.usmap` 复制到 `%LOCALAPPDATA%\UAssetGUI\Mappings\` 后按**不带扩展名的文件名**引用。实验版（experimental-latest）虽支持路径参数，但需要 .NET 10 运行时，成员 A 机器未安装。
- **游戏资产路径根**：`Live/Content/`，机体资产在 `Vehicles/Aircraft/PP/PPxxxx_代号/`，玩家机蓝图在 `Blueprints/Vehicle/Player/Plane/PPxxxx_代号/`。
- **retoc**：`v0.1.5`，首次解包会自动下载 `oo2core_9_win64.dll`（需联网一次）。

### 成员 A 侧已完成 / 待办

- ✅ UE4SS v3.0.1 已装（`bUseUObjectArrayCache=false` 已配好），IoStoreLoaderMod 已就位
- ✅ AES Key 与 `.usmap` 均已验证可用
- ⏳ 用 FModel 配好 AES + 本 `.usmap` 走一遍浏览流程（GUI 操作，需人工点一遍）

### 版本核对（每次游戏更新后重做）

1. 对照 Steam 的 **Build ID** 与 `docs/baseline.md` 记录值（当前 `26002268`）；exe 无版本资源（Denuvo 加壳），不必查文件属性；
2. 用 `UAssetGUI` 加载本归档 `.usmap` 打开任一原版 DataTable（如 `Live/Content/Datatables/Player/DT_LiveAircraft.uasset`）：能完整读出属性名即版本匹配；若大面积显示 `Unknown`/退化为 RawExport，说明游戏补丁已超前于归档 → 立即走渠道 ② 自产；
3. 同时验证 AES Key 是否仍有效（`retoc info` 能读出容器信息即有效）。

---

## 渠道 ②：UE4SS 本地自产导出（保底方案，操作步骤）

适用场景：游戏刚更新补丁、归档库尚未同步，或渠道 ① 验证不通过。

### 1. 安装准备

- 下载 **RE-UE4SS 最新实验版（Experimental / zDEV 构建）**——已知问题：UE 5.4 游戏用稳定版生成 usmap 时常见 `FText::FText not found` 扫描超时，实验版已修复适配。
- 解压到游戏二进制目录（即游戏 `.exe` 同级的 `Win64` 目录内），注入器为 `dwmapi.dll`。

### 2. 配置 `UE4SS-settings.ini`

```ini
bUseUObjectArrayCache = false
MajorVersion = 5
MinorVersion = 4
ConsoleEnabled = 1
GuiConsoleEnabled = 1
GuiConsoleVisible = 1
```

### 3. 导出步骤

1. 以**离线/单机**状态启动游戏，等加载到主菜单；
2. 切到 UE4SS 窗口 → **Dumpers** 选项卡 → 点击 **Generate .usmap file**；
3. 在 **Console** 选项卡确认输出成功（通常瞬间完成）；
4. 在游戏 `.exe` 旁找到生成的 `Mappings.usmap`；
5. 重命名为 `ace_<exe文件版本>_<YYYY-MM-DD>_local.usmap`，复制到 `raw_extracts/usmap/` 并通过 Syncthing 发给成员 B；
6. 将来源与日期登记进 `docs/baseline.md`。

### 4. 排障速查

| 症状 | 处置 |
| :--- | :--- |
| 生成按钮/快捷键无响应 | 确认 UE4SS 成功注入进程；核对 `settings.ini`；查看 UE4SS 日志 |
| 日志报 `scan timeout` / `FText::FText not found` | 换用最新实验版（zDEV）；稳定版对 UE 5.4 签名适配不全 |
| 未生成文件 | 检查输出目录写入权限、磁盘空间、杀毒软件拦截 |
| 日常不用时禁用 UE4SS | 将 `dwmapi.dll` 改名即可，避免常驻注入 |

### 5. 安全红线（遵守计划书 §六）

- 导出全程**仅限单机离线**，严禁挂载 UE4SS / 任何 Mod 连接线上多人模式；
- 强烈建议使用与主力联机账号分离的独立 Steam 账号测试；
- 本项目**不开发、不修改、不分发**任何 EAC 绕过工具；UE4SS 按社区公开方案原样使用。

---

## 验收标准（对应 `baseline.md` 第四节核对单）

- [x] `.usmap` 已放入 `raw_extracts/usmap/`，AI 已在成员 A 机器用 `UAssetGUI` 实测解析成功（渠道①通过）；待成员 B 收到包后复核
- [x] `docs/baseline.md` 第一节「`.usmap` 来源与生成日期」已填写实际值
