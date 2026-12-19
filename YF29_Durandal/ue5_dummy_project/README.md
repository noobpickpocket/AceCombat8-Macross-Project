# UE 5.4.4 离线空白壳工程说明（`ue5_dummy_project`）

本目录用于存放成员 B 本地创建的 **Unreal Engine 5.4.4** 空白壳工程（Dummy Project）。

## 一、 创建工程规范
1. **引擎版本**：必须使用 **`Unreal Engine 5.4.4`**（严禁使用 `5.8.4` 等高版本打开或转换本工程，否则资产序列化版本号升级后会导致游戏必现崩溃）。
2. **工程名称与挂载路径对齐（已锁定：`Live.uproject`）**：
   * 阶段 0 已实测锁定游戏内工程短名为 **`Live`**，内容根目录为 `Live/Content/`。
   * 成员 B 在本目录创建空白工程时，**工程名必须命名为 `Live`（即 `ue5_dummy_project/Live.uproject`）**，确保 Cook 后输出路径为 `Saved/Cooked/Windows/Live/Content/...`，与原版虚拟路径 `100%` 一致（区分大小写）。
3. **打包容器设置（Project Settings -> Packaging）**：
   * 仅需执行 **`Cook Content for Windows`**，随后统一运行仓库 `scripts/pack_mod.py` 自动剔除占位资产并调用 `retoc to-zen --version UE5_4` 封装三件套（严禁直接用 UE 默认打包，否则会把占位资产打进包里！）。

## 二、 “占位资产三件套”操作红线（已锁定 `PP0026_su47` 路径）
由于原版 `.uasset` 是已剥离编辑器数据的 Cooked 文件，无法放入本工程直接打开。成员 B 需在 `Content/` 下严格按原版虚拟路径建立同名占位资产（**已全部内置进 `scripts/pack_mod.py` 强制排除黑名单**）：
1. **占位 `Skeleton`**：由 `SK_PP0026_su47` / `SK_PP0026_su47_GearOn` 参考 `.fbx` 导入生成（骨骼名、顺序、层级、初始姿态 100% 与 `docs/donor_bones.json` 一致）：
   * `Content/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47`
   * `Content/Vehicles/Aircraft/PP/PP0026_su47/Skeleton/S_PP0026_su47_GearOn`
2. **占位 `PhysicsAsset`**：
   * `Content/Vehicles/Aircraft/PP/PP0026_su47/PhysicsAsset/PA_PP0026_su47`
3. **占位 `Master Material` / 父级 `MaterialInstanceConstant`**（注意原版目录拼写 `Vechicle`，且子类必须严格为 `MaterialInstanceConstant` 以对齐原版 `ImportMap` 类名；可通过 `scripts/ue5_setup_stub_materials.py` 一键重建）：
   * 根母材质（`Material`）：
     * `Content/Base/Material/Vechicle/MP/MP_Live_Vehicle_Base_UDIM`（UDIM 虚拟贴图：`Basecolor`=`Virtual Color`、`Livemap`/`DirtMask`=`Virtual Masks`、`Normalmap`=`Virtual Linear Color` 对应 `TC_BC7`）
     * `Content/Base/Material/Vechicle/M_Live_Canopy_PNO_`（`ThinTranslucent` 双面玻璃母材质）
     * `Content/Base/Material/M_Live_Vehicle_Base`（非 UDIM 常规载具母材质，`MP_Gear` 父项）
   * 公共与单机父级实例（`MaterialInstanceConstant`）：
     * `Content/Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Decal`
     * `Content/Vehicles/Aircraft/Common/Material/MP/MP_Aircraft_Emissive`
     * `Content/Vehicles/Aircraft/Common/Material/MP/MP_Canopy_Outside`
     * `Content/Vehicles/Aircraft/Common/Material/MP/MP_Gear`
     * `Content/Vehicles/Aircraft/PP/PP0026_su47/Materials/Common/MP_PP0026_su47_Decal`

### 常用无头命令速查（必须使用 `UE_5.4`，`-script=` 参数用正斜杠防 `\u` 转义）
```powershell
# 1. 一键生成/刷新全套占位母材质与父级实例
& "D:\Epic Games\UE_5.4\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "D:/ac8 mod/ue5_dummy_project/Live.uproject" -run=pythonscript -script="D:/ac8 mod/scripts/ue5_setup_stub_materials.py" -ddc=InstalledNoZenLocalFallback -unattended -nopause -NullRHI

# 2. 用 Blender 5.3.0 转换精确参考 .fbx/.blend，再在 UE 5.4.4 生成占位骨架与物理资产
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python "D:\ac8 mod\scripts\blender_build_donor_ref.py"
& "D:\Epic Games\UE_5.4\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "D:/ac8 mod/ue5_dummy_project/Live.uproject" -run=pythonscript -script="D:/ac8 mod/scripts/ue5_setup_stub_skeletons.py" -ddc=InstalledNoZenLocalFallback -unattended -nopause -NullRHI

# 3. 无头执行 Cook Content for Windows
& "D:\Epic Games\UE_5.4\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "D:/ac8 mod/ue5_dummy_project/Live.uproject" -run=Cook -TargetPlatform=Windows -ddc=InstalledNoZenLocalFallback -unattended -nopause
```

> **🚨 最高警告**：
> 若后续阶段新增了任何参考或占位资产（如 `Gear` 母材质 `MP_Gear`、`MI_*` 仅作参考的副本），**必须立即将其相对路径加入 `scripts/config.local.json` 的 `extra_stub_exclude_paths` 中！**
> 它们只供 YF-29 的 `Skeletal Mesh` 和 `Material Instance` 在 Cook 阶段生成正确的路径引用，**严禁随最终产物打进 `_P.pak/.utoc/.ucas`**！

## 三、 Git 提交边界
* `.gitignore` 已自动屏蔽 `Saved/`、`Intermediate/`、`DerivedDataCache/`、`Binaries/`、`Build/`。
* 仅建议将轻量的 `.uproject`、`Config/` 以及极小的占位母材质结构提交 Git 备份；大体积贴图与高模不要推入 GitHub 主仓库。
