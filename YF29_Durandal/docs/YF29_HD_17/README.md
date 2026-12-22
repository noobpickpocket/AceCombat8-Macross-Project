# YF-29 第 17 版 · 机身与枪身法线

[离线滑动对比](./index.html)　·　[机翼标记](./Preview/Mark_17.png)　·　[整机](./Preview/Fighter_17.png)　·　[第 16 版涂装修正](../YF29_HD_16/README.md)

![相同机位和光照下的副引擎和枪身](./Preview/Compare.png)

下载本目录后打开 `index.html`。前六组为同光照对照，左侧是第 16 版，右侧是第 17 版。另有 F、G、B 三形态预览。枪身近景单独显示武器，仅在渲染时隐藏遮挡件。

## 材质

- 机身法线为 4096 × 4096。覆盖机鼻、机翼、垂尾、机身侧板、进气槽、翼尖副引擎、喷口与紧固件。保留机翼标记、队徽、警告线和 SMS 007 的原有平面喷漆效果。
- 枪身法线为 4096 × 2048。覆盖检修口、导轨、外壳接缝、螺钉、握把和散热槽。
- 凹凸由独立的 SVG 高度图定义，灰度 128 为基面，暗色内凹，亮色凸起。使用双半径倒角和局部高度梯度生成切线空间法线。原 12 张贴图、UV 和几何保持不变。
- Blender 和 GLB 已接入 `Textures/Forms/*_N_GL.png`，以非颜色数据读取，使用切线空间和 +Y。另提供 `Normals/DirectX/*_N_DX.png`，已翻转绿色通道。接入采用 −Y 的测试材质时请避免再次翻转。可编辑高度源和高度图位于 `SVG` 及 `Normals/Height`。
- 双炮工程 `YF29_HD_17.blend` 接入 8 个材质槽，`YF29_G_to_B_HD_17.blend` 接入 6 个。三份 GLB 均内嵌两张法线及对应切线数据。独立图集的 StageA、Stage3、F→G 03 和座舱保持原版。

## 检查与复现

两份工程重开后分别核对 300 和 240 帧，变换矩阵最大差为 0。三份 GLB 各重新导入核对 150 帧，校验内嵌图片、材质引用和切线属性。相邻版本保持原顶点、索引、UV 和原色贴图一致。检查结果见 `Checks`。尚未在 AC8 中验证游戏材质、压缩或运行表现。

本机完整资产保存在项目的 `art_source/YF29_HD_17`。仓库仅收录原创建模辅助代码、预览和检查记录。复现时将 `Rebuild` 内容放入工作区的 `work/hd17`，将第 16 版完整输出放入 `outputs/YF29_HD_16`。在新的构建目录中使用 Python、NumPy、Pillow、OpenCV、resvg-py 和 Blender 5.3。

```powershell
Set-Location work/hd17
python surface.py
foreach ($file in 'YF29_HD_16','YF29_G_to_B_HD_16') {
    blender -b --factory-startup -Y --python-exit-code 1 "../../outputs/YF29_HD_16/$file.blend" -P bind.py
}
foreach ($kind in 'F','G','B') {
    blender -b --factory-startup -Y --python-exit-code 1 ../../outputs/YF29_HD_17/YF29_HD_17.blend -P export_glb.py -- $kind
    blender -b --factory-startup -Y --python-exit-code 1 -P verify_glb.py -- $kind *> "test$kind.log"
}
python check_glb.py
```

本次渲染使用 Cycles 和 OptiX。通过 `views.py` 分别加载第 16、17 版双炮工程并传入 `-- 16` 或 `-- 17`。