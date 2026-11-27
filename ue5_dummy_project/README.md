# UE 5.4.4 离线空白壳工程说明（`ue5_dummy_project`）

本目录用于存放成员 B 本地创建的 **Unreal Engine 5.4.4** 空白壳工程（Dummy Project）。

## 一、 创建工程规范
1. **引擎版本**：必须使用 **`Unreal Engine 5.4.4`**（严禁使用 `5.8.4` 等高版本打开或转换本工程，否则资产序列化版本号升级后会导致游戏必现崩溃）。
2. **工程名称与挂载路径对齐**：
   * 打开阶段 0 由成员 A 导出的 `FModel` 目录树，查看游戏主模块名称（例如 `Game` 或实际项目短名，以实包路径为准），在壳工程创建对应的同名 `.uproject`，确保 Cook 后输出在 `Saved/Cooked/Windows/<ModuleName>/Content/...` 下的相对虚拟路径与原版 `100%` 一致（区分大小写）。
3. **打包容器设置（Project Settings -> Packaging）**：
   * 勾选 `Use Pak File` 与 `Use IoStore`（或直接仅执行 `Cook Content for Windows`，统一交由仓库 `scripts/pack_mod.py` 调用 `retoc` 封装，推荐后者以便在打包前精确剔除占位资产！）。

## 二、 “占位资产三件套”操作红线（必读！）
由于原版 `.uasset` 是已剥离编辑器数据的 Cooked 文件，无法放入本工程直接打开。成员 B 需在 `Content/` 对应原版虚拟目录下手工建立同名的三类占位资产：
1. **占位 `Skeleton`**：由基底机 `.psk` 转换的 `.fbx` 导入生成（骨骼名、顺序、层级、初始姿态与原版完全一致）。
2. **占位 `PhysicsAsset`**：在原版物理资产同路径下建立同名物理资产。
3. **占位 `Master Material`**：在原版母材质同路径下建立同名母材质，补齐与 `docs/material_spec.md` 完全同名的标量/向量/贴图参数节点。

> **🚨 最高警告**：
> 建立好上述三类占位资产后，**立即将它们的相对路径填入 `scripts/config.local.json` 的 `stub_asset_paths` 排除列表中！**
> 它们只供 YF-29 的 `Skeletal Mesh` 和 `Material Instance` 在 Cook 阶段生成正确的路径引用，**严禁随最终产物打进 `_P.pak/.utoc/.ucas`**！

## 三、 Git 提交边界
* `.gitignore` 已自动屏蔽 `Saved/`、`Intermediate/`、`DerivedDataCache/`、`Binaries/`、`Build/`。
* 仅建议将轻量的 `.uproject`、`Config/` 以及极小的占位母材质结构提交 Git 备份；大体积贴图与高模不要推入 GitHub 主仓库。
