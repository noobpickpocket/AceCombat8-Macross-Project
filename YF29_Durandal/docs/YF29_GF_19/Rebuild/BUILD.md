# 本地构建说明

把本目录复制为工作区下的 `work/hd19`，从该目录运行。使用 Blender 5.3、Python 3、NumPy、Pillow、OpenCV、resvg-py、Node.js。预览页检查和对比图生成还用到 Playwright 及 Chrome。构建会写入工作区的 `outputs/YF29_GF_19`。模型节点与网格读取方式沿用本项目 `scripts/build_yf29_m30_aircraft.py`，只处理已有的项目资源。

## 输入

- `$res` 指向已有的 YF29 资源目录，包含 `01_原始资源`、`03_PNG` 和 `05_索引/模型节点与骨架.csv`。
- 在 `outputs/YF29_GitHub_v328_review` 放置工程中 UE 纹理源保存的 BGRA PNG，保留原始红蓝通道顺序。文件为 `gb290_00`、`gb290_n`、`gb290_MRO`、`gb290_E`、`mb290_08`、`mb290_09`、`mb290_09_n`、`mb290_09_mro`，扩展名均为 `.png`。普通 RGB 导出应先核对通道。
- `outputs/YF29_HD_17/Textures/Forms` 下使用已有的 `we_290.png` 与 `we_290_N_GL.png`。
- 本机也可直接从已生成的模型开始检查。下列 PowerShell 示例假定 `blender` 在 PATH 上。

```powershell
$out = '../../outputs/YF29_GF_19'
blender -b --factory-startup -Y --python-exit-code 1 -P import_model.py -- $res
python textures.py $res
python skin/build_skin.py
python textures.py skin
blender -b --factory-startup -Y --python-exit-code 1 source.blend -P build.py -- $res
blender -b --factory-startup -Y --python-exit-code 1 "$out/YF29_GF_19.blend" -P export.py
blender -b --factory-startup -Y --python-exit-code 1 -P verify.py
blender -b --factory-startup -Y --python-exit-code 1 "$out/YF29_GF_19.blend" -P shoot.py -- save
blender -b --factory-startup -Y --python-exit-code 1 "$out/YF29_GF_19_FX.blend" -P quality.py
npm ci --prefix viewer --ignore-scripts
node viewer/build.cjs
Copy-Item -LiteralPath viewer/Explore.html -Destination $out
python ui_test.py "$out/Explore.html"
```

## 演示

`shoot.py` 的 render 模式会复用已有的有效帧。修改动画或材质后请使用新的帧目录，避免混入旧画面。VSE 标注字体使用 Windows 的 Consolas 和 Segoe UI。

```powershell
blender -b --factory-startup -Y --python-exit-code 1 "$out/YF29_GF_19_FX.blend" -P shoot.py -- render
blender -b --factory-startup -Y --python-exit-code 1 -P encode.py
blender -b --factory-startup -Y --python-exit-code 1 "$out/YF29_GF_19_FX.blend" -P speeds.py
blender -b --factory-startup -Y --python-exit-code 1 source.blend -P build.py -- --reference $res
blender -b --factory-startup -Y --python-exit-code 1 ref.blend -P still.py -- v328
blender -b --factory-startup -Y --python-exit-code 1 "$out/YF29_GF_19.blend" -P still.py -- 19
python sheet.py
```

离线网页使用 Three.js，授权文本见 `viewer/THREE-LICENSE.txt`。该工具只渲染本地嵌入的 GLB。不要把完整网页当作无模型的截图页上传。
