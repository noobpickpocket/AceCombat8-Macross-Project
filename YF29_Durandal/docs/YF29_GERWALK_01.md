# YF-29 从 Fighter 到 GERWALK 的动作研究 01

[查看 6 秒变形样片](./YF29_Fighter_to_GERWALK_01.mp4) · Blender 5.3.1 · 24 fps · 1536 × 960

本次研究用素材包中的关节模型试做变形。飞行姿态取自已有起落架动作的收起端，G 形态以骨架的静置姿势为起点，重新编排了关节时序、肘部绕行路径、踝部行程和手腕展开。机腹保留枪舱。镜头表现悬停，未做地面承重、手持枪或盾牌移位。

| 帧 | 观察位置 | 动作 |
| --- | --- | --- |
| 1 | 机腹与翼根 | Fighter，四肢收纳，起落架收起 |
| 15–73 | 髋、膝、踝和足部喷口 | 髋部先下摆，膝部前折，脚掌张开，形成收臂 G |
| 75–103 | 两侧肩部与肘部 | 肩部外移，前臂绕开小腿，手腕仍收起 |
| 103–124 | 手腕和前臂 | 手部展开，双臂进入悬停姿态 |
| 124–144 | 前方斜视 | 保持展臂 G，镜头转到前侧 |

在 Blender 里按空格播放，用小键盘 0 进入相机视图。要调关节，选中 `YF-29  |  F to G`，进入姿态模式，使用视口右上角的叠加层按钮查看骨架。

## 工程资料

| 本地输入 | 核对结果 |
| --- | --- |
| `art_source/stageA_new_model/YF29_StageA_Rigged.blend` | 55 根骨骼，10 根带权重，92,604 个顶点，11 个材质槽。适合现有 Fighter 导出 |
| `YF29_StageA_GearOn_Rigged.blend` | 46 根骨骼，23 根带权重，45,646 个顶点 |
| `YF29_StageA_Modular.blend` | 48 个网格对象，已有大腿、小腿、上下喷口、手部和炮塔分件。机身与主翼合并在 `YF29_MainFuselage_And_Wings` 中 |
| `raw_extracts/sync_to_member_b/资源/macross_yf-29_bandai_30th_anniversary_collection.glb` | 712 个节点、433 个网格、1 个蒙皮。完整文件含多架展示机。选取带骨架的一架，使用 18 个动作关节 |
| 同目录两个 ZIP 中的 `scene.gltf` 和 `source/YF-29_30aniversary_STATIC.glb` | 两份均只列出 `ActionLandginONLY`，没有独立的 G 或 B 动作。另有 USDZ 版，已核对压缩包目录，未逐层解析 USD 骨架 |

源 GLB 的 SHA-256 为 `3ed628159851830892750fa9283237574bbc90c9afba8aa1ec7ff6f41434988d`。生成器按这份模型的层级和命名编写。原始模型、贴图及生成的 Blender 工程只在本地使用。

## 验收结果与限制

- 机身、起落架和修复后的机身副本均通过现有 `blender_rig_check.py` 默认检查。自定义材质槽以信息项列出，机身缺少可选的 `afterburn` 和 `close` 形态键。尚未在 UE 或游戏内验收。
- 修复后的机身副本将 SMS（500 × 500）和 NUNS（607 × 1000）贴花打包，并将图像路径改为相对路径。重开后验证骨架层级、材质槽名、顶点数、面数和两张贴图。
- G 工程修正了 16 个镜像网格的反向自定义法线。初稿第 1–26 帧右前臂与小腿相交，收纳位向中心平移 0.08 个场景单位，双腿移开后复位。
- 每帧检测同侧前臂和小腿、手和小腿、前臂和大腿，另测双前臂互相接触及各自与机腹枪的接触。这 9 组在 144 帧中均未发现三角面相交。两侧踝部与小腿在全程保持网格接触。机体各帧都在相机画面内。脚本按整数帧采样，未覆盖全机所有零件、实体包含关系或帧间轨迹。
- 源模型通过缩放收纳前臂和手，局部缩放约为 0.60 和 0.56。本版沿用这一做法。下一次机械验证需锁定零件尺寸，拆分腕舱盖和伸缩滑轨，再复测收纳空间。

