# -*- coding: utf-8 -*-
"""Build the Chinese catalog/readme for the Macross 30 aircraft extraction."""
import os, re, json, csv, shutil, collections

OUT = r"D:\新建文件夹\MC ac8 mod\0051_PS3_unpacked"
VIEW = os.path.join(OUT, "aircraft_viewer")
SHEETS = os.path.join(VIEW, "sheets")
ANALYSIS = r"C:\sky\macross30\analysis"
os.makedirs(SHEETS, exist_ok=True)

FAMILIES = [
    dict(key="VF-0", title="VF-0 系列（Phoenix）", ids=["000"],
         roster="vf0d / vf0a / vf0a_sin / vf0s / vf0s_focker",
         note="mf_000 的白底骷髅涂装与 VF-0S Roy Focker 机一致；同目录含 18 个机体编号及 3 组 *_var.tbl 涂装组。"),
    dict(key="VF-1", title="VF-1 系列（Valkyrie）", ids=["010"],
         roster="vf1a / vf1a_skull / vf1j / vf1j_skull / vf1s / vf1s_hikaru / vf1s_skull",
         note="data/addpack/pack_var.tbl 的注释直接列明 vf-1a/j/s 各涂装对应编号（如 010=vf-1s スカル黄）。"),
    dict(key="VF-11", title="VF-11 系列（Thunderbolt）", ids=["110"],
         roster="vf11b / vf11b_isamu / vf11c / vf11c_mina",
         note="pack_var.tbl 注释把 11a/11c/11d 等标为 vf11b，11i/112 标为 vf11c。"),
    dict(key="VF-171", title="VF-171 系列（Nightmare Plus）", ids=["171", "17e"],
         roster="vf171 / vf171ex / rvf171 / vf171ex_ganes",
         note="171/ 为 VF-171 常规组；17e/ 的贴图和材质前缀为 mb171e，渲染呈白底红黑条 VF-171EX 涂装。"),
    dict(key="YF-19_VF-19", title="YF-19 / VF-19 系列", ids=["190"],
         roster="yf19 / yf19_isamu / vf19a_raven / vf19a_aisha / vf19f / vf19s / vf19kai",
         note="190–19o 共 21 个机体编号；mf_190 默认涂装为米白色 YF-19，带前掠翼。"),
    dict(key="YF-21", title="YF-21 系列", ids=["210"],
         roster="yf21 / yf21_guldo",
         note="210–21e 共 6 个机体编号；mf_210 渲染为蓝色 YF-21。"),
    dict(key="VF-22", title="VF-22 系列（Sturmvogel II）", ids=["220"],
         roster="vf22 / vf22s / vf22s_max / vf22s_miria / vf22s_gamrin",
         note="220–22j 共 14 个机体编号；mf_220 渲染为灰色 VF-22。"),
    dict(key="VF-25", title="VF-25 系列（Messiah）", ids=["250"],
         roster="yf25 / vf25a / vf25f / vf25g / rvf25 / vf25s / vf25s_ozuma",
         note="全目录 23 个编号：250–25o 共 22 个（250,252,253,254,255,257,258,25a–25o），另有 25p 痛机；addpack 另有 251/256/25T 装甲包。"),
    dict(key="VF-27", title="VF-27 系列（Lucifer）", ids=["270"],
         roster="vf27beta / vf27ganma / vf27ganma_brera / vf27ganma_may",
         note="270–27j 共 13 个机体编号；mf_270 默认渲染为洋红 VF-27。"),
    dict(key="YF-29", title="YF-29 系列（Durandal）", ids=["290"],
         roster="yf29 / yf29_alto / yf29_ozuma / yf29_isamu / yf29_rod",
         note="290–29f 共 11 个机体编号；mf_290 默认红白涂装。"),
    dict(key="YF-30", title="YF-30 系列（Chronos）", ids=["300"],
         roster="yf30",
         note="300–304 共 5 个机体编号/涂装；mf_300 为白、红、黑涂装。"),
    dict(key="VF-1S_30th", title="VF-1S 30 周年特别涂装（305，名称/归属为推断）", ids=["305"],
         roster="vf1s_30th（据机库名称表与贴图推断）",
         note="只有 1 套 mb/mf/mg；贴图带 SMS 030 与 mb_300_dm 深青色涂装，机库列表中另有 vf1s_30th 名称。"),
    dict(key="SV-51", title="SV-51 系列", ids=["510"],
         roster="sv51alpha / sv51ganma / sv51fganma_nora / sv51fganma_ivan",
         note="510–51j 共 13 个机体编号；mf_510 为灰白迷彩 SV-51 构型，双发双垂尾，机头带黄色座舱盖。"),
    dict(key="VB-6_Monster", title="重型可变轰炸机／重炮机（b61、km0；型号归属为推断）", ids=["b61", "km0"],
         roster="vb6（机库列表）；另有 Monster 图标",
         note="两套外观近似的重炮机模型，但网格/部件不完全相同（如 mb_b61 为 20,490 顶点/14,596 三角面，mb_km0 为 21,138/15,104，包围盒尺寸也不同），贴图与配色不同。外观与 VB-6 König Monster 系一致；机库列表只直接给出 vb6 与 Monster 图标，b61/km0 的逐一名称对应未在本地文本表确认。"),
]
PREFIX = ["mb", "mf", "mg", "gb", "gf", "gg"]
EXTRA = [("fpd", "绿色单座机（外观像训练/侦察机，用途未确认）"), ("g7s", "灰蓝双发战斗机（外观判断）"), ("gh0", "灰色飞翼机（外观像无人机）"),
         ("ghl", "灰色双发机（外观像无人机）"), ("gv9", "红白飞行器（贴图前缀 wegv9；外观像无人机，疑似 Ghost V-9）"),
         ("gx9", "红色飞行器（贴图名含 x9；外观像无人机，疑似 Ghost X-9）")]

