# AC8 YF-29 Durandal Mod

将《超时空要塞F》（*Macross Frontier*）剧场版登场的 **YF-29 杜兰达尔（Durandal）** 添加至 PC（Steam）版 **《皇牌空战8：希孚之翼》（*Ace Combat 8: Wings of Theve*）** 的双人协作模组开发仓库。

---

## 📌 核心导航（开工必读）

* **[YF-29 飞行模型 19 · 四喷口变速尾焰](./docs/YF29_GF_19/README.md)** 查看 12.5 秒演示、喷瓣与机身细节对比，以及起落架和背炮的动作检查。

* **[YF-29 机身与枪身法线 17](./docs/YF29_HD_17/README.md)** 机身、副引擎与枪身加入切线空间法线，附 6 组近景对比和三形态检查记录。

* **[YF-29 机翼涂装校正 16](./docs/YF29_HD_16/README.md)** 重绘两翼标记、队徽与 SMS 007 编号，提供三版同机位对照和离线滑动预览。

* **[YF-29 高清外观 15](./docs/YF29_HD_15/README.md)** 副引擎圆弧修整、高清贴图和 UV 线稿，附同机位对比、重建脚本与三形态验证结果。

* **[战斗机座舱 14](./docs/Cockpit_14/README.md)** 左右握持位置对齐，右杆采用黑色支座、原有机械转轴和可动波纹防尘套。附近景对照与离线环视。

* **[战斗机座舱 10](./docs/Cockpit_10/README.md)** 重做两侧舱壁、格栅和前拱框连接处，移除人物，保留蓝色主仪表。附 25 秒环视视频和离线预览，按 6 看侧壁、按 7 看前框。

* **[战斗机座舱 09](./docs/Cockpit_09/README.md)** 重建实体舱壁、左油门与右操纵杆，沿用原版蓝色主仪表。可在离线环视中切换驾驶员与空座，附 18.5 秒演示和 Blender 源脚本。

* **[第一人称全景座舱 07](./docs/Cockpit_07/README.md)** 提供可拖动的离线 360° 环视、18.5 秒环幕点亮演示、Blender 重建脚本和 AC8 座舱材质接入说明。

* **[背部双炮 06](./docs/YF29_TWIN_CANNON_06.md)** 展示 F、G、B 三种形态的双炮升降与回转，附 10 秒演示、手动控制方法和炮口挂点说明。

* **[GERWALK → Battroid 05 空中变形研究](./docs/YF29_BATTROID_05.md)** 包含 8 秒原速与五倍慢放样片、四帧对照和双手握枪近景。可用配套脚本在本地重建并逐帧检查动作。

* **[GERWALK → Battroid 04](./docs/YF29_BATTROID_04.md)** 包含 6 秒持枪变形、约 14 秒三形态连播、原件绑定说明与逐帧检查结果。

* **[GERWALK 03 原脚掌着地与右手持枪](./docs/YF29_GERWALK_03.md)** 包含 8 秒样片、脚掌和握枪近景、绑定说明及逐帧检查结果。

* **[GERWALK 02 悬停姿态调整](./docs/YF29_GERWALK_02.md)** 包含新版样片、双腿外展与双腕校正的正面对照图及复现步骤。

* **[Fighter → GERWALK 动作研究 01](./docs/YF29_GERWALK_01.md)** 包含 6 秒变形样片、Blender 复现步骤、逐帧验收结果和 Battroid 拆件建议。

* **[项目计划书.md](./项目计划书.md)**：**最高协作基准（人类成员与 AI Agent 接手任务前必读）**，涵盖 V1.0/V1.1 范围边界、非对称双人分工、占位资产三件套原则、五阶段 SOP、止损预案与合规红线。
* **[docs/baseline.md](./docs/baseline.md)**：游戏 Steam Build ID、`UE 5.4.4`、`UE4SS`、`IoStoreLoaderMod`、`.usmap` 基线记录表与阶段 0 一次性提取核对单。
* **[docs/skeleton_and_socket_spec.md](./docs/skeleton_and_socket_spec.md)**：原版基底机骨骼层级与 Socket 归属契约表。
* **[docs/material_spec.md](./docs/material_spec.md)**：占位母材质排除清单、贴图混合通道（`MREC`/`ORM`）实测定义表与翼尖内焰参数表。
* **[docs/test_checklist_template.md](./docs/test_checklist_template.md)**：M0 ~ M4 各里程碑实机联调验收检查单。
* **[scripts/README.md](./scripts/README.md)**：待阶段 0 解包拿到真实数据后按需编写的自动化防呆脚本清单（一键纯净打包拦截脚本、Blender 刚体绑定质检脚本）。
* **[ue5_dummy_project/README.md](./ue5_dummy_project/README.md)**：成员 B 本地 **Unreal Engine 5.4.4** 空白壳工程与占位资产配置说明。

---

## 🗂️ 仓库目录结构

```text
.
├── docs/                       # [Git 追踪] 基线档案、骨骼/Socket/材质契约表、测试检查单与调研记录
├── scripts/                    # [Git 追踪] 自动化打包拦截与 Blender 质检脚本目录（阶段 1/3 按真数据编写）
├── data_tables/                # [Git 追踪] UAssetGUI(配 .usmap) 导出的 JSON 数据修改稿与 UE4SS 配置
├── ue5_dummy_project/          # [部分追踪] UE 5.4.4 空白壳工程说明与轻量配置（缓存与Saved已忽略）
├── raw_extracts/               # [Git 忽略] 本地存放 FModel 原版提取包、.usmap 与社区 Mod 拆包学习样本
├── art_source/                 # [Git 忽略] 本地/网盘存放 Blender (.blend)、Substance (.spp) 与 4K 源贴图
├── dist/                       # [Git 忽略] 编译输出的纯净 99_YF29_Durandal_P.pak/.utoc/.ucas 三件套
├── .gitignore                  # 屏蔽本地游戏提取物、大体积源文件、UE 缓存与私有路径配置
└── 项目计划书.md                # 项目总纲（修订版 r3）
```

---

## ⚠️ 安全与版权声明

1. **版权与商用素材使用声明**：YF-29 杜兰达尔及相关角色/设定版权归属 **Big West / Macross** 及相关权利方，《皇牌空战8》相关权利归属 **Bandai Namco Entertainment**。本项目为纯非商业免费同人二创，**不设任何付费墙、赞助抢先体验或打赏解锁**。**目前本仓库使用了部分商用素材（仅用于同人二创与技术学习交流，不用于任何商业用途）；若版权方给予警告或提出移除要求，维护者将第一时间清除仓库中的相关内容。**
2. **反作弊与测试安全**：本仓库不开发、不修改、不分发任何反作弊（EAC）绕过工具。本地实机测试请务必在离线单机环境下进行，切勿挂载任何 Mod 文件进入线上多人联机模式。
