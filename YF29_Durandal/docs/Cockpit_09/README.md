# YF-29 杜兰达尔 · 09 战斗机座舱

[18.5 秒环视演示](YF29_09_Lookaround.mp4) · [离线 360° 预览](YF29_09_360.html) · [仪表近景](YF29_09_Avionics.png) · [抬头平视](YF29_09_Forward.png)

![驾驶员视角](YF29_09_Pilot.png)

第 09 版采用独立的前拱框、两条纵向侧梁和封闭式下舱。主仪表两侧各有六个斜排按键，油门在左，操纵杆在右。驾驶员眼点到显示面的距离约为 89 厘米，默认水平视场角约 80.6°，俯角 8°。平视相机俯角 2°，适合核对前方视野。

**主仪表沿用第 07 版的蓝色飞行数据、雷达和紫红频谱。** 2400 × 1024 的原图及宽高比均保留。屏幕周围的净空由金属边框、指示灯和下方功能键填充。仪表数值、手部和操纵件均为静态展示，尚未接入游戏运行数据。

## 预览

下载 `YF29_09_360.html` 并在支持 WebGL 2 的浏览器中打开。预览使用固定眼位的双套全景渲染，可自由转头和缩放。外景仅供演示。

| 操作 | 功能 |
| --- | --- |
| 拖动、方向键、WASD | 环视 |
| 滚轮、双指缩放、加减键 | 调整视场角 |
| 双击或 R | 回正 |
| 1 至 5 | 正视、主仪表、左油门、右操纵杆、抬头平视 |
| P | 切换驾驶员和空座 |
| 空格或 U | 开关滚转演示或模拟 HUD |
| H 或 F | 隐藏工具栏或切换全屏 |

| 左手油门 | 右手操纵杆 |
| --- | --- |
| ![油门](YF29_09_Port.png) | ![操纵杆](YF29_09_Starboard.png) |

## Blender 与游戏模型

本地工程包包含可编辑的 `YF29_Cockpit_09.blend`、两份 FBX 和两份 GLB。仓库保留制作脚本、贴图和预览文件。在 Blender 中，集合 45 可以单独隐藏驾驶员。主屏和环境图已打包。相机 01 至 06 为同一眼位的不同取景，相机 07 为全景，输出比例使用 2∶1。

| 版本 | FBX | GLB | 三角形 |
| --- | --- | --- | ---: |
| 空座 | SK_YF29_CP09.fbx | YF29_Cockpit_09.glb | 236178 |
| 含静态驾驶员 | SK_YF29_CP09_Pilot.fbx | YF29_Cockpit_09_Pilot.glb | 248914 |

- 如游戏已有驾驶员，优先用空座版，防止手臂和腿部重叠。两个版本都排除了演示天空和模拟 HUD。
- GLB 以驾驶员眼点为局部原点，单位为米。Blender 源场景以 +Y 为前、+Z 为上。FBX 已按项目 PP0026 座舱参考骨架对齐到机体坐标，单位为厘米。导入后先核对 `SOC_Cam_Cockpit` 眼点与参考姿势，避免重复偏移。
- 两版 FBX 均保留 51 根骨骼，全部顶点以权重 1 绑定 `BN_CP`。含驾驶员的版本用于看构图，尚无独立的手臂或操纵联动动画。
- 材质 `MI_YF29_Cockpit_09` 使用 UV0。Textures 中的 BaseColor 与 Emission 使用 sRGB，自发光初始倍率 1.35。ORM 关闭 sRGB，红、绿、蓝通道依次接环境遮蔽、粗糙度和金属度。三张图集均为 4096 × 2048。
- 仍需在目标项目中配置材质、Cook 和实机验证。重点检查近裁剪、HUD 与机鼻的位置、后视遮挡、夜间亮度和帧率。当前交付物不能直接安装到 AC8。

## 重建

从本目录运行，已在 Blender 5.3.1 验证。输出写入 `Rebuild/Rebuilt`。默认使用现成的原始屏幕贴图，无需重画。

```powershell
blender -b --factory-startup -Y --python-exit-code 1 -P ./Rebuild/build_blender.py
$scene = './Rebuild/Rebuilt/YF29_Cockpit_09.blend'
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/verify_blender.py
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py -- --pilot
```

本地工程包的空座 FBX 可作骨架模板。传入模板还会生成绑定版 FBX，模板需放在输出目录以外。

```powershell
$rig = './SK_YF29_CP09.fbx'
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py -- $rig
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py -- $rig --pilot
```

修改材质后，可在已打开的模型上运行 `Rebuild/collect_materials.py` 更新材料表，再用 Python、Playwright 和 Chrome 运行 `python ./Rebuild/pack_textures.py` 更新三张图集。该操作会重写 Textures 目录中的同名文件。主屏由 `Rebuild/MFD.png` 直接写入自发光图集。

## 已验证的范围

主屏原文件和 Blender 内嵌图逐字节一致，自发光图集对应区域逐像素一致。已检查七台相机眼点、主屏前方无遮挡、默认向上视线没有顶框接缝。两套 FBX 与 GLB 回读后，统一坐标所得的顶点最大位置差小于 0.002 毫米。离线预览已测试五个视角、回正、驾驶员切换、缩放、滚转和 HUD。视频为 1600 × 900、30 帧每秒，共 555 帧。