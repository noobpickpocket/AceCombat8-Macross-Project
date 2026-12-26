# AceCombat8-Macross-Project

[Shooting Insight 机体模型](Macross_Shooting_Insight_Aircraft_Resources/) · [两作瞄准界面与武器音效](Macross_HUD_SFX/)

拿来搓一些 AC8 的模组用的仓库，基本上是以超时空要塞为主。本仓库为开源项目分享，接受一切公开资料且最终成品不会用于商用。

## AC8 YF-29 Durandal Mod

将《超时空要塞F》（*Macross Frontier*）剧场版登场的 **YF-29 杜兰达尔（Durandal）** 添加至 PC（Steam）版 **《皇牌空战8：希孚之翼》（*Ace Combat 8: Wings of Theve*）** 的双人协作模组开发仓库。

---

## 📌 核心导航（开工必读）

* **[项目计划书.md](./项目计划书.md)**：**最高协作基准（人类成员与 AI Agent 接手任务前必读）**，涵盖 V1.0/V1.1 范围边界、非对称双人分工、占位资产三件套原则、五阶段 SOP、止损预案与合规红线。
* **[docs/baseline.md](./docs/baseline.md)**：游戏 Steam Build ID、`UE 5.4.4`、`UE4SS`、`IoStoreLoaderMod`、`.usmap` 基线记录表与阶段 0 一次性提取核对单。
* **[docs/skeleton_and_socket_spec.md](./docs/skeleton_and_socket_spec.md)**：原版基底机骨骼层级与 Socket 归属契约表。
* **[docs/material_spec.md](./docs/material_spec.md)**：占位母材质排除清单、贴图混合通道（`MREC`/`ORM`）实测定义表与翼尖内焰参数表。
* **[docs/test_checklist_template.md](./docs/test_checklist_template.md)**：M0 ~ M4 各里程碑实机联调验收检查单。
* **[docs/AC8_伤害计算与武器系统逆向手册.md](./docs/AC8_伤害计算与武器系统逆向手册.md)**：AC8 伤害公式（含 `AntiShipDamageRate` 百分比制实证、机种隐藏倍率、敌方真实 HP 表）、`DT_WeaponSettings` 防覆写、小写 `pitch` 炮台与 EML 载机速度抵消、UE4SS 零卡顿与 3-SPW 预绑定等可复用逆向规范。
* **[scripts/README.md](./scripts/README.md)**：待阶段 0 解包拿到真实数据后按需编写的自动化防呆脚本清单（一键纯净打包拦截脚本、Blender 刚体绑定质检脚本）。
* **[ue5_dummy_project/README.md](./ue5_dummy_project/README.md)**：成员 B 本地 **Unreal Engine 5.4.4** 空白壳工程与占位资产配置说明。

---

## 🗂️ 仓库目录结构

```text
.
├── Macross30_Aircraft_Resources/ # [Git 追踪] Macross 30 机体解包资源、目录索引与 GLB 预览工具
├── YF29_Durandal/                # [Git 追踪] YF-29 杜兰达尔模型、变形动画与座舱预览资源
├── YF29_Resources/               # [Git 追踪] YF-29 解包补充资产与音频资源
├── docs/                         # [Git 追踪] 基线档案、骨骼/Socket/材质契约表、测试检查单与调研记录
├── scripts/                      # [Git 追踪] 自动化打包拦截与 Blender 质检脚本目录（阶段 1/3 按真数据编写）
├── data_tables/                  # [Git 追踪] UAssetGUI(配 .usmap) 导出的 JSON 数据修改稿与 UE4SS 配置
├── ue4ss_mods/                   # [Git 追踪] UE4SS Lua 武器系统与运行时模组脚本
├── ue5_dummy_project/            # [部分追踪] UE 5.4.4 空白壳工程说明与轻量配置（缓存与Saved已忽略）
├── raw_extracts/                 # [Git 忽略] 本地存放 FModel 原版提取包、.usmap 与社区 Mod 拆包学习样本
├── art_source/                   # [Git 忽略] 本地/网盘存放 Blender (.blend)、Substance (.spp) 与 4K 源贴图
├── dist/                         # [Git 忽略] 编译输出的纯净 99_YF29_Durandal_P.pak/.utoc/.ucas 三件套
├── .gitignore                    # 屏蔽本地游戏提取物、大体积源文件、UE 缓存与私有路径配置
└── 项目计划书.md                  # 项目总纲（修订版 r3）
```

---

## ⚠️ 安全与版权声明

1. **版权与商用素材使用声明**：YF-29 杜兰达尔及相关角色/设定版权归属 **Big West / Macross** 及相关权利方，《皇牌空战8》相关权利归属 **Bandai Namco Entertainment**。本项目为纯非商业免费同人二创，**不设任何付费墙、赞助抢先体验或打赏解锁**。**目前本仓库使用了部分商用素材（仅用于同人二创与技术学习交流，不用于任何商业用途）；若版权方给予警告或提出移除要求，维护者将第一时间清除仓库中的相关内容。**
2. **反作弊与测试安全**：本仓库不开发、不修改、不分发任何反作弊（EAC）绕过工具。本地实机测试请务必在离线单机环境下进行，切勿挂载任何 Mod 文件进入线上多人联机模式。
