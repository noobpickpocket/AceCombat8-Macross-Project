"""Generate UE5-ready Macross 30 YF-29 Heavy Quantum Beam VFX textures from YF29_Resources/03_PNG/effect/.

Outputs (512x512 RGBA PNG, black/transparent additive-safe background):
  - art_source/stageB_m30_model/textures/T_YF29_M30_QuantumLightning.png  (from efkaminari01.png)
  - art_source/stageB_m30_model/textures/T_YF29_M30_QuantumShock.png      (from ef_wa01.png + ef_cmn_800.png)
  - art_source/stageB_m30_model/textures/T_YF29_M30_QuantumAura.png       (from ef_kira03.png + ef_cmn_800.png)

Run via:
  blender -b --factory-startup -P scripts/build_yf29_m30_vfx_textures.py
"""

from __future__ import annotations

from pathlib import Path
import bpy
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
EFF_DIR = REPO_ROOT / "YF29_Resources" / "03_PNG" / "effect"
OUT_DIR = REPO_ROOT / "art_source" / "stageB_m30_model" / "textures"


def load_rgba(path: Path, target_size: int = 512) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    if img.size[0] != target_size or img.size[1] != target_size:
        img.scale(target_size, target_size)
    arr = np.array(img.pixels[:], dtype=np.float32).reshape((target_size, target_size, 4))
    print(
        f"[SRC] {path.name}: rgb=[{arr[:,:,:3].min():.3f}..{arr[:,:,:3].max():.3f}] "
        f"a=[{arr[:,:,3].min():.3f}..{arr[:,:,3].max():.3f}] corner_rgb={tuple(round(float(v),3) for v in arr[0,0,:3])} corner_a={arr[0,0,3]:.3f}"
    )
    return arr


def save_rgba(arr: np.ndarray, out_path: Path) -> None:
    h, w, _ = arr.shape
    out = np.clip(arr, 0.0, 1.0).astype(np.float32)
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=True)
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    print(f"[OUT] Saved {out_path} ({out_path.stat().st_size} B)")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    kaminari = load_rgba(EFF_DIR / "efkaminari01.png", 512)
    wa = load_rgba(EFF_DIR / "ef_wa01.png", 512)
    cmn = load_rgba(EFF_DIR / "ef_cmn_800.png", 512)
    kira = load_rgba(EFF_DIR / "ef_kira03.png", 512)

    # 1. T_YF29_M30_QuantumLightning (from efkaminari01.png)
    # Use alpha if alpha carries the mask, otherwise invert bright white background to extract lightning intensity
    if kaminari[0, 0, 3] < 0.05:
        l_mask = kaminari[:, :, 3]
    else:
        # Background is white (~1.0); lightning arcs are darker blue-violet
        l_mask = np.clip((1.0 - kaminari[:, :, :3].min(axis=2)) * 2.4, 0.0, 1.0)
    l_core = np.power(l_mask, 0.72)
    l_hot = np.power(l_mask, 2.2)
    # Vivid Macross 30 electric violet-cyan lightning arcs on pure black background
    lightning = np.zeros((512, 512, 4), dtype=np.float32)
    lightning[:, :, 0] = np.clip(l_core * 0.62 + l_hot * 0.95, 0.0, 1.0)  # Magenta/violet R
    lightning[:, :, 1] = np.clip(l_core * 0.42 + l_hot * 0.98, 0.0, 1.0)  # Electric cyan-white core G
    lightning[:, :, 2] = np.clip(l_core * 1.15 + l_hot * 1.00, 0.0, 1.0)  # Rich quantum blue-violet B
    lightning[:, :, 3] = np.clip(l_core * 1.2, 0.0, 1.0)
    save_rgba(lightning, OUT_DIR / "T_YF29_M30_QuantumLightning.png")

    # 2. T_YF29_M30_QuantumShock (from ef_wa01.png shock ring + ef_cmn_800.png starburst)
    if wa[0, 0, 3] < 0.05:
        wa_mask = wa[:, :, 3]
    else:
        wa_mask = np.clip((1.0 - wa[:, :, :3].mean(axis=2)) * 3.0, 0.0, 1.0)
    if cmn[0, 0, 3] < 0.05:
        cmn_mask = cmn[:, :, 3]
    else:
        cmn_mask = np.clip((1.0 - cmn[:, :, :3].min(axis=2)) * 2.2, 0.0, 1.0)

    # Blend crisp concentric ring (ef_wa01) + starburst spikes (ef_cmn_800) with radial quantum color gradient
    yy, xx = np.mgrid[-1.0:1.0:512j, -1.0:1.0:512j]
    rr = np.sqrt(xx * xx + yy * yy)
    ring_band = np.clip(wa_mask * 1.15 + cmn_mask * 0.65, 0.0, 1.0)
    hot_core = np.clip(cmn_mask * 0.9 + np.power(wa_mask, 2.0) * 0.8, 0.0, 1.0)
    # Outer ring = vivid Macross YF-29 magenta-violet, inner core = cyan-white flash
    outer_w = np.clip((rr - 0.25) / 0.65, 0.0, 1.0)
    shock = np.zeros((512, 512, 4), dtype=np.float32)
    shock[:, :, 0] = np.clip(ring_band * (0.65 + 0.45 * outer_w) + hot_core * 0.65, 0.0, 1.0)
    shock[:, :, 1] = np.clip(ring_band * (0.75 * (1.0 - outer_w) + 0.14 * outer_w) + hot_core * 0.45, 0.0, 1.0)
    shock[:, :, 2] = np.clip(ring_band * (1.05) + hot_core * 0.70, 0.0, 1.0)
    shock[:, :, 3] = np.clip(ring_band * 1.15, 0.0, 1.0)
    save_rgba(shock, OUT_DIR / "T_YF29_M30_QuantumShock.png")

    # 3. T_YF29_M30_QuantumAura (from ef_kira03.png alpha + ef_cmn_800.png for MI_Aura04_PackedParameters EmissiveMap)
    kira_lum = kira[:, :, 3] if kira[0, 0, 3] < 0.05 else kira[:, :, :3].max(axis=2)
    aura_lum = np.clip(kira_lum * 1.15 + cmn_mask * 0.75 + 0.12, 0.0, 1.0)
    aura = np.zeros((512, 512, 4), dtype=np.float32)
    aura[:, :, 0] = np.clip(aura_lum * 1.00, 0.0, 1.0)
    aura[:, :, 1] = np.clip(aura_lum * 0.65, 0.0, 1.0)
    aura[:, :, 2] = np.clip(aura_lum * 1.00, 0.0, 1.0)
    aura[:, :, 3] = aura_lum
    save_rgba(aura, OUT_DIR / "T_YF29_M30_QuantumAura.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
