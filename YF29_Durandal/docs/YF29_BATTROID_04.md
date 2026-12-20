# YF-29 变形研究 04 · GERWALK → Battroid

[观看 G → B，6 秒](./YF29_GERWALK_to_Battroid_04.mp4) · [观看 F → G → B，约 14 秒](./YF29_Fighter_GERWALK_Battroid_04.mp4) · [上一版的右手握枪绑定](./YF29_GERWALK_03.md)

![B 形态站姿，原枪始终跟随右手](./YF29_Battroid_04.png)

第 04 版从第 03 版的落地姿态起步。左右脚掌留在原位，膝盖前移，机身抬升。机翼、尾翼和背部炮组向后收拢，机鼻从头盔下方穿过并收进躯干。头冠和两侧炮管抬起，右臂将枪收至身前。

## 零件与控制

全程使用原工程里的零件。脚掌、双手、枪和握把沿用原来的网格。主机身共用一个网格的部位按原有接缝分组，单个顶点由一根骨骼刚性控制。场景物体总数仍为 206，骨骼从 58 根增加到 77 根。新增的 19 根骨骼用于驱动原件。目镜和下颌标识画在原头盔表面，随抬头动作显现。

| 帧 | 观察部位 | 控制方式 |
| --- | --- | --- |
| 192 | 落地的 G 形态 | 与 03 的末帧共用同一姿态 |
| 206–267 | 原反关节腿伸直 | 保持踝关节的世界变换，由脚向上计算膝、髋位置 |
| 213–276 | 主翼、尾翼、炮组收折 | `B.Pack`、`B.Wing.L/R`、`B.Fin.L/R` 和原炮组骨骼 |
| 218–285 | 机鼻下沉、座舱收进躯干 | `B.Bow`、`B.Bracer`、`B.Chest.L/R` |
| 260–308 | 抬头、目镜亮起、两侧炮管立起 | `B.Helmet`、`B.Crest`、`B.Cannon.L/R` |
| 266–335 | 右前臂回收，头部转向，站稳 | 右臂原骨骼与 `YF29_Grip.R` |

![原右拳与机腹枪的握持位置](./YF29_Rifle_04.png)

右拳沿用固定的握拳造型。握把与拳头内部保留 03 的少量重叠。枪骨的复制变换约束从 G 到 B 始终开启，右腕和前臂直接带动整把枪。整段版里，F → G 的取枪在第 124 帧完成。

![原头盔、头冠和两侧炮管，目镜为材质效果](./YF29_Helmet_04.png)

## 在 Blender 中检查

打开 `art_source/YF29_GERWALK_to_Battroid_04.blend`，按空格播放第 192–335 帧。把起始帧改为 1 可以连看三种形态。用数字小键盘 0 切换摄影机，在渲染预览中看目镜和机身材质。全长版视频采用 03 的第 1–191 帧及 04 的第 192–335 帧，接缝处没有重复一帧。

在 Blender 5.3.1 下用[检查脚本](../scripts/check_yf29_battroid_04.py)对 G → B 的 144 个整数帧做了以下检查。距离以 Blender 场景单位计。

| 检查 | 实测 |
| --- | --- |
| 相对 03 的网格名称、局部顶点坐标、边和面连接关系 | 摘要相同，123 个网格对象，212,551 个顶点，124,014 个面 |
| 右手与枪的相对变换 | 矩阵元素最大偏差小于 0.0000031 |
| 握把中心与右拳内定位点 | 最大偏差小于 0.0000055 |
| 枪与机体其他网格的三角面相交 | 每帧均只检测到右拳 |
| 四片脚掌的接地高度误差和顶点位移 | 分别小于 0.0000064 和 0.000014 |
| 主摄影机画面 | 全程无机体裁切 |

另行比对两个工程的第 192 帧，网格顶点世界位置最大差异小于 0.0000056。胸腹、髋部和背包收折时仍有内部相交。这里只验证了画面和指定部位，没有验证全部零件间的机械净空、帧间碰撞或游戏内效果。

## 复现

在项目根目录使用本地 03 工程运行。生成脚本要求输出文件名尚未使用。已有 04 工程时可只设置 `$out` 后运行检查命令。

```powershell
$source = 'art_source/YF29_Fighter_to_GERWALK_03.blend'
$out = 'art_source/YF29_GERWALK_to_Battroid_04.blend'
blender -b --factory-startup -Y --python-exit-code 1 $source -P scripts/blender_yf29_battroid_04.py -- --out $out
blender -b --factory-startup -Y --python-exit-code 1 $out -P scripts/check_yf29_battroid_04.py
```

## 素材与参考

视频和静帧基于 [cho3dman](https://sketchfab.com/cho3dman) 的 [Macross YF-29 Bandai 30th anniversary collection](https://sketchfab.com/3d-models/macross-yf-29-bandai-30th-anniversary-collection-64600797bb544bc3bb0bb10854f9397e)，随附许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本版调整了绑定、关节动作、头盔材质和摄影。Macross 与 YF-29 设计权利归相应权利方。

变形顺序参考[同系列伊萨姆机的机鼻与机翼折叠记录](https://toroplus.blog/tyougoukinn/yf29-durandal-isamu/)和[30 周年版的髋部与鸭翼干涉记录](https://playevolution.wordpress.com/2013/04/21/dx-chogokin-yf-29-30th-anniversary-color/)。实物版本与本项目网格存在差异，本次运动路径按本地原件试排。
