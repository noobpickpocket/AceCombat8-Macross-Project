"""Import preprocessed Macross 30 YF-29 WAVs into UE 5.4.4 as inline USoundWave assets.

Run via:
  "F:/UE5.4/UE_5.4/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
      "E:/新项目#·1/ue5_dummy_project/Live.uproject" ^
      -run=pythonscript -script="E:/新项目#·1/scripts/ue5_import_m30_audio.py" ^
      -unattended -nop4 -nosplash -NullRHI
"""

from __future__ import annotations

from pathlib import Path
import unreal

REPO_ROOT = Path(__file__).resolve().parent.parent
AUDIO_SRC_DIR = REPO_ROOT / "art_source" / "stageB_m30_model" / "audio"
DEST_CONTENT_PATH = "/Game/Vehicles/Aircraft/PP/PP0026_su47/Audio"


def main() -> None:
    wav_files = sorted(AUDIO_SRC_DIR.glob("SW_YF29_*.wav"))
    if not wav_files:
        raise RuntimeError(f"No SW_YF29_*.wav files found in {AUDIO_SRC_DIR}")

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    tasks = []
    for wav in wav_files:
        task = unreal.AssetImportTask()
        task.filename = str(wav)
        task.destination_path = DEST_CONTENT_PATH
        task.destination_name = wav.stem
        task.automated = True
        task.replace_existing = True
        task.save = True
        tasks.append(task)

    asset_tools.import_asset_tasks(tasks)

    saved = 0
    for wav in wav_files:
        obj_path = f"{DEST_CONTENT_PATH}/{wav.stem}.{wav.stem}"
        sw = unreal.EditorAssetLibrary.load_asset(obj_path)
        if sw is None:
            raise RuntimeError(f"Failed to load imported SoundWave: {obj_path}")

        # Keep default INHERITED loading behavior so UE 5.4 cooks AC8-compatible
        # stream-cached FStreamedAudioPlatformData ("BINKA" + inline Chunk 0 + SEEK),
        # matching working AC8 audio mods. FORCE_INLINE produces legacy FFormatContainer
        # keyed by "BINKA_SCVER_5028_..." which plays silently in AC8!
        try:
            sw.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.INHERITED)
        except Exception as exc:
            unreal.log_warning(f"[YF29Audio] loading_behavior warning on {wav.stem}: {exc}")

        try:
            sw.set_editor_property("volume", 1.0)
            sw.set_editor_property("pitch", 1.0)
            sw.set_editor_property("looping", False)
        except Exception as exc:
            unreal.log_warning(f"[YF29Audio] scalar prop warning on {wav.stem}: {exc}")

        unreal.EditorAssetLibrary.save_loaded_asset(sw, only_if_is_dirty=False)
        saved += 1
        unreal.log(f"[YF29Audio] Imported & saved SoundWave: {obj_path} (dur={sw.get_editor_property('duration'):.2f}s)")

    unreal.log(f"[YF29Audio] Completed {saved}/{len(wav_files)} SoundWave imports.")


if __name__ == "__main__":
    main()