def files_of(ids):
    out = []
    for pid in ids:
        d = os.path.join(OUT, "data", "ms", pid)
        for root, _, fs in os.walk(d):
            for f in fs: out.append(os.path.join(root, f))
    return out

# manifest hashes
hashes = {}
with open(os.path.join(ANALYSIS, "extract_manifest.tsv"), encoding="utf-8") as f:
    for r in csv.DictReader(f, delimiter="\t"):
        hashes[r["path"].replace("/", "\\")] = r

catalog = []; model_rows = []
for fam in FAMILIES:
    fs = files_of(fam["ids"]); ex = collections.Counter(os.path.splitext(f)[1].lower() for f in fs)
    modes = {}
    for pre in PREFIX:
        arr = sorted({m.group(1) for famid in fam["ids"] for f in os.listdir(os.path.join(OUT, "data", "ms", famid)) for m in [re.fullmatch(pre + r"_([0-9a-z]+)\.mdl", f)] if m})
        modes[pre] = len(arr)
    rec = dict(family=fam["title"], key=fam["key"], dirs=fam["ids"], files=len(fs), bytes=sum(os.path.getsize(f) for f in fs),
               modes=modes, other_mdl=ex[".mdl"] - sum(modes.values()), dds=ex[".dds"], anm=ex[".anm"], tbl=ex[".tbl"], mdl=ex[".mdl"], roster=fam["roster"], note=fam["note"])
    catalog.append(rec)
    for f in fs:
        base = os.path.basename(f)
        m = re.fullmatch(r"(mb|mf|mg|gb|gf|gg)_([0-9a-z]+)\.mdl", base)
        if not m and not base.lower().endswith(".mdl"): continue
        rel = os.path.relpath(f, OUT).replace("/", "\\")
        hr = hashes.get(rel)
        src = "data\\ms\\" + [i for i in fam["ids"] if rel.startswith("data\\ms\\" + i + "\\")][0] + "\\" + base
        if m:
            model_rows.append([fam["title"], fam["key"], m.group(2), m.group(1),
                               {"mf": "Fighter", "mb": "Battroid", "mg": "Gerwalk", "gf": "G变体-Fighter形态", "gb": "G变体-Battroid形态", "gg": "G变体-Gerwalk形态"}[m.group(1)], src,
                               os.path.getsize(f), hr["sha256"] if hr else ""])
        else:
            # e.g. mb013_color.mdl in 010, mb221_color.mdl in 220
            mid = re.match(r"^[a-z]+([0-9a-z]+?)_", base).group(1)
            model_rows.append([fam["title"], fam["key"], mid, "other", "其它MDL（颜色/特殊变体）", src, os.path.getsize(f), hr["sha256"] if hr else ""])

