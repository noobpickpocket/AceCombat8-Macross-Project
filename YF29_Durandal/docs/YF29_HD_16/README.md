# YF-29 外观 16 · 机翼涂装校正

[离线对比页](./index.html)　·　[整机](./Preview/Fighter_16.png)　·　[翼面近景](./Preview/Wing_16.png)　·　[机身侧面](./Preview/Nose_16.png)

下载本目录后打开 `index.html`。六组视角均可拖动比较第 15、16 版，勾选左侧选项可对照原始第 06 版。所有图像为 Blender 渲染。

![相同机位对比原始图、自动描摹与几何重绘](./Preview/Compare.png)

## 修正内容

第 15 版将低分辨率标识的模糊边缘描成了折线，并在图案上叠加了检修线。第 16 版移走相交的检修线，在机翼平面定义主笔画、三条平行短线和尖角。每条笔画按原网格的三角形边界切分，再分别投到 UV 上，消除跨三角形的折弯。

编号采用逐个绘制的模板字形，保留原图的中间断口、数字内孔和字距。黄黑队徽用独立多边形重绘。另整理了机翼边条、垂尾线条、机鼻分色、进气槽与机身条纹。其余区域保留原图的低频明暗，局部仍受原始采样精度限制。

## 使用范围和检查

- 使用 Forms 图集的双炮工程 `YF29_HD_16.blend` 与 G→B 工程 `YF29_G_to_B_HD_16.blend` 更新六张贴图。主图为 4096 × 4096，独立标识为 2048 × 1024 或 2048 × 2048。第 15 版的副引擎曲面与喷口保留。
- 与第 15 版对比，两份工程顶点、面角索引和 UV 均一致。300 帧与 240 帧的对象矩阵最大差为 0。工程重开后，全部 12 张内嵌贴图与交付 PNG 一致。
- F、G、B 三个 GLB 各重新导入并核对 150 帧，最大矩阵误差低于 0.000015。其内嵌图片分别有 9、12、12 张，逐张校验与交付 PNG 一致。
- 采用独立图集的 StageA、Stage3、F→G 03 和座舱工程沿用第 15 版。尚未在 AC8 内运行验证。
- 本机工程目录包含 Blender、GLB、SVG 和 PNG。公开目录提供对比页、渲染图、重绘脚本和检查记录。

## 本地复现

使用自备的第 06、15 版资产。将本目录的 `Rebuild` 内容放在空工作区的 `work/hd16` 下，另将第 15 版 `Rebuild/fairing.py`、`harvest.py` 放入 `work/hd15`。安装第 15 版脚本目录中的 Python 依赖。将本地第 15 版完整资产放到 `outputs/YF29_HD_15`。在新的构建目录中按顺序运行，避免覆盖已有工程。

```powershell
Set-Location work/hd16
$src = '../../outputs/YF29_Twin_Cannon_06.blend'
$base = '../../outputs/YF29_HD_15'
$dest = '../../outputs/YF29_HD_16'
New-Item -ItemType Directory -Path "$dest/SVG/Forms","$dest/Textures/Forms","$dest/Preview" -Force
Push-Location ../hd15
blender -b --factory-startup -Y --python-exit-code 1 $src -P harvest.py -- forms
Pop-Location
blender -b --factory-startup -Y --python-exit-code 1 $src -P inspectparts.py
python generate.py
foreach ($model in 'YF29_HD_15','YF29_G_to_B_HD_15') {
    blender -b --factory-startup -Y --python-exit-code 1 "$base/$model.blend" -P apply.py
    blender -b --factory-startup -Y --python-exit-code 1 "$base/$model.blend" -P verify.py
}
foreach ($kind in 'F','G','B') {
    blender -b --factory-startup -Y --python-exit-code 1 "$dest/YF29_HD_16.blend" -P export_glb.py -- $kind
    blender -b --factory-startup -Y --python-exit-code 1 -P verify_glb.py -- $kind
}
```

如需重渲染，在 Blender 中使用 `views.py`，参数依次为对应文件的 `-- 06`、`-- 15`、`-- 16`。此脚本使用 Cycles 和 OptiX。