## G 到 B 的拆件顺序

1. **先做胸腰侧视白模。** 用鸭翼附近作候选铰点，把机鼻、座舱、胸甲、髋架分别建成可回退的代理件。先验证机鼻下折、髋架前送、座舱滑到躯干下方时的净空。重点看鸭翼根部是否扫进大腿上沿。
2. **再分离背包和机翼。** 主机身对象有 25,856 个顶点，按共享边遍历得到 2,350 个连通块，其中 24 块超过 100 个顶点。贴图缝会切碎拓扑，需按轮廓和关节归属合并。独立测试主翼、尾翼向背后收折时与翼尖发动机、炮塔及肩甲的间隙。
3. **验证头颈和肩线。** 在本次使用的骨架中未发现独立头颈控制骨。先检查背部几何是否藏有可分离的头部，再决定补模范围。以头部露出、颈座滑入定位和双臂自由摆动为验收点。
4. **最后处理承重。** 将 G 的反关节腿调整为 B 的直立姿态，分别测量两脚底面高度、髋宽及身体重心投影。通过后再评估游戏侧的独立骨架与动画接入。

参考依据包括[万代魂早乙女阿尔托机资料](https://tamashiiweb.com/item/13293/)、[阿尔托机收臂与展臂 G 实拍](https://toroplus.blog/tyougoukinn/yf29-durandal-alto/)、[DX 同系列伊萨姆机的机鼻连杆与折翼步骤](https://toroplus.blog/tyougoukinn/yf29-durandal-isamu/)及[30 周年版鸭翼和腿部干涉记录](https://playevolution.wordpress.com/2013/04/21/dx-chogokin-yf-29-30th-anniversary-color/)。伊萨姆机仅用于参考运动顺序，头部外形以阿尔托机为准。[HG 模型分解图](https://hobby.watch.impress.co.jp/docs/review/1523096-2.html)用于核对姿态，换件式结构无法直接给出连续运动的铰点。

## 本地复现

从 `YF29_Durandal` 根目录运行。Blender 可执行文件需在 PATH 中，或将 `blender` 换为其完整路径。首次运行请选用尚未存在的输出文件名。

```powershell
$art = 'art_source/stageA_new_model'
$source = 'raw_extracts/sync_to_member_b/资源/macross_yf-29_bandai_30th_anniversary_collection.glb'
$study = 'art_source/YF29_Fighter_to_GERWALK_01.blend'
blender -b --factory-startup -Y --python-exit-code 1 -P scripts/blender_yf29_gerwalk.py -- --source $source --out $study
blender -b --factory-startup -Y --python-exit-code 1 $study -P scripts/check_yf29_gerwalk.py
blender -b --factory-startup -Y --python-exit-code 1 -P scripts/blender_pack_stagea_decals.py -- --source "$art/YF29_StageA_Rigged.blend" --out "$art/YF29_StageA_Rigged_Portable.blend"
```

逐帧脚本会列出各组接触帧，裁切或缺少必要分组时会报错。关节接触需结合部位判断。

## 样片署名

源模型 [Macross YF-29 Bandai 30th anniversary collection](https://sketchfab.com/3d-models/macross-yf-29-bandai-30th-anniversary-collection-64600797bb544bc3bb0bb10854f9397e) 由 [cho3dman](https://sketchfab.com/cho3dman) 制作，随附元数据和 license.txt 标注 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本次选取其中一架，调整法线、材质、骨骼动作，新增摄影机、灯光和场地。Macross 和 YF-29 相关设计权利归相应权利方。游戏发布前仍需按项目计划核对各子资产来源。