# Also list all raw MDLs of the six extra flight-craft folders (7 files; g7s has g7s + g7h)
for pid, desc in EXTRA:
    for f in files_of([pid]):
        if not f.lower().endswith(".mdl"): continue
        base = os.path.basename(f); rel = os.path.relpath(f, OUT).replace("/", "\\"); hr = hashes.get(rel)
        m = re.match(r"^(mb|mf|mg|gb|gf|gg)_(.*)\.mdl$", base)
        model_rows.append(["其他飞行器（额外，命名仅为外观描述）", "extra", m.group(2) if m else pid, m.group(1) if m else "other",
                           "额外飞行器-战机形态", rel, os.path.getsize(f), hr["sha256"] if hr else ""])

with open(os.path.join(OUT, "aircraft_catalog.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["系列", "模型ID/目录", "原始文件数", "原始字节", "大小MiB", "mb", "mf", "mg", "gb", "gf", "gg", "其它MDL", "DDS贴图", "ANM动画", "TBL配置", "机库名称线索", "说明"])
    for r in catalog:
        w.writerow([r["family"], "+".join(r["dirs"]), r["files"], r["bytes"], round(r["bytes"]/1048576,1), r["modes"]["mb"], r["modes"]["mf"], r["modes"]["mg"], r["modes"]["gb"], r["modes"]["gf"], r["modes"]["gg"], r["other_mdl"], r["dds"], r["anm"], r["tbl"], r["roster"], r["note"]])
with open(os.path.join(OUT, "aircraft_model_files.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["系列", "系列key", "模型ID", "形态前缀", "形态", "相对路径", "字节数", "SHA256"]); w.writerows(model_rows)
with open(os.path.join(OUT, "aircraft_catalog.json"), "w", encoding="utf-8") as f:
    json.dump(catalog, f, ensure_ascii=False, indent=2)
# extras summary for readme
extra_rows=[]
for pid, desc in EXTRA:
    d=os.path.join(OUT,"data","ms",pid); fs=os.listdir(d); sz=sum(os.path.getsize(os.path.join(d,f)) for f in fs)
    extra_rows.append(dict(id=pid, desc=desc, files=len(fs), MiB=round(sz/1048576,1), glb=f"aircraft_viewer/glb/mf_{pid}.glb", preview=f"aircraft_viewer/preview/mf_{pid}_hero.png"))

# copy contact sheets into deliverable
sheetmap = {
    "contact_sheet_1.jpg": "fighters_A_000-220.jpg", "contact_sheet_2.jpg": "fighters_B_250-km0.jpg",
    "contact_sheet_mb_1.jpg": "battroid_A.jpg", "contact_sheet_mb_2.jpg": "battroid_B.jpg",
    "contact_sheet_mg_1.jpg": "gerwalk_A.jpg", "contact_sheet_mg_2.jpg": "gerwalk_B.jpg",
    "extra_craft_sheet.jpg": "other_flight_models.jpg",
}
for src, dst in sheetmap.items():
    shutil.copy2(os.path.join(ANALYSIS, src), os.path.join(SHEETS, dst))
# copy manifests and source scripts
for nm in ["extract_manifest.tsv", "extract_summary.json"]:
    shutil.copy2(os.path.join(ANALYSIS, nm), os.path.join(OUT, "_" + nm))
tsrc = os.path.join(VIEW, "tools_src"); os.makedirs(tsrc, exist_ok=True)
for nm in ["m30lib.py", "mdl_meta.py", "addon_probe.py", "export_glb.py", "render_previews.py", "extract_assets.py", "build_catalog.py"]:
    shutil.copy2(os.path.join(r"C:\sky\macross30\tools", nm), os.path.join(tsrc, nm))

total_bytes = sum(r["bytes"] for r in catalog)
lines = []
lines.append("# Macross 30（BLJS10184）飞机模型与相关素材——解包结果\n")
lines.append("来源：`D:\\新建文件夹\\MC ac8 mod\\0051_PS3`（PS3 光盘文件夹式 dump）。本目录是只读解包副本，原目录未被修改。\n")
lines.append(f"已解出 **{sum(1 for _ in open(os.path.join(OUT,'_extract_manifest.tsv'),encoding='utf-8'))-1:,}** 个文件、**2,033,647,669 字节（约 1.89 GiB）**：`data/ms`（全部机体，1,488.9 MiB）、`data/addpack`（91.6 MiB）、`data/weapon`（71.7 MiB）、`data/cockpit`（274.7 MiB）、`data/commontexture`、`data/arms`。全部解码校验通过，无未知压缩格式或错误。\n")
lines.append("## 1. 飞机模型在哪里\n")
lines.append("原始（未修改）模型在 `data\\ms\\<编号>\\`。游戏文件命名规则：`mf_*.mdl` = **Fighter 战机形态**，`mb_*.mdl` = **Battroid 人形形态**，`mg_*.mdl` = **Gerwalk 半变形形态**。`gb_ / gf_ / gg_` 是与 `mb/mf/mg` 并行的另一组展示变体：14 个带 g 变体的系列中，13 个的 `gf_` 相对 `mf_` 多出起落架/轮胎部件帧（如 `f_gear_parts*`、`f_tire`）及 `*tire*.dds`，`km0/gf` 例外；`gb_/gg_` 与 `mb/mg` 的帧结构相同，未见新增起落架部件，差异主要是贴图/配色/部件。“g 变体用于地面展示”是依据这些特征作出的合理推断。`*_*.anm` 是各形态的骨骼动画；`*.dds` 是贴图，`*_n.dds` 通常为法线贴图、`*_s.dds` 通常为高光/遮罩贴图；`*.tbl` 是对应模型/动画表；`*_var.tbl` 是涂装变体表。\n")
lines.append("> 模型文件的实际格式是 `HLDM`，内部有 `MTRH/MTRL`（材质）、`TEX`（贴图名）、`FRAH/ESKL`（骨架）、`GMH2`（网格）、`ATMH`（部件-材质-骨骼绑定）等块。\n")
lines.append("### 主要战机系列（16 个基础模型 ID，按目录编号；下表 14 行，其中两行合并了同系列目录）\n")
lines.append("| 系列 | 目录 `data\\ms\\` | 文件数 | MiB | mb/mf/mg | gb/gf/gg | DDS | ANM | 机库名称线索 |\n|---|---|---:|---:|---|---|---:|---:|---|\n")
for r in catalog:
    lines.append(f"| {r['family']} | {', '.join(r['dirs'])} | {r['files']} | {r['bytes']/1048576:.1f} | {r['modes']['mb']}/{r['modes']['mf']}/{r['modes']['mg']} | {r['modes']['gb']}/{r['modes']['gf']}/{r['modes']['gg']} | {r['dds']} | {r['anm']} | {r['roster']} |\n")
lines.append("\n说明：计数为该目录内所有机体编号/涂装变体的文件；并非只有基础机。上表的机库名称线索来自 `data/cockpit/.../mechroom_menu00.ark` 中的 `vf0d…yf30` 字符串、`data/addpack/pack_var.tbl` 的日文注释、以及模型自带贴图命名。VF-1 目录另有 `mb013_color.mdl`、VF-22 目录另有 `mb221_color.mdl`，二者为特殊颜色变体，未计入标准形态计数，但已收进 `aircraft_model_files.csv`。\n")
lines.append("\n各系列备注：\n")
for r in catalog: lines.append(f"- **{r['family']}**：{r['note']}\n")
lines.append("\n### 另外 6 个额外飞行器模型（非主战机序列；名称/用途仅为外观推断）\n")
lines.append("| ID | 内容（按渲染外观描述，非游戏内官方名称） | 文件数 | MiB | 预览 |\n|---|---|---:|---:|---|\n")
for e in extra_rows: lines.append(f"| `{e['id']}` | {e['desc']} | {e['files']} | {e['MiB']} | `{e['preview']}` |\n")
lines.append("\n这 6 个只渲染/转换了 `mf_*` 战机形态；原始完整素材仍在 `data\\ms\\<ID>\\`。`g7s` 目录实际有 `mf_g7s.mdl` 与 `mf_g7h.mdl` 两个 MDL，这里只转换/渲染了前者（两者都收入 `aircraft_model_files.csv`）。“无人机/训练机/Ghost”等均是按外形或贴图前缀的推断，本地文本只直接出现 `x9`、`gv9` 等前缀。`data\\ms` 其余目录为敌机/怪兽/舰船/人物/测试模型（如 `mac`,`maq`,`rg0`,`znt`,`qr0`,`vbf`,`vmt` 等），也已经原样解出。\n")
lines.append("\n## 2. 可直接查看的模型（GLB）与渲染图\n")
lines.append("- `aircraft_viewer\\glb\\`：**54 个 GLB** = 16 个基础机体 ID × 3 形态（mb/mf/mg，共48） + 6 个额外飞行器（mf）。GLB 内嵌 PNG 贴图，已应用骨架静止姿态变换、修正 glTF 的 V 方向。全部 54 个已用 trimesh 逐个加载验证；它是标准 glTF 2.0 二进制，可用支持 GLB 的查看器打开（未逐一实测 Windows 3D 查看器/Blender/在线查看器）。\n")
lines.append("- 这是静态展示版本：没有把骨骼动画、变形过程动画和全部材质参数写进 GLB。要改游戏/做 mod，请以 `data\\ms` 下原始 MDL/DDS/TBL/ANM 为准。\n")
lines.append("- `aircraft_viewer\\preview\\`：54 张软件纹理渲染图（`*_hero.png`）：48 张主力形态为 1000×750，6 张额外飞行器为 800×600；由本目录内 GLB 直接渲染，不是游戏截图。\n")
lines.append("- `aircraft_viewer\\sheets\\`：3 形态对照总览 JPG。\n")
lines.append("- `aircraft_model_files.csv`：**全部飞机相关 MDL 原始文件**的 ID、形态、相对路径、大小与 SHA-256（{:,} 行 = 16 个主系列 1,079 个 .mdl（含2个特殊颜色变体） + 额外6个飞行器目录的 7 个 .mdl）。\n".format(len(model_rows)))
lines.append("- `_extract_manifest.tsv`：全部 13,971 个已解出文件的来源包、内部偏移、压缩方式、大小、SHA-256。\n")
lines.append("\n### 16 个基础机 ID 对应的 GLB（每个 ID 的 mb/mf/mg 三种形态）\n")
lines.append("```\n")
for r in catalog:
    for bid in r['dirs']:
        lines.append(f"{bid}: aircraft_viewer/glb/mb_{bid}.glb  |  mf_{bid}.glb  |  mg_{bid}.glb\n")
lines.append("\n```\n")
lines.append("GLB 文件名中的 ID 与原始目录一一对应；同一系列的其它涂装/子型号只有原始 MDL，没有全部转为 GLB。\n")
lines.append("\n## 3. 相关素材\n")
lines.append("- `data/ms/<ID>/`：战机本体各形态 MDL、全部 DDS（含 * _n / _s / 标记贴图）、ANM 骨骼动画、TBL 模型/动画表、涂装变体表。\n")
lines.append("- `data/addpack/`：战机背包、装甲包、外挂部件（`000/010/110/171/190/210/251/256/25T/270/29Y/510/B61`，91.6 MiB）；`data/addpack/pack_var.tbl` 是挂载涂装与主模型的映射。\n")
lines.append("- `data/weapon/`：炮、枪舱、导弹、反应弹等 91 个武器模型（356 文件，71.7 MiB）。\n")
lines.append("- `data/cockpit/`：HUD、座舱、仪表/面板贴图与 gfp 等（1011 文件，274.7 MiB）。\n")
lines.append("- `data/commontexture/`：公共环境贴图 `cmn_envmap00/01`、`cmn_iblmap00/01`。\n")
lines.append("\n## 4. 解包/验证信息\n")
lines.append("- 索引 `pack.idx`：`PIDX0` 小端格式，9 个 pack，316 个目录记录，59,906 个文件记录（其中我们提取了飞机相关的 13,971 个）。\n")
lines.append("- 压缩：zlib（10,381 个）、`segs` 分块 deflate（2,922 个）、未压缩（668 个）；全部解出且每个文件重新读盘核对 SHA-256 与大小。\n")
lines.append("- 全部 54 个 GLB 用 trimesh 独立加载成功（48 个主力 = 16×3）。48 张形态预览均逐一目视核查完整（人形/战机/半变形形态正确）。\n")
lines.append("- 原目录 `D:\\新建文件夹\\MC ac8 mod\\0051_PS3` 未被写入；所有新文件均在 `0051_PS3_unpacked`。\n")
lines.append("- 脚本在 `aircraft_viewer/tools_src/`，核心解析参考社区 GreenTrafficLight/Macross-30-Blender-Addon（GMH2/GMPT 顶点布局与 MTRH 材质布局），并补做了骨架静止姿态、UV 修正、压缩解包与 GLB 导出。\n")
with open(os.path.join(OUT, "README_飞机模型清单.md"), "w", encoding="utf-8") as f: f.writelines(lines)
print("catalog families", len(catalog), "model rows", len(model_rows), "raw aircraft bytes", total_bytes)
print("wrote README", os.path.getsize(os.path.join(OUT, "README_飞机模型清单.md")))
