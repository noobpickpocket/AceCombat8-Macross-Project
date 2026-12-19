# YF-29 GERWALK 02 · 悬停姿态调整

[播放新版 6 秒变形样片](./YF29_Fighter_to_GERWALK_02.mp4) · [查看第一版与原始素材说明](./YF29_GERWALK_01.md)

![左侧为第一版，右侧为加宽站姿并摆正双腕后的第二版](./YF29_GERWALK_01-02.png)

## 第 144 帧正面对照

| 测量项 | 01 | 02 |
| --- | ---: | ---: |
| 双踝横向间距，场景单位 | 4.244 | 5.568 |
| 左拳与左前臂的纵轴夹角 | 54.46° | 0.00° |
| 右拳与右前臂的纵轴夹角 | 44.46° | 0.00° |
| 两拳网格顶点平均高度之差，场景单位 | 0.390 | 0.024 |

原始模型的手部网格相对于骨骼有偏转。第一版在展臂时把腕骨恢复到静置姿态，导致拳头向内折。第二版按拳头与前臂外壳的网格局部 X 轴对齐，并根据腕口截面中心重新定位。左右前臂分别校正了 5°，使双拳接近同高。

髋关节各向外转 8°，踝部反向补偿，悬停时双踝间距增加 31.2%。第 73 帧可以查看双腿展开后的姿态，第 124 帧起双腕完全摆正。前臂和手仍沿用原模型的缩放收纳。

## 复现与检查

从项目根目录运行，输入文件由[第一版生成脚本](../scripts/blender_yf29_gerwalk.py)生成。输出路径需使用新文件名。

```powershell
$source = 'art_source/YF29_Fighter_to_GERWALK_01.blend'
$out = 'art_source/YF29_Fighter_to_GERWALK_02.blend'
blender -b --factory-startup -Y --python-exit-code 1 $source -P scripts/blender_yf29_gerwalk_02.py -- --out $out
blender -b --factory-startup -Y --python-exit-code 1 $out -P scripts/check_yf29_gerwalk.py
```

Blender 5.3.1 下复查了第 1–144 帧。第一版所列 9 组手臂、腿部及机腹枪的非关节检测均未发现三角面相交。两侧脚踝全程与小腿接触，机体始终在画面内。检查范围限于指定部件及整数帧。游戏内效果尚未验证。

## 署名

样片及对照图基于 [cho3dman](https://sketchfab.com/cho3dman) 的 [Macross YF-29 Bandai 30th anniversary collection](https://sketchfab.com/3d-models/macross-yf-29-bandai-30th-anniversary-collection-64600797bb544bc3bb0bb10854f9397e)，随附许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本次在第一版的材质、法线、灯光、摄影和关节动画基础上调整了髋、踝、前臂及双手。Macross 与 YF-29 相关设计权利归各权利方。
