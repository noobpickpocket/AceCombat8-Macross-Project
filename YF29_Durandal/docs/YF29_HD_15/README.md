# YF-29 高清外观 15

[打开离线对比页](./index.html)　·　[整机大图](./Preview/Fighter_HD.png)　·　[副引擎自绘图层](./Fairing_layer.svg)

下载本目录后打开 `index.html`，拖动分界线查看喷口、整流罩和整机。右侧为高清版。另有 G、B 和双炮展开近景。图片均来自 Blender，尚未在 AC8 中进行打包、帧率或显存测试。

![副引擎同机位对比](./Preview/Compare.png)

## 曲面与绑定

保持原顶点、材质槽、父子关系、动画、骨骼组和原 UV 岛。副引擎沿轴线计算截面半径，将新增点推至圆弧。其他曲面使用相邻面的切平面控制中点，保留装甲折边，锐边和开边不做通用平滑。细长三角形若发生翻转，则锁住对应边并调整周围三角形的分割方式。翼尖整流罩使用独立的红漆渐变、检修线、金属喷口和警示带图层。

| 本机 Blender 文件 | 源三角面 | 新三角面 |
|---|---:|---:|
| YF29_HD_15.blend · F/G/B 双炮场景 | 66,433 | 301,876 |
| YF29_F_to_G_HD_15.blend | 125,527 | 501,976 |
| YF29_G_to_B_HD_15.blend | 46,758 | 210,936 |
| YF29_StageA_Rigged_HD_15.blend | 81,745 | 326,781 |
| YF29_StageA_Baked_HD_15.blend | 81,713 | 326,653 |
| YF29_StageA_Modular_HD_15.blend | 81,713 | 326,665 |
| YF29_StageA_Gear_HD_15.blend | 51,199 | 204,796 |
| YF29_Stage3_HD_15.blend | 51,821 | 207,266 |
| YF29_Cockpit_HD_15.blend · 仅更新贴图 | 89,059 | 89,059 |

双炮场景的统计包含隐藏形态。单侧副引擎主体在 F 形态由 510 增至 8,160 个三角面，G 和 B 各由 498 增至 7,968。单独导出的三个 GLB 都含枪及各自的 150 帧背炮动作，分别为 103,320、107,240、115,996 个三角面。F→G 与 G→B 沿用各自的源工程，两段动作分别保存在独立文件内。

## 贴图与 UV

本机的 `Atlas.html` 索引 61 份 SVG 贴图、对应的 PNG 和 100 份 UV 线稿。分组为 Forms 12 张、FG03 6 张、StageA 27 张、Stage3 5 张、Cockpit14 11 张。范围覆盖当前九份工程及配套材质目录，环境天空与旧版本备份不计入。

- 主机身图集从 512 × 512 重制为 4096 × 4096。底色使用矢量描摹与色阶归并，在指定区域叠加手绘路径。枪身以独立路径绘制导轨、检修口、发光件和紧固件，输出 4096 × 2048。
- 贴花以透明轮廓和色块重建。纯色材质使用色板，喷焰、座舱玻璃等使用渐变。密集烘焙图和法线、粗糙度等数据通道按相近色值分组，转成沿原 UV 对齐的路径，按两倍边长输出，最高 8192。该处理保留了原始采样细度，无法找回原图没有记录的表面信息。部分 SVG 超过 100 MB，预览优先使用 PNG。
- UV 线稿从原工程的 UV 坐标绘制，分离岛边和内部线。细分时对新角点插值，原始坐标与镜像复用关系保持不变。个别副通道原本包含重复平铺、越界或单点采样，详见本地 `Checks/uv.csv`。保留原材质引用方式，使用常量材质的网格仍然使用常量。StageA 和 Stage3 的同名图集对应不同的 UV。
- 完整 Blender、GLB、原游戏贴图和由其生成的图集与 UV 位于本机。仓库收录渲染、独立绘制的副引擎覆盖层、脚本与检查结果。

## 验证

保存后重开 9 份工程，逐项核对原顶点坐标、原顶点权重、UV 图层名与材质槽。在构建中同时检查了原 UV 角点和新增权重。双炮、F→G、G→B 分别核对 300、192、240 帧，物体与骨骼矩阵最大绝对误差为 0。三个 GLB 经 Blender 重新导入，各比对 150 帧，最大矩阵误差低于 0.000015。检查未覆盖逐帧画面碰撞或游戏运行时表现。

StageA 绑定、烘焙和模块版各移除了原网格中两片零面积面，复核外模零面积面数均为 0。座舱此次保持原几何，原有 20 片零面积面仍在，接入前需复查。Blender 保存时系统缩略图缓存写入受限，工程本体已成功重开。

## 本地重建

将 `Rebuild` 文件夹与 `index.html` 复制到一个空工作区的 `work/` 目录下。脚本以自身所在文件夹为起点向上两级生成 `outputs/YF29_HD_15`。已有输出时会停止。使用 Blender 5.3、Python 3 和 `Rebuild/requirements.txt` 中的依赖。自备 `art_source` 下的 9 份原工程、配套贴图及座舱补充材质。文件名和目录见 `Rebuild/rebuild.py`。

```powershell
python -m pip install -r Rebuild/requirements.txt
python Rebuild/rebuild.py "PATH_TO_ART_SOURCE" --blender "PATH_TO_BLENDER_EXE" --su47-maps "PATH_TO_CP_MAPS" --preview
```

预览渲染使用 OptiX。省略 `--preview` 可仅构建模型、图集、UV 和检查记录。使用已有本地资料完成了各阶段的单独运行，整合入口仅做语法与参数检查。

## 后续优化建议

近景保留圆形轮廓和分瓣喷口。先给绑定机体制作中、远距离 LOD，铆钉槽与小型接缝转入烘焙法线，再测切换时翼尖轮廓和显存开销。参考 [Blender 细分曲面说明](https://docs.blender.org/manual/en/4.2/modeling/modifiers/generate/subdivision_surface.html) 与 [Epic 骨骼网格 LOD 文档](https://dev.epicgames.com/documentation/unreal-engine/skeletal-mesh-lods-in-unreal-engine?lang=en-US)。