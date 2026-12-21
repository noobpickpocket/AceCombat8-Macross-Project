# YF-29 杜兰达尔 · 07 全景座舱

[18.5 秒点亮与环视演示](YF29_07_Lookaround.mp4) · [离线 360° 环视](YF29_07_360.html) · [仪表近景](YF29_07_Avionics.png) · [右侧控制台](YF29_07_Starboard.png) · [环幕待机](YF29_07_Standby.png)

![从驾驶员眼位向前看](YF29_07_Pilot.png)

前方拱框让驾驶员能判断机身姿态。主屏下移，正中留给瞄准和地平线。左舷显示发动机，右舷显示 MDE 双炮状态。沿视线往上看，七块周向屏延伸至七块顶屏。14 块曲面共用一幅全景，窄接缝两侧保留刻度和淡青色边线。

这是为 AC8 模组准备的独立座舱方案。沿用项目的 PP0026 座舱定位，未改动原版座舱和游戏文件。海面、岛屿和云层是程序生成的预览环境。雷达目标、仪表数字、波形和 HUD 都是示意内容。尚未接入游戏数据，也未在 AC8 中验证相机、遮挡或帧率。

## 环视操作

将 `YF29_07_360.html` 下载到本机后用支持 WebGL 2 的浏览器打开。整页自带资源，无需服务器或联网。预览采用同一眼位的全景投影，支持转头和调节视场角，不提供平移。

| 操作 | 效果 |
| --- | --- |
| 拖动、方向键或 WASD | 环视，越过左右舷可以看到座椅和后舱 |
| 滚轮、双指缩放或加减键 | 缩放 |
| 双击、R 或 Home | 回到默认眼位 |
| 数字 1 至 5 | 正视、仪表、左舷、右舷、舱顶 |
| P | 点亮或熄灭环幕，保留实体仪表和舱框 |
| 空格 | 模拟滚转，只有舱外画面随姿态变化 |
| U | 切换模拟 HUD，初始关闭 |
| H 或 F | 隐藏界面或切换全屏 |

## Blender 工程

建模单位为米，眼点在原点，+Y 朝前，+X 朝右，+Z 向上。主相机水平视场角 102°，俯角 4.5°。按小键盘 0 进入相机，F12 渲染。01–06 为正视、低头、左、右、后方、舱顶。07 为等距柱状全景相机，使用时请将输出宽高比改为 2∶1。

- 集合 10 是舱框和接缝，20 是主仪表，30 和 31 是侧台，40 是座椅和脚舱，50 是 14 块曲面显示屏，90 是相机、灯和眼点。
- 在材质 `CP07 | panorama preview` 中调整 `Screen Power` 节点。0 为待机，1 为点亮。该数值可打关键帧。更换 `Panorama` 贴图可以替换示例外景。
- 需要透明舱外时，隐藏集合 50 的渲染并开启 Film → Transparent。仅隐藏集合 50 时，世界环境仍会显示天空。

## 游戏接入

本地工程包包含两个互斥的 FBX 方案和一个米制静态 GLB。仓库提供预览、原创制作脚本和贴图，绑定版 FBX 只保存在本地。模型需要在项目的编辑器环境中配置材质并完成 Cook，不能直接放进游戏目录。

| 文件 | 三角形 | 材质槽 | 用途 |
| --- | ---: | ---: | --- |
| `SK_YF29_CP07_Panels.fbx` | 204530 | 2 | 保留全部曲面，用第二材质叠加半透明屏幕边线 |
| `SK_YF29_CP07.fbx` | 182970 | 1 | 保留接缝和舱框，直接看游戏场景。适合先核对眼位和 HUD |
| `YF29_Cockpit_07.glb` | 182970 | 1 | 眼点为局部原点，内嵌三张材质图，适合快速检查网格 |

FBX 以厘米对齐项目中 Su-47 的 PP0026 座舱骨架。51 根骨骼保持参考层级，全部顶点以权重 1 绑定到 `BN_CP`。当前摇杆和按键为静态。眼点依据 `SOC_Cam_Cockpit` 的参考位置设置，机体前向为 +X。不要再按驾驶员眼点平移一次。初次导入先核对骨架和比例，保留原骨架参考姿势。

1. 第一槽 `MI_YF29_Cockpit_07` 使用 UV0。将 `Textures/T_CP07_BaseColor.png` 连到底色，`T_CP07_Emission.png` 连到自发光，建议初始倍率 1.35。两张都使用 sRGB。`T_CP07_ORM.png` 关闭 sRGB，红、绿、蓝依次接环境遮蔽、粗糙度、金属度。三张图均为 4096 × 2048。
2. 带屏版本的第二槽 `MI_YF29_Panoramic_07` 建议使用 Unlit 与 Translucent，关闭投影。使用 TexCoord 1 采样 `T_CP07_Panel.png`，RGB 接自发光，Alpha 接 Opacity。将透明度乘以 0 至 1 的强度参数，可减弱边线和扫描纹。若该槽误用不透明材质，整片舱外视野都会被遮住。
3. 屏幕的 UV0 保留连续的球面展开，UV1 对每一块屏独立铺满。默认方案让主相机直接看到世界，仅在表面添加屏幕效果，不需要第二台场景相机。两份 FBX 都没有带入示例海景。驾驶舱视角可能仍受基底机外壳、相机动态偏移和原生 HUD 影响。
4. 实机联调时先比对前向瞄准点、近裁剪、转头限制与机鼻遮挡，再测试曲面透明排序、明暗切换和夜景过曝。保留原生 HUD，避免重复叠加预览中的辅助图层。

![主屏雷达与频谱](YF29_07_Avionics.png)

## 重建与检查

从本目录执行，已在 Blender 5.3.1 测试。重建脚本只写入 `Rebuild/Rebuilt`。Blender 文件已经打包五张图，日常编辑无需先运行脚本。

```powershell
blender -b --factory-startup -Y --python-exit-code 1 -P ./Rebuild/build_blender.py
$scene = './Rebuild/Rebuilt/YF29_Cockpit_07.blend'
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/verify_blender.py
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py
```

最后一条默认输出 GLB。若手头有本地工程包，可用自己的座舱 FBX 作骨架模板，导出两个版本。脚本只继承模板的骨架。FBX 导入引擎后按上面的说明手动配置材质。

```powershell
$rig = './SK_YF29_CP07.fbx'
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py -- $rig
blender -b --factory-startup -Y --python-exit-code 1 $scene -P ./Rebuild/export_game.py -- $rig --panels
```

如需修改屏幕图案，编辑 `Rebuild/avionics.html` 或 `Rebuild/surface.html`，使用带 Playwright 的 Python 3.10+ 和 Chrome 运行 `python ./Rebuild/redraw.py`。输出在 `Rebuild/Rebuilt` 及其 Textures 子目录。核对效果后将新图替换到相应的源文件位置，再重建工程。不同浏览器的图形光栅化可能产生细微像素差异。预览天空的生成代码保留在 `Rebuild/sky07.py`，重建模型时直接使用随附的全景图。

### 已完成的检查

重新打开主工程，检查了五张内嵌图、七台相机和 14 块双 UV 曲面。两版 FBX 已重新导入 Blender 核对骨架层级和刚性权重。带屏版的 21560 个屏幕三角形全部朝向舱内。无屏面版与 GLB 统一坐标后，顶点位置最大差异小于 0.002 毫米。演示视频为 1600 × 900、30 帧每秒，共 555 帧，已通过完整解码检查。
