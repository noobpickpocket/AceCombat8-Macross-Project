# Macross 30 PS3 飞机模型与相关素材（0051_PS3 解包）

从 PS3 游戏《超时空要塞30：联系银河的歌声》（Macross 30, **BLJS10184**）的 PS3 光盘 dump 中解出的飞机模型及相关素材。

## 先看这里

- **完整说明与型号表**：[README_飞机模型清单.md](README_飞机模型清单.md)
- **渲染总览 JPG**：`aircraft_viewer/sheets/`（Fighter / Battroid / Gerwalk 各两张 + 额外飞行器一张）
- **可直接查看的模型（GLB，内嵌 PNG 贴图）**：`aircraft_viewer/glb/`
  - 16 个基础机体 ID × 3 形态（`mb_` = Battroid 人形，`mf_` = Fighter 战机，`mg_` = Gerwalk 半变形） = 48 个
  - 另有 6 个额外飞行器模型（`mf_fpd/g7s/gh0/ghl/gv9/gx9.glb`）
- **54 张渲染预览**：`aircraft_viewer/preview/`
- **原始游戏素材**：`data/ms/<机体ID>/`（原格式 MDL / DDS / ANM / TBL，未转换为 FBX）
- **目录统计表**：[aircraft_catalog.csv](aircraft_catalog.csv)
- **全部原始 MDL 路径与 SHA-256**：[aircraft_model_files.csv](aircraft_model_files.csv)（1,086 个数据行）
- **全部解出文件的 SHA-256 清单**：[_extract_manifest.tsv](_extract_manifest.tsv)（13,971 个文件）
- **解析/导出脚本**：`aircraft_viewer/tools_src/`

## 范围与大小

- 解包文件：**13,971 个 / 2,033,647,669 字节（约 1.89 GiB）**
- 目录：`data/ms`（全部机体 10,315 文件）、`data/addpack`、`data/weapon`、`data/cockpit`、`data/commontexture`、`data/arms`
- 16 个基础机体 ID：`000` VF-0、`010` VF-1、`110` VF-11、`171`/`17e` VF-171 系列、`190` YF-19/VF-19、`210` YF-21、`220` VF-22、`250` VF-25、`270` VF-27、`290` YF-29、`300` YF-30、`305` VF-1S 30 周年涂装（推断）、`510` SV-51、`b61`/`km0` 重炮机（VB-6 / Monster 系，归属推断）
- 额外飞行器：`fpd`、`g7s`、`gh0`、`ghl`、`gv9`、`gx9`（名称/用途仅为外观推断）
- 说明：`305`、`b61`、`km0` 与额外 6 架的名称/用途是推断；其余型号对应有 `mechroom_menu00.ark`、`pack_var.tbl`、模型贴图命名等本地依据。详见完整说明。

## 验证与来源

- 13,971 个文件从原 `pack.idx` 指定的压缩条目重新解码后逐个校验大小与 SHA-256，全部一致；54 个 GLB 均通过 trimesh 加载验证。
- 原目录 `D:\新建文件夹\MC ac8 mod\0051_PS3` 未被修改。
- 原始模型/材质布局参考社区 [GreenTrafficLight/Macross-30-Blender-Addon](https://github.com/GreenTrafficLight/Macross-30-Blender-Addon)；解包、骨架静止姿态、UV 修正、GLB 导出与渲染脚本见 `aircraft_viewer/tools_src/`（脚本内路径为制作机本地路径，供复现参考）。
