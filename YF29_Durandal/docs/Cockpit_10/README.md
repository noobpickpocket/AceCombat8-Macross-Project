# YF-29 杜兰达尔 · 10 单座驾驶舱

[25 秒环视视频](YF29_10_Lookaround.mp4) · [离线 360° 环视](YF29_10_360.html) · [正视](YF29_10_Front.png) · [抬头平视](YF29_10_Forward.png) · [主仪表](YF29_10_Avionics.png)

## 侧壁与前框

座椅旁的深灰色压边沿舱口上扬。上段有两处浅凹槽和一块双排格栅，下段护板向座椅侧面折起。两侧采用相同的舱壁轮廓。参考画面里被人物遮住的区域，按相邻板件的轮廓延伸。

![座椅旁的压边、格栅和护板](YF29_10_Shoulder.png)

前端的边梁在仪表旁下弯，再抬起接入前拱框。下方保留两只锁扣和短支撑。左侧为油门，右侧为操纵杆。工程、预览和导出模型均不含人物网格。

![边梁与仪表上缘的连接](YF29_10_Bow.png)

| 左舱壁 | 右舱壁 |
| --- | --- |
| ![左舱壁](YF29_10_Port.png) | ![右舱壁](YF29_10_Starboard.png) |
| [左侧油门](YF29_10_Throttle.png) | [右侧操纵杆](YF29_10_Stick.png) |

## 驾驶视角

![正视图](YF29_10_Front.png)

沿用第 09 版的正视眼位与蓝色主仪表。水平视场角约 80.6°，俯角 8°。[原屏幕贴图](Rebuild/MFD.png) 保持 2400 × 1024，左侧为飞行数据，中间为雷达，右侧为紫红色频谱。

下载环视 HTML 后，用支持 WebGL 2 的浏览器打开。单文件内含 8192 × 4096 的座舱全景和独立的演示天空。视点固定，可以转头和缩放。

| 按键 | 取景或操作 |
| --- | --- |
| 6、7 | 座椅旁侧壁、仪表旁前框 |
| 1 至 5 | 正视、主仪表、油门、操纵杆、抬头平视 |
| 拖动、方向键、WASD | 环视 |
| 滚轮、双指缩放、加减键 | 调整视场角 |
| 双击、R | 回正 |
| H、F | 隐藏界面、全屏 |
| 空格、U | 滚转演示、模拟 HUD |

## 模型与材质

仓库提供生成脚本、原始仪表图、材质图集和预览。本地制作包另含三个模型文件。

- `YF29_Cockpit_10.blend` 为可编辑工程。相机 01 至 06 对应前方、主屏、油门、操纵杆、后方、平视。07 用于 2∶1 全景，08、09 对应左右舱壁，10 对应前框，11 对应座椅旁的侧壁。所有相机共用眼点，按 F12 渲染当前取景。
- `YF29_Cockpit_10.glb` 以眼点为原点，单位为米，内含贴图。Blender 场景以 +Y 为前、+Z 为上。
- `SK_YF29_CP10.fbx` 在机体坐标中按项目座舱参考骨架对齐，单位为厘米。保留 51 根骨骼及其层级，网格全权重绑定到 `BN_CP`。导入时核对 `SOC_Cam_Cockpit`，避免重复偏移。随 FBX 一并保留同级的 Textures 文件夹。

两个导出文件均为单网格、142274 个三角形、一个材质槽、一个 UV 通道。材质 `MI_YF29_Cockpit_10` 使用 4096 × 2048 的三张图集。[底色](Textures/T_CP10_BaseColor.png) 与 [自发光](Textures/T_CP10_Emission.png) 开启 sRGB，自发光倍率初值 1.35。[ORM](Textures/T_CP10_ORM.png) 关闭 sRGB，按红、绿、蓝顺序接环境遮蔽、粗糙度和金属度。

## 重建与检查

在本目录下运行，使用已加入 PATH 的 Blender 5.3.1。生成物写入 `Rebuild/Rebuilt`。以下步骤从仓库文件重建 Blender 工程和 GLB。

```powershell
blender -b --factory-startup -Y --python-exit-code 1 -P ./Rebuild/build_blender.py
$scene = './Rebuild/Rebuilt/YF29_Cockpit_10.blend'
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/verify_blender.py
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py
```

本地制作包可用随附的 FBX 作为骨架模板，再导出一份绑定后的 FBX。模板应放在输出目录之外。

```powershell
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py -- ./SK_YF29_CP10.fbx
```

如需更新材质，先对编辑后的工程运行 `Rebuild/collect_materials.py`，再用安装了 Playwright 的 Python 和 Chrome 运行 `python ./Rebuild/pack_textures.py`。这会覆盖同名图集。

已核对主屏原图、内嵌贴图和自发光图集的主屏区域，检查过 11 台相机的眼位与前方遮挡，并重新导入 FBX 和 GLB 核对几何、骨架与权重。视频和环视使用预渲染画面，天空及模拟 HUD 只用于预览。主屏数据和操纵件仍为静态，尚未在 AC8 内完成材质配置、Cook 和实机验证。