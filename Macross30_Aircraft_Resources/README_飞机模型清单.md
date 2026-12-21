# Macross 30（BLJS10184）飞机模型与相关素材——解包结果
来源：`D:\新建文件夹\MC ac8 mod\0051_PS3`（PS3 光盘文件夹式 dump）。本目录是只读解包副本，原目录未被修改。
已解出 **13,971** 个文件、**2,033,647,669 字节（约 1.89 GiB）**：`data/ms`（全部机体，1,488.9 MiB）、`data/addpack`（91.6 MiB）、`data/weapon`（71.7 MiB）、`data/cockpit`（274.7 MiB）、`data/commontexture`、`data/arms`。全部解码校验通过，无未知压缩格式或错误。
## 1. 飞机模型在哪里
原始（未修改）模型在 `data\ms\<编号>\`。游戏文件命名规则：`mf_*.mdl` = **Fighter 战机形态**，`mb_*.mdl` = **Battroid 人形形态**，`mg_*.mdl` = **Gerwalk 半变形形态**。`gb_ / gf_ / gg_` 是与 `mb/mf/mg` 并行的另一组展示变体：14 个带 g 变体的系列中，13 个的 `gf_` 相对 `mf_` 多出起落架/轮胎部件帧（如 `f_gear_parts*`、`f_tire`）及 `*tire*.dds`，`km0/gf` 例外；`gb_/gg_` 与 `mb/mg` 的帧结构相同，未见新增起落架部件，差异主要是贴图/配色/部件。“g 变体用于地面展示”是依据这些特征作出的合理推断。`*_*.anm` 是各形态的骨骼动画；`*.dds` 是贴图，`*_n.dds` 通常为法线贴图、`*_s.dds` 通常为高光/遮罩贴图；`*.tbl` 是对应模型/动画表；`*_var.tbl` 是涂装变体表。
> 模型文件的实际格式是 `HLDM`，内部有 `MTRH/MTRL`（材质）、`TEX`（贴图名）、`FRAH/ESKL`（骨架）、`GMH2`（网格）、`ATMH`（部件-材质-骨骼绑定）等块。
### 主要战机系列（16 个基础模型 ID，按目录编号；下表 14 行，其中两行合并了同系列目录）
| 系列 | 目录 `data\ms\` | 文件数 | MiB | mb/mf/mg | gb/gf/gg | DDS | ANM | 机库名称线索 |
|---|---|---:|---:|---|---|---:|---:|---|
| VF-0 系列（Phoenix） | 000 | 538 | 117.1 | 18/18/18 | 17/17/17 | 91 | 309 | vf0d / vf0a / vf0a_sin / vf0s / vf0s_focker |
| VF-1 系列（Valkyrie） | 010 | 666 | 159.0 | 28/28/28 | 26/26/26 | 112 | 296 | vf1a / vf1a_skull / vf1j / vf1j_skull / vf1s / vf1s_hikaru / vf1s_skull |
| VF-11 系列（Thunderbolt） | 110 | 479 | 79.8 | 13/13/13 | 12/12/12 | 75 | 303 | vf11b / vf11b_isamu / vf11c / vf11c_mina |
| VF-171 系列（Nightmare Plus） | 171, 17e | 1303 | 108.4 | 15/15/15 | 13/13/13 | 120 | 1067 | vf171 / vf171ex / rvf171 / vf171ex_ganes |
| YF-19 / VF-19 系列 | 190 | 1131 | 103.6 | 21/21/21 | 19/19/19 | 89 | 877 | yf19 / yf19_isamu / vf19a_raven / vf19a_aisha / vf19f / vf19s / vf19kai |
| YF-21 系列 | 210 | 411 | 41.5 | 6/6/6 | 6/6/6 | 33 | 329 | yf21 / yf21_guldo |
| VF-22 系列（Sturmvogel II） | 220 | 523 | 90.3 | 14/14/14 | 13/13/13 | 73 | 330 | vf22 / vf22s / vf22s_max / vf22s_miria / vf22s_gamrin |
| VF-25 系列（Messiah） | 250 | 990 | 175.3 | 23/23/23 | 21/21/21 | 185 | 609 | yf25 / vf25a / vf25f / vf25g / rvf25 / vf25s / vf25s_ozuma |
| VF-27 系列（Lucifer） | 270 | 451 | 85.7 | 13/13/13 | 12/12/12 | 71 | 279 | vf27beta / vf27ganma / vf27ganma_brera / vf27ganma_may |
| YF-29 系列（Durandal） | 290 | 540 | 88.2 | 11/11/11 | 11/11/11 | 115 | 322 | yf29 / yf29_alto / yf29_ozuma / yf29_isamu / yf29_rod |
| YF-30 系列（Chronos） | 300 | 316 | 33.7 | 5/5/5 | 5/5/5 | 26 | 253 | yf30 |
| VF-1S 30 周年特别涂装（305，名称/归属为推断） | 305 | 298 | 6.3 | 1/1/1 | 0/0/0 | 10 | 282 | vf1s_30th（据机库名称表与贴图推断） |
| SV-51 系列 | 510 | 460 | 69.7 | 13/13/13 | 12/12/12 | 72 | 287 | sv51alpha / sv51ganma / sv51fganma_nora / sv51fganma_ivan |
| 重型可变轰炸机／重炮机（b61、km0；型号归属为推断） | b61, km0 | 351 | 34.6 | 6/6/6 | 5/5/5 | 34 | 271 | vb6（机库列表）；另有 Monster 图标 |

说明：计数为该目录内所有机体编号/涂装变体的文件；并非只有基础机。上表的机库名称线索来自 `data/cockpit/.../mechroom_menu00.ark` 中的 `vf0d…yf30` 字符串、`data/addpack/pack_var.tbl` 的日文注释、以及模型自带贴图命名。VF-1 目录另有 `mb013_color.mdl`、VF-22 目录另有 `mb221_color.mdl`，二者为特殊颜色变体，未计入标准形态计数，但已收进 `aircraft_model_files.csv`。

各系列备注：
- **VF-0 系列（Phoenix）**：mf_000 的白底骷髅涂装与 VF-0S Roy Focker 机一致；同目录含 18 个机体编号及 3 组 *_var.tbl 涂装组。
- **VF-1 系列（Valkyrie）**：data/addpack/pack_var.tbl 的注释直接列明 vf-1a/j/s 各涂装对应编号（如 010=vf-1s スカル黄）。
- **VF-11 系列（Thunderbolt）**：pack_var.tbl 注释把 11a/11c/11d 等标为 vf11b，11i/112 标为 vf11c。
- **VF-171 系列（Nightmare Plus）**：171/ 为 VF-171 常规组；17e/ 的贴图和材质前缀为 mb171e，渲染呈白底红黑条 VF-171EX 涂装。
- **YF-19 / VF-19 系列**：190–19o 共 21 个机体编号；mf_190 默认涂装为米白色 YF-19，带前掠翼。
- **YF-21 系列**：210–21e 共 6 个机体编号；mf_210 渲染为蓝色 YF-21。
- **VF-22 系列（Sturmvogel II）**：220–22j 共 14 个机体编号；mf_220 渲染为灰色 VF-22。
- **VF-25 系列（Messiah）**：全目录 23 个编号：250–25o 共 22 个（250,252,253,254,255,257,258,25a–25o），另有 25p 痛机；addpack 另有 251/256/25T 装甲包。
- **VF-27 系列（Lucifer）**：270–27j 共 13 个机体编号；mf_270 默认渲染为洋红 VF-27。
- **YF-29 系列（Durandal）**：290–29f 共 11 个机体编号；mf_290 默认红白涂装。
- **YF-30 系列（Chronos）**：300–304 共 5 个机体编号/涂装；mf_300 为白、红、黑涂装。
- **VF-1S 30 周年特别涂装（305，名称/归属为推断）**：只有 1 套 mb/mf/mg；贴图带 SMS 030 与 mb_300_dm 深青色涂装，机库列表中另有 vf1s_30th 名称。
- **SV-51 系列**：510–51j 共 13 个机体编号；mf_510 为灰白迷彩 SV-51 构型，双发双垂尾，机头带黄色座舱盖。
- **重型可变轰炸机／重炮机（b61、km0；型号归属为推断）**：两套外观近似的重炮机模型，但网格/部件不完全相同（如 mb_b61 为 20,490 顶点/14,596 三角面，mb_km0 为 21,138/15,104，包围盒尺寸也不同），贴图与配色不同。外观与 VB-6 König Monster 系一致；机库列表只直接给出 vb6 与 Monster 图标，b61/km0 的逐一名称对应未在本地文本表确认。

### 另外 6 个额外飞行器模型（非主战机序列；名称/用途仅为外观推断）
| ID | 内容（按渲染外观描述，非游戏内官方名称） | 文件数 | MiB | 预览 |
|---|---|---:|---:|---|
| `fpd` | 绿色单座机（外观像训练/侦察机，用途未确认） | 6 | 0.7 | `aircraft_viewer/preview/mf_fpd_hero.png` |
| `g7s` | 灰蓝双发战斗机（外观判断） | 14 | 1.3 | `aircraft_viewer/preview/mf_g7s_hero.png` |
| `gh0` | 灰色飞翼机（外观像无人机） | 8 | 0.9 | `aircraft_viewer/preview/mf_gh0_hero.png` |
| `ghl` | 灰色双发机（外观像无人机） | 9 | 0.8 | `aircraft_viewer/preview/mf_ghl_hero.png` |
| `gv9` | 红白飞行器（贴图前缀 wegv9；外观像无人机，疑似 Ghost V-9） | 5 | 0.6 | `aircraft_viewer/preview/mf_gv9_hero.png` |
| `gx9` | 红色飞行器（贴图名含 x9；外观像无人机，疑似 Ghost X-9） | 8 | 0.7 | `aircraft_viewer/preview/mf_gx9_hero.png` |

这 6 个只渲染/转换了 `mf_*` 战机形态；原始完整素材仍在 `data\ms\<ID>\`。`g7s` 目录实际有 `mf_g7s.mdl` 与 `mf_g7h.mdl` 两个 MDL，这里只转换/渲染了前者（两者都收入 `aircraft_model_files.csv`）。“无人机/训练机/Ghost”等均是按外形或贴图前缀的推断，本地文本只直接出现 `x9`、`gv9` 等前缀。`data\ms` 其余目录为敌机/怪兽/舰船/人物/测试模型（如 `mac`,`maq`,`rg0`,`znt`,`qr0`,`vbf`,`vmt` 等），也已经原样解出。

## 2. 可直接查看的模型（GLB）与渲染图
- `aircraft_viewer\glb\`：**54 个 GLB** = 16 个基础机体 ID × 3 形态（mb/mf/mg，共48） + 6 个额外飞行器（mf）。GLB 内嵌 PNG 贴图，已应用骨架静止姿态变换、修正 glTF 的 V 方向。全部 54 个已用 trimesh 逐个加载验证；它是标准 glTF 2.0 二进制，可用支持 GLB 的查看器打开（未逐一实测 Windows 3D 查看器/Blender/在线查看器）。
- 这是静态展示版本：没有把骨骼动画、变形过程动画和全部材质参数写进 GLB。要改游戏/做 mod，请以 `data\ms` 下原始 MDL/DDS/TBL/ANM 为准。
- `aircraft_viewer\preview\`：54 张软件纹理渲染图（`*_hero.png`）：48 张主力形态为 1000×750，6 张额外飞行器为 800×600；由本目录内 GLB 直接渲染，不是游戏截图。
- `aircraft_viewer\sheets\`：3 形态对照总览 JPG。
- `aircraft_model_files.csv`：**全部飞机相关 MDL 原始文件**的 ID、形态、相对路径、大小与 SHA-256（1,086 行 = 16 个主系列 1,079 个 .mdl（含2个特殊颜色变体） + 额外6个飞行器目录的 7 个 .mdl）。
- `_extract_manifest.tsv`：全部 13,971 个已解出文件的来源包、内部偏移、压缩方式、大小、SHA-256。

### 16 个基础机 ID 对应的 GLB（每个 ID 的 mb/mf/mg 三种形态）
```
000: aircraft_viewer/glb/mb_000.glb  |  mf_000.glb  |  mg_000.glb
010: aircraft_viewer/glb/mb_010.glb  |  mf_010.glb  |  mg_010.glb
110: aircraft_viewer/glb/mb_110.glb  |  mf_110.glb  |  mg_110.glb
171: aircraft_viewer/glb/mb_171.glb  |  mf_171.glb  |  mg_171.glb
17e: aircraft_viewer/glb/mb_17e.glb  |  mf_17e.glb  |  mg_17e.glb
190: aircraft_viewer/glb/mb_190.glb  |  mf_190.glb  |  mg_190.glb
210: aircraft_viewer/glb/mb_210.glb  |  mf_210.glb  |  mg_210.glb
220: aircraft_viewer/glb/mb_220.glb  |  mf_220.glb  |  mg_220.glb
250: aircraft_viewer/glb/mb_250.glb  |  mf_250.glb  |  mg_250.glb
270: aircraft_viewer/glb/mb_270.glb  |  mf_270.glb  |  mg_270.glb
290: aircraft_viewer/glb/mb_290.glb  |  mf_290.glb  |  mg_290.glb
300: aircraft_viewer/glb/mb_300.glb  |  mf_300.glb  |  mg_300.glb
305: aircraft_viewer/glb/mb_305.glb  |  mf_305.glb  |  mg_305.glb
510: aircraft_viewer/glb/mb_510.glb  |  mf_510.glb  |  mg_510.glb
b61: aircraft_viewer/glb/mb_b61.glb  |  mf_b61.glb  |  mg_b61.glb
km0: aircraft_viewer/glb/mb_km0.glb  |  mf_km0.glb  |  mg_km0.glb

