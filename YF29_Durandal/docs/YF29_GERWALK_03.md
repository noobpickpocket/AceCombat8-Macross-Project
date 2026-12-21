# YF-29 GERWALK 03 · 原脚掌着地与右手持枪

[播放 8 秒样片](./YF29_Fighter_to_GERWALK_03.mp4) · [上一版悬停姿态](./YF29_GERWALK_02.md) · [素材与首版工程](./YF29_GERWALK_01.md)

两只脚直接用原模型的前掌和后跟支撑。着地时机身略微下沉，小腿补偿回弹，脚底留在原位。机体没有加装垫块、握把或替换手。

![第 192 帧的脚掌着地侧视图](./YF29_Soles_03.png)

## 动作与绑定

| 帧 | 动作 |
| --- | --- |
| 1 | 飞行形态，枪收在机腹 |
| 73 | 双腿外展，前掌和后跟打开、放平 |
| 108–123 | 右臂内收，枪从机腹移出并翻转，枪托绕开护腕 |
| 124 | 原右拳接枪，枪骨切换为跟随右手 |
| 148 | 右臂回正，枪口指向前方 |
| 164–192 | 双脚接地，机身下沉后回稳 |

在 Blender 姿态模式下选中 `YF-29  |  F to G` 的 `Bone.ARM_HAND.R_39` 或右前臂，从第 124 帧起旋转即可检查枪的跟随。控制骨 `YF29_Grip.R` 挂在右手下，不参与蒙皮。原来的枪骨 `Bone.GUN-Rifle_66` 通过复制变换约束跟随控制骨。需要微调持枪角度时，可转动这根控制骨。

![从手心一侧看原拳头与枪柄，近景补光](./YF29_Grip_03.png)

右手保留原有 5,012 个顶点。手指固定在原来的握拳姿势，枪柄与拳头内部有局部相交。枪在收纳、刚离开机腹时也有局部重叠。手和前臂收纳沿用上一版的缩放动画。尚未在游戏中测试。

枪身使用独立 UV 和内嵌的 4096 × 1536 贴图，分别校正两侧编号的方向。机身用 2048 × 2048 板缝贴图调整颜色、粗糙度和凹凸，保留原有标识。

![原机腹枪在右手中的外侧近景](./YF29_Gunpod_03.png)

## 复现与检查

在项目根目录用 Blender 5.3.1 运行。输入为未修改的第 02 版工程。若本地已有 03 工程，复现时请指定新文件名。仅检查现有工程时可直接运行最后一行。

```powershell
$source = 'art_source/YF29_Fighter_to_GERWALK_02.blend'
$out = 'art_source/YF29_Fighter_to_GERWALK_03.blend'
blender -b --factory-startup -Y --python-exit-code 1 $source -P scripts/blender_yf29_gerwalk_03.py -- --out $out
blender -b --factory-startup -Y --python-exit-code 1 $out -P scripts/check_yf29_gerwalk_03.py
```

[检查脚本](../scripts/check_yf29_gerwalk_03.py)比对了场景网格，并按整数帧检查接地、持枪和枪与四肢的间隙。以下误差均用 Blender 场景单位表示。

| 检查项 | 实测结果 |
| --- | --- |
| 与 02 版比对的网格名称、局部顶点坐标、边和面连接关系 | 摘要一致，123 个网格对象、212,551 个顶点、124,014 个面 |
| 164–192 帧，左右前掌和后跟各自最低点与地面距离 | 最大 0.0000017 |
| 164–192 帧，四片脚掌各顶点相对接地帧的位移 | 最大 0.0000020 |
| 124–192 帧，原握把中心与右拳内定位点距离 | 最大 0.0000045 |
| 1–192 帧，枪与左右前臂、大腿、小腿 | 六组均未检测到三角面相交 |
| 单独转动右腕、右前臂 | 枪均跟随，握把定位误差小于 0.000004 |

## 署名

样片和近景基于 [cho3dman](https://sketchfab.com/cho3dman) 的 [Macross YF-29 Bandai 30th anniversary collection](https://sketchfab.com/3d-models/macross-yf-29-bandai-30th-anniversary-collection-64600797bb544bc3bb0bb10854f9397e)，随附许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本版在既有工程基础上调整了关节动画、握枪绑定、材质、贴图和摄影。Macross 与 YF-29 相关设计权利归各权利方。
