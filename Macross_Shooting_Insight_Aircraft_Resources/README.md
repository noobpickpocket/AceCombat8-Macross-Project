# Macross Shooting Insight 机体资源

[配套 HUD、雷达网格与音效试听目录](../Macross_HUD_SFX/)

《超时空要塞 Shooting Insight》Switch 1.0.0 机体参考资料，源引擎为 Unity 2021.3.25f1。包含 12 款机体、64 个网格部件、157 个 PNG 贴图文件和 11 份 CSV 索引。

[全部机体总览](机体总览.png) · [YF-19 与 VF-31 正背面对照](YF19_VF31.png) · [离线交互目录](机体与资源目录.html) · [资源索引](Index/)

![12 款机体的绑定姿势预览](机体总览.png)

## 机型与文件

下载对应 GLB 后，在 Blender 中选择「文件 → 导入 → glTF 2.0」。所有机体均已通过 Blender 5.3 导入检查。表中关节数按各网格引用的不同关节统计，骨架还保留了必要的父节点。

| 机体 GLB | 预制体分类 | 三角面 | 引用关节 | 资源 |
| --- | --- | ---: | ---: | --- |
| [YF-19](Models/YF_19.glb) | 玩家 | 59,787 | 137 | [渲染图](Preview/YF_19.png) · [贴图](Textures/YF_19/) |
| [VF-31J](Models/VF_31J.glb) | 玩家 | 63,835 | 117 | [渲染图](Preview/VF_31J.png) · [贴图](Textures/VF_31J/) |
| [VF-31F](Models/VF_31F.glb) | 玩家 / 王牌 | 65,953 | 164 | [渲染图](Preview/VF_31F.png) · [贴图](Textures/VF_31F/) |
| [VF-0A](Models/VF_0A.glb) | 玩家 | 62,778 | 139 | [渲染图](Preview/VF_0A.png) · [贴图](Textures/VF_0A/) |
| [VF-17S](Models/VF_17S.glb) | 玩家 | 57,712 | 154 | [渲染图](Preview/VF_17S.png) · [贴图](Textures/VF_17S/) |
| [VF-19Kai](Models/VF_19Kai.glb) | 玩家 | 47,264 | 152 | [渲染图](Preview/VF_19Kai.png) · [贴图](Textures/VF_19Kai/) |
| [VF-25F](Models/VF_25F.glb) | 玩家 | 53,776 | 130 | [渲染图](Preview/VF_25F.png) · [贴图](Textures/VF_25F/) |
| [VF-27G](Models/VF_27G.glb) | 敌方王牌 | 60,258 | 151 | [渲染图](Preview/VF_27G.png) · [贴图](Textures/VF_27G/) |
| [YF-21](Models/YF_21.glb) | 敌方王牌 | 58,505 | 130 | [渲染图](Preview/YF_21.png) · [贴图](Textures/YF_21/) |
| [SV-51G](Models/SV_51G.glb) | 敌方王牌 | 62,873 | 156 | [渲染图](Preview/SV_51G.png) · [贴图](Textures/SV_51G/) |
| [Sv-262Hs](Models/Sv_262Hs.glb) | 敌方王牌 | 55,822 | 175 | [渲染图](Preview/Sv_262Hs.png) · [贴图](Textures/Sv_262Hs/) |
| [Fz-109F](Models/Fz_109F.glb) | 敌方 | 59,399 | 87 | [渲染图](Preview/Fz_109F.png) · [贴图](Textures/Fz_109F/) |

## 使用说明

- 下载整个目录后，可用浏览器打开「机体与资源目录.html」，按机型筛选并查看部件及原始动作时长。请保留同级文件夹的相对位置。
- 模型保留绑定姿势、骨骼层级、蒙皮、UV 和简化材质，内嵌底色贴图。其他贴图见 [Textures](Textures/)，共用贴图见 [Shared](Textures/Shared/)。游戏着色器、特效和动画未移植到 GLB。
- [机体部件](Index/02_机体部件.csv) 记录各部件网格与材质。[动作索引](Index/03_动作.csv) 记录源动画的名称、时长与采样率。VF-31F 同时被玩家和敌方王牌预制体引用，只计一个模型。
- 索引统计覆盖源数据的 53 个资源包，跨包复用对象可能重复。原始文件的两份校验表仅供本地对照。未提交完整 RomFS、UnityFS、游戏镜像或音频文件。

素材归相关权利方所有。用途和版权说明见[仓库说明](../README.md)。