```
GLB 文件名中的 ID 与原始目录一一对应；同一系列的其它涂装/子型号只有原始 MDL，没有全部转为 GLB。

## 3. 相关素材
- `data/ms/<ID>/`：战机本体各形态 MDL、全部 DDS（含 * _n / _s / 标记贴图）、ANM 骨骼动画、TBL 模型/动画表、涂装变体表。
- `data/addpack/`：战机背包、装甲包、外挂部件（`000/010/110/171/190/210/251/256/25T/270/29Y/510/B61`，91.6 MiB）；`data/addpack/pack_var.tbl` 是挂载涂装与主模型的映射。
- `data/weapon/`：炮、枪舱、导弹、反应弹等 91 个武器模型（356 文件，71.7 MiB）。
- `data/cockpit/`：HUD、座舱、仪表/面板贴图与 gfp 等（1011 文件，274.7 MiB）。
- `data/commontexture/`：公共环境贴图 `cmn_envmap00/01`、`cmn_iblmap00/01`。

## 4. 解包/验证信息
- 索引 `pack.idx`：`PIDX0` 小端格式，9 个 pack，316 个目录记录，59,906 个文件记录（其中我们提取了飞机相关的 13,971 个）。
- 压缩：zlib（10,381 个）、`segs` 分块 deflate（2,922 个）、未压缩（668 个）；全部解出且每个文件重新读盘核对 SHA-256 与大小。
- 全部 54 个 GLB 用 trimesh 独立加载成功（48 个主力 = 16×3）。48 张形态预览均逐一目视核查完整（人形/战机/半变形形态正确）。
- 原目录 `D:\新建文件夹\MC ac8 mod\0051_PS3` 未被写入；所有新文件均在 `0051_PS3_unpacked`。
- 脚本在 `aircraft_viewer/tools_src/`，核心解析参考社区 GreenTrafficLight/Macross-30-Blender-Addon（GMH2/GMPT 顶点布局与 MTRH 材质布局），并补做了骨架静止姿态、UV 修正、压缩解包与 GLB 导出。
